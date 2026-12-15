# Creating Variants with BaseMultiResolutionImage (Java 9+)

## 1. Why Are Multiple Variants of the Same Graphic Needed?

In a Java Desktop (AWT/Swing) application, an icon may be drawn at a logical size of **64 × 64** yet appear on displays with pixel scale factors of **100%, 200%, or 300%**. At 200% scaling, an area of 64 × 64 drawing units may require roughly **128 × 128 physical pixels**. If the program only possesses a 64 × 64 raster image and scales it up, curves, text, and edges can become blurry.

A **multi-resolution image** groups multiple raster images representing **the same content**, each at a different pixel size, into **a single `Image` object**. The renderer can then pick the variant suited to the destination size and coordinate transform when displaying it.

Example:

```text
Same "circle in a rounded square" icon:
    64 × 64 px   ──► 1× variant
   128 × 128 px  ──► 2× variant
   192 × 192 px  ──► 3× variant
          │
          ▼
new BaseMultiResolutionImage(icon1x, icon2x, icon3x)
          │
          ├── getResolutionVariant(64, 64)   → icon1x
          ├── getResolutionVariant(100, 120) → icon2x
          └── getResolutionVariant(160, 160) → icon3x
```

In Java 9 and later, `java.awt.image.BaseMultiResolutionImage` is a built-in implementation for doing this. The API remains present in modern Java SE and fits whenever you work directly with images for AWT/Swing or a rendering pipeline using `java.awt.Image`.

**Responsibility boundary:** `BaseMultiResolutionImage` **does not automatically generate** 1×/2×/3× versions. You must prepare each image (loading from resources or drawing at the target resolution); this class only **aggregates, manages, and selects** variants. To produce sharp images at larger sizes, export each variant from vector artwork or re-render its details at that resolution.

## 2. Related Types and Methods

| Component | Role |
|---|---|
| `java.awt.Image` | Base class for image objects; can be passed to many `Graphics.drawImage(...)` methods. |
| `java.awt.image.BufferedImage` | In-memory bitmap image with known dimensions; convenient for creating each variant and drawing via `Graphics2D`. |
| `java.awt.image.MultiResolutionImage` | Interface describing an image with multiple variants; declares `getResolutionVariants()` and `getResolutionVariant(width, height)`. |
| `java.awt.image.AbstractMultiResolutionImage` | Base class supplying partial `Image` behavior so subclasses can define custom variant sources. |
| `java.awt.image.BaseMultiResolutionImage` | Concrete implementation backed by a supplied `Image` array with a clear variant selection algorithm. |
| `java.awt.Graphics2D` | 2D rendering context capable of drawing a `MultiResolutionImage`, factoring in target size and coordinate transforms. |

Type hierarchy:

```text
java.awt.Image
└── AbstractMultiResolutionImage
    └── BaseMultiResolutionImage
          implements MultiResolutionImage
```

`BaseMultiResolutionImage` has been available since **Java 9**, provided in the **`java.desktop`** module. If your application uses `module-info.java`, the application module must declare `requires java.desktop;`. For standard Java programs running on the classpath, simply import the class as shown in the examples.

## 3. Preparing 1×, 2×, 3× Variants Properly

Suppose an icon has a designed UI size of **64 × 64**:

| Sample display scale | Image size to prepare | Purpose |
|---|---:|---|
| 1× | 64 × 64 px | Suitable for a 64 × 64 pixel area |
| 2× | 128 × 128 px | Suitable when a 64 × 64 area maps to ~128 × 128 physical pixels |
| 3× | 192 × 192 px | Suitable for a 3× scaled display area |

**Ensure the images:**

1. Share the same content, shape, colors, and layout; each variant represents **one logical graphic**, not three different icons.
2. Maintain the same aspect ratio—for instance, all square. If the base graphic is 64 × 32, the corresponding 2× and 3× versions should typically be 128 × 64 and 192 × 96.
3. Have genuine sharpness at each version's dimensions. **Upscaling a small image and saving it as a larger image does not create new detail**.
4. Are **ordered in ascending size** when passed to `BaseMultiResolutionImage`: each subsequent image should have both greater width and greater height than the previous one.
5. If transparency is needed, use an image format with alpha, such as `BufferedImage.TYPE_INT_ARGB` or a PNG with an alpha channel.

Images can be loaded from three PNG files exported by a design team, or rendered directly using `Graphics2D`. This lesson uses the second approach so the example runs without external resource dependencies.

## 4. Constructing BaseMultiResolutionImage with Two Constructors

### Default constructor: the first image is the base image

```java
BufferedImage icon1x = /* 64x64 image created or loaded */;
BufferedImage icon2x = /* 128x128 image created or loaded */;
BufferedImage icon3x = /* 192x192 image created or loaded */;

BaseMultiResolutionImage image =
        new BaseMultiResolutionImage(icon1x, icon2x, icon3x);
```

**This is an illustrative snippet**; the image variables must be initialized beforehand. In the `BaseMultiResolutionImage(Image... resolutionVariants)` constructor:

- Arguments are `Image` instances, recommended in smallest-to-largest order.
- The **first element** is the **base image**.
- `getWidth(null)` and `getHeight(null)` on the wrapper return the base image's dimensions; in this example, **64 × 64**.
- All variants remain available for selection via `getResolutionVariant(...)`.

"Base image" refers to the image representing the default size of the `Image` object. It does **not** mean the variant selection method always starts searching from the base image; the selection algorithm still scans the **variants array from the start**.

### Constructor specifying the base image by index

```java
BaseMultiResolutionImage image =
        new BaseMultiResolutionImage(
                1, icon1x, icon2x, icon3x);
```

This is also an illustrative snippet. The `BaseMultiResolutionImage(int baseImageIndex, Image... resolutionVariants)` constructor uses a **zero-based index**:

- Index `0` → base = `icon1x` (64 × 64).
- Index `1` → base = `icon2x` (128 × 128).
- Index `2` → base = `icon3x` (192 × 192).

With index `1`, `image.getWidth(null)` returns `128`, yet `image.getResolutionVariant(64, 64)` **can still select `icon1x`**. Specifying the base primarily affects the default dimensions and the `Image` methods that the superclass delegates to the base image.

**Constructor constraints:**

- `null` or empty array → `IllegalArgumentException`.
- Any `null` image element → `NullPointerException`.
- Negative `baseImageIndex` or greater than/equal to the variant count → `IndexOutOfBoundsException`.
- An unsorted array **does not necessarily throw an exception**, but can result in suboptimal variant selection.

Do not treat the absence of a sorting exception as proof that image selection is correct.

## 5. Variant Selection Algorithm in BaseMultiResolutionImage

The method:

```java
Image candidate =
        image.getResolutionVariant(120.0, 120.0);
```

Accepts **target dimensions in pixels**. The `BaseMultiResolutionImage` implementation scans the array in the exact order provided and returns the **first image large enough in both width and height**:

```text
for (each variant in provided order):
    if (width >= requestedWidth &&
        height >= requestedHeight):
        return that variant
return the last variant
```

This is **explanatory pseudocode**, not runnable Java. For the `64², 128², 192²` image set:

| Requested target size | Returned variant | Reason |
|---|---|---|
| 32 × 32 | 64 × 64 | First image is already large enough |
| 64 × 64 | 64 × 64 | Exact match |
| 65 × 65 | 128 × 128 | 64 × 64 is too small |
| 100 × 120 | 128 × 128 | Both 128 dimensions are ≥ requested |
| 130 × 120 | 192 × 192 | Width 130 exceeds 128 |
| 192 × 192 | 192 × 192 | Exact match |
| 300 × 300 | 192 × 192 | No variant is large enough → returns the **last image** |

Two easy-to-miss points:

- **Falling short in just one dimension** disqualifies an image; area or average side length is not used to decide.
- Returning the last variant when none is large enough **does not mean it is sharp enough**; the renderer will still have to upscale if the target size exceeds the largest image.

Per the `MultiResolutionImage` contract, requested width and height **must be finite values greater than 0**. `0`, negative numbers, `Double.NaN`, and infinity are invalid and result in `IllegalArgumentException`.

The `getResolutionVariants()` method returns a list of variant images; the list is non-empty. Because the return type only guarantees a readable list, **do not rely on mutating that list** and do not treat mutating the stored array or objects as a reconfiguration mechanism.

## 6. Complete Java 17+ Example: Rendering Three Variants and Testing the Algorithm

This program requires no PNG files, server, or GUI window. It creates three `BufferedImage` instances with **the same graphic pattern**, rendering each version **directly at its native resolution**; it then wraps them in a `BaseMultiResolutionImage` and observes the selection results.

Create the file **`ResolutionVariantsExample.java`**:

```java
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.Image;
import java.awt.RenderingHints;
import java.awt.image.BaseMultiResolutionImage;
import java.awt.image.BufferedImage;

public class ResolutionVariantsExample {

    private static BufferedImage renderIcon(int size) {
        BufferedImage result = new BufferedImage(
                size, size, BufferedImage.TYPE_INT_ARGB);
        Graphics2D g = result.createGraphics();

        try {
            g.setRenderingHint(
                    RenderingHints.KEY_ANTIALIASING,
                    RenderingHints.VALUE_ANTIALIAS_ON);

            g.setColor(new Color(25, 118, 210));
            g.fillRoundRect(0, 0, size, size,
                    size / 4, size / 4);

            g.setColor(Color.WHITE);
            g.fillOval(size / 4, size / 4,
                    size / 2, size / 2);
        } finally {
            g.dispose();
        }

        return result;
    }

    private static void show(
            BaseMultiResolutionImage icon, int w, int h) {
        Image best = icon.getResolutionVariant(w, h);
        System.out.printf(
                "%dx%d -> %dx%d%n",
                w, h, best.getWidth(null), best.getHeight(null));
    }

    public static void main(String[] args) {
        BufferedImage one = renderIcon(64);
        BufferedImage two = renderIcon(128);
        BufferedImage three = renderIcon(192);

        BaseMultiResolutionImage icon =
                new BaseMultiResolutionImage(one, two, three);

        System.out.printf(
                "base = %dx%d%n",
                icon.getWidth(null), icon.getHeight(null));
        System.out.println(
                "variants = " + icon.getResolutionVariants().size());

        show(icon, 64, 64);
        show(icon, 65, 65);
        show(icon, 100, 120);
        show(icon, 130, 120);
        show(icon, 300, 300);

        BaseMultiResolutionImage baseTwo =
                new BaseMultiResolutionImage(1, one, two, three);

        System.out.printf(
                "base index 1 = %dx%d%n",
                baseTwo.getWidth(null), baseTwo.getHeight(null));
        show(baseTwo, 64, 64);
    }
}
```

Compile and run commands:

```bash
javac --release 17 -encoding UTF-8 ResolutionVariantsExample.java
java ResolutionVariantsExample
```

**Stdout:**

```text
base = 64x64
variants = 3
64x64 -> 64x64
65x65 -> 128x128
100x120 -> 128x128
130x120 -> 192x192
300x300 -> 192x192
base index 1 = 128x128
64x64 -> 64x64
```

This example has been verified on a modern JDK with the same algorithm. It works even in a **headless** environment because it only creates and draws onto `BufferedImage` instances in memory without opening an AWT/Swing window.

### Step-by-step explanation

1. `renderIcon(64)`, `renderIcon(128)`, and `renderIcon(192)` each **re-draw the same pattern** of a blue rounded square and a white circle; thus, the three bitmaps have geometric details built directly at their respective resolutions.
2. `BufferedImage.TYPE_INT_ARGB` supports alpha; suitable for icons with transparent backgrounds if your graphic needs one.
3. `RenderingHints.KEY_ANTIALIASING` requests smoother curves when drawing shapes. It does **not** substitute for providing high-resolution variants.
4. `Graphics2D.dispose()` releases the graphics context's resources; you do not close a `BufferedImage` like a stream.
5. `getResolutionVariants().size()` is `3` because the wrapper holds three images.
6. `baseTwo` has a 128 × 128 base image, yet `getResolutionVariant(64, 64)` still picks the first element, 64 × 64. This proves **base index and variant lookup order are separate concerns**.

## 7. Using a Multi-Resolution Image in AWT/Swing

A `BaseMultiResolutionImage` instance is also an `Image`, so it can be passed into image-drawing APIs:

```java
// SNIPPET: icon is the BaseMultiResolutionImage created in section 6.
// g is a Graphics instance provided by the AWT/Swing painting mechanism.
g.drawImage(icon, 0, 0, 64, 64, null);
```

For rendering paths that support `MultiResolutionImage`, `Graphics.drawImage(...)` overloads consult an appropriate variant for the draw call. When a device coordinate transform (**HiDPI**) is active, the actual target size may be larger than the drawing units seen by the programmer.

For example, if a logical 64 × 64 area is drawn in a context with `Graphics2D.scale(2, 2)`, the destination region may correspond to roughly 128 × 128 bitmap pixels. The 2× image gets a chance to be selected, avoiding upscaling the 1× image. **Actual variant selection depends on the draw call, coordinate transform, and graphics pipeline**; do not deduce that every environment picks the exact same image solely from the reported DPI scale.

An example of test-drawing onto an in-memory destination image:

```java
// SNIPPET, placed inside a method that has the icon variable from section 6.
BufferedImage canvas = new BufferedImage(
        128, 128, BufferedImage.TYPE_INT_ARGB);
Graphics2D g = canvas.createGraphics();

try {
    g.scale(2.0, 2.0);
    g.drawImage(icon, 0, 0, 64, 64, null);
} finally {
    g.dispose();
}
```

This illustrative snippet creates a 128 × 128 image in memory without opening a window. The result can be inspected visually or saved as PNG via `ImageIO.write(canvas, "png", outputFile)` if the caller provides `outputFile`.

### Swing with ImageIcon

In a Swing application, the same image object can be used to create an icon:

```java
// SNIPPET: image is a BaseMultiResolutionImage with a 64x64 base.
ImageIcon icon = new ImageIcon(image);
JLabel label = new JLabel(icon);
```

Import `javax.swing.ImageIcon` and `javax.swing.JLabel`. On compatible display systems, the `ImageIcon`/AWT rendering path can use a high-resolution variant when the render scale calls for it. However, component dimensions and layout are typically computed from the **base image**, so choose a base image whose dimensions match the logical size you want displayed. If you draw manually in `paintComponent`, follow Swing's painting lifecycle and perform UI updates on the **Event Dispatch Thread (EDT)**.

**Do not call `getResolutionVariant(128, 128)` and permanently attach the returned image to a `JLabel` if your goal is automatic adaptation when moving windows between displays of different DPIs.** Doing so turns a specific variant into an ordinary image; keeping the `BaseMultiResolutionImage` wrapper allows the renderer to pick on each paint.

## 8. Building Variants from Existing PNG Files

In a real project, a design team might export files like:

```text
src/main/resources/icons/
├── action.png       (64x64)
├── action@2x.png    (128x128)
└── action@3x.png    (192x192)
```

Load the images from classpath resources and combine them:

```java
// SNIPPET: assumes three resources exist on the classpath.
BufferedImage a = ImageIO.read(
        MyView.class.getResource("/icons/action.png"));
BufferedImage b = ImageIO.read(
        MyView.class.getResource("/icons/action@2x.png"));
BufferedImage c = ImageIO.read(
        MyView.class.getResource("/icons/action@3x.png"));

BaseMultiResolutionImage image =
        new BaseMultiResolutionImage(a, b, c);
```

This is a **code snippet** where `MyView.class` stands for your real application class; import `javax.imageio.ImageIO`, `java.awt.image.BufferedImage`, and `java.awt.image.BaseMultiResolutionImage`, and handle `IOException` as well as missing resources. In a modular application, resources are also subject to packaging rules and module encapsulation/accessibility.

**Validate data on load:** If `getResource(...)` returns `null`, report a clear path error before attempting to read. `ImageIO.read(...)` can also return `null` if no suitable decoder is found. Any `null` image causes the `BaseMultiResolutionImage` constructor to throw `NullPointerException`; do not let this happen silently.

Additionally, variants do not all have to be `BufferedImage`. The constructor accepts general `Image` objects, though using fully loaded images with known dimensions makes selection, display, and testing more predictable.

## 9. When Manual Variant Selection Is Needed

In regular AWT/Swing code, you can pass the wrapper to `Graphics.drawImage` and let the pipeline handle it. However, when exporting images, generating thumbnails at a specific size, or handing off to a library that **only understands `BufferedImage`**, manual variant selection is useful:

```java
// SNIPPET: icon is a prepared BaseMultiResolutionImage.
Image selected = icon.getResolutionVariant(150, 150);

if (!(selected instanceof BufferedImage selectedBitmap)) {
    throw new IllegalStateException(
            "Selected variant is not a BufferedImage");
}

// selectedBitmap can be used in a pipeline requiring BufferedImage.
```

Pattern-matching `instanceof` syntax as above is supported in Java 17. The value `150 × 150` picks the `192 × 192` image in the earlier example. Verify the input size contract: the arguments are **target pixels to represent**, not a DPI multiplier by default.

When your goal is to export a PNG file of exactly **150 × 150**, you still need a **render/scale** step to produce a bitmap of those exact dimensions; `getResolutionVariant(150, 150)` only **returns the 192 × 192 source image**, not a newly created 150 × 150 bitmap.

## 10. Common Pitfalls and How to Fix Them

| Pitfall | Consequence and resolution |
|---|---|
| Passing only bitmaps upscaled from a 1× image | Higher-resolution images contain no extra detail; rebuild from vectors/shapes or export assets at native dimensions. |
| Placing the 3× image before the 1× image | The algorithm selects the **first element large enough**; 3× can be chosen even for small requests. Sort images from smallest to largest in both dimensions. |
| Only one dimension is large enough | For instance, 128 × 64 cannot satisfy a 100 × 100 request; both width and height must qualify. |
| Treating `baseImageIndex` as the search start index | Base index only selects the image representing default dimensions; variant lookup still checks elements in array order. |
| Assuming `null` is returned when no image is large enough | `BaseMultiResolutionImage` returns the **last** variant, so the image may be upscaled during rendering. |
| Passing `null`, an empty array, or an out-of-range index | Constructor throws `IllegalArgumentException`, `NullPointerException`, or `IndexOutOfBoundsException` depending on the case. |
| Calling `getResolutionVariant(0, 0)` or passing `NaN` | Invalid requested dimensions; pass finite values greater than 0. |
| Calling `image.getGraphics()` to draw onto the wrapper | `AbstractMultiResolutionImage.getGraphics()` throws `UnsupportedOperationException`. Draw into each `BufferedImage` before wrapping. |
| Expecting the wrapper to auto-generate 2×, 3× versions | This class does not synthesize new bitmaps; you must supply separate `Image` instances. |
| Mutating variant bitmaps after constructing the wrapper | The wrapper holds references to the images; mutating variant contents affects future results. Finish preparing images before sharing. |
| Extracting a single variant and hardcoding it into the UI | Loses automatic adaptation when render scale/HiDPI changes; pass the wrapper to a supporting pipeline. |
| Combining images with different aspect ratios | Can stretch or distort when drawn; keep content and aspect ratios consistent. |
| Providing too many huge variants per icon | Consumes memory and load time; prefer a few levels matching real devices and reuse image objects where possible. |

### Performance and quality notes

A `BufferedImage` of type `TYPE_INT_ARGB` stores 32-bit color pixels; the raw pixel data of a trio of 64², 128², and 192² images occupies roughly:

```text
(64² + 128² + 192²) × 4 bytes
= (4096 + 16384 + 36864) × 4
= 229376 bytes
≈ 224 KiB
```

This is only the **raw pixel data size**, excluding headers, metadata, Java object overhead, and memory managed by the graphics pipeline. Image size grows with the **square of the scale factor**, so only create resolution variants that are genuinely useful. Consider a shared cache for loaded icons when multiple UI components use the same resources.

## 11. Self-Check Questions

1. **Why is 64 × 64 not sharp enough on a 200% display?** Because the drawing area may need ~128 × 128 physical pixels; upscaling a 1× bitmap can lose clarity.
2. **Does `BaseMultiResolutionImage` automatically generate a 2× image?** No. It only groups and selects among `Image` instances you create or supply.
3. **Which image is selected for a 70 × 60 request when 64², 128², 192² are present?** 128 × 128; 64 × 64 is too narrow in width.
4. **What if 400 × 400 is requested?** The last element, 192 × 192, is selected; the renderer has to upscale if displayed larger.
5. **If `new BaseMultiResolutionImage(1, a64, b128, c192)` is used, what does `getWidth(null)` return?** 128, because the base image is `b128`.
6. **In that case, which image does `getResolutionVariant(64,64)` return?** `a64`, because the selection algorithm does not start at the base index.
7. **When should you use `Graphics2D.drawImage(wrapper, ...)`?** When rendering in a pipeline supporting `MultiResolutionImage` and letting the environment choose an appropriate variant.
8. **Why can't you edit the wrapper via `getGraphics()`?** It is not a bitmap canvas; the superclass implements that method to throw `UnsupportedOperationException`.
9. **If you want an exported PNG of exactly 150 × 150, is `getResolutionVariant(150,150)` enough?** No. It fetches a suitable source image; getting an exact 150 × 150 file still requires rendering or scaling to a destination bitmap.

## Current API References

- [`BaseMultiResolutionImage` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/image/BaseMultiResolutionImage.html)
- [`MultiResolutionImage` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/image/MultiResolutionImage.html)
- [`AbstractMultiResolutionImage` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/image/AbstractMultiResolutionImage.html)
- [`Graphics2D` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/Graphics2D.html)
- [`BufferedImage` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/image/BufferedImage.html)
- [JEP 251 — Multi-Resolution Images](https://openjdk.org/jeps/251)
