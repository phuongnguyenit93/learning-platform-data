# `--main-stylesheet` and the Primary Styling of Javadoc (Java 10+)

## 1. Lesson Objectives

When using `javadoc` to generate HTML API documentation, the **standard doclet** creates pages describing packages, classes, interfaces, constructors, methods, and fields, accompanied by a **default stylesheet**. This stylesheet defines most of how browsers render the documentation: fonts, colors, layout, tables, navigation bars, method detail blocks, code blocks, and interactive states.

Starting in Java 10, an important configuration option is:

~~~bash
javadoc --main-stylesheet styles/brand-main.css -d out/api-docs -sourcepath src demo.docs
~~~

The **`--main-stylesheet <file>`** option instructs the standard doclet to use a **primary CSS stylesheet you supply instead of the default stylesheet**. This feature is still documented in the `javadoc` manual for Oracle JDK 25. It differs significantly from **`--add-stylesheet`**, which **keeps the default stylesheet** and loads extra CSS for selective changes.

This lesson belongs to the **Javadoc** group in the **Java 10** module; it focuses exclusively on still-valid usage of `--main-stylesheet`, cross-referenced with JDK 17/21/25 documentation and modern HTML/CSS principles. Legacy workflows relying on frame-based HTML output or outdated tools/doclets are not recommended.

### After This Lesson, You Will Be Able To

1. Explain clearly what a **main stylesheet** is and where it sits in the Javadoc generation pipeline.
2. Write the `javadoc --main-stylesheet` command properly and distinguish it from the `-stylesheetfile` alias.
3. Distinguish **replacing the main stylesheet** from **adding an additional stylesheet**.
4. Understand why an overly short CSS file can break layout, search UI, navigation, or responsive behavior.
5. Create a standalone runnable Java 17+ project, generate default Javadoc, copy the default stylesheet of that exact JDK, and customize it.
6. Use modern Javadoc CSS variables where appropriate instead of copying selectors tied to a different JDK release.
7. Verify that the stylesheet is actually packaged/linked in the generated HTML.
8. Diagnose issues involving file paths, encoding, CSS cascade, caching, relative assets, and JDK differences.
9. Check accessibility, responsive design, contrast, security, and stability of published documentation.
10. Integrate Javadoc CSS into build/CI workflows reproducibly with rollback capability.

**Key takeaway:** `--main-stylesheet` is the way to **replace the entire CSS baseline** of the standard doclet. If you only need to change a few colors or fonts, **`--add-stylesheet` is usually lower risk**.

## 2. How Does Javadoc Generate HTML and CSS?

A simple pipeline:

~~~text
src/demo/docs/Greeting.java
       │
       ▼
javadoc + standard doclet
       │
       ├── Reads sources/Javadoc comments
       ├── Analyzes API declarations
       ├── Generates HTML pages
       ├── Selects primary CSS
       │      ├── Without --main-stylesheet
       │      │      → JDK's default CSS
       │      └── With --main-stylesheet custom.css
       │             → Primary CSS from custom.css
       └── Optionally loads --add-stylesheet
              → Additional CSS
       │
       ▼
out/api-docs/
       ├── index.html
       ├── demo/docs/Greeting.html
       ├── generated/copied CSS file
       ├── scripts, index, search assets...
       └── other resources managed by the doclet
       │
       ▼
Browser: renders HTML + CSS + assets
~~~

**Javadoc here is a documentation generator**, not `javac` altering bytecode behavior. Stylesheet options affect only the generated documentation files (and how browsers display them), without changing Java types, class loading, or program logic.

### What Is “Primary Styling”?

In the generated HTML, pages need CSS rules to ensure:
- Font sizes and type scales for prose/documentation code.
- Text colors, link colors, hover colors, and background colors.
- Navigation groups, tabs, breadcrumbs, sidebar.
- API listing tables, method summary, field summary.
- Heading hierarchy and detail regions.
- Spacing, borders, focus indicators, scrollability.
- Small-screen and print experiences.
- Compatibility with the UI emitted by the exact JDK's standard doclet.

The default primary stylesheet is built to support that entire UI. Replacing it with a file containing only:

~~~css
body {
    color: navy;
}
~~~

is **not equivalent** to "keeping the old theme and changing text color to blue". With `--main-stylesheet`, many default CSS rules are **no longer present**, which can leave the UI missing essential layout and styling.

## 3. Exact Syntax and Support Scope

Syntax form:

~~~bash
javadoc --main-stylesheet path/to/main.css [other-options] [packagenames-or-sourcefiles]
~~~

Complete example:

~~~bash
javadoc -d out/docs --main-stylesheet styles/main.css -sourcepath src demo.docs
~~~

Meaning:

| Component | Function |
| --- | --- |
| `javadoc` | Runs the API docs generation tool |
| `-d out/docs` | Documentation output directory |
| `--main-stylesheet styles/main.css` | Chooses the primary CSS replacing the default CSS |
| `-sourcepath src` | Locates Java sources by package under `src` |
| `demo.docs` | Package to document |

The **file path** is the path to the input CSS file, usually resolved relative to the **working directory when `javadoc` is invoked**. By default, it is not resolved relative to `-d` or relative to the directory containing Java files.

If the path contains spaces, quote it according to your shell:

~~~bash
javadoc -d out/docs --main-stylesheet "styles/Company Brand.css" -sourcepath src demo.docs
~~~

The filename is **not required** to be `stylesheet.css`; Oracle documentation permits other names. However, a `.css` extension and clear name make operations and review easier.

### Aliases: `--main-stylesheet` and `-stylesheetfile`

Oracle JDK 25 still documents:

~~~bash
javadoc --main-stylesheet styles/main.css demo.docs
javadoc -stylesheetfile styles/main.css demo.docs
~~~

In the standard doclet, **both forms refer to replacing the default stylesheet**. The **`--main-stylesheet` form is preferred by Oracle**. There is no need to claim `-stylesheetfile` was completely removed: modern JDK manuals still list it as an alternate form. Still, for new projects, prefer the clear long option name.

**Scope:** This is a **standard doclet option**. If you use `-doclet` to swap the HTML generator for a custom doclet, options and CSS generation may differ. Do not assume custom doclets obey the standard doclet's CSS mechanisms.

### When No Stylesheet Is Configured

Example:

~~~bash
javadoc -d out/default -sourcepath src demo.docs
~~~

The standard doclet will **create and use the default stylesheet**. This is a safe starting point, especially before complex branding is needed.

## 4. Distinguishing `--main-stylesheet` and `--add-stylesheet`

| Criterion | `--main-stylesheet` | `--add-stylesheet` |
| --- | --- | --- |
| Nature | **Replaces** the default stylesheet | **Appends** a stylesheet |
| Is default CSS still automatically applied? | No, your supplied CSS must provide the baseline | Yes |
| Level of control | High, can replace all rules | Suitable for selective tweaks |
| Risk of losing default layout | High if CSS is incomplete | Lower |
| Suitable use case | Deep custom theme with a test suite | Changing colors, fonts, some spacing |
| Requirement on JDK upgrade | Review entire CSS baseline and HTML output | Review overrides/selectors in use |
| Usage count | Practically should be one main stylesheet | Multiple additional stylesheets can be loaded |
| Default recommendation | Use only when replacing the baseline | **Preferred** for minor changes |

Example using additional CSS:

~~~bash
javadoc -d out/added --add-stylesheet styles/overrides.css -sourcepath src demo.docs
~~~

Here the default stylesheet **still serves as the baseline**, while rules from `overrides.css` participate in the CSS cascade. The Oracle Javadoc CSS Themes Guide recommends this approach when you only want to **change selective CSS properties**.

Example using main CSS:

~~~bash
javadoc -d out/main --main-stylesheet styles/complete-main.css -sourcepath src demo.docs
~~~

Here `complete-main.css` must supply **enough essential rules for the entire layout**. A practical approach is to **start from the default stylesheet generated by the exact JDK in use**, then make controlled edits.

### Combining Both Options?

In modern standard doclets supporting both options, you can have a **custom main stylesheet** plus **additional stylesheets** loaded afterward to separate concerns (e.g., a base CSS and a branding CSS). However:
- Exact override behavior still depends on **CSS cascade, specificity, and load order**.
- Test the configuration on the **exact JDK build** generating the docs.
- Do not put two competing "main" stylesheets as a runtime theme-switching trick.

If you only need a few changes, dropping `--main-stylesheet` and using `--add-stylesheet` is usually simpler.

## 5. Creating a Runnable Demo Project with JDK 17+

The following hands-on exercise uses Java APIs available since Java 10, while targeting **JDK 17+** for a supported runtime. The `javadoc` tool uses whichever JDK you have installed; default CSS **can differ across JDKs**, which is also why this lesson requires extracting the baseline CSS from the **exact JDK currently in use**.

### 5.1. Project Structure

~~~text
javadoc-css-demo/
├── src/
│   └── demo/
│       └── docs/
│           └── Greeting.java
├── styles/
│   ├── brand-main.css       (created later)
│   └── overrides.css        (optional, created later)
└── out/
    ├── classes/             (on compile)
    ├── default/             (default Javadoc)
    ├── branded/             (Javadoc using main CSS)
    └── added/               (Javadoc using additional CSS)
~~~

The `styles` and `out` directories may not exist initially; we will create them in the corresponding steps. Below are POSIX shell commands for Linux/macOS alongside PowerShell equivalents.

### 5.2. Creating the Complete Java File

Create **`src/demo/docs/Greeting.java`**:

~~~java
package demo.docs;

/**
 * Utility for producing short greetings in API examples.
 *
 * <p>The class is intentionally small so that its generated
 * Javadoc is easy to inspect.
 *
 * @since 1.0
 */
public final class Greeting {

    private Greeting() {
        throw new AssertionError("No instances");
    }

    /**
     * Creates a greeting for the supplied name.
     *
     * @param name the name to greet
     * @return a non-empty greeting string
     * @throws IllegalArgumentException if the name is null or blank
     */
    public static String greet(String name) {
        if (name == null || name.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }
        return "Hello, " + name.trim() + "!";
    }

    /**
     * Runs a deterministic demonstration.
     *
     * @param args command-line arguments, not used
     */
    public static void main(String[] args) {
        System.out.println(greet("Javadoc"));
    }
}
~~~

The program contains:
- Package `demo.docs`.
- Public class `Greeting`, method `greet`.
- Javadoc comments on the class and methods.
- `@param`, `@return`, `@throws`, `@since` tags.
- `main` method to test execution without external libraries.

`String.trim()` and `String.isEmpty()` both existed before Java 10; the example **uses no APIs newer than Java 10**. Even so, **HTML/CSS** generation reflects **the JDK running `javadoc`**, not strictly the source compatibility level.

### 5.3. Compiling and Running the Program

From the `javadoc-css-demo` root directory:

~~~bash
javac -encoding UTF-8 -d out/classes src/demo/docs/Greeting.java
java -cp out/classes demo.docs.Greeting
~~~

**Exact stdout of the Java program:**

~~~text
Hello, Javadoc!
~~~

If you specifically need to verify Java 10 compilation compatibility on a JDK supporting that target:

~~~bash
javac --release 10 -encoding UTF-8 -d out/classes src/demo/docs/Greeting.java
java -cp out/classes demo.docs.Greeting
~~~

This checks Java 10 source/API compatibility; it does **not** replace checking the CSS classes/stylesheets generated by the docs JDK. Some future JDKs may not support all older `--release` targets; in that case, use an appropriate JDK for the release being tested.

## 6. Generating Default Javadoc to Obtain a Reliable Baseline CSS

From the root directory:

~~~bash
javadoc -encoding UTF-8 -d out/default -sourcepath src demo.docs
~~~

Reading the options:
- `-encoding UTF-8`: how to read Java sources containing Unicode characters.
- `-d out/default`: places generated documentation in a separate folder.
- `-sourcepath src`: locates package `demo.docs` under `src/demo/docs`.
- `demo.docs`: package to include in documentation.

Once the command succeeds, open:
- `out/default/index.html` — API docs entry point.
- `out/default/demo/docs/Greeting.html` — class page.

**Do not expect a fixed “exact stdout” for the `javadoc` command**: the tool may print different filenames, warnings, and diagnostic lines depending on JDK, locale, and sources. Reliable verification is a **successful exit code and valid HTML/CSS files**.

### Inspecting the Baseline CSS Generated by That JDK

In the standard doclet output, the documentation usually includes a primary CSS file, for example **`out/default/stylesheet.css`**. On supported JDKs, this is a practical starting point for a replacement theme.

~~~bash
ls -l out/default/stylesheet.css
~~~

If that path differs on your JDK/doclet, **inspect which CSS file the generated HTML pages reference**, rather than hardcoding a filename. The `--main-stylesheet` option can take an input CSS name other than `stylesheet.css`; do not infer which CSS was loaded solely from filenames.

### Why Perform the Default Step First?

A short CSS file written from scratch easily omits:
- Navigation bar and active states.
- Class and method summary/detail tables.
- Narrow-screen breakpoints.
- Search input and controls.
- Fonts/spacing for code blocks.
- Print styles and focus states.

Taking the baseline CSS from **the same JDK build** starts you with selectors/variables aligned with the HTML that build produces, lowering the risk of broken layouts.

## 7. Primary Workflow: Creating `brand-main.css` by Editing the Baseline Stylesheet

### 7.1. Copying the Default Stylesheet

Example on Linux/macOS or a compatible shell:

~~~bash
mkdir -p styles
cp out/default/stylesheet.css styles/brand-main.css
~~~

**This is the pivotal step:** `brand-main.css` initially contains all rules generated by the standard doclet. We will edit selectively **without deleting the baseline**.

On Windows PowerShell, you can use:

~~~powershell
New-Item -ItemType Directory -Force styles
Copy-Item out/default/stylesheet.css styles/brand-main.css
~~~

Make sure you are in the project root directory. Copying from the wrong path leaves you without valid input CSS for the next step.

### 7.2. Adjusting Rules with Controlled CSS

At the end of **`styles/brand-main.css`**, append:

~~~css
/* Brand overrides appended to the matching Javadoc base theme. */
:root {
    --body-background-color: #f6f9fc;
    --body-text-color: #243345;
    --link-color: #155eac;
    --navbar-background-color: #e1edfa;
    --navbar-text-color: #172f4d;
}

body {
    background-color: #f6f9fc;
    font-family: system-ui, -apple-system, "Segoe UI",
                 Arial, sans-serif;
}
~~~

**Important version notes:**
- CSS custom properties like `--body-background-color`, `--link-color`, `--navbar-background-color` are described in the **official Javadoc CSS Themes Guide on modern JDKs (e.g., JDK 21/25)**.
- CSS custom properties are modern CSS technology, yet **the default stylesheet of an early JDK 10 Javadoc may not use these exact custom property names**. A CSS variable that the stylesheet does not reference will not change the appearance on its own.
- When using JDK 10 or another JDK, **inspect that build's default CSS** and edit the rules that actually exist, rather than assuming current CSS variables work on every release.
- The `body` rule above applies direct changes (font/background), though the actual theme may have selectors with higher specificity; verify the output.

**CSS is not Java source.** It must reside in a separate `.css` file, not pasted into Javadoc comments expecting the tool to turn it into a stylesheet.

### 7.3. Generating Documentation with the Replacement Main Stylesheet

~~~bash
javadoc -encoding UTF-8 -d out/branded --main-stylesheet styles/brand-main.css -sourcepath src demo.docs
~~~

After a successful run:
1. Open `out/branded/index.html`.
2. Open `out/branded/demo/docs/Greeting.html`.
3. Inspect the navigation bar, class summary, method detail, links, and fonts.
4. Verify the stylesheet linked in HTML exists inside the **published output directory**.
5. Visually compare against `out/default` to confirm only intended parts changed.

**Why check the linked file?** The input CSS path is `styles/brand-main.css`, but the final HTML must reference the resource **inside the output tree** you deploy. Do not publish HTML while forgetting the CSS generated/copied by the doclet.

### 7.4. Inspecting HTML with Browser DevTools

Open the class file in a browser. In Developer Tools:
- **Elements/Inspector** tab: find the `<link rel="stylesheet" ...>` tag.
- **Network** tab: verify CSS requests succeed with no 404s.
- **Computed styles** tab: see which rule determines `background-color`, fonts, and link colors.
- **Console** tab: watch for resource or related script errors.

**Do not check only the CSS file itself**: what needs confirmation is that the **generated Javadoc HTML actually uses that file and renders properly**.

## 8. When You Only Need to Change a Few Colors: Use `--add-stylesheet`

This is the approach Oracle recommends in the CSS Themes Guide when keeping the default theme.

Create **`styles/overrides.css`**:

~~~css
/* Small, optional overrides for recent Javadoc default themes. */
:root {
    --body-background-color: #f6f9fc;
    --body-text-color: #243345;
    --link-color: #155eac;
    --navbar-background-color: #e1edfa;
}

body {
    font-family: system-ui, -apple-system, "Segoe UI",
                 Arial, sans-serif;
}
~~~

Run:

~~~bash
javadoc -encoding UTF-8 -d out/added --add-stylesheet styles/overrides.css -sourcepath src demo.docs
~~~

In `out/added`, the **default CSS remains the baseline**. `overrides.css` merely adds the declarations you want to adjust. On modern JDKs whose default stylesheet uses the custom properties listed above, this is usually simpler and easier to maintain.

### If You Only Want to Change Fonts and Colors, Why Not Use Main Anyway?

With `--main-stylesheet`, the doclet does not keep the baseline for you; if the file only has a few rules, navigation/tables/layout can lose their styling. `--add-stylesheet` avoids this drawback because the default CSS is still loaded.

**In short:**
- `--main-stylesheet`: replaces the CSS **baseline**.
- `--add-stylesheet`: adds an **override layer**.

Do not treat the two options as synonyms; the difference is **substantively technical**, not merely naming.

## 9. CSS Cascade and Rule Application Order

Javadoc generates HTML, while applying CSS is the **browser's** job under the CSS cascade rules:
1. Validly linked or declared stylesheets.
2. Origin, importance, cascade layer (if used), specificity.
3. Source order when other factors tie.
4. Inheritance and CSS custom properties.
5. Media queries, hover/focus states, browser/OS preferences.

Example:

~~~css
a {
    color: #155eac;
}

a:hover {
    color: #0a3970;
}
~~~

If the Javadoc stylesheet has a **more specific** selector, the `a` rule may not win. Thus when "CSS has no effect", inspect **Computed styles** and **CSS specificity** rather than immediately sprinkling `!important`.

### Why Is Overusing `!important` Harmful?

A rule like:

~~~css
a {
    color: purple !important;
}
~~~

may beat many default rules, yet also override colors for:
- Navigation links;
- Disabled/inactive states;
- Selected tabs;
- Code links;
- Contrast/accessibility states.

**Prefer** modifying the right CSS variable or an appropriately scoped selector, then testing the whole UI. Only use `!important` for a well-understood reason after testing related states.

### CSS Variables in Modern Javadoc

The Oracle JDK 25 Javadoc CSS Themes Guide documents property names such as:

| CSS Variable | Purpose |
| --- | --- |
| `--body-font-family` | Body font |
| `--code-font-family` | Code font |
| `--body-font-size` | Base font size |
| `--code-font-size` | Code font size |
| `--body-background-color` | Page background |
| `--body-text-color` | Main text color |
| `--section-background-color` | Section region background |
| `--detail-background-color` | Detail region background |
| `--navbar-background-color` | Navigation bar background |
| `--navbar-text-color` | Navigation bar text color |
| `--link-color` | Link color |
| `--link-color-active` | Active link color |
| `--border-color` | Border color |
| `--table-border-color` | Table border color |
| `--search-input-background-color` | Search input background |
| `--search-input-text-color` | Search input text color |

When variables are declared on `:root`, rules referencing them via `var(--...)` can pick up the new values.

**Compatibility:** the names and count of CSS variables are part of a **Javadoc version-specific CSS theme**, not an immutable API across every JDK since Java 10. Before upgrading a build, inspect the newly generated stylesheet and corresponding theme docs.

## 10. Why Must the Main Stylesheet Match the Doclet-Generated HTML?

Changing CSS changes presentation, yet you do not control the internal markup emitted by the standard doclet across versions.

Examples of components needing styles:
- Header, navbar, package/class lists.
- Class summary and method summary.
- Search box, filter tabs, focus/selected states.
- Inline code and code blocks.
- Wide API tables and columns with long signatures.
- Deprecated/since/annotation notes.
- Links to inherited methods.
- Mobile/responsive layout.
- Print output and dark/light color preferences if used.

A CSS file that looks "good" on `index.html` might cause `Greeting.html` method tables to overflow. Inspect **multiple page types**, not just the landing page.

### Do Not Rely Blindly on Old CSS Selectors

Javadoc HTML output can evolve between JDK 10, 17, 21, and 25:
- Class names or HTML structure may be refined.
- Navigation/search UI changes.
- New CSS variables are added or existing ones change usage.
- Specific selectors can differ.

Consequently, **do not take an old JDK 10 stylesheet, apply it to JDK 25 HTML**, and assume everything works cleanly. With `--main-stylesheet`, keep a CSS baseline from the same JDK build or test every case thoroughly if developing an independent theme.

### Changing the Theme Does Not Change Javadoc Content

`--main-stylesheet` does not automatically:
- Add or remove classes in documentation.
- Alter Java source parsing.
- Fix `@param` or `@return` content.
- Convert Javadoc HTML to PDF.
- Modify Java bytecode compiled by `javac`.
- Increase API security or expose private members.

It affects only **CSS assets and how browsers render the HTML**.

## 11. Verifying Output via Command Line and Browser

After generating `out/branded`, verification has multiple layers.

### 11.1. Verify Command Success

- `javadoc` exits with a success status.
- No errors about failing to read the input CSS file.
- HTML is generated under `-d`.
- A CSS file is referenced by the HTML.
- Expected class/package pages exist for publication.

A zero exit code **is not enough** to conclude the styling is right; CSS can be syntactically valid yet fail to apply intended selectors.

### 11.2. Verify Resource Links

Open the **class page** in a browser and find `<link rel="stylesheet" ...>`. The path in HTML follows the **output structure**, not necessarily the source path passed to `--main-stylesheet`.

In a typical Javadoc project, the primary stylesheet is placed at the output root or a doclet-chosen directory. Instead of hardcoding the final name, inspect the generated HTML itself.

Assets referenced by CSS via `url(...)` must also be checked in DevTools Network. A CSS file can load while its images/fonts return **404** if not packaged properly.

### 11.3. Compare Before and After

Compare:
- `out/default/index.html` vs. `out/branded/index.html`.
- `out/default/demo/docs/Greeting.html` vs. `out/branded/demo/docs/Greeting.html`.
- `out/default` vs. `out/added` if present.

Compare via screenshots or manual review:
- Are headings and body text easy to read?
- Do summary tables preserve layout?
- Do search/filter controls still work?
- Are link hover/focus states clearly visible?
- Does content overflow on narrow screens?
- Are code blocks clipped or obscured?

### 11.4. Test Across Multiple Viewports

A straightforward checklist:
1. Wide desktop screen.
2. Tablet viewport.
3. Small mobile viewport.
4. 200% zoom.
5. `Tab`/`Shift+Tab` to inspect keyboard focus.
6. Print preview if users print documentation.

**“Looks fine on the CSS author's laptop” is not enough to prove a main stylesheet is safe to ship.**

## 12. Common Mistakes When Using `--main-stylesheet`

### Mistake 1 — Passing a CSS File with Only a Few Lines

~~~bash
javadoc --main-stylesheet styles/colors-only.css -d out/docs -sourcepath src demo.docs
~~~

If `colors-only.css` only changes colors, **the standard doclet's baseline CSS was replaced**, leaving many components unstyled.

**Fix:** use `--add-stylesheet` for minor property tweaks, or copy the full default stylesheet and edit it.

### Mistake 2 — Confusing `--main-stylesheet` with `--add-stylesheet`

The two options are **not equivalent**. One replaces the entire default stylesheet; the other appends a new stylesheet.

**Fix:** clarify the goal: deep baseline replacement or selective override.

### Mistake 3 — Relative CSS Path Resolved Incorrectly

For example, running `javadoc` from another directory while still passing `styles/main.css`. The tool may fail to locate the file.

**Fix:** run from the project root, use accurate relative paths or environment-appropriate absolute paths. Do not construct paths relative to Java files without knowing the working directory.

### Mistake 4 — Copying a Stylesheet from a Different JDK

Markup and CSS selectors can drift out of sync, breaking navigation/tables/search.

**Fix:** generate default Javadoc from the exact build JDK first to grab the baseline CSS, or run full tests when migrating themes.

### Mistake 5 — Editing CSS Variables on a JDK That Does Not Use Them

For instance, changing `--body-background-color` when the active version's stylesheet does not reference that variable. Nothing may change visually.

**Fix:** read the actual default CSS and use selectors/variables supported by that JDK.

### Mistake 6 — Having CSS in the Source Directory Without Linking It in HTML Output

Putting CSS inside `src` does not automatically apply it to Javadoc output.

**Fix:** pass the proper option when invoking `javadoc`, and check HTML links and generated assets.

### Mistake 7 — Browser Still Displays the Old Theme

May be caused by caching, opening `out/default` instead of `out/branded`, or the build tool not rerunning.

**Fix:** hard refresh, check Network/Computed, verify output path and CSS timestamp/size.

### Mistake 8 — Overusing `!important` to Force Every Color

Can break selected, focus, nav link, or contrast states.

**Fix:** use CSS variables or properly targeted selectors, and check accessibility.

### Mistake 9 — Forgetting to Copy Fonts/Images Referenced by CSS

CSS contains `url("../images/logo.svg")` or external fonts, yet only HTML/CSS is published. The browser reports 404.

**Fix:** manage assets at valid paths in output/deployment; check browser Network and packaging steps.

### Mistake 10 — Broken Styling When Changing JDK Versions

Javadoc builds change HTML/CSS structure or variables while custom main CSS stays frozen.

**Fix:** pin the JDK version for doc generation and run regression tests when upgrading JDKs.

### Mistake 11 — Thinking `-stylesheetfile` Is the Only Way

On newer JDKs, `--main-stylesheet` is preferred. The older alias is still documented in manuals, but the long name is clearer.

### Mistake 12 — Trying to Build a Runtime Theme Switcher Using Main Stylesheet

`--main-stylesheet` is a **build-time doc generation option**, not a Java runtime API for end users to toggle themes.

**Fix:** supporting multiple themes or user-selectable dark mode requires custom CSS/browser design tested on Javadoc output; do not expect the CLI option to provide a theme toggle button.

### Mistake 13 — Inspecting Only `index.html`

Class and method detail pages contain many tables, code blocks, and navigation controls absent from the index. Missing CSS may not show up on `index.html`.

### Mistake 14 — Editing the Output Stylesheet After Each Build

The next Javadoc build may **overwrite manual edits**.

**Fix:** store source CSS in version control and wire `--main-stylesheet` into the build configuration.

### Mistake 15 — Forgetting to Verify Which Actual CSS File HTML Uses

Merely having the option in the command does not prove the right CSS applied: inspect `<link>` tags, Network, and Computed styles.

### Mistake 16 — Using External CSS from Uncontrolled Sources

`@import`, remote fonts, or background URLs can make documentation depend on external networks or issue unintended requests, affecting privacy/security.

**Fix:** review CSS and asset URLs, restricting resources from unapproved domains.

## 13. Accessibility and UI Quality

An API documentation theme does not just need to look "pretty". Javadoc pages are often read for extended stretches, searched rapidly, and navigated via keyboard.

### Color Contrast

Check:
- Body text against background.
- Links in normal, hover, and focus states.
- Navbar text and selected tabs.
- Disabled/inactive labels.
- Code syntax or blocks.
- Table headers and alternating row backgrounds.

Setting very faint link colors on light backgrounds hurts readability. **Do not judge contrast by eye alone**; use checkers aligned with current WCAG standards.

### Focus, Keyboard, and Search

Do not remove `outline` or focus indicators without replacing them with an equivalent design. Test:
- `Tab` navigation across links/controls.
- Search input.
- Filter/sort tabs if present.
- Skip navigation or accessibility helpers generated by the doclet.
- Keyboard activation.

### Responsive Design

Method signature pages can be wide. The stylesheet should:
- Prevent tables from breaking at small viewports.
- Keep reasonable widths and wrapping.
- Avoid hiding important content when zoomed.
- Avoid tiny font sizes or cramped spacing.

### Print Styles and Color Preferences

If documentation is printed or exported to PDF via browser, inspect print preview. Do not enforce a dark-only theme while ignoring print styles if readers print pages.

When using CSS media queries like `prefers-color-scheme`, test both light and dark modes, preserve contrast, and do not assume OS-synced theming is provided automatically by `javadoc --main-stylesheet`.

## 14. Safety and Security When Publishing Customized Javadoc

### 14.1. Docs and Stylesheets Are Managed Artifacts

A CSS file can contain:
- `@import` pointing to external domains.
- `url(...)` loading external images/fonts.
- Data URLs accidentally embedding tokens or internal details.
- CSS rules hiding content that reviewers assume is safe.

**Do not embed secrets in CSS URLs or generated Javadoc.** For public documentation, review URLs and assets before publishing; for internal documentation, protect access paths and artifact pipelines.

### 14.2. CSS Does Not Replace API Exposure Controls

`--main-stylesheet` does not control which classes/methods appear in docs. **Do not use `display: none` to "hide" sensitive APIs**: the content still exists in HTML and remains discoverable via view-source or the search index.

To control documentation scope, use appropriate Javadoc visibility options and API/publication policies, not CSS.

### 14.3. Do Not Abuse Scripts or CSS Hacks

The standard doclet has its own mechanisms for scripts/CSS, and adding untrusted scripts poses XSS/privacy risks or breaks the UI. For changing colors/fonts, **additional CSS suffices**; JavaScript is unnecessary.

### 14.4. Proper Static Deployment

Generated Javadoc can be hosted as static files; ensure:
- All corresponding HTML/CSS/scripts/assets remain intact.
- Valid MIME types are served by the web server.
- CSP/cache policies are checked if present.
- Unreviewed source files are excluded from public artifacts.
- Versioning and rollback exist for docs.

## 15. Integrating with CI/Build Tools

Many projects use the **Maven Javadoc Plugin**, **Gradle Javadoc task**, or custom pipelines instead of running `javadoc` manually in a terminal. The invariant is that the **standard doclet must receive the right option and CSS input**.

### Using the CLI in CI

A simple pipeline might run:

~~~bash
java --version
javadoc --version
javadoc -encoding UTF-8 -d out/default -sourcepath src demo.docs
javadoc -encoding UTF-8 -d out/branded --main-stylesheet styles/brand-main.css -sourcepath src demo.docs
~~~

If the main CSS is copied from default Javadoc in an earlier build step, ensure that CSS preparation runs **before** consuming it. A more stable workflow stores a **reviewed custom main CSS** in the repository and updates it when upgrading the JDK/doclet.

### With Maven/Gradle

Do not copy a random plugin property from an old blog post. Plugin versions and configuration APIs evolve over time. Instead:
- Identify which JDK's `javadoc` the plugin/toolchain executes.
- Pass **`--main-stylesheet`** to the standard doclet using the mechanism supported by that plugin.
- Store CSS in a stable repository/config path.
- Inspect the effective command line and generated HTML.
- Pin appropriate Java toolchain/plugin versions and retest upon upgrades.

**A passing build does not mean the CSS was applied.** Add an artifact check verifying the CSS link plus a UI smoke test.

### Reproducibility

Record in build reports:
- JDK vendor/version/build used to generate docs.
- Maven/Gradle plugin or script version.
- Hash/commit of the CSS source.
- Paths for `-d`, `--main-stylesheet`, and additional stylesheets.
- Important standard doclet options.
- Link/asset/HTML verification results.
- Intentional differences from the default.

When upgrading the JDK:
1. Generate default docs using the new JDK.
2. Compare the new stylesheet/classes/variables against the old custom main CSS.
3. Update the theme.
4. Run HTML/accessibility/visual tests.
5. Keep a rollback plan in case the site regresses.

## 16. Step-by-Step Checklist Before Publishing

1. Is it the right **JDK and standard doclet**?
2. Does the `--main-stylesheet` CSS exist, use UTF-8, and get read properly?
3. Is the path resolved accurately relative to the build working directory?
4. If only overrides are needed, was `--add-stylesheet` considered?
5. If replacing main CSS, did you start from the default stylesheet of the **same JDK build**?
6. Are the CSS variables/selectors actually supported by that JDK's default theme?
7. Are generated HTML and CSS placed correctly under `-d`?
8. Does the CSS file linked by HTML exist and get published?
9. Does browser Network show zero CSS/font/image 404s?
10. Do Computed styles reflect the intended colors/fonts?
11. Do package pages, class pages, and method summary/detail display cleanly?
12. Do the navbar, search, tabs, and links work?
13. Are light/dark (if present), mobile, and 200% zoom readable?
14. Do keyboard focus and color contrast meet accessibility standards?
15. Is print preview reasonable?
16. Does CI regenerate docs cleanly from source CSS without manual output edits?
17. On JDK upgrades, are there visual regression tests for the theme?
18. Are remote CSS/assets, security, and privacy managed?
19. Are links/JS assets and output formatting tested?
20. Is there a rollback plan or preserved previous docs artifact?

## 17. Short Q&A

**Q1. What does `--main-stylesheet` do?**  
It specifies a CSS file that **replaces the default stylesheet** for HTML generated by the Javadoc standard doclet.

**Q2. What happens if no option is passed?**  
The standard doclet generates and uses the default CSS of the running JDK version.

**Q3. Is `--add-stylesheet` the same as `--main-stylesheet`?**  
No. It appends CSS on top of the default stylesheet, suited for selective overrides.

**Q4. If I only want to change background color, which should I use?**  
Usually **`--add-stylesheet`**, so you avoid copying and maintaining the entire baseline CSS.

**Q5. If replacing the main stylesheet is required, where do I start?**  
Generate default Javadoc using the exact build JDK, copy the default `stylesheet.css`, then customize in a controlled way.

**Q6. Must the CSS file be named `stylesheet.css`?**  
No. `--main-stylesheet` accepts a path to a stylesheet file with any name you choose.

**Q7. Was `-stylesheetfile` removed from modern JDKs?**  
Oracle JDK 25 documentation still notes it as an alternate form; **`--main-stylesheet` is preferred**.

**Q8. Can `:root` variables be used to change colors?**  
Yes, on modern Javadoc themes that use them. Always verify variable names and the specific default stylesheet version.

**Q9. Why does a CSS file with just a few lines break the layout?**  
Because with `--main-stylesheet`, the default CSS is replaced; a tiny file lacks rules for the navbar, tables, and layout.

**Q10. Does CSS affect `.class` files or Java logic?**  
No. It affects generated documentation assets and browser rendering.

**Q11. Will JDK 17 CSS always work cleanly for JDK 25?**  
Not guaranteed. HTML structure/selectors/variables can change as the standard doclet evolves.

**Q12. Do I need to open a class page to test?**  
Yes. `index.html` can be simpler than class/method documentation.

**Q13. Is the CSS passed as an input source path or output path?**  
The option takes the **input** CSS path; the doclet generates/copies the resource to the output. Always check links in the HTML output.

**Q14. Does `--main-stylesheet` create a dark mode toggle automatically?**  
No. Supporting browser or runtime theme switching requires custom CSS/UI design.

**Q15. Can I hide sensitive APIs from docs using CSS alone?**  
Unsafe. HTML/view-source/index can still contain those APIs; use publication filtering mechanisms instead.

**Q16. Why haven't link colors changed even though the CSS loaded?**  
Could be selector specificity, order, an unused CSS variable, or caching. Check DevTools Computed/Network.

**Q17. Does Javadoc exiting successfully guarantee zero UI flaws?**  
No. Inspect HTML assets, run visual QA, and test accessibility.

**Q18. Do Maven or Gradle change the meaning of the option?**  
They do not change the standard doclet's definition, though how the plugin passes the option and CSS path must match your build config version.

## 18. Summary

- Javadoc standard doclet's **`--main-stylesheet`** **replaces the default CSS** with a stylesheet you supply. This feature existed in Java 10 and remains documented in modern JDKs.
- **`--add-stylesheet`** retains the default CSS and loads extra CSS for overrides, usually preferable when changing only a few properties.
- **`-stylesheetfile`** is an equivalent form still noted in the manual, though **`--main-stylesheet`** is preferred.
- When replacing the main CSS, **start from the default stylesheet of the exact build JDK**, rather than writing a minimal file and expecting the full Javadoc UI to keep working.
- In newer JDKs, many color/font tweaks can be done via **CSS custom properties** such as `--body-background-color` and `--link-color`; verify against your theme version.
- Build a complete Java example, generate default docs, copy the baseline CSS, customize CSS, generate branded docs, and verify **generated HTML, asset links, and browser rendering**.
- Styling does not affect Java code/bytecode, does not protect sensitive APIs, and does not automatically create runtime theme switchers.
- Before publishing, check **contrast, keyboard focus, responsiveness, print, CSS assets, and security**, and retest on every JDK upgrade.
- For CI/production, version-control CSS sources, pin the toolchain, review diffs against defaults, and keep a rollback plan.

**Official references still applicable:**
- [Oracle Java SE 10 — javadoc tool, `--main-stylesheet` and `--add-stylesheet`](https://docs.oracle.com/javase/10/tools/javadoc.htm).
- [Oracle Java SE 17 — The javadoc Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html).
- [Oracle Java SE 25 — The javadoc Command: main stylesheet and additional stylesheets](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html).
- [Oracle Java SE 25 — JavaDoc CSS Themes Guide](https://docs.oracle.com/en/java/javase/25/javadoc/javadoc-css-themes.html).
- [Oracle Java SE 21 — Programmer’s Guide to JavaDoc CSS Themes](https://docs.oracle.com/en/java/javase/21/javadoc/javadoc-css-themes.html).
- [Dev.java — Javadoc, the Documentation Generator](https://dev.java/learn/jvm/core-tools/javadoc/).
