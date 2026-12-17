# Use Classes or Normalized Values Instead of Concatenating CSS

## Objectives

CSS is a language with syntax. When an application concatenates untrusted data into a CSS string, selector, property name, or style value, data can alter the structure the browser interprets. Consequences can include altering the UI, hiding warnings, spoofing buttons or links, loading external resources, and leaking information through resource-loading behaviors. The safe approach is usually to select a fixed CSS class or convert the input into a typed, normalized value within an allowed domain.

After this lesson, you can:

- Identify CSS positions that can become output sinks.
- Use static classes and `classList` to select display styles.
- Convert input data into validated enums, numbers, or colors before applying.
- Distinguish CSS escaping from validation and sanitization.
- Handle cases where the product genuinely needs user-supplied CSS.
- Test style injection and its impacts on UI, resources, and interaction rights.

## 1. CSS context and style injection

Browsers parse CSS in many places:

- The HTML `style` attribute.
- The content of a `<style>` element or external stylesheet.
- Selectors, property names, and values inside a rule.
- CSS functions such as `url()`, `image-set()`, or browser-supported expressions.
- Custom properties starting with `--`, which can then be used in other declarations via `var()`.

If user data is concatenated directly into one of these positions, characters with syntactic meaning such as `;`, `}`, `{`, `:`, `)`, quotes, or slashes can change how the parser reads CSS. A value intended as a color can terminate the current declaration, add another declaration, or introduce a resource-loading function.

Unsafe example:

```javascript
const styleText = "color: " + request.color + ";";
element.setAttribute("style", styleText);
```

Here `request.color` is concatenated into CSS syntax. If the data contains delimiters or other CSS content, it can affect subsequent declarations. The fact that a value came from a database or passed through a form does not make it trustworthy.

CSS injection typically impacts how the browser renders and loads resources; one should not assume every CSS injection directly executes JavaScript. Still, it can spoof UI, obscure important content, alter the visible target of links, or trigger requests to external resources. In applications with sensitive information, these behaviors can assist in deceiving users or leaking data through resource-loading channels.

## 2. Prefer fixed CSS classes

If the user only picks a state or display style, map the selection to a class predefined in the stylesheet. Do not create new CSS rules by concatenating strings from input.

Fixed CSS:

```css
.status--success {
  color: #176b35;
  background-color: #e7f5eb;
}

.status--warning {
  color: #805400;
  background-color: #fff4d6;
}

.status--error {
  color: #9b1c1c;
  background-color: #fde8e8;
}
```

Mapping the input value:

```javascript
const statusClasses = new Map([
  ["success", "status--success"],
  ["warning", "status--warning"],
  ["error", "status--error"]
]);

const className = statusClasses.get(request.status);
if (!className) {
  throw new Error("Unsupported status");
}

element.classList.remove(
  "status--success",
  "status--warning",
  "status--error"
);
element.classList.add(className);
```

Input only selects one of the fixed classes. It cannot define new properties, selectors, or CSS functions. In UI frameworks, use equivalent allowlisted class-binding or variant mechanisms.

Do not pass a user-submitted string directly into `className` or `classList.add()` and assume using a class is already safe. Class names must be mapped through a list controlled by the application; if arbitrary names are allowed, users can activate internal classes with unintended effects or corrupt UI states.

## 3. Use normalized values for style properties

Some interfaces require dynamic values such as color, width, or spacing. In this case, specify the input data type, parse strictly, check bounds, and produce a canonical representation before assigning to a specific CSS property.

### 3.1. Enum or allowlist values

For finite choices such as status colors, font sizes, or alignment styles, use an allowlist:

```javascript
const colors = new Map([
  ["blue", "#2457a7"],
  ["green", "#176b35"],
  ["gray", "#555555"]
]);

const normalizedColor = colors.get(request.colorName);
if (!normalizedColor) {
  throw new Error("Unsupported color");
}

element.style.color = normalizedColor;
```

The application retrieves the CSS value from a fixed lookup table. Input is only a selection key; it is never written directly into a stylesheet.

### 3.2. Numeric values and fixed units

If adjusting width by percentage is needed, parse as a number, validate the allowed range, and construct the string with a fixed unit yourself:

```javascript
const width = request.widthPercent;
if (typeof width !== "number" || !Number.isFinite(width) || width < 0 || width > 100) {
  throw new Error("Width is outside the allowed range");
}

element.style.width = `${width}%`;
```

Do not accept raw strings such as `"80%; background-image: url(...)"`. The input contract accepts only a number; the application appends `%` after validation. If the API requires an integer, use an integer parser and reject fractional parts rather than silently truncating them.

For measurement values, specify units and ranges explicitly. For example, `gapPx` can be an integer from 0 to 48; after parsing, the application assigns `${gapPx}px`. Do not let the client arbitrarily choose units, CSS functions, or property names when the feature does not need those capabilities.

### 3.3. User-chosen colors

If the product needs to support custom colors, you can accept a narrow format, such as an exact 6-digit hex code, and normalize to a single consistent lowercase or uppercase form:

```javascript
function normalizeHexColor(input) {
  if (typeof input !== "string" || !/^#[0-9a-fA-F]{6}$/.test(input)) {
    throw new Error("Invalid color");
  }
  return input.toLowerCase();
}

element.style.color = normalizeHexColor(request.color);
```

An allowlist of specific color codes remains preferable if the product only needs a few options. If broader formats such as `rgb()`, `hsl()`, `var()`, or `url()` are allowed, a dedicated CSS parser and clear policies for permitted functions, properties, and resources are required. Do not expand the grammar merely because the browser can parse a string.

## 4. Choose the right DOM API

Prefer DOM APIs operating on specific properties rather than building arbitrary CSS snippets:

```javascript
element.classList.add("card--compact");
element.style.color = normalizedColor;
element.style.width = `${validatedWidth}%`;
```

`classList` fits when selecting among predefined CSS states. `element.style.color` fits when the color value has already been validated. `style.setProperty()` is also just a CSS value-setting API; it does not validate content automatically:

```javascript
// Still need to validate normalizedColor before calling
element.style.setProperty("--accent-color", normalizedColor);
```

Do not treat `setProperty()` as an injection filter. Property names should be constants chosen by the application; values must be parsed/allowlisted according to the property type. Avoid letting clients choose arbitrary property names or custom property names.

If you need to query a selector based on a dynamic ID, use an appropriate parameterized DOM API or escape the exact identifier component. `CSS.escape()` can help escape a value used as an identifier in a selector, but it is not an encoder for all of CSS and does not validate CSS values. For example:

```javascript
const selector = `#${CSS.escape(elementId)}`;
const target = document.querySelector(selector);
```

Do not use `CSS.escape()` to clean strings that will be placed into `style`, `url()`, property names, or a complete stylesheet.

## 5. Places where CSS concatenation must be avoided

| Location | Risky usage | Proper handling |
| --- | --- | --- |
| `style` attribute | Concatenating data strings into `style="..."` | Fixed classes or assigning specific properties after validation |
| `<style>` block | Concatenating data into stylesheet content | Keep stylesheets static; if user CSS is needed, use a dedicated parser/sanitizer |
| Selector | Concatenating data into selectors or class names | Use fixed selectors, allowlist mapping, or `CSS.escape()` for identifiers only |
| Property name | Taking property names from client and concatenating rules | Pick properties from a fixed enum |
| CSS value | Accepting arbitrary value strings | Parse by type, allowlist, and value range |
| `url()` / `@import` | Putting user URLs into CSS | Avoid dynamic URLs; if mandatory, parse URL and validate scheme/host per policy |
| Custom property | Storing arbitrary strings in `--token` | Assign only normalized values and control where `var()` is used |

Specifically avoid placing untrusted data into `@import`, `url()`, complex selectors, or rules capable of loading resources. If users can edit CSS of shared content, that CSS can affect other viewers; treat it as active content that must be restricted and isolated.

## 6. If the product genuinely needs user-supplied CSS

Some products have theme editors, custom pages, or published content allowing users to write CSS. In such cases, allowlisting a few individual values may not meet requirements. A dedicated processing boundary must be built:

1. Define the subset of syntax to support and remove unnecessary features.
2. Parse CSS with a dedicated parser; do not use regex to filter nested syntax.
3. Apply allowlists to selectors, properties, values, functions, and URLs.
4. Strip or reject `@import`, out-of-policy URLs, unsupported constructs, and properties capable of triggering external resource loads.
5. Limit stylesheet size, rule count, nesting depth, and parse time.
6. Render content in an appropriate isolated area, such as a separate origin or sandboxed iframe with least privilege.
7. Test the sanitized output in browsers and review when the parser library is updated.

A CSS sanitizer must understand real CSS syntax. Simple regexes easily miss escapes, comments, functions, strings, and equivalent forms. Sanitizers must also be updated as standards and browser behaviors evolve.

Even when CSS is sanitized, it should not be used in an origin containing sensitive application state if content can be isolated. Configuring Content Security Policy and resource-loading permissions can reduce risk, but does not replace parsers, policies, or isolation.

## 7. Distinguishing CSS escaping, validation, and sanitization

These techniques solve different problems:

| Technique | Purpose | Example |
| --- | --- | --- |
| Validation | Verify input belongs to the permitted business domain | Accept only `widthPercent` from 0 to 100 |
| Canonicalization | Normalize representation before comparison or checking | Parse a number and regenerate the percentage string in a single format |
| CSS escaping | Represent characters so they do not break syntax in a specific CSS position | `CSS.escape()` for an identifier inside a selector |
| CSS sanitization | Restrict structured CSS to a permitted syntax subset | Parse stylesheet and strip rules/properties/functions outside the allowlist |

CSS escaping does not prove a value is valid for business rules, does not prevent all resource loading, and does not make an arbitrary stylesheet safe. Likewise, length checks or basic regexes do not replace a parser when accepting full CSS.

For simple values, the best approach is usually not needing CSS escaping at all: accept an enum or number, validate it, and generate a canonical CSS value. For dynamic selector identifiers, escape the exact identifier component. For free-form CSS, use a dedicated parser and sanitizer.

## 8. CSS injection and UI impacts

CSS injection can be used to alter how content appears to users:

- Obscuring or dimming warning buttons, error messages, or confirmation details.
- Placing a fake UI layer over a real button so users click by mistake.
- Changing position, color, or display state so content is misinterpreted.
- Loading resources from external hostnames via CSS functions that accept URLs.
- Using selectors dependent on DOM state to trigger conditional requests in certain environments and configurations.

Specific exploitability depends on browser, CSP, stylesheet source, and page structure. One should not claim CSS can always read any DOM content or directly execute JavaScript. However, altering the UI and loading resources are already enough to create phishing risks, click-deception, or information-signal leakage.

For user-controlled content, avoid letting that content's CSS apply to the application chrome, login forms, navigation bars, or areas displaying sensitive data. Use shadow boundaries, sandboxed iframes, or separate origins where appropriate, alongside strict CSP and resource policies.

## 9. Example of a safe theme-handling flow

Suppose users can pick an accent color and card width. The API accepts only two strongly typed fields:

```json
{
  "accent": "blue",
  "cardWidthPercent": 80
}
```

Server or client validates per contract:

```javascript
const accentMap = new Map([
  ["blue", "#2457a7"],
  ["green", "#176b35"],
  ["gray", "#555555"]
]);

const accent = accentMap.get(theme.accent);
const width = theme.cardWidthPercent;

if (!accent) {
  throw new Error("Unsupported accent");
}
if (!Number.isInteger(width) || width < 40 || width > 100) {
  throw new Error("Invalid card width");
}

card.classList.add("user-theme-card");
card.style.setProperty("--card-accent", accent);
card.style.width = `${width}%`;
```

Static CSS:

```css
.user-theme-card {
  border-color: var(--card-accent);
}
```

The user selects a color key and a percentage number. The application maps the color to a fixed code, checks numeric bounds, and generates the `%` unit itself. No field accepts stylesheets, property names, or arbitrary CSS strings. Server-side validation remains necessary because the client can be modified or bypassed.

## 10. Testing CSS context

Testing must verify that data cannot alter CSS structure or exceed defined value ranges:

| Group | Test inputs | Expected outcome |
| --- | --- | --- |
| Class | Valid enum values and arbitrary class names | Only allowlisted classes are applied |
| Number | Min, max, out-of-range, negative, `NaN`, infinity | Only valid numbers in range are accepted |
| Numeric string | Strings with units, delimiters, or appended CSS | Strict parser rejects out-of-format data |
| Color | Valid hex codes, wrong length, non-hex characters, strings with CSS functions | Only published format is accepted |
| Property | Client-sent property names | Rejected or mapped via fixed property enum |
| Selector | IDs with spaces, dots, brackets, or special characters | Use identifier API/escaping in exact position; no raw selector concatenation |
| URL function | Values containing `url()` or `@import` | Rejected in fields not supporting URLs |
| Custom property | Values with delimiters or nested syntax | Only normalized values are assigned |
| CSS editor | Unknown rules, out-of-allowlist functions, oversized stylesheets | Parser/sanitizer rejects or strips per policy |
| UI integrity | Attempt to cover buttons, spoof alerts, or load external resources | User content does not affect protected UI regions |

Test on supported browsers and verify the applied CSS in the actual DOM. Test server-side validation, client-side code, stored stylesheets, and content rendered to other users. Do not check only the input string; inspect the final visual effect and outgoing resource requests.

## 11. Implementation review checklist

- Are there any places concatenating untrusted data into `style`, `<style>`, selectors, or stylesheets?
- Can CSS concatenation be replaced with static classes and allowlisted variants?
- Have dynamic values been parsed into enums, numbers, or specific formats?
- Are property names and units fixed by the application?
- Does `style.setProperty()` receive validated values rather than arbitrary strings?
- Is `CSS.escape()` used solely for identifiers inside selectors?
- Are unnecessary `url()`, `@import`, and CSS resource loading avoided?
- If free-form CSS is supported, are a dedicated parser/sanitizer, allowlists, and resource limits in place?
- Is user-generated CSS content isolated from sensitive UI areas?
- Is CSP used as a defense-in-depth layer rather than replacing validation and isolation?
- Does the test suite verify the final UI effect and outgoing resource requests?

Using classes or normalized values instead of concatenating CSS keeps user data constrained to a set of states and values controlled by the application. When free-form CSS must be supported, parsers, sanitizers, resource limits, and content isolation must be designed as a separate security boundary.
