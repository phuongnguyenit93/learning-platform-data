# Nimbus Look and Feel in `javax.swing.plaf.nimbus` — Modern Swing

## 1. What Is Nimbus and Is It Still Supported?

**Nimbus** is a Java Swing **Look and Feel (L&F)**: a set of rules defining the rendering, colors, interaction states, and visual appearance of components such as `JButton`, `JTextField`, `JComboBox`, `JTable`, and `JProgressBar`. Nimbus is cross-platform; the Swing program still uses the familiar Swing classes, while the UI is rendered through a specific Look and Feel.

**Support conclusion:** `javax.swing.plaf.nimbus` is a **public API** that remains listed in the Java SE/JDK 26 documentation of the `java.desktop` module. `NimbusLookAndFeel`, `NimbusStyle`, `AbstractRegionPainter`, and `State<T>` continue to have official documentation. Therefore, the **`javax.swing.plaf.nimbus` namespace is supported** for Swing desktop applications; no external Nimbus library is needed in standard desktop JDK distributions.

This lesson applies to modern Java code, such as **Java 17+**. The key takeaway is not merely that Nimbus dates back to Java 7, but that **these public APIs remain usable in modern Java**. Do not import classes from internal `com.sun.*` namespaces to use Nimbus: applications should use the public `javax.swing.plaf.nimbus` API or let `UIManager` select a registered Look and Feel.

**Scope:** Nimbus is for **Swing desktop GUIs**; it is not a web UI framework, does not turn a Swing application into a native OS app, and does not handle business logic. Applications running on headless servers without a display cannot show a `JFrame` as a desktop app would.

## 2. Where Does Nimbus Fit in Swing's Architecture?

Swing uses a **pluggable Look and Feel** mechanism. Most Swing components delegate painting to a `ComponentUI` (UI delegate). The same `JButton` can look different when switching from Nimbus to another Look and Feel, while its action listeners and data models remain unchanged.

```text
JFrame / JPanel / JButton / JTextField ...
                 |
                 v
  Swing UI delegate (ComponentUI)
                 |
                 v
      Selected Look and Feel
        /                   \
    Nimbus                Other L&F
  (Synth-based)       (Metal, System...)
        |
        +-- NimbusStyle / UIDefaults / states
        +-- Painter: background, border, selected region...
```

Within Nimbus's structure:

- `NimbusLookAndFeel`: the public class implementing Nimbus; **extends `SynthLookAndFeel`**, inheriting the foundation for region/state-based styling.
- `NimbusStyle`: represents the style resolved for a component **region**, retrieving colors, fonts, painters, and properties according to key conventions in `UIDefaults`; it is a `final` class.
- `AbstractRegionPainter`: base class for building painters for a region/component when advanced custom rendering is needed.
- `State<T extends JComponent>`: allows defining custom states; common states include enabled, disabled, mouse-over, focused, pressed, and selected.
- `UIDefaults`: key/value table containing UI settings. Nimbus can look up different painters for different states.
- `UIManager`: selects the Look and Feel, queries installed Look and Feels, and manages application-wide UI defaults.

A component can be painted differently when enabled/disabled, hovered by the mouse, focused, or selected. That is why a simple change such as `button.setBackground(...)` **does not necessarily determine the entire appearance** across all Nimbus states.

## 3. Identifying the Exact Package, Module, and API

| Name | Role | When to Use |
| --- | --- | --- |
| `javax.swing.plaf.nimbus.NimbusLookAndFeel` | Nimbus Look and Feel implementation | Select Nimbus directly via public API |
| `javax.swing.UIManager` | Lists and activates L&Fs | Preferred for apps that want fallback support |
| `javax.swing.UIManager.LookAndFeelInfo` | Display name and class name of a registered L&F | Iterate `getInstalledLookAndFeels()` |
| `javax.swing.UIDefaults` | Key/value configuration table | Set colors, fonts, painters; override per component |
| `javax.swing.plaf.nimbus.NimbusStyle` | Synth-based style binding region/state | Advanced style inspection/definition |
| `javax.swing.plaf.nimbus.AbstractRegionPainter` | Base class for writing custom painters | Building advanced Nimbus renderers |
| `javax.swing.plaf.nimbus.State` | Defines a custom state | Components with states beyond the built-in set |

These components belong to the **`java.desktop` module**. If your project uses the Java Platform Module System (JPMS), `module-info.java` needs:

```java
module my.desktop.app {
    requires java.desktop;
}
```

This is an illustrative module configuration snippet, not a standalone program. Projects without `module-info.java` running on the regular classpath do not need this file. A custom runtime packaged with `jlink` must include the `java.desktop` module if it uses Swing.

## 4. Enabling Nimbus Properly Before Creating Components

Safe startup sequence for an application:

1. Run UI operations on the **Event Dispatch Thread (EDT)**, for example via `SwingUtilities.invokeLater(...)`.
2. Before creating components, use `UIManager.getInstalledLookAndFeels()` to check if Nimbus is present; its common display name is `"Nimbus"`.
3. Call `UIManager.setLookAndFeel(info.getClassName())`, handle errors, and fall back to the current L&F if Nimbus is absent.
4. Create `JFrame`, `JPanel`, buttons, text fields, and register event listeners.
5. Display the UI with `setVisible(true)`.

Do not assume a specific filename or class name for Nimbus is registered on **every** custom Java distribution. `getInstalledLookAndFeels()` describes the L&Fs actually available in the running runtime. On common desktop JDKs, Nimbus is normally included in the list.

### Example 1 — Swing Application Enabling Nimbus with Fallback

Save as **`NimbusHello.java`**. This is a **standalone program** with `main` that runs on Java 17+ on systems with a GUI.

```java
import java.awt.BorderLayout;
import java.awt.GridLayout;
import javax.swing.JButton;
import javax.swing.JComboBox;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JProgressBar;
import javax.swing.JTextField;
import javax.swing.SwingUtilities;
import javax.swing.UIManager;
import javax.swing.UnsupportedLookAndFeelException;

public class NimbusHello {
    private static boolean enableNimbus() {
        for (UIManager.LookAndFeelInfo info :
                UIManager.getInstalledLookAndFeels()) {
            if ("Nimbus".equals(info.getName())) {
                try {
                    UIManager.setLookAndFeel(info.getClassName());
                    return true;
                } catch (ClassNotFoundException
                         | InstantiationException
                         | IllegalAccessException
                         | UnsupportedLookAndFeelException ex) {
                    System.err.println(
                            "Cannot enable Nimbus: "
                            + ex.getClass().getSimpleName());
                    return false;
                }
            }
        }
        return false;
    }

    private static void createAndShowUI() {
        boolean nimbusSelected = enableNimbus();

        JFrame frame = new JFrame("Nimbus Swing Demo");
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);

        JPanel content = new JPanel(new BorderLayout(12, 12));
        content.setBorder(
                javax.swing.BorderFactory.createEmptyBorder(16, 16, 16, 16));

        JPanel form = new JPanel(new GridLayout(0, 2, 8, 8));
        JTextField name = new JTextField(18);
        JComboBox<String> priority = new JComboBox<>(
                new String[] {"Low", "Medium", "High"});
        JProgressBar progress = new JProgressBar(0, 100);
        progress.setValue(65);
        progress.setStringPainted(true);

        form.add(new JLabel("Name:"));
        form.add(name);
        form.add(new JLabel("Priority:"));
        form.add(priority);
        form.add(new JLabel("Progress:"));
        form.add(progress);

        JButton action = new JButton("Confirm");
        action.addActionListener(event ->
                JOptionPane.showMessageDialog(
                        frame, "Hello " + name.getText()));

        content.add(form, BorderLayout.CENTER);
        content.add(action, BorderLayout.SOUTH);

        frame.setContentPane(content);
        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);

        System.out.println("Nimbus selected: " + nimbusSelected);
        System.out.println("Active look and feel: "
                + UIManager.getLookAndFeel().getName());
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(NimbusHello::createAndShowUI);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 NimbusHello.java
java NimbusHello
```

**Result:** A window displays a text field, combo box, progress bar at 65%, and button; clicking the button opens a dialog. If Nimbus is available and enabled successfully, stdout is:

```text
Nimbus selected: true
Active look and feel: Nimbus
```

If the runtime lacks Nimbus, the first line is `Nimbus selected: false` and the second line contains the actual default L&F name; the UI is still created. If the system has no graphical environment, `JFrame` may throw `HeadlessException`; this is a runtime environment limitation, not evidence that the Nimbus namespace has been removed.

**Why is this code correct?** `UIManager.setLookAndFeel` runs **before creating** `JFrame` and the `JComponent`s, and all UI initialization happens on the EDT, so each component receives its Nimbus UI delegate upon creation. The action listener works only with standard Swing APIs and does not depend on Nimbus.

## 5. Can `NimbusLookAndFeel` Be Used Directly?

Yes. `NimbusLookAndFeel` is a **public class** in `javax.swing.plaf.nimbus`. When an application requires Nimbus and controls the runtime environment, you can instantiate it directly:

```java
// Illustrative snippet, placed inside an appropriate method on the EDT.
// Imports: javax.swing.UIManager;
//          javax.swing.UnsupportedLookAndFeelException;
//          javax.swing.plaf.nimbus.NimbusLookAndFeel;
try {
    UIManager.setLookAndFeel(new NimbusLookAndFeel());
} catch (UnsupportedLookAndFeelException ex) {
    throw new IllegalStateException("Nimbus is not supported", ex);
}
```

This is an **illustrative snippet that must be placed inside a class/method**, not a standalone program. This approach requires less code, but when you need to support multiple runtimes or fall back to another L&F, iterating `getInstalledLookAndFeels()` as in the first example is more suitable.

You can also specify the L&F when launching the JVM:

```bash
java -Dswing.defaultlaf=javax.swing.plaf.nimbus.NimbusLookAndFeel MySwingApp
```

`MySwingApp` is the name of your Swing application class with `main`; this command is a **template** and runs only if that class exists. The `-D` argument must appear **before** the class name. Avoid combining a JVM-wide L&F setting with application code that switches L&F unintentionally, because the later setting can override the earlier one.

## 6. Application-Wide Customization with `UIDefaults`

Nimbus uses keys in the defaults table, for example:

- `nimbusBase`: base color used to derive part of the primary color palette.
- `nimbusFocus`: color used to indicate focus state.
- `control`: general control background color.
- `ProgressBar[Enabled].foregroundPainter`: painter drawing the progress bar foreground in the Enabled state.
- `ProgressBar[Enabled].backgroundPainter`: painter drawing the corresponding background.

Nimbus key names are documented in the Java API, but **the exact key/value set may vary across JDKs**. When implementing deep customization, inspect `UIManager.getLookAndFeelDefaults()` and test on the application's exact target JDK runtime/distribution. Do not hard-code the entire default color table from an older JDK and assume it will always remain identical.

Application-wide configuration typically uses `UIManager.put(key, value)` **before** activating Nimbus and creating components. For example:

```java
// Illustrative snippet, placed before calling setLookAndFeel(...).
UIManager.put("nimbusBase", new java.awt.Color(33, 101, 132));
UIManager.put("nimbusFocus", new java.awt.Color(235, 145, 55));
UIManager.put("control", new java.awt.Color(245, 247, 250));
```

The actual displayed color may be a derived or blended color computed by Nimbus from the base values; do not assume every pixel on every component matches the exact RGB values you supplied. UI defaults configuration has **application-wide scope**: components of the same type/region and state may be affected.

## 7. Customizing a Single Component with `Nimbus.Overrides`

If you only want a difference on a single component, Nimbus supports the `"Nimbus.Overrides"` client property whose value is a **`UIDefaults`**. Keys in that table take precedence for **that specific instance**; other components continue using the shared defaults.

There is also the `"Nimbus.Overrides.InheritDefaults"` client property:

| Value | Meaning |
| --- | --- |
| `Boolean.TRUE` | Keep shared defaults and apply the overridden keys to the component; this is the default behavior |
| `Boolean.FALSE` | Use only the component's override table; if many required keys are omitted, the UI may look unexpected |

Normally use `TRUE` so you only replace the necessary keys. A painter can be written using the `javax.swing.Painter` interface. State-based customization can cause visuals to change on hover, focus, or disabled states, because each state may use its own painter.

### Example 2 — Shared Nimbus Colors and a Custom Painter for One Progress Bar

Save as **`NimbusTheme.java`**. This is a complete program separate from Example 1.

```java
import java.awt.Color;
import java.awt.GridLayout;
import javax.swing.JFrame;
import javax.swing.JComponent;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JProgressBar;
import javax.swing.Painter;
import javax.swing.SwingUtilities;
import javax.swing.UIDefaults;
import javax.swing.UIManager;
import javax.swing.UnsupportedLookAndFeelException;
import javax.swing.plaf.nimbus.NimbusLookAndFeel;

public class NimbusTheme {
    private static void createAndShowUI() {
        UIManager.put("nimbusBase", new Color(33, 101, 132));
        UIManager.put("nimbusFocus", new Color(235, 145, 55));

        try {
            UIManager.setLookAndFeel(new NimbusLookAndFeel());
        } catch (UnsupportedLookAndFeelException ex) {
            throw new IllegalStateException("Nimbus unavailable", ex);
        }

        JProgressBar normal = new JProgressBar(0, 100);
        normal.setValue(65);
        normal.setStringPainted(true);

        JProgressBar customized = new JProgressBar(0, 100);
        customized.setValue(65);
        customized.setStringPainted(true);

        UIDefaults overrides = new UIDefaults();
        overrides.put(
                "ProgressBar[Enabled].foregroundPainter",
                (Painter<JComponent>) (graphics, component, width, height) -> {
                    graphics.setColor(new Color(35, 165, 110));
                    graphics.fillRoundRect(
                            0, 0, width, height, 8, 8);
                });
        customized.putClientProperty("Nimbus.Overrides", overrides);
        customized.putClientProperty(
                "Nimbus.Overrides.InheritDefaults", Boolean.TRUE);

        JPanel panel = new JPanel(new GridLayout(0, 1, 8, 8));
        panel.setBorder(
                javax.swing.BorderFactory.createEmptyBorder(16, 16, 16, 16));
        panel.add(new JLabel("Default Nimbus:"));
        panel.add(normal);
        panel.add(new JLabel("Per-component Nimbus override:"));
        panel.add(customized);

        JFrame frame = new JFrame("Nimbus UIDefaults");
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        frame.setContentPane(panel);
        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);

        System.out.println("Nimbus class: "
                + UIManager.getLookAndFeel().getClass().getName());
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(NimbusTheme::createAndShowUI);
    }
}
```

Run on JDK 17+ with a GUI:

```bash
javac -encoding UTF-8 NimbusTheme.java
java NimbusTheme
```

When Nimbus is supported, stdout is:

```text
Nimbus class: javax.swing.plaf.nimbus.NimbusLookAndFeel
```

**What to observe:** the window displays two progress bars. Both share the global Nimbus colors; **only the second progress bar** has a painter override for the `Enabled` state. The renderer may paint using another painter when state changes; hence the example replaces **one state** and does not promise every state shares the same custom color.

**Technical note:** painters are invoked during painting, which can happen very frequently. Do not perform I/O, sleep, network queries, or create expensive resources inside `paint(...)`. Handle actual `width`/`height` dimensions and test at multiple resolutions. If you only need to change text color, labels, or simple fonts, prefer component APIs and appropriate defaults before writing a custom painter.

## 8. Changing Look and Feel While Windows Are Already Open

Enabling Nimbus **before creating the UI** is the simplest path. If the user has a theme menu while the application is running, calling `UIManager.setLookAndFeel(...)` **does not automatically guarantee** every existing component updates.

When switching L&F mid-run:

1. Run the switch on the EDT.
2. Select the new L&F and handle errors.
3. Call `SwingUtilities.updateComponentTreeUI(window)` on each visible window, then `validate()`/`repaint()` and consider `pack()` if component sizes change.
4. Recheck custom renderers, icons, borders, cell editors, popups, and cached UI defaults; keep only overrides compatible with the new L&F.

Example update logic after `UIManager.setLookAndFeel(...)` succeeds (snippet placed inside a method running on the EDT):

```java
for (java.awt.Window window : java.awt.Window.getWindows()) {
    javax.swing.SwingUtilities.updateComponentTreeUI(window);
    window.validate();
    window.repaint();
}
```

This **is an illustrative snippet**, not a standalone `main`. The Nimbus API warns that changing Look and Feel while keeping an old `ComponentUI` can cause unexpected behavior, such as wrong colors.

## 9. Display, Accessibility, and Operational Characteristics

**Cross-platform does not mean pixel-perfect.** Nimbus produces a relatively consistent visual system, yet actual fonts, font sizes, DPI/scaling, anti-aliasing, display devices, painting bounds, and JDK versions can still affect the result. Use layout managers (`BorderLayout`, `GridLayout`, `GridBagLayout`...) instead of fixed pixel positioning.

**Do not run long work on the EDT.** Nimbus is a presentation layer; it does not alter Swing's threading rule: update UI on the EDT, move I/O or long computation to `SwingWorker` or another worker, and bring results back to the EDT. Heavy event handlers will freeze a Nimbus UI as well.

**Evaluate accessibility.** A good-looking theme still needs sufficient contrast, clear focus indicators, reasonable click targets, keyboard support, and accessible names/descriptions (`AccessibleContext` when needed). Changing `nimbusFocus` in a way that hides focus cues is a usability bug.

**Test on the target runtime.** The `java.desktop` module must be distributed completely; packages built with `jpackage`/`jlink` must be tested as release builds on target Windows/macOS/Linux machines. Do not rely on an IDE preview to conclude the production runtime has the exact same L&F, charset, or fonts.

**Ensure context fit:** Swing and Nimbus fit maintaining or developing Java Swing desktop applications. Do not mix Swing widgets with other UI technologies and assume changing Nimbus alone unifies the entire UI. Deep customization via painters requires extra QA per state, component, and JDK version.

## 10. Common Misconceptions and Mistakes

| Misconception / Error | Accurate Interpretation / Handling |
| --- | --- |
| "`javax.swing.plaf.nimbus` was removed because Java 7 is old" | False: the package remains in Java SE 26 docs under the `java.desktop` module. |
| "Nimbus is a new set of components" | Nimbus is a Look and Feel for **existing Swing components**, not a replacement for `JButton`/`JTextField`. |
| "Just calling `JButton.setBackground` changes every state" | Nimbus uses state-specific painters; inspect styles/`UIDefaults` for the desired result. |
| "Just call `UIManager.setLookAndFeel(...)` when all windows are already open" | Existing components may need updating via `SwingUtilities.updateComponentTreeUI(...)`. |
| "No EDT needed because we're only changing colors" | Swing UI operations must follow the EDT model; long work must run off the EDT. |
| "Every JVM includes Nimbus by default" | Check `getInstalledLookAndFeels()` if the app must run on custom runtimes/distributions. |
| "Setting `Nimbus.Overrides` on one button changes the whole app" | Overrides are per component instance; `UIManager.put` changes defaults more broadly. |
| "Using `InheritDefaults=false` for a minor tweak" | Can drop many default keys; usually use `Boolean.TRUE`. |
| "Swing's namespace must be renamed to `jakarta.swing`" | False: Swing continues to use `javax.swing`/`javax.swing.plaf.nimbus` in Java SE. |
| "Changing L&F will fix a frozen/stuttering UI" | UI freezes are usually caused by blocking the EDT; fix threading and long tasks, not Nimbus. |

## 11. Workflow for Applying Nimbus to an Existing Swing App

1. **Clarify requirements:** keep a uniform cross-platform look or follow the OS style? If Nimbus fits, select it from installed L&Fs.
2. **Set L&F early:** call `UIManager.setLookAndFeel(...)` on the EDT before building the component tree.
3. **Use standard Swing APIs:** keep business logic and action listeners decoupled from theme decisions.
4. **Customize deliberately:** use `UIManager.put` for global colors; use `Nimbus.Overrides` with inherited defaults for special components.
5. **Test all states:** normal, hover, focused, selected, disabled, validation error; test across fonts and DPIs.
6. **Verify packaging:** ensure `java.desktop` is present, test the actual distribution, and include proper fallback.
7. **Benchmark if writing custom painters:** avoid long work in `paint`; test redraw/resize and keyboard navigation.

## 12. Self-Check Questions

1. Why is `NimbusLookAndFeel` a supported public API class, whereas relying on internal namespaces is inappropriate in modern code?
2. What is the difference between `UIManager.put(...)` and `component.putClientProperty("Nimbus.Overrides", defaults)`?
3. Why should `UIManager.setLookAndFeel(...)` be called **before** creating `JFrame` and `JComponent`s?
4. What must be done when changing the Look and Feel on already-open windows?
5. When a button does not change color as expected, which `state` and `Painter` factors should be checked?

**Key takeaway summary:** Nimbus continues to be a valid Swing Look and Feel in Java SE. Code should use the public `javax.swing.plaf.nimbus` package or `UIManager`, choose the L&F on the EDT before building the UI, customize through `UIDefaults` and `Nimbus.Overrides` when needed, and verify component states on the real runtime.

## Current References

- [Oracle Java SE 26 — Package `javax.swing.plaf.nimbus`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/plaf/nimbus/package-summary.html) — confirms namespace, painters, `UIDefaults`, component overrides.
- [Oracle Java SE 26 — `NimbusLookAndFeel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/plaf/nimbus/NimbusLookAndFeel.html) — public Look and Feel class and inheritance hierarchy.
- [Oracle Java SE 26 — `NimbusStyle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/plaf/nimbus/NimbusStyle.html) — styles, region/state, and overrides.
- [Oracle Java SE 26 — `State`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/plaf/nimbus/State.html) — custom component states.
- [Oracle Java SE 26 — `UIManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/UIManager.html) — installed L&Fs, set/get Look and Feel, defaults.
- [Oracle Java SE 26 — `JComponent`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/swing/JComponent.html) — UI delegate, client properties, painting.
- [Oracle Java SE 26 — module `java.desktop`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/module-summary.html) — Swing and the Nimbus package reside in the Java desktop module.
