# CSS encoding: safely placing data into CSS

## 1. What is CSS encoding?

**CSS encoding** is the practice of representing untrusted data when it is placed into a CSS syntactic context. The goal is to ensure data is interpreted as the intended value without altering stylesheet structure or injecting unintended declarations, selectors, rules, or URLs.

CSS has multiple distinct contexts: class/identifier names, selectors, quoted strings, property values, URLs inside `url()`, and stylesheets embedded in HTML. Each context has its own syntax rules. Therefore, **there is no single CSS escape function that is safe for every position**.

For example, an application lets users choose a theme color. If the application concatenates input directly into a stylesheet:

```js
const css = ".preview { color: " + userInput + "; }";
styleElement.textContent = css;
```

then the data is no longer just a color value. An attacker can introduce delimiters and additional CSS declarations. The consequences can include UI alteration, hiding warnings, triggering outbound resource requests, or leaking certain information via CSS injection techniques.

This article belongs to the **Output encoding** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. This topic relates directly to XSS defense, DOM injection, CSP, Trusted Types, and data handling when the browser parses HTML/CSS.

After this lesson, you will be able to:

- Distinguish CSS injection from XSS and understand when CSS injection can lead to other risks.
- Identify CSS contexts: identifier, selector, string, property value, and URL.
- Understand why HTML attribute encoding, URL encoding, and CSS escaping do not replace one another.
- Use CSSOM, `style.setProperty()`, `textContent`, `CSS.escape()`, and allowlists for their intended purposes.
- Control color values, dimensions, classes, selectors, and resource URLs.
- Understand the limitations of CSP and Trusted Types against CSS injection.
- Practice reproducing CSS injection and fixing it with an allowlist in a local environment.

## 2. What is CSS injection?

**CSS injection** occurs when untrusted data is placed into CSS without properly controlling syntax or context. Data can alter how the browser parses the stylesheet, for example by breaking out of an expected value and inserting additional declarations or rules.

For example, an application intends to generate:

```css
.preview {
  color: blue;
}
```

However, the user-supplied `color` value contains multiple declarations:

```css
blue; background-color: yellow; border: 4px solid red
```

When concatenated into a stylesheet, the result can become:

```css
.preview {
  color: blue;
  background-color: yellow;
  border: 4px solid red;
}
```

The user altered multiple CSS properties even though the application only intended to allow selecting text color. This is an example of **CSS declaration injection**.

### 2.1. Is CSS injection always XSS?

No. In modern browsers, standard CSS does not provide general-purpose JavaScript execution like HTML scripts or event handlers. CSS injection typically causes impacts such as:

- Altering the UI, hiding buttons, obscuring warnings, or spoofing displayed content.
- Generating requests to load external resources via `url()`, `@import`, fonts, or background images.
- Exposing certain UI states under specific conditions, for example using selectors paired with controlled resource requests.
- Breaking layouts or degrading usability, leading to integrity and availability risks.

Some legacy browsers once had proprietary CSS features capable of leading to code execution, but those legacy behaviors should not be generalized to modern CSS behavior. CSS injection can be combined with HTML injection or XSS, but the two vulnerabilities are not synonymous.

### 2.2. How does CSS injection impact security?

| Impact | Example | Conditions/risks |
|---|---|---|
| UI tampering | Hiding warning buttons, changing status colors, obscuring content | Users may be misled when taking actions |
| UI redressing | Overlaying or repositioning components | Can assist social engineering scenarios; clickjacking still requires separate analysis |
| Network requests | `background-image: url(...)`, `@import` | The browser may fetch resources depending on CSP policy and context |
| Data inference | Selectors targeting attributes/states that trigger different URL fetches | Occurs only under specific conditions; depends on DOM, CSS, CSP, and browser policy |
| Availability | Generating excessive rules, loading huge resources, or breaking layout | Can slow down or break the interface |

Not every CSS injection can exfiltrate data. When assessing impact, determine which part of CSS an attacker controls, which DOM elements can be matched, what data is present in the DOM, and what network/CSP policies are active.

## 3. CSS contexts to distinguish

CSS has nested syntax. A value safe in one context may be unsafe in another.

| Context | Example | What to protect |
|---|---|---|
| **Identifier** | `.user-card`, `#panel`, animation name | Valid characters and identifier escaping |
| **Selector** | `#user-id .item` | Prevent data from altering selector structure |
| **CSS string** | `content: "hello"` | Prevent data from breaking out of the string |
| **Property value** | `color: blue`, `width: 20px` | Allow only values of the right type and range |
| **URL token** | `background-image: url(...)` | Validate destination URL and CSS URL syntax |
| **Stylesheet rule** | `@media`, `@import`, selector and declaration | Do not concatenate untrusted data into arbitrary rules |
| **HTML style attribute** | `<div style="color: red">` | Involves both HTML attribute context and CSS declaration context |
| **Style element** | `<style>...</style>` | Involves both HTML raw-text context and CSS parser context |

Identify exactly where data is placed before choosing a mitigation. If users do not need to write CSS, the safest approach is usually **not accepting arbitrary CSS**.

## 4. CSS identifiers and selectors

### 4.1. What is an identifier?

An identifier is a name used by CSS to refer to classes, IDs, animations, custom properties, and many other syntactic constructs.

Example:

```css
#profile-panel { display: block; }
.user-card { border-radius: 8px; }
@keyframes fade-in { from { opacity: 0; } to { opacity: 1; } }
```

If an ID or class comes from user data, do not concatenate it directly into a selector:

```js
// Unsafe if userId contains characters that alter the selector.
const node = document.querySelector("#" + userId);
```

You can use `CSS.escape()` to escape a value **used as a CSS identifier**:

```js
const node = document.querySelector("#" + CSS.escape(userId));
```

For example, if the ID is `user:42`, `CSS.escape()` produces the proper identifier representation so the selector matches the element with that ID.

### 4.2. CSS.escape() is not a general-purpose CSS escaper

`CSS.escape()` is designed to produce a safe string when used as an identifier in a selector. Do not use it to escape:

- An entire stylesheet.
- Property values such as `color`, `width`, `background`.
- Strings inside `content: "..."`.
- URLs inside `url(...)`.
- HTML attributes or JavaScript strings.

Wrong example:

```js
// Misuse: CSS.escape does not validate color values.
element.style.color = CSS.escape(userColor);
```

If a user chooses a color, check the color against an allowlist or use a proper color parser; do not turn a color value into an identifier.

### 4.3. Better: avoid building selectors from input when unnecessary

If you already hold a reference to the element, use it directly:

```js
const card = document.getElementById("profile-panel");
card.classList.add("is-highlighted");
```

If you need to select an application-managed class, use a fixed set of classes:

```js
const allowedStates = new Set(["active", "disabled", "pending"]);
if (allowedStates.has(state)) {
  card.classList.add("state-" + state);
}
```

This avoids allowing user data to define arbitrary selectors or classes.

## 5. CSS string context

CSS strings typically appear inside single or double quotes, for example:

```css
.notice::before {
  content: "Welcome";
}
```

If the application concatenates data into a CSS string:

```js
const css = '.notice::before { content: "' + userText + '"; }';
```

then quotes, backslashes, newlines, and control characters can alter how the parser interprets the string or corrupt the rule.

### 5.1. Avoid writing custom CSS string encoders

CSS has its own escaping rules, including backslash escapes and hex codes. A hex escape can consume up to six hexadecimal digits; whitespace following an escape can act as a delimiter. Writing your own encoder easily misses edge cases.

If the goal is simply to display text, do not put data into CSS `content`. Use an HTML text node:

```js
const label = document.createElement("span");
label.textContent = userText;
container.append(label);
```

If CSS pseudo-elements are needed for static labels, keep the CSS static and place dynamic data in the DOM instead of generating CSS strings.

### 5.2. When a CSS string is truly needed

Prefer CSSOM or a vetted CSS serializer that accepts only specific data types. Never take an arbitrary user string and place it into `content`, `font-family`, `background`, or other composite properties.

For data rendered as text, DOM text APIs are better suited than CSS strings. For CSS values, validate against the grammar and business requirements of that specific property.

## 6. Property values: validate per property

### 6.1. There is no single rule for every property

Valid values for `color` differ from `width`, `opacity`, `font-weight`, `transform`, or `background-image`.

Example:

```css
.card {
  color: #1f2937;
  width: 320px;
  opacity: 0.95;
  transform: translateX(4px);
}
```

Do not let users enter arbitrary literal values for any property if the product only needs a few options. Use allowlists or convert input into structured types:

- Colors: a set of color names or validated hex codes.
- Dimensions: numbers within an allowed range with an application-selected unit.
- Opacity: a number between 0 and 1.
- States: an enum such as `compact`, `comfortable`, `large`.
- Positions: a finite set of numbers and predefined layout rules.

### 6.2. Color allowlist

Example:

```js
const allowedColors = new Set([
  "black",
  "white",
  "navy",
  "teal",
  "tomato",
]);

function applyTextColor(element, input) {
  if (!allowedColors.has(input)) {
    throw new TypeError("Color is not in the allowed list");
  }

  element.style.setProperty("color", input);
}
```

Allowlists are easy to audit and express exactly what the product permits. If hex codes must be supported, validate against an explicit grammar and exact length; do not merely check that the string starts with `#`.

### 6.3. Numbers and units

Example permitting widths from 120 to 960 pixels:

```js
function applyWidth(element, input) {
  const width = Number(input);

  if (!Number.isFinite(width) || width < 120 || width > 960) {
    throw new RangeError("Width out of range");
  }

  element.style.setProperty("width", String(width) + "px");
}
```

The application appends the `px` unit itself, preventing users from controlling semicolons or the rest of the CSS. Check `Number.isFinite` to reject `NaN`, `Infinity`, and invalid values.

### 6.4. CSSOM does not replace validation

`element.style.setProperty(property, value)` manipulates a CSS declaration through CSSOM, avoiding concatenating an entire stylesheet as a string. However, this API **is not a business filter**. The browser still parses the value according to the property's CSS syntax; unsuitable values may be ignored or accepted under a broader grammar than expected.

Example:

```js
element.style.setProperty("color", userInput);
```

Calling this is better than concatenating `userInput` into an entire stylesheet, yet `userInput` should still be validated against the list of colors or grammar the product allows. In particular, never pass an arbitrary CSS token stream into a custom property and substitute it across multiple properties.

## 7. Custom properties (CSS variables)

CSS custom properties typically begin with `--`:

```css
:root {
  --brand-color: #0f766e;
  --panel-gap: 16px;
}

.card {
  color: var(--brand-color);
  gap: var(--panel-gap);
}
```

Custom properties can be updated via CSSOM:

```js
document.documentElement.style.setProperty("--brand-color", "#0f766e");
```

A custom property accepts a much wider CSS token stream than most standard properties. If untrusted data is placed into a custom property and `var()` substitutes that data into another property, validation must consider **where the custom property is consumed**, not just where it is assigned.

For example, if `--user-value` is passed into `background` or `background-image`, the data can carry multi-layered syntax. Validate data against the target property and avoid using custom properties as a channel for arbitrary CSS.

## 8. URLs in CSS: url() and @import

### 8.1. CSS can load resources

CSS supports URLs in several places:

```css
.hero {
  background-image: url("/images/banner.webp");
}

@import url("/styles/theme.css");

@font-face {
  font-family: "Brand";
  src: url("/fonts/brand.woff2");
}
```

If an attacker controls a URL in CSS, the browser can issue requests to external resources depending on CSP, resource type, loading policy, and context. This can create tracking or a channel to exfiltrate certain signals; exact impact depends on the resource and browser policies.

### 8.2. Validate URLs separately from CSS encoding

Do not use CSS escaping to decide whether a URL is trustworthy. Parse the URL and validate its scheme and origin/host against an allowlist before using it.

Example for an image allowed to load only from a known CDN:

```js
const IMAGE_ORIGIN = "https://static.example.com";

function parseAllowedImageUrl(input) {
  const url = new URL(input, IMAGE_ORIGIN);

  if (url.protocol !== "https:" || url.origin !== IMAGE_ORIGIN) {
    throw new TypeError("Disallowed image source");
  }

  if (url.username || url.password) {
    throw new TypeError("Userinfo is not accepted");
  }

  return url;
}

const image = document.createElement("img");
image.src = parseAllowedImageUrl(userInput).href;
image.alt = "Illustration";
container.append(image);
```

When `<img src>` can be used instead of CSS `background-image`, prefer the image element and its dedicated URL attribute. If a URL inside CSS is truly needed, use a CSS serializer suitable for URL tokens/strings; do not concatenate arbitrary URLs into `url()`.

### 8.3. url() and @import are not places for arbitrary data

Dangerous example:

```js
const css = ".avatar { background-image: url('" + userInput + "'); }";
styleElement.textContent = css;
```

Even when the URL is inside quotes, the data remains in the stylesheet parser context. Quotes, backslashes, or escape rules can alter syntax if not serialized properly. Furthermore, a syntactically valid URL can still point to a disallowed host.

Do not allow users to supply `@import`, `url()`, or entire stylesheets unless the product explicitly requires it. For image selection features, accepting a validated URL or a server-mapped asset ID is usually much safer.

## 9. Nested HTML attribute context and CSS context

When writing:

```html
<div style="color: red">Content</div>
```

the browser processes HTML first, then parses the `style` value as a CSS declaration list. There are two syntactic layers:

1. **HTML attribute context:** double quotes, less-than signs, and HTML special characters must be handled per attribute rules.
2. **CSS declaration context:** the value must then conform to the property's grammar and not inject unintended declarations.

HTML escaping does not ensure a CSS value is safe. CSS escaping also does not replace HTML attribute encoding.

For instance, a template must escape the attribute via the framework's auto-escaping, while data placed into `style` still requires per-property validation. A better approach is usually to avoid generating `style` attributes from untrusted strings and instead use fixed classes or CSSOM.

### 9.1. Style elements introduce an HTML raw-text boundary

In HTML:

```html
<style>
  .notice { color: blue; }
</style>
```

the contents inside `<style>` are processed by the HTML parser under raw-text rules before the CSS parser receives the stylesheet. The sequence `</style>` can close the style element at the HTML layer even when the author believes it sits inside a CSS string or comment.

Consequently, escaping for the CSS context does not automatically protect every case when concatenating data into `<style>`. Do not insert untrusted input into style element content. Keep stylesheets static and update specific values via CSSOM after validation.

## 10. CSS.escape, CSSOM, and safe APIs

| API | Use for | Do not use to |
|---|---|---|
| `CSS.escape(value)` | Escape identifiers used in selectors | Escape property values, CSS strings, or URLs |
| `element.style.setProperty()` | Update a CSS declaration via CSSOM | Accept arbitrary CSS without validation |
| `element.classList.add/remove()` | Add/remove predefined classes | Accept arbitrary class names without control |
| `textContent` | Insert data into the DOM as text | Create rich HTML |
| `CSS.supports(property, value)` | Check if the browser recognizes property/value syntax | Validate business permissions or allowlists |
| `new URL()` | Parse and normalize URLs | Prove a URL points to a trusted source |

### 10.1. CSS.supports() only checks syntax

Example:

```js
CSS.supports("color", "rebeccapurple"); // true
CSS.supports("color", "not-a-color");   // false
```

If `CSS.supports()` returns true, it only means the browser supports the value under CSS grammar. It does not state whether the product wants to allow that color, nor does it evaluate side effects of complex properties.

For user input, enforce a business allowlist first; `CSS.supports()` can serve as an additional compatibility check.

### 10.2. Selecting fixed classes is usually better than generating CSS

Instead of:

```js
styleElement.textContent =
  ".card { color: " + userColor + "; background: " + userBackground + "; }";
```

define classes:

```css
.card--light { color: #111827; background: #ffffff; }
.card--dark { color: #f9fafb; background: #111827; }
.card--brand { color: #ffffff; background: #0f766e; }
```

Then select the state using classes:

```js
const allowedThemes = new Set(["light", "dark", "brand"]);

if (allowedThemes.has(theme)) {
  card.classList.remove("card--light", "card--dark", "card--brand");
  card.classList.add("card--" + theme);
}
```

This approach is simple, easy to review, and prevents input data from becoming CSS source.

## 11. CSP and CSS injection

**Content Security Policy (CSP)** can restrict which stylesheets load and how inline styles are used. Example:

```http
Content-Security-Policy: default-src 'self'; style-src 'self'; style-src-attr 'none'; object-src 'none'; base-uri 'none'
```

- `style-src` controls stylesheet sources and serves as fallback for more specific style directives.
- `style-src-attr` controls inline style attributes in supporting browsers.
- `style-src-elem` controls style elements and stylesheet links in supporting browsers.
- `object-src 'none'` and `base-uri 'none'` are related hardening layers that do not directly encode CSS values.

CSP restricts where CSS is loaded from and can block certain inline styles, but **it is not a CSS sanitizer**. If an application serves a valid stylesheet containing attacker-controlled data, CSP does not necessarily prevent that data from altering declarations within that stylesheet.

### 11.1. CSP does not replace validation/encoding

Suppose a stylesheet comes from `'self'` but the server concatenated unsafe input into the stylesheet. The browser still loads the same-origin stylesheet and parses its contents. CSP `style-src 'self'` does not know which declarations originated from a user.

Therefore, you must fix the data flow and pass only validated values to CSSOM/appropriate properties. CSP is defense in depth.

### 11.2. Trusted Types is not a CSS encoder

Trusted Types focuses on specific DOM injection sinks, particularly script/HTML-related sinks. It does not automatically make arbitrary CSS property values, selectors, or stylesheet strings safe.

If an application uses Trusted Types to protect `innerHTML`, CSS injection must still be handled separately. Do not treat `TrustedHTML` as a type that substitutes for validated CSS values.

## 12. Hands-on: reproducing and fixing CSS injection locally

The lab below creates a local HTML page. The "Try string concatenation" button inserts a value into a stylesheet; the "Safe approach" button accepts only colors from an allowlist and updates CSS via CSSOM.

### 12.1. Create the CSS injection lab file

Create `css-encoding-lab.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CSS encoding lab</title>
  <style id="dynamic-style"></style>
  <style>
    body { font-family: sans-serif; padding: 2rem; }
    .preview {
      border: 1px solid #888;
      padding: 1rem;
      margin-top: 1rem;
      color: #111827;
      background: white;
    }
    .status { margin-top: 1rem; }
  </style>
</head>
<body>
  <h1>CSS injection lab</h1>
  <label for="css-value">Color value:</label>
  <input id="css-value" value="teal">
  <button id="unsafe">Try string concatenation</button>
  <button id="safe">Safe approach</button>

  <div class="preview" id="preview">
    Preview content
  </div>
  <p class="status" id="status" aria-live="polite"></p>

  <script>
    const input = document.getElementById("css-value");
    const preview = document.getElementById("preview");
    const styleElement = document.getElementById("dynamic-style");
    const status = document.getElementById("status");

    document.getElementById("unsafe").addEventListener("click", () => {
      // VULNERABLE DEMO: input can contain extra CSS declarations.
      styleElement.textContent =
        ".preview { color: " + input.value + "; }";
      status.textContent = "Concatenated input directly into stylesheet.";
    });

    const allowedColors = new Set([
      "black", "white", "navy", "teal", "tomato"
    ]);

    document.getElementById("safe").addEventListener("click", () => {
      const value = input.value.trim().toLowerCase();

      if (!allowedColors.has(value)) {
        status.textContent = "Rejected: color is not in the allowlist.";
        return;
      }

      preview.style.setProperty("color", value);
      styleElement.textContent = "";
      status.textContent = "Updated color via CSSOM after validation.";
    });
  </script>
</body>
</html>
```

Open the file in the browser. Enter a normal value like `teal`, then try the following string with the string concatenation button:

```text
teal; background-color: yellow; border: 6px solid red
```

With the "Try string concatenation" button, multiple declarations are applied. With the "Safe approach" button, the value is rejected because it is not in the allowlist. This example illustrates CSS declaration injection; it does not execute JavaScript.

### 12.2. Inspect CSSOM and DOM

Open DevTools:

1. Select the **Elements** tab and select `#dynamic-style`.
2. Observe the generated stylesheet after clicking the string concatenation button.
3. Select `#preview` and view the **Computed** tab to identify which properties changed.
4. Switch to the safe button and observe the style updated directly on the element.
5. Try the value `red; display: none` and confirm the allowlist rejects it.
6. Check Console to ensure there are no syntax errors.

### 12.3. Extension exercises

- Replace the color allowlist with a theme allowlist (`light`, `dark`, `brand`) and fixed CSS classes.
- Add a width field accepting only numbers from 120 to 960, with the unit appended by code.
- Add an ID field and use `CSS.escape()` when building a selector; test IDs containing colons or spaces.
- Add an image URL field and validate the URL using `new URL()` and an origin allowlist before assigning `img.src`.
- Configure CSP `style-src-attr 'none'` on a local server and observe how inline style attributes are affected; check browser support for the directive.

Do not use the lab to test websites or accounts you are not authorized to test.

## 13. Checklist for handling data placed into CSS

1. **Identify context:** Identifier, selector, string, property value, URL, style attribute, or style element?
2. **Prefer not accepting arbitrary CSS:** Use predefined classes, themes, and enums.
3. **Identifier:** Use `CSS.escape()` when data is genuinely an identifier in a selector.
4. **Selector:** Avoid concatenating selectors from input; prefer DOM references and fixed classes.
5. **Property value:** Validate per property; use allowlists, ranges, and specific data types.
6. **CSSOM:** Use `style.setProperty()` for validated values; this API does not replace validation.
7. **String:** Avoid putting user data into CSS `content`; render text using `textContent`.
8. **URL:** Parse URLs, restrict scheme/host/origin, and use `img` elements where appropriate; do not concatenate input into `url()`.
9. **HTML nesting:** For style attributes, handle both the HTML attribute context and CSS value context; for style elements, avoid concatenating input into raw text.
10. **Custom properties:** Validate data at the property consuming `var()`, not only where the custom property is assigned.
11. **CSP:** Set `style-src`, consider `style-src-attr` and `style-src-elem`; treat CSP as defense in depth.
12. **Trusted Types:** Do not treat Trusted Types as a CSS encoder.
13. **Testing:** Test semicolons, quotes, backslashes, newlines, parentheses, `url()`, and non-allowlisted values.
14. **Impact review:** Check whether CSS can hide warnings, alter UI, generate network requests, or leak DOM state.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "CSS.escape() escapes all CSS." | It is meant for identifiers, especially when constructing selectors. |
| "HTML attribute encoding is safe enough for style attributes." | Both the HTML attribute layer and CSS declaration/value layer must be protected. |
| "CSS injection is always XSS." | CSS generally does not execute general JavaScript; impacts can be UI tampering, requests, or data inference. |
| "Using style.setProperty eliminates the need to validate." | CSSOM avoids stylesheet concatenation but still requires grammar and business value validation. |
| "CSS.supports() returning true means the value is allowed." | It only checks whether the browser accepts the property/value syntax. |
| "Escaping a URL for CSS is enough." | URLs require parsing and separate scheme/host/origin checks. |
| "CSP style-src eliminates CSS injection automatically." | CSP controls stylesheet sources/policies, not sanitizing data inside allowed stylesheets. |
| "Trusted Types protects every sink." | Trusted Types is not a CSS encoding API. |
| "You can decode/escape multiple times to be sure." | Repeated processing can alter syntax; identify the context and encode once at the sink. |
| "If users only enter colors, allow any CSS color grammar." | If the product only needs a few colors, a specific allowlist reduces attack surface and is easier to review. |

## 15. Review questions

1. What is CSS injection and how does it differ from Reflected XSS?
2. Why can an input containing a semicolon break out of a property value and insert a new declaration?
3. Which context is `CSS.escape()` suitable for? Why should it not be used for colors or URLs?
4. Why does a style attribute require both HTML attribute encoding and CSS validation?
5. Why does concatenating input into `<style>` introduce additional risk from HTML raw-text parsing?
6. What does `style.setProperty()` help with, and what does it not solve?
7. Why must custom properties be evaluated where `var()` is used?
8. Can `CSS.supports()` replace a business allowlist?
9. What risks can CSS `url()` and `@import` create?
10. How do CSP `style-src` and `style-src-attr` differ?
11. Is Trusted Types a CSS encoder?
12. When only displaying user content, why is `textContent` more appropriate than CSS `content`?

**Guided answers:** (1) CSS injection alters stylesheet syntax/meaning; Reflected XSS leads to script execution in the victim origin. (2) A semicolon terminates the current declaration. (3) Escaping identifiers in selectors; property and URL grammars differ. (4) The HTML parser processes attributes before the CSS parser. (5) `</style>` can close the element at the HTML layer before the CSS parser processes it. (6) Updates a declaration via CSSOM, but does not validate business values. (7) The token stream can become syntax of the consuming property. (8) No. (9) Loading external resources, tracking, or certain data inference channels. (10) One directive controls stylesheet sources, while the other controls inline style attributes. (11) No. (12) `textContent` creates a text node without requiring the CSS or HTML parser to interpret data.

## 16. References

- [MDN — CSS.escape()](https://developer.mozilla.org/en-US/docs/Web/API/CSS/escape_static): Escaping values used as CSS identifiers.
- [MDN — CSS Object Model (CSSOM)](https://developer.mozilla.org/en-US/docs/Web/API/CSS_Object_Model): APIs for manipulating stylesheets and style declarations.
- [MDN — CSSStyleDeclaration.setProperty()](https://developer.mozilla.org/en-US/docs/Web/API/CSSStyleDeclaration/setProperty): Updating a property via CSSOM.
- [MDN — CSS.supports()](https://developer.mozilla.org/en-US/docs/Web/API/CSS/supports_static): Checking browser support for a property/value.
- [W3C — CSS Syntax Module Level 3](https://www.w3.org/TR/css-syntax-3/): CSS tokenization, parsing, and serialization.
- [OWASP — CSS Injection](https://owasp.org/www-community/attacks/CSS_Injection): Overview of CSS injection risks and impact types.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): CSP directives, including stylesheet policies.
- [MDN — style-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/style-src): Controlling stylesheet sources.
- [MDN — style-src-attr](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/style-src-attr): Controlling inline style attributes.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): Scope and limitations of Trusted Types for DOM injection sinks.

**Connection to the web security model:** CSS encoding is part of contextual output encoding. Data placed into selectors, CSS strings, property values, or URLs requires different handling. HTML escaping, URL validation, `CSS.escape`, CSSOM, CSP, and Trusted Types address distinct problem layers; combining each layer appropriately prevents user data from altering stylesheet structure or causing unintended behavior.
