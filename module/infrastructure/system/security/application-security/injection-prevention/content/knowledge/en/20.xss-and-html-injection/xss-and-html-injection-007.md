# CSS context encoding: context-appropriate encoding when data enters CSS

## Learning objectives

After this lesson, learners will be able to:

1. Explain what **CSS context encoding** is and why HTML escaping, JavaScript escaping, and CSS escaping are distinct operations.
2. Distinguish positions where data can enter CSS: **identifiers, selectors, strings, property values, URLs, custom properties, HTML `style` attributes, and `<style>` elements**.
3. Use `CSS.escape()` appropriately when inserting a **CSS identifier** into a selector, while recognizing scenarios it **does not** protect.
4. Prefer **fixed styles/classes, typed values, allowlists, and DOM/CSSOM APIs** instead of constructing entire CSS sources from user-controlled strings.
5. Assess risks from `url()`, `@import`, font/image requests, UI manipulation, and secret data, and how they differ from **JavaScript-executing XSS**.
6. Configure output encoding and CSS/HTML sanitization in the right places when an application permits rich text or customizable styles.
7. Understand the limits of **Content Security Policy (CSP)**, frontend framework autoescaping, and CSS-in-JS.
8. Design tests proving data does not escape CSS context, add unintended declarations/rules, or access out-of-policy resources.

## 1. What is CSS context encoding?

**CSS (Cascading Style Sheets)** is the language describing how browsers present documents. CSS has its own syntax for **selectors**, **property declarations**, **values**, **strings**, **URLs**, **at-rules**, and **escape sequences**. When an application puts data from HTTP, databases, webhooks, files, or user profiles into CSS, it must ensure that data **is not interpreted as a snippet of control syntax beyond its intended purpose**.

Example fixed style rule:

```css
.profile-card {
  color: #223344;
  background-color: #f4f6f8;
}
```

The internal parts play different roles:

| Component | Example | Role |
| --- | --- | --- |
| Selector | `.profile-card` | Determines which elements are styled |
| Property name | `color` | Selects presentation property |
| Property value | `#223344` | Value for that property |
| Declaration separator | `;` | Terminates a declaration |
| Rule braces | `{ ... }` | Delimits CSS rule body |
| CSS string | `"Notification"` | String value in permitted syntax |
| URL token | `url("/assets/a.png")` | References a resource |

**CSS context encoding** encodes characters into valid representations for a **specific CSS syntactic position**. However, not every position can be defended by escaping alone: for **property names**, **selector structures**, **URLs**, **entire CSS blocks**, or complex CSS features, you typically must use **allowlists**, **typed validation**, or remove client control altogether.

An overarching principle:

> **Do not turn data into CSS source if the requirement can be expressed via fixed styles/classes or validated structured CSS values.**

This lesson falls within **XSS and HTML injection**, yet requires precision: **CSS injection** does not mean every malicious CSS string can run JavaScript in modern browsers. Impacts can include altering the UI, hiding information/warnings, loading external resources, tracking, or exposing data under certain conditions. Some CSS/HTML paths can lead to XSS if data escapes back into HTML/JavaScript or encounters unsafe engines/features.

## 2. Before CSS sits the HTML parser or DOM

The same value can pass through **multiple sequential parsers**. For example:

```html
<div style="color: #336699">Hello</div>
```

The browser must parse the **HTML attribute**, then parse the **CSS declaration list** inside `style`. Two distinct boundaries:

```mermaid
flowchart TD
    A["Untrusted input"] --> B{"Where is it placed?"}
    B --> C["HTML attribute: style=\"...\""]
    C --> D["HTML parser: attribute boundary"]
    D --> E["CSS parser: property/value boundary"]
    B --> F["style element or stylesheet source"]
    F --> G["HTML raw-text parser / CSS parser"]
    B --> H["DOM style/CSSOM API"]
    H --> I["Single property/value via API"]
    E --> J["Rendering, network resource loads, UI state"]
    G --> J
    I --> J
```

If manually concatenating strings:

```javascript
// UNSAFE: input is embedded directly into HTML source.
container.innerHTML =
  '<div style="color: ' + userColor + '">Hello</div>';
```

both **HTML attribute injection** and **CSS injection** are concerns. A double quote in `userColor` can terminate the attribute in the HTML parser if unencoded, at which point the bug is no longer confined to a CSS value.

Conversely, using the DOM:

```javascript
const box = document.createElement("div");
box.textContent = "Hello";
box.style.color = validatedColor;
container.appendChild(box);
```

avoids manually building **HTML source**. Still, `validatedColor` must be checked to ensure it is a **valid color per policy**. **DOM/CSSOM APIs prevent certain string-structure breaks**, but do not prove every user-submitted CSS value is business-appropriate or safe in impact.

## 3. Classifying CSS contexts and proper methods

There is no single `escapeCss(value)` function safe for every position.

| CSS context | Example position | Preferred handling | What to avoid |
| --- | --- | --- | --- |
| **Identifier** | ID/class in selector | `CSS.escape()` for **one identifier** | Concatenating raw names into `querySelector` |
| **Selector structure** | `.a > .b[attr=...]` | Choose **fixed selector templates** | Letting clients submit raw selectors |
| **Property name** | `color:` | Fixed property allowlist | Arbitrary `style.setProperty(userProperty, value)` |
| **Typed property value** | `color: #123456` | Parse/validate enum, color, number, length | Trusting arbitrary CSS strings |
| **CSS string** | `content: "..."` | Avoid source; use DOM text or proper CSS string serializer | Using HTML escape/`JSON.stringify` as a generic CSS escape |
| **CSS URL** | `background-image: url(...)` | URL parsing + protocol/origin/resource policy | Treating CSS escaping as URL control |
| **Custom property** | `--brand-color: ...` | Restrict value types and where `var()` is consumed | Treating custom properties as harmless data zones |
| **HTML style attribute** | `style="color: ..."` | DOM style API, or both HTML/CSS context policies | Only HTML-escaping then allowing free-form CSS |
| **Style element** | `<style> ... </style>` | Trusted/static CSS source; replace choices with classes/enums | Inserting raw client-entered CSS |
| **Stylesheet/at-rule** | `@import`, `@font-face` | Trusted templates, resource allowlists | Letting users add arbitrary rules/URLs |

In CSS, **encoding** generally refers to token-appropriate serialization/escaping. In injection prevention, we also need **semantic validation**: a syntactically properly escaped value can still be `display: none` or `position: fixed`, yielding UI outside policy.

## 4. CSS identifiers: using CSS.escape() for its intended job

An **identifier** in CSS can be a class name, ID, custom property name, or matching selector segment. Identifiers have specific rules: spaces, dots, brackets, colons, or digits in certain positions can carry structural meaning.

For instance, an application has an element with a system-assigned ID, yet the ID may contain special characters:

```html
<div id="invoice:2026.11">Invoice content</div>
```

If you write:

```javascript
// UNSAFE/SEMANTICALLY WRONG SELECTOR:
const selector = "#" + userControlledId;
const element = document.querySelector(selector);
```

then `:` can be read as starting a pseudo-class, `.` as a class selector, and `]` can cause parser errors. Input is being read as selector syntax rather than a literal ID.

Better:

```javascript
const id = "invoice:2026.11";
const selector = "#" + CSS.escape(id);
const element = document.querySelector(selector);
```

`CSS.escape(value)` produces a representation suitable for using **a value as a CSS identifier**. For example, an ID containing `:` or `.` is escaped so the selector matches the element with that literal ID rather than interpreting characters as pseudo-classes or new classes.

### CSS.escape() is not a universal CSS protection function

Do not use it for:

- **Full user-entered selectors**; it can intentionally break syntax and does not turn arbitrary node selection into a valid permission.
- **URLs** inside `url()`; it does not check protocol, origin, or resource content.
- **Raw property values** such as `background-image`, `width`, `transform`; values are not necessarily identifiers.
- **String literals** in `content: "..."`; string grammar differs from identifier grammar.
- **CSS declaration lists** or entire `<style>` blocks.
- **HTML attributes**; CSS escaping does not replace HTML escaping.

If you know the ID and only need to find the element, use `document.getElementById(id)`—no need to build a selector string. When a selector with a dynamic identifier segment is required, escape only the **identifier portion**, keeping selector structure decided by code:

```javascript
const escapedId = CSS.escape(knownId);
const safeSelector = ".invoice-list > #" + escapedId;
// ".invoice-list > #" is trusted source.
const item = document.querySelector(safeSelector);
```

**Object selection permissions must still be checked separately.** `CSS.escape()` makes a selector syntactically valid; it does not restrict which nodes or data the application may access.

## 5. How do CSS escape characters work?

CSS supports **backslash escapes** and **hexadecimal escapes** in supporting tokens. For example, `;` at code point U+003B can be represented by a hex escape sequence starting with `\3B` in an appropriate token position.

Some character representation examples (syntax illustration only, **not** a sanitizer function):

| Literal character | CSS hex escape concept | Notes |
| --- | --- | --- |
| `;` | `\3B ` | A space after hex digits can serve as the escape terminator |
| `:` | `\3A ` | Does not make arbitrary input a valid selector |
| `(` | `\28 ` | Only meaningful inside appropriate token types |
| `)` | `\29 ` | Does not replace code-controlled CSS structure |
| `"` | `\22 ` | CSS strings must also handle other characters/contexts |
| `\` | `\5C ` | Repeated escaping or double-escaping can corrupt semantics |

CSS allows hex escapes of up to **six hex digits**; a trailing whitespace character may be needed afterward to prevent a following hex digit from being consumed into the same escape. Rules differ among **identifiers**, **strings**, and other syntactic positions. Writing `\3B ` does not mean arbitrary `;` everywhere is safe.

Example of what not to do:

```javascript
// WRONG BY DESIGN: "already escaped" yet still concatenating input into full CSS source.
const source = ".message { " + escapedUntrustedCss + " }";
stylesheet.insertRule(source);
```

Even with a few characters escaped, the API still accepts **source code of a CSS rule**. If the goal is merely changing a color, use a **value parser/allowlist** and call `element.style.setProperty("color", validatedColor)` or a constant CSS class.

### Why does HTML escaping not solve CSS context?

HTML escaping handles characters that break HTML text/attributes, such as `&`, `<`, `>`, and attribute quotes. The CSS parser has its own grammar for `;`, `{`, `}`, `@`, `url(...)`, `var(...)`, and selectors. A value that **does not break out of an HTML attribute** can still carry a **CSS value/declaration** outside policy.

Conversely, CSS escaping does not prevent breaking out of an HTML attribute if input is inserted into HTML source before the CSS parser sees it.

## 6. Choosing classes/themes from an allowlist: the preferred solution

Many “customize UI” APIs really only need one of a few themes:

```json
{
  "theme": "ocean"
}
```

There is no need to accept raw `background: ...; color: ...`. The frontend uses an enum/theme ID:

```javascript
const THEME_CLASSES = Object.freeze({
  ocean: "theme-ocean",
  forest: "theme-forest",
  neutral: "theme-neutral",
});

function applyTheme(element, requestedTheme) {
  if (!Object.hasOwn(THEME_CLASSES, requestedTheme)) {
    throw new Error("Unsupported theme");
  }
  const themeClass = THEME_CLASSES[requestedTheme];

  element.classList.remove(...Object.values(THEME_CLASSES));
  element.classList.add(themeClass);
}
```

CSS declared ahead of time by developers:

```css
.theme-ocean {
  color: #123d58;
  background-color: #e8f4fb;
}

.theme-forest {
  color: #184f35;
  background-color: #eaf5ed;
}

.theme-neutral {
  color: #222222;
  background-color: #f1f1f1;
}
```

Advantages:

1. Clients cannot inject new property names, rules, selectors, or URLs.
2. Every color/contrast/accessibility combination is code-reviewed beforehand.
3. Each theme can be tested without testing arbitrary CSS syntax.
4. UX/UI policies and the design system stay consistent.
5. No need to write custom CSS string escaping functions.

If UI needs more customization, prefer **separate typed fields** like `fontSizePx`, `accentColor`, `spacingScale` instead of an arbitrary `cssText` field.

## 7. Typed values: allow only defined color or length formats

Example where an app lets users pick text color in `#RRGGBB` format:

```javascript
function requireHexColor(value) {
  if (typeof value !== "string"
      || !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new TypeError("Invalid color");
  }
  return value;
}

function setAccentColor(element, userColor) {
  const checked = requireHexColor(userColor);
  element.style.setProperty("color", checked);
}
```

These are two distinct layers:

- **Typed validation:** allows only `#RRGGBB`, rejecting `url(...)`, `var(...)`, `inherit`, `;`, or full declarations.
- **CSSOM:** `setProperty` operates on **one fixed property** instead of concatenating CSS source snippets.

For length values:

```javascript
function setCardWidth(element, widthPx) {
  if (!Number.isFinite(widthPx)
      || widthPx < 120
      || widthPx > 800) {
    throw new RangeError("Width out of range");
  }
  element.style.width = String(Math.round(widthPx)) + "px";
}
```

Do not accept `"100%; position: fixed"` and concatenate into CSS. Convert numbers into an application-decided compact form (`px`) to keep the value strictly typed.

**Business note:** A syntactically valid color or dimension can still cause UX issues (too low contrast, hidden buttons, layout overflow). Additional policies for contrast ratios, min/max bounds, and editable elements may be required.

## 8. CSSOM setProperty(): protects structure, does not verify value semantics

A safer pattern than source concatenation:

```javascript
const propertyName = "background-color"; // CONSTANT owned by application
const value = requireHexColor(requestedBackground);
panel.style.setProperty(propertyName, value);
```

Do not extrapolate to:

```javascript
// RISKY if the client can pick arbitrary property/value pairs.
panel.style.setProperty(request.property, request.value);
```

In the second example, the client can pick properties that drastically alter the UI, such as `display`, `visibility`, `position`, `pointer-events`, or `z-index`. Browser CSSOM may prevent a value string from “breaking out” into multiple declarations, yet **the client still controls which behavior gets applied**.

An API supporting multiple properties needs an allowlist mapping:

```javascript
const PROPERTY_SETTERS = Object.freeze({
  textColor: (element, value) =>
    element.style.setProperty("color", requireHexColor(value)),

  backgroundColor: (element, value) =>
    element.style.setProperty("background-color", requireHexColor(value)),
});

function applyStyleOption(element, option, rawValue) {
  if (!Object.hasOwn(PROPERTY_SETTERS, option)) {
    throw new Error("Style option not allowed");
  }
  const setter = PROPERTY_SETTERS[option];
  setter(element, rawValue);
}
```

This policy is clearer than a “CSS sanitizer” that accepts arbitrary properties/values and tries to strip suspicious-looking strings.

Avoid `element.style.cssText = userCss` or `element.setAttribute("style", userCss)` when data comes from users. Both accept a **CSS declaration list string**, granting control over multiple properties.

## 9. CSS string context: content, quotes, and newlines

A CSS string literal can appear inside `content`:

```css
.notice::after {
  content: "Updated";
}
```

Problems arise if an application builds it manually:

```javascript
// UNSAFE: client text enters CSS string source.
const rule = '.notice::after { content: "' + message + '"; }';
sheet.insertRule(rule);
```

`message` may contain quotes, backslashes, newlines, or other syntax altering how the parser interprets the rule.

**Preferred solution:** If this content is text to display to users, use DOM text instead of CSS `content`:

```javascript
const notice = document.createElement("span");
notice.className = "notice-text";
notice.textContent = userMessage;
container.appendChild(notice);
```

CSS handles only presentation:

```css
.notice-text {
  font-weight: 600;
  color: #233344;
}
```

If a specialized application genuinely needs to generate CSS strings from data (e.g., a CSS compiler), use a **verified CSS string serializer/AST builder** per CSS Syntax, properly handling quotes, backslashes, newlines, control characters, and target parser specifics. Do not treat `JSON.stringify(message)` as a universal CSS serializer: **JSON strings and CSS strings have different escape grammars**, especially for newline and Unicode escapes.

And do not use `CSS.escape(message)` as a CSS string encoder: `CSS.escape` is for **identifiers**, not complete string literals.

## 10. CSS URL context: string encoding is not enough, destinations must be controlled

CSS allows URLs in several properties:

```css
.avatar {
  background-image: url("/assets/default-avatar.png");
}
```

If users can supply `backgroundUrl`, consider what **the browser will do with the URL**: fetch images/fonts/resources, send requests to external origins, potentially attach HTTP metadata per browser policy, or trigger renderer-specific effects.

A risky pattern:

```javascript
// Do not accept raw CSS value/URL from clients and assume it is safe.
element.style.backgroundImage = "url(" + request.backgroundUrl + ")";
```

A good solution is **mapping system-managed asset IDs** to authorized URLs:

```javascript
const BACKGROUNDS = Object.freeze({
  plain: "/assets/background-plain.png",
  mesh: "/assets/background-mesh.png",
});

function applyBackground(element, backgroundId) {
  if (!Object.hasOwn(BACKGROUNDS, backgroundId)) {
    throw new Error("Unsupported background");
  }
  const trustedUrl = BACKGROUNDS[backgroundId];

  // URL here is a server/app-managed constant, not directly from request.
  element.style.backgroundImage = 'url("' + trustedUrl + '")';
}
```

If business rules genuinely require dynamic URLs, define a **URL policy**:

1. Parse URLs with a standard URL API, not just start-of-string regex.
2. Accept only schemes like `https:` (or internal URLs per contract), rejecting disallowed protocols.
3. Restrict origins/hostnames or map asset IDs to trusted CDNs; account for redirects and wildcard domains.
4. Check resource owner/tenant in storage/CDN for private assets.
5. Block unintended fetch paths during server-side rendering (PDF renderers/browser automation) via network policies; URL validation does not replace SSRF defense.
6. Limit resource sizes, types, formats, and reachability; avoid loading excessive URLs on a single page.
7. Serialize CSS URL values using supported APIs/libraries; never concatenate raw input into `url(...)`.
8. Configure CSP, Referrer-Policy, and appropriate request limits as defense in depth.

**Do not assume `url(javascript:...)` in modern CSS is a reliable mechanism to execute JavaScript.** Most modern CSS resource-loading contexts do not run JavaScript via such URLs; yet **that does not make arbitrary CSS URLs safe**. Outbound requests, resource access, and interactions with other renderers/engines must still be controlled.

## 11. CSS @import, @font-face, and resource loading sources

When clients control **entire stylesheet sources**, they can influence at-rules or font/resource declarations beyond a single color:

```css
@import url("https://styles.example.test/theme.css");

@font-face {
  font-family: "TrustedUI";
  src: url("/assets/trusted-font.woff2") format("woff2");
}
```

In the trusted pattern, resource sources are defined and checked by the application. If users are permitted to add arbitrary `@import`, `@font-face`, or `background-image`, the application must account for:

- Browsers fetching external CSS/fonts/images;
- Trust level of the stylesheet-hosting origin;
- Ability to alter presentation to spoof UI state;
- CSP `style-src`, `font-src`, `img-src`, and other directives matching resource types;
- Browser caching and network behavior of PDF/email renderers if present;
- Limits on request counts and resource sizes.

Never automatically allow a URL just because it ends in `.css`, `.png`, or `.woff2`. Filenames and extensions do not prove content, origin, or permission to use.

If the product only needs 3 themes, letting users pick a **theme ID** is enough; do not expose an API loading arbitrary stylesheets.

## 12. HTML style attribute: two consecutive encoding layers

Suppose a server-side template generates:

```html
<div style="color: USER_VALUE">Content</div>
```

Here `USER_VALUE` passes through **two contexts**:

1. **HTML attribute context:** content must stay within one attribute without creating new attributes or elements.
2. **CSS property value context:** only a single color value is permitted, without becoming another CSS declaration or resource reference.

**HTML escaping alone is insufficient.** A value can remain inside the attribute yet still be read by the CSS parser as undesired properties/values, such as `red; display: none`.

**CSS escaping alone is also insufficient.** If the application constructs HTML source directly, HTML quotes can still alter attribute boundaries before the CSS engine ever processes them.

In systems that must generate HTML strings on the server, the right mental order is:

```text
Raw input
  -> parse/validate as Color type (e.g. #RRGGBB)
  -> serialize CSS color value for CSS context
  -> insert into HTML template via engine with HTML attribute escaping
  -> browser HTML parser -> CSS parser
```

Still, **prefer** templates that do not let users select CSS syntax:

```html
<div class="status-chip status-chip--ok">Content</div>
```

or assign via CSSOM client-side from validated values. Even if the HTML template engine has autoescaping enabled, never pass a complete user-constructed `style` string expecting autoescape to make CSS safe.

## 13. Style element: HTML raw-text parser adds another boundary

Data embedded inside `<style>` carries a special risk because it is an **HTML raw-text element**. The HTML parser processes the `<style>` element before the CSS parser interprets the CSS inside.

```html
<style>
  .user-preview {
    color: #336699;
  }
</style>
```

If the server builds the source:

```javascript
// RISKY: userCss is treated as CSS source inside HTML.
const html = "<style>" + userCss + "</style>";
```

then not only can extra CSS rules be added: a sequence closing the style element in HTML source can **escape the `<style>` element** before CSS escaping/grammar even applies. Therefore, do not embed user-supplied CSS source directly into HTML documents.

**Key point:** A function knowing only CSS token escaping **cannot solve** the HTML raw-text parsing layer. Avoid putting input here, keep stylesheets trusted, or use APIs/serializers suited to the full parser chain and output policy.

If an application provides an online CSS editor, treat it as a **user-authored stylesheet** and design corresponding policies/sandboxing/risk controls. Never treat it as a simple text box.

## 14. CSS custom properties: CSS variables are not parameterized queries

Custom properties:

```css
.card {
  background-color: var(--card-accent);
}
```

Can be set via CSSOM:

```javascript
card.style.setProperty("--card-accent", requireHexColor(userColor));
```

When values are constrained to a color type, this pattern is straightforward to verify. However, if an API accepts:

```javascript
card.style.setProperty("--user-value", userProvidedCssText);
```

then **a custom property can hold CSS tokens** that are consumed wherever `var(--user-value)` is used. That value can affect a sensitive property, such as `background-image` or `display`, depending on code using the variable.

Therefore:

- Do not view `var(--name)` as a safe parameter-binding mechanism like SQL prepared statements.
- Inspect the **consumption points** of custom properties, not only where they are set.
- Define valid value domains for each custom property, e.g., hex color, bounded number, or spacing token.
- Do not let clients invent arbitrary custom property names if names affect multiple UI components.
- Do not accept “CSS fragments” and pass them into variables used in URLs, content, or other declarations.
- If platform-appropriate CSS registration/typed custom properties exist, treat them as supplementary tools rather than replacements for authorization and source control.

Custom properties are great for theming, yet require explicit **type contracts**.

## 15. React, Vue, and CSS-in-JS: HTML autoescaping does not equal CSS validation

Frontend frameworks help reduce HTML injection bugs by constructing DOM from data and escaping text contextually. However, this does not automatically address all CSS semantics.

### React

Example:

```jsx
function ProfileName({ displayName }) {
  return <span>{displayName}</span>;
}
```

`displayName` is inserted as text without becoming HTML source. Yet in styles:

```jsx
function ColorPreview({ userColor }) {
  return <span style={{ color: userColor }}>Preview</span>;
}
```

`style` is a JavaScript object, avoiding many HTML/CSS source-concatenation bugs, yet **`userColor` still requires domain validation** if users are not meant to pick arbitrary CSS values.

Better version:

```jsx
const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;

function ColorPreview({ userColor }) {
  const color = HEX_COLOR.test(userColor) ? userColor : "#223344";
  return <span style={{ color }}>Preview</span>;
}
```

If accepting URLs and constructing `backgroundImage` from input, separate URL policy and serialization are needed. Never rely on “React escapes JSX” to assume every CSS URL is safe.

### Vue

In Vue, binding objects to `:style` or selecting classes via `:class` keeps structure clear:

```vue
<template>
  <div :class="themeClass">{{ displayName }}</div>
</template>
```

`themeClass` must come from a **component allowlist**, not an arbitrary class/CSS string from the backend. Features like `v-html` or raw HTML have a different boundary from text bindings and require separate handling.

### CSS-in-JS and template literals

Some libraries let you write CSS in JavaScript:

```javascript
// RISKY if rawInput is concatenated directly into CSS source.
const cssRule = ".card { color: " + rawInput + "; }";
```

“Looking like JavaScript” does not turn that snippet into safe data. Depending on the library, interpolation may generate CSS source, CSS tokens, or invoke serializers. Verify the **specific API and version**; prefer typed props, theme tokens, and fixed style mappings. Never assume all CSS-in-JS automatically sanitizes user values.

## 16. Rich text, HTML sanitization, and the style attribute

Some products let users enter rich text or HTML: product descriptions, internal pages, CMS articles, email signatures. When content goes into an HTML sanitizer, decide explicitly **whether to allow `style` attributes or custom CSS**.

The safest choice for content needing only basic formatting is usually:

- Allow a finite set of HTML tags such as paragraphs, headings, emphasis, lists.
- Strip `<style>`, inline event handlers, and unneeded tags/scripts/resources.
- **Disallow arbitrary `style` attributes**, or allow only a tiny set of properties/values supported by a trusted sanitizer.
- Control URLs in `href`, `src`, and other resource attributes.
- Render via safe DOM/text APIs; avoid passing sanitized content back through parsers/templates.
- Pin sanitizer version/config and test with realistic content.

If business logic genuinely requires CSS inside rich text:

1. Use an **HTML sanitizer** with proper CSS sanitization support; never write DIY regex.
2. Configure allowlists by **property**, **value type**, **URL policy**, **at-rule**, and **selector scope**.
3. Consider **isolation via separate iframe/sandbox/origin** for untrusted documents containing custom CSS, depending on browser model and data permissions.
4. Do not take a sanitizer working for HTML fragments and assume it handles standalone CSS equally well.
5. Test SVG, MathML, foreign content, and all contexts the system permits; disable them if unneeded.
6. Track parser/browser/sanitizer updates, as CSS/HTML standards and extensions evolve.

**Note:** A sanitizer library with safe defaults for HTML text does not guarantee that custom configurations permitting `style` remain safe. Review policies and retest after every change.

## 17. CSP: a supplementary defense layer, not a CSS encoder

**Content Security Policy (CSP)** is used by browsers to restrict certain content sources and behaviors. For CSS:

- `style-src` controls stylesheet sources and types of inline styles per CSP rules;
- `style-src-elem` and `style-src-attr` can separate policies for stylesheet elements vs style attributes in supporting browsers;
- `img-src`, `font-src`, `connect-src`, and other resource directives restrict corresponding request types;
- `script-src` helps prevent many script execution paths, yet does not replace output encoding.

Example starter policy that must **be tested with the real frontend**:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'
```

This policy can affect inline styles and framework rendering mechanisms. In real projects, determine nonces/hashes for trusted inline resources if needed, verify browser support, review violation reports, and avoid adding `'unsafe-inline'` hastily just to silence errors.

**Limitations of CSP:**

1. CSP **does not make user-supplied CSS values business-valid**.
2. A valid stylesheet from a permitted source can still hold UI-harming rules if its source is user-controlled.
3. CSP can reduce loading resources from unapproved origins, yet **does not replace URL allowlists or resource authorization**.
4. How CSSOM/inline styles interact with CSP policies has details varying by browser, version, and API style; test on target platforms.
5. CSP does not prove XSS, SSTI, or CSS injection are absent while source structure is still concatenated from data.

CSP should be viewed as **defense in depth**, alongside fixed templates, typed values, URL policies, and testing.

## 18. What consequences can CSS injection cause?

Several consequences **do not require JavaScript execution**:

| Controlled behavior | Potential impact | Conditions to consider |
| --- | --- | --- |
| Hide warnings | Setting `display: none` or altering visibility | Attacker controls styles of sensitive regions |
| UI spoofing | Setting position, color, overlays, opacity | Selectors/properties can affect wide areas |
| Obscure or shift buttons | Changing layout, `pointer-events`, stacking | Can lead to UI redressing |
| Unintended resource loads | `url()`, `@import`, fonts/images | Network/CSP/URL policy permits |
| State-dependent URL requests | CSS selector/attribute conditions combined with resource URLs in certain techniques | Sensitive data in DOM, favorable browser/network behavior |
| Degrade page usability | Huge CSS, heavy animations, expensive layouts | Resource budgets and source permissions |
| Leaks via downstream systems | PDF/email renderers loading files/URLs/assets | Renderer holds special network/file privileges |

**Do not lump everything into “XSS.”** XSS is when unintended code/script executes in the web application's security context. CSS injection can cause **UI manipulation, network requests, information leaks via side channels**, and contribute to vulnerability chains, yet not every CSS injection achieves JavaScript execution.

Conversely, if CSS input also **breaks HTML attribute or `<style>` boundaries**, the browser may receive new HTML/scripts; then the risk relates directly to **HTML injection/XSS**. Hence the **entire parser chain** must be analyzed.

## 19. Contextual encoding and authorization are two separate problems

A product may allow tenants to customize avatars, brand colors, or email templates. Even when colors are validated as `#RRGGBB` and written safely via CSSOM, users must never be allowed to **modify another tenant's appearance**.

Proper workflow:

1. Authenticate principal from verified token/session.
2. Identify tenant and `appearance.update` permission on that tenant.
3. Parse request per schema: theme enum, hex color, bounded sizes.
4. Translate into allowlisted styles/classes or CSSOM on fixed properties.
5. Store validated configuration under owner/tenant; prevent others from overwriting.
6. On render, load the right tenant's config with scoped cache keys.
7. If asset URLs exist, verify owner/tenant and separate access permissions.
8. Validate displayed data per XSS/HTML context; do not turn style configs into free-form HTML/CSS source.

`CSS.escape(tenantId)` only makes a tenant ID a syntactically valid identifier; it **does not prove access rights**. If tenant B's cached page/theme is served to tenant A, that is an authorization/data-isolation bug outside CSS encoding scope.

## 20. Second-order CSS injection and multi-stage rendering loops

Dangerous data can be stored very “safely” initially:

```text
On save:
  INSERT INTO profile(theme_css) VALUES (?)
  -> uses parameterized SQL, no SQL injection.

On render:
  response.write("<style>" + profile.theme_css + "</style>")
  -> theme_css is turned into CSS/HTML source.

Result:
  CSS injection / HTML injection risk upon later use.
```

This is a form of **second-order injection**: data passes through storage as data and is later re-interpreted in a new language.

Sources to audit include:

- `theme_css`, `customStyle`, `fontUrl`, `backgroundImage` from databases;
- Cached or CMS-stored user rich-text HTML;
- “CSS code” entered by a tenant admin and published across the organization;
- Email/PDF templates containing styles inserted from imported files;
- Configurations from webhooks or partner systems;
- Content exported from an editor and rendered a second time;
- Legacy themes/versions cached without proper tenant-scoped keys.

Never treat strings in the database as trusted CSS merely because they “already went through the backend.” Preserve the **theme token or typed property** contract, enforce versioned permissions, and avoid re-parsing text as CSS source.

## 21. Code review checklist for CSS context encoding

When reading frontend/backend/template code, check:

1. Are there fields like `css`, `style`, `theme`, `color`, `font`, `background`, `selector`, `className`, or `customProperties` from clients?
2. Does the value enter **HTML source**, `style` attribute, `<style>`, CSS-in-JS source, `insertRule`, `cssText`, or a CSSOM property?
3. Are there **multiple sequential parsers** (HTML → CSS, CSS → URL, template → HTML → CSS)?
4. When inserting an **identifier**, is `CSS.escape()` used properly for the **identifier portion**?
5. For property names, is there a **fixed allowlist**?
6. For property values, are there schema/typed validation and range bounds?
7. Does code assume HTML escaping or `JSON.stringify` handles CSS grammar automatically?
8. Are untrusted strings inserted into CSS `content` or stylesheet source? Could DOM text be used instead?
9. Are there URLs in CSS? Have scheme/origin/resource/tenant/network policies been checked?
10. Can clients choose raw selectors, class lists, or `@import` outside policy?
11. Is user CSS placed into `<style>` or HTML strings capable of breaking raw-text/attribute boundaries?
12. Are HTML `style` attributes allowed from rich text? Does the sanitizer have a real CSS policy?
13. Do any custom filters/helpers/CSS-in-JS plugins inject source fragments?
14. Is CSP designed and tested in real browsers without unintentional relaxation?
15. Does CSS open paths to read DOM contents or fetch external URLs?
16. Are themes/assets bound to the right **principal/tenant/action** and cache scope?
17. Are input size, rule count, URL count, and output/resource usage bounded?
18. Have special characters, multiple contexts, and target browser/renderer versions been tested?

Using static analysis to search for `innerHTML`, `insertRule`, `cssText`, `setAttribute("style", ...)`, `<style>`, or CSS-in-JS interpolation is a step to locate candidates. **Not every usage of these APIs is an injection flaw**; trace data sources to exact sinks and inspect protective controls.

## 22. CSS context encoding test suite

Use test accounts and DOM/HTML fixtures containing no real secrets. For multi-tenant setups, create two distinct configs and permit only one principal to edit one side. Check **actual DOM/CSSOM**, **network requests**, and **permissions**, not merely HTTP status.

| Test case | Input or condition | Expected result |
| --- | --- | --- |
| Valid color | `#12AB34` | `color` property accurate, no other property changed |
| Truncated color | `#123` under RRGGBB-only contract | Rejected |
| Wrong type color | Object/array/null | Rejected before CSSOM |
| Declaration fragment | `red; display: none` | Not accepted as a color |
| URL in color | `url(https://example.test/a)` | Rejected |
| HTML quotes | Text containing `"`, `'`, `<`, `>` | Does not break attribute/markup |
| CSS separators | Input containing `;`, `{`, `}` | Creates no extra CSS rules/declarations |
| Special-char selector | ID containing `:`, `.`, `]` | `CSS.escape` or `getElementById` selects exact ID |
| Arbitrary selector | Client sends `body *` | Not accepted as a permitted selector |
| Unknown class | `theme-admin-overlay` not in allowlist | Rejected |
| CSS string text | Text with quotes/backslashes/newlines | Displays as text, not re-parsed as CSS |
| Template markers | String with `{{ ... }}` | Not re-evaluated by template engine |
| Out-of-origin URL | CSS background pointing to foreign host | Rejected by policy, creates no request |
| Unknown URL protocol | URL outside permitted schemes | Rejected |
| `@import` | Client tries adding at-rule source | Cannot inject arbitrary stylesheets |
| Custom property | Out-of-color-domain value for `--card-accent` | Rejected at set and consumption points |
| Style tag closure | Input with closing-tag-like sequence | Not placed into `<style>` source |
| Rich text style | HTML containing disallowed `style` | Sanitizer strips or limits per policy |
| React/Vue binding | Client-supplied value | Does not bypass contract just because framework escapes HTML |
| CSP | Out-of-policy stylesheet/URL | Policy acts as designed |
| CSS side effects | Input tries hiding warnings/adding overlays | Property allowlist blocks out-of-spec behavior |
| Cross-tenant | A alters B's theme/asset | Authorization rejects before save/render |
| Cache scope | A/B share template ID | No cross-contamination of themes or data |
| Resource exhaustion | Oversized input/theme, many assets | Bounded by size and request limits |
| Downstream PDF | CSS in report calls out-of-policy resource | PDF renderer restricted in network/file access |

### Example test with CSSOM and color validator

```javascript
function requireHexColor(value) {
  if (typeof value !== "string" || !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new TypeError("Invalid color");
  }
  return value;
}

function applyColor(node, input) {
  node.style.setProperty("color", requireHexColor(input));
}

const node = document.createElement("div");
applyColor(node, "#112233");

console.assert(node.style.getPropertyValue("color") !== "");
console.assert(node.style.getPropertyValue("display") === "");

let rejected = false;
try {
  applyColor(node, "red; display: none");
} catch (e) {
  rejected = e instanceof TypeError;
}
console.assert(rejected);
console.assert(node.style.getPropertyValue("display") === "");
```

Real tests must run in supported test runners and browsers; `console.assert` is illustrative only. Alongside unit tests, include integration tests observing DOM, styles, network, sanitizer, CSP, and authorization using two tenants' data.

**Do not conclude safety merely because browsers do not execute a `javascript:` string in a background image.** Risks can still involve resource fetching, UI redressing, unauthorized data exposure, or HTML boundaries in other contexts.

## 23. Practical scenario: multi-tenant branding customization page

A SaaS service lets businesses customize invoice pages. API:

```json
{
  "tenantId": "tenant-b",
  "accentColor": "#336699",
  "backgroundUrl": "https://outside.example.test/track.png",
  "customCss": ".invoice { display: none; }"
}
```

Backend writes:

```javascript
// UNSAFE — illustrates multiple mixed boundaries.
const html =
  '<style>.invoice { color: ' + body.accentColor +
  '; background-image: url("' + body.backgroundUrl +
  '"); }</style>' +
  '<div class="invoice">' + invoiceMarkup + '</div>' +
  '<style>' + body.customCss + '</style>';

return html;
```

The caller is logged into tenant A, yet can submit `tenantId=tenant-b`. `invoiceMarkup` also contains data fetched from the database.

**Question:** What flaws exist? Is simply adding HTML escaping or enabling CSP enough? Propose an API contract and remediation flow.

### Flaw analysis

1. **Mixing CSS values into HTML/CSS source:** `accentColor` is concatenated into a declaration. It must be validated as a defined color type; HTML escaping does not replace CSS validation.
2. **Out-of-policy URL:** client-supplied `backgroundUrl` can make browsers/PDF renderers send requests to unapproved hosts. Requires asset IDs or URL policies/sandboxing.
3. **Raw stylesheet injection:** `customCss` goes directly into `<style>`, able to change selectors, rules, at-rules, layout, or touch HTML raw-text boundaries.
4. **HTML injection/XSS:** `invoiceMarkup` might be trusted HTML or raw data; if built from user content without context-aware output encoding, handle independently.
5. **Authorization:** self-declared `tenantId` proves no permission. A principal in A must not modify configs or view invoices of B.
6. **CSP does not replace code fixes:** a policy may block some resources/inline styles, yet cannot guarantee CSS source means only “change color.”
7. **Cache/version bugs:** HTML and templates must bind to exact tenant/config versions; never share one cached render across A and B.
8. **Downstream contexts:** if email/PDF renderers process this HTML, add file/URL fetch policies, resource quotas, and appropriate XSS/HTML sanitization.

### Redesigned approach

Structured data request:

```json
{
  "tenantId": "tenant-a",
  "theme": "ocean",
  "accentColor": "#336699",
  "backgroundAssetId": "bg_7e2b9c"
}
```

Flow:

```text
HTTP request
  -> authenticate principal
  -> authorize appearance.update in selected tenant
  -> validate theme enum + accentColor #RRGGBB + assetId
  -> verify backgroundAssetId belongs to tenant and valid image type
  -> store structured theme tokens, never arbitrary CSS source
  -> render trusted template + HTML-escaped data
  -> apply class/theme and fixed CSS property value
  -> CSP/URL/network policy + per-tenant cache
  -> return HTML/preview only to authorized recipients
```

Frontend:

```javascript
const themeClasses = {
  ocean: "invoice-theme-ocean",
  neutral: "invoice-theme-neutral",
};

function renderAppearance(root, config) {
  if (!Object.hasOwn(themeClasses, config.theme)) {
    throw new Error("Invalid theme");
  }
  const themeClass = themeClasses[config.theme];

  root.className = "invoice " + themeClass;
  root.style.setProperty("color", requireHexColor(config.accentColor));
  // Background asset comes from a trusted server-verified and issued URL.
}
```

If the product **genuinely needs user-authored CSS**, that must be a dedicated feature: sanitizer/AST policy for properties, selectors, at-rules, and URLs; scope limits, isolated rendering environment where appropriate, quotas, approval/versioning, and testing on real browsers/renderers. Never add a `customCss` field to a color-picker API just for “flexibility.”

### Mandatory test cases

At minimum include: CSS separator injection, style-closing-tag-like strings, IDs/classes with special characters, out-of-allowlist URLs, unknown themes, malformed colors, arbitrary CSS rejected, principal A cannot edit B's theme, HTML invoice data does not become unauthorized markup, and PDF renderer loads no resources outside network policy.

## 24. Key takeaways

**CSS context encoding only makes sense when you know the exact position where data is used.** A **CSS identifier** may need `CSS.escape()`, yet **CSS strings, property values, URLs, selector structures, custom properties, HTML `style` attributes, and `<style>` source** are distinct contexts; no single universal escape function is safe for all of them.

Prefer **fixed classes/themes**, **typed value validation**, **CSSOM APIs** with server-chosen properties, URL/resource allowlists, and **HTML output encoding** at the right layer. Do not accept raw stylesheets or `cssText` from clients when business logic only needs color, size, or theme selection. Place **CSP**, CSS/HTML sanitization, resource limits, and runtime isolation where genuinely required as supplementary defensive layers—never using them to mask an unfixed data-to-source path. Finally, always verify **tenant/object permissions**, second-order sources, HTML → CSS → URL flows, and rendering outcomes to keep untrusted data strictly in the role of **data**, never unintended control syntax.
