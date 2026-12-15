# CSS Injection: Preventing Untrusted Data from Becoming UI Rules and Resource URLs

## 1. What is CSS injection?

**CSS injection** occurs when data from an untrusted source is placed into a position where a browser or a UI rendering engine **parses it as CSS syntax**, rather than treating it as a bounded business value. Someone who controls the data can alter style declarations, selectors, rules, or resource sources that the application did not intend to allow.

CSS (*Cascading Style Sheets*) primarily controls presentation: colors, dimensions, positioning, visibility, effects, and loading certain resources such as images or fonts. Consequently, the effects of CSS injection can include:

- Hiding security warnings, error states, or critical content.
- Altering layout, obscuring part of the interface, creating deceptive effects, and misleading users.
- Triggering requests to out-of-policy resources via URLs referenced by CSS, thereby introducing privacy, tracking, or resource-consumption risks.
- Under certain conditions and depending on browser characteristics, contributing to information leakage channels based on selectors and resource-loading requests. One should not assume all such techniques work across every browser.
- Impacting availability when animations, filters, fonts, or excessive amounts of CSS are involved.

**CSS injection does not automatically mean JavaScript execution is guaranteed.** Legacy CSS mechanisms that could lead to script execution in outdated browsers are not representative of modern browsers. XSS may occur when strings are concatenated into HTML or another script sink, but **UI and resource** risks of CSS remain significant even without JavaScript execution.

This lesson belongs to the **CSS and URLs** chapter of the **Injection Prevention** module. It applies the same general principle as SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: **untrusted data must not decide syntax or behavior at the sink**. However, CSS has its own grammar, so HTML escaping, URL encoding, or SQL parameterization is not a universal "CSS sanitization" method.

### Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish **HTML parsing**, **CSS parsing**, **URL parsing**, and DOM/CSSOM contexts.
2. Identify sources and sinks that commonly lead to CSS injection.
3. Know when to choose predefined CSS classes and when to assign a strictly validated CSS value.
4. Understand why `CSS.escape()` only serves certain selector/identifier positions and is not a sanitizer for an entire CSS stylesheet.
5. Control `url(...)`, CSS custom properties, dynamic stylesheets, and user-submitted style snippets.
6. Apply data constraints, parser-backed sanitizers, CSP, and browser testing as complementary defense layers.

## 2. Trust Boundary: How Does Data Enter the CSS Parser?

An application often starts with a legitimate requirement: letting users choose a button color, progress bar width, light/dark theme, or background image. The flaw arises when, instead of accepting **structured option types**, the application concatenates arbitrary strings directly into CSS source.

```mermaid
flowchart TD
    A["HTTP input / DB / theme config / CMS"] --> B{"How is the data used?"}
    B -->|"Concatenated into CSS source / cssText / rule"| C["CSS parser or stylesheet compiler"]
    C --> D["Modifies styles, selectors, resource URLs"]
    D --> E["UI/UX, privacy, resource loading, performance"]
    B -->|"Schema + enum + type constraints"| F["App-controlled classes/properties"]
    F --> G["CSSOM property with validated value"]
    G --> H["Browser applies style per contract"]
```

Model example:

```text
Business requirement:
    user selects "warning" or "success"

Trusted design:
    "warning" -> class "status-warning"
    "success" -> class "status-success"

Untrusted design:
    user sends raw CSS:
      "color: orange; ...;"
    application places it into style or stylesheet
```

In the second design, the program no longer just receives a business selection; it grants the sender the power to write **CSS declarations**.

### Less-Trusted Data Sources

- HTTP query/body/headers, form data, or URL fragments.
- Theme settings from user profiles, databases, queues, configuration files, or partner APIs.
- User-entered CSS/HTML/Markdown in a CMS or rich text editor.
- Third-party plugins, extensions, scripts, or LLM-synthesized data.
- A value that was "validated" when stored but is later passed to a **different sink**.

Data stored in a database **does not automatically become trusted**. If someone has permission to edit a `themeCss` field, the rendering system afterward must still treat that field as untrusted CSS source.

## 3. CSS Sinks to Identify During Code Review

| Sink | Example | Why vigilance is needed |
| --- | --- | --- |
| `element.style.cssText` | Assigning a CSS declaration string | The parser can accept **multiple declarations** from input. |
| `element.setAttribute("style", value)` | Assigning the content of the style attribute | The value is parsed as a CSS declaration list. |
| Interpolation inside `<style>...` | Server generating a stylesheet from raw data | Input can alter declarations/rules; also involves HTML parsing. |
| `styleElement.textContent` | Inserting CSS source via DOM | Avoids HTML string injection, but **still creates CSS source**. |
| `CSSStyleSheet.insertRule(...)` | Creating a new rule using a string | Input can control the selector/declarations inside the rule. |
| `CSSStyleSheet.replaceSync(...)` | Replacing a stylesheet's source | If source comes from the client, the client controls the entire stylesheet. |
| CSS-in-JS template/string | Interpolating theme or props into CSS | Source may be dynamically compiled/injected by the library. |
| `style.setProperty(name, value)` | Dynamically selecting property and value | High risk if `name` is arbitrary; `value` also needs a per-property policy. |
| `style.backgroundImage` | CSS value containing `url(...)` | Can trigger out-of-policy resource loading. |
| CSS custom properties | `--brand: value` and `var(--brand)` | A value can be substituted into a different property at a later step. |
| Selector string | `querySelector(...)` or dynamic stylesheet selector | Can change which elements are selected/styled, not only CSS statements. |
| Dynamically loaded `.css` file | Stylesheet URL or theme plugin | The stylesheet source/origin can be replaced. |

**Not all sinks carry the same level of risk.** Assigning a fixed property like `element.style.width` via CSSOM differs from accepting a whole `cssText`; a URL inside `background-image` differs from a percentage number for `width`.

## 4. Anti-Pattern: Concatenating Raw Input into a CSS Declaration

### 4.1. Concatenating a Color into `cssText`

Suppose the system only wants to let the client choose the color of a badge:

```js
// UNSAFE: rawColor comes from a user or external API.
function unsafeSetBadgeColor(badge, rawColor) {
  badge.style.cssText = "color: " + rawColor + ";";
}
```

The application expects `rawColor = "red"`. However, a string like `"red; visibility: hidden"` can become:

```css
color: red;
visibility: hidden;
```

In that case, the user has added **another declaration** rather than merely picking a color. This example illustrates **UI alteration**, not OS command execution or a data exfiltration payload.

A superficial change such as switching `+` to a JavaScript template literal **does not solve the problem**, because the result is still a string parsed by the CSS parser:

```js
// STILL CSS SOURCE, NOT CONSTRAINED DATA.
badge.style.cssText = `color: ${rawColor};`;
```

### 4.2. Concatenating Raw Input into a Stylesheet Rule

```js
// UNSAFE: a raw style string from user configuration.
const cssSource = ".notice { " + userProvidedDeclarations + " }";

const sheet = new CSSStyleSheet();
sheet.replaceSync(cssSource);
document.adoptedStyleSheets = [
  ...document.adoptedStyleSheets,
  sheet,
];
```

`replaceSync` takes **CSS source**. If `userProvidedDeclarations` is user-controlled, the program has handed over control of the declarations inside the rule; with other concatenation patterns, input can affect broader selector/rule structures.

A stylesheet populated via `styleElement.textContent = cssSource` is also not automatically safe simply because it avoids `innerHTML`. That only avoids **HTML source parsing** on the inserted data, while **CSS parsing still takes place**.

### 4.3. Concatenating CSS into an HTML Template

```html
<!-- UNSAFE if VALUE is unvalidated data -->
<div style="color: VALUE">Notice</div>
```

There are **two parser layers**:

1. The HTML parser reads the `style` attribute and quote boundaries.
2. The CSS parser reads that attribute's content as a declaration list.

HTML attribute encoding prevents data from breaking HTML syntax, **but does not guarantee that the CSS value/declaration content lies within the allowed set**. An HTML-escaped string can still carry an inappropriate CSS declaration after the browser parses the attribute.

If the goal is just a status color, there is no need to pass input through these two grammars: use a predefined CSS class.

## 5. What Consequences Can CSS Injection Cause?

### 5.1. UI Alteration and Deceiving Users

CSS can modify `display`, `visibility`, `opacity`, `position`, `z-index`, `pointer-events`, and many other properties. An uncontrolled rule can:

- Hide warnings and terms of use before a user clicks a button.
- Move a legitimate element out of view or render it non-interactive.
- Overlay fake content or mimic a trusted UI over the real interface.
- Mislead users about the value, status, or choice they are confirming.

This is a UI integrity risk; it does not need to produce a `<script>` to cause impact.

### 5.2. URLs in CSS Are a Resource-Loading Channel

Several CSS properties and at-rules can reference URLs, for example:

- `background-image: url(...)`
- `list-style-image: url(...)`
- `cursor: url(...)`
- `@font-face` with `src: url(...)`
- `@import` in stylesheets processed by the browser in appropriate contexts.

If an attacker can choose a resource's URL, the browser may send requests to out-of-policy hosts. Consequences include tracking viewers, leaking partial information sent according to network/referrer policy, network consumption, or unexpected interactions with internal/remote targets depending on the environment.

Under certain conditions, CSS selectors combined with state-dependent resource loading can become a data leakage channel. One must not extrapolate that **every** CSS injection allows directly reading the DOM, cookies, or cross-origin data: browser origin policy, CSP, DOM attributes, and how CSS is applied significantly affect the outcome.

### 5.3. CSS Injection and XSS Are Not the Same Thing

| Situation | Primary issue |
| --- | --- |
| Input introduces unintended CSS declarations | CSS injection |
| Input creates unintended HTML tags/attributes | HTML injection |
| Input causes the browser to execute unintended JavaScript | XSS |
| Input determines the URL of an image/font to be loaded | CSS URL/resource policy, privacy |
| Input inside CSS is later inserted into HTML/script source | Can become HTML/script injection at a **downstream sink**; data flow must be analyzed |

Do not make a blanket claim that "CSS with `javascript:` executes JavaScript" for modern browsers. A disallowed URL scheme should be blocked by **resource origin policy**, without lumping every scheme into the same exploit category.

## 6. Preferred Measure: Classes or Enums Instead of Free-Form CSS

When business logic allows picking one of several statuses or themes, the simple and reliable approach is to **keep CSS authored by developers**, while input only selects a key.

### 6.1. Fixed CSS

```css
.status-badge {
  display: inline-flex;
  padding: 0.25rem 0.5rem;
  border-radius: 0.25rem;
}

.status-success {
  color: #14532d;
  background-color: #dcfce7;
}

.status-warning {
  color: #92400e;
  background-color: #fef3c7;
}

.status-error {
  color: #991b1b;
  background-color: #fee2e2;
}
```

### 6.2. TypeScript Selecting a Class from an Allowlist

```ts
const CLASS_BY_STATUS = {
  success: "status-success",
  warning: "status-warning",
  error: "status-error",
} as const;

type StatusKey = keyof typeof CLASS_BY_STATUS;

export function setStatusAppearance(
  badge: HTMLElement,
  rawStatus: unknown,
): void {
  if (typeof rawStatus !== "string" ||
      !Object.hasOwn(CLASS_BY_STATUS, rawStatus)) {
    throw new Error("INVALID_STATUS");
  }

  badge.classList.remove(...Object.values(CLASS_BY_STATUS));
  badge.classList.add(
    CLASS_BY_STATUS[rawStatus as StatusKey],
  );
}
```

**Why does this reduce risk?**

1. The client only picks `success`, `warning`, or `error`, and cannot write CSS properties/values.
2. Class names and CSS rules are shipped with the application.
3. `Object.hasOwn` checks for an actual own key, preventing property names outside the registry from deciding the class.
4. The application does not call `cssText`, `replaceSync`, or concatenate CSS strings from raw input.
5. If theme switching is needed, a similar theme/template registry can be used along with permission checks on who may select the theme.

**Note:** Letting a user select a predefined CSS class must still adhere to business rules. For example, an arbitrary user must not be allowed to change a `payment-failed` label to `payment-success` just because both classes are in the allowlist. **Authorization and validating true state** are independent of CSS injection prevention.

## 7. Dynamic CSS Values: Checking Type, Value Range, and Unit

Some cases genuinely need dynamic values, such as progress percentages or chart dimensions. The solution is to accept a **bounded number** and append the code-controlled unit, rather than accepting an entire CSS declaration.

### 7.1. Progress Bar with a Schema-Validated Percentage

```ts
export function setProgressWidth(
  bar: HTMLElement,
  rawPercent: unknown,
): void {
  if (typeof rawPercent !== "number" ||
      !Number.isFinite(rawPercent) ||
      rawPercent < 0 ||
      rawPercent > 100) {
    throw new Error("INVALID_PERCENT");
  }

  // Fixed width property and % unit; input is strictly numeric.
  bar.style.width = `${rawPercent}%`;
}
```

Here `rawPercent` is checked for **number type**, finiteness, and the range `[0, 100]`. The `%` sign belongs to the code; the user cannot turn the value into `calc(...)`, `var(...)`, `url(...)`, or a new declaration.

### 7.2. Choosing a Color from an Intended Set

```ts
const COLOR_BY_TONE = {
  calm: "#1d4ed8",
  caution: "#b45309",
  critical: "#b91c1c",
} as const;

type Tone = keyof typeof COLOR_BY_TONE;

export function setLabelTone(
  label: HTMLElement,
  rawTone: unknown,
): void {
  if (typeof rawTone !== "string" ||
      !Object.hasOwn(COLOR_BY_TONE, rawTone)) {
    throw new Error("INVALID_TONE");
  }

  label.style.color = COLOR_BY_TONE[rawTone as Tone];
}
```

If the product genuinely lets users pick a custom color, define **a narrow format**, such as six-digit hex colors only:

```ts
export function setUserHexColor(
  label: HTMLElement,
  rawColor: unknown,
): void {
  if (typeof rawColor !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(rawColor)) {
    throw new Error("INVALID_COLOR");
  }

  label.style.color = rawColor;
}
```

Several notes:

- The regex above **is not a general-purpose CSS sanitizer**; it describes only one input type: `#RRGGBB`.
- Different properties have different grammars; do not reuse a color regex to validate URLs, font names, filters, selectors, or an entire `style`.
- Do not use `parseFloat` and accept any input, because it may parse only a leading numeric prefix and discard the rest; parse/validate the **entire value** per contract.
- Excessively large values, `NaN`, `Infinity`, or inappropriate negative numbers can cause layout/resource issues even without altering CSS grammar.
- CSS property setters parse values according to the specific property and generally **do not turn a `;` inside the value into a new declaration** like `cssText` does, yet they still do not replace semantics/URL/bounds checks.

## 8. CSSOM: Structured APIs Reduce Risk but Do Not Auto-Sanitize

The DOM provides APIs that help applications avoid concatenating CSS source:

```js
// Fixed property + value validated from an enum:
element.style.color = "#1d4ed8";

// Width value already checked as a finite number 0..100:
element.style.setProperty("width", "40%");
```

This is better than:

```js
// UNSAFE: raw input becomes a declaration list.
element.style.cssText = rawStyle;

// UNSAFE: raw input becomes an entire stylesheet rule.
sheet.insertRule(rawRule);
```

However, structural levels must be distinguished:

| Operation | What is fixed | What still needs validation |
| --- | --- | --- |
| `style.width = validatedNumber + "%"` | Property, unit | Type/range of the number |
| `style.color = allowedHex` | Property | Whether color matches the allowed format/set |
| `style.setProperty("color", value)` | Property name | Per-property value grammar; do not accept arbitrary `value` |
| `style.setProperty(rawProperty, value)` | Property name not fixed | Must allowlist property; better to use an explicit mapping |
| `style.backgroundImage = value` | Property name | URL and resource semantics; do not use arbitrary CSS text |
| `style.cssText = source` | Does not preserve declaration structure | Avoid if source is user-influenced |
| `CSSStyleSheet.replaceSync(source)` | Does not preserve stylesheet structure | Source must be trusted or built from AST/policy |

**CSSOM property assignment is safer regarding declaration boundaries**, but it does not ensure the value fits **the intended business purpose**. For instance, a URL passed to `backgroundImage` can still trigger out-of-policy requests even though it cannot inject another declaration.

## 9. URLs in CSS: Allowed Sources and Resource Policy

### 9.1. Why Does `url(...)` Warrant Attention?

A declaration like `background-image` can reference an image via URL. If the server only wants users to choose an icon from an internal asset set, there is no need to accept raw URLs or full `url(...)` syntax.

**Design to avoid:**

```js
// UNSAFE regarding resource origin control.
avatar.style.backgroundImage = "url(" + rawImageUrl + ")";
```

Here, input both decides the resource-loading URL and is concatenated into CSS source. Manual quoting approaches can also suffer from escaping mismatches between CSS, URLs, and HTML.

**Source-controlled design:**

```ts
const IMAGE_BY_KIND = {
  verified: 'url("/assets/badges/verified.svg")',
  guest: 'url("/assets/badges/guest.svg")',
  locked: 'url("/assets/badges/locked.svg")',
} as const;

type ImageKind = keyof typeof IMAGE_BY_KIND;

export function setBadgeImage(
  badge: HTMLElement,
  rawKind: unknown,
): void {
  if (typeof rawKind !== "string" ||
      !Object.hasOwn(IMAGE_BY_KIND, rawKind)) {
    throw new Error("INVALID_IMAGE_KIND");
  }

  badge.style.backgroundImage =
    IMAGE_BY_KIND[rawKind as ImageKind];
}
```

These `url(...)` strings are **all developer-authored**, never formed from user-supplied URLs. Asset files must reside in directories writable only by trusted deployment sources. If users can replace asset content, the policy must also account for file type, content type, and upload-time handling.

### 9.2. When External Image URLs Are Truly Needed

Applications should prefer an **`<img>` element** with `img.src` set to a validated URL rather than constructing a `background-image: url(...)` string. The browser still fetches the resource so an allowlist must be enforced, but the application avoids building **CSS string syntax**.

```ts
const IMAGE_ORIGINS = new Set([
  "https://images.example.org",
]);

export function approvedImageUrl(raw: unknown): string {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 2048) {
    throw new Error("INVALID_IMAGE_URL");
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error("INVALID_IMAGE_URL");
  }

  if (parsed.protocol !== "https:" ||
      !IMAGE_ORIGINS.has(parsed.origin) ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new Error("IMAGE_ORIGIN_NOT_ALLOWED");
  }
  return parsed.href;
}

export function showImage(
  img: HTMLImageElement,
  rawUrl: unknown,
): void {
  img.src = approvedImageUrl(rawUrl);
}
```

**Limitations of the example:** checking the initial origin does not control the resource's redirect chain, image content, metadata, or access permissions; an allowed domain might serve content uploaded by other users. For sensitive applications, consider a backend-controlled image proxy, content-type/size checks, and server-side network/redirect policies. When the backend fetches URLs itself, it also becomes an **SSRF** problem requiring prevention of unauthorized IP/network access—client-side checks do not replace server policy.

`img.src` is assigned as a URL property rather than a CSS string, yet **a property setter does not mean the URL is authorized**; a URL allowlist remains mandatory.

### 9.3. `@import`, `@font-face`, `cursor`, and External Sources

The set of properties/at-rules capable of loading resources is not limited to `background-image`. A CSS sanitizer or theme compiler must consider:

- `@import` bringing another stylesheet into the document.
- `@font-face src` loading fonts.
- `cursor: url(...)` referencing a cursor image.
- `list-style-image` and background images across various pseudo-elements.
- Other resource-loading mechanisms depending on engine/browser support.

**Do not assume all URLs above are governed by the same CSP directive.** `img-src`, `font-src`, `style-src`, and other source policies apply by resource type. Test on target browsers.

## 10. CSS Selector Injection and the Limits of `CSS.escape()`

A program can also be affected when data is concatenated into a **selector** rather than a declaration.

Example:

```js
// UNSAFE regarding selector reliability.
const selected = document.querySelector("#" + rawElementId);
```

If `rawElementId` is not a valid identifier or contains selector syntax, the query may select the wrong element or throw a `SyntaxError`. This is a **selector injection/selector manipulation** risk, not necessarily stylesheet injection.

In some cases, `CSS.escape()` helps escape **a value used in a CSS identifier position**:

```js
function findByIdAsSelector(rawId) {
  if (typeof rawId !== "string" ||
      rawId.length === 0 || rawId.length > 128) {
    throw new Error("INVALID_ID");
  }
  return document.querySelector("#" + CSS.escape(rawId));
}
```

However, for finding an element by ID, a **simpler API** is:

```js
const element = document.getElementById(validatedId);
```

`CSS.escape()` is **not** a CSS sanitizer for `style`, `url(...)`, property names, declarations, stylesheets, JavaScript, or HTML. Nor does it **check permissions**: a properly escaped ID can still point to an element that the user is not authorized to manipulate under application logic.

For attribute selectors, string values and identifiers have different syntax/escaping rules; do not take an identifier-escaping function and assume all selector positions are safe. If only a few targets are allowed, map from an enum to code-managed selectors or DOM references.

## 11. CSS Custom Properties Are Not Inherently a Safe Data Channel

CSS variables/custom properties are commonly written as:

```css
.card {
  color: var(--card-text);
}
```

A program may want to set `--card-text` based on a theme. However, **custom property values** can store CSS tokens that get substituted into whichever property consumes them. That does not turn arbitrary values into harmless literal strings.

**Recommended design:** both the property and value set are determined by the application.

```ts
const TEXT_BY_THEME = {
  light: "#1f2937",
  dark: "#f9fafb",
} as const;

type ThemeKey = keyof typeof TEXT_BY_THEME;

export function setThemeTextColor(
  root: HTMLElement,
  rawTheme: unknown,
): void {
  if (typeof rawTheme !== "string" ||
      !Object.hasOwn(TEXT_BY_THEME, rawTheme)) {
    throw new Error("INVALID_THEME");
  }

  root.style.setProperty(
    "--card-text",
    TEXT_BY_THEME[rawTheme as ThemeKey],
  );
}
```

**Design to avoid:**

```js
// Do not let users pick an arbitrary token stream.
root.style.setProperty("--card-text", rawCssValue);
```

Reasons:

- The value may be used across **different properties** as stylesheets evolve.
- A custom property used in `background-image: var(--image)` has different semantics from `color: var(--card-text)`.
- Theme changes can inadvertently move a value that was previously "just a color" into a position accepting a URL or a more powerful grammar.
- `@property` (syntax-registered custom properties) can help constrain certain CSS types, but should not be treated as an authorization mechanism or general URL allowlist, and browser support must be considered.

Therefore, **control both the value and every consumption site** of a custom property. If a CSS variable's usage changes during code review, re-examine the validation policy where that variable is set.

## 12. CSS-in-JS, Templates, and Framework Rendering

CSS-in-JS often allows writing styles as objects or template literals. Risks vary by **API and value type**.

### 12.1. Avoid Interpolating Raw CSS Source

```js
// Anti-pattern illustrating source concatenation; do not put in production.
const cssSource = `.panel { ${rawPanelStyles} }`;
```

Whether a CSS-in-JS library uses its own `insertRule` mechanism or creates a `<style>` element, if `rawPanelStyles` is user-controlled declarations/source, the same boundary has been broken.

Keep source fixed and only select product-supported states; or use style objects with **code-determined property keys** and **per-property validated values**.

### 12.2. React: Prefer Classes, Allow Only Narrow Style Values

```tsx
type BadgeProps = {
  kind: "success" | "warning" | "error";
  label: string;
};

const CLASS_BY_KIND = {
  success: "status-success",
  warning: "status-warning",
  error: "status-error",
} as const;

export function StatusBadge({ kind, label }: BadgeProps) {
  return (
    <span className={CLASS_BY_KIND[kind]}>
      {label}
    </span>
  );
}
```

In this example, JSX renders `label` as text (per standard React semantics) and `className` is chosen solely from a registry. **TypeScript types do not replace runtime validation** when `kind` comes from untrusted JSON; the API boundary must parse/validate `kind` before using the component.

With style objects, such as `style={{ width: validatedPercent + "%" }}`, the framework does not automatically verify business bounds or whether URLs are allowed. Do not pass an entire `style` object from a JSON request into a component and assume it is safe merely because React takes an object.

### 12.3. Server-Rendered HTML and the `style` Attribute

If the backend generates HTML:

```html
<!-- Risky if rawCssDeclaration is not constrained -->
<div style="RAW_CSS_DECLARATION">...</div>
```

This is an HTML attribute context **wrapping** a CSS declaration list. HTML attribute escaping prevents quotes in input from breaking out of the attribute, but after the HTML parser decodes it, the CSS parser still reads the value as styles.

Use fixed CSS class names in template-generated HTML, or pass validated scalars into context-appropriate style helpers. Do not concatenate raw CSS strings into template source.

## 13. When Users Are Allowed to Enter Custom HTML or CSS

A CMS, editor, landing-page builder, or theming system may intentionally support rich HTML/CSS. That involves **broader capabilities** than merely accepting a color or dimension.

### 13.1. Rich HTML: Strip or Restrict Styles

If the goal is just rich text, it is usually best to allow tags like `strong`, `em`, `p`, `ul`, `li` while **not opening arbitrary `style` attributes or `<style>` elements**. Use a parser-based HTML sanitizer with an explicit allowlist of tags, attributes, and URL schemes.

If styles are permitted, a **dedicated CSS parser/sanitizer** enforcing property/value/URL/at-rule/selector policies is required. Using an HTML sanitizer with a "allow style attribute" option without handling CSS grammar is insufficient.

### 13.2. Separate Theme Tokens from CSS Source

Instead of letting users submit:

```json
{
  "customCss": ".page { ... }"
}
```

Define theme data:

```json
{
  "theme": "dark",
  "density": "comfortable",
  "accent": "blue"
}
```

These fields are parsed via schema/enums and mapped to app-managed CSS classes/tokens. If custom colors are also needed, use a narrow format like six-digit hex or a normalized color picker; still enforce length and range limits.

### 13.3. If CSS Source Input Is Truly Enabled

When the product's actual goal is letting users write stylesheets:

1. **Define who may write, approve, and publish**: do not treat a database text field as a trusted source.
2. Assess the risk of CSS interfering with UI outside the author's region: global selectors, layout overlays, hiding, pseudo-elements.
3. Consider rendering in an **isolated origin and browsing context**, such as a sandboxed iframe with an appropriate policy, instead of applying all CSS to the main application.
4. Constrain selectors, at-rules, properties, values, URL-bearing constructs, stylesheet size, rule count, and complexity.
5. Do not use regexes to strip a few words like `url` or `expression` and assume the remaining CSS is safe: CSS grammar/escapes/comments have many edge cases.
6. Apply appropriate CSP/resource policies, network quotas, and monitoring; do not treat sandboxes or CSP as absolute guarantees.
7. Test across target browsers and whenever upgrading sanitizers, CSS engines, or frameworks.

User-authored CSS source is **a program describing the UI**, not ordinary plain text. Grant the least capability suited to the feature.

## 14. Defense in Depth: CSP, Resource Origins, and Authorization

**Content Security Policy (CSP)** can restrict the origins of stylesheets, images, fonts, and some ways inline styles are applied. An illustrative policy for an app using only same-origin resources might start with:

```http
Content-Security-Policy: default-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'
```

This is **not a copy-paste configuration for every app**. Applications using inline styles, CSS-in-JS, CDNs, or nonces/hashes may need different rules; directives such as `style-src-elem` and `style-src-attr` have support/browser semantics that must be verified. Do not add `'unsafe-inline'` as a "quick fix" without understanding its impact and alternatives.

### What Can and Cannot CSP Do?

| Mechanism | What it helps restrict | Limitations |
| --- | --- | --- |
| `style-src` / `style-src-elem` / `style-src-attr` | Stylesheet sources and some inline style application per browser | Does not verify business authorization of a valid style |
| `img-src` | Certain image requests, including images from CSS | Does not automatically control the semantics of all CSS properties |
| `font-src` | Font origins | Does not prevent UI changes from already-permitted CSS |
| `object-src 'none'` | Avoids certain unnecessary embedded content | Not a CSS sanitizer |
| `base-uri` | Reduces abuse of `<base>` in the document | Does not replace URL validation |
| Sandbox/iframe policy | Isolates certain user content | Depends on sandbox flags, origin, and permitted content |
| Authorization | Determines which user/tenant may pick themes or view data | Does not itself prevent raw CSS source from being parsed |

If an attacker can replace a **stylesheet hosted on an origin already permitted by CSP**, `style-src 'self'` will not save the application by itself. Origins, file write permissions, and stylesheet deployment pipelines still require control.

**Do not confuse CSP with preventing all CSS injection.** CSP is a supporting sink/browser restriction layer; the primary defense remains not generating CSS source from unintended input.

## 15. CSS Injection Test Matrix

Test in a development/QA environment using mock resources and target browsers. The inputs below are strictly for verifying parser boundaries and business policies, without running payloads against real data.

| Test case | Input/scenario | Expected result |
| --- | --- | --- |
| Select valid status | `success` | Mapped to correct class; no CSS text accepted from user |
| Invalid status name | `critical-admin` | Rejected by runtime validation |
| Prototype key | `__proto__` when selecting from registry | Rejected by `Object.hasOwn` |
| Valid hex color | `#1A2B3C` | Assigned to fixed `color` property |
| Color containing declaration | `red; visibility:hidden` | Rejected by narrow color regex |
| Progress value 50 | Number `50` | Sets `width: 50%` via code |
| Non-numeric progress | String `"50%"` instead of Number | Rejected by schema |
| Out-of-range progress | `-1` or `150` | Rejected by range validation |
| Non-finite number | `NaN` or `Infinity` | Rejected by `Number.isFinite` |
| Raw `cssText` from request | String containing multiple declarations | No endpoint uses it as CSS source |
| Style element from DB | User-edited CSS | Not automatically inserted into trusted page stylesheets |
| Dynamic `insertRule` | Selector and declaration from request | No raw rule used; selected from registry/bounded AST |
| ID with selector characters | ID containing dots, brackets, or spaces | `getElementById` or `CSS.escape` in proper identifier context |
| Misused `CSS.escape` | Calling `CSS.escape` on raw CSS declaration | Not treated as sanitizer; API rejects raw CSS |
| Valid internal image URL | `verified` selecting an icon | Uses only asset in registry |
| Out-of-policy image URL | URL with disallowed origin | Not assigned to `img.src` or CSS `url(...)` |
| URL with userinfo | URL containing username/password | Rejected by image origin policy |
| Redirecting URL | Allowlisted image link redirecting to another host | Recognize limits of initial-origin check; apply server policy if proxying |
| `@import` in user CSS | Source containing external stylesheet import | Does not pass through pipeline allowing raw CSS |
| User-edited `@font-face` | Source loading external font | Restricted by font/source policy and theme design |
| Custom property changing semantics | `--token` used in `background-image` | Re-review validation against consumer property |
| CSS-in-JS raw interpolation | JSON field containing declaration text | Not compiled into CSS source |
| HTML with `style` attribute | User rich text containing inline CSS | Sanitizer strips/restricts style per policy |
| HTML with `<style>` | User-authored HTML | Raw style not placed in main page |
| Another tenant's theme | Unauthorized user edits theme | Authorization denies before applying CSS |
| Oversized CSS | Many rules or long values | Size and resource limits enforced |
| UI-spoofing CSS overlay | Test CSS hiding/covering UI | Not accepted inside trusted UI region |
| CSP style source | Stylesheet outside `style-src` | Blocked per actual browser/policy |
| CSP image/font source | CSS referencing external host | Request restricted by source policy when applied |
| Second-order data | CSS-like text stored in DB | Treated strictly as text or re-validated on retrieval |
| Unicode/CSS escapes | Values with various escape forms | Parser/sanitizer enforces policy, not just string blacklists |
| Browser/framework upgrade | Renderer/sanitizer version change | Regression-test sinks/URLs/resource semantics |

### 15.1. Unit Tests for Bounded Data Functions

Example using Vitest for the two TypeScript functions in section 7; in a real project, import the functions from their respective modules.

```ts
import { describe, expect, it } from "vitest";

describe("bounded CSS values", () => {
  it("allows valid width", () => {
    const bar = document.createElement("div");
    setProgressWidth(bar, 40);
    expect(bar.style.width).toBe("40%");
  });

  it("rejects declaration text instead of number", () => {
    const bar = document.createElement("div");
    expect(() => setProgressWidth(
      bar,
      "40; visibility: hidden"
    )).toThrow("INVALID_PERCENT");
  });

  it("disallows entering CSS source instead of a color", () => {
    const label = document.createElement("span");
    expect(() => setUserHexColor(
      label,
      "red; visibility: hidden"
    )).toThrow("INVALID_COLOR");
  });
});
```

These tests prove the **contract on two helpers**, not that the entire application is free of CSS injection. You still must locate other places that might call `cssText`, stylesheet compilation, CSS-in-JS interpolation, or allow users to choose source URLs.

### 15.2. Browser Integration Tests

With Playwright or a similar tool, you can verify:

1. Before and after changing a theme, computed styles change only for permitted properties.
2. Critical warning elements and transaction labels cannot be hidden by theme inputs.
3. No requests are made to out-of-policy origins when rendering theme images, fonts, and stylesheets.
4. No unexpected stylesheet rules or style attributes are created from stored data.
5. CSP actually blocks disallowed resource loads on target browsers.
6. Any rich text is processed by the sanitizer before rendering, including CSS custom properties and URL-bearing values.
7. Another tenant's theme/assets cannot be selected via arbitrary IDs or paths.

A plain HTML snapshot may fail to detect a style that obscured the UI or an out-of-policy image request. Inspect **computed styles, DOM tree, network requests, and user-visible behavior** against the security objectives.

## 16. Common Misconceptions

- **"CSS doesn't execute JavaScript, so CSS injection is harmless."** UI manipulation, resource loading, and privacy risks remain significant.
- **"Every CSS injection is remote code execution."** Incorrect; consequences depend on the sink and browser capabilities.
- **"Proper HTML escaping makes CSS safe too."** HTML parsers and CSS parsers have different grammars.
- **"`textContent` is always safe."** On regular elements, it sets text; on `<style>`, that text can still be **CSS source** parsed by the browser.
- **"Using `style.setProperty` is enough to trust any value."** Property setters do not replace semantic, URL, or authorization validation.
- **"`CSS.escape()` is a CSS sanitizer."** It is meant for CSS identifiers in certain selector contexts, not for filtering an entire stylesheet.
- **"A regex blocking `;`, `{`, `}` prevents all CSS injection."** Easily misses grammar/escape cases and does not address URL or permission logic.
- **"`backgroundImage` is purely visual, no networking."** `url(...)` can trigger resource requests.
- **"Enabling `style-src 'self'` makes every CSS file trustworthy."** If a same-origin asset can be modified by an attacker, CSP will not block that asset.
- **"Having `img-src` prevents UI alteration."** Permitted rules can still hide or cover UI elements.
- **"Values in CSS variables are just text."** Custom properties can be used as CSS tokens in another property.
- **"CSS-in-JS automatically protects all interpolations."** Depends on the library, how source is constructed, and what data is passed in.
- **"Theme values are stored in the DB so they are trusted."** You must check who had write access and which sink renders them.
- **"Sanitizing HTML automatically sanitizes CSS too."** True only when the policy/sanitizer explicitly handles `style` attributes, CSS properties/values, and URLs.
- **"We only need to test that the color is right."** You need to test computed styles, layout, external requests, and per-tenant permissions.

## 17. Code Review Checklist: CSS Injection

1. Does data from requests, databases, CMS, theme configs, APIs, or LLMs flow into `cssText`, `<style>`, `insertRule`, `replaceSync`, or CSS-in-JS interpolation?
2. Can the business logic use an **enum/class/registry** instead of allowing raw CSS declarations or stylesheets?
3. Are CSS property names fixed in server/client code, rather than chosen by an untrusted string?
4. For dynamic values, are type, length/range, unit, and narrow grammar validated **per property**?
5. Do we avoid using a generic regex `sanitizeCss(String)` across selectors, values, URLs, and full stylesheets?
6. If `CSS.escape()` is used, is input guaranteed to be in a proper **identifier context**, and not treated as blocking other CSS code?
7. Are CSS custom properties checked against **every current and planned consumption site**?
8. Do `background-image`, `@import`, `@font-face`, `cursor`, and other resource URLs have source allowlists tailored to each sink?
9. If external URLs are loaded, are scheme/origin parsed and validated, and are redirects, file content, referrer, and privacy assessed per the threat model?
10. Are static asset directories and stylesheets protected against untrusted uploads/overwrites?
11. If the app permits rich HTML/CSS, are there a dedicated parser/sanitizer, property/value/at-rule/URL allowlists, and complexity limits?
12. Is user-supplied CSS prevented from affecting the whole application, with iframe/sandbox/origin isolation considered where needed?
13. Is CSP (`style-src`, `style-src-elem`, `style-src-attr`, `img-src`, `font-src`) configured and tested on real browsers?
14. Which user/tenant is allowed to pick which theme/asset, and is that permission verified before applying styles?
15. Do tests cover declaration injection, URL loading, selector injection, CSS variables, DOM/computed styles, second-order data, external resources, and permissions?
16. Are rule counts, CSS size, theme depth, output, and resources bounded to mitigate resource exhaustion?

**Core principle:** **CSS source and CSS values can trigger behavior, not merely decorative text**. Never concatenate untrusted input into stylesheets, `cssText`, or CSS-in-JS source. Prefer application-controlled classes/enums, accept only strictly schema-validated values per property, govern resource URLs, and apply CSP/sanitization/isolation as needed. The goal is to protect **UI integrity, access permissions, and loaded resources** alongside preventing other classes of injection.
