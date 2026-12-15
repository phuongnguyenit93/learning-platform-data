# Multi-Resolution Images via MultiResolutionImage in Java

## 1. Objectives

When displaying an AWT/Swing UI on a HiDPI screen, an icon that only has a 24×24 pixel raster image can be scaled up to serve a 150% or 200% display and become blurry. Conversely, directly using a 48×48 file as a "48 UI-unit" icon makes the icon twice as large as intended. `java.awt.image.MultiResolutionImage` solves this by **combining multiple raster images of the same graphic at different resolutions into a single logical image**, so the rendering system can select an appropriate image.

After this lesson, you will be able to:

- Distinguish **logical size** (logical/user-space size), **source image pixel resolution**, and **device pixels** on a HiDPI display.
- Use `MultiResolutionImage`, `BaseMultiResolutionImage`, and `AbstractMultiResolutionImage` in their proper roles.
- Explain when `getResolutionVariant(width, height)` returns the 1×, 2×, 3×, or largest available image.
- Draw a logical image using `Graphics2D.drawImage`, and understand resolution variant selection rules and related `RenderingHints`.
- Load raster assets for Swing explicitly and test independently of whether a physical display is present.
- Recognize common errors related to scaling, image ordering, raster quality, memory, and multi-monitor environments.

**Java version:** `MultiResolutionImage`, `AbstractMultiResolutionImage`, and `BaseMultiResolutionImage` are public APIs of the `java.desktop` module since Java 9 and remain available in modern Java. The examples run on JDK 17+; they do not use internal APIs or rely on mechanisms that only existed in older Java versions. This API serves **Java AWT/Swing and Java2D image processing**, not web browsers.

## 2. One Logical Image, Multiple Rasters

Suppose an application wants an icon with a logical size of **24×24**:

| Asset | Pixel dimensions in file | Purpose |
| --- | --- | --- |
| `save.png` (1×) | 24×24 | Base version, suitable for requests around 24×24 destination pixels |
| `save@2x.png` (2×) | 48×48 | Preserves detail when the drawing area needs around 48×48 pixels |
| `save@3x.png` (3×) | 72×72 | Serves higher magnification levels |

Example of a common conversion when an icon has a width of 24 user-space units:

```text
UI size: 24 × 24 units (logical/user space)
                 |
                 +-- scale 1.00 -> ~24 × 24 device pixels -> 1× image
                 |
                 +-- scale 1.50 -> ~36 × 36 device pixels -> 2× image may be suitable
                 |
                 +-- scale 2.00 -> ~48 × 48 device pixels -> 2× image
                 |
                 +-- scale 2.50 -> ~60 × 60 device pixels -> 3× image
```

This is an intuitive model. On a real display, how Java2D selects an image also depends on the `Graphics2D` transform, the `drawImage` call form, rendering hints, DPI, and the implementation. Do not assume every 150% display is required to select the 2× image across every renderer. Test on the actual operating systems, JDKs, and devices you need to support.

**Key takeaway:** HiDPI does not change the icon design from 24 units to 48 units. It increases the number of **physical pixels** used to render the same logical object. A 2× asset has additional detail to reproduce a sharp graphic at a higher pixel count.

A 2× image must be a raster designed or re-exported at 2× resolution from a source with sufficient detail. If you only upscale a 24×24 image to 48×48 via interpolation, the missing detail will not magically recover.

## 3. Related APIs

### 3.1. `MultiResolutionImage` — the resolution selection contract

`MultiResolutionImage` is an interface in `java.awt.image` with two methods:

```java
Image getResolutionVariant(double destImageWidth, double destImageHeight);
List<Image> getResolutionVariants();
```

These are **illustrative API signatures**, not a standalone Java program.

- `getResolutionVariant(w, h)` accepts the **desired destination pixel dimensions**, then returns an `Image` deemed suitable by the implementation's policy. The two parameters have type `double` to support non-integer scaled sizes.
- `getResolutionVariants()` returns the list of available rasters. The list must contain at least one image, and many implementations return an **unmodifiable** list.
- `w` and `h` must be finite and **greater than 0**. Zero, negative, `NaN`, or infinite values must be rejected with `IllegalArgumentException` per the interface contract.

**An important detail about types:** `MultiResolutionImage` is an interface that **does not itself extend** `java.awt.Image`. An object usable with `Graphics.drawImage(Image, ...)` must also be an `Image`; the built-in classes `BaseMultiResolutionImage` and `AbstractMultiResolutionImage` both extend `Image` and implement the interface.

```java
BaseMultiResolutionImage image = new BaseMultiResolutionImage(oneX, twoX);
MultiResolutionImage variants = image; // Access the variants contract
graphics.drawImage(image, 0, 0, 24, 24, null); // Pass as Image type
```

This illustrative snippet assumes `oneX`/`twoX` are loaded images and `graphics` is a valid `Graphics2D`.

### 3.2. `BaseMultiResolutionImage` — for a pre-existing set of raster images

`BaseMultiResolutionImage` is the built-in implementation backed by an `Image` array. For most cases with a 1×/2×/3× icon, you simply need:

```java
Image icon = new BaseMultiResolutionImage(image1x, image2x, image3x);
```

The images must be non-null, the array must have at least one element, and it should be ordered in ascending order by **both width and height**. According to `BaseMultiResolutionImage`'s algorithm:

1. Iterate through the images in array order.
2. Return the **first** image with **width >= destImageWidth** **and height >= destImageHeight**.
3. If no image satisfies both dimensions, return the **last image**.

Example with [24×24, 48×48, 72×72]:

| Manual call | Selected image | Reason |
| --- | --- | --- |
| `getResolutionVariant(24, 24)` | 24×24 | First image satisfies both dimensions |
| `getResolutionVariant(36, 36)` | 48×48 | 24 is smaller than requested; 48 suffices |
| `getResolutionVariant(48, 48)` | 48×48 | Exact match |
| `getResolutionVariant(60, 60)` | 72×72 | The 3× image is the first sufficient one |
| `getResolutionVariant(90, 90)` | 72×72 | No image is large enough; falls back to the last image |

In case you need to specify a **base image** other than the first element, the class also provides a constructor taking `baseImageIndex`. `getWidth(null)` and `getHeight(null)` on the `BaseMultiResolutionImage` correspond to the base image, not the dimensions of the largest variant. With the `Image...` constructor in the example, the base image is the first element.

Do not rely on a "nearest match" rule by absolute distance; `BaseMultiResolutionImage` selects the first image **no smaller than the requested size in both dimensions**, then falls back to the last image.

### 3.3. `AbstractMultiResolutionImage` — when a custom policy is needed

`AbstractMultiResolutionImage` provides default implementations for many `Image` methods, delegating dimensions and related information to `getBaseImage()`. You only need to extend this class yourself if your image set requires a custom selection rule, lazy loading, or on-demand variant generation. In that case, the subclass provides:

- `protected Image getBaseImage()`;
- `Image getResolutionVariant(double w, double h)`;
- `List<Image> getResolutionVariants()`.

Do not implement a custom subclass if a list of rasters sorted in ascending order already satisfies your requirements: `BaseMultiResolutionImage` is simpler and easier to verify.

## 4. Resource Lifecycle and Image Loading

### 4.1. `ImageIO.read` reads individual rasters, not variant sets

`ImageIO.read(...)` normally returns a single `BufferedImage` corresponding to the data read; it does not automatically infer that two differently named files represent variants of the same icon. When using 1×/2× assets, load **both files** and then construct a `BaseMultiResolutionImage`.

Example of classpath loading logic, assuming these resources exist:

- `src/main/resources/icons/save.png` — 24×24;
- `src/main/resources/icons/save@2x.png` — 48×48.

```java
URL lowUrl = Objects.requireNonNull(
        MyWindow.class.getResource("/icons/save.png"));
URL highUrl = Objects.requireNonNull(
        MyWindow.class.getResource("/icons/save@2x.png"));

BufferedImage low = ImageIO.read(lowUrl);
BufferedImage high = ImageIO.read(highUrl);
if (low == null || high == null) {
    throw new IOException("Unsupported or corrupt image resource");
}

Image multi = new BaseMultiResolutionImage(low, high);
JLabel label = new JLabel(new ImageIcon(multi));
```

**This is an integration snippet**, not a standalone program: `MyWindow` is your application class, and you need to import `java.net.URL`, `java.util.Objects`, `java.awt.Image`, `java.awt.image.BufferedImage`, `java.awt.image.BaseMultiResolutionImage`, `javax.imageio.ImageIO`, `javax.swing.ImageIcon`, `javax.swing.JLabel`, and `java.io.IOException`. Both resource files must actually exist. Load/decode images off the Event Dispatch Thread when I/O may be slow, then create/update Swing components on the EDT.

`ImageIcon` uses the base dimensions of the `Image` for layout. When Swing/Java2D paints, the variant selection mechanism can supply the raster appropriate for the device, while the icon retains its expected logical dimensions.

### 4.2. Avoid relying on platform-specific file naming conventions

Some platforms/toolkits can automatically recognize naming conventions for multi-resolution images when loaded via `Toolkit.getImage(...)`. **Do not treat this convention as guaranteed to be consistent across all operating systems/runtimes**. If the application requires reproducible and testable behavior, explicitly load the file list and construct `BaseMultiResolutionImage` yourself.

### 4.3. Preparing assets properly

- Use the **same layout and subject**, same transparent margins, and same content proportions across 1×/2×/3×. If 2× has different padding from 1×, the icon may "jump" when moved between displays.
- Provide genuine high-resolution raster versions; do not create a 2× version by upscaling 1× and expect it to look sharper.
- For transparent icons, use an image format supporting alpha, such as PNG decoded into a `BufferedImage` with alpha.
- Consider memory: one 24×24 RGBA image is roughly 2,304 pixel bytes; 48×48 is roughly 9,216 bytes; 72×72 is roughly 20,736 bytes, **excluding JVM object overhead and internal storage format**. Many icons or repeated loads can increase memory usage noticeably.
- When the same asset is reused many times, consider caching by resource identifier, with an appropriate release/cache policy when resources change.
- If images have different aspect ratios, selecting a "large enough" variant can still cause distortion, cropping, or alignment differences during drawing. Design all variants with the same aspect ratio.

## 5. Standalone Java 17+ Program, No Display Required

The following example creates three differently colored `BufferedImage` instances so you can clearly see which variant is chosen. **Red** represents 1×, **blue** represents 2×, and **green** represents 3×. The program checks the variant selection algorithm via the public API, then creates an in-memory `Graphics2D` and simulates 2× scaling.

Save the complete program as **`MultiResolutionDemo.java`**:

```java
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.Image;
import java.awt.RenderingHints;
import java.awt.image.BaseMultiResolutionImage;
import java.awt.image.BufferedImage;
import java.awt.image.MultiResolutionImage;

public class MultiResolutionDemo {
    public static void main(String[] args) {
        BufferedImage one = square(24, Color.RED);
        BufferedImage two = square(48, Color.BLUE);
        BufferedImage three = square(72, Color.GREEN);
        BaseMultiResolutionImage image =
                new BaseMultiResolutionImage(one, two, three);
        MultiResolutionImage variants = image;

        System.out.printf("Base: %dx%d%n",
                image.getWidth(null), image.getHeight(null));
        System.out.println("Variant count: " +
                variants.getResolutionVariants().size());

        printChoice(variants, 24, 24);
        printChoice(variants, 36, 36);
        printChoice(variants, 48, 48);
        printChoice(variants, 60, 60);
        printChoice(variants, 90, 90);

        BufferedImage canvas =
                new BufferedImage(48, 48, BufferedImage.TYPE_INT_ARGB);
        Graphics2D graphics = canvas.createGraphics();
        try {
            graphics.setRenderingHint(
                    RenderingHints.KEY_RESOLUTION_VARIANT,
                    RenderingHints.VALUE_RESOLUTION_VARIANT_SIZE_FIT);
            graphics.scale(2.0, 2.0);
            graphics.drawImage(image, 0, 0, 24, 24, null);
        } finally {
            graphics.dispose();
        }

        int pixel = canvas.getRGB(24, 24);
        System.out.println("Rendered at 2x: " +
                (pixel == Color.BLUE.getRGB() ? "BLUE" : "OTHER"));
    }

    static BufferedImage square(int side, Color color) {
        BufferedImage result =
                new BufferedImage(side, side, BufferedImage.TYPE_INT_ARGB);
        Graphics2D graphics = result.createGraphics();
        try {
            graphics.setColor(color);
            graphics.fillRect(0, 0, side, side);
        } finally {
            graphics.dispose();
        }
        return result;
    }

    static void printChoice(MultiResolutionImage image, int width, int height) {
        Image chosen = image.getResolutionVariant(width, height);
        System.out.printf("Request %dx%d -> %dx%d%n", width, height,
                chosen.getWidth(null), chosen.getHeight(null));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac -encoding UTF-8 MultiResolutionDemo.java
java -Djava.awt.headless=true MultiResolutionDemo
```

**Reference output** verified on OpenJDK 24, Java2D raster on `BufferedImage`:

```text
Base: 24x24
Variant count: 3
Request 24x24 -> 24x24
Request 36x36 -> 48x48
Request 48x48 -> 48x48
Request 60x60 -> 72x72
Request 90x90 -> 72x72
Rendered at 2x: BLUE
```

The five `Request` lines show deterministic behavior of `BaseMultiResolutionImage` with the three constructed images. The `Rendered at 2x` line reflects the Java2D result in the tested environment; **rendering hints are hints**, so the drawing policy on another implementation might yield `OTHER`. Always test automatic selection on the supported production platforms.

**Program explanation:**

1. `square(...)` creates a 24/48/72-pixel ARGB `BufferedImage`, fills it completely with a single color, and releases `Graphics2D` via `dispose()`.
2. `BaseMultiResolutionImage(one, two, three)` creates the logical image. `getWidth(null)` returns 24, the size of the base version.
3. `printChoice(...)` calls `getResolutionVariant` directly and prints the dimensions of the returned raster. It **does not draw**, so it does not depend on screen DPI.
4. `canvas` has actual raster dimensions of 48×48; `graphics.scale(2, 2)` maps the **24×24 user-space** drawing area to **48×48 destination pixels**.
5. `KEY_RESOLUTION_VARIANT = VALUE_RESOLUTION_VARIANT_SIZE_FIT` hints that variant selection should use DPI and the drawing transform. When the implementation honors this hint, the center pixel of the canvas is blue from the 2× variant.
6. The program needs no `JFrame` or physical monitor; it is well suited as a first example and as a basic capability test in CI.

**Do not copy `graphics.scale(2, 2)` into a Swing `paintComponent` as a default "HiDPI fix".** When painting onto a real window, `Graphics2D` already carries the device-dependent transform and Java2D policy. Adding another scale can cause the icon to be magnified twice. In this program, scaling only simulates a 2× display on an offscreen `BufferedImage` whose default transform is the identity transform.

## 6. Variant Selection Flow During Rendering

When you pass an `Image` that also implements `MultiResolutionImage` to `Graphics.drawImage(...)`, Java2D may query the implementation for the appropriate raster image to draw. General flow:

```text
Graphics2D.drawImage(multiImage, logicalRect)
                        |
                        v
        Consider transform + DPI + rendering hint
                        |
                        v
          Determine desired pixel dimensions
                        |
                        v
     MultiResolutionImage.getResolutionVariant(w, h)
                        |
                        v
         Select and scale variant into logicalRect
```

In practice, the chosen raster must be drawn into the **logical destination rectangle** requested by the application. Do not change a `JLabel` layout to 48×48 logical pixels just because the source image is 48×48 when the UI design specifies 24×24.

### Related RenderingHints

`RenderingHints.KEY_RESOLUTION_VARIANT` supports the following values (since Java 9):

| Value | Meaning |
| --- | --- |
| `VALUE_RESOLUTION_VARIANT_DEFAULT` | Implementation chooses a default heuristic, which may be platform-dependent |
| `VALUE_RESOLUTION_VARIANT_BASE` | Requests using the base-resolution image |
| `VALUE_RESOLUTION_VARIANT_DPI_FIT` | Selects based on the screen's DPI |
| `VALUE_RESOLUTION_VARIANT_SIZE_FIT` | Selects based on both DPI and the `Graphics2D` transform |

These are **hints**, not mandatory contracts that every renderer must support and handle identically. `RenderingHints.KEY_INTERPOLATION` (such as bilinear/bicubic) governs **pixel interpolation after a raster is chosen**, which is separate from **which raster is chosen**. A good interpolation hint cannot restore detail missing from a 1× source image.

One common point of confusion: `getResolutionVariant(36, 36)` is a **direct** call whose result follows `BaseMultiResolutionImage`'s algorithm. By contrast, `drawImage(...)` decides what dimensions to request based on context, and may pick different images across different rendering environments. Do not write rigid tests asserting that every `drawImage` method on every OS will definitely call `getResolutionVariant(36, 36)`.

## 7. Proper Usage in Swing

With Swing, a common implementation pattern is:

1. Load assets for each resolution from the application's resources.
2. Construct `BaseMultiResolutionImage` once for each icon set.
3. Pass that `Image` into `new ImageIcon(image)` or paint with `Graphics.drawImage(image, ...)` when designing a custom component.
4. Keep **logical dimensions consistent**; Java2D selects the appropriate variant when possible.
5. Update the Swing component tree on the **Event Dispatch Thread (EDT)**; avoid heavy I/O inside `paintComponent`.

The following integration snippet assumes `image` is already a `BaseMultiResolutionImage` created from 24×24 and 48×48 assets:

```java
SwingUtilities.invokeLater(() -> {
    JFrame frame = new JFrame("HiDPI icon");
    JLabel label = new JLabel("Save", new ImageIcon(image), JLabel.LEADING);
    frame.setDefaultCloseOperation(JFrame.DISPOSE_ON_CLOSE);
    frame.add(label);
    frame.pack();
    frame.setLocationRelativeTo(null);
    frame.setVisible(true);
});
```

You need to import `javax.swing.SwingUtilities`, `javax.swing.JFrame`, `javax.swing.JLabel`, and `javax.swing.ImageIcon`; this is **not** a standalone program because `image` is prepared externally. In a real application, load the images beforehand and display them on the EDT. If an icon appears in multiple windows, consider sharing the loaded image object, but do not mutate the `BufferedImage` contents after publishing it to components.

### On multi-monitor systems

Scale factors can differ across displays—even 125%, 150%, 200%, and varying by OS configuration. Do not manually cache a single selected variant based on the first monitor's DPI and keep using it when the window is dragged to another monitor. Keep the logical `MultiResolutionImage` object so Java2D has the opportunity to re-select during rendering.

If diagnostics are needed, `GraphicsConfiguration.getDefaultTransform()` gives the default transform associated with the graphics configuration in question, though not every draw operation is affected solely by that transform; `Graphics2D.getTransform()` also includes application-level transforms. A headless test on a `BufferedImage` does not prove full window behavior on the OS, because it has no real display configuration.

## 8. Unit Testing Variant Selection with JUnit 5

Testing the **manual image selection API** is deterministic and runs in headless mode. This is a JUnit Jupiter example; it requires JUnit 5 on the test runtime, and is **not** a standalone class with `main`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.awt.Image;
import java.awt.image.BaseMultiResolutionImage;
import java.awt.image.BufferedImage;
import java.awt.image.MultiResolutionImage;
import org.junit.jupiter.api.Test;

class MultiResolutionImageTest {
    @Test
    void selectsFirstVariantLargeEnoughInBothDimensions() {
        BufferedImage small = new BufferedImage(
                24, 24, BufferedImage.TYPE_INT_ARGB);
        BufferedImage medium = new BufferedImage(
                48, 48, BufferedImage.TYPE_INT_ARGB);
        BufferedImage large = new BufferedImage(
                72, 72, BufferedImage.TYPE_INT_ARGB);

        MultiResolutionImage image =
                new BaseMultiResolutionImage(small, medium, large);

        assertSame(small, image.getResolutionVariant(24, 24));
        assertSame(medium, image.getResolutionVariant(36, 36));
        assertSame(large, image.getResolutionVariant(60, 60));
        assertSame(large, image.getResolutionVariant(90, 90));
        assertEquals(3, image.getResolutionVariants().size());
    }

    @Test
    void rejectsInvalidDestinationSize() {
        Image small = new BufferedImage(
                24, 24, BufferedImage.TYPE_INT_ARGB);
        MultiResolutionImage image = new BaseMultiResolutionImage(small);

        assertThrows(IllegalArgumentException.class,
                () -> image.getResolutionVariant(0, 24));
        assertThrows(IllegalArgumentException.class,
                () -> image.getResolutionVariant(Double.NaN, 24));
    }
}
```

The first test directly verifies the rule "the first image large enough in **both dimensions**." The second ensures invalid size arguments are rejected according to the API contract. No physical HiDPI device is needed to run these tests.

For **real rendering tests** across multiple DPIs, add integration/screenshot tests on the target environments, since `RenderingHints` can be handled differently by implementations. Do not judge success solely by `getResolutionVariants().size() == 3`; a trio of images with mismatched content or alignment can still make the UI look blurry or jittery.

## 9. Practical Verification Criteria

| Case | What to verify |
| --- | --- |
| 100% / 1× | Icon is laid out at **24×24 logical**, not blown up to 48×48 |
| 125% / 1.25× | Graphic has appropriate sharpness; selecting 2× and downscaling may be acceptable per design |
| 150% / 1.5× | Edges and details are sharper when using a sufficiently high-resolution raster |
| 200% / 2× | The 48×48 raster is supplied and drawn into the 24×24 logical area |
| 250% or higher | 3× is provided or fallback uses the largest image; do not expect perfect crispness if resolution is lacking |
| Moving a window between displays with different scales | Logical layout remains stable; the variant is re-evaluated on render |
| Resizing an icon from 24 to 32 logical | Check corresponding target pixel dimensions and variant selection rules |
| Transparency, borders, padding, text inside icon | Content across 1×/2×/3× is aligned identically |
| Missing/corrupt resource file | Image loading fails clearly without inserting a null image into the variants array |
| Large number of icons | Avoid redundant duplicate resource loading; apply a sensible caching policy |
| Headless CI runs | Manual variant selection tests run without requiring a display or `JFrame` |

You should test at least one Windows system and one Linux/macOS system if those are supported product platforms; scaling management is determined by the OS, desktop environment, JDK, and hardware. Screenshot tests should record the JDK version, OS, DPI, and scale for reproducibility.

## 10. Common Pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Icon on 2× display still looks blurry | Only a 1× raster exists, or the 2× raster is just an upscaled 1× image | Design/export a true 2× asset from a sufficiently detailed source |
| Icon appears twice as big | Using 2× pixel dimensions as the logical layout size | Keep the 24×24 layout and let the pipeline choose the right raster |
| `getResolutionVariant(36,36)` returns 72×72 even though 48×48 exists | Image array is not sorted in ascending resolution order | Reorder images so each subsequent variant is larger in both dimensions |
| On 150% display the icon has different padding | 1×/2× assets do not align content identically | Standardize layout and transparent margins when exporting assets |
| Assuming `MultiResolutionImage` can be passed directly to every API taking `Image` | The interface does not extend `Image` | Use concrete `BaseMultiResolutionImage` or an `Image` reference for `drawImage` |
| Calling `ImageIO.read("save@2x.png")` expecting Java to find 1× automatically | `ImageIO` returns a single `BufferedImage` | Load both rasters and construct `BaseMultiResolutionImage` |
| Offscreen draw test differs from screen screenshot | Rendering hints, DPI/transform, and graphics pipeline differ | Distinguish `getResolutionVariant` unit tests from GUI integration tests |
| Manually picking 2× image and forgetting to scale to target | Drawing source image at its raw pixel dimensions | Draw into the logical rectangle matching the designed size |
| Icon renders incorrectly after moving to another monitor | Previously selected variant cached for the first monitor's DPI | Keep the multi-resolution object so the renderer can re-select |
| Heavy images or dropped frames | Decoding files in `paintComponent` or recreating variants repeatedly | Load/build/cache appropriately before painting; avoid I/O on the EDT |
| Unnecessary memory consumption | Keeping all large assets and multiple unused copies | Choose an appropriate set of resolutions and manage lifecycle/caching |

Another common misconception: `RenderingHints.KEY_INTERPOLATION` controls the interpolation method during scaling; it **does not synthesize** 2× detail data. Likewise, changing `Graphics2D.scale(...)` does not generate high-resolution raster data on its own. You need genuine variants in your resources.

## 11. Implementation Checklist

- [ ] Define the desired **logical** size for each icon/component.
- [ ] Prepare 1×, 2× (and 3× when needed) assets with consistent content, aspect ratio, and transparent margins.
- [ ] Load files into non-null `Image` instances, verifying actual dimensions and ordering.
- [ ] Create `BaseMultiResolutionImage` with variants ordered ascending in both dimensions.
- [ ] Pass the logical image to Java2D/Swing; do not alter layout sizes for 2× source pixel counts.
- [ ] Do not share a single pre-selected variant across all DPIs if windows can move between monitors.
- [ ] Include headless tests for `getResolutionVariant`, variant listing, and invalid arguments.
- [ ] Include real GUI testing across the scale factors and operating systems supported by the product.
- [ ] Load and cache resources sensibly, with no blocking I/O inside `paintComponent` or on the EDT.
- [ ] Do not depend on toolkit `@2x` auto-discovery conventions if consistent cross-platform behavior is required.

## 12. Review Questions

1. Why does a 48×48 image not mean the icon must occupy 48×48 layout units?
2. Given three rasters 24/48/72, which raster does `getResolutionVariant(36,36)` return, and why?
3. If 90×90 is requested, which image does `BaseMultiResolutionImage` return?
4. Does `MultiResolutionImage` extend `Image` itself, or must an implementation also be an `Image`?
5. When `Graphics2D` already has a HiDPI transform from a real window, why should you not unconditionally call `scale(2,2)` as well?
6. Why does a headless unit test of `getResolutionVariant` not yet prove that the icon renders properly on a 150% display?
7. Does `ImageIO.read` automatically combine `save.png` and `save@2x.png` into a single multi-resolution object?

**Answer hints:** (1) A 48×48 raster simply provides more pixels for the same logical icon; (2) 48×48 because it is the first image meeting the dimensions; (3) 72×72 because no image reaches 90; (4) the interface does not extend `Image`, so an implementation must support both to work with `drawImage`; (5) to avoid doubling the scale transform; (6) rendering policy also depends on platform, transforms, and hints; (7) no, you must build the variant set explicitly.

## Official API Documentation

- [Oracle Java SE 21 — MultiResolutionImage](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/java/awt/image/MultiResolutionImage.html)
- [Oracle Java SE 21 — BaseMultiResolutionImage](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/java/awt/image/BaseMultiResolutionImage.html)
- [Oracle Java SE 21 — AbstractMultiResolutionImage](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/java/awt/image/AbstractMultiResolutionImage.html)
- [Oracle Java SE 21 — RenderingHints](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/java/awt/RenderingHints.html)
- [Oracle Java SE 21 — Graphics2D](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/java/awt/Graphics2D.html)
- [Oracle Java SE 21 — ImageIO](https://docs.oracle.com/en/java/javase/21/docs/api/java.desktop/javax/imageio/ImageIO.html)

Keep three layers clearly separated: **the UI's logical size**, **the multi-resolution source raster set**, and **how Java2D selects and renders an image on a specific device**. When these three layers remain distinct, interfaces stay sharp on HiDPI displays without breaking layouts or relying on false scaling assumptions.