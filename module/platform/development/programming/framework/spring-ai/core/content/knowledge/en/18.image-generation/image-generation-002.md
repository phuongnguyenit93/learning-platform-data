# ImagePrompt and How to Phrase Image Requests

Image generation results depend heavily on how the desired content is described. A request like "create a nice product photo" leaves too many decisions to the model: where the product sits, what viewing angle, what background, what lighting, what style, and where the image will be used. A good ImagePrompt clearly describes the subject, action or state, setting, composition, style, lighting, colors, and important constraints. When these elements are consistent, the model has much stronger grounding to produce an image close to the application's goal.

In Spring AI, ImagePrompt encapsulates the text instructions and options for an image generation request. The application sends it to ImageModel and receives an ImageResponse. This is a dedicated API for image creation tasks; ChatModel's Prompt is for text or multimodal conversations and does not replace ImagePrompt when calling an image generation model.

## 1. Where Does ImagePrompt Fit in Spring AI?

Spring AI provides a dedicated abstraction for image generation models:

- ImageModel: the interface that executes image generation calls.
- ImagePrompt: the request containing image instructions and options.
- ImageMessage: a text instruction segment, which may have a weight if supported by the model.
- ImageOptions: common options such as model, number of images, width, height, and response format.
- ImageResponse: the response that may contain multiple image results and metadata.
- ImageGeneration: a specific generated image result.
- Image: the output image data, typically having a URL or Base64 string depending on the provider and response format.

~~~mermaid
flowchart TD
    A["Image request description"] --> B["ImagePrompt"]
    C["ImageOptions"] --> B
    B --> D["ImageModel.call"]
    D --> E["Provider / image generation model"]
    E --> F["ImageResponse"]
    F --> G["ImageGeneration"]
    G --> H["Image: URL or Base64"]
    F --> I["Response metadata"]
~~~

In Spring AI 1.1.x, ImageModel has a call(ImagePrompt) method that returns an ImageResponse. An ImagePrompt can be created from an instruction string, a single ImageMessage, or a list of ImageMessage objects, along with ImageOptions if needed. API details and builder names may change across Spring AI versions; code examples in this article prioritize the common 1.x API style and note where differences exist.

## 2. What Should a Good Image Request Answer?

Before writing a prompt, identify what the image will be used for and what the viewer needs to see. You can break the request down into the following components:

| Component | Question to Answer | Example |
|---|---|---|
| Subject | What is the main object? | A stainless steel insulated bottle |
| Identifying features | Which details must appear accurately? | Navy blue body, black lid, small carrying loop |
| Action/state | What is the subject doing or in what state? | Standing upright on a tabletop, light steam rising above |
| Setting | Where does the scene take place? | Light wood table in a minimalist kitchen |
| Composition | Where is the subject placed, how much frame does it fill? | Product in the right third, leaving empty space on the left |
| Viewpoint | Where is the camera looking from? | Eye-level three-quarter angle |
| Lighting | Where does the light come from and what is its quality? | Soft window light from the left |
| Palette | What are the main color tones? | Navy blue, cream, and light wood |
| Style/medium | What does the image look like? | Realistic product advertising photo, studio style |
| Intended use | Where will the image appear? | E-commerce homepage banner |
| Constraints | What should be avoided or preserved? | No people, no watermark, no fake logos added |

Not every prompt needs every item. A concept illustration might only need subject, setting, and style. Product photos or promotional banners often also need composition, aspect ratio, brand colors, and negative space for UI elements.

## 3. Structured Prompt Formula

An easy-to-use structure is:

1. **Main subject:** state the specific object, avoiding overly generic nouns.
2. **Important attributes:** material, shape, color, quantity, and identifying details.
3. **Action or state:** describe what the subject is doing.
4. **Setting:** describe the environment and any required secondary objects.
5. **Composition and viewpoint:** specify subject placement, negative space, shot size, and camera angle.
6. **Style and visual medium:** photograph, vector illustration, watercolor painting, 3D render, or another style.
7. **Lighting and colors:** light direction, contrast, and color palette.
8. **Purpose and constraints:** aspect ratio, where it will be used, and elements to avoid.

Template example:

~~~text
Create a [image type] of [subject and attributes].
The subject is [action/state] in [setting].
Composition: [subject placement, viewpoint, negative space].
Style: [medium/style].
Lighting: [light source, softness, direction].
Color palette: [dominant colors].
Intended use: [banner, product photo, article illustration...].
Constraints: [required details and elements to avoid].
~~~

This order helps the model recognize the most important information first, then handle style and secondary details. Avoid piling up synonymous adjectives if they do not clarify the desired output.

## 4. Turning Vague Requests into Specific Descriptions

Compare two ways of writing:

**Vague**

~~~text
Create a photo of a nice, modern, and luxurious watch.
~~~

**More Specific**

~~~text
Create a product advertising photo for a minimalist wristwatch.
Round ivory-white dial, thin silver steel case, dark brown leather strap,
three slender hands, and no oversized numerals.
The watch is resting slightly tilted on a cream-colored stone block.
Close-up shot at a three-quarter angle, product centered in the frame.
Soft studio lighting from the upper left, gentle cast shadow.
High-end realistic product photography style, cream and brown palette.
Clean background, no people, no watermark, no added text.
~~~

The second version tells the model the exact object, materials, viewing angle, lighting, and unwanted elements. However, a detailed prompt does not guarantee every trait will be reproduced with absolute precision; you must inspect and evaluate the output image.

## 5. Examples by Use Case

### 5.1. Product Photo for an Online Store

~~~text
E-commerce product photograph: a small cylindrical Bluetooth speaker,
charcoal gray fabric cover, rounded top and bottom edges, and a short black strap.
Speaker standing upright on a matte white tabletop, very light gray studio backdrop.
Eye-level three-quarter angle, entire product visible within the frame.
Evenly diffused lighting, soft shadow underneath the product.
Clean, realistic catalog photography style, no distracting props.
No brand labels, text, watermarks, or undescribed accessories added.
~~~

### 5.2. Homepage Banner

~~~text
Create a horizontal banner for an outdoor gear store.
Subject is a moss-green trekking backpack resting on a rock
in the foreground; misty mountain ranges in the early morning behind.
Place the backpack in the right third, leaving sky and minimal background
on the left half so the UI can place a headline.
Warm sunrise light, light mist, realistic travel advertising photo style.
Palette of moss green, slate blue, and pale gold.
Do not display text, logos, or watermarks.
~~~

### 5.3. Technical Article Illustration

~~~text
Editorial illustration of AI application architecture.
An engineer observing a diagram of abstract service blocks on a screen,
with no readable text inside the diagram.
Flat layout, clearly spaced blocks, simple connecting lines.
Modern editorial vector style, clean geometry, minimal detail.
Blue, light purple, and white background color palette.
Horizontal aspect ratio, suitable as an article header image.
Do not use brand logos or watermarks.
~~~

### 5.4. Lifestyle Photo

~~~text
Lifestyle photograph of a person reading a book by a window
in a quiet coffee shop in the morning.
Medium shot, subject viewed in profile, face not filling
the entire image; wooden table and coffee cup softly visible in the foreground.
Soft natural window light, warm tones, and low contrast.
Candid, natural documentary photography style, not overly posed.
No text or watermarks.
~~~

## 6. Describing Composition, Viewpoint, and Negative Space

Words like "nice", "balanced", or "professional" are usually not enough to control composition. Use specific spatial descriptions:

- **Placement:** centered, offset left, right third, near the bottom edge.
- **Shot size:** wide shot, medium shot, close-up, macro.
- **Viewpoint:** eye-level, top-down, low angle, three-quarter angle.
- **Negative space:** empty background area on the left for a headline; breathing room above the subject.
- **Scale relationship:** subject occupies about half the frame height; smaller props in the background.
- **Depth:** sharp foreground, softly blurred background; distinct spatial layers.

For example, instead of "place the product nicely on a background", write:

~~~text
The product is positioned in the right half of the frame, occupying about 45% of the width.
Keep the left half simple with a light background and enough empty space for a headline.
Three-quarter angle slightly from above; product in sharp focus, background softly blurred.
~~~

Aspect ratio and pixel dimensions are typically configured using ImageOptions, not just wording. The prompt describes the desired composition; options specify the output dimensions supported by the provider.

## 7. Describing Style, Lighting, and Colors

Style should be expressed with one primary aesthetic direction, avoiding mixing conflicting styles in the same request.

| Category | Example Keywords | When to Use |
|---|---|---|
| Photography | product photography, editorial photography, documentary | Products, lifestyle, people |
| Illustration | flat vector, editorial illustration, line art | Articles, infographic backgrounds, docs |
| Painting | watercolor, oil painting, gouache | Illustrative artwork and artistic content |
| 3D | clay render, low-poly 3D, photorealistic 3D render | Shapes, icons, and simulated scenes |
| Lighting | softbox, rim light, golden hour, diffused daylight | Controlling softness and light direction |
| Color | muted earth tones, pastel palette, monochrome | Maintaining visual consistency across a set |

A prompt can use English terminology if the model or provider responds better to those terms. However, there is no rule that every model understands English better than Vietnamese. Test with the actual model and keep the language consistent within the same evaluation set.

## 8. Writing Constraints and Negative Prompts

Constraints should state what to keep or avoid in clear language:

- "Only one product in the frame."
- "Do not add people or extra objects."
- "No text, watermarks, or fake logos."
- "Keep the background plain, without patterns."
- "Do not crop off the top or base of the product."

Some models support a dedicated negative prompt; others only accept a single overall instruction string. Therefore, do not assume every provider exposes a negativePrompt field.

Spring AI provides ImageMessage with text and weight. For models that support weights, positive or negative instructions can be passed via messages with different weights:

~~~java
import java.util.List;

import org.springframework.ai.image.ImageMessage;
import org.springframework.ai.image.ImagePrompt;

ImagePrompt prompt = new ImagePrompt(List.of(
    new ImageMessage(
        "A clean studio product photo of a navy blue insulated bottle",
        1.0f),
    new ImageMessage(
        "blurry, watermark, extra objects, cropped product",
        -0.5f)
));
~~~

The code snippet above illustrates the weight mechanism at the ImageMessage level; semantics and level of support depend on the model. A provider may ignore weights or not support negative phrasing in this form. For providers that only accept a single prompt string, express constraints directly in the description and check the model's documentation.

Do not include an overly long list of "must not have" items. Prioritize a few of the most critical defects; marginally relevant constraints can make the prompt confusing or conflict with the primary goal.

## 9. Creating an ImagePrompt in Spring AI

With Maven, add the provider starter and manage versions using the Spring AI BOM compatible with your project's Spring Boot version. Example using OpenAI:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

The API key should be configured via environment variables or a secret manager as shown in the next section. Once the provider starter is configured, Spring Boot can auto-create the ImageModel bean. The service only needs to inject this interface:

~~~java
package com.example.ai.image;

import org.springframework.ai.image.ImageModel;
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.stereotype.Service;

@Service
public class ProductImageService {

    private final ImageModel imageModel;

    public ProductImageService(ImageModel imageModel) {
        this.imageModel = imageModel;
    }

    public ImageResponse generateProductImage(String description) {
        ImagePrompt prompt = new ImagePrompt(description);
        return imageModel.call(prompt);
    }
}
~~~

ImagePrompt(String instructions) is the simple way to send a text description. When you need size, image count, or specific model options, pass ImageOptions to the constructor as well.

Example with OpenAI-specific options in Spring AI 1.1.x:

~~~java
import org.springframework.ai.image.ImagePrompt;
import org.springframework.ai.image.ImageResponse;
import org.springframework.ai.openai.OpenAiImageOptions;

ImagePrompt prompt = new ImagePrompt(
    """
    Studio product photo of a small ceramic coffee cup,
    matte ivory glaze, warm morning light, neutral beige background.
    Centered composition, clean catalog photography.
    """,
    OpenAiImageOptions.builder()
        .quality("hd")
        .N(1)
        .width(1024)
        .height(1024)
        .build()
);

ImageResponse response = imageModel.call(prompt);
~~~

In the Spring AI 1.1.x line, builders for some provider options use the method name N(1); the 2.x API may use n(1) and different properties. Check the exact starter/BOM version in use. Supported values for quality, width, height, image count, and model vary across providers and models; the example above is not a universal configuration for all image models. Specifically, the hd quality in the example is only valid for models/providers that support that quality level.

## 10. Configuring the Provider and ImageOptions

With the OpenAI starter, the API key should be read from an environment variable or secret manager. Configuration example:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      image:
        options:
          model: ${OPENAI_IMAGE_MODEL}
          n: 1
~~~

Starter artifacts and property prefixes may vary across Spring AI versions. The 1.0/1.1 line uses the OpenAI starter with the spring.ai.openai.image property group; newer lines add higher-level image model selection configuration to support multiple models. Follow the dependency management and guide for your exact version.

Common options:

| Option | Meaning | Notes |
|---|---|---|
| model | Image generation model | The model must be supported by the provider and authorized for use |
| n | Number of images to generate | Subject to model limits; some models only support one image per request |
| width, height | Image dimensions in pixels | Valid dimensions depend on the model |
| responseFormat | How results are returned, e.g. URL or Base64 | Not every provider supports the same formats |
| quality | Quality or detail level | Usually a provider/model-specific option |
| style | Provider-defined style | Not a free-form style name; must use valid values |

ImageOptions holds common properties portable across providers. Specific implementations like OpenAiImageOptions or StabilityAiImageOptions add provider-specific options. Using provider-specific options increases coupling to that provider, and switching providers may require code changes.

## 11. Reading ImageResponse and Extracting Output Images

ImageResponse can contain multiple ImageGeneration objects. getResult() retrieves the first result; getResults() returns the list of results. Each ImageGeneration contains an Image and its own metadata.

~~~java
import java.util.List;

import org.springframework.ai.image.Image;
import org.springframework.ai.image.ImageGeneration;
import org.springframework.ai.image.ImageResponse;

ImageResponse response = imageModel.call(prompt);

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Image model returned no images");
}

List<Image> images = response.getResults().stream()
    .map(ImageGeneration::getOutput)
    .toList();

for (Image image : images) {
    String url = image.getUrl();
    String base64 = image.getB64Json();
    // Choose how to store or distribute the image based on the response format.
}
~~~

getUrl() or getB64Json() may be null depending on the response format and provider. Check which field is actually populated before using it. If the provider returns a temporary URL, download and store the image in application-managed storage before the URL expires. If Base64 is returned, decode it safely, checking size and MIME type before writing to a file.

Avoid returning huge Base64 strings directly in JSON APIs if clients can receive images via controlled URLs. For sensitive or access-restricted images, use private storage and appropriately scoped signed/expiring URLs rather than unrestricted public URLs.

## 12. Iteratively Refining Prompts

The first prompt rarely hits every requirement precisely. Evaluate the image against defined criteria and adjust one group of factors at a time:

1. **Check the subject:** are the object, quantity, and identifying features accurate?
2. **Check the composition:** are subject placement, scale, and negative space right?
3. **Check the style:** does the image match the intended medium and use case?
4. **Check lighting/color:** is it close to the desired palette and mood?
5. **Check constraints:** are there fake text, watermarks, extra objects, or incorrect details?
6. **Refine the prompt:** add specific descriptions for the most important defect and rerun.

Example:

| Attempt | Observation | Adjustment |
|---|---|---|
| 1 | Product is accurate but centered in the image | Specify "placed in the right third" |
| 2 | Placement is right but background is too busy | Reduce props and describe a plain background |
| 3 | Background works but lighting is too harsh | Request soft diffused light and gentle shadows |

Do not change subject, style, viewpoint, colors, and options all at once, as it makes it hard to know which change improved the result. If the provider supports a seed, you can use it to compare variations under the same conditions; seed is not a portable option across all ImageModels and does not guarantee exact reproduction across model versions.

## 13. Limitations to Keep in Mind

**Text in images:** models may misspell words, distort characters, or generate illegible text. If the image requires exact titles, prices, specifications, or legal notices, generate the background image first and overlay text using graphics tools or the application UI.

**Logos and product branding:** models may misinterpret logos, trademarks, or design details. If accurate product visuals are required, use a workflow with reference images or compositing suited to the provider's capabilities; do not treat text descriptions as guarantees of product fidelity.

**Fine details:** fingers, accessories, object counts, label text, and repeated patterns can be rendered inaccurately. Inspect output images before publishing to a website or using them in official materials.

**Cross-image consistency:** the same prompt does not guarantee the exact same character, color tone, or camera angle across multiple calls. For cohesive image sets, keep the base prompt, color palette, and character/product description consistent, and use reference or seed features if the provider supports them.

## 14. Data Safety and Usage Rights

- Do not include personal data, internal documents, or customer photos in prompts without proper legal basis and authorization.
- Do not log API keys, URLs containing tokens, or sensitive Base64 image data.
- Verify usage rights for trademarks, logos, reference images, and user-uploaded content.
- Route generated images through appropriate moderation and review before publishing, especially for advertising or product-depicting visuals.
- Store model, prompt version, options, and generation timestamp if traceability is needed; avoid storing unnecessary sensitive input data.

A prompt only describes the visual goal. It does not replace verifying data usage rights, content moderation, or output quality review.

## 15. Testing Prompts and the Image Generation Flow

Do not test only whether the API returns an object. Testing can be divided into layers:

| Layer | What to Verify | How to Test |
|---|---|---|
| Prompt construction | Description includes required subject, composition, and constraints | Unit test prompt builder function or template |
| Options | Model, image count, dimensions, and format are set properly | Unit test options configuration |
| Provider integration | Credentials, endpoint, and model work | Controlled integration test |
| Response handling | Results exist, URL/Base64 handled properly | Unit test with sample ImageResponse |
| Visual quality | Image meets content and layout goals | Manual review or evaluation criteria set |

Example of extracting prompt creation into a testable method:

~~~java
public final class ProductImagePromptFactory {

    private ProductImagePromptFactory() {
    }

    public static String create(String productName, String visualDetails) {
        if (productName == null || productName.isBlank()) {
            throw new IllegalArgumentException("productName must not be blank");
        }
        if (visualDetails == null || visualDetails.isBlank()) {
            throw new IllegalArgumentException("visualDetails must not be blank");
        }

        return """
            Create a clean e-commerce product photograph of %s.
            Product details: %s.
            Use a neutral studio background, soft diffused lighting,
            a three-quarter view, and leave clear space around the product.
            Do not add text, a logo, a watermark, or unrelated objects.
            """.formatted(productName.trim(), visualDetails.trim());
    }
}
~~~

Unit tests can verify that the prompt includes all required components and rejects blank inputs. Integration tests against a real provider can incur costs; tag them separately, limit image counts, and run them intentionally. Quality evaluation should use a rubric such as subject accuracy, composition, style, color, and defect count, rather than comparing image files by hash.

## 16. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Image has wrong subject | Prompt uses generic terms or has competing subjects | Explicitly state main subject and identifying traits |
| Undesired composition | Only style is described without placement/viewpoint | Specify placement, shot size, and negative space |
| Fake text appears | Model spontaneously adds characters or labels | Explicitly forbid text; overlay exact text via code afterward |
| Negative prompt has no effect | Provider/model lacks negative weight or negative field support | Check provider capabilities and move constraints into main prompt |
| Dimensions rejected | Width/height outside supported set | Check model and options documentation |
| Neither URL nor Base64 present | Different response format or provider returns another format | Inspect both fields and metadata |
| Image URL no longer accessible | Provider-issued URL expired | Download and store image in application storage promptly |
| Multiple images inconsistent | Natural variation on each generation | Standardize prompt, options, and use reference/seed if supported |

## 17. Pre-Send ImagePrompt Checklist

- [ ] Identify intended use and audience for the image.
- [ ] Describe the subject and key identifying features.
- [ ] Specify action/state and setting.
- [ ] Define composition, viewpoint, shot size, and negative space.
- [ ] Choose one consistent style, lighting, and color palette direction.
- [ ] Clearly state key constraints; verify whether the model supports negative prompts.
- [ ] Configure model, image count, dimensions, and response format using ImageOptions.
- [ ] Verify the provider/model supports the selected options.
- [ ] Inspect ImageResponse, URL/Base64, and store images securely.
- [ ] Review quality, content, and usage rights before publishing.

## References

- [Spring AI — Image Model API](https://docs.spring.io/spring-ai/reference/api/imageclient.html)
- [Spring AI 1.1.x API — ImagePrompt](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/image/ImagePrompt.html)
- [Spring AI 1.1.x API — ImageMessage](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/image/ImageMessage.html)
- [Spring AI — OpenAI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/openai-image.html)
- [Spring AI — Stability AI Image Generation](https://docs.spring.io/spring-ai/reference/api/image/stabilityai-image.html)
