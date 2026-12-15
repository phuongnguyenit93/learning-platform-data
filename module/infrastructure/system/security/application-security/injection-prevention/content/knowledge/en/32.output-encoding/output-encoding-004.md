# CSS Encoder: Context-Aware Data Encoding for CSS to Prevent Injection

## 1. What Is a CSS Encoder and What Problem Does It Solve?

A **CSS encoder** is a tool or function that transforms data into a **valid character sequence for a specific CSS syntactic position**, so that data does not inadvertently become a delimiter, selector, property, declaration, rule, or new control syntax.

Suppose a profile page wants to display a nickname inside a pseudo-element:

~~~css
.profile-name::before {
  content: "Tên người dùng";
}
~~~

If the server concatenates a user-entered nickname directly into a CSS string:

~~~javascript
// ANTI-PATTERN: user data concatenated into CSS source.
const rule =
  '.profile-name::before { content: "' +
  profile.displayName +
  '"; }';
~~~

data containing quotes, declaration-closing tokens, or special characters can **break out of the CSS string** and alter the syntax of the rest of the stylesheet. If the CSS snippet is embedded inside HTML, there is an additional **HTML parsing boundary** to protect.

Conversely, for the requirement "select a CSS element by ID," the data sits in a **CSS identifier/selector context**:

~~~javascript
const element = document.querySelector(
  "#" + CSS.escape(userProvidedId)
);
~~~

`CSS.escape()` is a browser API that serializes a string into a **CSS identifier** usable in a selector. It is **not** a general-purpose function for arbitrary CSS strings, URLs, or declarations.

**Core message:** CSS has multiple distinct contexts. An encoding valid for a **selector identifier** is not automatically valid for a **quoted CSS string**, **URL**, **property name**, **property value**, **HTML attribute**, or **JavaScript string** containing CSS.

The **"CSS encoder"** lesson belongs to the **"Output encoding"** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module explores injection when untrusted data is interpreted as queries, commands, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. It also covers parameterization, output encoding, and context-aware defense. A CSS encoder directly applies that principle at the **data → CSS parser boundary**.

### Learning Objectives

After this lesson, you can:

1. Distinguish **CSS identifiers, CSS strings, URL tokens, property names, property values, and rule bodies**.
2. Use `CSS.escape()` accurately when building dynamic selectors/identifiers, and know when not to use it.
3. Understand CSS escape sequences, hex escapes, escape terminators, and double-encoding bugs.
4. Recognize **CSS injection**, style injection, risks of external resource loading, and data exfiltration via CSS.
5. Distinguish **CSS encoding**, **HTML escaping**, **URL encoding**, **input validation**, **CSS sanitization**, and CSP.
6. Prefer DOM/CSSOM APIs and allowlists over concatenating raw CSS strings.
7. Design safe workflows for colors, themes, classes, selectors, background images, and CSS custom properties.
8. Test browser parsing, stylesheet boundaries, and combined HTML + CSS + JavaScript scenarios.

## 2. Threat Model: Data Interpreted as CSS Syntax

CSS has its own syntax:

~~~css
.card[data-state="active"] {
  color: #123456;
  background-image: url("/assets/pattern.svg");
  content: "Thông báo";
}
~~~

In this example there are several "data placement slots":

| Slot | Example | Preferred Control |
| --- | --- | --- |
| Identifier | `#user-id`, `.class-name` | `CSS.escape` or identifier allowlist |
| Quoted CSS string | `content: "text"` | CSS string encoder + appropriate output context |
| Property name | `color: ...` | Code-defined property allowlist |
| Property value | `color: #123456` | Type/schema allowlist, restricted token grammar |
| URL-bearing value | `url("...")` | URL validation + CSS string quoting/encoding |
| Selector expression | `[data-x="value"]` | CSS string quoting/escaping or `CSS.escape` in exact slot |
| Entire selector/rule | `.x { ... }` | Never accept untrusted raw CSS; trusted templates |
| CSS custom property | `--brand-color: ...` | Validate against the **final sink** consuming `var()` |
| HTML `style` attribute | `style="color:..."` | Avoid raw concatenation; DOM style API/allowlist + HTML attribute escaping if serialized |
| `<style>` element | CSS source inside HTML | Never interpolate input directly; watch HTML raw-text parser |

Each context has its own rules because **the same character** can be plain data in one place and syntax in another.

### 2.1. CSS Injection Is Not Identical to JavaScript Execution

CSS injection typically lets an attacker **alter visual rendering**, **trigger network resource loads** depending on properties/browser support, or **exploit side channels**. In modern browsers, it does not run JavaScript by default.

However, if CSS is generated inside an HTML `style` attribute or `<style>` element via string concatenation, **HTML injection/XSS** can occur simultaneously. In addition, certain legacy environments, CSS processors, and libraries have distinct behaviors that require evaluation.

Do not equate "CSS injection = always RCE," yet never treat CSS as a harmless format.

## 3. Trust Boundary: From User Input to CSS Parser

~~~mermaid
flowchart TD
    A["User input / DB / webhook / AI output"] --> B["Untrusted value"]
    B --> C{"What is the value used for?"}
    C -->|Selector identifier| D["Validate + CSS.escape"]
    C -->|Text content| E["DOM textContent instead of CSS if possible"]
    C -->|CSS value| F["Typed allowlist / strict grammar"]
    C -->|URL| G["Trusted URL policy + scheme/origin check"]
    D --> H["Trusted CSS/DOM operation"]
    E --> H
    F --> H
    G --> I["CSS string quoting if url() is needed"]
    I --> H
    H --> J["Browser CSS parser"]
    K["HTML attribute / style element / JS"] -. "Add outer-parser encoding" .-> H
    L["Untrusted full CSS source"] -. "Do not treat as a value" .-> J
~~~

The goal is to prevent input from a request, DB, or external API from turning into **stylesheet authoring privileges** beyond permitted functionality.

### 3.1. "Data Fetched from the DB" Can Still Be Untrusted

A nickname stored in the database may have been entered by a user earlier. When read back to build CSS, it remains untrusted data **at the new output position**. Encoding must be chosen at the **sink** rather than assuming "validated at save time" covers every format.

### 3.2. There Is No "Encode Once for All Sinks"

Input can pass through the chain:

~~~text
HTTP JSON
  -> database
  -> JavaScript string
  -> HTML attribute
  -> CSS declaration
  -> URL parser
  -> network request
~~~

A string cannot be considered "safe" for every layer simply because `<` or `'` was escaped. You must determine **which bytes the next parser will interpret**.

## 4. What Is a CSS Identifier?

An identifier appears in selector classes/IDs, custom property names, keyframes, and many parts of CSS grammar. Leading digits, whitespace, periods, colons, quotes, or other syntactic characters can alter how the CSS parser reads a selector.

For example, a user sets a tag ID:

~~~text
2026:report.item
~~~

Direct concatenation:

~~~javascript
// ANTI-PATTERN: ID becomes selector source.
const result = document.querySelector(
  "#" + userId
);
~~~

The selector `#2026:report.item` does not mean the literal ID "2026:report.item." It may be syntactically invalid or parsed into multiple selector parts.

Proper approach if a selector must be used:

~~~javascript
const result = document.querySelector(
  "#" + CSS.escape(userId)
);
~~~

`CSS.escape(userId)` produces serialization appropriate for **an identifier**, preserving the literal ID value inside the selector.

### 4.1. When You Do Not Need a Selector, Do Not Build One

If you only need to look up an element by ID, use:

~~~javascript
const element = document.getElementById(userId);
~~~

`getElementById` accepts an **ID string** and does not parse it as a CSS selector. No `CSS.escape` is needed for its argument. Of course, `userId` still requires type/length validation and authorization if it represents a sensitive resource.

### 4.2. `CSS.escape` Does Not "Sanitize HTML"

`CSS.escape` does not turn a string into HTML-safe text or an HTML attribute-safe value. If the result is later concatenated into `innerHTML`, an **HTML parsing boundary** remains. Use DOM methods or proper HTML contextual escaping instead of treating `CSS.escape` as an all-purpose filter.

## 5. `CSS.escape()` in the Browser: Using It in the Right Place

Per the CSSOM API, `CSS.escape()` serializes a string for use as a **CSS identifier**.

~~~javascript
const externalId = "a:b.c";
const selector = "#" + CSS.escape(externalId);
const node = document.querySelector(selector);
~~~

Another example with a class name:

~~~javascript
const rawClassToken = "topic:security";
const nodes = document.querySelectorAll(
  "." + CSS.escape(rawClassToken)
);
~~~

### 5.1. Validate Before Encoding

~~~javascript
function findByExternalId(rawId) {
  if (typeof rawId !== "string" ||
      rawId.length < 1 ||
      rawId.length > 128) {
    throw new Error("INVALID_ELEMENT_ID");
  }

  return document.querySelector(
    "#" + CSS.escape(rawId)
  );
}
~~~

Because an empty identifier produces an invalid selector when prefixed with `#`, validate **non-empty** even when escaping.

### 5.2. `CSS.escape` Does Not Determine **Whether Element Access Is Permitted**

If a selector targets a sensitive resource or admin control, `CSS.escape` only ensures syntactic validity. It is not authorization, does not hide sensitive DOM nodes, and does not restrict a selector from matching out-of-scope elements.

### 5.3. If the Runtime Lacks `CSS.escape`

`CSS.escape` exists in many modern browser environments, yet **do not assume Node.js servers or every embedded runtime provide this API**. On the server, use a library/polyfill **reviewed against the CSSOM identifier serialization algorithm**, or design interfaces accepting only allowlisted enum/class tokens. Never "quick-fix" with a regex stripping a few characters.

## 6. `CSS.escape` Is Not for Full Selectors or Rules

Suppose the input is:

~~~text
.card[data-x="a"]
~~~

`CSS.escape(input)` turns **the entire string** into one literal identifier rather than preserving selector semantics. That is right if the user wanted a **literal class name** matching this exact text, yet **wrong** if the caller is supposed to pass a full CSS selector.

Users should not supply arbitrary selectors in normal features. If the product needs element selection, use a constrained model like:

~~~json
{
  "target": "profileCard",
  "state": "highlighted"
}
~~~

Backend/frontend map `target` and `state` to **fixed selectors/classes** controlled by the application.

### 6.1. Use Fixed Selector + Dynamic Identifier

~~~javascript
const id = userProvidedId;
const selector = ".profile-card#" + CSS.escape(id);
~~~

`".profile-card#"` is CSS syntax chosen by code, and `id` is encoded for the identifier slot.

### 6.2. Do Not Let Users Choose Arbitrary Pseudo-Classes/Functions

Clients should not supply raw `:has(...)`, `:not(...)`, or `[attr^=...]` if business logic only requires picking an object ID. A full selector can widen matching scope or incur unexpected query cost. `CSS.escape` also cannot fix a parser expression already accepted as a whole selector.

## 7. A CSS String Is a Different Context

In CSS:

~~~css
.badge::after {
  content: "Đã lưu";
}
~~~

The value between `"..."` is a **CSS string token**. Quotes, backslashes, and newlines play roles in the grammar. Using `CSS.escape` alone here violates the contract; you need an appropriate **CSS string encoder**.

Raw concatenation example:

~~~javascript
// ANTI-PATTERN: untrusted text inside a string literal.
const css =
  '.badge::after { content: "' +
  userText +
  '"; }';
~~~

If the string contains `"` or backslashes and other characters, it can terminate or alter the string token.

### 7.1. Creating a Quoted CSS String with Grammar-Accurate Escaping

An **illustrative helper** for CSS double-quoted strings, not a substitute for a verified library when production needs are complex:

~~~javascript
function cssDoubleQuotedString(value) {
  if (typeof value !== "string" || value.length > 200) {
    throw new Error("INVALID_CSS_TEXT");
  }

  let result = '"';

  for (const character of value) {
    const codePoint = character.codePointAt(0);

    if (codePoint === 0) {
      // Replace NUL with U+FFFD per application policy.
      result += "\\fffd ";
    } else if (character === '"' || character === "\\") {
      result += "\\" + character;
    } else if (
      codePoint < 0x20 ||
      codePoint === 0x7f ||
      codePoint === 0x2028 ||
      codePoint === 0x2029
    ) {
      // Hex escape + space terminating the escape sequence.
      result += "\\" + codePoint.toString(16) + " ";
    } else {
      result += character;
    }
  }

  return result + '"';
}

const rule =
  ".badge::after { content: " +
  cssDoubleQuotedString(userText) +
  "; }";
~~~

Key details:

- The function accepts a **string value** and adds surrounding quotes itself.
- `"` and `\` are escaped so they cannot terminate or alter the CSS string.
- Control chars, newlines, CR, and form feed are hex-escaped, preventing **line continuation** and invalid string handling.
- A space after a hex escape is a **terminator**; the CSS parser consumes that space and it does not necessarily become whitespace in the value.
- NUL is replaced with the replacement character per policy, because CSS parsing/serialization of NUL has special behavior.
- For inputs with unpaired surrogates, encoding/Unicode behavior must be tested on the real runtime; applications may reject malformed text before reaching this point.
- The **200 UTF-16 code-unit limit** is illustrative, not a universal rule for all systems.

If you truly only need to display text, **use DOM `textContent`** rather than generating CSS rules.

### 7.2. A CSS String Encoder Does Not Turn Text into Any CSS Property Value

A CSS string literal cannot substitute for every property grammar. For example, `color: "red"` is not equivalent to `color: red`. Never feed `cssDoubleQuotedString` output into arbitrary CSS properties without schema checks.

## 8. CSS Escape Sequences and Hex Escapes

CSS allows escaping characters with a backslash. Two common forms:

1. **Simple escape:** backslash + an eligible character, e.g., `\"` inside a string represents a quote.
2. **Hex escape:** backslash + 1 to 6 hex digits, optionally followed by whitespace to terminate.

Example:

~~~css
/* Both representations below can produce the string "A". */
.example::before { content: "\41"; }
.example::after  { content: "\000041"; }
~~~

### 8.1. Why Must Hex Escapes Be Separated?

Suppose you want to represent the digit `1` followed by the letter `a` in an identifier. Incorrect representation:

~~~css
/* \31a may be read as a longer hex escape,
   not the character '1' followed by 'a'. */
#\31a { color: red; }
~~~

Proper separation:

~~~css
/* Whitespace after \31 terminates the escape;
   the parser consumes the whitespace terminator. */
#\31 a { color: red; }
~~~

**Never concatenate hex escapes** without accounting for the following character. A proper CSS encoder must handle **escape terminators** and Unicode rules accurately.

### 8.2. CSS Escapes Are Not URL Percent Encoding

CSS `\20` can represent a code point in CSS grammar; URL `%20` represents byte encoding for URLs. They serve **two different parsers**. Inside `url()`, you may need URL encoding/validation first, followed by CSS string quoting on the outer layer.

### 8.3. "Just Escaping Quotes" Is Insufficient

A regex turning `"` into `\"` while ignoring backslashes, newlines, or CSS parsing rules can fail in many scenarios. Use context-aware encoders or structured APIs rather than a handful of `replace` calls.

## 9. CSS Property Names: Allowlists Instead of Arbitrary Encoding

In a CSS declaration:

~~~css
.card {
  color: #123456;
}
~~~

`color` is the **property name**. If users are allowed to specify arbitrary property names, they can activate features outside the intended design, including properties that load external resources or alter critical layout.

Anti-pattern:

~~~javascript
// ANTI-PATTERN: client dictates property name and value.
element.style.setProperty(
  requestBody.property,
  requestBody.value
);
~~~

`setProperty` avoids concatenating raw declaration text, yet **does not enforce business authorization** over property names/values. Nor is it a CSS sanitizer.

### 9.1. Explicit Property Allowlist

~~~javascript
const ALLOWED_STYLE_PROPERTIES = Object.freeze({
  highlightColor: "background-color",
  textColor: "color",
});

function applyStyleOption(element, option, value) {
  if (!Object.hasOwn(ALLOWED_STYLE_PROPERTIES, option)) {
    throw new Error("UNSUPPORTED_STYLE_OPTION");
  }

  const cssProperty = ALLOWED_STYLE_PROPERTIES[option];
  const safeValue = validateColorValue(value);

  element.style.setProperty(cssProperty, safeValue);
}
~~~

`validateColorValue` must be implemented per business policy, as shown in the next section.

### 9.2. Avoid Arbitrary CSS Custom Property Names

Custom properties start with `--` and are special identifiers in CSS. Use only code-defined names like `--brand-color`; do not let clients pick arbitrary `--anything` names and write them to global `:root` or shared components.

## 10. CSS Property Values: Domain-Based Validation

**This is one of the most common points of confusion:** output encoding for a CSS string **is not enough** to make every CSS value safe. Many properties accept **complex syntax** such as function calls, lists, URLs, variables, or numeric expressions.

Example:

~~~javascript
// May avoid raw declaration parsing, yet still accepts
// too many capabilities if the value is completely unconstrained.
element.style.background = userInput;
~~~

If the actual requirement is simply choosing a background color, constrain users to **palette tokens** or a simple color syntax.

### 10.1. Palette Token Allowlist

~~~javascript
const THEME_COLORS = Object.freeze({
  ocean: "#1D4ED8",
  forest: "#166534",
  sunset: "#C2410C",
});

function chooseThemeColor(token) {
  if (typeof token !== "string" ||
      !Object.hasOwn(THEME_COLORS, token)) {
    throw new Error("INVALID_THEME_COLOR");
  }
  return THEME_COLORS[token];
}

element.style.setProperty(
  "background-color",
  chooseThemeColor(requestBody.color)
);
~~~

The client only picks a **business enum**. It never supplies CSS grammar directly.

### 10.2. If Hex Codes Must Be Entered

~~~javascript
function validateColorValue(value) {
  if (typeof value !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new Error("INVALID_COLOR");
  }
  return value;
}

element.style.color = validateColorValue("#123ABC");
~~~

This regex allows **exactly 6 hex digits** with no spaces, `url()`, `var()`, or extra declarations. This design intentionally limits features; if alpha/HSL/lab is needed, build a corresponding parser/schema and test across browsers.

### 10.3. Sizes and Units

If the UI adjusts margin in pixels, prefer accepting an integer and letting the server/frontend append the unit:

~~~javascript
function safeSpacingPx(value) {
  if (!Number.isInteger(value) || value < 0 || value > 64) {
    throw new Error("INVALID_SPACING");
  }
  return String(value) + "px";
}

element.style.marginTop = safeSpacingPx(requestBody.spacing);
~~~

Never accept strings like `"10px !important; ..."` from the client when business logic only needs an integer.

## 11. CSS URLs Are a Separate Trust Boundary

CSS supports URLs in several properties and constructs:

~~~css
.card {
  background-image: url("/assets/background.svg");
}
~~~

An untrusted URL value can trigger a **resource request to an external destination**. In some applications, CSS requests can leak context or assist style-based data exfiltration techniques. Policy must enforce **URL scheme, origin/host, resource path, length, and who is authorized to reference the asset**.

### 11.1. CSS-Quoting a URL Does Not Make the URL Permitted

~~~javascript
// Merely quoting a URL as a CSS string can still trigger
// a request to an unapproved host.
const css =
  "background-image: url(" +
  cssDoubleQuotedString(userUrl) +
  ");";
~~~

This pattern may **preserve CSS syntax** while still making a request to `userUrl`. Enforce a URL allowlist **before** serializing into CSS.

### 11.2. Prefer Server-Generated Asset URLs

Instead of accepting a full URL:

~~~json
{"background_url": "https://some-host.example/image.png"}
~~~

accept:

~~~json
{"background_asset_id": "asset_123"}
~~~

The backend verifies tenant/asset ownership and builds the URL via trusted media routing. The frontend receives a **path from the server contract**; paths must never bypass signed URLs, authorization, or CSP.

### 11.3. URL Policy with the `URL` Constructor

Example policy allowing images only from a fixed origin:

~~~javascript
function approvedImageUrl(rawUrl) {
  if (typeof rawUrl !== "string" ||
      rawUrl.length < 1 ||
      rawUrl.length > 2048) {
    throw new Error("INVALID_IMAGE_URL");
  }

  const base = "https://media.example.org";
  let parsed;

  try {
    parsed = new URL(rawUrl, base + "/");
  } catch {
    throw new Error("INVALID_IMAGE_URL");
  }

  if (parsed.protocol !== "https:" ||
      parsed.origin !== base ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new Error("DISALLOWED_IMAGE_URL");
  }

  // Demo: in a real system, asset IDs may need signing/authorization.
  return parsed.href;
}

function setApprovedBackground(el, rawUrl) {
  const href = approvedImageUrl(rawUrl);

  // URL passed policy; quoted CSS string avoids breaking CSS grammar.
  el.style.backgroundImage =
    "url(" + cssDoubleQuotedString(href) + ")";
}
~~~

**Notes:**

- `new URL` performs **URL parsing/resolution**, not access control by itself.
- Comparing `origin` per contract blocks hostname tricks like `media.example.org.attacker.invalid`.
- Never use `startsWith("https://media.example.org")` on a raw string to check hosts.
- If the server later **fetches the URL** from the backend, evaluate SSRF, DNS/IP resolution, redirects, and network egress separately.
- The illustrative code uses `media.example.org` as a placeholder name, not a real service.
- Data URLs, `blob:`, or other schemes are outside this policy; never add them merely because browsers allow them.

## 12. URL Component Encoding Differs from CSS String Encoding

If a URL contains a user-supplied search value:

~~~javascript
const url = new URL(
  "/media/search",
  "https://media.example.org"
);
url.searchParams.set("q", userQuery);
~~~

`URLSearchParams` encodes data **for the query component context**. Never concatenate `"&q=" + userQuery` assuming CSS escaping later will fix the URL.

After constructing a valid URL:

~~~javascript
element.style.backgroundImage =
  "url(" +
  cssDoubleQuotedString(url.href) +
  ")";
~~~

Here there are **two separate layers**:

1. `URLSearchParams` handles the query value inside the URL.
2. `cssDoubleQuotedString` handles the URL string placed inside CSS `url(...)`.

Neither replaces **authorization** over the fetched content. Never apply `encodeURIComponent` to an **entire URL**, because it encodes the separators the browser needs to interpret the URL.

## 13. CSSOM: Avoid Concatenating Raw CSS Source When Possible

Browsers provide DOM/CSSOM APIs to manipulate styles as property/value pairs:

~~~javascript
const element = document.getElementById("preview");
element.style.color = "#123456";
element.style.marginTop = "12px";
~~~

This avoids manually writing `{`, `}`, `;`, selector names, and much of the grammar. However, **CSSOM is not a business filter**: a property accepting URLs can still receive an unapproved URL.

### 13.1. Use `classList` for UI Variants

~~~javascript
const STATES = Object.freeze({
  normal: "state-normal",
  warning: "state-warning",
  success: "state-success",
});

function setCardState(card, inputState) {
  if (!Object.hasOwn(STATES, inputState)) {
    throw new Error("INVALID_STATE");
  }

  card.classList.remove(
    "state-normal", "state-warning", "state-success"
  );
  card.classList.add(STATES[inputState]);
}
~~~

Here code owns the **class names and rules**, and the client picks only an enum. `classList.add` takes a class token rather than parsing an entire selector. If a token contains spaces, the DOM API throws; with a fixed literal mapping, that is controlled.

### 13.2. Do Not Equate Style APIs with Value Sanitization

~~~javascript
// ANTI-PATTERN if users can write arbitrary CSS properties/values:
element.style.cssText = userCssText;
~~~

`cssText` parses an entire **declaration list**. Accepting raw CSS widens user authority to alter arbitrary properties beyond requirements. Use allowlists and typed setters.

## 14. Stylesheet APIs: `insertRule` Still Accepts CSS Source

Some applications create rules dynamically:

~~~javascript
const sheet = document.styleSheets[0];
sheet.insertRule(
  ".item { color: #123456; }",
  sheet.cssRules.length
);
~~~

`insertRule` accepts **CSS rule text**, not a "safe parameterized style API." If untrusted strings are concatenated into the selector, value, or rule body, proper context and validation are needed.

### 14.1. Dynamic Identifier with Fixed Declarations

~~~javascript
function addHighlightRule(sheet, rawId) {
  if (typeof rawId !== "string" ||
      rawId.length < 1 || rawId.length > 80) {
    throw new Error("INVALID_ID");
  }

  const selector = "#" + CSS.escape(rawId);
  const rule = selector + " { outline: 2px solid #2563eb; }";

  sheet.insertRule(rule, sheet.cssRules.length);
}
~~~

Here **CSS structure and property/value are fixed**; only the ID is escaped. Never append raw `requestBody.declarations` into the rule.

### 14.2. `CSSStyleSheet.replaceSync` Is Also a CSS Source Sink

`replaceSync(cssSource)` or `<style>.textContent = cssSource` parses full CSS source. Even without `innerHTML`, CSS grammar injection can occur if `cssSource` is built with raw string concatenation.

## 15. CSS Custom Properties and `var()`: Deferred Sinks

CSS variables/custom properties might look like they only hold a harmless token string:

~~~css
.card {
  --user-choice: #1d4ed8;
  color: var(--user-choice);
}
~~~

However, the value in `--user-choice` can be **substituted into another property**. Therefore, **placing input in a custom property does not automatically encode it safely**.

### 15.1. The Final Usage Context Governs Policy

~~~css
.hero {
  background-image: var(--hero-image);
}
~~~

If input builds `--hero-image` and the final sink is `background-image`, it still needs **URL/image grammar and asset policy**. Do not treat `setProperty("--hero-image", value)` as a safety filter.

### 15.2. Restrict Property Names and Typed Values

~~~javascript
function setBrandColor(element, userColor) {
  const hex = validateColorValue(userColor);

  // Custom property name is an app-controlled literal.
  element.style.setProperty("--brand-color", hex);
}
~~~

If `--brand-color` is used exclusively in color-bearing properties inside trusted stylesheets, the hex policy constrains it. If the same variable is reused elsewhere, such as `content` or `background-image`, revisit the design.

### 15.3. CSS `@property` and Typed Custom Properties

Some browsers support declaring typed custom properties via CSS `@property`, e.g., requiring `<color>` syntax. This helps **constrain value types at the CSS engine**, yet browser support and semantics must be verified per deployment; never rely on it as the **sole validation layer** for business operations.

## 16. HTML `style` Attribute: Multiple Nested Parsers

HTML:

~~~html
<div style="color: #123456">...</div>
~~~

At least two layers operate here:

1. The HTML parser reads the **attribute value**.
2. The CSS parser interprets the **declaration list** inside the attribute.

If a server template builds HTML via concatenation:

~~~javascript
// ANTI-PATTERN: both HTML attribute and CSS are manipulated by a raw string.
const html =
  '<div style="color: ' + userColor + '">Preview</div>';
~~~

both the **HTML attribute and CSS property value** must be protected, not just HTML quotes.

### 16.1. Better Approach: DOM Style API

~~~javascript
const preview = document.createElement("div");
preview.textContent = "Preview";
preview.style.color = validateColorValue(userColor);
container.append(preview);
~~~

No manual HTML string construction, and no opening for users to inject extra attributes or CSS declarations.

### 16.2. If Server-Rendering HTML Is Mandatory

The server must:

1. Validate the CSS value per property contract (e.g., `^#[0-9A-Fa-f]{6}$`).
2. Build a **fixed declaration** from validated values.
3. HTML attribute-escape **the final result** when placing it into `style="..."`.
4. Never let clients change the property name or append raw `;` declarations.
5. Prefer a template engine with accurate HTML attribute context autoescaping.

**HTML encoding does not replace CSS validation.** A string may leave the HTML attribute intact yet carry extra CSS declarations if raw CSS values are accepted for the attribute.

## 17. `<style>` Element: HTML Raw-Text Boundary Risk

In server-generated HTML documents, `<style>` content is **HTML raw-text content**. Even when the CSS parser considers data to be inside a quoted CSS string, the HTML parser processes sequences closing the style element under **HTML's rules**, not CSS quote rules.

Example to avoid:

~~~javascript
// ANTI-PATTERN if dynamicText comes from an untrusted source.
const html =
  "<style>.user::after { content: \"" +
  dynamicText +
  "\"; }</style>";
~~~

A string prepared safely for a CSS string **is not automatically safe when embedded directly inside HTML `<style>`**. The HTML layer can close style raw-text at an eligible delimiter; you must design correctly for **both parsers**.

### 17.1. Preferred Alternatives

- Avoid placing user text in stylesheets whenever DOM `textContent` works.
- Build/deploy trusted stylesheets separately, selecting UI variants via classes/enums.
- If dynamic CSS is needed, use **CSSOM style properties** or trusted `insertRule` with context-right encoding per slot.
- Do not treat normal `HTML escape` inside `<style>` as a universal solution: HTML entities are not processed like normal HTML text in a raw-text context.
- When server-side CSS generation is required, serve it separately as `text/css` with appropriate URL, identifier, and string policies, avoiding nested HTML raw text.

### 17.2. DOM-Created `style.textContent` Still Hits the CSS Parser

`styleElement.textContent = cssSource` will not let `</style>` close an HTML tag because the string does not go through the HTML parser to create new elements, yet **CSS injection still occurs** if `cssSource` contains user-supplied grammar. Never infer safety in one parser from safety in another.

## 18. JavaScript Strings Containing CSS: Another Encoding Layer

If server code generates a `<script>` or JavaScript source containing a CSS string, layers can include:

~~~text
HTML parser
  -> JavaScript parser
  -> CSS parser
  -> URL parser (if url())
~~~

Anti-pattern example:

~~~javascript
// Simulates a template generating JavaScript source:
const jsSource =
  'document.querySelector(".card").style.cssText = "' +
  rawCssFromUser +
  '";';
~~~

Encoding raw data as a **JavaScript string literal** does not make arbitrary CSS properties safe; conversely, CSS escaping does not turn it into a JavaScript literal. If the script is embedded inside HTML, the `<script>` raw-text delimiter must also be protected.

### 18.1. Do Not Serialize JavaScript Source Manually

Prefer delivering data via a JSON API or context-aware framework bindings:

~~~javascript
const response = await fetch("/api/theme");
const theme = await response.json();

const color = validateColorValue(theme.color);
document.querySelector(".card").style.color = color;
~~~

JSON parsing does not execute CSS. After parsing, **you still must validate against the final CSS sink**.

### 18.2. Never Use `eval` or `Function`

CSS data never needs to enter `eval`, `new Function`, or dynamic template compilation. Keep data separate from code even when the UI is a theme editor.

## 19. Framework Bindings: React, Vue, and UI Libraries

Frameworks generally offer **style property bindings** or **class bindings** instead of forcing developers to concatenate HTML/CSS strings. This is preferred, yet **a framework cannot know the business policy of a URL, property name, or arbitrary CSS value**.

### 19.1. React: Style Object with Validated Values

~~~jsx
const COLOR_PALETTE = Object.freeze({
  primary: "#1D4ED8",
  success: "#166534",
  warning: "#C2410C",
});

function ProfileCard({ themeToken, displayName }) {
  const color = Object.hasOwn(COLOR_PALETTE, themeToken)
    ? COLOR_PALETTE[themeToken]
    : COLOR_PALETTE.primary;

  return (
    <div className="profile-card" style={{ color }}>
      <span>{displayName}</span>
    </div>
  );
}
~~~

- `displayName` renders as a text binding, not concatenated into CSS source.
- `themeToken` merely selects from a code-managed palette.
- `style` is an object with a fixed `color` property.
- Never let clients supply `style={{ ...requestBody }}` or raw `cssText`.

React escaping for text nodes/attributes does not automatically make all CSS values safe per business policy; if `backgroundImage` uses an unvalidated URL, URL checks are still needed.

### 19.2. Vue: Class Binding Is Better Than Raw Style Strings

~~~vue
<script setup>
import { computed } from "vue";

const props = defineProps({
  state: { type: String, required: true },
  label: { type: String, required: true }
});

const stateClasses = Object.freeze({
  normal: "state-normal",
  warning: "state-warning",
  success: "state-success",
});

const safeClass = computed(() =>
  Object.hasOwn(stateClasses, props.state)
    ? stateClasses[props.state]
    : stateClasses.normal
);
</script>

<template>
  <div class="status-card" :class="safeClass">
    {{ label }}
  </div>
</template>
~~~

`:class` picks from existing class tokens, while `{{ label }}` places text into a DOM text context. Never use `v-html` to render raw labels or insert arbitrary `<style>` strings.

### 19.3. APIs Carrying Risk with Untrusted Input

| API/Design | Issue |
| --- | --- |
| React `dangerouslySetInnerHTML` | Raw HTML may contain styles/source |
| Vue `v-html` | Raw HTML; requires HTML sanitizer and policy |
| CSS-in-JS template interpolation | Untrusted values can become CSS source |
| Arbitrary style object from API | Lets users pick properties beyond requirements |
| Dynamic stylesheet `replaceSync` | Parses full raw CSS source |
| Arbitrary user-chosen class names | Can affect selectors/state |
| SSR CSS string templates | Nested HTML/CSS parsing and sink-specific encoding |

Framework bindings **reduce string concatenation**, not remove constraints on arbitrary CSS input.

## 20. CSS-in-JS: Tagged Templates Are Not Automatic CSS Sanitizers

Some CSS-in-JS libraries use tagged templates with **dynamic interpolations**. If an interpolation receives raw CSS grammar chosen by a user, it can turn into unexpected declarations or functions.

### 20.1. Map Data to Known Tokens

~~~javascript
const COLORS = Object.freeze({
  blue: "#2563EB",
  green: "#15803D",
  amber: "#B45309",
});

function safeCssColor(input) {
  if (typeof input !== "string" ||
      !Object.hasOwn(COLORS, input)) {
    throw new Error("INVALID_COLOR_TOKEN");
  }
  return COLORS[input];
}
~~~

In CSS-in-JS, only interpolate `safeCssColor(token)` into a **code-defined value slot**, and still verify library version and compiler semantics. If there are only three themes, a class map is usually simpler.

### 20.2. Never Forward User Style Objects Directly

An object:

~~~json
{
  "position": "fixed",
  "top": "0",
  "left": "0",
  "width": "100vw",
  "height": "100vh",
  "zIndex": "999999"
}
~~~

can overlay controls and create UI redressing risks without containing any JavaScript. **Property allowlists are part of UI design authorization**, not just an escaping technique.

## 21. Attribute Selectors and Data Attributes

A selector can match an element by attribute:

~~~css
[data-category="security"]
~~~

If the attribute value is user-controlled, two safe approaches exist.

### 21.1. Avoid Selectors When You Already Have an Element Reference

~~~javascript
const card = document.getElementById("current-card");

card.dataset.category = userCategory;
card.classList.add("has-category");
~~~

`dataset.category` writes the attribute value via DOM APIs **without parsing it as a CSS selector or HTML source**. If another script later reads `dataset.category` to build a selector, protect it at that point of use.

### 21.2. If You Must Build a Selector: Quote the CSS String Context Properly

~~~javascript
function attributeEqualsSelector(name, value) {
  const ALLOWED = Object.freeze({
    category: "data-category",
    state: "data-state",
  });

  if (!Object.hasOwn(ALLOWED, name)) {
    throw new Error("INVALID_ATTRIBUTE_NAME");
  }

  return "[" +
    ALLOWED[name] +
    "=" +
    cssDoubleQuotedString(value) +
    "]";
}

const selector = attributeEqualsSelector(
  "category",
  userCategory
);

const nodes = document.querySelectorAll(selector);
~~~

The value inside the **quoted attribute selector string** uses proper CSS string serialization. The attribute name comes from an allowlist; inputs also need type/size validation and scoping over the matched elements.

### 21.3. `CSS.escape` or CSS String Encoder?

~~~javascript
// Identifier context: no quotes.
const identifierSelector =
  "#" + CSS.escape(userProvidedId);

// Quoted attribute string context: has quotes.
const attributeSelector =
  "[data-category=" +
  cssDoubleQuotedString(userCategory) +
  "]";
~~~

Never swap these two contexts merely because both appear inside `querySelector`. If you only need to read an attribute from a known element, do not build a new selector.

## 22. CSS `@import`, `@font-face`, and External Resources

CSS involves more than `background-image`. Other constructs can trigger browser resource loads:

~~~css
/* Syntax recognition only, not a recommended policy. */
@import url("/styles/extra.css");

@font-face {
  font-family: "AppFont";
  src: url("/fonts/app.woff2");
}
~~~

If an attacker controls full CSS source or URL values, they can steer where the browser sends requests per browser policy. In some scenarios, **CSS exfiltration** using selectors/conditions and network loads can leak information if the page holds sensitive data in DOM/attributes and resource policies are overly permissive.

### 22.1. Encoding Does Not Prohibit Network Access

A stylesheet with valid URLs can still load unintended resources:

- URL values require a scheme/origin/asset allowlist.
- Property names and at-rules must not be client-supplied arbitrarily.
- Never place secrets inside HTML attributes or DOM nodes observable by CSS selectors.
- CSP and network policies must match product requirements.
- Never treat CSS as a safe place for raw sensitive data simply because it "doesn't run JavaScript."

### 22.2. CSP as a Supporting Layer

Consider:

- `style-src`, and where supported `style-src-elem`/`style-src-attr` for stylesheets and inline styles.
- `img-src` for image-like resource requests.
- `font-src` for font resources.
- `connect-src` for certain script network requests; **does not automatically cover every CSS resource fetch**.
- `default-src` as fallback where defined by CSP.

**CSP is not a CSS encoder or sanitizer.** A misconfigured/broad policy still permits unwanted resource loads; a strict CSP still does not prevent a user from styling a misleading layout if arbitrary styles are allowed.

## 23. CSS Injection: UI Manipulation and Data Leakage

Attackers do not need JavaScript execution to cause harm. When allowed to author arbitrary CSS, they can:

- Hide notices, logout buttons, or warnings.
- Create overlays, reposition controls, and mimic trusted UI.
- Make one form look like another input field.
- Trigger network loads to external domains.
- Under specific conditions, use CSS selectors and resource loads to infer data from DOM attributes.
- Create heavy selectors/rules consuming browser resources.

### 23.1. Not Every CSS Injection Can Steal Secrets

Whether CSS-based exfiltration works depends on **how sensitive data sits in the DOM**, the browser security model, CSP, cross-origin restrictions, and permitted CSS features. CSS cannot arbitrarily read every input value or cookie. Still, if attacker-controlled full CSS source renders on a page holding private data, treat it as a significant trust boundary.

### 23.2. Keep Secrets Out of the DOM and Attributes

Never put access tokens, private keys, or sensitive data not meant for display inside HTML `data-*` attributes. Style selectors can interact with DOM properties/attributes in ways developers do not anticipate.

## 24. CSS Sanitization: When User-Authored CSS Must Be Accepted

Some legitimate features let customers enter CSS: landing page builders, email editors, website theming, or WYSIWYG editors. Here the input is a **mini language**, not a single value.

**A CSS encoder cannot turn an entire untrusted stylesheet into a safe stylesheet** with a single generic escape. You must define a CSS subset or isolate the rendering surface.

### 24.1. Policy for a Restricted Editor

~~~text
Properties:
  color
  background-color
  font-size
  border-radius

Value domains:
  color: approved hex colors
  font-size: 10..24 px
  border-radius: 0..16 px

Selectors:
  fixed .user-content descendants

At-rules:
  none

URLs:
  none

Custom properties:
  none
~~~

An editor does not need the full CSS language to satisfy basic theming needs.

### 24.2. Parser + AST + Allowlist, Not Regex Source Filtering

Systems can parse CSS into an AST, retain only selectors/declarations/value nodes allowed by policy, and re-serialize with a **trusted CSS serializer**. Regexes stripping strings resembling `url(...)` fail on comments, escapes, nested functions, and CSS tokenization.

**A CSS parser is not a sanitizer by default.** It only understands structure; the security policy must still be defined and enforced.

### 24.3. CSS Inside an HTML Sanitizer

If a product accepts rich HTML with `style`, the sanitizer must support **both an HTML elements/attributes policy and a CSS property/value policy**. HTML escaping after input does not mean inline CSS has been properly restricted.

### 24.4. Sandboxes Do Not Replace Policy

A preview iframe with `sandbox`, CSP, and origin separation can reduce the impact of untrusted markup/styles. Yet CSS can still alter the preview area's UI or load resources if policy allows. At publish time, enforce a policy no looser than preview.

## 25. CSS as an Output Sink: Server-Side Rendering and Template Engines

~~~python
# ANTI-PATTERN: raw input concatenated into inline style.
html = '<p style="color:' + user_color + '">Xin chào</p>'
~~~

Input can introduce multiple CSS declarations or cause issues at the HTML attribute boundary.

### 25.1. Templates Should Only Select Known Classes

~~~python
THEME_CLASS = {
    "primary": "theme-primary",
    "success": "theme-success",
    "warning": "theme-warning",
}

def render_theme_token(theme: str) -> str:
    if type(theme) is not str or theme not in THEME_CLASS:
        raise ValueError("Invalid theme")
    return THEME_CLASS[theme]
~~~

Template render:

~~~html
<p class="{{ theme_class }}">Xin chào</p>
~~~

`theme_class` comes from `render_theme_token`, and the template engine has **autoescaping suitable for HTML attribute context**. Template syntax is illustrative; never assume `{{...}}` is safe across all engines/configs.

### 25.2. Python Has No Generic CSS Encoder in the Stdlib

`html.escape` serves HTML text/attribute contexts, not CSS strings or identifiers. `urllib.parse.quote` serves URL percent encoding, not CSS escaping. Prefer **fixed CSS templates with typed values** or a verified CSS serialization library.

### 25.3. When Building Standalone CSS

~~~python
THEME_HEX = {
    "ocean": "#1D4ED8",
    "forest": "#166534",
}

def build_theme_css(theme: str) -> str:
    if type(theme) is not str or theme not in THEME_HEX:
        raise ValueError("Invalid theme")

    color = THEME_HEX[theme]
    return (
        ".profile-card {\n"
        "  color: " + color + ";\n"
        "}"
    )
~~~

The code creates a **fixed structure**, inserting only values from the palette. It never accepts raw CSS declarations or selectors from requests.

## 26. Java/OWASP Encoder: Choosing the Right Context Encoder

In server-side Java, a dedicated output encoding library such as **OWASP Java Encoder** can be used. When implementing, verify API names and semantics in your **pinned version**.

~~~java
import org.owasp.encoder.Encode;

public final class CssContentExample {
    public static String createRule(String input) {
        if (input == null || input.length() > 200) {
            throw new IllegalArgumentException("Invalid text");
        }

        String encoded = Encode.forCssString(input);

        return ".badge::after { content: \"" +
               encoded +
               "\"; }";
    }
}
~~~

### 26.1. Do Not Confuse `forCssString` and `forHtmlAttribute`

`Encode.forCssString` is for CSS string slots per the library's contract. It does not replace `Encode.forHtmlAttribute` if a CSS rule is embedded inside an HTML attribute. Nor does it validate property names, URL destinations, or authorization.

### 26.2. An Encoded CSS String Is Not Automatically Safe in HTML Raw Text

Never embed dynamic CSS inside `<style>... </style>` while ignoring HTML raw-text closing. Consider external `text/css` responses, DOM/CSSOM APIs, or a renderer built for the full parser chain.

## 27. CSS in SVG, Email, and Rendered Documents

CSS appears in environments beyond standard HTML pages:

- SVG `style` attributes and `<style>`.
- HTML email clients with their own sanitizers/renderers.
- PDF/HTML-to-PDF engines capable of fetching assets.
- Browser extensions and embedded WebViews.
- Server-side screenshots/renderers with network and file access.

### 27.1. SVG: More Than Just CSS

SVG contains XML elements/attributes, CSS, URL references, and potentially active content depending on how it is displayed. **CSS encoding does not make SVG safe**; XML/SVG sanitization, a resource-loading policy, and careful rendering choices are required.

### 27.2. HTML-to-PDF: Server-Side Resource Loading

An HTML-to-PDF renderer may load CSS URLs or fonts **on the server side**, unlike a user's browser. This creates SSRF or file-access risks when raw HTML/CSS source is untrusted. Enforce sandboxing, URL/resource allowlists, network egress limits, time/memory caps, and output validation.

### 27.3. Email Clients Vary

Never assume sanitizers behave identically across email clients. When generating HTML emails with user-selected themes, use fixed templates/values and test target clients rather than opening up arbitrary CSS source.

## 28. Encoding Order: Multiple Contexts, Multiple Steps

**Which parser sees the data first?**

| Final Sink | Defense Chain |
| --- | --- |
| `document.getElementById(id)` | Validate ID; no CSS escape needed |
| `querySelector("#" + id)` | Validate + `CSS.escape(id)` |
| `.style.color` | Validate color grammar/palette; assign property |
| `.style.backgroundImage` | Authorize/validate URL + CSS string serialize inside `url()` |
| CSS `content: "..."` | CSS string serializer + trusted rule structure |
| HTML `style="color:..."` | Validate color, fixed declaration, HTML attribute escape on serialization |
| Server HTML `<style>` | Avoid dynamic CSS in raw text; if mandatory, design for HTML+CSS grammar |
| CSS stored in DB then rendered | Validate/encode at the sink, do not trust "escaped when saved" |
| CSS value in JavaScript source | Avoid generating source; otherwise handle JS+HTML+CSS boundaries |
| User-authored stylesheet | CSS parser+sanitizer/allowlist + sandbox, not just an encoder |

### 28.1. "Encode Then Decode" Destroys the Boundary

~~~text
User input
  -> CSS escape
  -> CSS unescape to "display properly"
  -> concatenate raw into style attribute
~~~

If a decoder restores data to a state capable of closing a token, prior escaping loses effect. Encode **close to the sink**, and never decode right before parsing.

### 28.2. Double Encoding Can Corrupt Data

An input `a:b` encoded into a valid CSS identifier and then encoded a second time can cause a selector to look up a **different name**. Backslashes compound the error. Track **which context** data was encoded for, avoiding passing a generic "safe string" through multiple helpers.

### 28.3. Encoding Differs from Normalization/Canonicalization

Unicode normalization may belong to business identifier policy. CSS escaping is **output serialization**, and should not unintentionally alter semantic identity. When normalizing, follow a published policy and check authorization on the canonical value.

## 29. Prioritize Input Validation + Typed DOM APIs + Output Encoding

A pipeline can be structured as:

~~~mermaid
flowchart TD
    A["Untrusted theme API"] --> B["Schema: token, color, asset ID"]
    B --> C["Authorization + resource ownership"]
    C --> D["Map token to fixed class/property"]
    D --> E{"CSS sink?"}
    E -->|Selector identifier| F["CSS.escape"]
    E -->|CSS string| G["CSS quoted string encoder"]
    E -->|Color/number| H["Typed allowlist + style API"]
    E -->|URL| I["Trusted URL/asset policy + CSS serialization"]
    F --> J["Browser CSS parser"]
    G --> J
    H --> J
    I --> J
    K["Outer HTML/JS context"] -. "Must protect separately" .-> J
~~~

**Defense in depth** does not mean "stack as many encodings as possible," but rather separating **input semantics, authorization, grammar, and output sinks**.

## 30. Testing: Input Classes to Exercise

| Input Class | Example Value | Objective |
| --- | --- | --- |
| CSS selector punctuation | `a:b.c` | `CSS.escape` preserves literal ID |
| Leading digit | `2026-report` | Identifier serialization |
| Leading hyphen/digit | `-1report` | CSS identifier grammar |
| Whitespace | `a b` | Does not become a descendant selector |
| Comma | `a,b` | Does not become a selector list |
| Quotes | `a"b` | CSS string quoting |
| Backslash | `a\\b` | Avoid escape confusion |
| Newline / CR | Line breaks | CSS string hex escaping |
| Comment delimiters | `/* test */` | Does not turn text into CSS comments |
| Declaration delimiters | `; color: red` | Adds no new declaration |
| Rule braces | `} {` | Adds no new CSS rule |
| URL syntax | `url(...)` | String data never triggers resource load |
| CSS function tokens | `var(--x)`, `calc(...)` | Reject if disallowed by property policy |
| URL scheme | `javascript:...`, `data:...` | Reject when disallowed by scheme policy |
| Relative URL | `/assets/x.svg` | Resolve against trusted origin |
| Long input | String exceeding limit | Reject before parser/DOM mutation |
| NUL | U+0000 | Replace/reject per policy |
| Unicode | Diacritics, emoji | Preserves semantics and renders accurately |
| Invalid UTF surrogate | Unpaired surrogate | Reject/normalize per encoding contract |
| HTML closing delimiter | `</style>` | Protects HTML raw-text boundary |
| HTML attribute quote | `" onload="...` | Avoid raw HTML concatenation |
| Nested encoding | Backslashes/hex-like text | No erroneous double decode/encode |
| CSS custom property | `--x: url(...)` | Does not open arbitrary properties/values |
| CSS at-rule | `@import` | Never accepts full rule source |
| Browser differences | Multiple engines/versions | Test parsing, compatibility, and CSP |

Examples are for **testing parser boundaries in a controlled environment**, without needing to trigger external resource requests against real infrastructure.

## 31. Unit Test: CSS String Serializer

Node.js example with `node:test`, assuming `cssDoubleQuotedString` is exported from the module:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("CSS quoted string escapes quote and backslash", () => {
  const input = 'a"b\\c';
  const encoded = cssDoubleQuotedString(input);

  assert.equal(encoded.startsWith('"'), true);
  assert.equal(encoded.endsWith('"'), true);
  assert.equal(encoded.includes('\\"'), true);
  assert.equal(encoded.includes('\\\\'), true);
});

test("CSS quoted string encodes newlines", () => {
  const encoded = cssDoubleQuotedString("one\ntwo");

  assert.equal(encoded.includes("\n"), false);
  assert.equal(encoded.includes("\\a "), true);
});

test("CSS quoted string bounds input", () => {
  assert.throws(
    () => cssDoubleQuotedString("a".repeat(201)),
    /INVALID_CSS_TEXT/
  );
});

test("CSS quoted string does not emit raw declaration tail", () => {
  const encoded = cssDoubleQuotedString('"; color: red; /*');

  assert.equal(encoded.includes('"; color: red'), false);
  assert.equal(encoded.includes('\\"'), true);
});
~~~

These assertions check only a few byte-level invariants and **are not enough to prove the CSS parser handles every Unicode input**. Browser integration tests are required where the output is actually used. Test code is illustrative and was not executed during lesson authoring.

### 31.1. Testing Helpers with Spec Vectors

If you must implement a CSS serializer yourself, test edge cases from CSS tokenizer/serializer rules: hex-digit follow-ups, control characters, NUL, quotes, backslashes, Unicode, lone surrogates, and browser parsing. Using a verified library is usually better than writing your own.

## 32. Browser Integration Test: Selector and String Injection Boundaries

Playwright Test example; assumes helpers are declared/imported in the test:

~~~javascript
import { test, expect } from "@playwright/test";

test("CSS.escape selects literal IDs", async ({ page }) => {
  await page.setContent(
    '<div id="a:b.c">Đúng phần tử</div>' +
    '<div id="other">Phần tử khác</div>'
  );

  const text = await page.evaluate(() => {
    const id = "a:b.c";
    const target = document.querySelector(
      "#" + CSS.escape(id)
    );
    return target?.textContent;
  });

  expect(text).toBe("Đúng phần tử");
});

test("encoded CSS content cannot add a declaration", async ({ page }) => {
  await page.setContent(
    '<div class="chip">Nhãn</div>'
  );

  const color = await page.evaluate(() => {
    function cssText(value) {
      let result = '"';

      for (const char of value) {
        const cp = char.codePointAt(0);
        if (char === '"' || char === "\\") {
          result += "\\" + char;
        } else if (cp < 0x20) {
          result += "\\" + cp.toString(16) + " ";
        } else {
          result += char;
        }
      }
      return result + '"';
    }

    const injectedText = '"; color: red; /*';
    const style = document.createElement("style");
    style.textContent =
      ".chip { color: rgb(0, 0, 255); }" +
      ".chip::after { content: " +
      cssText(injectedText) +
      "; }";
    document.head.append(style);

    const chip = document.querySelector(".chip");
    return getComputedStyle(chip).color;
  });

  expect(color).toBe("rgb(0, 0, 255)");
});
~~~

The test illustrates the principle: data stays **inside the CSS string**, never becoming a declaration that alters `color`. When benchmarking malicious CSS payloads, run only inside an **isolated test page**, never attached to live app sessions.

### 32.1. Checking Network Resources

If the application permits background URLs, tests should check network policy, intercept requests via test routing, and assert none are sent to unauthorized external origins. You do not need a real external domain to prove leakage.

### 32.2. Checking DOM, Computed Styles, and Stylesheets

HTML snapshots are not enough: CSS parsing can produce unexpected behavior. Check:

- `querySelector` picks the right element without throwing syntax errors.
- CSS rules preserve expected declarations.
- No new rules appear outside trusted templates.
- No unauthorized external requests occur.
- CSS variables obey their contract.
- CSP violations are observed per policy.
- Unicode and special characters display accurately.

## 33. Case Study: Multi-Tenant Theme Editor

A learning platform lets each tenant customize the appearance of its report page. Admins can pick colors, logos, and card states. The initial design accepted:

~~~json
{
  "selector": "#adminPanel",
  "css": "position:fixed; z-index:999999; ...",
  "backgroundUrl": "https://unapproved.example/image.png"
}
~~~

The backend stored the raw strings and the frontend concatenated them into `<style>`.

### 33.1. Flaws in the Initial Design

1. A tenant-chosen `selector` can target controls outside the theme panel.
2. `css` is an entire declaration list, capable of obscuring UI or loading external resources.
3. `backgroundUrl` can load assets outside the allowlist.
4. No tenant ownership checks exist on logo/background assets.
5. Styles are embedded directly inside HTML `<style>`, risking nested parser issues.
6. Preview or HTML-to-PDF renderers have different resource-loading policies than browsers.
7. Stored themes can later render for other users (**second-order injection**).
8. Raw CSS can unintentionally appear in logs or error payloads.

### 33.2. Redesigned API

The client sends only typed business data:

~~~json
{
  "theme": "ocean",
  "accent_color": "#1D4ED8",
  "logo_asset_id": "asset_123",
  "card_spacing_px": 12
}
~~~

Backend:

1. Authenticate actor and verify `MANAGE_TENANT_THEME` permission.
2. Scope tenant ID from the authenticated context, never trusting `tenant_id` in the body.
3. Validate `theme` enum and hex color format.
4. Validate spacing is an integer within bounds.
5. Resolve `logo_asset_id` within authorized tenant assets.
6. Persist **typed config**, never raw stylesheet source.
7. Return approved asset URL or asset ID.
8. Frontend applies classes/`style.setProperty` on fixed properties.
9. CSP restricts style/image/font origins per deployment.
10. Render HTML, email, and PDF through separate adapters, each maintaining its output context policy.

### 33.3. Protection Flow

~~~mermaid
flowchart TD
    A["Tenant admin theme request"] --> B["Authenticate + permission"]
    B --> C["Typed schema, enum, hex, integer"]
    C --> D["Validate asset ownership"]
    D --> E["Persist typed theme config"]
    E --> F["Frontend class/style binding"]
    F --> G["Trusted CSS properties & CSSOM"]
    E --> H["PDF/email renderer with separate policy"]
    I["Raw CSS, selector, external URL"] -. "Rejected" .-> C
    J["CSP, resource restrictions, audit"] -.-> G
    J -.-> H
~~~

### 33.4. Acceptance Criteria

- Tenant A cannot modify or reference Tenant B's logo.
- Unauthorized actors cannot update themes.
- Invalid theme tokens, raw CSS, or selector fields are rejected.
- `accent_color` accepts only the published grammar.
- Inputs with `;`, `}`, or `url()` never become new declarations.
- Clients cannot expand the scope of application CSS selectors.
- URL/resource loads occur only from permitted origins.
- No active content is embedded in HTML/`<style>` via raw strings.
- PDF/email renderers do not fetch arbitrary network/OS file URLs.
- Previously stored legacy themes are revalidated at render/migration.
- Logging/metrics contain no raw secrets and resist log injection.
- Regression tests run whenever browser/CSS libraries/sanitizers are upgraded.

## 34. Common Misconceptions

**"CSS.escape makes all CSS data safe."** No. It is for **CSS identifiers**, not arbitrary property values, strings, URLs, or rules.

**"HTML escaping is enough for the `style` attribute."** No. CSS declaration/value parsing has its own boundary.

**"A CSS string encoder allows users to choose property names."** No. Property names and property grammars require allowlists/validation.

**"A CSS string in a `style` element is safe because quotes were escaped."** No. The HTML raw-text parser still has its own delimiter.

**"CSS injection always executes JavaScript."** No. Typical risks are layout tampering, resource loads, and side channels; HTML embedding can introduce separate XSS.

**"CSS has no JavaScript so it has no impact."** False. Styles can spoof UI and trigger network requests.

**"`setProperty` automatically sanitizes all input."** It is a structured API; it does not check business permissions or URL origins.

**"`style.cssText` is like `style.color`."** No. `cssText` parses a declaration list, granting much broader control.

**"Once a URL is CSS-escaped, its origin is safe."** No. CSS quoting and URL allowlisting are independent.

**"Just check if the URL `startsWith` a trusted host."** Raw prefixes are easily tricked; parse the URL and compare origin/scheme.

**"`encodeURIComponent` for the entire URL is best."** No. It is for components; applying it broadly breaks separators/schemes.

**"CSS variables are always harmless text."** No. `var()` substitutes tokens into the final value.

**"User class tokens need no checks."** They can affect UI state or component logic.

**"A CSS parser is naturally a sanitizer."** No. Parsers understand ASTs; sanitizers require security policies.

**"A regex stripping `url(...)` filters CSS safely."** No. CSS grammar includes escapes, comments, and nested constructs.

**"CSP replaces output encoding."** No. CSP is defense in depth.

**"`CSS.escape` exists in every Node.js runtime."** Never assume so; check your runtime or polyfill.

**"Frameworks protect every CSS interpolation."** No. Frameworks cannot enforce business scope on arbitrary URLs or properties.

**"Sanitizing when saving to the DB is enough."** No. Stored data can flow to many different output sinks.

**"Double encoding always increases safety."** No. It can corrupt identifiers and break parsing.

**"CSS injection only affects one tenant."** Not if shared styles/caches or admin UIs render the same stylesheet.

**"A color regex protects all CSS properties."** It only suits the color contract.

**"A sandboxed iframe eliminates the need to restrict URLs."** No. Sandboxing, CSP, and resource policies address different layers.

## 35. Code Review Checklist — CSS Encoder

1. Is the output sink an identifier, string, URL, property, declaration, or stylesheet?
2. Does data come from a request, DB, webhook, upload, AI, or trusted config?
3. Can CSS output be avoided entirely via `textContent`, `classList`, or DOM style APIs?
4. Do dynamic ID/class selectors call `CSS.escape` strictly on the identifier part?
5. When looking up by ID, can `getElementById` replace building a selector?
6. Do ID/class tokens enforce type, length, and non-empty constraints?
7. Are full selectors/rules accepted from users when only an identifier is needed?
8. Does the quoted CSS string encoder handle quotes, backslashes, controls, and hex terminators?
9. Are hex escapes tested when the next character is a hex digit?
10. Are NUL, Unicode, and malformed surrogates governed by a clear policy?
11. Are dynamic CSS property names restricted by an allowlist?
12. Do CSS values enforce property-specific grammar/schema?
13. Are colors validated via explicit palette or hex rules?
14. Do lengths/spacings accept numbers and let code append the unit?
15. Do CSS `url()` values enforce URL scheme/origin/asset policies?
16. Are URL query components encoded with a URL parser/`URLSearchParams`?
17. Can unauthorized image/font/import loads or server-side fetches occur?
18. Are CSS custom properties validated against the final sink consuming `var()`?
19. Are raw `cssText`, dynamic `replaceSync`, and full rule sources avoided?
20. If `insertRule` is used, are selectors and declarations restricted/encoded?
21. Does an HTML `style` attribute enforce both CSS policy and separate HTML attribute encoding?
22. Is the `<style>` HTML raw-text boundary evaluated?
23. Do JavaScript/HTML strings containing CSS avoid nested interpolation?
24. Do SSR/template engines use HTML autoescaping and typed CSS configs?
25. Do React/Vue/CSS-in-JS map only to trusted properties/values?
26. Do SVG/email/PDF renderers enforce separate output/resource policies?
27. Does any CSS sanitizer use AST/selector/property/value allowlists?
28. Are CSP `style-src`, `img-src`, and `font-src` appropriate and never treated as sanitizers?
29. Is sensitive data kept out of DOM attributes observable by CSS selectors?
30. Are multi-tenant asset IDs and theme permissions enforced?
31. Are stored configs revalidated at render/migration?
32. Are there browser tests for CSS parsing, computed styles, and unauthorized requests?
33. Are HTML, CSS, and URL contexts tested separately?
34. Are client permissions, CSP, and third-party renderers tested?
35. Are bounds enforced on request/style size, rule count, and selector complexity?
36. Do logging/audits record trusted actor/tenant with field encoding/retention?
37. Do regression tests run after browser, runtime, or CSS library upgrades?
38. Are unsupported values rejected rather than parsed permissively?

## 36. Practice Exercises

### Exercise 1 — `CSS.escape` in the Right Context

~~~javascript
const selector = "#" + userId;
document.querySelector(selector);
~~~

**Task:** Apply `CSS.escape(userId)`, check type/length/non-empty; explain when `getElementById` is better.

### Exercise 2 — CSS String Literal

An app renders a nickname using `content: "..."` by concatenating raw text into a stylesheet.

**Task:** Identify the CSS string boundary; handle quotes, backslashes, newlines, NUL, and hex escapes. Propose `textContent` if a pseudo-element is unnecessary.

### Exercise 3 — CSS Property Value

A theme editor accepts freeform `background-color` and `font-size`.

**Task:** Design a value schema with a hex palette and integer `px` range; explain why a generic CSS string encoder cannot be used.

### Exercise 4 — CSS `url()`

The backend lets users enter a logo URL and concatenates it into `background-image: url(...)`.

**Task:** Define a URL scheme/origin/asset allowlist, query encoding, and quoted CSS serialization. Distinguish browser fetching from SSRF when the backend fetches directly.

### Exercise 5 — `style` Attribute and `<style>` Element

Two templates insert input into `style="..."` and `<style>...</style>`.

**Task:** List the parser boundaries and replace with DOM/CSSOM or a standalone CSS file.

### Exercise 6 — CSS Custom Properties

A team claims "putting user input into `--x` keeps it purely as data."

**Task:** Show how `var(--x)` substitutes into another sink; propose field/value constraints matching final usage.

### Exercise 7 — CSS-in-JS

A React app passes `style={apiResponse.style}`.

**Task:** Replace with a theme enum, fixed properties, typed values, and tests preventing unintended UI overlays.

### Exercise 8 — CSS Sanitizer

A rich-text editor lets users write full CSS; the team plans to strip `url(...)` with regex.

**Task:** Explain why regex filtering fails; design a CSS AST sanitizer/allowlisted subset and isolated preview.

### Exercise 9 — CSP and Network Policy

CSS is allowed to make background image requests to an unapproved origin.

**Task:** Distinguish CSS encoding from URL authorization, build network-isolation tests, and configure CSP defense in depth.

### Exercise 10 — Multi-Tenant Theme

Tenant A tries to reference Tenant B's logo asset in its theme.

**Task:** Design actor/tenant authorization, asset ID validation, typed theme storage, class binding, output encoding, and auditing.

## 37. Summary

A **CSS encoder** is not a single function replacing every special character. CSS has **distinct syntactic contexts**: identifiers, quoted strings, property names, property values, URL tokens, declaration lists, and whole stylesheets. `CSS.escape()` suits **CSS identifiers** when constructing selectors, yet is not a general sanitizer for CSS or HTML.

For **CSS strings**, use a serializer handling quotes, backslashes, newlines, control characters, and hex escape terminators. For **property values**, enforce domain schemas/allowlists: palettes/hex for colors, integers + fixed units for spacing, and validated asset URLs for background images. For **full CSS source**, no single encoder exists: use trusted templates, a CSS parser+sanitizer for a chosen subset, or isolate previews. DOM `textContent`, `classList`, and typed `style` operations are usually far easier to audit than raw CSS string concatenation.

When CSS crosses HTML `style` attributes, `<style>` raw text, JavaScript source, CSS-in-JS, SVG, email, or PDF renderers, each **parser boundary** must be evaluated independently. CSS string escaping does not replace HTML attribute encoding, URL validation, authorization, or CSP. In multi-tenant systems, theme and asset permissions must still bind to actor/tenant. The guiding principle across the injection prevention module holds here too: **keep untrusted data as data in the exact context, never allowing it to seize syntax control or expand the application's scope of action.**
