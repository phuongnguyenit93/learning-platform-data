# Avoid Wrong-Context Encoding: Putting Data into the Right Output Context

## 1. Why Can "Already Escaped" Still Be Vulnerable to Injection?

**Output encoding** is the process of representing a data value with characters suitable so that **the receiving parser does not interpret that value as control syntax**. For example, to display `<` inside HTML text, the renderer must create a text node or emit an appropriate representation such as `&lt;` instead of letting the browser treat it as the start of a tag.

**Context** is the exact position where data is placed inside a language: HTML text, HTML attributes, JavaScript strings, URL values, CSS declarations, JSON, XML, SQL, and many others. Each parser interprets quotes, backslashes, special characters, and decoding sequences **differently**.

A **wrong-context encoding** bug occurs when a value is processed with a mechanism meant for **context A**, yet placed into **context B**. Saying "this string is already HTML-escaped" does not prove it is safe inside JavaScript source, a navigation URL, CSS source, a SQL expression, or an HTML attribute name.

Simple example:

```js
const userText = "<b>Xin chào</b>";

// Right if the goal is displaying literal text:
element.textContent = userText;

// Wrong if intending to display plain text:
element.innerHTML = userText;
```

With `textContent`, the browser creates text content without interpreting the string as HTML. With `innerHTML`, the exact same string enters the **HTML parser** and can become markup. The issue here is not that the data contains `<`, but **which API sink and parser the application hands control to**.

The lesson **"Avoid Wrong-Context Encoding"** belongs to the **Output encoding** chapter of the **Injection Prevention** module; it teaches how to maintain data/syntax boundaries for XSS and HTML injection while distinguishing output encoding from defenses for SQL/NoSQL, OS commands, LDAP, XPath, templates, and prompt injection.

### Learning Objectives

After this lesson, readers can:

1. Identify the **actual** context data enters, including across multiple sequential parsers.
2. Choose **`textContent`/autoescaping templates** for HTML text and matching rules for HTML attributes.
3. Distinguish **URL component encoding** from scheme/origin checks and HTML attribute encoding.
4. Avoid inserting data into **inline JavaScript, event handlers, CSS source, HTML comments, and tag/attribute names**.
5. Understand why `JSON.stringify` alone is insufficient when JSON is embedded directly inside HTML `<script>`.
6. Avoid double encoding, double decoding, and second-order XSS from stored data.
7. Combine validation, output encoding, HTML sanitization, CSP, and Trusted Types in their proper roles.
8. Design tests proving payloads stay **text/literal values** at the actual render point.

## 2. To Encode Properly, Know Which Parsers Are Involved

A request submitting a display name might travel through these steps:

```mermaid
flowchart TD
    A["Request: untrusted value"] --> B["Type/length validation and authorization"]
    B --> C["Storage: canonical domain data"]
    C --> D{"Output sink?"}
    D -->|"HTML text"| E["Template auto-escape or textContent"]
    D -->|"HTML attribute"| F["Attribute API / quoted attribute encoding"]
    D -->|"URL"| G["Validate URL + encode component"]
    D -->|"JavaScript"| H["Avoid inline code; appropriate JSON serialization"]
    D -->|"CSS"| I["Fixed property + typed/allowlisted value"]
    E --> J["Browser HTML / DOM"]
    F --> J
    G --> J
    H --> J
    I --> J
```

Data can cross **multiple nested languages**. Examples:

```text
HTTP JSON response
    -> JavaScript object
    -> template builder
    -> HTML attribute
    -> URL navigation

or

Server-side HTML template
    -> <script> raw-text HTML context
    -> JavaScript parser
    -> JS string
    -> DOM innerHTML (HTML parser once again)
```

An encoding suited only to the first parser may leave the next parser unprotected. Therefore, **keep data typed**, avoid unnecessary source-string parsers, and **defend at the final sink**.

### Three Questions Before Outputting

1. **Which API does the data enter?** `textContent`, `setAttribute`, `href`, `innerHTML`, `eval`, `style.cssText`, or a server template?
2. **Which parser actually interprets it?** HTML tokenizer, JavaScript engine, URL parser, CSS parser, or SQL parser?
3. **What is its business meaning?** Literal text, verified URL, pixel count, choice enum, or HTML allowed a small tag subset?

If the answer is **"an arbitrary string concatenated into another language's source,"** look for a typed/structured API instead of writing a generic escaper.

## 3. Output Context and Defense Map

| Output Context | Preferred API or Mechanism | Common Mistake |
| --- | --- | --- |
| HTML text node | `textContent`, `createTextNode`, template auto-escape | Concatenating into `innerHTML` |
| Ordinary HTML attribute value | DOM API with **fixed attribute name**, template quotes + escape | Concatenating attribute name/value into HTML |
| URL query parameter | `URL` + `URLSearchParams` / `encodeURIComponent` on component | Putting raw input into URL then into HTML |
| Navigation URL `href`/`src` | Parse, restrict scheme/origin/path, use DOM property | Only HTML-escaping `javascript:...` |
| JavaScript data | External JSON endpoint + `JSON.parse`, or safe data binding | Interpolating into `<script>` source |
| CSS property value | Fixed property, typed/allowlisted value | Concatenating input into `style` or `<style>` source |
| CSS selector identifier | Selector API or `CSS.escape` strictly in identifier context | Using `CSS.escape` to "sanitize" arbitrary CSS values |
| HTML rich content | Strictly configured HTML sanitizer + safe DOM sink | HTML escaping strips markup, or rendering raw HTML |
| Event-handler attribute | `addEventListener` with code-defined function | `onclick="...rawInput..."` |
| JSON HTTP response | JSON serializer + `Content-Type: application/json` | Concatenating JSON manually or serving as HTML |
| SQL/NoSQL query | Bind parameters, typed query builders | Using HTML encoder to "sanitize SQL" |
| OS process | Fixed executable + argument array | Using URL/HTML escaping then joining shell command |
| CSV/spreadsheet cell | CSV serialization + formula policy | Only HTML escaping or only CSV quoting |
| Log/terminal | Structured logging + neutralize control chars in viewer | Believing HTML encoding suffices for terminals |

**Warning:** this table shows how to choose **per-context mechanisms**. A single operation may cross multiple contexts—especially URLs printed in HTML attributes or JSON embedded in HTML. Design the data flow so **no parser sees unintended syntax**, rather than stacking encoders randomly.

## 4. HTML Text Context: Encode So Characters Stay Characters

HTML text sits between element tags:

```html
<p>Displayed content goes here</p>
```

When writing HTML strings on the server, characters like `&` and `<` must be represented so the HTML tokenizer does not treat them as unintended entities or markup. Autoescaping templates normally handle this.

Example text a user wants displayed verbatim:

```text
Tôi thích <code> & "ký hiệu"
```

When properly represented in HTML source, the browser displays the exact original characters without creating a new `code` element.

### 4.1. Safe DOM Sink: `textContent`

```js
const label = document.querySelector("#comment");
const input = '<img src=x onerror=alert(1)>';

label.textContent = input;
```

`textContent` does not parse `input` as HTML. This property is vital for data from APIs, WebSockets, databases, user profiles, or AI model outputs.

### 4.2. Building DOM Structure with Node APIs

```js
function renderComment(container, author, body) {
  const article = document.createElement("article");
  const heading = document.createElement("h3");
  const paragraph = document.createElement("p");

  heading.textContent = author;
  paragraph.textContent = body;

  article.append(heading, paragraph);
  container.replaceChildren(article);
}
```

Fixed markup is created by code; `author` and `body` become text only. Never run `htmlEscape` before assigning `textContent`: pre-encoding `<` to `&lt;` shows literal `&lt;` to the user because `textContent` does not decode HTML entities.

### 4.3. Server Template Autoescaping

EJS example:

```ejs
<p><%= user.displayName %></p>
```

In EJS, `<%= ... %>` produces HTML-escaped output per library defaults; `<%- ... %>` renders **unescaped HTML** and is unsuitable for untrusted text.

**Never infer full context-aware escaping across a template engine** just because it has autoescaping. Check the exact position: HTML text differs from URLs, JavaScript in `<script>`, CSS, and event-handler attributes. Best of all, never interpolate data into those dangerous contexts.

## 5. HTML Attribute Context: Fix Names and Quote Values

HTML attributes sit inside tag structures, e.g.:

```html
<input type="text" title="Value goes here">
```

When building HTML strings manually, **attribute values must be wrapped in quotes** and encoded for attribute context so quotes/`&`/`<` cannot alter markup structure. In server templates, use the appropriate API or helper rather than ad hoc text escaping.

### 5.1. Best Option with DOM: `setAttribute` with Fixed Names

```js
function setTooltip(button, rawTooltip) {
  if (typeof rawTooltip !== "string" ||
      rawTooltip.length > 200) {
    throw new Error("INVALID_TOOLTIP");
  }
  button.setAttribute("title", rawTooltip);
}
```

With the fixed attribute name `title`, `setAttribute` sets the DOM value directly without parsing it as HTML source. No prior HTML-escaping of `rawTooltip` is needed.

**Yet `setAttribute` does not guarantee safety for every attribute.** URLs in `href`, `src`, `formaction`, or event attributes carry distinct semantics needing extra policy. Never take **attribute names** from users and call `setAttribute(userName, userValue)`.

### 5.2. Anti-Pattern: Concatenating Attributes into HTML

```js
// UNSAFE:
container.innerHTML =
  '<button title="' + rawTooltip + '">Xem</button>';
```

If `rawTooltip` contains characters capable of closing the attribute, the parser can read unintended markup. Surrounding it with concatenated double quotes does not make the string safe.

### 5.3. Attribute Rules When Server-Rendering HTML Is Required

- Tag names and attribute names are chosen by code; never let users create `on...`, `srcdoc`, or arbitrary attributes.
- Always quote values; avoid unquoted attribute contexts.
- Use **template engine attribute escaping** or DOM APIs.
- For boolean attributes and special types, use dedicated APIs rather than inferring from `"false"`.
- Never use HTML attribute encoding as a substitute for checking **URL schemes**, **CSS values**, **JavaScript code**, or authorization.

For example, `title="&quot;..."` may be safe for **HTML attribute syntax**, yet if that content is later read out and fed to `eval`, injection occurs at the downstream parser.

## 6. Not Every HTML Attribute Is a "Text Attribute"

Attributes with special semantics need different defenses.

| Group | Examples | Why HTML Escaping Alone Is Insufficient |
| --- | --- | --- |
| URL/navigation | `href`, `src`, `action`, `formaction` | URL schemes like `javascript:` or off-policy destinations |
| Event handlers | `onclick`, `onload`, `onerror` | Values are interpreted as JavaScript source |
| HTML source | `srcdoc` | Value is an HTML document requiring sanitization/isolation |
| CSS | `style` | Value is parsed by CSS parser into declarations |
| Multi-URL | `srcset` | Grammar holding multiple URLs and descriptors |
| Namespace/embedding | `xlink:href` in SVG, embed/object attrs | URL or document semantics |
| Ordinary data | `title`, `aria-label`, `alt`, `data-*` | Safe as text, yet still misused if fed to unsafe sinks later |

Avoid:

```html
<!-- UNSAFE: users must not supply JS source. -->
<button onclick="USER_INPUT">Bấm</button>
```

Replace with:

```js
button.addEventListener("click", () => {
  handleApprovedAction();
});

button.setAttribute("aria-label", rawLabel);
```

The handler is a code-defined function. `rawLabel` is only `aria-label` text. **Never execute a label as code.**

## 7. URL Context: Component Encoding Differs from Checking Permitted URLs

One of the most common mistakes is:

> "I used `encodeURIComponent`, so this URL is safe."

`encodeURIComponent` encodes **one URI component**, such as a query parameter value. It **does not validate** scheme, origin, host, path, redirects, DNS, or user permissions.

### 7.1. Constructing Query Parameters

```js
function makeSearchUrl(rawQuery) {
  if (typeof rawQuery !== "string" ||
      rawQuery.length === 0 ||
      rawQuery.length > 200) {
    throw new Error("INVALID_SEARCH");
  }

  const url = new URL("/search", window.location.origin);
  url.searchParams.set("q", rawQuery);
  return url;
}

const link = document.createElement("a");
link.href = makeSearchUrl('C++ & <SQL>').href;
link.textContent = "Xem kết quả";
```

`URLSearchParams` serializes the query component; no manual `?q=` concatenation or handling of `&`, `=`, or spaces is needed.

**If the URL is later printed into server HTML source, HTML-attribute-appropriate encoding is still required.** Structured URL construction does not produce a string safe to splice into unquoted HTML source.

### 7.2. Do Not Encode Whole URLs as a Single Component

Passing `https://example.org/path?q=x` to `encodeURIComponent` encodes URL delimiters, turning it into **component text** rather than preserving URL structure. Conversely, concatenating a raw query value into a URL lets it introduce a new parameter.

Distinguish clearly:

- **Build URL structure:** `new URL(...)`.
- **Build query/path component:** `url.searchParams.set(...)` or a component-specific encoder.
- **Check target URL:** scheme/host/origin/credentials/port/path per policy.
- **Set URL in DOM:** `a.href = approvedUrl.href`.
- **Place URL in HTML string:** context-accurate attribute encoding, never raw concatenation.

### 7.3. Syntactically Valid URLs Are Not Automatically Permitted

A URL can parse cleanly yet violate application policy: disallowed scheme, out-of-allowlist host, embedded credentials, open redirect, lookalike host, or unauthorized path.

Example permitting navigation only to **two specific HTTPS origins**:

```js
const ALLOWED_ORIGINS = new Set([
  "https://docs.example.org",
  "https://help.example.org",
]);

function approvedHelpUrl(rawUrl) {
  if (typeof rawUrl !== "string" ||
      rawUrl.length < 1 ||
      rawUrl.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const value = new URL(rawUrl);

  if (value.protocol !== "https:" ||
      !ALLOWED_ORIGINS.has(value.origin) ||
      value.username !== "" ||
      value.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }

  return value;
}

const approved = approvedHelpUrl(
  "https://docs.example.org/guide"
);

anchor.href = approved.href;
```

`new URL(rawUrl)` here accepts only URLs parseable as absolute; if relative URLs are needed, design an explicit policy with a trusted base URL rather than accidentally treating `//other-host` as an internal relative path.

**For backend URL fetches**, origin checks made in browsers are insufficient against SSRF: validate DNS/IPs, redirects, private networks, and network egress per server threat model. URL encoding never replaces those steps.

## 8. JavaScript Context: Never Turn Input into Source Code

JavaScript string literals, template literals, regex literals, and code expressions follow their own grammar. HTML escaping targets the HTML parser and **is not equivalent** to JavaScript string escaping.

### 8.1. Anti-Pattern: Interpolating into Inline Scripts

```html
<script>
  // UNSAFE if value comes from raw template interpolation.
  const greeting = "USER_VALUE";
</script>
```

A value with quotes or escape sequences alters JavaScript syntax when interpolated manually into a string. Even if a JS string is quoted with a JSON serializer, the **`script` tag's HTML parser boundary** remains—see section 9.

### 8.2. Prefer Separating Data from Scripts

```js
// JavaScript lives in a developer-controlled .js file.
const response = await fetch("/api/me", {
  headers: { Accept: "application/json" },
});

if (!response.ok) {
  throw new Error("PROFILE_UNAVAILABLE");
}

const profile = await response.json();
document.querySelector("#greeting").textContent =
  profile.displayName;
```

Here:

- Network responses are deserialized into data.
- No raw value is concatenated into JS source.
- When rendering names, `textContent` creates no HTML.
- Backend must return proper `Content-Type: application/json` and enforce authorization.
- The API still needs profile shape/length validation and protections for other use cases.

### 8.3. Manual Quoting Is Insufficient

Avoid:

```js
// UNSAFE:
const source = 'const name = "' + rawName + '";';
eval(source);
```

The bug is `eval` executing a source string, not special characters in names. **Never use `eval`, `new Function`, or script generators** merely to store and display data.

### 8.4. JavaScript Template Literals Are Also Syntax

Template literals use backticks, `${...}`, escape sequences, and optional tagged templates with distinct rules. Never interpolate raw user strings into **template literal source** and pass to a compiler/`eval`. Use runtime variables instead:

```js
// Safe: value is data already in a variable, not JS source.
const message = `Xin chào, ${profile.displayName}`;
heading.textContent = message;
```

`${profile.displayName}` inside developer-controlled source interpolates a **variable**, not code compiled from the variable's contents.

## 9. JSON Embedded in HTML: Two Parsers Running Sequentially

Many teams slip up here assuming **`JSON.stringify` alone is safe between `<script>...</script>`**.

### 9.1. The `</script>` Hazard

Before the JavaScript parser reads the contents, the **HTML parser** determines where `<script>` ends. A valid JSON string containing text like `</script>` can break the HTML source if printed raw inside the tag.

Avoid:

```js
// AVOID printing this result directly into HTML <script>:
const json = JSON.stringify({
  displayName: "</script><p>Markup ngoài dự định</p>",
});
```

`JSON.stringify` ensures valid JSON, **not that `<` is represented in a form avoiding the HTML parser**.

### 9.2. Best Approach: Return JSON via a Separate Endpoint

```text
GET /app
  -> HTML with app-managed script file

GET /api/bootstrap
  -> Content-Type: application/json
  -> JSON serializer

Frontend:
  fetch /api/bootstrap
  -> JSON.parse / response.json
  -> DOM textContent / safe data binding
```

Here no **HTML script raw-text context** holds user values. The backend still enforces authorization, cache policies, and JSON response schemas.

### 9.3. When Bootstrap JSON Must Be Embedded

If architecture requires printing a JSON object inside a `<script type="application/json">` tag, protect the **HTML raw-text boundary**, not just JSON syntax. One strategy escapes every `<` in JSON as the JSON escape `\u003C`.

```js
function serializeJsonForScriptElement(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003C")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

// Use only with schema-valid data.
// Output goes into <script type="application/json"> text
// inside server-controlled HTML source.
const safeJsonText = serializeJsonForScriptElement({
  displayName: rawDisplayName,
});
```

Once the template prints **`safeJsonText` without HTML-escaping it a second time** inside the `script type="application/json"` raw-text slot, the client reads:

```js
const node = document.getElementById("bootstrap-data");
const bootstrap = JSON.parse(node.textContent);
title.textContent = bootstrap.displayName;
```

**Clarifications:**

- `<` is represented as `\u003C` inside JSON text so the HTML tokenizer never encounters a data-supplied `</script>`; `JSON.parse` restores the original `<`.
- `\u2028`/`\u2029` can also be escaped for compatibility with pipelines touching JavaScript source; this does not replace handling `<` for the HTML parser.
- `script type="application/json"` does not remove the end-tag hazard; **data is still scanned by the HTML parser for the end tag**.
- If a template engine applies HTML-text autoescaping, it can turn `"` into `&quot;` inside raw script text, making JSON unparseable. Use a **verified dedicated helper** for that slot rather than enabling raw output broadly.
- Never use this pattern to emit unchecked data into an executable JavaScript `<script>`, event handler, or CSS.
- Enforce **CSP, JSON size limits, parsing error handling, and authorization**. If unsure about the parser chain, prefer a dedicated JSON endpoint.

## 10. CSS Context: An HTML Encoder Is Not a CSS Parser

CSS is a language with selectors, properties, functions, strings, URLs, and its own escape rules. Data inside an HTML `style` attribute passes through the **HTML parser first, then the CSS parser**.

### 10.1. Anti-Pattern: Concatenating Raw CSS Source

```js
// AVOID: rawColor can carry arbitrary CSS syntax.
card.setAttribute(
  "style",
  "background:" + rawColor + "; color:black"
);

// Also avoid accepting raw cssText from the client.
card.style.cssText = rawCss;
```

HTML-escaping `<`, `>`, or `"` does not verify `rawColor` is an allowed CSS value. Properties like `background-image` can hold `url(...)`, and unconstrained values can alter layout or fetch unintended resources.

### 10.2. Use Fixed Properties and Typed Values

```js
function setProgressWidth(element, rawPercent) {
  const value = Number(rawPercent);

  if (!Number.isFinite(value) ||
      value < 0 || value > 100) {
    throw new Error("INVALID_PERCENT");
  }

  // Fixed property. Value is a validated number in bounds.
  element.style.width = `${value}%`;
}
```

Here **no arbitrary CSS source** is allowed. `width` is chosen by code, and `value` is a validated number.

If users choose colors, an **enum palette** is far easier to review than arbitrary CSS expressions:

```js
const COLORS = Object.freeze({
  neutral: "#64748b",
  success: "#15803d",
  warning: "#b45309",
});

function setBadgeColor(element, rawChoice) {
  if (typeof rawChoice !== "string" ||
      !Object.hasOwn(COLORS, rawChoice)) {
    throw new Error("UNSUPPORTED_COLOR");
  }

  element.style.backgroundColor = COLORS[rawChoice];
}
```

### 10.3. `CSS.escape` Is for Identifiers/Selectors, Not Arbitrary CSS Values

`CSS.escape` helps when using a value as a **CSS identifier** in a selector, such as an ID:

```js
function findElementById(rawId) {
  // getElementById needs no CSS escaping:
  return document.getElementById(rawId);
}

function findViaSelector(rawId) {
  if (typeof CSS.escape !== "function") {
    throw new Error("CSS_ESCAPE_UNAVAILABLE");
  }

  return document.querySelector("#" + CSS.escape(rawId));
}
```

`CSS.escape` is **not** a sanitizer for `background: ...`, `url(...)`, CSS declaration lists, or URL navigation. When looking up an element by ID, `getElementById` is even simpler.

## 11. Contexts Not to Try "Escaping Around"

Some positions have **no safe generic encoding strategy** for arbitrary raw input. Choose **fixed structure and allowlists** instead of hunting for an escape function.

| Dangerous Slot | Why Not Interpolate Raw Input? | Alternative Design |
| --- | --- | --- |
| HTML tag name | User dictates parser structure | Enum of permitted tags or DOM factory |
| HTML attribute name | Could pick event/URL/CSS attribute | Fixed attribute name, enum map |
| Event-handler attribute | Parser interprets JS source | `addEventListener` with trusted function |
| `<script>` JavaScript source | Data can affect code and HTML end-tag | External JS + JSON data |
| `<style>`/CSS text | Value can become selector/declaration/rule | Fixed property + typed value |
| `srcdoc` or iframe HTML | Value becomes an entire HTML document | Strict sanitization, sandbox/isolated origin |
| HTML comment | String can interact with comment delimiters | Keep user input out of HTML comments |
| `javascript:` URL | URL becomes code execution context | Allowlist only needed http(s)/relative URLs |
| Object/property path in DSL | Can alter grammar or prototype path | Typed field enum/registry |
| `eval`/`new Function` | String promoted to source code | Data structures, fixed handlers |
| Raw template source | Can invoke template/expression engine | Trusted template + data binding |

If business logic **genuinely needs** users to write HTML/CSS or a DSL, treat it as a feature with an **explicitly permitted input language**, requiring its own parser/sanitizer/schema, resource limits, and authorization. Never rely on "HTML escaping" hoping to preserve arbitrary syntax safely.

## 12. Rich HTML: Sanitization Differs from Output Encoding

Sometimes users are allowed formatted content such as `<strong>`, `<em>`, or links. Encoding everything as HTML text shows literal `<` and `>`; rendering raw HTML lets dangerous tags/attributes into the DOM.

**HTML sanitization** processes a markup language to keep only an allowed subset, typically by parsing HTML and stripping or transforming tags, attributes, and URLs outside policy.

### 12.1. Client-Side DOMPurify Example

```js
import DOMPurify from "dompurify";

function renderRichComment(container, rawHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 20_000) {
    throw new Error("INVALID_HTML_SIZE");
  }

  const cleanHtml = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  // Pass only output sanitized under an appropriate policy
  // into an HTML-parsing sink.
  container.innerHTML = cleanHtml;
}
```

### Key Limitations

1. `DOMPurify` must be maintained/updated; the config above illustrates **one subset**, not a universal policy.
2. If run server-side, a reliable, up-to-date DOM implementation is needed; browser and server behavior can differ.
3. Verify the sanitizer's **URL protocol policy** on your deployed version, especially for `href`.
4. **Modifying the HTML string after sanitization** or mixing unsafe markup back into output can reintroduce vulnerabilities.
5. Under Trusted Types enforcement, passing sanitizer output to `innerHTML` must match the configured policy/return type.
6. Sanitizers do not verify authorization, block backend SSRF, or replace CSP.
7. For rich-text editors, prefer a **schema-driven document model** (permitted node/mark types) over accepting arbitrary raw HTML.

**If the goal is plain text**, never use a sanitizer and `innerHTML`. `textContent` is simpler and easier to prove safe.

## 13. SVG and MathML: Do Not Treat All Markup as HTML Text

SVG and MathML have their own namespaces, elements, attributes, URL references, and browser interaction capabilities. A string labeled "just an SVG icon" must not be trusted and pasted directly into `innerHTML`.

### Principles

- Use **application-managed icon assets** or a pre-reviewed set of SVGs.
- If accepting external SVGs, treat them as **untrusted documents/markup**, running an SVG-capable sanitizer with strict policy; consider **rasterizing** or serving under isolation as needed.
- Inspect URL- and event-related attributes; `xlink:href` and reference mechanisms require environment-specific review.
- Never equate them with a simple `htmlEscape`.
- When only an icon name is needed, use an enum:

```js
const ICONS = new Map([
  ["info", "/assets/icons/info.svg"],
  ["warning", "/assets/icons/warning.svg"],
]);

function setIcon(image, key) {
  const src = ICONS.get(key);
  if (!src) throw new Error("ICON_NOT_ALLOWED");
  image.src = src;
  image.alt = "";
}
```

Here the server/app selects the URL from a fixed registry. Callers control neither SVG source nor arbitrary URL paths.

## 14. Framework Autoescaping: Know Its Boundaries and "Bypasses"

Many UI frameworks render interpolations as **text** by default, reducing XSS from string-to-markup injection. Yet autoescaping never justifies turning arbitrary input into URLs, scripts, CSS, or privileged data.

### 14.1. React/JSX

```jsx
function Profile({ displayName }) {
  // React renders strings as text, not HTML tags.
  return <h2>{displayName}</h2>;
}
```

Never replace with:

```jsx
// UNSAFE if html comes from unsanitized user input.
function UnsafeProfile({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
```

With URLs:

```jsx
function HelpLink({ label, approvedHref }) {
  // approvedHref MUST pass scheme/origin validation
  // per policy before entering href.
  return <a href={approvedHref}>{label}</a>;
}
```

Framework text escaping **does not provide a policy** for arbitrary `href`. Never treat React as a sanitizer for `dangerouslySetInnerHTML`.

### 14.2. Vue

```vue
<template>
  <p>{{ displayName }}</p>
</template>
```

Standard interpolation renders as text. `v-html` feeds parsed HTML into the DOM; use it only when **sanitized under an appropriate policy** and with full awareness of rich HTML risks.

### 14.3. Angular

Angular template interpolation and property bindings apply framework/context sanitization. However, **sanitization-bypass APIs** such as `bypassSecurityTrustHtml` (and counterparts for URL/resource URL/script/style) disable a critical check; never call them to force raw user input through.

### 14.4. Server Templates

EJS, Jinja2, Twig, Handlebars, and similar engines have their own escaping defaults and configurations. Verify:

- For which HTML templates is autoescaping enabled?
- Do filters mark strings `safe` or `raw`?
- Is the escape helper for HTML text, attributes, or generic escaping?
- Are variables placed inside inline JS, styles, URLs, or dynamic attributes?
- Are strings later HTML-decoded or passed to `innerHTML`?

**A framework/library name is not proof the final sink is safe.** Tests must exercise the project's actual rendering path.

## 15. Double Encoding and Double Decoding: Which Form Should Be Stored?

A common design bug is **encoding too early on input and encoding again on output**.

Suppose a user enters:

```text
C++ < Java & JavaScript
```

If stored in the DB as HTML entities:

```text
C++ &lt; Java &amp; JavaScript
```

and then passed into an autoescaping template, users can end up seeing `C++ &lt; Java &amp; JavaScript`, losing the original meaning.

### Recommended Model

```text
Input:
  receive text, validate type/length/Unicode policy

Storage:
  store domain-meaningful text, never HTML-escaped
  unless the storage format is explicitly defined as HTML

Output HTML text:
  framework autoescape or textContent

Output JSON:
  JSON serializer

Output CSV:
  CSV serializer + formula policy

Output URL component:
  URLSearchParams / component encoder
```

**Output encoding should occur at the output point per exact context**, once the application knows which parser receives the value.

### Double Decoding Is Also Dangerous

A value validated as `&lt;...&gt;` yet HTML-decoded before entering `innerHTML` can flip from text back into markup. Likewise, a URL-encoded value decoded after validation can yield structurally meaningful characters.

**Design rule:** define clearly which step performs decoding/normalization, validate on the **exact representation used at the sink**, and never decode a second time at another layer.

### There Is No Universal Escape Order for Every Case

Some systems must encode for nested languages, yet the safer and more maintainable design is **separating contexts**, using structured APIs, or eliminating source-string interpolation. Never apply "HTML-escape then JS-escape" as a universal recipe; order and semantics depend on the exact markup/JS parsers.

## 16. Stored XSS and Second-Order Context Shifts

A string may be saved to the database in one place and rendered across many others:

```text
Profile name: "Alice <3"

Profile page:
  -> HTML text: textContent

Tooltip:
  -> title attribute: setAttribute("title", value)

Email:
  -> HTML email template: autoescape

Export:
  -> CSV cell: CSV + spreadsheet formula policy

Notification:
  -> JSON response: JSON serializer
```

If the system chose to "HTML-encode when saving," other outputs receive corrupted representations, inviting double-decode or double-encoding bugs.

**Stored XSS / second-order injection** happens when low-trust data is saved or relayed across components and later enters a **sink with a dangerous parser**. Coming from a database never makes data trusted.

### Second-Order Flow Checklist

1. Who created the data and in which field is it stored?
2. Which UIs, workers, or exports read that field, and which API sinks do they use?
3. Does any path call `innerHTML`, `eval`, `document.write`, `style.cssText`, or concatenate HTML/script source?
4. Does any step decode HTML entities or percent-encoding after validation?
5. Do autoescaping templates use helpers marked `safe`?
6. Are dashboards/admin screens treated as trusted and skipping encoding?
7. Do HTML email or PDF generators treat user content as raw HTML?
8. Does another backend read the same field and feed it into SQL, CSV, logs, XML, or shells?

**Admin UIs are not safe exceptions**; because admins hold high privileges, stored XSS in admin consoles carries severe impact.

## 17. HTML Encoding Does Not Replace Parameterized SQL, Shells, or CSV Policies

The chapter is *Output encoding*, yet the Injection Prevention module covers other languages too. Each context has **its own dedicated defenses**.

### 17.1. SQL/NoSQL

```js
// UNSAFE even though rawName was HTML-escaped:
const sql = "SELECT * FROM users WHERE name = '" +
  escapeHtml(rawName) + "'";
```

HTML entities are not SQL bind parameters. Use:

```js
const result = await db.query(
  "SELECT id, name FROM users WHERE tenant_id = $1 AND name = $2",
  [trustedTenantId, rawName]
);
```

Similarly, in MongoDB/NoSQL, never pass a user-supplied JSON object containing operators directly as a predicate; use a typed query builder or build objects with fixed operators.

### 17.2. OS Commands

HTML or URL encoding never makes a raw shell command safe. Prefer allowlisted executables, command argument arrays, and bypassing the shell whenever unnecessary.

### 17.3. CSV/Spreadsheets

CSV quoting preserves cell delimiter structure, yet spreadsheets can **evaluate cells as formulas** when values start with certain special characters depending on software, locale, and import flow. Therefore:

- Use a CSV serializer library to quote/escape delimiters and quotes properly.
- Enforce a **formula injection policy** tailored to target spreadsheet consumers.
- Never assume HTML escaping or CSV quoting alone prevents formula execution.
- Watch out for whitespace/control-char stripping or import steps changing the leading character of a cell.
- For multi-destination exports, explicitly choose literal text export, Excel-specific formatting, or typed cells.

### 17.4. Logs and Terminals

Newlines and control characters in logs can forge events or affect terminal viewers. Use structured logging, cap lengths, neutralize control chars for the log sink, and render log viewers as HTML-encoded text. A string "escaped for logs" is not automatically safe as HTML.

## 18. CSP and Trusted Types: Supporting Layers, Not Encoding Replacements

### 18.1. Content Security Policy (CSP)

CSP restricts script origins, inline scripts, object embeds, and certain unauthorized execution behaviors per policy. Illustrative direction:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

This is **an example only**; real deployments must account for script nonces/hashes, CDNs, module loading, framework behavior, report-only rollouts, and compatibility. Never enable a policy forcing `unsafe-inline` or `unsafe-eval` without a formal risk assessment.

**CSP does not make `innerHTML` with raw data a sound design**. XSS impact goes beyond inline scripts, and policies can be misconfigured or bypassed via trusted origins.

### 18.2. Trusted Types

In supporting browsers, **Trusted Types** requires selected **DOM XSS sinks** to receive values from approved policies/typed wrappers instead of arbitrary strings. Target policy example:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

When enforced, code using `innerHTML` and governed sinks must pass `TrustedHTML`/`TrustedScript`/`TrustedScriptURL` produced by a reviewed policy.

**Limitations:**

- Support and enforcement scope vary by browser/version.
- A Trusted Types policy letting raw input pass through unchanged remains dangerous.
- Trusted Types does not replace URL validation, tenant permissions, SQL binding, or CSS policies.
- Never "fix errors" with an identity policy returning raw HTML, as that defeats the control.
- Prefer eliminating dangerous sinks even when rolling out Trusted Types.

### 18.3. Sound Layering

```text
Typed data / validation
  -> safe output sink (textContent, DOM APIs, JSON serializer)
  -> context-specific validation/sanitization when needed
  -> CSP / Trusted Types reducing impact if bugs occur
  -> testing and monitoring
```

**CSP and Trusted Types are defense in depth**, not a license for wrong-context encoding.

## 19. A Small Renderer with Clear Policy

The TypeScript example below builds a product card via DOM APIs, separating three concerns: name as **text**, status as **enum**, and link as **approved URL**.

```ts
type ProductCardData = {
  name: string;
  status: "available" | "sold_out";
  relativePath: string;
};

const STATUS_TEXT = {
  available: "Còn hàng",
  sold_out: "Hết hàng",
} as const;

function approvedProductPath(rawPath: string): string {
  // Accept only a system-issued ID route segment.
  if (typeof rawPath !== "string" || rawPath.length > 80) {
    throw new Error("INVALID_PRODUCT_PATH");
  }
  const match = /^\/products\/[A-Za-z0-9_-]{1,48}$/.exec(rawPath);
  if (match === null || match[0] !== rawPath) {
    throw new Error("INVALID_PRODUCT_PATH");
  }

  return rawPath;
}

function renderProductCard(
  container: HTMLElement,
  data: ProductCardData
): void {
  if (typeof data.name !== "string" ||
      data.name.length === 0 ||
      data.name.length > 200 ||
      typeof data.status !== "string" ||
      !Object.hasOwn(STATUS_TEXT, data.status)) {
    throw new Error("INVALID_PRODUCT");
  }

  const article = document.createElement("article");
  const heading = document.createElement("h3");
  const status = document.createElement("span");
  const anchor = document.createElement("a");

  heading.textContent = data.name;
  status.textContent = STATUS_TEXT[data.status];
  anchor.textContent = "Xem chi tiết";

  const target = new URL(
    approvedProductPath(data.relativePath),
    window.location.origin
  );
  if (target.origin !== window.location.origin) {
    throw new Error("URL_NOT_ALLOWED");
  }
  anchor.href = target.href;

  article.append(heading, status, anchor);
  container.replaceChildren(article);
}
```

### Analysis

1. `name` enters `textContent` only. HTML-looking strings render verbatim.
2. `status` is an enum mapped to app-managed literal strings.
3. `relativePath` is constrained to a single simple-ID route before URL parsing; no arbitrary schemes or external origins are permitted.
4. No `innerHTML`, inline event handlers, dynamic CSS source, or `eval`.
5. Data values still require API-side authorization when fetching the product; a valid internal link **does not** prove the caller may view that product ID.
6. The `^...$` regex is paired with checking **match length against the full string** so trailing line terminators outside contract are rejected. Section 20 explains why.

## 20. Right Encoder Plus Right Validator and Matching

Output encoding prevents data from **altering target parser syntax**, while input validation prevents data from **violating the business contract**. Both support each other without replacing one another.

The URL path check in section 19 pairs a regex with checking **full-string match equality**. In JavaScript, `$` can match before a trailing line terminator, so `pattern.test(rawPath)` alone can be insufficient. Extract that rule into a reusable helper:

```js
function isExactProductPath(rawPath) {
  if (typeof rawPath !== "string" ||
      rawPath.length > 80) {
    return false;
  }

  const pattern = /^\/products\/[A-Za-z0-9_-]{1,48}$/;
  const match = pattern.exec(rawPath);
  return match !== null && match[0] === rawPath;
}
```

Similarly, validating an email with a simple regex does not prove it exists or belongs to the caller. A format-valid URL pointing to a disallowed host is not fixed by URL encoding. A letters-only CSS value still poses a resource-fetch risk if the caller can pick the `backgroundImage` property.

**True defense checks type and value domain, then routes the value to a sink designed not to interpret it as unintended syntax.**

## 21. Context-Aware Testing: Assert DOM Results, Not Just Output Strings

A unit test calling `htmlEscape` and asserting `&lt;` can pass while the live app still assigns that value to `innerHTML` after decoding, or sends it into a JavaScript/string context. Test the **exact rendering path** and **final DOM/behavior**.

### 21.1. Test Matrix

| Context / Test Data | Expected Outcome |
| --- | --- |
| HTML text containing `<b>` | Renders literal text, creates no `b` element |
| HTML text containing `&amp;` | Renders original data, no unintended double-decode |
| Text containing `"`, `'` | Does not break HTML/attribute structure |
| Tooltip with markup-like text | `title` holds literal text, creates no new attributes |
| Query param with `&`, `=`, `?` | Single param preserves literal value after parsing |
| URL with `javascript:` | Rejected per scheme policy |
| URL using `//other-host` | Does not bypass relative-origin policy |
| URL with username/password | Rejected when policy forbids credentials |
| URL with Unicode host | Normalized and origin-checked via URL parser/policy |
| Unquoted HTML attribute | Raw user content forbidden in this context |
| Client-chosen attribute name | Rejected by enum/registry |
| Event-handler input | Never assigned to `onclick` or `onerror` |
| Inline script receiving `</script>` | Cannot close script from data; or avoid inline JSON |
| Bootstrap JSON containing `<` | JSON in HTML raw text safely serialized and parsed back |
| Text with emoji, combining marks | Preserved verbatim after render per Unicode policy |
| CSS width with `10;...` | Rejected as non-numeric percent |
| Color outside palette | Rejected |
| CSS selector ID with special chars | Uses `getElementById` or `CSS.escape` in right context |
| Rich HTML with disallowed tag | Sanitizer strips per policy |
| Rich HTML with event attribute | No event handler survives in final DOM |
| Rich HTML with dangerous URL scheme | Sanitizer/policy blocks activation |
| SVG outside registry | Never renders arbitrary raw SVG |
| React text interpolation | Becomes text, not arbitrary child HTML |
| Template `raw/safe` bypass | Tests/code review catch unauthorized bypass sinks |
| Stored value rendered in admin UI | Still uses safe sink; never trusted because from DB |
| Double-encoded entity | Never displays wrong `&lt;` when user entered `<` |
| Encoded input decoded after validation | Never turns into raw HTML/JS source |
| CSV cell opened in spreadsheet | Formula policy independent of HTML escaping |
| JSON returned with HTML Content-Type | Response MIME corrected to proper JSON |
| CSP/Trusted Types enabled | Off-policy sinks blocked, app still renders properly |
| Backend SQL using HTML-escaped text | Fixed to bind parameter instead of HTML entities |
| Different browsers / runtime upgrades | Rendering and sanitization regressions remain clean |

### 21.2. Vitest + jsdom: Testing `textContent`

```js
import { describe, expect, it } from "vitest";

describe("render untrusted text", () => {
  it("does not parse markup in product names", () => {
    const host = document.createElement("div");
    const title = document.createElement("h2");
    const value = "<img src=x onerror=alert(1)>";

    title.textContent = value;
    host.append(title);

    expect(host.querySelector("img")).toBeNull();
    expect(title.textContent).toBe(value);
  });

  it("tooltip creates no new HTML attributes", () => {
    const button = document.createElement("button");
    const value = `" autofocus onfocus="example`;

    button.setAttribute("title", value);

    expect(button.getAttribute("title")).toBe(value);
    expect(button.hasAttribute("autofocus")).toBe(false);
    expect(button.hasAttribute("onfocus")).toBe(false);
  });
});
```

This tests **DOM semantics**, not full-system XSS. Running in Vitest requires a configured DOM environment like `jsdom` or `happy-dom`. Never rely on an `alert` callback as test proof; asserting no unexpected elements/attributes appear suffices.

### 21.3. Testing URLs with the URL API

```js
import { describe, expect, it } from "vitest";

describe("URL policy", () => {
  it("keeps query value as a single component", () => {
    const url = new URL("https://help.example.org/search");
    const raw = "a&b=c";
    url.searchParams.set("q", raw);

    expect(url.searchParams.get("q")).toBe(raw);
    expect([...url.searchParams.keys()]).toEqual(["q"]);
  });

  it("rejects schemes outside allowlist", () => {
    expect(() => approvedHelpUrl("javascript:alert(1)"))
      .toThrow("URL_NOT_ALLOWED");

    expect(() => approvedHelpUrl("http://docs.example.org/"))
      .toThrow("URL_NOT_ALLOWED");
  });
});
```

In a real project, import `approvedHelpUrl` from its exported module. The test snippet above is illustrative (unexecuted in Step 4). Add tests for external redirects, internationalized domains, and your runtime's URL parser per threat model.

### 21.4. Testing JSON Embedded in HTML

An integration test should:

1. Have the server render HTML with bootstrap data containing special text in a **synthetic fixture**.
2. Parse the HTML with a real browser/test DOM parser.
3. Confirm only the single expected `<script type="application/json">` tag exists, with no unintended markup.
4. Read `textContent`, call `JSON.parse`, and compare with original data.
5. Verify no executable scripts, event handlers, or unexpected DOM elements are created.
6. Test data containing `</script>`, quotes, backslashes, Unicode, and HTML-comment-like sequences.
7. Rerun with the actual template engine, serializer, and CSP/Trusted Types headers.

**Never judge safety by inspecting the JSON source string alone**; the HTML parser runs before the JSON parser when embedded in HTML.

## 22. E2E Testing and Post-Render Boundaries

Beyond unit tests, run **browser E2E tests** over real data flows:

- Create a comment/profile from Account A and persist it to the database.
- Open the page as Account B and in the admin UI.
- Verify values display verbatim in text contexts.
- Check the DOM tree for unexpected tags/attributes.
- Monitor the browser console, CSP reports, and unintended network requests.
- Check tooltips, URLs, clipboards, CSV exports, and HTML emails reusing the same data.
- If rich text exists, test the sanitizer in real browsers on HTML/SVG/MathML edge cases in a **fixture containing no sensitive data**.
- If service workers/caches/CDNs exist, confirm accurate `Content-Type` and cache scoping.
- If using server-side rendering + hydration, inspect **both pre-hydration and post-hydration data**, not just the final DOM.
- Whenever changing runtimes, template engines, or sanitizers, rerun regressions to catch context/escaping changes.

### Testing Without Side Effects

Use illustrative payloads only in authorized test environments. You do not need to run malicious scripts or contact external domains to prove unsafe rendering. Checking DOM structure, attributes, navigation policies, CSP violations, and controlled local fixtures already catches many bugs.

**Tests must verify containment at the real sink**, not merely HTTP 200 or a nice-looking helper output.

## 23. Common Misconceptions

- **"Escaping once means it can be used anywhere."** Different contexts have different grammars.
- **"HTML-escaping prevents XSS in every case."** Inline JS, URL navigation, CSS, and HTML comments have different boundaries.
- **"Data passed to `textContent` needs HTML encoding first."** `textContent` already builds a text node; pre-escaping corrupts original data.
- **"`setAttribute` is always safe."** Attribute names and URL/event/style attribute semantics still matter.
- **"HTML quoted attributes are enough to block `javascript:`."** URL policy is a separate concern.
- **"`encodeURIComponent` validates destination URLs."** It encodes a single component without checking scheme or host.
- **"The whole URL needs `encodeURIComponent` before setting `href`."** That breaks URL structure into a single malformed component; use URL APIs and policies.
- **"`JSON.stringify` is enough to embed any value into `<script>`."** The HTML parser can spot `</script>` before the JS parser runs.
- **"`<script type="application/json">` doesn't execute scripts, so raw `</script>` is safe."** The HTML parser still scans for the end tag.
- **"HTML entities are decoded inside raw script text like inside `<p>`."** Raw-text parsing behaves differently; never HTML-escape JSON blindly.
- **"`CSS.escape` sanitizes CSS values."** It is only for CSS identifiers/selectors.
- **"Setting `style.width` with a raw string is safe."** Fixed properties beat `cssText`, yet values still need schema/range checks.
- **"Using React/Vue/Angular eliminates all XSS."** Bypasses, raw HTML, URLs, and out-of-framework sinks remain risky.
- **"Sanitizers and encoders are the same thing."** Sanitizers permit a markup subset; encoders keep data as text.
- **"After sanitizing, concatenating raw HTML is fine."** It can reintroduce dangerous markup after sanitization.
- **"CSP replaces output encoding."** CSP limits blast radius; it does not fix wrong-context encoding.
- **"Trusted Types allows a pass-through policy returning raw strings."** A permissive policy defeats enforcement.
- **"Encoding data before saving to the DB is standard practice."** Causes double encoding and context mismatches at other outputs.
- **"Escaped for HTML means safe for SQL/CSV/logs."** Each sink has its own grammar.
- **"Data from the DB/admin panel is trusted."** Stored/second-order XSS still occurs.
- **"Inspecting HTML source alone proves the client is safe."** DOM rendering and hydration can change the sink.
- **"One unit test on an escape function proves UI safety."** End-to-end checks on the real renderer and parser are required.

## 24. Code Review Checklist: Avoid Wrong-Context Encoding

1. Have you identified the **final sink** of every untrusted value rather than only asking "was it sanitized"?
2. Does HTML text use template autoescaping, `textContent`, or `createTextNode`?
3. Are `innerHTML`, `outerHTML`, and `document.write` avoided with raw input?
4. For HTML attributes, are tag/attribute names fixed and values quoted + encoded/set via DOM API?
5. Is raw input forbidden from event-handler attributes and inline JS source?
6. Are URLs in `href`/`src`/`action` parsed and validated for scheme/origin/credentials/redirects beyond HTML encoding?
7. Are query/path components built with `URLSearchParams`/URL builders instead of string concatenation?
8. Do JSON HTTP responses use a serializer and proper MIME rather than manual JSON source assembly?
9. When bootstrap JSON is embedded in HTML, is `</script>` protected at the HTML raw-text boundary and tested with a browser parser?
10. Are external JS/JSON endpoints preferred over inline source string interpolation?
11. Are CSS property names fixed, values typed/allowlisted, and raw `cssText`/style source rejected?
12. Is `CSS.escape` used strictly in identifier contexts rather than mistaken for a value sanitizer?
13. Does rich HTML use a maintained sanitizer with tag/attribute/URL policies and avoid raw markup edits afterward?
14. Are SVG/MathML, `srcdoc`, and special markup contexts blocked or isolated with dedicated policies?
15. Is framework autoescaping enabled where needed, and are `raw`/`safe`/`dangerouslySetInnerHTML`/`v-html`/bypass calls reviewed?
16. Is HTML encoding avoided when storing domain text, preventing double encoding and double decoding across renderers?
17. Are DB, queue, profile, and admin UI data traced as **second-order data flows**?
18. Do SQL/NoSQL queries use parameterization and typed query builders rather than HTML escaping as a "SQL sanitizer"?
19. Do CSV/log/terminal/email exports enforce consumer-specific policies?
20. Are CSP and Trusted Types deployed as defense in depth rather than substitutes for safe sinks?
21. Does input validation enforce type/length/enums and business authorization independently of output encoding?
22. Are data containing markup-like text, quotes, ampersands, URL controls, Unicode, and `</script>` tested in their exact contexts?
23. Do tests assert DOM elements/attributes and real URLs rather than string-comparing encoder output alone?
24. Are SSR/hydration/client templates, HTML emails, and admin viewers integration/E2E tested?
25. When upgrading frameworks, sanitizers, template engines, or URL/parser runtimes, do regression tests re-verify context semantics?

**Core principle:** **there is no universal "safe escape for everywhere."** Store data in a domain-appropriate form, keep HTML/JavaScript/CSS/URL structure under code control, and choose a **safe sink or encoding matching the exact parser at the output point**. HTML text uses text bindings; HTML attributes use matching APIs/escaping; URLs need parsing and allowlists; JavaScript receives separated data; CSS uses constrained properties/values; rich HTML needs sanitization. Whenever data continues into SQL, CSV, logs, or shells, keep enforcing defenses for each new sink's context. What tests must prove is that **values stay data and are never elevated into unintended syntax at any step**.
