# CSS encoding

## 1. Goal: UI data must not become CSS code

A learning platform lets each organization choose an accent color, font size, and background for course pages. These options may come from admin forms, configuration APIs, or stored database data. When they enter CSS, the security boundary is: can the user pick an allowed presentation value, or alter the page's styling rules?

The string concatenation example below grants too much power to the `accentColor` field:

```javascript
// Example to avoid: business variable concatenated into CSS code.
styleElement.textContent = `.course-card { color: ${accentColor}; }`;
```

If the data is `red; display:none`, the original single-property value becomes two declarations. Exact impact depends on insertion point and browser, but the requirement to "only allow changing text color" is violated even without JavaScript running.

In the security requirements module, CSS encoding must be understood alongside a clear contract: which data sources may affect which elements, on which properties, within what value domain, and what evidence proves those limits hold. Saying "escape CSS before rendering" is not sufficient specification.

After this lesson, learners must be able to distinguish CSS strings, identifiers, property values, and URLs; select representations for each position; and translate those choices into requirements and acceptance criteria.

## 2. Distinguish encoding, validation, and sanitization

These three operations answer three different questions:

| Operation | Question to answer | Example in theme customization |
| --- | --- | --- |
| Validation | Does this value belong to the allowed business domain? | Font size must be an integer from 14 to 24 |
| Contextual encoding or serialization | How is data represented in the target syntax? | Representing a label inside a quoted CSS string |
| Sanitization | Which components are retained in structured content? | A dedicated theme editor filtering a CSS tree by policy |

In the font size example, the server should accept numbers or strictly formatted numeric strings, validate the range, and append the `px` unit itself. Users do not need to supply `calc(...)`, `var(...)`, or declaration snippets. This reduces data privileges by design rather than looking for a "stronger" encoder.

Conversely, when a feature genuinely needs a string inside `content: "..."`, limiting length does not protect CSS string quotes on its own. A context-appropriate encoder is still needed. If users are allowed to write full stylesheets, that is an authoring feature with its own policy, no longer a single-value encoding problem.

## 3. Identify the position before choosing a protection mechanism

"Inside CSS" is insufficient to define a safe contract. The exact insertion position must be named:

| Position | Syntax example | Design decision for the learning portal |
| --- | --- | --- |
| Color value | `color: VALUE` | Select from palette or accept strictly bounded color formats |
| Size value | `font-size: VALUE` | Bounded integer; application generates the unit |
| CSS string content | `content: "VALUE"` | Prefer HTML content; if CSS string is needed, use a string encoder |
| An identifier in a selector | `#IDENTIFIER` | Use direct lookup APIs or serialize identifier |
| Entire selector | `SELECTOR { ... }` | Ordinary users must not supply this |
| Property name | `PROPERTY: value` | Fixed property names in application code |
| Declaration list | `style="DECLARATIONS"` | Do not accept from ordinary theme customization APIs |
| Background resource | `background-image: url(...)` | Accept approved asset IDs instead of arbitrary URLs |
| Custom property | `--accent: VALUE` | Identify all `var(--accent)` usage sites before permitting |

A string valid in one position can be meaningless or dangerous in another. For example, identifier escaping helps build a selector for an ID; it does not prove a `background-image` value meets resource-loading policy.

OWASP recommends avoiding interpolating untrusted data into CSS code; for dynamic styling, use CSSOM with fixed property names and separate allowlists for values. An API accepting values does not replace deciding which values the application permits. [OWASP: CSS contexts](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html#output-encoding-for-css-contexts).

## 4. What does CSS escaping actually represent?

CSS has escapes consisting of a backslash followed by 1 to 6 hexadecimal digits. A single whitespace character immediately following the hex digits may be consumed to terminate the escape. The example below is CSS syntax, not a JavaScript string:

```css
/* These two CSS strings represent the same content: A&B. */
.one::before { content: "A\26 B"; }
.two::before { content: "A\000026B"; }
```

Without a proper terminator, a subsequent hexadecimal digit may be absorbed into the same escape. Invalid code points such as zero or surrogates are handled per CSS replacement rules, so not every input string can be assumed to round-trip intact. [CSS Syntax: consume an escaped code point](https://www.w3.org/TR/css-syntax-3/#consume-escaped-code-point).

In application design, remember that escaping protects a specific syntactic position. It does not change the business permissions of a value after the parser interprets it. An off-list URL remains out of policy even when validly represented in CSS; an identifier pointing to a sensitive element remains off-limits even though the selector is valid.

Do not write encoders with a few `replace` calls for quotes, semicolons, and parentheses. The contract must also account for newlines, backslashes, Unicode, token boundaries, and enclosing environments. For features needing only a few colors or font sizes, mapping to a fixed set of values produces a far more verifiable contract.

## 5. CSS inside HTML has multiple parser layers

### 5.1. The `style` attribute is not just CSS

In the HTML snippet below, the browser processes HTML attribute syntax before interpreting the CSS inside:

```html
<div style="color: VALUE">Course</div>
```

If generating this attribute on the server is unavoidable, the value must satisfy the CSS property's policy and then the entire attribute content must be represented properly for a quoted HTML attribute. HTML entity encoding alone does not turn an arbitrary declaration into a valid color; the HTML layer decodes entities before CSS is processed.

Therefore, the specification should state the exact processing chain rather than vaguely writing "escape twice":

```text
Business value
→ validate type and domain
→ construct CSS value per property contract
→ template encodes for HTML attribute if passing through HTML source
```

If using DOM APIs at runtime, do not mechanically apply the template's HTML encoding layer to the API value.

### 5.2. CSS quotes do not protect a `style` tag

```html
<!-- String concatenation pattern to avoid when VALUE is arbitrary data. -->
<style>
  .course-label::before { content: "VALUE"; }
</style>
```

In standard HTML, `style` is parsed in raw text mode. A matching closing tag sequence can terminate the element before CSS string semantics are even evaluated; putting data inside CSS quotes does not automatically protect this HTML boundary. This is why the enclosing parser must be considered when choosing an encoder or revising design. [WHATWG HTML: raw text end tag processing](https://html.spec.whatwg.org/multipage/parsing.html#rawtext-end-tag-name-state).

For the learning portal, course labels should be placed inside HTML elements using text APIs or auto-encoding templates. Do not put labels into CSS just to display text. Separating static CSS from user content reduces the number of contexts needing protection and keeps content in proper document structure.

## 6. From risk to a bounded data model

Suppose the product team proposes the following configuration:

```json
{
  "accentColor": "any CSS string",
  "fontSize": "any value",
  "background": "admin-entered URL",
  "extraStyle": "additional CSS"
}
```

Organization administrators remain an external source outside the trust boundary of application code. Accounts can be compromised, configurations can be imported from other systems, and pages can be viewed by learners of many roles. Labeling a data source "admin" does not resolve CSS impact permissions on other users' pages.

An alternative for the same product need is:

```json
{
  "accent": "ocean",
  "fontSizePx": 16,
  "backgroundAssetId": "course-grid"
}
```

In this design, `accent` is one of three choices; `fontSizePx` is an integer 14–24; `backgroundAssetId` references an application-managed asset. There are no fields accepting selectors, property names, or declarations.

These value domains are example policies, not universal security thresholds for every product. Product teams must select domains matching readability, layout, and actual customization permissions. The security value of the model lies in accurately describing the granted behavior set.

The design team must also define the impact surface. In this example, customization applies only to the course introduction area, not to payment confirmation dialogs, privacy notices, or authorization information. Allowing color changes does not mean allowing a warning to disappear.

## 7. Java example: accept options, return application-controlled classes

The example below uses Java 17 or later. It illustrates a boundary converting configuration data into fixed CSS classes; no CSS encoder is needed because input data is never copied into CSS code.

```java
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class CourseAppearancePolicy {
    private static final Map<String, String> ACCENT_CLASSES = Map.of(
            "ocean", "course-accent-ocean",
            "forest", "course-accent-forest",
            "plum", "course-accent-plum"
    );

    private static final Set<String> BACKGROUND_IDS = Set.of(
            "none", "course-grid", "course-dots"
    );

    // Narrow format, at most two digits; accepts no units or expressions.
    private static final Pattern FONT_SIZE = Pattern.compile("[0-9]{1,2}");

    public record Appearance(
            String accentClass,
            String fontClass,
            String backgroundClass
    ) {}

    public static Appearance parse(
            String accent,
            String fontSizePx,
            String backgroundId
    ) {
        String accentClass = accent == null
                ? null : ACCENT_CLASSES.get(accent);
        if (accentClass == null) {
            throw new IllegalArgumentException("Unsupported accent");
        }

        if (fontSizePx == null || !FONT_SIZE.matcher(fontSizePx).matches()) {
            throw new IllegalArgumentException("Invalid font size format");
        }
        int fontSize = Integer.parseInt(fontSizePx);
        if (fontSize < 14 || fontSize > 24) {
            throw new IllegalArgumentException("Font size outside policy");
        }

        if (backgroundId == null || !BACKGROUND_IDS.contains(backgroundId)) {
            throw new IllegalArgumentException("Unsupported background");
        }

        return new Appearance(
                accentClass,
                "course-font-" + fontSize,
                "course-bg-" + backgroundId
        );
    }

    private CourseAppearancePolicy() {}
}
```

The application-managed stylesheet contains the corresponding classes:

```css
.course-accent-ocean { --course-accent: #075985; }
.course-accent-forest { --course-accent: #166534; }
.course-accent-plum { --course-accent: #6b21a8; }

.course-card { border-color: var(--course-accent); }

.course-font-14 { font-size: 14px; }
.course-font-15 { font-size: 15px; }
.course-font-16 { font-size: 16px; }
.course-font-17 { font-size: 17px; }
.course-font-18 { font-size: 18px; }
.course-font-19 { font-size: 19px; }
.course-font-20 { font-size: 20px; }
.course-font-21 { font-size: 21px; }
.course-font-22 { font-size: 22px; }
.course-font-23 { font-size: 23px; }
.course-font-24 { font-size: 24px; }

.course-bg-none { background-image: none; }
.course-bg-course-grid {
  background-image: url("/assets/course-grid.svg");
}
.course-bg-course-dots {
  background-image: url("/assets/course-dots.svg");
}
```

Asset paths are application constants; the example assumes they point to approved static resources. An asset upload feature, if any, requires its own policy and must not be assumed safe merely because an asset ID is received.

The `Appearance` output is placed into the `class` attribute via an auto-HTML-encoding template or via `classList.add` at runtime. Do not disable default template escaping for convenience when concatenating classes. Only the three classes returned by the policy are permitted outputs; do not read back the three input strings for rendering after calling `parse`.

At the HTTP layer, validation errors should map to configuration rejection responses per the API contract. Do not place entire received values into error messages displayed on the page. When updating multiple fields at once, validate the policy before writing to avoid saving half-valid configurations.

## 8. DOM example: fixed property names, reconstructed values

Sometimes the UI needs direct updates without replacing entire classes. A small API with a narrow contract can be used:

```javascript
const accentColors = new Map([
  ["ocean", "#075985"],
  ["forest", "#166534"],
  ["plum", "#6b21a8"]
]);

function applyCourseAppearance(card, options) {
  const color = accentColors.get(options.accent);
  const size = options.fontSizePx;

  if (color === undefined) {
    throw new TypeError("Unsupported accent");
  }
  if (!Number.isInteger(size) || size < 14 || size > 24) {
    throw new TypeError("Invalid font size");
  }

  // Validate all options before updating DOM.
  card.style.setProperty("border-color", color);
  card.style.setProperty("font-size", `${size}px`);
}
```

Both properties are selected in application code. Data only selects a color from the table and a bounded integer. No `propertyName`, `priority`, or declaration string argument comes from the API.

Do not HTML-encode `color` before calling `setProperty`; this is not a position read by the HTML parser. Also do not use CSS string encoding output for numeric `size`: the `16px` output is constructed from a valid integer matching the property's grammar.

This snippet is a UI component, not server-side authorization. The server must still verify which organization may modify which course configuration; the client only constrains data paths entering the DOM and fails early when receiving out-of-contract data.

Avoid replacing a narrow API with a generic utility like:

```javascript
// Do not use for untrusted configuration data.
function applyAnything(element, properties) {
  for (const [name, value] of Object.entries(properties)) {
    element.style.setProperty(name, value);
  }
}
```

This loop transfers property selection authority to the data source. Even though each call uses CSSOM, the requirement to "only change border color and font size" is no longer enforced in code.

## 9. When is `CSS.escape()` appropriate?

`CSS.escape()` is specified to serialize an identifier. An application that already has an ID and wants to locate the matching element using a selector can write:

```javascript
const matchingElement = document.querySelector("#" + CSS.escape(elementId));
```

If you only need to look up by ID, `document.getElementById(elementId)` avoids constructing a selector. Do not apply `CSS.escape()` to an entire declaration and treat the result as approved CSS; this API does not validate element selection permissions or URL policies. [CSSOM: CSS.escape()](https://drafts.csswg.org/cssom/#the-css.escape()-method).

In the learning portal, users do not need to pass the ID of an arbitrary element to change styling. The target DOM element should be pre-selected by the UI component. If an API allows sending both `targetSelector` and `styleValue`, fixing the encoder for `styleValue` still leaves broad power in `targetSelector`.

## 10. When CSS strings are genuinely needed in Java

A standalone stylesheet export feature may require a decorative label in a CSS string. OWASP Java Encoder provides `Encode.forCssString` for data inside a quoted CSS string; `forCssUrl` is for URL values inside `url(...)`, with URL policy checked beforehand. These APIs do not substitute for numeric values, property names, or entire stylesheets. [OWASP Java Encoder: context contracts](https://raw.githubusercontent.com/OWASP/owasp-java-encoder/main/docs/contexts.md).

The following example is limited to a standalone CSS resource returned with `Content-Type: text/css; charset=UTF-8`. This is not an example for inserting output into HTML source:

```java
import org.owasp.encoder.Encode;

public final class DecorativeLabelCss {
    public static String render(String label) {
        if (label == null
                || label.codePointCount(0, label.length()) > 80
                || label.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException("Invalid decorative label");
        }

        String encoded = Encode.forCssString(label);
        return ".course-label::before { content: \"" + encoded + "\"; }\n";
    }

    private DecorativeLabelCss() {}
}
```

The 80-code-point limit is the example's size policy; it does not replace encoding. The quotes surrounding the string and all selectors, properties, and braces are supplied by the application. Do not accept pre-encoded strings from the client and do not decode `encoded` before writing the response.

In implementation, encoder dependencies must be managed per the project's approved version list. The example only illustrates API usage and does not require changing dependencies or build configuration of the learning module.

For labels carrying substantive content, HTML text remains preferable. Choosing CSS strings must start from a specific functional need; generated content should not be the sole place holding information required for learners to understand or perform an action.

## 11. URLs and custom properties require consumer-level policy

### 11.1. Asset IDs are a verifiable product decision

For course backgrounds, the product team can decide that only assets shipped with the application are used. The requirement then states clearly: the client sends the code `course-grid`, the server maps it to the corresponding class, and the stylesheet contains the constant path. User data contains no URLs.

If URL-based backgrounds are added later, that is a privilege domain change requiring design review: which origins are permitted to load, are redirects allowed, which base resolves relative URLs, and may external organization content render on learner pages? A syntactically valid URL does not answer these questions.

Do not apply percent-encoding to an entire URL and treat it as policy-validated. URL component encoding, CSS encoding, and resource destination decisions are distinct contracts. With the current asset ID model, there is no need to open a URL surface just to support three fixed background styles.

### 11.2. Custom properties do not inherently restrict value types

The example below shows how the same configuration variable can be consumed elsewhere:

```css
.course-card {
  background-image: var(--course-background);
}
```

An API allowing arbitrary setting of `--course-background` now influences the background image source, even though the custom property name looks like an internal detail. Therefore, the inventory must record both assignment sites and `var(...)` usage sites.

In the Java palette example, `--course-accent` accepts only constants from an application-controlled stylesheet. When modifying the stylesheet to use that variable in a new place, reviewers must still cross-check the feature's contract. Never write a blanket requirement claiming all custom properties are safe.

## 12. Verifiable security requirements specification

Below is a sample requirement set for course appearance configuration. IDs, scope, and thresholds are suggestions for the lesson's scenario:

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| SR-CSS-01 | Customization API accepts only `accent`, `fontSizePx`, `backgroundAssetId`; rejects extended style fields | Request contract and test cases sending out-of-schema fields |
| SR-CSS-02 | `accent` accepts only `ocean`, `forest`, `plum`; server maps to fixed classes | Inspection of mapping table and out-of-set values |
| SR-CSS-03 | `fontSizePx` accepts only integers 14–24; response or template never uses raw size strings | Boundary cases, wrong types, and output inspection |
| SR-CSS-04 | Background selects only from approved asset IDs; requests supply no URLs to CSS | Cases sending URLs in asset ID field and observing loaded resources |
| SR-CSS-05 | Every dynamic CSS write point has a fixed property name and documented value domain | Sink inventory with owning policy |
| SR-CSS-06 | If exporting labels in CSS strings, pass label only through an encoder contracted for quoted CSS strings; rule structure is constant | Inspection of stylesheet generator and string fixtures |
| SR-CSS-07 | Invalid configurations are rejected before saving; reading pages never uses raw values as fallback | Multi-field update cases and out-of-contract legacy data cases |
| SR-CSS-08 | Customization affects only designated course components; no arbitrary selector or property choice | Contract check and inspection of out-of-scope UI regions |

SR-CSS-01 requires explicit behavior for unknown fields. If the product prefers ignoring unknown fields rather than rejecting them, document that policy and still prove unknown fields never reach the renderer. Ensure the server does not accidentally accept an `extraStyle` via automatic binding.

For invalid legacy data, an application-owned default configuration may be selected so pages remain readable. That choice must be specified separately for the read path; it does not imply the update API may report success for invalid data. Rejected raw values must never become fallback CSS.

## 13. Designing test criteria for requirements

This section describes evidence needed during product implementation; it does not claim tests were executed in this lesson.

### 13.1. Domain-based testing

| Test input | Processing path | Example expectation |
| --- | --- | --- |
| `accent = ocean` | Palette | Selects class `course-accent-ocean` |
| `accent = red;display:none` | Palette | Rejected; no new declarations |
| `accent = url(...)` | Palette | Rejected like any out-of-set value |
| `fontSizePx = 14`, `24` | Numeric domain | Accepts both boundaries accurately |
| `fontSizePx = 13`, `25` | Numeric domain | Rejected as out of domain |
| `fontSizePx = "16px"` | Data type/API | Rejected; client does not choose units |
| `fontSizePx = "16;display:none"` | Data type/API | Rejected entirely, not parsed for prefix `16` |
| `backgroundAssetId = course-grid` | Asset ID | Selects approved background class |
| `backgroundAssetId = https://invalid.example/bg.png` | Asset ID | Rejected; triggers no fetch request to that address |
| Label with double quotes and backslashes | CSS string exporter | Remains data inside one string, creates no additional rules |
| Label with Vietnamese text and emoji | CSS string exporter | Preserves valid content per contract, does not split Unicode |
| Label over 80 code points | CSS string exporter | Rejected per example limit |

For endpoints accepting JSON numbers, also test decimals, `null`, arrays, strings, and out-of-range numbers. For adapters accepting strings like the Java example, also test whitespace, non-ASCII digits, and overly long strings. These are two different binding layers; do not assume one layer's contract automatically applies to the other.

### 13.2. Test effects, not just output strings

A response containing no `script` tags does not prove the feature is safe. Observe properties tied to the identified risks:

- Rejected configurations are never saved or partially applied.
- No selectors, rules, or properties outside the feature contract are generated.
- No new resource requests go to origins outside the approved set.
- Warnings, confirmation buttons, and permission info outside the customizable area remain visible as designed.
- Preview paths and post-save display paths enforce the same value-domain policy.

When inspecting CSSOM, browsers may re-serialize color or value notations. Therefore, do not rely solely on verbatim style string comparisons. For the class example, verify the selected class and related rendered output; for the CSS string exporter, parse the rule and verify string data stays in its exact position.

### 13.3. Linking risks, requirements, and evidence

A concise requirements record can use links like:

```text
Risk: organization configuration obscures content outside customizable area
→ SR-CSS-01, SR-CSS-05, SR-CSS-08
→ closed schema + fixed-property sink + component scope
→ test sending extraStyle and arbitrary selectors, observe out-of-scope areas

Risk: page background loads resources controlled by external source
→ SR-CSS-04
→ asset ID mapped to static stylesheet
→ test sending URL, observe no corresponding request occurs
```

This traceability helps reviewers answer "which risk does the control mitigate?" and "what evidence must be updated when the product adds a new option?" rather than storing an unlinked list of tried payloads without protection scope.

## 14. Decisions that easily break the safety contract

**Filtering only semicolons.** Such a policy fails to describe value domains for colors, sizes, or URLs. Use value sets or type-appropriate parsers instead of a few banned characters.

**Using `parseInt` and ignoring the remainder.** If the API specifies an integer, strings with extra units or declarations must be rejected, not silently converted to a numeric prefix. Normalization may occur only under predefined rules.

**Assuming database data is trusted.** Storage grants no additional privileges to data. Previews, learner pages, emails, and exports may use different renderers; each needs its own output-context contract.

**Opening a field to "support special customers."** `extraStyle` can nullify all limits on the remaining fields. If user-written stylesheets are truly needed, split them into a dedicated feature with a policy owner, isolation scope, and separate review process.

**Validating one value while rendering another.** For instance, the server validates `fontSizePx` but the template reads `request.getParameter("fontSize")` to build styles. Renderers must use the policy-transformed result, never re-read raw sources.

**Protecting only the save path.** If preview concatenates raw CSS while save uses an allowlist, admin accounts are still exposed to a surface lacking the same contract. List all preview, restore, and export paths in the feature inventory.

## 15. Practice exercise

A development team wants to add three options: spacing between course cards, background image position, and a custom stylesheet. Make the following decisions before picking an encoder:

1. For spacing, propose a numeric type, domain, and application-generated unit; describe behavior when input includes a CSS suffix.
2. For background image position, pick a finite set of choices if business needs allow; identify the fixed classes or properties affected.
3. For the custom stylesheet, explain why its privilege domain differs from the other two fields and needs a separate design process.
4. Write one measurable requirement and two acceptance cases for each accepted option.
5. Identify the output the renderer must consume after validation, and define how preview and saved pages share policy.

A strong answer must show what privileges data is granted, which parser it enters, and which evidence holds that boundary. CSS encoding is one part of this decision; it works effectively once context and value contracts are clearly defined.
