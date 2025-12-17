from PIL import Image, ImageDraw, ImageFont
import boto3
from pprint import pprint, pformat
from io import BytesIO
from image_helpers import get_image

# --------------------------------------------------------------------

# Monkey patch for multiline_textsize using multiline_textbbox (newer Pillow versions)
def multiline_textsize(img, text, font=None):
    (text_left, text_top, text_right, text_bottom) = img.multiline_textbbox((0, 0), text, font=font)
    text_width, text_height = text_right - text_left, text_bottom - text_top
    return (text_width, text_height)

setattr(ImageDraw.ImageDraw, "multiline_textsize", multiline_textsize)

def format_text(text, columns):
    """
    Returns a copy of text that will not span more than the specified number of
    columns
    :param text: the text
    :param columns: the maximum number of columns
    :return: the formatted text
    """
    # format the text to fit the specified columns
    import re
    text = re.sub('[()\']', '', pformat(text, width=columns))
    text = re.sub('\n ', '\n', text)
    return text

def text_rect_size(text, font, draw=None):
    """
    Returns the size of the rectangle to be used to
    draw as the background for the text
    :param text: the text to be displayed
    :param font: the font to be used
    :param draw: an ImageDraw.Draw object
    :return: the size of the rectangle to be used to draw as the background for the text
    """
    if draw is None:
        dummy_img = Image.new('RGB', (0, 0), (255, 255, 255, 0))
        draw = ImageDraw.Draw(dummy_img)
        (width, height) = draw.multiline_textsize(text, font=font)
        del draw
    else:
        (width, height) = draw.multiline_textsize(text, font=font)
    return width * 1.1, height * 1.3

def add_text_to_img(img, text, pos=(0, 0), color=(0, 0, 0), bgcolor=(255, 255, 255, 128), columns=60, font=ImageFont.truetype('ariblk.ttf', 22)):
    """
    Creates and returns a copy of the image with the specified text displayed on it
    :param img: the (Pillow) image
    :param text: the text to display
    :param pos: a 2 tuple containing the xpos, and ypos of the text
    :param color: the fill color of the text
    :param bgcolor: the background color of the box behind the text
    :param columns: the max number of columns for the text
    :param font: the font to use
    :return: a copy of the image with the specified text displayed on it
    """
    # make a blank image for the text, initialized to transparent text color
    txt_img = Image.new('RGBA', img.size, (255, 255, 255, 0))
    draw = ImageDraw.Draw(txt_img)

    # format the text
    text = format_text(text, columns)

    # get the size of the text drawn in the specified font
    (text_width, text_height) = ImageDraw.Draw(img).multiline_textsize(text, font=font)

    # compute positions and box size
    (xpos, ypos) = pos
    rwidth = text_width * 1.1
    rheight = text_height * 1.4
    text_xpos = xpos + (rwidth - text_width) / 2
    text_ypos = ypos + (rheight - text_height) / 2

    # draw the rectangle (slightly larger) than the text
    draw.rectangle([xpos, ypos, xpos + rwidth, ypos + rheight], fill=bgcolor)

    # draw the text on top of the rectangle
    draw.multiline_text((text_xpos, text_ypos), text, font=font, fill=color)
    
    del draw
    # clean up the ImageDraw object
    return Image.alpha_composite(img.convert('RGBA'), txt_img)

def get_pillow_img(imgbytes):
    """
    Creates and returns a Pillow image from the given image bytes
    :param imgbytes: the bytes of the image
    """
    return Image.open(BytesIO(imgbytes))

# --------------------------------------------------------------------

def label_image(img, confidence=50):
    """
    Creates and returns a copy of the image, with labels from Rekognition displayed
    on it
    :param img: a string that is either the URL or filename for the image
    :param confidence: the confidence level (defaults to 50)
    :return: a copy of the image, with labels from Rekognition displayed on it
    """
    
    # Initialize the Rekognition client (Comment out if you don't have your credentials loaded)
    client = boto3.client('rekognition')

    # Comment out if you have your credentials loaded
    # client = boto3.client(
    #     'rekognition',
    #     region_name='us-east-1',
    #     aws_access_key_id= # Paste your AKIA key here
    #     aws_secret_access_key= # Paste your secret key here
    #     aws_session_token= # Paste your session token here
    # )

    # Get the Image bytes
    image_bytes = get_image(img)

    # Create Pillow Image
    pillow_image = get_pillow_img(image_bytes)

    # Make the call
    response = client.detect_labels(
        Image={
            'Bytes': image_bytes
        },
        MinConfidence=confidence
    )

    found_hot_dog = False
    found_food = False

    # Scan the labels
    for label in response['Labels']:
        name = label['Name']
        if name == 'Hot Dog':
            found_hot_dog = True
        if name == 'Food':
            found_food = True

    # Get image size
    width, height = pillow_image.size

    # Set text size to 5% of the image height
    text_size = int(height * .05)

    # Set font
    try:
        my_font = ImageFont.truetype('ariblk.ttf', text_size)
    except OSError:
        # Fallback if ariblk.ttf is not found on system
        my_font = ImageFont.load_default()

    # Determine Text and Color
    if found_food:
        if found_hot_dog:
            text = 'Hot Dog'
            color = 'white'
            bgcolor = 'green'
        else:
            text = 'Not Hot Dog'
            color = 'white'
            bgcolor = 'red'
    else:
        text = 'Not Food'
        color = 'white'
        bgcolor = 'red'

    # Measure the text string
    dummy_draw = ImageDraw.Draw(pillow_image)
    (text_w, text_h) = dummy_draw.multiline_textsize(text, font=my_font)

    # Calculate the box size (using helper function multipliers 1.1)
    box_width = text_w * 1.1

    # Calculate exact center
    pos_x = (width - box_width) / 2

    pillow_image = add_text_to_img(
        img=pillow_image, 
        text=text, 
        pos=(pos_x, 50),
        color=color, 
        bgcolor=bgcolor, 
        columns=60, 
        font=my_font
    )

    return pillow_image


if __name__ == "__main__":
    img = input('Enter either a URL or filename for an image: ')
    
    # Tester Images (Uncomment and use variables as necessary)
    #pizza_img = 'https://www.foodandwine.com/thmb/iJw7N_NfcPpd-EB8rpYbzrkSFIM=/1500x0/filters:no_upscale():max_bytes(150000):strip_icc()/tomato-mozzarella-pizza-FT-RECIPE0725-e7244e979c504188a049623668c15b2e.jpg'
    #hot_dog_img = 'https://media.istockphoto.com/id/484992224/photo/homemade-bacon-wrapped-hot-dogs.jpg?s=612x612&w=0&k=20&c=dRBgVfXudwvAbmMR1xTbTpqLgicSlAe5Y2Zjw49Tweo='
    #cat_img = 'https://i.natgeofe.com/n/9135ca87-0115-4a22-8caf-d1bdef97a814/75552.jpg'
    
    labelled_image = label_image(img)
    labelled_image.show()
