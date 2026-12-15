# Style Attribute: Protecting Data Boundaries When Generating Inline CSS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what the `style` attribute is, why browsers interpret it as a **CSS declaration list** rather than display text, and why untrusted data must not control arbitrary CSS.
2. Distinguish three boundaries: **HTML attribute parsing**, **CSS declaration/property/value parsing**, and **URL/resource loading** inside certain CSS values.
3. Identify flaws from concatenating `userInput` into `style="..."`, calling `setAttribute("style", raw)`, assigning `element.style.cssText = raw`, or letting clients submit arbitrary style objects.
4. Design customizable UIs using **classes/variants/enums**, or **fixed properties + type- and range-checked values** instead of raw CSS strings.
5. Apply appropriate policies for colors, widths, percentages, opacity, background URLs, custom properties, `z-index`, `position`, and UI-altering properties.
6. Understand the limits of HTML escaping, CSS escaping, sanitizers, framework style bindings, CSP, and URL rules; avoid treating a single generic escape function as the answer.
7. Test **computed styles, DOM structure, network requests, and business permissions**, rather than merely checking whether a string contains `<script>`.

This lesson belongs to the **CSS and URLs** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module focuses on injection where untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defense. The direct topic here is the **Style attribute**: keeping control of CSS structure on the application side and placing only validated data into specific value positions.

## 1. What Is the Style Attribute?

In HTML, `style` is an attribute whose CSS content applies to an element:

~~~html
<span style="color: #176b87; font-weight: 600">
  Processing
</span>
~~~

The browser does not treat the `style` value as visible text content. It hands the content to the CSS parser, receives **declarations** such as `color` and `font-weight`, and feeds them into the cascade to compute final styles.

A declaration typically has the form:

~~~css
property-name: value;
~~~

Within that CSS string, `:`, `;`, parentheses, quotes, comments, and other tokens carry grammatical meaning. Therefore, one cannot assume arbitrary user-supplied characters inside `style` remain mere **data values**.

### Permitted Boundary

Suppose an API lets a user pick a badge color. The client is allowed to choose:

~~~json
{
  "badgeColor": "ocean"
}
~~~

The application maps `ocean` to an approved class or color. The client must **not** send:

~~~json
{
  "style": "color: red; position: fixed; inset: 0; z-index: 999999"
}
~~~

The second string can instruct the browser to apply multiple declarations and alter layout/UI beyond color selection. The exact impact depends on page structure and other CSS, and does not automatically equal JavaScript execution; nevertheless, it exceeds the styling capability the product intended to grant.

## 2. Three Parsers Inside a Single Style Value

~~~mermaid
flowchart TD
    A["HTTP input / JSON / database / third party"] --> B["Parse, schema validation, authorization"]
    B --> C{"Where does the app assign the data?"}
    C -->|HTML string| D["HTML attribute parser"]
    C -->|DOM style APIs| E["CSS property/value parser"]
    D --> E
    E --> F{"Does the CSS property contain a URL or resource?"}
    F -->|Yes| G["URL parser + resource loading / network policy"]
    F -->|No| H["Computed style / layout / paint"]
    G --> H
    H --> I["Rendered UI, potentially affecting perception/behavior"]
~~~

| Boundary | What can data become? | Primary control |
|---|---|---|
| HTML attribute | Quotes break out of the attribute; tag structure changes | Do not concatenate HTML from data; DOM APIs or context-appropriate template escaping |
| CSS declaration list | One value turns into multiple property declarations | Do not accept raw `style`; fix properties |
| CSS property value | Values have specific syntax: dimension, color, function, keyword | Per-property schema, enum, number/range, unit |
| CSS URL/resource | `url(...)` or resource-loading features | Permitted image/resource origins only, URL policy, CSP |
| Layout/UI | Covering buttons, overlays, hiding content, spoofing notices | Property allowlist and UX design; permission checks |

**Key point:** Proper HTML-escaping can protect the **HTML attribute structure**, yet it does not restrict which CSS declarations the browser will parse inside the style value. CSS escaping likewise does not solve authorization or URL policy.

## 3. Common Mistake: Interpolating Data into the Style Attribute

An application uses a server-side HTML template to render a status badge:

~~~javascript
// WRONG: color can be an entire CSS declaration suffix.
function buildBadgeHtml(color, title) {
  return '<span style="color: ' + color + '">' +
    title + '</span>';
}
~~~

If `color` is not strictly a validated color code, the sender can inject unintended declarations. At the same time, `title` is concatenated into HTML text without encoding, creating a **separate HTML injection sink**.

Thus, the bug has **two layers**:

1. `color` can control CSS syntax or behavior.
2. `title` can control HTML markup if unencoded.

Fix using DOM APIs:

~~~javascript
const SAFE_COLORS = new Map([
  ["ocean", "#176b87"],
  ["forest", "#1b6f3a"],
  ["slate", "#465569"]
]);

function createBadge(colorKey, rawTitle) {
  if (typeof colorKey !== "string" ||
      !SAFE_COLORS.has(colorKey)) {
    throw new Error("Unsupported badge color");
  }
  if (typeof rawTitle !== "string" ||
      rawTitle.length > 200) {
    throw new Error("Invalid title");
  }

  const span = document.createElement("span");
  span.className = "status-badge";
  span.style.color = SAFE_COLORS.get(colorKey);
  span.textContent = rawTitle;
  return span;
}
~~~

This solution preserves:

- **Tag name** and the `color` property name are determined by code.
- **Color** is chosen from an exact allowlist.
- **Title** lives in a text node and is not parsed as HTML.
- There is no place for the client to insert additional property names such as `position`, `display`, or `background-image`.

If there are only a few color options, using **CSS classes** instead of inline styles is even easier to govern.

## 4. Preferred Approach: Classes or Variants Instead of CSS Strings

~~~css
.status-badge {
  display: inline-flex;
  align-items: center;
  padding: 0.25rem 0.5rem;
  border-radius: 0.375rem;
  font-weight: 600;
}

.status-badge--ocean  { color: #176b87; }
.status-badge--forest { color: #1b6f3a; }
.status-badge--slate  { color: #465569; }
~~~

~~~javascript
const BADGE_VARIANTS = Object.freeze({
  ocean: "status-badge--ocean",
  forest: "status-badge--forest",
  slate: "status-badge--slate"
});

function applyBadgeVariant(element, rawVariant) {
  if (
    typeof rawVariant !== "string" ||
    !Object.prototype.hasOwnProperty.call(
      BADGE_VARIANTS, rawVariant
    )
  ) {
    throw new Error("Unsupported variant");
  }

  element.className =
    "status-badge " + BADGE_VARIANTS[rawVariant];
}
~~~

**Advantages of class mapping:**

- The API accepts only a stable **business key**, not CSS.
- Styles are reviewed in stylesheets and applied consistently.
- Inline styles are unnecessary, aligning easily with CSP policies that disallow inline styles.
- Contrast, dark mode, responsive layout, and accessibility are straightforward to verify.
- Adding a new class is a reviewable code change, not an open-ended CSS capability.

### Is `className` Always Safe?

`element.className = rawString` does not compile the string into HTML or JavaScript, yet it can still apply preexisting classes with unintended effects, such as hiding content or changing themes. Therefore, if the client is only authorized to choose among three variants, exact mapping is still mandatory. Safety from HTML parsing does not imply authorization to select arbitrary classes.

## 5. When Dynamic Values Are Needed: Fixed Property + Type/Range

A progress bar may need a width driven by a percentage from the server:

~~~javascript
function setProgress(progressElement, rawPercent) {
  if (
    typeof rawPercent !== "number" ||
    !Number.isFinite(rawPercent) ||
    rawPercent < 0 ||
    rawPercent > 100
  ) {
    throw new RangeError("Invalid progress percentage");
  }

  progressElement.style.width = rawPercent + "%";
  progressElement.setAttribute(
    "aria-valuenow",
    String(rawPercent)
  );
}
~~~

Key details:

1. The **property name** `width` is constant in code.
2. Input must be a **finite number**, not a string like `"20%; position: fixed"`.
3. The range `0...100` is checked before converting to a string.
4. The `%` character is appended by the application; the client cannot choose an arbitrary unit.
5. `aria-valuenow` is set on a fixed attribute name for accessibility; `progressElement` needs appropriate role/semantics.

This is the difference between a **typed valid value** and **raw CSS tokens**. The browser CSS parser may still reject some malformed values, but business policy must **reject at the validation layer**, never relying on the CSS parser to silently drop strange declarations.

### Do Not Turn Numbers into Strings Too Early

~~~javascript
// Discouraged: accepting arbitrary "30px", "30%", "calc(...)" from the client.
bar.style.width = req.body.width;
~~~

If the feature only allows progress percentages, accept a number and append `%` in code. If it supports two specific units, define a separate **unit enum** and corresponding ranges; never pass raw unit strings straight into CSS.

## 6. Distinguishing `style`, `setAttribute`, and `cssText`

The following APIs do not carry the same scope of control:

~~~javascript
const el = document.getElementById("preview");

// Dangerous if rawCss is controlled by the client:
el.setAttribute("style", rawCss);
el.style.cssText = rawCss;

// More structured: fixed property name.
el.style.color = checkedColor;
el.style.setProperty("color", checkedColor);
~~~

| API | Function | Risk level if accepting raw input |
|---|---|---|
| `setAttribute("style", raw)` | Sets the entire CSS style attribute content | Client can choose the declaration list |
| `style.cssText = raw` | Re-parses the entire declaration list | Same multi-declaration risk |
| `style.color = raw` | Sets the value of the `color` property | Not easily "escaped" into a second property, yet raw value still needs validation |
| `style.setProperty("color", raw)` | Sets the value of a specific property | Separates property name and value; still needs a value allowlist |
| `style.setProperty(rawName, rawValue)` | Client can choose property name | Inappropriate without an exact property allowlist |
| `classList.add(serverMappedClass)` | Selects a code-approved CSS class | Usually best for a finite set of variants |

Invalid values may be ignored by CSSOM or cause a declaration not to apply, but **do not treat parser rejection behavior as complete input validation**. Even valid values can cause unwanted effects if their semantics are overly broad (e.g., hidden, overlay, external URL).

### False Assumption: "Assigning `style.color` Prevents All CSS Injection"

Assigning a value to a fixed property prevents injecting **new property names via semicolons** as happens when concatenating CSS declaration strings. However, if a raw value contains functions, CSS variables, or browser-accepted values, it can still cause impact within **the scope of that property**. Especially with `backgroundImage`, `cursor`, `content`, or URL-bearing properties, URL/resource semantics must be validated.

## 7. HTML Escaping Does Not Protect CSS Semantics

Suppose the backend has an encoder for HTML attributes:

~~~html
<div style="color: SERVER_ENCODED_VALUE">Content</div>
~~~

Proper attribute encoding stops data from breaking out of quotes or creating new HTML attributes. Even so, the CSS parser **still receives the declaration content** after the HTML parser decodes the attribute.

For example, `red; position: fixed; inset: 0` does not need to break HTML quotes to have CSS meaning when appended after `color:`; the `;` character inherently separates declarations in CSS.

Therefore:

- **HTML attribute encoding** protects the HTML attribute structure.
- **CSS value validation** protects property syntax/semantics and permitted values.
- **URL policy** protects resource-loading destinations if a CSS property accepts URLs.
- **Authorization/UX policy** governs who is allowed to change which UI appearance.

Do not use an HTML escape function in place of a **CSS allowlist**.

## 8. CSS Escaping Is Not a Universal "Style Sanitizer"

Many developers encounter `CSS.escape()` and try to use it everywhere CSS appears. In reality, `CSS.escape` is designed to escape **CSS identifiers**, useful when building selectors from an ID or class name:

~~~javascript
const inputId = "invoice:2026";
const selector = "#" + CSS.escape(inputId);
const element = document.querySelector(selector);
~~~

It is **not** intended to verify that a CSS color, length, URL, or declaration list is safe. `CSS.escape("red; position: fixed")` is not equivalent to a "colors-only" policy.

Distinguish:

| Goal | Mechanism |
|---|---|
| Build a CSS selector from a checked ID | `CSS.escape` for identifiers, or an API that does not use selector strings |
| Choose a theme color | Exact enum/class mapping or color schema |
| Set progress width | Number + range + fixed unit |
| Set a link URL | `URL` constructor + scheme/destination allowlist |
| Set a background image from a resource | Permission-checked resource ID + approved URL, or class mapping |
| Allow users to input raw rich CSS | High-risk feature; avoid or isolate with a dedicated parser/policy |

**There is no single universal escape function** that works safely for HTML, JavaScript, CSS declarations, CSS strings, URLs, and SQL at the same time.

## 9. Risk Classification of CSS Properties

| Group | Examples | Considerations |
|---|---|---|
| Display colors | `color`, `background-color` | Choose from palette, contrast, disallow raw declarations |
| Dimensions | `width`, `height`, `font-size` | Number/range/unit, avoid breaking layout |
| Visibility | `display`, `visibility`, `opacity` | Can hide/show content and deceive viewers |
| Positioning/layering | `position`, `inset`, `z-index`, `transform` | UI redressing, obscuring controls, misleading interactions |
| Interaction | `pointer-events`, `cursor`, `user-select` | Alters click behavior/UI perception |
| Resources | `background-image`, `list-style-image`, `cursor` | Can contain `url(...)` and load resources |
| Content and custom props | `content`, `--theme-*` | Tokens may be consumed in a different context |
| CSS animations | `animation`, `transition` | Impacts UX, performance, accessibility |

This is not a blanket blocklist of properties. The same property may be legitimate in an internal theme editor while inappropriate in a comment badge. **Policy must be based on authorized functionality**, not merely a list of dangerous characters.

## 10. CSS URLs: A Value That Can Trigger Network Requests

Some CSS properties can contain the `url(...)` function, for example:

~~~css
.banner {
  background-image: url("/static/banner.svg");
}
~~~

Here, the browser may fetch an image or resource over the network when rendering conditions apply. If users are granted arbitrary control over `background-image`, they can cause the UI to reference resources outside the application's allowed list.

Risks to distinguish:

- **Unintended resource loading:** the page sends a network request to a data-determined host; whether a request actually occurs depends on CSP, browser, mixed-content rules, URL policy, and resource type.
- **Tracking/metadata:** a request to an external host can expose the client's IP, network details, or referrer depending on configuration; do not assume the browser sends app cookies to every host.
- **Visual/UI spoofing:** an image or asset can make the UI look like system content, creating deceptive buttons or backdrops.
- **Special content loading hazards:** protocols, `data:`, SVGs, redirects, and resource types must be evaluated for the exact browser/sink; do not conclude every CSS URL executes JavaScript.

### Do Not Let Users Submit Raw `url(...)`

~~~javascript
// DESIGN FLAW if imageCss is client-supplied.
preview.style.backgroundImage = imageCss;
~~~

The preferred solution is accepting a **resource ID**:

~~~json
{
  "backgroundId": "pattern-ocean"
}
~~~

and having the server/client use an approved mapping:

~~~javascript
const APPROVED_BACKGROUNDS = Object.freeze({
  "pattern-ocean": "bg-ocean",
  "pattern-slate": "bg-slate",
  "plain": "bg-plain"
});

function setBackgroundVariant(element, rawId) {
  if (
    typeof rawId !== "string" ||
    !Object.prototype.hasOwnProperty.call(
      APPROVED_BACKGROUNDS, rawId
    )
  ) {
    throw new Error("Unsupported background");
  }

  element.classList.remove("bg-ocean", "bg-slate", "bg-plain");
  element.classList.add(APPROVED_BACKGROUNDS[rawId]);
}
~~~

~~~css
.bg-ocean { background-image: url("/assets/ocean.png"); }
.bg-slate { background-image: url("/assets/slate.png"); }
.bg-plain { background-image: none; }
~~~

The client only picks a variant. URLs and CSS declarations reside in application stylesheets.

### If Business Logic Genuinely Permits Custom URLs

For example, users can upload a profile background image:

1. The backend receives the upload, validates format/size, checks permissions, and issues an **asset ID**.
2. The application associates the asset ID with a backend-managed internal URL, rather than storing a raw CSS string.
3. The resource is served under content-type, origin, and access-control policies.
4. The frontend selects `assetId`, and the backend returns the appropriate URL; host/protocol policies can be checked additionally.
5. Depending on resource type, prefer `<img>` with a validated `src` instead of constructing `background-image: url(...)` from strings.

If building a CSS URL literal is unavoidable, use **syntactically valid CSS string/URL serialization via supported APIs**, while validating scheme, host, redirects, and resource. Do not let clients pass raw `url(...)` or assume `encodeURIComponent` protects multi-context CSS declarations.

## 11. Do Not Confuse CSS URLs with JavaScript URLs

Historically, certain legacy browsers supported dangerous CSS features like `expression(...)` (CSS expressions in older Internet Explorer). Modern browsers share no general mechanism for executing JavaScript through normal CSS.

Consequently, a more accurate description of modern CSS injection is **altering UI, affecting interaction, loading resources, violating policy, or assisting other attack chains**, rather than claiming arbitrary CSS equals JavaScript execution.

However, two other boundaries can still produce genuine XSS:

- If data is injected into `style="..."` via an **HTML string** and can break out of quotes/attributes, it can affect markup/attributes outside `style`, including dangerous HTML sinks.
- If CSS data is later passed into **`innerHTML`, `<script>`, a template engine, or a framework escape bypass**, that introduces a new parser with different execution capabilities.

Do not test CSS safety simply by asking "does `javascript:` run in `background-image`?". A browser that does not run JavaScript from CSS URLs can still allow an **unapproved resource URL** or a style declaration causing UI redressing.

## 12. CSS Custom Properties: Data Slots Whose Meaning Can Change at the Consumption Site

Custom properties like `--theme-color` are defined with syntax:

~~~css
.card {
  --theme-color: #176b87;
  color: var(--theme-color);
}
~~~

Note: CSS custom properties can hold **token sequences** far broader than a valid CSS color. If you write:

~~~javascript
// BE CAREFUL if rawValue comes from the client.
card.style.setProperty("--theme-color", rawValue);
~~~

the `--` prefix on the property name does not create a sandbox by itself. The value may be consumed in multiple places:

~~~css
.card {
  color: var(--theme-color);
  border-color: var(--theme-color);
}
~~~

In the case above, a value invalid as a color may render the declaration invalid. Yet if the same custom property is used in a **URL, image, content, transform, or layout context** defined elsewhere in CSS, capabilities and impact change.

### Protect Both Declaration and Consumption Sites

| Location | Question |
|---|---|
| `setProperty("--theme-color", value)` | Is the value genuinely checked as an allowed valid color? |
| `color: var(--theme-color)` | Into which semantic property is the CSS variable inserted? |
| `background-image: var(--theme-banner)` | Could it become an off-list image URL? |
| `content: var(--label-token)` | Does it change UI or displayed text unexpectedly? |
| `transform: var(--motion)` | Does it break layout or accessibility? |

Safer pattern:

~~~javascript
const COLORS = new Set(["#176b87", "#1b6f3a", "#465569"]);

function setApprovedCssVariable(element, rawColor) {
  if (
    typeof rawColor !== "string" ||
    !COLORS.has(rawColor)
  ) {
    throw new Error("Unsupported theme color");
  }
  element.style.setProperty("--theme-color", rawColor);
}
~~~

Inspect **every consumption site of a custom property** in CSS. A variable approved for `color` should not be reused in `background-image` or another property with different semantics without redesigning the policy.

## 13. CSS Causes More Than XSS: UI Redressing and Interface Control

User-controlled content permitted to render inside an account page can have serious impact if raw `style` is applied:

~~~css
position: fixed;
inset: 0;
z-index: 999999;
opacity: 1;
pointer-events: auto;
~~~

These declarations (when applied in a suitable layout) can cause an element to overlay other UI. Impacts can include:

1. Covering real warnings, permission prompts, or status indicators.
2. Creating an overlay resembling a system modal/notice, tricking users into wrong actions.
3. Hiding or altering clickability of controls.
4. Making content appear to originate from a more trusted source.
5. Degrading accessibility or making the page difficult to use.

**This is a UI redressing/HTML-CSS injection impact**, not necessarily JavaScript execution. Do not lump every CSS issue under "XSS" and only test payloads containing `<script>`.

### Permission to Change Theme Is Not Permission to Edit All Styles

If a product offers a "choose badge color" feature, users may only change the palette. They have no business selecting `position`, `display`, `z-index`, `pointer-events`, or `content`. Even when a property is valid CSS, it can still **violate the business contract**.

Design principle: **the narrower the UI permission, the narrower the CSS surface should be**. Enum/class mapping is an ideal fit.

## 14. Color Validation: Regex Helps, but Is Not a Complete Policy

A product might let users pick a six-digit hexadecimal color rather than only a few presets:

~~~json
{
  "accentColor": "#176b87"
}
~~~

If the feature genuinely permits **any 6-digit HEX color**, type and exact format can be checked:

~~~javascript
const HEX_6 = /^#[0-9a-fA-F]{6}$/;

function parseHexColor(raw) {
  if (typeof raw !== "string" || !HEX_6.test(raw)) {
    throw new TypeError("Expected #RRGGBB color");
  }
  return raw.toLowerCase();
}

function applyAccent(element, rawColor) {
  element.style.backgroundColor = parseHexColor(rawColor);
}
~~~

The example permits only `#RRGGBB`; it does not implicitly accept `rgb()`, `hsl()`, `color-mix()`, `var()`, `currentColor`, or `url(...)`, because they are outside the contract.

### Why Is Regex Acceptable Here?

This regex **does not attempt to parse the entire CSS language**. It validates a **tiny, deterministic subformat**: `#` followed by exactly six hex characters. This is schema validation with concrete semantics.

Even so, a valid color does not automatically guarantee a safe experience: checking **contrast**, readability, disabled/warning states, and accessibility requirements may still be needed. A near-white color on a white background can make text unreadable even without injection.

### Alpha Support

If the business requires alpha, explicitly define `#RRGGBBAA` or a finite numeric `opacity` in the range `0..1`. Do not accept an arbitrary CSS string like `"transparent; ..."` when only alpha needs adjustment.

## 15. Validating Dimensions, Ranges, and Units

An application allows adjusting card width:

~~~javascript
function setCardWidth(element, input) {
  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input) ||
    typeof input.amount !== "number" ||
    !Number.isFinite(input.amount) ||
    !["px", "%"].includes(input.unit)
  ) {
    throw new TypeError("Invalid width");
  }

  if (input.unit === "px") {
    if (input.amount < 160 || input.amount > 600) {
      throw new RangeError("Width px outside policy");
    }
  } else if (input.amount < 20 || input.amount > 100) {
    throw new RangeError("Width percent outside policy");
  }

  element.style.width = input.amount + input.unit;
}
~~~

Points to verify:

- **`Number.isFinite`** rejects `NaN` and `Infinity`; do not silently coerce strings to numbers.
- Units are picked from a **constant array** rather than letting users append `"vh; ..."`.
- Valid ranges differ between `px` and `%`.
- If decimals are allowed, define precision and minimum-value policies.
- An in-range dimension can still hurt layout; consider responsive rules or CSS classes.

### Do Not Accept Arbitrary `calc()`

`calc()` is a valid CSS feature, yet if the requirement is just a progress percentage, accepting a `calc(...)` string from the client is an **unnecessary language expansion**. If business logic requires formulas, model them as typed data or approved options instead of treating raw CSS functions as numbers.

## 16. CSS Priority and `!important`

CSS has cascade and priority rules. If an API accepts raw declarations, clients can add `!important` (where accepted by the parser) and affect other styles depending on cascade/layers/sources.

In CSSOM, `setProperty` accepts a third parameter representing priority:

~~~javascript
const box = document.createElement("div");

// Priority is decided by the application.
box.style.setProperty("color", "#176b87", "");

// Certain internal cases may use "important" priority,
// but do not let users choose this part.
box.style.setProperty("font-weight", "600", "important");
~~~

The `priority` parameter should only be chosen in code, never submitted raw by the client. Furthermore, `style.setProperty` requires a **fixed property name** if the feature does not allow selecting properties; validated values must still follow range/enum rules.

In theming systems, prefer declaring priorities in reviewed stylesheets and letting the CSS cascade handle precedence, instead of creating an API that accepts `!important` or lets users arbitrarily reorder precedence.

## 17. Style Attribute in Server-Rendered HTML

Many applications render pages on the server via templates:

~~~html
<span style="color: UNTRUSTED_COLOR">...</span>
~~~

Even when the template engine automatically escapes attributes for the HTML context, `UNTRUSTED_COLOR` itself still needs **CSS value validation**. In addition, tag names, attribute names, and URLs must be constrained by trusted templates.

### Preferred Approach: Server Returns Only a Variant

Server builds the view model:

~~~json
{
  "label": "Processing",
  "variant": "ocean"
}
~~~

The template selects a class from a registry:

~~~text
variant=ocean  -> status-badge--ocean
variant=forest -> status-badge--forest
variant=slate  -> status-badge--slate
~~~

Class names and style definitions are owned by the application. `label` is HTML text-escaped by the template framework or rendered as a text node on the frontend. Do not expose APIs accepting `htmlStyle`, `cssText`, or `customDeclaration` merely because a template engine supports raw output.

### If Rendering a `style` Attribute Is Required

1. Parse/validate into a concrete type on the server before rendering.
2. Construct only fixed property names from code.
3. Serialize values with **proper CSS syntax** controlled by the application.
4. Let the template engine perform **HTML attribute escaping** on the final string for the HTML context.
5. Never insert data into unquoted attributes, and never enable raw/unescaped output.
6. Test against a real HTML parser and inspect `element.style` after the browser reads it.

No single "escape one layer" suffices when strings traverse **multiple nested languages**.

## 18. Concatenating Style Strings from Stored Data: Second-Order Injection

A service may store UI preferences in a database:

~~~json
{
  "widgetId": "sales-overview",
  "theme": "forest",
  "widthPercent": 65
}
~~~

It is unsafe if an older version stored a `rawStyle` field and the new dashboard executes:

~~~javascript
// WRONG: database data is still untrusted.
widget.setAttribute("style", savedWidget.rawStyle);
~~~

This can be a **second-order style injection** bug: data was created earlier, possibly by another user, and later becomes CSS source when the UI renders.

Proper approach:

- Store **typed fields**: `theme`, `widthPercent`, `fontScale` per schema.
- When reading back, **revalidate**, because legacy data, imports, or edits from other systems might not comply with the current schema.
- Map `theme` to a class; map width to a fixed property with number/range checks.
- Do not fall back to `cssText = rawStyle` when an alias is unrecognized.
- Reject or migrate legacy configurations in a controlled manner.
- Check widget edit permissions and dashboard/tenant view permissions independently of CSS policy.

Writing data with an SQL prepared statement does not make it safe CSS. Prepared statements only protect SQL syntax at write/read time.

## 19. Framework Style Bindings: Helping Separate Structure, Not Granting Permissions

Frontend frameworks commonly offer APIs for inline styles. The upside is that **property names and values can be represented separately**, rather than concatenated into an HTML attribute string. Yet applications must still control **which properties the client is allowed to pick**.

### React: Style Object with Fixed Properties

~~~jsx
const ACCENT_COLORS = {
  ocean: "#176b87",
  forest: "#1b6f3a",
  slate: "#465569"
};

function Badge({ label, variant }) {
  if (!Object.prototype.hasOwnProperty.call(
    ACCENT_COLORS, variant
  )) {
    return null;
  }

  return (
    <span
      className="status-badge"
      style={{ color: ACCENT_COLORS[variant] }}
    >
      {label}
    </span>
  );
}
~~~

`style={{ color: ... }}` represents the `color` property separately, not a raw CSS declaration string. React interpolation in text position also renders `label` as data.

Do not turn a client-supplied object into the entire style prop:

~~~jsx
// POLICY FLAW if user-supplied reqStyle can contain any CSS property.
<div style={reqStyle}>Content</div>
~~~

React does not treat a `style` object as arbitrary eval'd JavaScript, yet letting users set any property still exposes an overly broad **CSS capability**. Properties like `position`, `display`, or `backgroundImage` can exceed feature boundaries.

### Vue: `:style` and Class Bindings

~~~html
<!-- Only app-defined properties -->
<div :style="{ color: approvedColor, width: widthPercent + '%' }">
  {{ label }}
</div>
~~~

`approvedColor` and `widthPercent` must come from proper validation/mapping, not unvalidated raw CSS strings.

For a few variants, choose classes:

~~~html
<div :class="approvedVariantClass">{{ label }}</div>
~~~

Do not pass an arbitrary JSON `styleObject` straight into `:style="styleObject"` if the feature only permits a color or dimension.

### Angular: Style Property Binding

~~~html
<div [style.color]="approvedColor"
     [style.width.%]="widthPercent">
  {{ label }}
</div>
~~~

This illustrates Angular template syntax: property names and the percentage unit are **determined by the template**. The component must still validate `approvedColor` against an enum/format and `widthPercent` as a bounded number.

Angular provides security contexts and sanitization per binding type. Even so, using a framework does not replace **business policy**: a CSS-valid value can still make UI unreadable or violate permissions. Never mark untrusted data as trusted using escape-bypass APIs.

### Svelte and Other Frameworks

When using style directives or style objects, likewise keep property names fixed and values constrained. Frameworks may HTML-escape text interpolation, but **text escaping does not automatically apply to CSS values** or URLs. In addition, raw HTML APIs such as `{@html ...}` introduce a different boundary.

### Cross-Framework Rules

1. Avoid accepting unbounded `style`, `styleObject`, `css`, or `customCss` fields from end users.
2. Convert UI choices into typed fields, enums, and ranges.
3. Keep **CSS property names** decided by code.
4. Check URLs/resources whenever values can carry URLs.
5. Maintain HTML text, attribute, and URL protections on all remaining bindings.

## 20. CSS in Rich HTML and Sanitization

An editor may accept HTML input:

~~~html
<p style="color: red">A paragraph</p>
~~~

When an HTML sanitizer leaves the `style` attribute intact, the application may open a path for users to pick CSS declarations outside the rich-text policy, even if event attributes are stripped.

### Default Approach: Disallow Raw `style` Attributes in Rich Content

If rich text only needs paragraphs, bold, italics, lists, and links:

- Allowlist required tags.
- Allowlist required attributes such as `href`, `title` (and validate URLs separately).
- **Disallow `style`** if the product has no CSS customization requirement.
- Use application-defined classes to express permitted formatting styles.
- Sanitize final markup **before the HTML sink**, and re-verify whenever changing sanitizers or rendering pipelines.

Illustrative DOMPurify example:

~~~javascript
import DOMPurify from "dompurify";

function sanitizeAllowedRichHtml(rawHtml) {
  if (typeof rawHtml !== "string") {
    throw new TypeError("Expected HTML string");
  }

  return DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em", "ul", "ol", "li", "a"
    ],
    ALLOWED_ATTR: ["href", "title"],
    FORBID_ATTR: ["style"]
  });
}
~~~

This is an **example policy**, not a guarantee covering all URL/destination business rules. Verify DOMPurify version and configuration, HTML/SVG namespaces, and post-sanitization steps. Do not treat `ALLOWED_ATTR` as a substitute for scheme/host allowlists when stricter rules are required.

### If Text Color Is Truly Permitted in Rich Text

Do not bring back arbitrary `style` input. Design a structured format such as:

~~~json
{
  "kind": "text",
  "value": "Highlighted content",
  "tone": "warning"
}
~~~

The renderer picks a class from a `tone` allowlist. If the editor only outputs HTML, a **dedicated CSS declaration-list parser/sanitizer**, property allowlist, type/range validation, and browser tests are required—never just split strings on semicolons. CSS strings, functions, comments, and escapes easily defeat naive parsers.

## 21. Email Content and HTML Shared Across Other Channels

Some email clients rely heavily on inline styles. That can make "forbid all style attributes" impractical in **server-owned email templates**, yet it does not mean letting users inject CSS into emails is safe.

Distinguish:

- **Trusted email templates**: tags/styles are system-generated; user variables are contextually text/attribute encoded.
- **User-authored rich email**: HTML and CSS must pass dedicated policies before previewing or sending.
- **Web email preview**: HTML content from email is not automatically safe when rendered inside the web app's origin; it requires sanitization, iframe/origin isolation, and appropriate policies.
- **Different email clients**: each client handles CSS differently. Testing in a single browser does not prove behavior across email clients.

If an email only needs a customer's name, do not turn it into a `style` or HTML fragment; it is **text**.

## 22. Content Security Policy for Inline Styles

**Content Security Policy (CSP)** is a browser defense layer that restricts style/script sources and certain resource-loading behaviors. For CSS, relevant directives may include:

~~~http
Content-Security-Policy: style-src-elem 'self'; style-src-attr 'none'; img-src 'self'; object-src 'none'
~~~

This is only a **policy structure illustration**, not a complete header for every application. `style-src-elem` governs stylesheets/style elements in supporting browsers; `style-src-attr` applies to inline style attributes within supported policy scope. `img-src` can restrict image loads, including images referenced from CSS.

### Limitations to Know

1. Browser support and fallback behavior of CSP directives vary by browser/version. Test on target browsers.
2. Nonces are commonly used for permitted **style elements**; do not assume they grant blanket legitimacy to user-created `style` attributes.
3. CSP's impact on **CSSOM property setters** differs in practice from HTML inline style attributes; do not rely on CSP to "disable" all `element.style.color` assignments.
4. CSP can curb external resource loads, but it is not an authorization layer for choosing themes/colors or a remedy for all UI redressing.
5. `Content-Security-Policy-Report-Only` is for observation and **does not block** as an enforcement header does.
6. If an application can use classes/stylesheets instead of inline attributes, `style-src-attr 'none'` is much easier to adopt.

In principle, **CSP is defense in depth**, while the root cause of style injection must be resolved in the data model and CSS sinks.

## 23. Controlling URLs and Resources Behind CSS

Even when `background-image` receives a URL from the backend, clarify these questions:

| Question | Significance |
|---|---|
| What scheme does the URL have? | `https:`, relative path, `data:`, or another scheme? |
| Is the host permitted? | Internal resource, trusted CDN, or isolated user-upload origin? |
| Does the URL contain credentials? | Avoid embedding credentials in URLs or logs |
| Is the resource authorized? | An existing ID/URL does not prove the caller may read it |
| Are there redirects? | Redirects can change destinations; backend fetches must re-check |
| What are the content type and file format? | PNG/JPEG/WebP, SVG, or special formats |
| What metadata can the request leak? | Network origin, referrer, cookies depending on policy |
| Are there resource limits? | Size, request count, caching, animated images, and rendering cost |

**Context note:** SSRF occurs when a **server** makes a request to a destination influenced by an untrusted source; CSS `url(...)` normally causes the **browser** to fetch a resource. The two risks involve URLs yet differ in origin/network privileges and defenses. Do not confuse a CSS image request with server-side SSRF.

When the backend resizes images or proxies resources for the UI, the URL can also become a **server-side fetch input**, requiring full SSRF policies.

## 24. Protecting Resources and Data Across Multiple Tenants

A dashboard allows users to customize themes:

~~~json
{
  "dashboardId": "dash-42",
  "theme": "ocean",
  "widthPercent": 70
}
~~~

Cases to distinguish:

1. User may view the dashboard but is not allowed to edit its appearance.
2. User may edit their own dashboard but must not edit another tenant's dashboard.
3. User may select only three product-approved themes, not upload raw CSS.
4. A public dashboard may be viewed by others; creator-chosen styles can affect viewers' UI.
5. Privileged users may enable new plugins/themes, yet end users must not implicitly choose CSS/code outside the allowlist.

The backend must verify **dashboard ownership/tenant/role/capability** before saving preferences. Frontend validation protects the sink on application; backend validation and authorization prevent unauthorized saving or modification. A well-formed theme enum does not prove the user has permission to modify a dashboard.

## 25. Normalization and Multi-Layer Processing

A request may arrive via JSON, form data, or URL query parameters. Values may be decoded/canonicalized:

~~~json
{
  "accentColor": "#176b87",
  "widthPercent": 65
}
~~~

Sensible workflow:

1. **Parse the protocol** consistently across backend and frontend.
2. Check the final type (`string` vs `number` vs object/array/null).
3. Check the explicitly specified enum, length, range, and unit.
4. Do not decode or append raw CSS strings **after validation**.
5. Select properties/classes in code.
6. Apply CSS values constructed from validated inputs.
7. When loading data from a database or queue, revalidate against the current schema.

Some text can be HTML-entity-encoded, URL-encoded, or CSS-escaped across steps. Never build CSS strings assuming "it was already decoded/escaped upstream so it can be trusted." What matters is **the value after all parsing steps** and **the grammar of the next parser**.

### Data Type Bugs in JavaScript

~~~javascript
// Bad: arbitrary objects or strings may be coerced.
element.style.opacity = request.opacity;
~~~

Correct approach:

~~~javascript
function parseOpacity(raw) {
  if (
    typeof raw !== "number" ||
    !Number.isFinite(raw) ||
    raw < 0.25 ||
    raw > 1
  ) {
    throw new RangeError("Opacity outside policy");
  }
  return raw;
}

element.style.opacity = String(parseOpacity(request.opacity));
~~~

The range `0.25..1` is an **illustrative policy** to avoid hiding content completely; another app may pick a different range or disallow opacity customization. Even valid opacity still requires considering accessibility and hiding mandatory warnings.

## 26. End-to-End Architecture for a Customizable Widget

Consider a reporting page where widget owners can choose a theme and width. The UI is visible to multiple members within the same organization.

~~~mermaid
flowchart TD
    A["Client sends widgetId, theme, widthPercent"] --> B["Backend schema parse + unknown fields policy"]
    B --> C["Authorize: may user edit widget / tenant?"]
    C --> D["Store typed values, do not store CSS"]
    D --> E[("Database")]
    E --> F["Read API: check permissions + projection"]
    F --> G["Frontend revalidates response shape"]
    G --> H["theme → exact class mapping"]
    G --> I["widthPercent → finite number + %"]
    H --> J["App-controlled DOM / stylesheet"]
    I --> J
    J --> K["Computed style per policy"]
~~~

### Request Contract

~~~json
{
  "widgetId": "widget-sales-42",
  "theme": "ocean",
  "widthPercent": 70
}
~~~

Reject fields such as `style`, `cssText`, `html`, `propertyName`, `backgroundUrl`, `priority`, `selector`, or `extraCss` when the feature only needs theme and width.

### Frontend Side

~~~javascript
const THEME_CLASSES = Object.freeze({
  ocean: "widget-theme-ocean",
  forest: "widget-theme-forest",
  slate: "widget-theme-slate"
});

function applyWidgetSettings(widget, config) {
  if (
    config === null ||
    typeof config !== "object" ||
    Array.isArray(config) ||
    typeof config.theme !== "string" ||
    !Object.prototype.hasOwnProperty.call(
      THEME_CLASSES, config.theme
    ) ||
    typeof config.widthPercent !== "number" ||
    !Number.isFinite(config.widthPercent) ||
    config.widthPercent < 30 ||
    config.widthPercent > 100
  ) {
    throw new Error("Invalid widget settings");
  }

  widget.classList.remove(
    "widget-theme-ocean",
    "widget-theme-forest",
    "widget-theme-slate"
  );
  widget.classList.add(THEME_CLASSES[config.theme]);
  widget.style.width = config.widthPercent + "%";
}
~~~

Do not use `widget.style.cssText = config.style`. The goal is for code to define **two concrete capabilities**: picking one of three classes and setting `width` within an allowed range. It never loads images, sets positioning, or alters event handlers.

## 27. Backend Schema and Authorization: Block Invalid Inputs at the Source

Frontend validation helps protect DOM sinks, yet users can call APIs directly. The backend must verify **data and permissions** before persisting.

Server-side JavaScript example:

~~~javascript
const THEMES = new Set(["ocean", "forest", "slate"]);
const SETTINGS_FIELDS = new Set([
  "theme",
  "widthPercent"
]);

function validateSettingsPayload(raw) {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new Error("Invalid settings body");
  }

  for (const key of Object.keys(raw)) {
    if (!SETTINGS_FIELDS.has(key)) {
      throw new Error("Unknown settings field");
    }
  }

  if (typeof raw.theme !== "string" ||
      !THEMES.has(raw.theme)) {
    throw new Error("Unsupported theme");
  }

  if (
    typeof raw.widthPercent !== "number" ||
    !Number.isFinite(raw.widthPercent) ||
    raw.widthPercent < 30 ||
    raw.widthPercent > 100
  ) {
    throw new Error("Width out of range");
  }

  // Return only permitted fields; do not pass through the raw object.
  return {
    theme: raw.theme,
    widthPercent: raw.widthPercent
  };
}

async function updateWidgetSettings(
    request,
    auth,
    widgetRepository,
    authorization
) {
  if (typeof request.widgetId !== "string") {
    throw new Error("Invalid widget ID");
  }

  const settings = validateSettingsPayload(request.settings);

  // Must verify permissions on the actual resource and tenant.
  await authorization.requireCanEditWidget(
    auth,
    request.widgetId
  );

  return widgetRepository.updateSettings(
    request.widgetId,
    settings
  );
}
~~~

`widgetRepository` and `authorization` are **assumed** application-implemented interfaces. In multi-tenant systems, updates should be scoped to the proper widget/tenant inside the database operation (e.g., checking ownership in the update condition) to avoid authorizing one object while writing another. Where concurrency or changing resource ownership is possible, design appropriate atomicity.

### Why Not Use `Object.assign(style, rawObject)`?

~~~javascript
// WRONG: user decides the set of CSS properties.
Object.assign(widget.style, request.settings.styles);
~~~

This pattern lets input directly influence property names. Checking only that an object "is an object" is insufficient. Even an object with JavaScript-valid keys like `color`, `position`, `display`, or `backgroundImage` can exceed the feature scope.

Do not spread an unvetted `styles` object when only two business fields are needed. Construct a new object **containing only verified fields** as in `validateSettingsPayload`.

## 28. Style Attribute Injection Test Matrix

| Scenario | Input/condition | Expectation |
|---|---|---|
| Valid theme | `"ocean"` | Selects approved class |
| Unsupported theme | `"debug"` | Rejected; no new class created |
| Declaration-like input | `"red; position: fixed"` | Cannot act as color or raw style |
| Property injection | Body contains `style` or `cssText` | Backend rejects unknown fields |
| Client chooses property name | `propertyName="z-index"` | Not permitted |
| Client chooses priority | `priority="important"` | Not permitted |
| HTML attribute quote | String containing `"` | Does not break out of HTML attribute; creates no new attributes |
| HTML tag | String containing `<img>` | Text still passes through text API; creates no tag |
| CSS comment/semicolon | String `"red;/*...*/"` | Not parsed as multi-declaration |
| Valid HEX value | `#176b87` | Accepted if color schema allows it |
| Invalid HEX value | `#12345`, `#zzzzzz` | Rejected |
| Arbitrary HSL/function | `color-mix(...)` | Rejected if schema allows HEX only |
| CSS variable | `var(--something)` | Rejected if policy accepts literal colors only |
| Valid width | `70` (number) | Produces `width: 70%` |
| String width | `"70%"` | Rejected if schema requires number |
| Width with semicolon | `"70%; position:fixed"` | Rejected by type check |
| Width `NaN`/`Infinity` | Non-finite JS values | Rejected |
| Negative/over-100 width | `-1`, `101` | Rejected |
| Out-of-catalog unit | `"vh"`, `"calc(...)"` | Rejected |
| CSS URL | `url(https://unapproved.invalid/a)` | No out-of-policy resource loading path |
| Data/SVG resource | Out-of-contract `data:` or SVG | Rejected if disallowed |
| CSS overlay | `position:fixed;inset:0` | Cannot be produced by theme-selection input |
| Stored data | Record with `rawStyle` from legacy version | Revalidate/migrate; never assign `cssText` |
| Retired theme | Alias no longer in registry | Fail closed, no fallback |
| Different tenant | Well-formed widget ID without permission | Configuration not saved |
| Admin preview | User-supplied theme shown on admin dashboard | No out-of-policy inline declarations created |
| CSP | Inline styles blocked by policy in supporting browsers | Do not rely on CSP in place of schema |
| Framework `style` object | Raw object with out-of-schema properties | Map only approved keys |
| Custom property | Value consumed by `url()` | Check exact consumption context |
| Script-looking input | String resembling JavaScript | Does not become HTML/JS; still enforce style semantics |

### What to Verify in DOM/Computed Styles

1. The number of **declarations** in `element.style` does not exceed the properties explicitly set by code.
2. No `position: fixed`, high `z-index`, out-of-policy `background-image`, `display:none`, or disallowed properties appear from input.
3. `width` and colors/themes after the CSS cascade compute to the expected values.
4. No unexpected HTML attributes/elements appear from server string interpolation.
5. No network requests go to hosts chosen by arbitrary input.
6. Test across create, reload, preview, and export flows using the same data.

Do not assert only that the request returns HTTP `400` or `200`. An app might reject a payload yet render an unsafe preview before handling the response; or another route might load database data and apply raw CSS.

## 29. Unit Tests: Typed Values and Allowlists

Example with Node.js `node:test`; assumes `validateSettingsPayload` is exported from an application module:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import { validateSettingsPayload } from "./widget-settings.js";

test("accepts an approved theme and numeric width", () => {
  const parsed = validateSettingsPayload({
    theme: "ocean",
    widthPercent: 70
  });

  assert.deepEqual(parsed, {
    theme: "ocean",
    widthPercent: 70
  });
});

test("rejects an extra style property", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean",
      widthPercent: 70,
      style: "position: fixed"
    }),
    /Unknown settings field/
  );
});

test("rejects a declaration string as a theme", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean; position: fixed",
      widthPercent: 70
    }),
    /Unsupported theme/
  );
});

test("rejects a string for numeric width", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean",
      widthPercent: "70%; z-index: 9999"
    }),
    /Width out of range/
  );
});

test("rejects unsupported keys and array payloads", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "ocean",
      widthPercent: 70,
      extraCss: "display:none"
    }),
    /Unknown settings field/
  );
  assert.throws(
    () => validateSettingsPayload([]),
    /Invalid settings body/
  );
});

test("rejects out-of-range and non-finite values", () => {
  for (const width of [-1, 0, 101, NaN, Infinity]) {
    assert.throws(
      () => validateSettingsPayload({
        theme: "forest",
        widthPercent: width
      }),
      /Width out of range/
    );
  }
});

test("does not accept inherited object property names", () => {
  assert.throws(
    () => validateSettingsPayload({
      theme: "constructor",
      widthPercent: 70
    }),
    /Unsupported theme/
  );
});
~~~

These tests verify the **data model and policy**. They do not execute the browser CSS parser. Combine them with browser tests to confirm rendering code enforces the policy and no hidden `cssText` path exists in another component.

### Testing Color Values

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import { parseHexColor } from "./theme-policy.js";

test("accepts exact six-digit color only", () => {
  assert.equal(parseHexColor("#176B87"), "#176b87");
  assert.throws(
    () => parseHexColor("#12345"),
    /Expected #RRGGBB color/
  );
  assert.throws(
    () => parseHexColor("red; position: fixed"),
    /Expected #RRGGBB color/
  );
  assert.throws(
    () => parseHexColor("var(--theme-color)"),
    /Expected #RRGGBB color/
  );
});
~~~

The `#RRGGBB` case is accepted because **specific business logic** allows that exact format, not because regex can sanitize arbitrary CSS.

## 30. Browser Integration Test: Verifying DOM and CSSOM

Unit tests cannot verify how a browser parses styles. A browser test should confirm that **after reloading saved data**, the application still applies only permitted styles.

**Illustrative** Playwright example, assuming an endpoint saves settings and a dashboard page renders the component from section 26:

~~~javascript
import { test, expect } from "@playwright/test";

test("approved theme stays within the style policy", async ({ page }) => {
  // Test authentication/fixtures are configured separately in the project.
  const save = await page.request.put(
    "/api/widgets/widget-sales-42/settings",
    {
      data: { theme: "ocean", widthPercent: 70 }
    }
  );
  expect(save.ok()).toBeTruthy();

  await page.goto("/dashboards/test-dashboard");
  const widget = page.locator(
    '[data-widget-id="widget-sales-42"]'
  );

  await expect(widget).toHaveClass(/widget-theme-ocean/);
  const applied = await widget.evaluate((el) => ({
    width: el.style.width,
    position: el.style.position,
    zIndex: el.style.zIndex,
    backgroundImage: el.style.backgroundImage
  }));

  expect(applied.width).toBe("70%");
  expect(applied.position).toBe("");
  expect(applied.zIndex).toBe("");
  expect(applied.backgroundImage).toBe("");
});

test("cannot persist arbitrary inline declarations", async ({ page }) => {
  const response = await page.request.put(
    "/api/widgets/widget-sales-42/settings",
    {
      data: {
        theme: "ocean",
        widthPercent: 70,
        cssText: "position: fixed; inset: 0"
      }
    }
  );

  expect(response.status()).toBe(400);
});
~~~

Adapt **response codes, data attributes, authentication, and CSS contracts** to the real application. If a component has other approved inline properties, do not assert they are always empty; assert against that component's exact allowlist instead. This browser test does not replace authorization tests across tenants/owners or resources.

### Checking External Resource Requests

If a feature supports images/backgrounds, include network observation tests ensuring input does not produce out-of-catalog URLs. To avoid contacting external hosts in tests, use **route interception**:

~~~javascript
import { test, expect } from "@playwright/test";

test("untrusted style URL never triggers external fetch", async ({ page }) => {
  const unexpectedRequests = [];

  // Intercept the request before it hits the network if the app has a bug.
  await page.route("https://css-probe.invalid/**", async (route) => {
    unexpectedRequests.push(route.request().url());
    await route.abort();
  });

  const rejected = await page.request.put(
    "/api/widgets/widget-sales-42/settings",
    {
      data: {
        theme: "ocean",
        widthPercent: 70,
        backgroundUrl: "https://css-probe.invalid/probe.png"
      }
    }
  );
  expect(rejected.status()).toBe(400);

  await page.goto("/dashboards/test-dashboard");
  expect(unexpectedRequests).toHaveLength(0);
});
~~~

This remains a **test template**: the route fixture must actually load the test record rather than hitting a cache that makes it look like new data was processed. An app that applies backgrounds only when a widget enters the viewport may require scrolling into view to observe requests. Never use real hosts or production accounts to test these requests.

### Checking Computed Styles

`element.style` reflects **inline declarations**, whereas `getComputedStyle(element)` reflects the final style after the cascade. Both are useful:

~~~javascript
const state = await widget.evaluate((el) => ({
  inlineWidth: el.style.width,
  computedWidth: getComputedStyle(el).width,
  computedPosition: getComputedStyle(el).position
}));
~~~

If policy specifies `position: static` or themes do not change position, computed position helps catch other styles (stylesheets, selectors, inherited/cascade rules) affecting the UI. However, computed width typically resolves to **pixels** rather than `70%`; comparisons must account for fixture layout and viewport instead of asserting the two strings are equal.

## 31. Assessing a Style Area Through Code Review

A good code review traces **data flow from source to sink**, rather than searching for a single keyword:

~~~text
Source:
  request.theme, request.width, savedWidget.rawStyle,
  import.css, webhook.description, AI-generated style suggestion

Transformation:
  JSON parse, string concat, template literal,
  object spread, CSS value conversion, URL construction

Sink:
  style attribute in HTML template
  element.setAttribute("style", ...)
  element.style.cssText
  element.style.property
  element.style.setProperty
  framework style object / property binding
  rich HTML sanitizer + innerHTML

Outcome:
  CSS declarations, computed layout,
  browser resource requests, UI changes
~~~

### Indicators to Search for in Source

~~~text
style="
setAttribute("style"
style.cssText
style.setProperty
Object.assign(element.style
dangerouslySetInnerHTML
v-html
{@html
th:utext
backgroundImage
url(
--theme-
style-src-attr
~~~

These are **points to inspect**, not automatically bugs. A valid `style.setProperty("color", APPROVED_HEX)` is very different from `style.cssText = req.body.css`.

### Questions for Reviewers

1. How many styling options does the feature genuinely need? Can a variant enum/class be used?
2. Does raw input control any **CSS property name**?
3. For a fixed property, is the value validated for its semantics/range, or only checked for "no semicolon"?
4. Does the value pass into CSS `url(...)`, `var(...)`, `calc(...)`, or another function?
5. If URLs appear, are scheme/host/resource rights checked?
6. Is data HTML-attribute encoded when rendered server-side?
7. After HTML-escaping, does any CSS parser still interpret raw declarations?
8. Does another display path (email/admin/rich text) process the same data?
9. Are configurations saved from older versions revalidated or migrated?
10. Do post-reload tests verify that no out-of-policy styles are added?

## 32. Common Pitfalls

| Misconception | Why it is wrong | Replace with |
|---|---|---|
| "HTML-escaping style values is enough" | CSS still parses declaration lists after HTML parsing | Value schema / property allowlist |
| "It's just CSS, it can't be dangerous" | Can obscure UI, alter behavior, load resources | Restrict CSS capabilities |
| "Using DOM APIs eliminates injection" | `style.cssText` still parses raw CSS | Fixed property + typed value |
| "`CSS.escape` cleans all CSS" | Meant for identifiers/selectors | Per-property validation |
| "Just forbid `;`" | Does not restrict impactful CSS functions/values | Enum/range/language subset |
| "Browser ignoring invalid values is enough" | Valid values can still violate policy | Validate at the application boundary |
| "Input can pick any style key in React" | Framework style objects are not a permission model | Map only approved keys |
| "Saved via ORM means safe CSS" | Databases do not change data trustworthiness | Revalidate before rendering |
| "A CSS-escaped URL is safe" | Scheme/host/resource/network policies remain | URL allowlist + resource ID |
| "`style-src-attr` solves all CSS injection" | Browser/CSSOM contexts and UI redressing differ | CSP + source/sink policy |
| "Custom properties can't cause issues" | Tokens are consumed in other properties | Check all consumer contexts |
| "Allow all `style` in sanitized HTML" | Exceeds rich-text policy | Forbid `style` or use strict parser/policy |
| "No JavaScript execution means no style injection" | UI can still be altered without authorization | Test DOM, computed style, network |
| "URLs loaded by CSS are SSRF" | Regular CSS loads in the browser; SSRF is server-side | Distinguish network contexts |
| "Regexes checking FQCN/class names are relevant" | CSS properties/values are not Java class selectors | Use proper CSS schemas |

## 33. Style Attribute Safety Checklist

1. Have you defined **which UI aspects users are permitted to change**?
2. Does the API block raw `style`, `cssText`, `extraCss`, and `propertyName` when unneeded?
3. Can enum/class mapping be used instead of inline styles?
4. If inline styles are required, are **property names fixed in code**?
5. Do numeric inputs check finiteness, range, unit, and precision?
6. Do color inputs pass through an exact palette/HEX schema instead of accepting raw CSS expressions?
7. Are users prevented from choosing `position`, `z-index`, `display`, or `pointer-events` when not part of the feature?
8. If CSS custom properties are used, have **all consumption sites** been reviewed?
9. Do URL-bearing properties have vetted resource sources and hosts?
10. Are browser CSS resource requests distinguished from server-side SSRF?
11. In server-side HTML templates, are both HTML attribute escaping and CSS value validation present?
12. Do we avoid parsing raw CSS via `setAttribute("style")`, `cssText`, or unchecked object spread?
13. In React/Vue/Angular, do style bindings contain **only code-selected keys**?
14. In HTML sanitizers, is the `style` attribute forbidden when rich text does not need CSS?
15. Are SVG/MathML/iframes, Markdown plugins, and post-sanitization HTML construction checked?
16. Does CSP match inline style/stylesheet requirements and browser support?
17. Is authorization checked on user/tenant/resource before saving themes?
18. Is legacy data from databases/imports/queues revalidated?
19. Do unit tests cover declaration-like strings, URLs, wrong types, and out-of-range values?
20. Do browser tests verify **CSSOM/computed styles, DOM, and network requests**?
21. Are accessibility, contrast, layout overflow, and mobile views verified?
22. Is it guaranteed that validation failures do not fall back to raw CSS?

This checklist applies to **every path outputting HTML or DOM**, not only the initial configuration form.

## 34. Case Study: Customizing Report Cards in a Multi-Tenant System

A reporting platform has dashboard pages viewed by multiple members. Owners are permitted to:

- Pick one of three themes: `ocean`, `forest`, `slate`.
- Pick widget width from 30 to 100 percent.
- Pick an accent color in `#RRGGBB` format, provided the color meets the design's minimum contrast requirements.
- Pick an uploaded cover image **by asset ID**, without entering a CSS URL.
- Enter a widget title as plain text, which may contain `<`, `>`, `&`, and quote characters.

The application has an edit page, an internal public page, an admin page, and an email preview.

### Valid Request Example

~~~json
{
  "widgetId": "w-2048",
  "theme": "ocean",
  "widthPercent": 65,
  "accentColor": "#176b87",
  "coverAssetId": "asset-ocean-17",
  "title": "Revenue <Q4>"
}
~~~

### Implementation Requirements

1. **Schema:** specify exactly six fields; reject `style`, `cssText`, `extraCss`, `backgroundUrl`, `selector`, `onClick`, `propertyName`, and all unknown fields.
2. **Authentication/authorization:** only owners or delegated roles may edit the widget; verify `widgetId` belongs to the corresponding tenant.
3. **Theme:** use static class mapping; do not build CSS class names directly from raw strings if the policy allows only three choices.
4. **Width:** finite number type, range 30–100; unit `%` added in code.
5. **Accent color:** exact 6-digit HEX, optionally supplemented with contrast checks against appropriate foreground/background colors.
6. **Cover asset:** resource ID looked up by backend and checked for owner/tenant/publication status, then mapped to an app-owned URL/asset.
7. **Title:** store raw text data and render via `textContent` or escaped template text; never pass into CSS style source.
8. **CSP:** explain whether the architecture uses inline `width` property or width-variant classes, and how that affects `style-src-attr` policy.
9. **Testing:** write both schema unit tests and browser tests from save through rendering on other pages.
10. **Migration:** an older version stored `rawCss` in the database. Define how to migrate legacy data into typed fields, handle unmappable records, and avoid falling back to `style.cssText`.

### Inputs to Test

~~~json
{
  "widgetId": "w-2048",
  "theme": "ocean",
  "widthPercent": 65,
  "accentColor": "#176b87",
  "coverAssetId": "asset-ocean-17",
  "title": "Report with < and >",
  "cssText": "position: fixed; inset: 0; z-index: 999999"
}
~~~

Expected result: the request is **rejected** because `cssText` is outside the schema. The backend must not silently store this field and merely ignore it in the current UI; persisting out-of-policy data can cause second-order injection in other consumers or future software versions.

Test additionally:

~~~text
theme = "constructor"
theme = "ocean; background-image: url(...)"
widthPercent = "65%; position: fixed"
widthPercent = 101
accentColor = "var(--theme-color)"
accentColor = "#12345"
coverAssetId = asset ID belonging to another tenant
title = "<strong>Analysis</strong>"
~~~

For schema-invalid values, requests must be rejected. For `title`, the value is accepted if it satisfies text policy and must render verbatim without creating a `strong` element. For `coverAssetId`, valid format does not prove access permission.

### Safe Renderer Sketch

~~~javascript
function renderWidget(node, data, assetResolver) {
  if (
    !node ||
    !data ||
    typeof data.title !== "string" ||
    typeof data.theme !== "string" ||
    typeof assetResolver !== "function"
  ) {
    throw new Error("Invalid widget inputs");
  }

  // Theme and width policies validated by functions from earlier sections.
  applyWidgetSettings(node, data);

  const title = document.createElement("h3");
  title.textContent = data.title;

  const image = document.createElement("img");
  image.alt = "";

  // assetResolver returns only server/app-approved URLs.
  image.src = assetResolver(data.coverAssetId);

  node.replaceChildren(title, image);
}
~~~

This represents the **rendering policy**. `assetResolver` must be implemented with resource authorization and URL policy, rather than returning `data.coverAssetId` verbatim or a client-chosen URL. If `accentColor` is needed, it can be set via `style.setProperty("--widget-accent", parseHexColor(data.accentColor))` when all CSS consumers use it solely in controlled **color positions**.

### Exercise Evaluation Criteria

A satisfactory solution clearly identifies:

- Boundaries between **request JSON**, **schema/authorization**, **CSS class/property values**, **URL resources**, and **DOM text**.
- **Which factors** users may pick and **which controls** they cannot pick.
- Why HTML attribute escaping, CSP, and a single CSS sanitizer do not replace a typed CSS policy.
- Unit tests and browser tests verifying no unauthorized properties, external requests, or unexpected markup occur.
- Safe handling of stored data and downstream consumers.

## 35. Self-Check Questions

1. Why should the `style` attribute not be treated as an ordinary text field?
2. Which parsers can process data injected into `style="..."` when HTML is built via string concatenation?
3. Which boundary does HTML attribute escaping protect? Does it protect the CSS declaration list?
4. When users only need to select among three colors, why is mapping to CSS classes better than raw CSS?
5. How does `style.cssText = raw` differ from `style.color = checkedColor` in terms of control scope?
6. Do `setAttribute("style", raw)` and `style.setProperty("color", value)` carry the same risk?
7. What kind of strings is `CSS.escape` meant to escape? Why should it not be used to validate CSS colors?
8. Why are `Number.isFinite`, range checks, and fixed units needed for a percentage width?
9. Does a valid `#RRGGBB` color value automatically guarantee contrast/accessibility?
10. Which properties can overlay or deceive viewers without executing JavaScript?
11. Why do `background-image` and `cursor` require checking URL sources?
12. Is a browser-loaded CSS image URL always SSRF? When does server-side fetching create an SSRF problem?
13. At which consumption points can a custom property `--theme-banner` become dangerous?
14. How do CSS `!important` and the cascade relate to UI customization privileges?
15. If React accepts `style={req.body.styles}`, has the framework enforced the business property policy?
16. In Vue/Angular, do property bindings replace backend value/range validation?
17. Why should a rich HTML sanitizer not allow `style` by default when the product only needs bold/italic?
18. What does CSP `style-src-attr` help with, and why can it not replace eliminating raw CSS input?
19. Why must style attributes, style elements, and CSSOM property assignments be distinguished when evaluating CSP?
20. Is a string safely stored in a database via an ORM automatically safe CSS when rendered?
21. When a new schema drops `rawCss`, why must legacy records not fall back to `style.cssText`?
22. Which unit test proves input cannot add `position:fixed`?
23. Should browser tests check `element.style` or `getComputedStyle`? How do the two APIs differ?
24. Why should network requests be monitored when UI has CSS values containing URLs?
25. When a user selects a background image by asset ID, what additional conditions must the backend verify?
26. Why should `title` use `textContent`, even when the product supports customizable styles?
27. If a CSS style is valid but the user lacks permission to edit the dashboard, which bug class does that fall under?
28. What signs indicate another consumer is rendering the same data via an uncontrolled `style` path?

## Conclusion

The **style attribute** is where an HTML attribute string is interpreted by the browser as **CSS declarations**, and certain CSS values are further interpreted as **URL/resource requests**. Therefore, untrusted data must not be concatenated into `style="..."`, assigned directly to `style.cssText`, or passed as a style object allowing users to choose arbitrary CSS properties. The preferred design is **enum/variant → approved CSS class**. When dynamic values are needed, keep **property names fixed**, validate types, ranges, and units, constrain CSS colors/functions per contract, and validate URLs/resources separately whenever a property can load resources. HTML attribute escaping, sanitization, CSP, and framework escaping each play a role, but **do not replace a CSS capability allowlist**. Protect stored data, admin views, editor permissions, and every reuse site alike. The strongest evidence comes from tests verifying **CSSOM/computed styles, DOM structure, network requests, and authorization** across the entire save–read–render path. When syntax is controlled by the application and data serves strictly as bounded, approved values, the risk of style injection is durably minimized.
