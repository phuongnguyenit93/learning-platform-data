# CSS Load Order and Style Override Rules in Javadoc (Java 10+)

## 1. Lesson Objectives

`javadoc` is the JDK tool that uses Java sources and **documentation comments** to generate HTML API documentation. The **standard doclet** creates the HTML structure, navigation, member tables, and **CSS stylesheets** controlling colors, fonts, spacing, hover/focus states, screen rendering, and print rendering.

A common need is changing brand colors or font sizes in Javadoc while **keeping the existing working layout, navigation, and accessibility rules**. Two questions arise here:

1. **In what order does Javadoc load stylesheets?** When using one or more `--add-stylesheet` options, which file appears before or after the default stylesheet?
2. **If multiple rules apply, which rule wins?** Does loading later always override everything?

The answer must consider **two layers**:

- **Javadoc layer:** the standard doclet selects and links CSS files in the generated HTML.
- **Browser layer:** the **CSS cascade** algorithm determines the final value for each property based on origin, `!important`, cascade layers, specificity, and source order.

This knowledge has been relevant since **Java 10**, because JDK 10's `javadoc` documentation already described both `--add-stylesheet` and `--main-stylesheet`. Those options **still exist in Oracle JDK 25/26**, so there is no need to rely on outdated doclet customization tricks. For CSS structure and variable names in modern Javadoc, refer to the **exact JDK generating the docs** rather than assuming every release's HTML/CSS is identical.

After this lesson, you will know how to:

- Use `--add-stylesheet` to **add** CSS without dropping the default stylesheet.
- Use `--main-stylesheet` to **replace** the primary stylesheet, and understand when not to do so.
- Read the order of `<link rel="stylesheet">` elements in the output HTML.
- Explain why **with equal specificity, the later rule wins**, along with important exceptions.
- Use Javadoc's **CSS custom properties** like `--body-font-size` and `--link-color` to adjust themes with low DOM coupling.
- Create a standalone Java program, two CSS files, and Javadoc documentation **runnable on JDK 17+**.
- Diagnose why CSS fails to apply due to selectors, specificity, asset paths, cache, dark/light modes, media queries, or missing files.
- Build a repeatable Javadoc testing workflow in CI.

## 2. What Does Javadoc Generate?

Minimal flow:

~~~text
src/example/docs/Greeting.java
       |
       |  javadoc + standard doclet
       v
site/
  index.html
  example/docs/Greeting.html
  resource-files/
      stylesheet.css
      01-brand.css
      02-overrides.css
      ... other doclet-generated resources
       |
       |  Browser reads HTML + CSS
       v
API page styled by the CSS cascade
~~~

This is an **illustrative structure verified with OpenJDK 24**. Names and locations of some resources may change between JDK releases; **do not hardcode internal paths** of generated docs as a stable integration interface.

Javadoc does not "pick the final color" for an HTML element. It generates documents containing links to CSS. The **browser** executes the cascade, computing final values for `color`, `font-size`, `background-color`, etc.

**Example:**

~~~html
<link rel="stylesheet" href="../../resource-files/stylesheet.css">
<link rel="stylesheet" href="../../resource-files/01-brand.css">
<link rel="stylesheet" href="../../resource-files/02-overrides.css">
~~~

If the relevant style rules share the same origin, layer, importance, and specificity, declarations from the file linked **later** can win. However, if an earlier selector is stronger or uses `!important`, do not assume the newer rule automatically wins.

## 3. Two Current CSS Configuration Options

### 3.1. `--add-stylesheet`: Adding to the Default

Example:

~~~bash
javadoc -d site --add-stylesheet css/01-brand.css src/example/docs/Greeting.java
~~~

Meaning:

- The standard doclet still generates and links the default stylesheet.
- `css/01-brand.css` is added to the output CSS set.
- Additional CSS can **selectively override** properties of the default theme.
- No need to copy the entire original stylesheet into the repository.
- This is the **preferred choice** when changing only brand colors, fonts, spacing, or a few small areas.

Oracle's Javadoc CSS Themes guide states this exact goal: creating a custom theme by **adding** a stylesheet and overriding only what is needed.

### 3.2. `--main-stylesheet`: Replacing the Main Stylesheet

Example:

~~~bash
javadoc -d site --main-stylesheet css/full-theme.css src/example/docs/Greeting.java
~~~

Meaning:

- Javadoc's default CSS is **replaced** by `full-theme.css` in the main stylesheet slot.
- The replacement file **must take responsibility** for styles/layout needed across the whole documentation site.
- If the file only has `:root { --link-color: ...; }`, you may lose layout, font sizing, navigation, tables, or interactions defined by the original stylesheet.
- Use when the project genuinely needs a comprehensive theme with multi-page/JDK-version test coverage.

`--main-stylesheet` is the form recommended by the Oracle man page. The alternate `-stylesheetfile` syntax is also documented, though new examples should prefer the clearer `--main-stylesheet` name.

### 3.3. Comparing the Choices

| Goal | Reasonable Option | Notes |
| --- | --- | --- |
| Change link color | `--add-stylesheet` | Preserves default CSS |
| Increase font size | `--add-stylesheet` | Prefer corresponding CSS variable |
| Add a theme layer for dark/light mode | `--add-stylesheet` | Test across enough environments |
| Adjust a few selectors | `--add-stylesheet` | Avoid deep coupling to HTML structure |
| Replace the entire visual design | `--main-stylesheet` | Requires complete CSS, maintained alongside JDK |
| Replace main CSS and append a final override layer | Combine both options | Check order in generated HTML |
| Style only code sample areas | `--add-stylesheet` | Use minimal selectors/variables |
| Need to alter Javadoc content/DOM | Not CSS | Edit doc comments/doclet/templates properly |

**Do not** use replacing the main stylesheet as the fix for every styling issue. For small tweaks, add CSS so you continue benefiting from Javadoc's compatibility, responsive, and accessibility improvements.

## 4. Loading Multiple Stylesheets: Actual Order

`--add-stylesheet` can be passed multiple times:

~~~bash
javadoc -d site   --add-stylesheet css/01-brand.css   --add-stylesheet css/02-overrides.css   src/example/docs/Greeting.java
~~~

With **OpenJDK 24**, practical testing showed in the class page `example/docs/Greeting.html`:

~~~html
<link rel="stylesheet" type="text/css"
      href="../../resource-files/jquery-ui.min.css" title="Style">
<link rel="stylesheet" type="text/css"
      href="../../resource-files/stylesheet.css" title="Style">
<link rel="stylesheet" type="text/css"
      href="../../resource-files/01-brand.css" title="Style">
<link rel="stylesheet" type="text/css"
      href="../../resource-files/02-overrides.css" title="Style">
~~~

Resulting order:

1. There may be CSS resources serving Javadoc UI components, such as `jquery-ui.min.css` in the tested build.
2. **`stylesheet.css`** is the default main stylesheet.
3. **`01-brand.css`** is linked after the main stylesheet.
4. **`02-overrides.css`** is linked after `01-brand.css`.

Javadoc **copied both custom stylesheets** into the output directory `resource-files`. Because the class HTML sits in a subpackage directory, the path `../../resource-files/...` is relative to that page's location.

**Do not assume** every JDK creates `jquery-ui.min.css`, keeps the exact same resource directory name, or emits the same number of links. These details are **JDK 24 observations**, not an immutable public interface. Inspect the generated HTML of the JDK you use.

### 4.1. Combining Main Stylesheet with Additional Stylesheets

Command:

~~~bash
javadoc -d site   --main-stylesheet css/full-theme.css   --add-stylesheet css/01-brand.css   --add-stylesheet css/02-overrides.css   src/example/docs/Greeting.java
~~~

In **OpenJDK 24**, the observed result placed the primary stylesheet `full-theme.css` in the slot replacing `stylesheet.css`, followed by `01-brand.css` and `02-overrides.css`.

~~~text
... internal Javadoc CSS resources ...
full-theme.css
01-brand.css
02-overrides.css
~~~

This combination works well for a **base theme → brand → local overrides** hierarchy, though avoid adding unnecessary layers when a single CSS file suffices.

### 4.2. “Loaded Later” Does Not Mean Finishes Downloading Later Over the Network

CSS **source order** is the order of stylesheets placed in the HTML document and the positions of their rules, **not** which finishes downloading first over the network. One CSS request may finish earlier or later due to caching or connection speed, yet the browser still uses the **stylesheet's position in document order** wherever source order matters.

Do not use `setTimeout`, scripts, or random reordering of network requests to fix the cascade; inspect `<head>` and the CSS rules instead.

## 5. CSS Cascade: Which Priority Layers Must Be Checked?

When **two or more declarations** target the same property on the same element, the browser does not just check "which line is last". The modern CSS cascade pipeline can be summarized as:

1. **Relevance:** does the rule apply (selector, `@media`, `@supports`, scope)?
2. **Origin and importance:** browser/user/author styles and whether `!important` is set.
3. **Cascade layers:** `@layer` order, including the difference between normal and important declarations.
4. **Specificity:** selector priority, e.g., ID, class, type.
5. **Scoping proximity:** when using `@scope` and prior levels tie, distance to the scope root.
6. **Source order:** if still tied, the declaration appearing **later** wins.

These factors belong to the **CSS standard**, not a special algorithm unique to Javadoc.

### 5.1. Simple Case: Same Selector, Same Layer, Same Importance

File linked earlier:

~~~css
/* 01-brand.css */
:root {
    --body-font-size: 15px;
    --link-color: #145a83;
}
~~~

File linked later:

~~~css
/* 02-overrides.css */
:root {
    --body-font-size: 17px;
    --link-color: #7b1fa2;
}
~~~

In both files:

- The selector is the identical `:root`.
- Both are in the author origin, unlayered by default, with no `!important`.
- They define the same custom properties on the same root element.

Therefore, in the normal case, **the file loaded later wins by source order**:

~~~text
--body-font-size = 17px
--link-color      = #7b1fa2
~~~

The result takes effect wherever Javadoc's stylesheet **uses** those variables via `var(...)`. If a JDK version's CSS changed how variables are used, re-inspect computed styles instead of just checking variable names.

### 5.2. Higher Specificity Can Win Even If Loaded Earlier

~~~css
/* 01-brand.css */
.content-container a {
    color: #aa2200;
}
~~~

~~~css
/* 02-overrides.css */
a {
    color: #0044aa;
}
~~~

If a link sits inside `.content-container` and both rules match:

- `.content-container a`: specificity **0-1-1**.
- `a`: specificity **0-0-1**.

The rule with a class + element is stronger, so **#aa2200** can win even though it lives in the earlier-loaded file (assuming equal origin/layer/importance and no other rules).

**Lesson:** When CSS at the end of a file fails to apply, do not keep moving the rule downward; inspect **specificity** in DevTools.

### 5.3. `!important` Outranks Normal Source Order

~~~css
/* In an earlier file */
.example-link {
    color: #a00000 !important;
}
~~~

~~~css
/* In a later file */
.example-link {
    color: #0055aa;
}
~~~

Within the same origin/layer, a declaration with `!important` beats a normal declaration even if it appears earlier.

Still, do not "fix" everything by slapping `!important` onto all custom CSS. That easily breaks themes, accessibility, dark mode, and maintenance. Understand the cause, choose the right selector/custom property, and reserve `!important` for clear reasons.

### 5.4. Cascade Layers Change Ordering Behavior

Modern CSS supports:

~~~css
@layer base {
    .example-link {
        color: #a00000;
    }
}

.example-link {
    color: #0055aa;
}
~~~

For **normal declarations**, unlayered styles normally take priority **over** styles inside a regular layer, even if the layered rule has a higher specificity selector. If two normal rules sit in different layers, the **later-declared layer** takes priority; with `!important`, layer order **reverses**.

For Javadoc, if you start using `@layer` to manage a theme, establish an explicit **layer order** and account for default rules that may be unlayered. Never reason purely as "my file loads last, so everything in it wins".

### 5.5. Inline Styles and Value Inheritance

HTML can contain:

~~~html
<p style="color: #111111">Example</p>
~~~

In many ordinary scenarios, an inline style in the **author origin** outranks a normal external stylesheet declaration for the same property. CSS inheritance also means a property set directly on an element can beat a value **inherited** from a parent, even if the parent's selector looks strong.

Javadoc's standard doclet generates a great deal of HTML with its own class names and structure. **Do not rely on inline styles inside doc comments for global theme customization**: it is hard to maintain and can violate accessibility or organizational policies.

## 6. CSS Custom Properties: A Low-Risk Override Mechanism

Modern Javadoc uses **CSS custom properties** for colors and typography. In the Oracle Javadoc CSS Themes Guide, examples are declared on `:root` so they can be inherited by descendant elements:

~~~css
:root {
    --body-font-size: 17px;
    --body-font-family: system-ui, sans-serif;
    --link-color: #145a83;
    --body-background-color: #ffffff;
    --body-text-color: #202124;
}
~~~

Some custom properties listed by Javadoc's guide:

| Variable | Target |
| --- | --- |
| `--body-font-family` | Regular body text font |
| `--code-font-family` | Code display font |
| `--body-font-size` | Base font size |
| `--code-font-size` | Code font size |
| `--body-background-color` | Main background color |
| `--body-text-color` | Main text color |
| `--link-color` | Link color |
| `--link-color-active` | Link color in certain states |
| `--navbar-background-color` | Navigation background |
| `--navbar-text-color` | Text on navigation |
| `--section-background-color` | Content section backgrounds |
| `--table-border-color` | Table border color |
| `--snippet-background-color` | Snippet/code block background |

These names come from the **official Javadoc CSS themes guide**, and in the JDK 24 experiment, `stylesheet.css` contained both `--body-font-size` and `--link-color`. Nevertheless, **theme variables are not a permanently immutable Java source API**. When upgrading the JDK, recheck the default stylesheet and which regions actually use each variable.

### 6.1. Why Does `:root` Fit Well?

`:root` selects the root element of the HTML document, usually `html`, with specificity **0-1-0**. Defining variables on the root allows them to be **inherited** by child elements. If the Javadoc theme has:

~~~css
a {
    color: var(--link-color);
}
~~~

then custom CSS:

~~~css
:root {
    --link-color: #145a83;
}
~~~

can change link colors without needing to know every selector for navigation and content links.

**However:** if another selector sets `color` explicitly on a link with higher priority, or a different CSS variable is used in a specific state, changing `--link-color` alone will not necessarily update every link.

### 6.2. Custom Properties Are Scope-Dependent

~~~css
:root {
    --link-color: #145a83;
}

.special-section {
    --link-color: #b30050;
}
~~~

A link inside `.special-section` can receive the redefined `--link-color` for that region via **inheritance**, rather than using the root value. Therefore, do not look only at `:root` and assume every link's computed color is identical.

### 6.3. Using `var()` with a Fallback Value

Example in custom CSS:

~~~css
.example-callout {
    border-color: var(--table-border-color, #aab3bb);
}
~~~

If `--table-border-color` has no valid cascaded value for that element, the fallback is used. Still, fallbacks **do not replace** compatibility checks: a variable that is declared yet holds a value invalid in the usage context can yield unintended results.

## 7. Complete Example: Java Source, Two CSS Files, HTML Docs

### 7.1. Project Structure

Create the following files:

~~~text
javadoc-css-demo/
  src/
    example/
      docs/
        Greeting.java
  css/
    01-brand.css
    02-overrides.css
  classes/        (created on compile)
  site/           (generated by Javadoc)
~~~

The names `01-brand.css` and `02-overrides.css` are deliberate: easy to read their **role** and **intended order**, while avoiding filename collisions when the doclet copies them to output.

### 7.2. Runnable Java Source

File **`src/example/docs/Greeting.java`**:

~~~java
package example.docs;

/**
 * A greeting utility used to demonstrate Javadoc CSS rules.
 */
public final class Greeting {

    /** Prevents instantiation. */
    private Greeting() {}

    /**
     * Builds a greeting.
     *
     * @param name name to greet
     * @return greeting text
     */
    public static String message(String name) {
        return "Hello, " + name + "!";
    }

    /**
     * Runs the example.
     *
     * @param args unused command-line arguments
     */
    public static void main(String[] args) {
        System.out.println(message("Java 10"));
    }
}
~~~

This program uses standard Java syntax and runs on **JDK 17+**. Javadoc comments are complete, including `@param`/`@return`, so **DocLint** can be enabled during doc generation without disabling quality checks.

### 7.3. First CSS File: Brand Variables

File **`css/01-brand.css`**:

~~~css
:root {
    --body-font-size: 15px;
    --link-color: #145a83;
}
~~~

This file is the **initial brand layer**. It does not duplicate Javadoc layout or touch internal DOM class names.

### 7.4. Second CSS File: Intentional Override

File **`css/02-overrides.css`**:

~~~css
:root {
    --body-font-size: 17px;
    --link-color: #7b1fa2;
}
~~~

Because the second file uses the **same `:root` selector** and same CSS properties with equal origin/layer/importance, when linked later it has higher source-order precedence than the first file. This creates an easily verifiable experiment without depending on an internal CSS class that might be renamed in the next JDK.

### 7.5. Compiling and Running the Program

From the `javadoc-css-demo` directory:

~~~bash
javac -d classes src/example/docs/Greeting.java
java -cp classes example.docs.Greeting
~~~

**Exact stdout:**

~~~text
Hello, Java 10!
~~~

Verified on OpenJDK 24. This step tests the Java program; it does **not** verify CSS page styling.

### 7.6. Generating Javadoc Documentation with Both Stylesheets

~~~bash
javadoc -Werror -Xdoclint:all -encoding UTF-8   -d site   --add-stylesheet css/01-brand.css   --add-stylesheet css/02-overrides.css   src/example/docs/Greeting.java
~~~

On **Bash/sh**, a trailing `\` acts as line continuation. **On Windows PowerShell**, do not use Bash-style line continuation; write the whole command on one line:

~~~powershell
javadoc -Werror -Xdoclint:all -encoding UTF-8 -d site --add-stylesheet css/01-brand.css --add-stylesheet css/02-overrides.css src/example/docs/Greeting.java
~~~

Option breakdown:

| Command Part | Effect |
| --- | --- |
| `-d site` | Sets the output directory, typically created by javadoc |
| `--add-stylesheet css/01-brand.css` | Adds the first CSS |
| `--add-stylesheet css/02-overrides.css` | Adds the second CSS |
| `-encoding UTF-8` | Reads sources as UTF-8; helpful for Vietnamese comments |
| `-Xdoclint:all` | Runs all DocLint check groups on HTML docs |
| `-Werror` | Treats Javadoc warnings as build errors |
| `src/example/docs/Greeting.java` | Source to document |

The command ran successfully on **OpenJDK 24**: `javac` returned exit code 0, `java` printed the exact stdout, `javadoc -Werror -Xdoclint:all` returned exit code 0 and copied the default stylesheet alongside both custom stylesheets. This verifies **documentation generation syntax and file structure**, not a direct pixel color measurement in a browser.

### 7.7. Opening and Inspecting the Documentation

The class page is generated at:

~~~text
site/example/docs/Greeting.html
~~~

On a system with a browser, open that file or serve `site/` through a suitable local HTTP server. In **View Source** or DevTools Elements, find the `<link rel="stylesheet">` tags:

~~~text
... stylesheet.css ...
... 01-brand.css ...
... 02-overrides.css ...
~~~

On OpenJDK 24, both custom stylesheets were copied into:

~~~text
site/resource-files/01-brand.css
site/resource-files/02-overrides.css
~~~

These are the **observed paths** of the tested build. If you use a different JDK, let the **generated HTML point you** to the corresponding CSS files.

## 8. Determining Which Rule Wins in the Example

Conflicting declarations:

| Property | `01-brand.css` | `02-overrides.css` | Expected Cascade Result |
| --- | --- | --- | --- |
| `--body-font-size` | `15px` | `17px` | **`17px`** |
| `--link-color` | `#145a83` | `#7b1fa2` | **`#7b1fa2`** |

**Condition:** same `:root` selector, same origin, same cascade layer, no `!important` declarations or higher-priority CSS rules. Custom property values are resolved by source order, and then declarations like `var(--body-font-size)`/`var(--link-color)` consume those computed values.

To prove it in the browser:

1. Open `Greeting.html`.
2. In DevTools, select the **`html`** element and inspect **Computed/Styles** for `--body-font-size` and `--link-color`.
3. Open `01-brand.css` and `02-overrides.css` in the Sources/Network tab to confirm their contents.
4. Check whether the later file's `:root` rule overrides the earlier file's declaration for the same property.
5. Select `body` or a specific link, inspect its actual computed properties (e.g., `font-size`, `color`) to confirm whether **that location** uses the variable or another CSS rule intervenes.
6. If the expected result does not appear, check `@media`, cascade layers, rule specificity, and browser cache.

**Do not equate:** "Root variable equals `#7b1fa2`" with "Every link is forced to be `#7b1fa2`". Another direct `color` selector or dark-mode rule may affect specific links.

## 9. Swapping the Two Files' Order: What Changes?

Try reversing them:

~~~bash
javadoc -d site-reversed   --add-stylesheet css/02-overrides.css   --add-stylesheet css/01-brand.css   src/example/docs/Greeting.java
~~~

In current Javadoc, when the generated HTML links CSS in the reversed order, **`01-brand.css`** becomes the file appearing later. With identical `:root` selectors and equal cascade conditions, the expected result flips to:

~~~text
--body-font-size = 15px
--link-color      = #145a83
~~~

This is a very useful test for demonstrating **source order**. If the computed result still does not change, it indicates another CSS factor is at play or the browser is serving cached resources. Never conclude `javadoc` "ignored the file" without checking HTML links and Network first.

### Avoid Creating Multiple CSS Files Unnecessarily

If a project only needs to change two variables, a single file:

~~~css
:root {
    --body-font-size: 17px;
    --link-color: #7b1fa2;
}
~~~

with one `--add-stylesheet` is sufficient and easier to maintain. Two files are used in this lesson to **clarify ordering and overriding**, not as a Javadoc requirement.

## 10. Using `--main-stylesheet` Properly

Experiment:

~~~bash
javadoc -d site-full   --main-stylesheet css/full-theme.css   --add-stylesheet css/02-overrides.css   src/example/docs/Greeting.java
~~~

`full-theme.css` **must be a complete stylesheet**, containing necessary layout/typography rules. Do not supply a CSS file containing just a few `:root` declarations and expect the docs to retain all styles from the default `stylesheet.css`.

### 10.1. Approach for a Comprehensive Theme

1. Generate sample docs using the exact **JDK being deployed**.
2. Inspect the primary stylesheet generated by Javadoc.
3. If a full replacement is required, use it as a **starting point for controlled edits** in line with your project's license/process; do not assume CSS structure stays invariant across JDKs.
4. Set `--main-stylesheet` to point to the complete file.
5. Run **DocLint**, inspect index/package/class pages, search UI, detail/summary tables, dark/light, narrow viewports, and print.
6. When updating the JDK, diff the JDK's HTML/CSS stylesheet changes and update your theme accordingly.

### 10.2. A Design-Flawed Example

~~~css
/* Insufficient to REPLACE the entire default stylesheet: */
:root {
    --link-color: #7b1fa2;
}
~~~

If you only need to change colors, use **`--add-stylesheet`**, not `--main-stylesheet` with a file lacking layout rules.

### 10.3. Combining Main and Added CSS

When using a complete main stylesheet alongside added CSS, **added** stylesheets in JDK 24 are linked after the main stylesheet. Even so, **a strong selector in main** or `!important` can still beat a weaker selector in added CSS. Link order does not grant absolute priority.

## 11. How Does `@import` Differ from `--add-stylesheet`?

You can also use CSS `@import`:

~~~css
@import url("./tokens.css");

:root {
    --link-color: #145a83;
}
~~~

According to CSS rules, a valid `@import` is processed in **source order at the position of the import declaration**. It generally must precede ordinary style rules (with limited exceptions like `@charset` and certain `@layer` statements per standard).

**However, in Javadoc builds** there is a trap:

- `--add-stylesheet` copies the specified CSS files into generated output.
- If custom CSS contains `@import "./tokens.css"`, the browser looks for `tokens.css` **relative to the URL of the copied CSS**.
- Javadoc **does not necessarily discover and bundle every file** referenced by `@import`, `url(...)`, or font rules.
- If the auxiliary file is missing at the new URL location, the browser gets 404/ERR_FILE_NOT_FOUND and styles fail to match expectations.

The clearest approach in this example is passing each CSS file directly via `--add-stylesheet`. If additional images/fonts/CSS are needed, configure an explicit **copy assets** step in your build pipeline and verify real URLs on the published site.

**Do not confuse** `@import` with Javadoc options: one is a CSS rule processed by the browser, the other is a parameter for the **doclet**.

## 12. Specificity: Practical Decision Table

In the following examples, assume **same author origin, no custom `@layer`, no animations/transitions, and no `!important`**.

| Selector | Specificity |
| --- | --- |
| `a` | `0-0-1` |
| `.member-signature` | `0-1-0` |
| `:root` | `0-1-0` |
| `.content a` | `0-1-1` |
| `#details a` | `1-0-1` |

The three parts are commonly represented as **ID – class/attribute/pseudo-class – type/pseudo-element**.

Example:

~~~css
/* Loaded earlier but stronger */
.content a {
    color: #b00020;
}

/* Loaded later but weaker */
a {
    color: #145a83;
}
~~~

If both selectors match, `.content a` has higher specificity, so the first declaration can win.

When debugging, answer step by step:

1. Does the custom file's selector actually match the element?
2. Is that property overridden by an **`important`** rule elsewhere?
3. Does any cascade layer alter precedence?
4. How does specificity compare between the two rules?
5. If those levels tie, which rule comes **later** in source order?
6. Is the property a **direct value** or a value using `var(...)` inherited from a parent?

**Do not inflate specificity haphazardly** with overly long selectors or repeated IDs: it may fix one page while creating maintenance headaches when Javadoc updates its DOM.

## 13. When Adjusting Colors, Check Accessibility and Dark Mode

Default Javadoc is built with strong readability and accessibility goals. A brand stylesheet should preserve:

- **Text contrast:** text/links legible on light and dark backgrounds.
- **Keyboard focus visibility:** links and controls keep clear focus indicators.
- **Hover/active/visited:** states remain distinguishable, not relying on color alone.
- **Text scaling:** increasing font size does not clip text or tables.
- **Responsive:** navigation and tables do not overflow narrow viewports.
- **Print:** documentation remains legible when printed/exported to PDF from a browser.
- **High contrast/forced colors:** do not force colors in ways that hide information.
- **Reduced motion:** avoid unnecessary animations.

An example color-scheme CSS rule (add only if tested by the project):

~~~css
@media (prefers-color-scheme: dark) {
    :root {
        --body-background-color: #202124;
        --body-text-color: #f1f3f4;
        --link-color: #9ecbff;
    }
}
~~~

This **does not guarantee** overriding every dark-theme variable/structure in current Javadoc. If Javadoc also defines its own media rules, inspect **Computed styles** in the browser with active `prefers-color-scheme`. Never set a fixed text color while ignoring background color, as that destroys contrast.

**Security warning:** do not inject untrusted scripts or HTML into doc comments just to alter CSS. Javadoc builds HTML docs from source, and unsafe content can compromise the security of the docs site. CSS should come only from controlled source/build assets.

## 14. Common CSS Issues in Javadoc

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Custom CSS missing from HTML | `javadoc` command missed `--add-stylesheet` or build used another option | Check effective build args and HTML `<head>` |
| HTML has link but CSS 404s | File not copied or wrong relative path | Check `href`, file in output, and deployment |
| Root variable changed yet links stay same | Specific rule sets different `color` or uses another variable | DevTools Computed/Styles on the actual link |
| Later file fails to beat earlier file | Specificity, `!important`, layers, or media | Check full cascade |
| `--main-stylesheet` breaks layout | Replacement CSS lacks base rules | Use `--add-stylesheet` for small overrides |
| Color changes on only some pages | Different DOM/selectors or CSS asset missing at nested paths | Test index, package, class, and member details |
| Same page behaves differently in dark mode | Media queries and theme-specific variables | Test light/dark and inspect computed styles |
| Browser shows stale CSS | Cache or un-updated CDN site | Hard reload/disable cache and check network response |
| CSS overridden after JDK upgrade | Default theme vars/selectors changed | Diff generated stylesheet and retest |
| CSS `@import` has no effect | Relative imported file was not deployed | Copy assets/verify real URL |
| Two files share the same name | Collision when copying to resource location, confusing config | Use unique names, avoid duplicate basenames |
| UI lost focus ring | Improper `:focus`/`:focus-visible` override | Restore keyboard focus affordance |
| Links have poor contrast | Brand color too close to background | Measure contrast across normal/hover/visited |
| `javap` was run instead of `javadoc` | Wrong JDK tool chosen | `javap` inspects class files; `javadoc` generates HTML docs |
| Styling changed yet package docs look old | Site build/deploy copied wrong folder | Clean output, verify published artifact |

To avoid stale artifact bugs, have CI **generate docs into a clean output directory for the current build**. However, **do not wipe directories indiscriminately** if a path is shared or contains important docs; clean only the designated build output.

## 15. Debugging CSS in DevTools in a Reliable Order

**Step 1 — inspect the actual opened HTML.** On the class page being debugged, open View Source/Elements and check the order of `<link rel="stylesheet">` tags. If the file is missing a link, it is a Javadoc/build issue, not specificity.

**Step 2 — inspect the actual loaded resources.** In the Network tab, check `stylesheet.css`, `01-brand.css`, `02-overrides.css`. Confirm status and response body. When opening offline via `file://`, font/resource loading or CORS can differ from HTTP deployment, so also test via a properly served site.

**Step 3 — inspect computed styles.** Select `html`, `body`, and the problematic link. See which declaration applies and which is struck through; DevTools typically displays file, line, and override reason.

**Step 4 — distinguish variables from actual properties.** If `--link-color` is right yet the link's `color` is wrong, look for a direct rule on the link or a shadowed custom property on an ancestor.

**Step 5 — check conditions.** Toggle light/dark, viewport width, zoom, and keyboard focus. An `@media print` rule will not apply on screen, even in the very last file.

**Step 6 — verify the build result in a real browser.** A `javadoc` exit code 0 only confirms doc generation succeeded; it is **not enough** to claim colors render right, contrast passes, or layout never overflows.

**Step 7 — document the minimal fix.** Once you find why it was overridden, prefer **minimal custom-property/selector edits** rather than scattering `!important` to paper over the issue.

## 16. Configuring the Javadoc Command in CI and Build Systems

General command for a simple Java module:

~~~bash
javadoc -Werror -Xdoclint:all -encoding UTF-8   -d build/api-docs   --add-stylesheet css/01-brand.css   --add-stylesheet css/02-overrides.css   src/example/docs/Greeting.java
~~~

In real projects, generation may target packages, source paths, or module paths; exact config depends on Maven, Gradle, or the build system. Ensure:

1. **JDK version** across CI and developers is consistent/recorded.
2. **CSS files are version-controlled** and present in the right working directory.
3. **Arguments preserve order**, especially multiple `--add-stylesheet` flags.
4. `-d` points to the **exact output artifact** to publish.
5. CI checks **warnings**, HTML links, and existence of CSS resources.
6. Include at least one browser/visual check when changing themes or upgrading the JDK.
7. When replacing the default stylesheet, include regression tests for navigation, search, and package/class/member pages.
8. Do not assume build plugins preserve option order without inspecting the effective command line.

**Note on Maven/Gradle:** plugin syntax changes across plugin versions, so this lesson avoids fabricating a plugin snippet that may already be outdated. Check the documentation of the **installed plugin version** to map `--add-stylesheet` into the Javadoc task, and inspect the actual generated command/output.

### 16.1. Testing File Existence and Source Order

For the example project:

~~~text
site/example/docs/Greeting.html
site/resource-files/stylesheet.css
site/resource-files/01-brand.css
site/resource-files/02-overrides.css
~~~

You can check output with:

~~~bash
test -f site/example/docs/Greeting.html
test -f site/resource-files/01-brand.css
test -f site/resource-files/02-overrides.css
~~~

`test -f` is for Unix shells. On PowerShell:

~~~powershell
Test-Path site/example/docs/Greeting.html
Test-Path site/resource-files/01-brand.css
Test-Path site/resource-files/02-overrides.css
~~~

**Also check the order in HTML** rather than only file existence. For instance, read the `link` elements in `Greeting.html` and verify the filename sequence. Avoid regexes strictly tied to every attribute of `<link>` because Javadoc may alter formatting or add attributes across JDKs.

### 16.2. Treating Warnings as Build Errors

`-Werror` is useful if you want Javadoc clean of warnings, yet does not replace web content inspection. `-Xdoclint:all` catches many doc-comment issues; `javadoc` output can still contain CSS problems that are not Java/DocLint errors.

## 17. Override Dos and Don'ts

| Do | Don't |
| --- | --- |
| Keep default stylesheet via `--add-stylesheet` when changing only a few properties | Use `--main-stylesheet` with a few-line CSS file and lose layout |
| Use `:root` variables documented by Javadoc | Copy long internal selectors without version checks |
| Place a final override file when clear layering is needed | Rely on network download order |
| Check the full CSS cascade | Conclude "later load always wins" |
| Preserve contrast, focus, responsiveness | Scatter `!important` everywhere |
| Use non-colliding CSS filenames | Have multiple files share the same basename in output |
| Inspect generated HTML and CSS assets | Rely solely on `javac` or `javadoc` succeeding |
| Re-test after JDK upgrades | Treat Javadoc CSS class names and vars as immutable |
| Test across multiple pages and browsers | Judge from a single index screenshot |
| Package extra assets needed by `@import` | Assume the doclet auto-copies every CSS-referenced file |

## 18. Scenario: Overriding a Color Yet Nothing Changes

Suppose you add:

~~~css
/* custom.css - linked after default */
a {
    color: #0055aa;
}
~~~

Yet navigation link colors do not change. Investigation paths:

1. **Selector mismatch**: navigation links may use another rule.
2. **Specificity**: Javadoc default has a more specific selector, such as class + descendant.
3. **State**: link is in `:hover`, `:active`, `:visited`, or focus with a different rule.
4. **Custom property**: the theme may use `var(--navbar-text-color)`, not `--link-color`.
5. **Media query**: the user is in dark mode, so the browser applies a different variable set.
6. **Layer/importance**: the custom file lacks the origin/layer priority you assumed.
7. **Cache**: browser has not fetched the new CSS.
8. **Missing copy**: published site is missing `custom.css`.

A less DOM-coupled fix is identifying which variable the Javadoc theme uses for that region and overriding the right custom property:

~~~css
:root {
    --navbar-text-color: #f5f7ff;
    --navbar-background-color: #243b63;
}
~~~

Then verify that navigation links have sufficient contrast and states remain clearly visible. **Do not assume** these two variables fit every navigation structure in every JDK — verify on your active version.

## 19. Self-Check Questions

### Question 1 — Choosing an Option

**Q:** You only want to change font size and link color while keeping Javadoc's layout. Should you choose `--add-stylesheet` or `--main-stylesheet`?

**A:** **`--add-stylesheet`**, because it adds CSS while keeping the default. `--main-stylesheet` replaces the entire main CSS and requires a complete theme.

### Question 2 — Order of Two CSS Files

`01-brand.css` and `02-overrides.css` both declare `:root { --body-font-size: ... }` without `!important` or special layers. Which file wins if Javadoc links `01` before `02`?

**A:** **`02-overrides.css`**, by source order when other cascade levels tie.

### Question 3 — Not Always "Last Loaded Wins"

The earlier file has `.content a { color: red; }`, the later file has `a { color: blue; }`; the link is inside `.content`. Is it guaranteed to be blue?

**A:** **No.** `.content a` has higher specificity and can win.

### Question 4 — `!important`

The earlier file declares `a { color: red !important; }`, the later file `a { color: blue; }`. In the same origin/layer, which color wins?

**A:** **Red**, because important beats normal. Moving files is unnecessary.

### Question 5 — CSS Variables

`--link-color` changed to purple in Computed styles on `:root`, yet one link remains blue. Did Javadoc ignore the new CSS?

**A:** Not necessarily. The link may have a **direct `color` declaration** or another custom property override. Check computed `color` on the link itself.

### Question 6 — Javadoc 10 and Current JDKs

Was `--add-stylesheet` usable only in Java 10 and removed in Java 11?

**A:** **No.** It appeared in JDK 10 documentation and remains present in Oracle JDK 25/26.

### Question 7 — Load Order and Network

Does a CSS file that finishes downloading faster get placed at the end of source order by the browser?

**A:** **No.** Source order is determined by rule/HTML link/import positions, not network completion timing.

### Question 8 — `--main-stylesheet`

If you pass only `:root { --link-color: purple; }` with `--main-stylesheet`, is Javadoc guaranteed to keep all default layout?

**A:** **No.** The default main CSS was replaced, so many layouts/styles can be lost.

### Question 9 — `@import`

The custom file is copied by Javadoc to `resource-files/custom.css`; inside it is `@import "./colors.css"`. Where does the browser look for `colors.css`?

**A:** **Relative to the URL of the copied `custom.css`**, not the original source CSS path. You must ensure `colors.css` is packaged in the right place.

### Question 10 — Caching Issues

HTML has the right link and the server updated the CSS, yet the browser displays old values. Next step?

**A:** Inspect the Network response of the CSS file, check caching, hard reload/disable cache, and verify which site URL is open.

### Question 11 — Dark Mode Colors

A custom theme was tested only in light mode. Can you claim it passes accessibility in dark mode?

**A:** **No.** Check `@media` rules, computed color/background, contrast, and focus/hover states.

### Question 12 — Testing Java vs. Javadoc

Running `java -cp classes example.docs.Greeting` prints `Hello, Java 10!`. Does that prove the CSS override shows purple?

**A:** **No.** Running Java tests program logic; CSS requires separately checking generated HTML, assets, and browser Computed styles.

## 20. End-of-Lesson Checklist

- [ ] Identified the exact **JDK version** and standard doclet in use.
- [ ] Chose `--add-stylesheet` when only adding CSS; used `--main-stylesheet` when supplying a full theme.
- [ ] With multiple CSS files, used non-colliding names and passed options in deliberate order.
- [ ] Verified generated HTML includes `stylesheet.css`/main CSS and added files in intended order.
- [ ] Verified CSS files were copied to output and URLs from nested package pages are reachable.
- [ ] When CSS fails to apply, checked **origin, importance, layers, specificity, scope, and source order**.
- [ ] Preferred Javadoc **CSS custom properties** before overriding internal selectors.
- [ ] Did not treat `!important` as the default fix.
- [ ] Did not confuse fast/slow network downloads with source order.
- [ ] Checked `@import`/`url(...)` after copying stylesheets into output.
- [ ] Ran `javadoc -Werror -Xdoclint:all` with syntactically valid source comments.
- [ ] Verified Java stdout **and** generated HTML/CSS with distinct checks.
- [ ] Tested index, package, class, method detail, search/navigation, mobile, print, dark/light, keyboard focus.
- [ ] After changing JDK or build plugins, rechecked effective CSS variable names and site asset paths.
- [ ] Protected accessibility/contrast and avoided injecting scripts or untrusted external CSS into docs.

## 21. Summary

- **Javadoc ordering:** the primary stylesheet loads first, followed by `--add-stylesheet` entries in order as verified on OpenJDK 24; `--main-stylesheet` replaces the primary stylesheet.
- **CSS ordering:** "later rule wins" holds only when all higher-priority cascade factors **already tie**. Specificity, `!important`, layers, and scope can change the outcome.
- **Recommended strategy:** keep default CSS and adjust **custom properties** via `--add-stylesheet`, as it is far less likely to break doc structure than replacing the entire stylesheet.
- **Verification workflow:** run Java code → generate docs → check HTML link order + CSS files → inspect computed styles in browser → verify accessibility and regressions on JDK upgrades.
- The examples **were verified on OpenJDK 24**: Java stdout `Hello, Java 10!`; `javadoc -Werror -Xdoclint:all` exit 0; CSS files copied; link order main stylesheet → 01-brand → 02-overrides. The browser remains the place to verify exact visual outcomes.

## 22. Official References

1. [Oracle Java 10 — javadoc tool options](https://docs.oracle.com/javase/10/tools/javadoc.htm) — confirms `--add-stylesheet` and `--main-stylesheet` were documented.
2. [Oracle JDK 25 — The javadoc Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html) — syntax and behavior of current options.
3. [Oracle JDK 26 — The javadoc Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html) — cross-check for newer release.
4. [Oracle Javadoc CSS Themes Guide (JDK 22)](https://docs.oracle.com/en/java/javase/22/javadoc/programmers-guide-javadoc-css-themes.html) — CSS custom properties, overriding vs. replacing.
5. [MDN — Introduction to the CSS cascade](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascade/Introduction) — relevance, origin, importance, layers, specificity, scope, and order.
6. [MDN — CSS specificity](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascade/Specificity) — calculating selector priority.
7. [MDN — CSS cascade layers](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Styling_basics/Cascade_layers) — normal/important layer ordering.
8. [MDN — CSS `@import`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/%40import) — imported stylesheets and file URL resolution.
9. [WHATWG HTML — The `link` element](https://html.spec.whatwg.org/multipage/semantics.html#the-link-element) — HTML linking external stylesheets.
10. [W3C CSS Cascading and Inheritance](https://www.w3.org/TR/css-cascade-5/) — CSS cascade specification.

**Conclusion:** to control Javadoc styling, **inspect the `<link>` order actually generated by the doclet**, add CSS via **`--add-stylesheet`**, and apply the full **CSS cascade** before concluding which rule overrides. A file linked later only beats an earlier rule when factors such as `!important`, layers, specificity, and scoping do not differentiate them. This is how to build themes that are low-error and maintainable across JDK upgrades.
