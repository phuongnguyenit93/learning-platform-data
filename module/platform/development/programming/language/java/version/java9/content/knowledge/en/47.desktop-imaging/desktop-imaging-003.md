# HiDPI and the Difference Between Logical Coordinates and Physical Pixels in Java Desktop (Java 9+)

## 1. Why Does the HiDPI Problem Matter?

When programming Swing, AWT, or Java 2D, a button **100 coordinate units** wide does not necessarily occupy exactly **100 physical pixels** on the screen. The operating system may apply a 125%, 150%, or 200% scale factor so the UI renders at a readable size on high-pixel-density displays (**HiDPI**, High Dots Per Inch). Modern JDKs cooperate with the graphics subsystem to handle most scaling during UI rendering.

Common problems: an application draws sharp shapes at 100% but looks blurry at 200%; mouse click coordinates appear offset; a screenshot has pixel dimensions different from `frame.getWidth()`; when dragging a window to a monitor with a different scale factor, custom drawings no longer align. The root cause is confusing **logical coordinate space** with **device pixels**.

Essential APIs introduced or updated in Java 9+ remain available in current Java: `GraphicsConfiguration.getDefaultTransform()`, `Graphics2D.getTransform()`, `AffineTransform`, `BufferedImage`, `MultiResolutionImage`, and `Robot.createMultiResolutionScreenCapture(...)` (introduced in Java 9). You do not need legacy libraries or OS physical-pixel workarounds to build a standard Swing UI.

## 2. Three Concepts to Keep Separate

| Concept | Unit and meaning | Example |
| --- | --- | --- |
| **Logical coordinates** (user space) | The units Java 2D/Swing code ordinarily uses for layout, drawing, and mouse events. | `g.drawRect(10, 10, 100, 50)`. |
| **Device coordinates** (device space) | The target space mapped to by the rendering system; on HiDPI displays, one logical unit may cover multiple pixels. | 2× scale: a 100×50 logical rectangle corresponds to an area of roughly 200×100 device pixels. |
| **Bitmap pixels** | Actual image elements inside a `BufferedImage`/PNG/JPEG; dimensions retrieved via `getWidth()/getHeight()`. | `new BufferedImage(200, 100, ...)` creates exactly 200×100 data pixels, regardless of monitor. |

**Do not confuse DPI with scale:** Physical DPI is the pixel density per inch of a panel; OS UI scale (125%, 150%, 200%) is a display factor chosen by the system according to the platform's DPI policy. A 2× scale **does not prove** the monitor has exactly double the physical DPI. `Toolkit.getDefaultToolkit().getScreenResolution()` is also not a reliable way to deduce how many physical pixels each display maps per logical unit.

### Easy-to-visualize conversion example

Consider a rectangle at logical position `(x=10, y=20)`, size **160×80** units, where the transform is a uniform scale only, with no rotation, shear, or translation:

| UI scale level | Factor | Approximate area size in pixels |
| --- | ---: | ---: |
| 100% | `1.00×` | 160×80 |
| 125% | `1.25×` | 200×100 |
| 150% | `1.50×` | 240×120 |
| 200% | `2.00×` | 320×160 |

At 150%, the logical point `(10,20)` maps to `(15,30)` in relative pixel space. This is an **illustrative model of pure scaling**; absolute screen coordinates also involve window position, monitor origin, and other transforms.

**Note:** Scaling does not have to be an integer. At a 1.25 factor, a logical width of 101 corresponds mathematically to 126.25 device units; during rasterization, integer pixel boundaries, anti-aliasing, and rounding rules determine which physical pixels are actually filled. You cannot guarantee `(int) (logical * scale)` matches every rendered shape exactly.

## 3. How Java 2D Maps from Logical Space to Device Space

The rendering system uses an `AffineTransform`:

```text
component / Java 2D user space coordinates
                  |
                  | default transform from GraphicsConfiguration
                  | + application-added transform if any
                  v
Java 2D device space coordinates
                  |
                  | rasterizer + anti-aliasing + clipping
                  v
surface / screen pixels
```

`AffineTransform` is a 2D affine transformation capable of representing scaling, translation, rotation, and shear:

```text
x_device = m00 * x_user + m01 * y_user + m02
y_device = m10 * x_user + m11 * y_user + m12
```

In the common case involving only axis-aligned scaling and translation:

```text
x_device = scaleX * x_user + translateX
y_device = scaleY * y_user + translateY
```

Not every transform has `scaleX == scaleY`. If rotation or shear is present, calling `getScaleX()` and multiplying width directly is insufficient: you must transform the whole shape, or transform its corners to find an appropriate bounding box.

### Which API returns the actual scale?

For a visible window:

```java
GraphicsConfiguration config = frame.getGraphicsConfiguration();
AffineTransform defaultTx = config.getDefaultTransform();
double scaleX = defaultTx.getScaleX();
double scaleY = defaultTx.getScaleY();
```

This is an **integration snippet**: `frame` is a `JFrame`/`Window` that has a `GraphicsConfiguration`. Under typical HiDPI display configurations, `defaultTx` holds the scale from user space to device space. To inspect the transform of a specific `Graphics2D` currently painting, use `g2.getTransform()`:

```java
@Override
protected void paintComponent(Graphics graphics) {
    super.paintComponent(graphics);
    Graphics2D g2 = (Graphics2D) graphics.create();
    try {
        AffineTransform current = g2.getTransform();
        // current may include the default transform plus active transforms.
        g2.drawRect(10, 10, 100, 50); // Dimensions in user space.
    } finally {
        g2.dispose();
    }
}
```

The code above is a **method body inside a subclass of `JPanel`**, not a standalone runnable file. `current` does not necessarily contain only the screen scale: Java 2D may already have applied translations from Swing/components or prior drawing code.

**Distinguish these commonly confused transforms:**

- `GraphicsConfiguration.getDefaultTransform()`: the default transform for the device/render target. On HiDPI monitors it may be 1.25×, 1.5×, 2×, etc., depending on OS/JDK/monitor; for a standalone `BufferedImage` it is typically the identity transform.
- `GraphicsConfiguration.getNormalizingTransform()`: serves physical dimension conversion under the **72 user-space units = 1 inch** model based on device metrics. This is **not** the standard API for querying the screen's UI scale factor.
- `Graphics2D.getTransform()`: the **current** transform of the drawing context, which may combine the default scale and any transforms added by programmer code.

**Do not call `g2.setTransform(new AffineTransform())` in `paintComponent` to "reset scale to 100%"**: doing so can wipe out the HiDPI transform and translations that Java/Swing requires. To draw in a custom coordinate system, create a copy of `Graphics2D` via `graphics.create()` and call `translate/scale/rotate` on that copy; once `dispose()` runs, the caller's context remains untouched.

## 4. Self-Contained Java 17 Example: Logical → Pixel Conversion and Resolution-Matched Bitmap

The program below uses simulated scales `scaleX=1.5`, `scaleY=2.0` to produce **deterministic** stdout even when run headless, in CI, or on a machine without a HiDPI display. It demonstrates `AffineTransform.transform(...)` and its inverse `createInverse()`, then creates a bitmap with the corresponding pixel dimensions.

**Save as `HiDpiCoordinates.java`:**

```java
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.geom.AffineTransform;
import java.awt.geom.Point2D;
import java.awt.image.BufferedImage;
import java.io.File;
import java.util.Locale;
import javax.imageio.ImageIO;

public class HiDpiCoordinates {
    public static void main(String[] args) throws Exception {
        double scaleX = 1.5, scaleY = 2.0;
        AffineTransform toPixels =
                AffineTransform.getScaleInstance(scaleX, scaleY);

        Point2D logical = new Point2D.Double(120, 40);
        Point2D physical = toPixels.transform(logical, null);
        Point2D back = toPixels.createInverse()
                .transform(physical, null);

        int logicalWidth = 160, logicalHeight = 80;
        int pixelWidth = (int) Math.ceil(logicalWidth * scaleX);
        int pixelHeight = (int) Math.ceil(logicalHeight * scaleY);
        BufferedImage output = new BufferedImage(
                pixelWidth, pixelHeight, BufferedImage.TYPE_INT_ARGB);

        Graphics2D g = output.createGraphics();
        try {
            g.setColor(Color.WHITE);
            g.fillRect(0, 0, pixelWidth, pixelHeight);
            g.scale(scaleX, scaleY);
            g.setColor(Color.BLUE);
            g.fillRect(10, 10, 50, 20);
        } finally {
            g.dispose();
        }
        ImageIO.write(output, "png", new File("hidpi-demo.png"));

        System.out.printf(Locale.ROOT,
                "Logical: (%.1f, %.1f)%n", logical.getX(), logical.getY());
        System.out.printf(Locale.ROOT,
                "Pixels: (%.1f, %.1f)%n", physical.getX(), physical.getY());
        System.out.printf(Locale.ROOT,
                "Round trip: (%.1f, %.1f)%n", back.getX(), back.getY());
        System.out.printf(Locale.ROOT,
                "Image pixels: %d x %d%n", output.getWidth(), output.getHeight());
    }
}
```

**Compile/run with JDK 17+** (no external libraries required):

```bash
javac -encoding UTF-8 --release 17 HiDpiCoordinates.java
java HiDpiCoordinates
```

**Exact stdout:**

```text
Logical: (120.0, 40.0)
Pixels: (180.0, 80.0)
Round trip: (120.0, 40.0)
Image pixels: 240 x 160
```

In addition to stdout, the program writes `hidpi-demo.png` at **240×160 pixels**. Calling `g.scale(scaleX, scaleY)` causes `fillRect(10, 10, 50, 20)` to be interpreted in **logical units** and rendered onto the higher-resolution bitmap. Filling the white background occurs *before* the scale so that it covers the entire buffer.

This example only simulates conversion via transforms; **it does not claim the machine has a 150% X and 200% Y display**. In a real application, the scale should come from the relevant device/graphics configuration. `Math.ceil` here is a choice for allocating a sufficiently large buffer under positive scaling; it does not fully model pixel coverage for rotated, sheared, or anti-aliased shapes.

## 5. Swing Example: Measuring the Display Scale and Painting Logically

The following class creates a Swing window, inspects `GraphicsConfiguration.getDefaultTransform()`, and paints a **100×40 logical-unit** rectangle. It does not manually "double" `drawRect`, because Java 2D already handles the context's HiDPI transform.

**Save as `SwingHiDpiInspector.java`:**

```java
import java.awt.Color;
import java.awt.Dimension;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.GraphicsConfiguration;
import java.awt.GraphicsEnvironment;
import java.awt.geom.AffineTransform;
import java.util.Locale;
import javax.swing.JFrame;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;

public class SwingHiDpiInspector {
    public static void main(String[] args) {
        if (GraphicsEnvironment.isHeadless()) {
            System.out.println("No desktop environment.");
            return;
        }
        SwingUtilities.invokeLater(() -> {
            JFrame frame = new JFrame("HiDPI Inspector");
            JPanel panel = new JPanel() {
                @Override protected void paintComponent(Graphics graphics) {
                    super.paintComponent(graphics);
                    Graphics2D g2 = (Graphics2D) graphics.create();
                    try {
                        AffineTransform tx = g2.getTransform();
                        g2.setColor(Color.BLUE);
                        g2.fillRect(20, 20, 100, 40);
                        g2.setColor(Color.BLACK);
                        g2.drawString(String.format(Locale.ROOT,
                                "Draw scale X=%.2f Y=%.2f",
                                tx.getScaleX(), tx.getScaleY()), 20, 100);
                    } finally {
                        g2.dispose();
                    }
                }
            };
            panel.setPreferredSize(new Dimension(440, 150));
            frame.setContentPane(panel);
            frame.pack();
            frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
            frame.setLocationRelativeTo(null);
            frame.setVisible(true);

            GraphicsConfiguration gc = frame.getGraphicsConfiguration();
            AffineTransform transform = gc.getDefaultTransform();
            System.out.printf(Locale.ROOT, "Screen scale X=%.2f Y=%.2f%n",
                    transform.getScaleX(), transform.getScaleY());
        });
    }
}
```

**Run:**

```bash
javac -encoding UTF-8 --release 17 SwingHiDpiInspector.java
java SwingHiDpiInspector
```

On a desktop machine, the program opens a window and prints `Screen scale X=... Y=...`. For instance, on a device configured at 1.5× scale, the number may be `1.50`, though **a single fixed stdout cannot be assumed** because it depends on OS, driver, JDK, and monitor settings. In headless mode, the program prints exactly:

```text
No desktop environment.
```

When running on a machine with two monitors at different scales, drag the window across monitors and **re-read `frame.getGraphicsConfiguration().getDefaultTransform()`** rather than caching the number printed at startup; some environments only update the graphics configuration once the monitor transition completes. Inside `paintComponent`, respect the `Graphics2D` passed by Swing. Real GUI applications may also need `repaint/revalidate` when scale-dependent data or layout changes.

**Both examples in this lesson were compiled with `javac --release 17`, and the non-GUI parts were tested on OpenJDK 24.0.2.** The Swing example's headless branch was verified; dragging a window across monitors with different DPIs must be verified on a real OS and monitors.

## 6. Mouse Coordinates: Component, Window, Desktop, and Bitmap Are Different Spaces

When handling Swing events:

```java
@Override
public void mouseClicked(java.awt.event.MouseEvent event) {
    java.awt.Point inComponent = event.getPoint();
    System.out.println("Click in component: " + inComponent);
}
```

`MouseEvent.getPoint()` returns coordinates **within the component that generated the event**. It does not mean pixel indices in a PNG, and you should not manually multiply it by 1.25 or 2.0 to determine which button was clicked. Swing hit-testing and layout generally operate in the component's logical coordinate space.

If you need to convert between two Swing components, use Swing's coordinate API:

```java
Point pointInTarget = SwingUtilities.convertPoint(
        sourceComponent, event.getPoint(), targetComponent);
```

This is **integration code**: `sourceComponent` is the source component, `targetComponent` is the target component in the Swing hierarchy, and `event` is the `MouseEvent` received from the source. `SwingUtilities.convertPoint(...)` converts coordinates between **two component spaces**; it is not a function that converts logical coordinates to physical screen pixels.

For desktop positioning, AWT provides `Component.getLocationOnScreen()` and `GraphicsConfiguration.getBounds()` in the screen/device coordinate space exposed by the platform and `GraphicsDevice`. On multi-monitor desktops, a secondary monitor's origin may have negative coordinates, or monitors may use distinct coordinate systems. Do not take a monitor origin in Java and assume it is an absolute physical pixel offset across the entire OS in all cases.

**Practical rule:** before multiplying by a scale factor, clearly identify *which coordinate space the input is in* (component-local? virtual desktop? Java 2D user space? pixels in a `BufferedImage`?) and *which space the receiving API expects*. Only transform when genuinely crossing a boundary between spaces.

## 7. Drawing Graphics Without Scaling Twice

Inside `paintComponent(Graphics)`, Java 2D normally already includes the transform from user space to device space. Proper code should do:

```java
Graphics2D g2 = (Graphics2D) graphics.create();
try {
    g2.setColor(Color.BLUE);
    g2.fillRoundRect(10, 10, 120, 48, 12, 12);
} finally {
    g2.dispose();
}
```

This is an **integration snippet** using the `graphics` parameter provided by Swing. Do not manually multiply `x`, `y`, `width`, `height` by `getDefaultTransform().getScaleX()` in standard drawing operations, as that can scale the shape **twice**. If you want intentional content zoom, compose an explicit transform:

```java
Graphics2D g2 = (Graphics2D) graphics.create();
try {
    g2.translate(20, 20);
    g2.scale(1.25, 1.25); // Zoom content 125%, layered onto the existing transform.
    g2.drawRect(0, 0, 100, 60);
} finally {
    g2.dispose();
}
```

`g2.scale(...)` in this case is an **application-chosen zoom**, independent of the display scale factor. `Graphics2D.setTransform(...)` should be used to **restore a previously saved transform**, not casually to erase the HiDPI default transform. By default Java 2D applies anti-aliasing/hints per configuration; for crisp strokes at fractional scales, consider `RenderingHints.KEY_ANTIALIASING`, `BasicStroke` thickness, and pixel alignment, rather than forcing all coordinates into integer pixels and bypassing the transform.

## 8. Bitmaps, Icons, and Multi-Resolution Images

### 8.1. BufferedImage stores the exact declared pixel count

`BufferedImage` holds raster data of `width×height` real pixels:

```java
BufferedImage image = new BufferedImage(
        400, 200, BufferedImage.TYPE_INT_ARGB);
System.out.println(image.getWidth() + "x" + image.getHeight());
```

This snippet prints `400x200`, unchanged whether the display scale is 125%, 150%, or 200%. When drawn into a component, Java 2D may scale the bitmap; if you only provide a 16×16 version and scale it up to 32×32, the result can appear blurry or lack detail.

### 8.2. MultiResolutionImage for graphics needing multiple detail levels

`java.awt.image.MultiResolutionImage` and `java.awt.image.BaseMultiResolutionImage` are standard, supported APIs. When preparing icons for HiDPI, provide 1×/2× variants instead of only upscaling a low-res version:

```java
BufferedImage image1x = ImageIO.read(Path.of("icon-16.png").toFile());
BufferedImage image2x = ImageIO.read(Path.of("icon-32.png").toFile());
MultiResolutionImage icon = new BaseMultiResolutionImage(image1x, image2x);
Image suitable = icon.getResolutionVariant(32, 32);
```

The **integration snippet** above requires importing `java.awt.Image`, `java.awt.image.BufferedImage`, `java.awt.image.MultiResolutionImage`, `java.awt.image.BaseMultiResolutionImage`, `java.nio.file.Path`, and `javax.imageio.ImageIO`. Both icon files must exist. `getResolutionVariant(32,32)` lets the implementation choose a variant suited to the requested size; do not assume every monitor uses only 1×/2× scales or that Java always picks one fixed image.

For vector shapes or direct `Graphics2D` drawing, Java can rasterize at the surface's resolution, so keeping vector drawing is often sharper than stretching a small bitmap.

### 8.3. Robot.createMultiResolutionScreenCapture — available since Java 9

`java.awt.Robot.createScreenCapture(Rectangle)` returns a `BufferedImage`; if your application needs a capture containing **native-resolution variants** when a HiDPI surface is scaled, use:

```java
Robot robot = new Robot(window.getGraphicsConfiguration().getDevice());
MultiResolutionImage capture =
        robot.createMultiResolutionScreenCapture(window.getBounds());

for (Image variant : capture.getResolutionVariants()) {
    System.out.println(variant.getWidth(null) + "x"
            + variant.getHeight(null));
}
```

This is **integration code** running in a desktop environment supporting screen capture, requiring imports `java.awt.Robot`, `java.awt.Image`, `java.awt.Window`, and `java.awt.image.MultiResolutionImage`; `window` must lie within the coordinate region of the `GraphicsDevice` used by `Robot`. Handle `AWTException`/`SecurityException`/`IllegalArgumentException` per environment. Modern platforms may require user-granted screen recording/capture permissions. Perform captures **off the Event Dispatch Thread (EDT)** since the operation can be slow.

Per Java's contract, on an unscaled monitor there may be only **one** variant matching the requested user-space size; on a HiDPI monitor there may be **two** variants: a base image at the requested size and an image at device pixel resolution. Do not hardcode that `variants.get(1)` is always present; iterate and select based on actual dimensions. For windows spanning multiple monitors with different scales, test explicitly and consider capturing per-monitor regions rather than inferring a single scale.

Despite the method name "capture", `window.getBounds()` is still a rectangle in the screen coordinate space that AWT/Robot works with. Do not manually multiply the `Rectangle` coordinates by a scale factor before passing them to `Robot`—that can capture the wrong region.

## 9. Multiple Monitors and Runtime Scale Changes

On a system with multiple `GraphicsDevice` instances:

```java
GraphicsEnvironment ge =
        GraphicsEnvironment.getLocalGraphicsEnvironment();

for (GraphicsDevice device : ge.getScreenDevices()) {
    GraphicsConfiguration gc = device.getDefaultConfiguration();
    AffineTransform tx = gc.getDefaultTransform();
    System.out.println(device.getIDstring()
            + " scale=" + tx.getScaleX() + "x" + tx.getScaleY());
}
```

This is an **integration snippet** requiring imports `java.awt.GraphicsEnvironment`, `java.awt.GraphicsDevice`, `java.awt.GraphicsConfiguration`, and `java.awt.geom.AffineTransform`. Execute only when a display is present (`!GraphicsEnvironment.isHeadless()`). It reads the scale of **each monitor's default configuration**; the actual scale used by a component or window should be read from `component.getGraphicsConfiguration()` or the active graphics context at the right time.

Consequences when dragging a window from monitor A (100%) to B (200%):

- The component's **logical** size does not necessarily change from 200 to 400.
- The number of **device pixels** used to display the same logical area can increase.
- Cached bitmaps/screenshots may need to re-select variants or re-render when the environment changes.
- Cached scale values, monitor references, and bounds can become stale.

Actual scale values depend on the platform: Windows, macOS, and Linux/X11/Wayland handle DPI and scale levels differently and may have limitations with fractional or per-monitor scaling. Never assume "every OS scales at an exact 150%" or "every window move fires identical DPI notifications." Use current Java APIs and test on your actual deployment platforms.

## 10. When to Convert Units Yourself vs. When Not To

| Scenario | Approach |
| --- | --- |
| Swing layout/painting (size, preferredSize, `drawRect`, `drawString`) | Use logical units and the transform Swing provides; **do not multiply by OS scale again**. |
| Hit-testing a `MouseEvent` inside a component | Use `event.getX()/getY()` and geometry in the same component space; convert between components with `SwingUtilities.convertPoint` when needed. |
| Drawing onto a `BufferedImage` to export a 2× PNG | Allocate a larger pixel buffer and call `g.scale(2,2)`, since `BufferedImage.createGraphics()` does not automatically turn into a 2× monitor. |
| Mapping model coordinates to a surface with a known `AffineTransform` | Use `transform(point, ...)`; for the reverse direction use `createInverse()`, handling `NoninvertibleTransformException`. |
| Reading the HiDPI factor of a window's screen | `window.getGraphicsConfiguration().getDefaultTransform()`, re-checking when the window moves between monitors. |
| Inspecting the transform of the current paint pass | `g2.getTransform()`; may include multiple transforms beyond scale alone. |
| Capturing a screenshot needing native resolution | Consider `Robot.createMultiResolutionScreenCapture`, handling permissions and individual monitors. |
| Creating icons legible across multiple scales | Use vector rendering or `MultiResolutionImage` with appropriately detailed variants. |
| Finding the exact physical dimensions of a monitor | Do not infer from `getScaleX()` alone; obtain reliable physical DPI metrics from the external environment when genuinely required. |

## 11. Typical Mistakes

| Symptom | Cause and fix |
| --- | --- |
| Buttons/borders appear oversized at 200% | **Scaled twice** in `paintComponent`. Return to logical drawing inside the default Java 2D context. |
| Icon images look blurry at 150%/200% | Source bitmap has too few pixels and gets interpolated when upscaled. Supply vector drawing or a multi-variant `MultiResolutionImage`. |
| Mouse selection area is offset | Mixing `MouseEvent` coordinates, screen coordinates, or bitmap pixels. Convert to the same coordinate space before hit-testing. |
| `g2.getTransform()` is not pure scaling | Contains translations or rotations from components or drawing code. Inspect the full matrix instead of only multiplying `getScaleX/Y()`. |
| `getDefaultTransform()` returns identity in CI | Running headless, offscreen surfaces, or unscaled desktop. Do not assume a physical monitor is always attached. |
| Exported PNG is 160×80 when 320×160 was expected | Created `BufferedImage(160,80)`; OS scaling does not automatically enlarge file pixel dimensions. Allocate a larger buffer. |
| Screenshot only has logical resolution | Using `createScreenCapture` or the base variant. Check `createMultiResolutionScreenCapture` and its variants if the platform supports them. |
| Screenshot captures the wrong monitor region | Mixing AWT/Robot coordinate spaces, misapplying monitor offsets, or using a `Robot` for another device. Use the matching graphics device and rectangle. |
| A 1-unit line looks blurry | At fractional scales, a line can span multiple pixels and needs anti-aliasing. Tune hints, stroke, and positioning per design rather than forcing all strokes onto single physical pixels. |
| Window looks fine at 100% but misaligned after switching monitors | Cached scale or buffer dimensions; re-read graphics configuration and re-render scale-dependent assets. |

## 12. HiDPI UI Testing Checklist

1. Test directly at **100%, 125%, 150%, 200%** where supported by the platform; note that OS/JDK may apply values differing from the label shown in Settings.
2. Check font sizes, click targets, icons, 1-unit strokes, component borders, scrolling, text carets, and menus.
3. Drag windows between two monitors with different scales, verifying layout and icon sharpness after moving displays.
4. For custom painting, log `GraphicsConfiguration.getDefaultTransform()` and `Graphics2D.getTransform()` at the draw site; confirm scaling is not applied twice.
5. For screenshots/exported images, inspect the **actual `BufferedImage` dimensions** and number of `MultiResolutionImage` variants; do not guess from on-screen pixel appearance.
6. Run coordinate-transform unit tests in headless mode; for rendering and `Robot`, add desktop integration tests and handle screen permissions.
7. If debugging environment behavior, check current Java 2D Properties/JDK documentation; `sun.java2d.*` flags are implementation/platform details and **should not be treated as standard APIs to fix general HiDPI bugs in application code**.

## 13. Review Questions

1. **Will a JPanel 200 logical units wide report `getWidth()` as 400 on a 200% scaled display?**  
   Not necessarily. `getWidth()` reflects the component's size in Swing's coordinate space; the device surface may use roughly 400 pixels, while the component's logical width remains 200.

2. **Should you take `getDefaultTransform().getScaleX()` and multiply all Swing `drawRect` calls by it?**  
   No. The painting `Graphics2D` normally already contains the HiDPI transform; multiplying again easily causes double scaling.

3. **How many pixel elements does `BufferedImage(100,50)` contain on a 2× monitor?**  
   Still 100×50 pixels. To export a 2× image, allocate a 200×100 buffer and paint with the corresponding scale or use high-resolution source images.

4. **Which API converts from logical coordinates to pixels and back?**  
   `AffineTransform.transform(point, null)` and `createInverse().transform(point, null)`, given a transform for the right coordinate space that is invertible.

5. **When is `Robot.createMultiResolutionScreenCapture` useful?**  
   When you need a capture containing both user-requested resolution and device-resolution variants on HiDPI screens, instead of a single default `BufferedImage`.

6. **Does a 200% display always mean images exported to files by the application are 2×?**  
   No. Image pixels in an exported file follow the buffer/encoder dimensions created by the application, independent of the current display scale.

## 14. Current Official References

- [`GraphicsConfiguration` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/GraphicsConfiguration.html): `getDefaultTransform()`, `getNormalizingTransform()`, `getBounds()`.
- [`Graphics2D` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/Graphics2D.html): user space → device space, `getTransform()`, `scale()`, and warnings on `setTransform()`.
- [`AffineTransform` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/geom/AffineTransform.html): coordinate matrix, `transform()`, and `createInverse()`.
- [`Robot` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/Robot.html): `createMultiResolutionScreenCapture()` (since 9), coordinate system, and screen capture permissions.
- [`MultiResolutionImage` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/image/MultiResolutionImage.html): images with multiple resolution variants.
- [`BufferedImage` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/java/awt/image/BufferedImage.html): raster images and true pixel dimensions.
- [Java SE 26 — Troubleshooting Guide, Java 2D Properties](https://docs.oracle.com/en/java/javase/26/troubleshoot/java-2d-properties.html): scaling differences across Windows, macOS, Linux, and deployment options.
