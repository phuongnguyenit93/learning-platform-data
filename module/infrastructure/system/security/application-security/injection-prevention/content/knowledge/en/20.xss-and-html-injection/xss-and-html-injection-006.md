# JavaScript context encoding: preventing XSS when data is placed into JavaScript code

> **Chapter:** XSS and HTML injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Lesson:** JavaScript context encoding — separating JavaScript code from untrusted data, understanding the interaction between the HTML parser and JavaScript parser, applying context-appropriate serialization/encoding, and preferring designs that avoid inserting data into executable code.

## Learning objectives

After this lesson, you will be able to:

1. Explain what **JavaScript context** is, and why HTML escaping or URL encoding does not by itself protect a JavaScript string literal.
2. Distinguish **inline `<script>`**, JavaScript files, HTML event-handler attributes, `javascript:` URLs, template literals, JSON data islands, and DOM APIs.
3. Describe the two parsing layers — the **HTML parser** and the **JavaScript parser** — and the risk posed by `</script>` even inside a JavaScript string.
4. Prefer **separating data from code**: external JavaScript + JSON API, or embedded JSON data using HTML-safe JSON serialization read with `JSON.parse`.
5. Apply appropriate mechanisms in **Jinja2 `tojson`**, Node.js/TypeScript servers, and template engines providing equivalent JSON serialization.
6. Use **`textContent`, `value`, `createTextNode`** instead of HTML/JS execution sinks like `innerHTML` or `eval` when only displaying data.
7. Verify URL policies, DOM sinks, CSP/nonces, Trusted Types, and conditions where output encoding alone remains insufficient.
8. Create unit/integration tests verifying no new script elements appear, no event handlers are injected, and data is read back with its exact original value.

## 1. What is JavaScript context?

In web applications, data can appear in many places:

- Text between HTML tags, e.g., `<p>Mai</p>`.
- HTML attribute values, e.g., `<input value="Mai">`.
- JSON strings in an `application/json` HTTP response.
- **JavaScript code** executed by the browser, e.g., `<script>const name = "Mai";</script>`.
- An HTML attribute containing JavaScript, e.g., `onclick="..."`.
- A JavaScript template literal or a string passed to a code-evaluating function.
- A URL attribute the browser can use for navigation or resource loading.

Each position has a different **grammar** and **parser**. If untrusted data is placed into a JavaScript code position without boundary protection, data can be interpreted as tokens, operators, or executable statements.

Unsafe example:

```html
<script>
  const displayName = "USER_INPUT";
</script>
```

If `USER_INPUT` is text directly substituted by the server from a request and contains quotes/sequences meaningful to JavaScript, it can **escape the string literal boundary**. The goal is not finding a list of “bad” characters to strip; the goal is **preventing input from participating in program structure**.

### JavaScript context encoding is not one function used everywhere

Protection designed for a JavaScript string inside `<script>` **does not automatically apply** to a URL in `href`, a value in CSS, an HTML text node, or an event-handler attribute. A single value can pass through multiple parsers; at each boundary you must know whether it is **code, data, an attribute, a path, or a URL**.

**Preferred design:** fixed JavaScript code in `.js` files, data via JSON APIs; if data must be embedded into initial HTML, use **HTML-safe JSON serialization** to keep data intact without building script source from arbitrary strings.

## 2. Mechanism of XSS when concatenating data into JavaScript source

Suppose a server generates HTML:

```js
// UNSAFE: value comes from untrusted input.
const html =
  '<script>const name = "' + rawName + '";</script>';
```

An HTML response does not distinguish which strings “were meant as data” vs code once concatenated into one string. The browser processes HTML first, then hands the script content to the JavaScript engine.

### Two independent parsers

```mermaid
flowchart TD
  A["Untrusted HTTP / DB / API data"] --> B["Server builds HTML response"]
  B --> H["HTML parser: parses tags, attributes, script elements"]
  H --> J["JavaScript parser: tokens, literals, expressions, statements"]
  J --> E["JavaScript runs with origin privileges"]
  E --> F["Can manipulate DOM, data, or call APIs"]
  B --> S["Preferred design: safely encoded JSON data"]
  S --> T["HTML parser keeps JSON in data island"]
  T --> P["Static JavaScript uses JSON.parse"]
  P --> U["DOM textContent / authorized APIs"]
```

If input is placed straight into code, an attacker can look for ways to alter **JavaScript source**. Yet even when input sits inside a properly quoted JavaScript string literal, we still must check how the **HTML parser** handles strings containing `<`.

### Do not assume HTML escaping solves the problem

Suppose the backend uses HTML escaping to output a value into JavaScript source:

```html
<script>
  // DISCOURAGED: HTML escaping is not JavaScript serialization.
  const name = "{{ htmlEscapedName }}";
</script>
```

Inside the text of an HTML `<script>`, character references like `&quot;` are not processed the same way as in normal HTML attributes or text nodes. Consequently, this can corrupt data while **still failing to control JavaScript syntax**.

Also do not use `encodeURIComponent` for JavaScript strings: that is **URL-component encoding**, not a JS string literal encoder.

## 3. The big trap: `</script>` closes the tag even inside a JavaScript string

This is easily missed because code authors think only of the JavaScript parser.

Suppose HTML is built as follows:

```html
<script>
  const name = "some data";
</script>
```

A data value containing the sequence `</script>` can cause the **HTML parser to terminate the script element**, because the HTML parser determines script tag boundaries **before** the JavaScript engine knows what constitutes a string literal.

Parser boundary illustration:

```text
Data contains:      </script><p>unintended content</p>
Breaking point:     HTML parser encounters script end tag
Consequence:        Remainder can become new HTML rather than JS data
```

This is a real issue **even when `JSON.stringify` has produced a valid JavaScript string literal**: JSON serialization does not normally escape `<` or `</script>` under HTML embedding rules.

### 3.1. Why `JSON.stringify` alone is insufficient

```js
const name = "</script><p>outside script</p>";
const json = JSON.stringify({ name });

// json can still contain raw '<' characters.
// Writing json directly into an HTML <script> can let the HTML parser
// recognize an end tag before JSON.parse runs.
```

JSON is defined for exchanging **data**, not by default guaranteeing safety in every position of an HTML document.

### 3.2. Escaping `<` to `\u003c` when embedding JSON into HTML

A common approach is JSON-serializing data, then encoding characters sensitive to the **HTML script context** with escape sequences that JSON/JavaScript parsers read back as the original characters.

```text
Data value:          </script>
JSON-safe-for-HTML:  \u003c/script\u003e
Value after parse:   </script>
```

Crucially, the sequence `\u003c` must appear in the **HTML response source** as literal backslash, `u`, and four hex digits. The HTML parser sees no literal `<` at that spot, so it does not treat it as starting an end tag. Afterward, `JSON.parse` reconstructs the original `<` value.

This defense addresses the **context of embedding JSON into HTML**; it is not a substitute for authorization or preventing downstream JS sinks once the data is read.

### 3.3. Script data has special rules

Content inside `<script>` is processed by the HTML parser under special states, unlike an ordinary text node. Sequences like `<!--` and `<script` also interact with HTML script content parsing states. A simple, strong, and easily testable approach is to **prevent raw `<` characters from data from appearing in raw script text**.

You can also escape `>` and `&`, as well as the two Unicode line terminators `U+2028`/`U+2029` per runtime compatibility needs. Do not place raw JSON containing tag-like text into HTML hoping the JavaScript parser recognizes it as a string.

## 4. Safer pattern: external JavaScript and JSON API

The clearest way to avoid “data inside source code” is to **separate the data transport path from JavaScript files**.

Static HTML:

```html
<main>
  <h1 id="customer-name"></h1>
</main>
<script src="/static/app.js" defer></script>
```

Developer-written JavaScript in `/static/app.js`:

```js
async function loadCustomer() {
  const response = await fetch("/api/current-customer", {
    credentials: "same-origin"
  });
  if (!response.ok) {
    throw new Error("Unable to load customer");
  }

  const customer = await response.json();

  // Do not interpret data as markup or JS.
  const element = document.getElementById("customer-name");
  if (!element || typeof customer.displayName !== "string") {
    throw new Error("Invalid customer response");
  }
  element.textContent = customer.displayName;
}

loadCustomer().catch(() => {
  // Controlled logging; do not put raw errors onto the page.
});
```

The server returns data with content type `application/json` and a validated schema, **not JavaScript statement strings**. The client updates the page with `textContent`.

Advantages:

- No need to insert data into inline JavaScript code.
- Data goes through a dedicated JSON parser, not `eval`.
- `textContent` creates DOM text without parsing HTML.
- CSP is easier to configure because code loads from static files.
- Authorization lives at the API endpoint, independent of whether an HTML element is rendered.

**Do not assume `fetch` + `JSON.parse` protects everything automatically.** If code subsequently calls `element.innerHTML = customer.displayName`, data can be interpreted as markup. Choose a **context-appropriate sink**, not merely the right data source.

## 5. Embedding initial JSON in HTML to avoid extra API calls

Some pages need to pass state from server to JavaScript on initial render, such as locale, publicly allowed user info, or UI configuration.

One risk-reducing approach is using a **JSON data island**:

```html
<script id="initial-data" type="application/json">
{"displayName":"Mai","theme":"light"}
</script>
<script src="/static/app.js" defer></script>
```

Here `type="application/json"` prevents the script element's content from **executing as JavaScript**, and the client can read it via `textContent` and call `JSON.parse`. However, **the HTML parser still recognizes `</script>`** inside script element content, even when the type is not JavaScript. Thus the server must still use **HTML-safe JSON serialization** before embedding.

### 5.1. TypeScript: producing HTML-safe JSON text

The function below is intended for placing a **well-defined JSON value** inside `<script type="application/json">` or a JSON/JS literal in `<script>`.

```ts
function jsonForHtmlScript(value: unknown): string {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Expected JSON-serializable data");
  }

  // These escapes produce literal backslash-u in HTML source;
  // JSON.parse restores the original data characters.
  return json.replace(/[<>&\u2028\u2029]/g, (char) => {
    switch (char) {
      case "<": return "\\u003c";
      case ">": return "\\u003e";
      case "&": return "\\u0026";
      case "\u2028": return "\\u2028";
      case "\u2029": return "\\u2029";
      default: throw new Error("Unexpected character");
    }
  });
}

const data = {
  displayName: "</script><b>Mai</b>",
  theme: "light"
};

const encoded = jsonForHtmlScript(data);
// encoded contains '\\u003c' (backslash-u) instead of raw '<'.
// JSON.parse(encoded) preserves the original displayName value.
```

In production code:

- Before serializing, **validate data and structure** so secrets or out-of-scope objects are never put in HTML.
- `JSON.stringify` can invoke an object's `toJSON` method and can fail on types like `BigInt` or circular structures. Accept only **normalized plain data DTOs**, never serializing capability-bearing objects.
- Output must sit inside a script element in the **right HTML context**. Do not use this function as an “escape all” for HTML attributes, CSS, URLs, JS template literals, or shell.
- Do not replace `</script>` alone via regex as the sole measure; escaping `<` prevents all HTML parser script-state issues.

### 5.2. Example server sending a data island

```ts
const state = {
  displayName: authorizedProfile.displayName,
  locale: "vi",
};

const serialized = jsonForHtmlScript(state);
const html = `
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"></head>
<body>
  <h1 id="customer-name"></h1>
  <script id="initial-data" type="application/json">${serialized}</script>
  <script src="/static/app.js" defer></script>
</body>
</html>
`;
```

In the TypeScript snippet above, the opening/closing backticks of the template string belong to **developer-written code**; `serialized` is produced by a JSON serializer designed for script context. Never replace it with `rawName` or un-HTML-encoded JSON.

Static JavaScript in `/static/app.js`:

```js
const source = document.getElementById("initial-data");
if (!source) throw new Error("Missing state element");

const state = JSON.parse(source.textContent || "null");
if (!state || typeof state.displayName !== "string") {
  throw new Error("Unexpected initial state");
}

document.getElementById("customer-name").textContent =
  state.displayName;
```

**Important:** data is not “executed” simply because it sits in `type="application/json"`, yet the JSON must be embedded safely so it does not break the HTML parser. Parsed data must still be used via safe DOM APIs and adhere to permissions.

## 6. When inline JavaScript is unavoidable: serialize values, never concatenate source

Some server-rendered pages still emit an inline script to initialize state:

```html
<script>
  const initialState = SAFE_JSON_EXPRESSION;
  startApp(initialState);
</script>
```

Conceptually sound pattern:

- `SAFE_JSON_EXPRESSION` is a **JSON literal** produced by a trusted serializer safe inside HTML script.
- All of `const ...; startApp(...)` is fixed application-owned code.
- Do not concatenate raw values into `"..."` via string concatenation.
- Do not mark JSON text as HTML-safe and skip escaping `<`.
- If CSP forbids inline scripts, use external JS + JSON data or properly managed nonces/hashes.

Node.js example:

```ts
const safeLiteral = jsonForHtmlScript({
  name: verifiedName,
  canViewReport: authorizedCanViewReport,
});

// Fixed application code; only the JSON literal is data.
const scriptBody = `
  const state = ${safeLiteral};
  initializePage(state);
`;
```

`jsonForHtmlScript` does not verify report access permissions. `authorizedCanViewReport` must be computed by the backend from actual permissions, and the report endpoint must independently verify authorization when called.

### JavaScript value types also must match

If a template expects a boolean or number, do not concatenate raw text:

```js
// UNSAFE: rawInput may not even be a number.
const source = "const pageSize = " + rawInput + ";";
```

Parse/validate integers on the backend and **serialize the proven data type**:

```ts
function parsePageSize(raw: unknown): number {
  if (typeof raw !== "number" ||
      !Number.isInteger(raw) ||
      raw < 1 || raw > 100) {
    throw new Error("Invalid page size");
  }
  return raw;
}

const literal = jsonForHtmlScript({
  pageSize: parsePageSize(request.pageSize)
});
```

JSON serialization handles strings, numbers, booleans, null, arrays, and objects under JSON grammar. Avoid assuming string inputs like `"false"`, `"0"`, or `"null"` can enter JS source without schema validation.

## 7. Python Jinja2: `tojson` instead of interpolating into quotes

In Jinja2, the `tojson` filter is designed to serialize data as JSON suitable for relevant HTML contexts.

### Dangerous pattern

```html
<!-- DISCOURAGED: external string placed manually inside JS literal. -->
<script>
  const userName = "{{ user_name }}";
</script>
```

Ordinary HTML autoescape does not guarantee this context is a valid and safe JavaScript string literal.

### Preferred pattern in script body

```html
<script>
  const initialState = {{ initial_state | tojson }};
</script>
```

Python code:

```python
template = env.get_template("page.html")
html = template.render(
    initial_state={
        "user_name": authorized_user.display_name,
        "can_export": authorized_can_export,
    }
)
```

**Reason:** `tojson` outputs JSON data with characters sensitive for HTML embedding handled by Jinja2's mechanism. `user_name` needs no extra manually added surrounding quotes.

### Data island with Jinja2

```html
<script id="initial-data" type="application/json">
  {{ initial_state | tojson }}
</script>
<script src="/static/app.js" defer></script>
```

Static script from external JS can read `textContent` and `JSON.parse` as in the earlier example.

**Attribute warning:** `tojson` behaves safely for HTML document/script and certain template positions per contract, yet if placed inside a **double-quoted HTML attribute**, JSON double quotes are not handled as desired for an HTML attribute. Do not do:

```html
<!-- DISCOURAGED: JSON contains double quotes inside attribute. -->
<div data-json="{{ initial_state | tojson }}"></div>
```

If an attribute must be used, design the exact context (for instance, Jinja2 recommends appropriate single-quoted attributes or adding `forceescape` for double-quoted cases), though a JSON data island or JSON API is simpler. Exact rules depend on the template engine and rendering environment.

## 8. JavaScript strings, template literals, and differing contexts

A common mistake is writing a single “escape JavaScript” function and using it **everywhere**. JavaScript has many syntactic constructs where double-quoted string escaping does not apply.

### 8.1. Single/double-quoted string literals

```js
const a = "fixed text";
const b = 'fixed text';
```

If code intentionally injects data directly between quotes, it requires an encoder handling **quote type, backslashes, line terminators, and HTML embedding**. A more verifiable method is **`JSON.stringify` on a validated string**, then encoding HTML-script-sensitive characters if source sits inside HTML.

### 8.2. Template literals: backticks and expression interpolation

```js
// UNSAFE if rawMessage is concatenated into template literal source.
const templateSource = "const message = `" + rawMessage + "`;";
```

In JavaScript, template literals use backticks and have `${expression}` interpolation syntax. If data is concatenated into source, a string resembling interpolation can change how code is evaluated.

**Do not try to “escape a few backticks” as a complete fix** when source concatenation is unnecessary. Pass data via JSON or use a JavaScript variable populated via safe data transport, then build a static template literal:

```js
const name = state.displayName;  // state comes from JSON.parse
const message = `Hello ${name}`; // developer-written expression
```

Here `name` is a variable's value, not part of **template literal source** built from input.

### 8.3. Regex literals, identifiers, function bodies

An encoder for string literals cannot be reused directly for:

- Variable/function/identifier names.
- Regular expression source `/.../` with different delimiters and escapes.
- Function bodies or module code content.
- CSS selectors/stylesheet expressions.
- A URL or an HTML attribute containing JavaScript.

If input dictates the syntax of any of those, replace with **allowlists, dedicated parsers/ASTs, or data-handling APIs**, never concatenating text into code.

### 8.4. JSON must not be turned into arbitrary JavaScript source

`JSON.stringify` outputs JSON data. Do not take that text and feed it into `eval`, `new Function`, or a dynamic template/script compiler, especially if later steps add input-controlled code/functions.

**Security boundary:** read data with `JSON.parse`, then invoke fixed functions. When forwarding data to SQL, LDAP, shell, or AI prompts, apply the **new sink's** policy—do not treat “already JS-encoded” as globally trusted.


## 9. Event-handler attributes: two language layers in one HTML attribute

Attributes like `onclick`, `onload`, `onerror`, or other `on*` names can hold JavaScript executed by the browser when the corresponding event occurs. This is an **execution context**, not an appropriate place for input.

### 9.1. Pattern to avoid

```html
<!-- UNSAFE if label or action contains raw input. -->
<button onclick="showMessage('USER_INPUT')">View</button>
```

First the **HTML parser** parses the attribute value; then the **JavaScript parser** parses the handler content as source code. Both **HTML attribute escaping** and **JavaScript string escaping** in the right order and context structure would have to be addressed.

Even if a value is HTML-escaped, `&quot;` can be converted by the HTML parser into a real quote inside the attribute before the JavaScript engine parses the handler. Therefore **HTML-escaping alone** is not a complete barrier for code inside event-handler attributes.

Do not place dynamic actions in `javascript:` URLs or other scriptable contexts. If generating handler source dynamically is truly unnecessary, do not maintain fragile multi-language nested escaping chains.

### 9.2. Preferred design: `addEventListener`

Static HTML:

```html
<button id="show-message" type="button">View greeting</button>
<p id="message-result"></p>
<script src="/static/messages.js" defer></script>
```

Static JavaScript:

```js
// message comes from JSON API or safely parsed data island.
const message = state.welcomeMessage;

document.getElementById("show-message")
  .addEventListener("click", () => {
    document.getElementById("message-result")
      .textContent = message;
  });
```

`message` stays data displayed via `textContent`; event-handler code belongs to the application-published JS file. No need to embed data into `onclick="..."` expressions.

### 9.3. When marking data on an element is needed

An ID or data string can be passed via a `data-*` attribute when rendered with **HTML attribute escaping and proper quotes**:

```html
<button data-asset-id="{{ asset_id }}">Open asset</button>
```

JavaScript reads `button.dataset.assetId` as a **string**, validates the UUID, and calls an authorized API. Never take `dataset.command` and pass it into `eval`, `Function`, or assign to `onclick` as source.

**Note:** `dataset` itself is a data-access mechanism, not proof that a URL, ID, or operation is permitted. Input still requires schema and server-side permissions.

## 10. DOM sinks: data already safe in JSON can still cause DOM XSS

Passing JSON properly from the server addresses only **one boundary**. When JavaScript uses the result to update the DOM, API choice can cause data to be re-interpreted.

### 10.1. Preferred text sinks

```js
const name = state.displayName;

// Right for text data: does not parse HTML.
document.getElementById("name").textContent = name;

// Right for form input.
document.getElementById("name-input").value = name;

// Explicit text node creation.
const label = document.createTextNode(name);
document.getElementById("label-container").append(label);
```

These three approaches do not treat `name` as HTML markup or JavaScript code. They fit when business logic only needs to display **text**.

### 10.2. HTML parsing sinks to avoid with raw input

```js
// UNSAFE if name has an untrusted source.
element.innerHTML = name;
element.outerHTML = name;
element.insertAdjacentHTML("beforeend", name);
document.write(name);
```

These APIs can cause the string to be **parsed as HTML** instead of text. Certain tags/attributes or DOM behaviors can have security impacts. Do not assume all browsers execute scripts inserted via `innerHTML` identically; XSS also has many paths via event handlers, URLs, SVG, and other browser features.

If the product genuinely supports **rich text HTML**, use a maintained HTML sanitizer configured with an allowlist of tags/attributes/URLs, test output in a real browser, and consider **Trusted Types**. Never assign raw HTML merely because it passed `JSON.parse` or HTML escaping in a prior step.

### 10.3. Attribute APIs have differing semantics

```js
element.setAttribute("title", name); // Text attribute (appropriate usage)
link.setAttribute("href", userUrl);   // URL: requires URL policy
element.setAttribute("onclick", src); // NO: can be event-handler code
```

`setAttribute` is not always a “safe sink.” The attribute name and its meaning dictate risk. For `href`, `src`, `action`, or other URLs, check scheme, host, and destination policy; for `on*`, never pass source code from input.

**Key distinction:** A string can be harmless in `textContent` yet dangerous in `innerHTML` or `onclick`. Thus no single “already sanitized” label suffices for every sink.

### 10.4. Non-DOM JavaScript evaluation sinks

```js
// UNSAFE: data is turned back into JavaScript source.
eval(userText);
new Function(userText);
setTimeout(userText, 1000); // Avoid string argument form.
```

If you only need to schedule a server-defined action, use a callback function:

```js
setTimeout(() => {
  renderMessage(state.displayName);
}, 1000);
```

Do not treat JS string encoding as a way to build a “safe eval.” If source code is genuinely user-authored, that is a **dynamic code execution** feature requiring a separate permission/sandbox model.

## 11. Decision table by output context

| Context where data is placed | Example | Recommended defense |
|---|---|---|
| HTML text | `<p>{{ name }}</p>` | HTML text encoding/autoescape or DOM `textContent`. |
| Quoted HTML attribute | `value="{{ name }}"` | HTML attribute encoding, proper quotes, fixed attribute name. |
| JavaScript literal inside `<script>` | `const state = ...;` | HTML-safe JSON serialization; prefer external JS + JSON data. |
| `<script type="application/json">` | JSON data island | HTML-safe JSON, specifically escaping `<` to avoid closing `</script>`. |
| HTTP JSON response | `Content-Type: application/json` | JSON serializer + matching MIME/headers; no HTML-safe embedding needed if not put in HTML. |
| JavaScript template literal source | ``...${...}...`` | Do not concatenate raw input into source; use variables holding parsed data. |
| JavaScript event-handler attribute | `onclick="..."` | Avoid dynamic inline handlers; `addEventListener` with static code. |
| DOM text | `node.textContent = value` | Assign validated text directly. |
| DOM HTML | `node.innerHTML = value` | Avoid with raw input; sanitize rich HTML with suitable library if mandatory. |
| URL attribute | `href="{{ url }}"` | URL policy + component encoding + HTML attribute escaping. |
| JS interpreter/compiler | `eval(value)` | Do not use with data; registry/DSL or sandbox if an explicit feature. |
| CSS context | `style="..."` | Avoid concatenating CSS syntax; style API with bounded values, separate CSS policy. |

**There is no universal “encode everything.”** Identify the **final sink** receiving the data, even if it has passed through a template engine, JSON serializer, database, or HTML parser in an earlier step.

### 11.1. Why SQL/LDAP escaping does not work for JavaScript

A value prepared for a SQL parameter or LDAP filter can still contain `<`, `'`, `"`, or sequences meaningful in HTML/JS. Each system has its own language:

- SQL: bind parameter.
- LDAP: assertion-value escape per RFC 4515.
- XPath: bind variable.
- Shell: separate executable and argv.
- HTML text/attribute: output encoding matching HTML context.
- JavaScript in HTML: do not embed source from input; when inline JSON is needed, **HTML-safe JSON**.

All share the principle that **data must not be elevated to executable syntax**, yet the technical mechanism per sink differs.

## 12. Frameworks and libraries: prefer helpers with explicit contracts

### 12.1. Jinja2

For HTML script bodies and JSON data islands, `tojson` is normally preferable to building quotes manually. Do not use `|safe` on stored input just to preserve markup.

```html
<script id="page-state" type="application/json">
  {{ page_state | tojson }}
</script>
```

Test on your deployed Jinja2 version and verify the template does not place data into another context like double-quoted attributes.

### 12.2. Django: `json_script`

Django provides the `json_script` helper for embedding JSON into non-executing HTML script elements. Example in a Django template:

```html
{{ page_state|json_script:"page-state" }}
<script src="/static/app.js" defer></script>
```

In static JS:

```js
const el = document.getElementById("page-state");
const state = JSON.parse(el.textContent);
```

This helper is designed to protect JSON content in HTML embedding contexts, including characters that could break the script element. You do not need to manually concatenate JSON into a `<script>` via raw strings. You must still restrict `page_state` contents by permissions and omit secrets from the DOM.

### 12.3. PHP: JSON flags for script context

In PHP, a common approach when printing inline JSON is unavoidable is `json_encode` with flags for HTML/script-sensitive characters:

```php
<?php
$state = [
    "displayName" => $authorizedDisplayName,
    "canExport" => $authorizedCanExport,
];

$json = json_encode(
    $state,
    JSON_HEX_TAG
      | JSON_HEX_AMP
      | JSON_HEX_APOS
      | JSON_HEX_QUOT
      | JSON_THROW_ON_ERROR
);
?>
<script>
  const state = <?= $json ?>;
</script>
```

The `JSON_HEX_TAG` flag encodes `<`/`>` characters to prevent data from forming HTML end tags; the other flags add safety for sensitive characters. Ensure `$state` is validated data cleared for public exposure; surrounding HTML template remains fixed code.

The PHP snippet illustrates an **inline JSON literal**; it does not apply unchanged to HTML attributes or URLs.

### 12.4. Frontend framework systems

React, Vue, Angular, Svelte, and other frameworks have their own escape/interpolation models. Prefer framework-supported **data binding/text interpolation** instead of manually concatenating raw HTML/JS.

Yet APIs or directives enabling raw HTML (e.g., “dangerously set inner HTML” mechanisms or equivalents), dynamic template compilers, and URL bindings still require explicit policies. Do not deduce “using a modern framework makes XSS impossible.”

If a server-rendered/hydrated app embeds state into HTML, evaluate the framework's **initial serialization mechanism**, especially `<script>`/data island positions and `<`, `</script>` characters. Do not replace a framework helper with raw `JSON.stringify` inserted into HTML without verifying HTML-safe embedding.

## 13. CSP, Trusted Types, and additional defensive layers

### 13.1. Content Security Policy (CSP)

CSP can restrict script sources and the ability to run inline JavaScript. Example directional policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

This is a **minimal example policy**, not a configuration suitable for every application. Some systems need nonces/hashes, approved CDN origins, worker scripts, or different policies. Never turn on `'unsafe-inline'` as a quick fix for a template generating inline handlers from input.

CSP is helpful to **mitigate impact if an injection path is missed**, yet it does not make concatenating raw input into `<script>` safe. Best is avoiding inline code altogether when possible; use deployed JS files and encoded JSON data islands.

For applications where inline scripts are genuinely necessary:

- Use a **strong random nonce unique per response** or hashes for static script blocks, matching CSP rules.
- Never let attackers control the nonce or the content of a nonced script.
- Do not let arbitrary inline event handlers sneak back simply because another script has a nonce.
- Test CSP in real browsers; consider `Content-Security-Policy-Report-Only` during initial rollout.

**Nonce/CSP does not replace JSON encoding**: a script allowed to run by the browser can still read a value injected in the wrong context.

### 13.2. Trusted Types

**Trusted Types** (in supporting browsers and when enabled via appropriate CSP) can require **DOM injection sinks** to accept values produced through trusted-value policies, such as restricting arbitrary string assignment to `innerHTML`.

A CSP directive for supporting browsers:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
```

This **does not clean data automatically**. Policies producing TrustedHTML or trusted scripts must be safely written/configured and narrowly scoped. Never write a policy that simply returns all raw input unchanged and treat it as achieving security.

Trusted Types can assist DOM sink control alongside code review, yet is not a universal barrier for all browsers, URLs, SQL queries, or authorization flaws.

### 13.3. Cookie flags do not cure XSS

`HttpOnly` reduces JavaScript's ability to read session cookie values directly; `Secure` and `SameSite` help protect transport and cross-site requests respectively. However, a script running in the origin can still perform **actions permitted to the browser/session**. Thus cookie flags do not replace output encoding, CSP, and API permission checks.

## 14. Data permissions and secrets when embedding state in HTML

Even when an HTML-safe JSON serializer is properly implemented, **any data in the HTML response or DOM can be inspected by the page recipient** (and typically read by same-origin JavaScript).

Do not embed:

- Internal API tokens, database passwords, signing keys, high-privilege access tokens.
- Information belonging to other tenants, private entity fields, or unauthorized admin config.
- Entire `req.user`, sessions, application configs, or environments just for convenience to grab one field.

Instead, construct a **minimal view model**:

```ts
type PageState = {
  displayName: string;
  locale: "vi" | "en";
  canExport: boolean;
};

function createPageState(
  authorizedUser: { displayName: string },
  role: { canExport: boolean },
  locale: "vi" | "en"
): PageState {
  return {
    displayName: authorizedUser.displayName,
    locale,
    canExport: role.canExport,
  };
}
```

`canExport` helps the UI decide whether to show a button; it **does not grant export permission**; the export endpoint must still verify identity/tenant/permission when called.

If the server initially sends an entire entity including `privateNotes` and merely omits displaying that field in the UI, the data is already exposed even without XSS. **Data minimization** is an independent complementary control.

### All data sources must be treated as untrusted at the sink

Inputs needing encoding are not only `req.query.name`, but can also come from databases, webhooks, external service responses, CSV imports, emails, or message queues. If a customer name stored yesterday contains `</script>` and is output today into inline state, that is a **stored XSS/second-order injection** scenario.

**Do not pre-store a JavaScript-escaped string as canonical data** hoping it works everywhere. Store data per schema/canonical policy and encode **at output time** per context. Avoid double encoding or re-decoding after sink encoding.


## 15. JavaScript context encoding test matrix

A strong test suite must verify **both data integrity and DOM/JavaScript structure**. Returning HTTP 200 and rendering the screen is not enough: data could have caused the HTML parser to build unintended nodes, or a script could run before an error occurs.

| Test category | Value/condition | Expected result |
|---|---|---|
| Normal string | `Mai` | Renders accurately as one text value. |
| Double quotes | `"quoted"` | Does not mis-close/open JS literals or HTML attributes. |
| Single quotes | `O'Neil` | Does not become JS source. |
| Backslashes | String containing `\` | Preserved after `JSON.parse`, does not corrupt escapes. |
| Line breaks | Newline, CR, tab | Value round-trips accurately; JS source stays valid. |
| Script terminator | `</script>` | HTML parser **does not** close script data prematurely. |
| Tag-like input | `<script>`, `<!--` | Spawns no HTML tags, does not affect script parsing. |
| Markup | `<b>Mai</b>` | With text sink, displays as text; no new `b` element. |
| JS-looking string | `'; ...` or expression-like string | Does not become executable statement/callback. |
| Template-literal looking | `${value}` and backticks | Does not trigger interpolation in source. |
| HTML entities | `&lt;`, `&quot;` | Not mis-decoded/encoded causing value or context shift. |
| Unicode | `Đặng`, emoji, non-BMP chars | Data preserved across UTF-8/JSON/DOM. |
| Unicode line separators | `U+2028`, `U+2029` | Compatible serialization and accurate round-trip. |
| JSON array/object | Valid nested data | Parses properly; depth/size bounded per schema. |
| Wrong type | Array/object when only string expected | Schema rejects; not stringified arbitrarily into JS code. |
| HTML attribute | Name containing quotes/spaces | Creates no unintended attributes. |
| URL attribute | URL with out-of-policy scheme/host | Rejected or not assigned to `href`. |
| Event handler | Data mistakenly placed in `onclick` | Architecture avoids inline handlers; tests catch it. |
| Unsafe DOM sink | `innerHTML`/`document.write` with raw input | Absent from code path or guarded by reviewed sanitizer. |
| Stored data | Customer name from DB containing `</script>` | Encoded at **current render**, not relying on save time. |
| Cross-tenant | User A knows B's ID | State/JSON API excludes B's data. |
| Sensitive fields | User model has tokens, private notes | Absent from HTML state or JSON responses. |
| CSP | Out-of-policy inline script | Blocked by browser; `unsafe-inline` not enabled to hide error. |
| Trusted Types | Assigning raw string to guarded sink | Blocked/routed through reviewed policy in supporting browsers. |
| Downstream | Value after `JSON.parse` passed to SQL/HTML | Protected per downstream sink, never used as raw source. |

### 15.1. Unit test for the HTML-safe JSON serializer

For the `jsonForHtmlScript` function in section 5, verify these properties:

```ts
import { strict as assert } from "node:assert";

const cases = [
  "Mai",
  "O'Neil",
  '"quoted"',
  "</script><p>outside</p>",
  "<!-- marker -->",
  "A & B < C",
  "Đặng 😀",
  "first\nsecond",
  "\u2028\u2029",
];

for (const value of cases) {
  const serialized = jsonForHtmlScript({ value });

  // No tag-opening characters from data remain in raw script text.
  assert.equal(serialized.includes("<"), false);

  // JSON content round-trips intact.
  const restored = JSON.parse(serialized);
  assert.equal(restored.value, value);
}

const special = jsonForHtmlScript({
  value: "</script>"
});

assert.equal(special.includes("</script>"), false);
assert.equal(JSON.parse(special).value, "</script>");
assert.match(special, /\\u003c/i);
```

These tests **only verify the serializer**. They do not prove the final HTML page lacks raw strings concatenated in another template or that the DOM does not assign data into a dangerous sink.

### 15.2. Integration test with HTML parser/browser

In a test environment with synthetic data:

1. Render the full HTML response through the endpoint, not just calling the serializer function in isolation.
2. Use a display name containing `</script>` and other tag-like strings.
3. Verify the DOM has the **exact expected number of script elements**, with no markup nodes spawned from input.
4. Read `textContent` of the JSON data island, call `JSON.parse`, and compare strictly against the original input.
5. Check text displayed via `textContent`: literal text present, no unintended HTML elements/event handlers.
6. Monitor browser console/CSP violation reports, network requests, and key side effects during rendering.
7. Test across templates/layouts (desktop/mobile/email preview) to ensure no separate render path uses raw input.
8. Run with CSP/Trusted Types and target browser engines supported in production, not only string snapshots.
9. Test permissions/tenant boundaries and data minimization: only authorized fields appear in HTML source/DOM.
10. Never run attack tests on production; use isolated environments and test accounts.

### 15.3. Common testing mistakes

- **Comparing only HTML strings:** does not prove how a real HTML parser handles `</script>`.
- **Using only `JSON.parse`:** a JSON string can parse cleanly yet remain unsafe when embedded in HTML.
- **Looking only at the screen:** the browser may have run a handler or sent an unwanted request without visibly changing UI.
- **Testing only values from the current request:** stored XSS arises from data entered days earlier.
- **Running only one browser:** CSP/Trusted Types support and behavior can differ across browsers/versions.

The testing goal is a **structural invariant**: changing user input values must never create new JavaScript source, HTML elements, event handlers, out-of-policy URLs, or new access permissions.

## 16. Practical scenario: order administration page

A backend builds HTML as follows:

```js
function renderOrderPage(order) {
  return `
    <h1>Order</h1>
    <p id="customer"></p>
    <script>
      const name = "${order.customerName}";
      document.getElementById("customer").innerHTML = name;
    </script>
  `;
}
```

`order.customerName` comes from the database. Answer:

1. Why is a value already in the DB still untrusted data for JavaScript/HTML sinks?
2. Which **parsers** can process the contents of `order.customerName` in this example?
3. Does changing `innerHTML` to `textContent` resolve all risk from concatenating customer name into JavaScript source?
4. Why is `JSON.stringify(order.customerName)` alone insufficient to protect embedding inside HTML `<script>`?
5. What components are needed to redesign with external JS + JSON endpoint?
6. If server-rendering state to reduce requests, how can a `<script type="application/json">` data island be used?
7. After `JSON.parse`, which DOM API should display the customer name as text?
8. If constructing an invoice URL from an ID, what checks/encodings are needed?
9. If the page shows an “export invoice” button, where is export permission verified?
10. What test proves a value containing `</script>` does not break HTML structure or spawn extra scripts?

### 16.1. Suggested improvement with a server-rendered data island

Server:

```ts
function renderOrderPage(order: {
  customerName: string;
  code: string;
}) {
  // order must be loaded after authorization check.
  const state = jsonForHtmlScript({
    customerName: order.customerName,
    code: order.code,
  });

  return `
    <!doctype html>
    <html lang="vi">
      <head><meta charset="utf-8"></head>
      <body>
        <h1>Order</h1>
        <p id="customer"></p>
        <script id="order-state" type="application/json">${state}</script>
        <script src="/static/order.js" defer></script>
      </body>
    </html>
  `;
}
```

File `/static/order.js`:

```js
const stateNode = document.getElementById("order-state");
const state = JSON.parse(stateNode.textContent);

if (!state || typeof state.customerName !== "string") {
  throw new Error("Invalid state");
}

document.getElementById("customer").textContent =
  state.customerName;
```

**Analysis:** JavaScript source in `order.js` is static; state is HTML-safe-serialized JSON; the HTML parser cannot prematurely close the data island using `<` from data; the DOM updates via a text sink. Add validation, order authorization, length limits, CSP, and error handling suited to a real application.

### 16.2. Why not only switch `innerHTML`?

Suppose this line remained:

```js
const name = "${order.customerName}";
```

…raw-concatenated by the server into inline code. Then a value containing JavaScript syntax or an HTML end tag can still break boundaries **before** code assigns to `textContent`. Choosing a safe DOM sink is necessary, **yet you must simultaneously protect the data → JavaScript source boundary**.

### 16.3. Approach with no inline data

The backend exposes `GET /api/orders/:id` and returns JSON with `Content-Type: application/json`. External JavaScript uses `fetch`, validates the response, and assigns `textContent`. This is often a simpler architecture if the app does not require initial state embedded directly in HTML.

## 17. Code review checklist

- [ ] Inventoried all places where untrusted data enters HTML, scripts, event handlers, URLs, or the DOM.
- [ ] Preferred **external JavaScript + JSON API** or HTML-safe-serialized JSON data islands, avoiding concatenating raw input into inline JavaScript.
- [ ] When embedding JSON in `<script>`, handled `<` (and other sensitive characters per helper) to prevent `</script>` from closing the HTML parser early.
- [ ] Not treating `JSON.stringify` alone as an HTML-safe serializer in all cases.
- [ ] No raw strings placed into JavaScript source with manually concatenated quotes, template literals, or dynamic expressions.
- [ ] If using Jinja2, preferred `tojson` in the right context; with Django, used `json_script` where appropriate.
- [ ] Not confusing HTML text/attribute encoding, URL encoding, and JavaScript/JSON serialization.
- [ ] Not generating event-handler attributes like `onclick` from input; using `addEventListener` and fixed code.
- [ ] DOM text uses `textContent`/`value`/`createTextNode`; avoided `innerHTML`/`outerHTML`/`insertAdjacentHTML` with raw input.
- [ ] When rich HTML is needed, a suitable sanitizer/allowlist is present and tested in real browsers.
- [ ] Input is never passed to `eval`, `new Function`, string `setTimeout`, or code-execution sinks.
- [ ] `href`/`src`/`action` URLs are checked for scheme, host, and purpose, not merely HTML-escaped.
- [ ] HTML attribute contexts use proper quotes and encoding; data islands are not placed verbatim inside double-quoted attributes.
- [ ] Data embedded in the DOM contains only authorized fields, with no access tokens, secrets, private fields, or out-of-scope objects.
- [ ] Read/write/export data APIs still check authentication and object-level authorization independently of the UI.
- [ ] CSP is designed per threat model, restricts out-of-policy scripts, and does not use `unsafe-inline` as a primary fix.
- [ ] Trusted Types is treated as a controlled supplementary layer, not an automatic sanitizer.
- [ ] Tested `</script>`, quotes, backslashes, HTML tag-like text, Unicode, `U+2028`/`U+2029`, and template literal syntax.
- [ ] Integration tests verify HTML parser/DOM, script element count, event handlers, network side effects, and CSP violations.
- [ ] Data stored in DB/webhooks/queues is encoded at the **current output**, never trusting historical escaping.
- [ ] When data flows onward to SQL, LDAP, shell, templates, or AI prompts, protections matching the **new sink** are applied.

## Key takeaways

**JavaScript context encoding is not merely escaping quotes.** When HTML contains JavaScript, data can pass through the **HTML parser before the JavaScript parser**. Thus `</script>` inside a JSON value can close the script element if the server only calls `JSON.stringify` without encoding for HTML embedding.

The easiest-to-verify design is **keeping JavaScript source static** and passing data via JSON APIs, or HTML-safe JSON data islands read with `JSON.parse`. When placing JSON literals inside `<script>` is unavoidable, use a proper serializer that protects `<`, line separators, and related characters rather than concatenating raw strings. After parsing, use **DOM text sinks**, URL policies, contextual output encoding, and avoid any step re-evaluating data as code. CSP/Trusted Types, validation, authorization, data minimization, and browser testing are complementary defensive layers—never substitutes for separating **data from executable syntax**.
