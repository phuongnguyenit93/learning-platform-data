# JSON Encoder: Safe Data Serialization and Preserving Boundaries Across JSON, HTML, and JavaScript

> **Chapter:** Output encoding  
> **Lesson:** JSON encoder  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — examines injection when untrusted data is interpreted as statements, queries, or executable syntax. Topics connect SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; defensive techniques include parameterization, output encoding, testing, and context-aware controls.

## Learning Objectives

After completing this lesson, learners can:

1. Explain how a **JSON encoder/serializer** converts data structures into syntactically valid JSON text, and how it differs from URL encoding, HTML escaping, or JavaScript source escaping.
2. List the characters requiring escaping in JSON strings: double quotes, backslashes, control characters, and Unicode representations.
3. Distinguish **JSON returned via HTTP with `application/json` MIME** from **JSON embedded inside HTML/scripts/attributes**, which crosses multiple parsers.
4. Explain why `JSON.stringify`/`json.dumps` **do not prevent `</script>` from closing a script tag** when used in the wrong context; know how to convert `<` into a JSON escape before embedding.
5. Use standard APIs in JavaScript/Node.js, Python/Flask/Jinja2, Java/Jackson, Go, .NET, and PHP to serialize and serve JSON.
6. Avoid manual JSON concatenation, double encoding, `eval`/`Function` parsing, uncontrolled JSONP, and misuse of HTML/script sinks.
7. Validate input with schemas, apply **response DTO/field allowlists**, enforce byte/depth limits and authorization, and never mistake encoding for access control.
8. Write tests for round-trips, quotes, backslashes, CR/LF, Unicode, HTML/script-looking text, MIME types, and error paths.
9. Make sound decisions across the **context matrix**: JSON API, HTML text, HTML attribute, inline JavaScript, JSON-LD, and DOM.

## 1. What Problem Does a JSON Encoder Solve?

An application needs to send data from server to client:

```json
{
  "id": "DOC-42",
  "name": "Báo cáo \"tháng 11\".pdf",
  "downloadable": true
}
```

A user-supplied filename or message can contain `"`, backslashes, newlines, Unicode characters, HTML-looking text, and characters meaningful to other parsers.

If you build JSON via string concatenation:

```javascript
// Unsafe syntactically and semantically:
const responseText =
  '{"name":"' + userProvidedName + '"}';
```

a value containing `"` or a newline can break JSON structure, inject extra fields, crash parsers, or cause gateway/client discrepancies.

A **JSON encoder** accepts **data values**—strings, numbers, booleans, arrays, objects, null—and produces a **valid JSON representation**. It adds quotes, escapes JSON-special characters, and traverses collections consistently.

In Node.js, the standard encoder is `JSON.stringify`; in Python, `json.dumps`; in Java, `ObjectMapper.writeValueAsString`; in Go, `json.Marshal`; in .NET, `JsonSerializer.Serialize`.

**Primary goal:** data remains represented as **JSON values**, never promoted into structural syntax of the JSON document.

## 2. JSON Is a Data Format, Not JavaScript Statements

Despite the name *JavaScript Object Notation*, JSON is not arbitrary JavaScript source.

JSON supports a core set of types:

- Objects with string keys.
- Arrays.
- Strings.
- Numbers per JSON grammar.
- Booleans `true`/`false`.
- `null`.

JSON does not support:

- Comments `// ...`.
- Trailing commas.
- Function definitions/calls.
- `undefined`.
- BigInt literals like `42n`.
- `NaN`, `Infinity` in standard JSON.
- Unquoted object keys.
- Expressions like `1 + 2`.
- Regex literals or class instances.

Example:

```json
{"count": 2, "name": "An", "enabled": true}
```

is valid, whereas:

```javascript
// Not JSON:
{count: 1 + 1, name: "An", enabled: undefined}
```

is contextual JavaScript object expression syntax, not a JSON document.

**Never use `eval(jsonText)` to decode JSON.** Use a JSON parser such as `JSON.parse`, `json.loads`, `ObjectMapper.readValue`, or equivalent.

## 3. Source → Encoder → Sink: Boundary Diagram

```text
Untrusted data
 request / DB / webhook / filename / text
                  |
                  v
       Type and schema validation
                  |
                  v
        Server-owned response DTO
                  |
                  v
          JSON encoder/serializer
                  |
       +----------+-----------+
       |                      |
       v                      v
HTTP application/json   Embedded in HTML
       |                      |
       v                      v
 JSON parser only       HTML parser first
       |                then JS/JSON parser
       v                      |
  Client object               v
                        Extra HTML-safe
                        embedding rules
```

**The exact same JSON string** can be safe as the body of an `application/json` response yet **unsafe if concatenated directly into HTML**.

The critical boundary is **which parser processes the bytes next**. If bytes reside inside an HTML document, the browser's HTML tokenizer reads them before any JavaScript/JSON parser gets a chance.

## 4. Context-Based Encoding Is Not One Generic Function

| Sink | Language/Syntax | Proper Defense |
|---|---|---|
| HTTP JSON body | JSON | Standard JSON serializer, accurate MIME/headers |
| HTML text node | HTML | HTML text escaping, template autoescape |
| HTML attribute | HTML attribute grammar | Attribute escaping and quoted attributes |
| Inline `<script>` JavaScript | HTML first, JavaScript second | Avoid inline; if mandatory, JS/JSON serialization **and** HTML script-boundary protection |
| `<script type="application/json">` | HTML raw text first, JSON second | JSON serialize, escape `<` to neutralize script closing |
| `data-*` attribute containing JSON | JSON then HTML attribute | JSON serialize, then HTML attribute escape |
| JavaScript DOM update | DOM APIs | `textContent`/safe binding, never `innerHTML` |
| URL/query parameter | URL grammar | URL component encoding, URL scheme/origin policy |
| CSS value | CSS grammar | Typed style API/allowlist, no raw CSS source |
| SQL query value | SQL grammar | Parameterized queries, not JSON escaping |
| Shell/CLI operand | Shell/argv semantics | Avoid shell concatenation; fixed executable and `argv` |
| HTTP header | Header grammar | Structured header API, field validation |
| CSV cell | CSV + spreadsheet formula grammar | CSV serialization and formula-safe export policy |

**JSON escaping only solves JSON grammar.** It does not make data trustworthy for HTML, SQL, shells, or template source.

## 5. Required Escapes Inside JSON Strings

Per JSON grammar, strings are wrapped in double quotes. Typical cases:

| Character/Group | JSON Representation | Meaning |
|---|---|---|
| Double quote `"` | `\"` | Does not terminate the string early |
| Backslash `\` | `\\` | Does not start an arbitrary escape |
| Backspace U+0008 | `\b` | Control char escape |
| Form feed U+000C | `\f` | Control char escape |
| Newline U+000A | `\n` | No literal LF allowed in JSON strings |
| Carriage return U+000D | `\r` | No literal CR allowed |
| Tab U+0009 | `\t` | Control char escape |
| Control U+0000–U+001F | `\u00XX` when no short form exists | Mandatory escape |
| Solidus `/` | `\/` *optional* | Not required by JSON grammar |
| Ordinary Unicode letters | Literal Unicode or `\uXXXX` | Depends on serializer/options |

Example in-memory string:

```text
Tên: "Tài liệu"
Dòng hai\temp
```

JSON representation may be:

```json
{"description":"Tên: \"Tài liệu\"\nDòng hai\\temp"}
```

**Note:** the source string in the text example has two physical lines; the string in the JSON code block contains escape sequences only. JSON strings must never contain literal unescaped U+000A.

## 6. Not Every Character Resembling a "Payload" Should Be Deleted

A user can enter legitimate content:

```text
Nhóm nghiên cứu viết: <section> và dùng dấu "quote".
```

The JSON encoder must **preserve the data value**, rather than silently stripping `<`, `>`, quotes, or slashes.

Example:

```javascript
const value = {
  note: '<section title="Mẫu">Nội dung</section>'
};

const serialized = JSON.stringify(value);
const decoded = JSON.parse(serialized);

console.assert(decoded.note === value.note);
```

In a JSON response with the proper MIME type, this string remains a plain string. If the client assigns `note` to `element.textContent`, it renders safely as text.

Conversely, if the client runs `element.innerHTML = note`, the browser parses it as HTML. That is a different **HTML/DOM sink**, not a bug in the JSON encoder.

**Do not confuse encoding with content policy.** Business validation decides which data is accepted; output encoding decides whether the parser at the display point treats it as data or syntax.

## 7. JavaScript: Using `JSON.stringify`

```javascript
const payload = {
  filename: 'Báo cáo "A\\B".pdf',
  description: 'Dòng 1\nDòng 2',
  approved: false,
  tags: ["an toàn", "dữ liệu"],
  count: 2,
  metadata: null
};

const jsonText = JSON.stringify(payload);
const restored = JSON.parse(jsonText);

console.assert(restored.filename === payload.filename);
console.assert(restored.description === payload.description);
console.assert(restored.tags[0] === "an toàn");
```

`JSON.stringify` automatically handles:

- Quotes and JSON punctuation.
- Escaping quotes, backslashes, and control characters in strings.
- Nested arrays/objects.
- `true`/`false`/`null` and JSON numbers.
- Unicode representation per the JavaScript engine.

What it **does not** do:

- Authenticate users or validate schemas.
- Strip secret fields from objects.
- Bound serialized data per business policy.
- Make strings safe for every HTML/JavaScript context.
- Prevent browsers from executing HTML if the string is assigned to `innerHTML`.

**Never write a manual `escapeJson` function to replace `JSON.stringify`.**

## 8. Round-Trip Semantics: Serialize Then Parse

A core property:

```text
value
  |
  v
JSON encoder
  |
  v
serialized JSON text
  |
  v
JSON decoder
  |
  v
semantically equivalent JSON value
```

For values wholly within the JSON data model, the decoded result should be data-equivalent.

However, round-tripping has important limits:

- JSON does not preserve prototypes or methods of JavaScript class instances.
- JavaScript `Date` is normally converted to an ISO string via `toJSON()`.
- `Map`/`Set` do not serialize to expected JSON structures without explicit mapping.
- Integers exceeding `Number.MAX_SAFE_INTEGER` may lose precision through JavaScript `Number`.
- `undefined`/functions/symbols lack standard JSON representations.
- `NaN` and `Infinity` are outside standard JSON.
- Object property order is not a business contract unless governed by an explicit canonicalization rule.

**Round-trips must be tested on real response DTOs**, never expecting serializers to preserve all runtime object traits.

## 9. `JSON.stringify`: `undefined`, Functions, and Symbols

In JavaScript:

```javascript
const obj = {
  name: "An",
  optional: undefined,
  callback: () => {},
  marker: Symbol("id")
};

console.log(JSON.stringify(obj)); // {"name":"An"}

console.log(JSON.stringify([undefined])); // [null]
console.log(JSON.stringify(undefined));   // undefined
```

A top-level `undefined` returns the **JavaScript value `undefined`**, not the JSON text `"undefined"`.

Therefore:

- Never assume `JSON.stringify(value)` always returns a string.
- Define a response schema/DTO before serializing.
- Never send an arbitrary body when the serialization result is `undefined`.
- Never rely on omission of `undefined` as a field-level authorization mechanism.
- For optional fields, define explicit missing vs. `null` semantics.
- Test how response parsers/clients behave on missing fields and explicit `null`.

A clean API contract avoids forcing clients to infer permissions or state from fields accidentally omitted by the JavaScript runtime.

## 10. `JSON.stringify`: Non-Finite Numbers, `BigInt`, Cycles, and Hooks

Notable cases:

```javascript
console.log(JSON.stringify({x: NaN, y: Infinity}));
// {"x":null,"y":null}

console.log(JSON.stringify([NaN, -Infinity]));
// [null,null]

// JSON.stringify({id: 42n}) throws TypeError.
// Object graphs with cycles also throw TypeError.
```

For objects with `toJSON` or getters, `JSON.stringify` can **execute code** while reading values. This matters if serializing complex runtime objects instead of plain validated DTOs.

Defenses:

1. Construct a **response object of primitive JSON values** and schema-defined nested DTOs.
2. Never serialize models/entities directly if they hold secrets or complex virtual getters.
3. Specify how `BigInt`/decimal/money values are represented—as strings or numbers within safe integer bounds.
4. Reject non-finite values when the business contract requires it.
5. Handle serialization errors as application failures; never return misleading partial responses.
6. Never treat `JSON.stringify` as a sandbox for arbitrary objects with custom methods/getters.

## 11. Risks of Manual JSON Concatenation

Example of an API assembling responses manually:

```javascript
// Anti-pattern:
function jsonResponseUnsafe(username) {
  return '{"username":"' + username + '","enabled":true}';
}
```

With the name `An "Junior"`, the output is no longer valid JSON. With backslashes or newlines, parsers may misread it or reject it.

Solution:

```javascript
function jsonResponseSafe(username) {
  return JSON.stringify({
    username,
    enabled: true
  });
}
```

**Regardless of input**, a proper encoder ensures `username` remains a string value in the JSON parse tree.

Avoid similar anti-patterns:

```python
# Wrong:
body = '{"username":"' + username + '"}'
```

```java
// Wrong:
String body = "{\"username\":\"" + username + "\"}";
```

By constructing **typed objects** and calling a serializer, the application avoids manually deciding quote, newline, and Unicode escaping rules.

## 12. JSON Encoding vs. JSON Parsing: Two Opposite Directions

- **Encoding/serialization:** object → JSON text.
- **Decoding/parsing:** JSON text → object.

Different protections apply:

| Direction | Core Issue | Control |
|---|---|---|
| Encode | Data concatenated into invalid JSON syntax | JSON serializer |
| Decode | Input wrong type/shape/depth or oversized | Byte/parser/schema limits |
| Encode into HTML | HTML parser reads text before JSON parser | HTML-safe embedding |
| Decode then update DB | Mass assignment/NoSQL operators | DTO + field allowlist + authorization |
| Encode then client calls `innerHTML` | DOM HTML injection/XSS | `textContent`/safe DOM APIs |
| Encode into URL | URL scheme/path confusion | URL encoding + allowed origin/route |
| Encode to log/CSV | CRLF/CSV formula injection | Structured logging/CSV formula policy |

An API can serialize validly yet still transmit excessive data or feed values into dangerous sinks. **Valid JSON syntax is a necessary condition, not the entire security contract.**

## 13. JSON Responses Over HTTP Are the Baseline Use Case

A proper JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"documentId":"DOC-42","filename":"Báo cáo \"A\".pdf"}
```

In modern APIs, frameworks typically manage the content type and serialization.

Points to check:

- `Content-Type` header specifies **JSON**, never returning `text/html` due to calling the wrong framework response API.
- `X-Content-Type-Options: nosniff` provides defense in depth for MIME handling; it does not replace an accurate MIME type.
- Disable arbitrary JSONP/callback wrapping.
- Enforce authentication/authorization before returning sensitive fields.
- Configure CORS strictly for allowed origins rather than granting arbitrary cross-origin reads.
- Match session cookies and CSRF policies to the endpoint/method type.
- Set caching headers appropriate to response sensitivity.
- Enforce response byte/resource limits for potentially large datasets.
- Never turn serialized JSON into HTML by concatenating it into an uncontrolled template.

**HTTP JSON responses do not need HTML escaping across the entire body.** Doing so corrupts JSON or alters content when HTML escaping is misapplied to structure.

## 14. Node.js/Express: `res.json` Instead of Manual Body Concatenation

```javascript
const express = require("express");
const app = express();

app.get("/api/documents/:id", async (req, res) => {
  const document = await loadAuthorizedDocument(
    req.user, req.params.id
  );

  const dto = {
    id: document.id,
    filename: document.originalFilename,
    status: document.status
  };

  res.set("X-Content-Type-Options", "nosniff");
  return res.status(200).json(dto);
});
```

Explanation:

- `loadAuthorizedDocument` is an illustrative dependency; real apps must verify **actor/tenant/document access**.
- `res.json(dto)` uses JSON serialization and sets the matching MIME type per framework.
- The DTO includes only permitted fields—**never pass the raw DB entity** if it contains secrets.
- Never add a JSONP option allowing request-supplied callbacks.
- For large streaming data, design pagination/bounded serialization.

Note that frameworks vary in their **JSON escaping settings**. A valid JSON response does not automatically mean a framework-generated string can be copied verbatim into an inline `<script>` safely.

## 15. Browser Client: `response.json()` Followed by Safe DOM Sinks

```javascript
async function showFilename(documentId, labelElement) {
  const response = await fetch(
    "/api/documents/" + encodeURIComponent(documentId),
    { credentials: "same-origin" }
  );

  if (!response.ok) {
    throw new Error("Document request failed");
  }

  const dto = await response.json();

  if (typeof dto.filename !== "string") {
    throw new TypeError("Unexpected API response");
  }

  labelElement.textContent = dto.filename;
}
```

`response.json()` parses the response as JSON without executing response text as JavaScript source. `textContent` renders `filename` as text without parsing HTML markup.

Wrong direction:

```javascript
// Do not use with text from a JSON response:
labelElement.innerHTML = dto.filename;
```

If the product genuinely supports rich HTML, a dedicated HTML sanitization and DOM policy is required. **A JSON decoder is not an HTML sanitizer.**

## 16. Special Hazard: JSON Embedded in HTML

Server-side rendering often embeds initial state in the page:

```html
<script>
  window.initialData = {"filename":"report.pdf"};
</script>
```

A common mistake:

```text
Server serializes user data with a standard JSON serializer.
Then concatenates the JSON text inside <script> content.
Developer concludes: "It's JSON-encoded so it's definitely safe."
```

However, the browser's **HTML parser runs before the JavaScript parser**. It does not track whether content inside `window.initialData` is a JSON string or expression; once it spots a matching **closing script tag**, it can terminate the script element.

A filename containing `</script>` (or another sequence recognized by the HTML parser) can break the HTML boundary even when the string is validly JSON-encoded.

**This is a context-embedding bug, not a JSON syntax violation.**

## 17. Why Does `JSON.stringify` Not Automatically Escape `<`?

Example:

```javascript
const filename = "</script><p>Tên tệp</p>";

const json = JSON.stringify({ filename });

console.log(json);
// {"filename":"</script><p>Tên tệp</p>"}
```

This is **valid JSON**. Yet if inserted verbatim into HTML raw text:

```html
<script>
  window.initialData = {"filename":"</script><p>Tên tệp</p>"};
</script>
```

the HTML parser can terminate `<script>` at `</script>` inside the JSON string and process the remainder as HTML. If the remainder holds active markup or scripts, that becomes an XSS sink.

You do not need to simulate a malicious command to prove the bug: plain text like `</script><p>...` suffices to show the **parser boundary failure**.

Key insight: **backslash escaping of JSON quotes has no effect on HTML end-tag recognition**. The HTML parser does not apply JSON grammar when scanning for the end of a script tag.

## 18. HTML-Safe JSON Embedding: Escape `<` After Serialization

A common technique: **serialize JSON first**, then replace `<` inside the **serialized JSON text** with its equivalent JSON escape `\u003c`.

JavaScript example:

```javascript
function htmlSafeJsonText(value) {
  const json = JSON.stringify(value);

  if (typeof json !== "string") {
    throw new TypeError("Expected JSON-serializable value");
  }

  return json.replace(/</g, "\\u003c");
}

const state = {
  filename: "</script><p>Tên tệp</p>"
};

const safe = htmlSafeJsonText(state);

console.assert(!safe.includes("</script>"));
console.assert(JSON.parse(safe).filename === state.filename);
```

Why is this valid within this scope?

- Replacing `<` with `\u003c` inside a serialized JSON string does not alter **the value after `JSON.parse`**.
- The HTML parser never sees a literal `<` to match `</script>` at that spot.
- `JSON.parse` decodes `\u003c` back to `<` when the data is consumed as data.
- Always apply the transformation to the **serialized JSON**, not before JSON serialization (which would escape the backslash again).

You can also escape `>`, `&`, U+2028/U+2029, and other characters for compatibility; verify every replacement **still yields valid JSON**.

**Never HTML-encode JSON source by turning quotes into `&quot;` inside raw `<script>`**; HTML entities are not decoded like HTML text/attributes inside a script raw-text context.

## 19. Script Data Blocks Do Not Remove the HTML-Parser Boundary

Another option to avoid executing inline JavaScript:

```html
<script id="bootstrap-data" type="application/json">
{"filename":"report.pdf"}
</script>
```

Then the client reads:

```javascript
const node = document.getElementById("bootstrap-data");
const bootstrap = JSON.parse(node.textContent);
```

Advantages:

- Content inside `type="application/json"` is not executable JavaScript.
- The client invokes an explicit JSON parser.
- Reduces reliance on inline script execution and aligns better with CSP architectures.

**However, the HTML parser still recognizes `</script>` inside any script element, including `type="application/json"`.** If data contains a literal closing tag in serialized JSON, it can still end the element prematurely and expose the rest as HTML.

Therefore, the server must emit **HTML-safe serialized JSON text** (e.g., escaping `<` as `\u003c`) before placing it into the data block.

## 20. Using a Separate API Instead of Embedding JSON: Easier to Control

In many applications, a simpler option is fetching data via an endpoint:

```text
GET /page
   -> HTML shell

GET /api/bootstrap
   -> application/json
   -> fetch().json()
   -> safe DOM bindings
```

Advantages:

- No `</script>` embedding hazard.
- Cleanly separates CSP, HTML, and JSON responsibilities.
- API can enforce its own caching/authorization.
- Avoids generating inline scripts from user data.
- Easy to apply typed schemas and test responses.

Disadvantages:

- Adds a request or client coordination step.
- May affect SSR hydration/time-to-interactive.
- Cookies/CORS/CSRF/caching still require design.

There is no rule forcing `fetch` everywhere; **server-rendered state can be safe** with an HTML-safe serializer, provided the parser boundary is clearly understood.

## 21. JSON in an HTML Attribute: Requires Two Layers of Encoding

A template wants to store JSON inside `data-config`:

```html
<div id="card" data-config='{"name":"report.pdf"}'></div>
```

JSON text can contain single quotes `'` (JSON does not require escaping apostrophes). Placed directly into a **single-quoted HTML attribute**, `'` can terminate the attribute early.

Correct pipeline:

```text
Typed data object
   |
   v
JSON serialize
   |
   v
HTML ATTRIBUTE escape (quotes + ampersand + angle brackets)
   |
   v
Write into quoted attribute
   |
   v
Browser HTML parser -> attribute value
   |
   v
JSON.parse(attribute value)
```

Python example:

```python
import json
from html import escape

payload = {"filename": "An's <b>report</b>.pdf"}

json_text = json.dumps(payload, ensure_ascii=False)
attribute_text = escape(json_text, quote=True)

html_fragment = (
    '<div id="card" data-config="' +
    attribute_text +
    '"></div>'
)
```

Here `html.escape(..., quote=True)` targets the **attribute value**. The browser decodes HTML character references when creating the DOM attribute; the client reads `getAttribute("data-config")` and calls `JSON.parse`.

**Never use `html.escape` as a replacement for JSON serialization**, and never place this attribute-escaped output directly inside `<script>` raw text.

## 22. HTML Text Context Is Not a JSON Context

A template might display JSON to the user as text:

```html
<pre id="debug"></pre>
```

Client:

```javascript
const debugNode = document.getElementById("debug");
const jsonText = JSON.stringify({
  filename: "<p>report</p>"
}, null, 2);

debugNode.textContent = jsonText;
```

This is safe from HTML parsing because `textContent` creates no elements from `<`.

In a server-side HTML template:

```jinja2
<pre>{{ json_display_text }}</pre>
```

With proper HTML text autoescaping, the JSON content displays literally rather than being interpreted as browser markup.

However, **displayed JSON text** differs from **embedded JSON meant to be parsed**. If HTML-escaped for display, the HTML source string is no longer literal JSON text; the client must read from DOM/`textContent` as designed.

## 23. Avoid Inline Event Handlers and `javascript:` URLs

Never use a JSON encoder as an excuse to place data into:

```html
<!-- Do not put raw JSON/strings into inline handlers: -->
<button onclick="handleData(/* user-controlled source */)">Mở</button>
```

Or:

```text
href="javascript:..."
```

These are **JavaScript source / URL scheme sinks** with different protections that easily lead to XSS.

Better approach:

```javascript
const button = document.getElementById("open-button");
button.addEventListener("click", () => {
  handleData(validatedConfig);
});
```

And use safe DOM APIs to write text.

**Inline handlers are unnecessary in modern applications**; avoiding them reduces the contexts requiring manual escaping and makes CSP more effective.

## 24. U+2028/U+2029 and JavaScript Embedding Compatibility

Two Unicode characters worth knowing:

- U+2028 LINE SEPARATOR.
- U+2029 PARAGRAPH SEPARATOR.

In JSON strings, valid Unicode characters may appear literally or as `\u2028`/`\u2029`. Historically, JavaScript engines differed when embedding them directly into **JavaScript source**; modern ECMAScript supports the "JSON superset" better than older editions.

Pragmatic rule:

- If transmitted via `application/json` and parsed with a JSON parser, JavaScript source grammar does not apply.
- If embedded into an inline `<script>`, escape U+2028/U+2029 as a compatibility layer for older engines/toolchains.
- Avoid writing a custom JSON encoder; use a library offering appropriate HTML-safe/JS-safe options.
- Test against **real target runtimes/clients** rather than claiming every JSON string literal equals a JS literal across all historical engines.

**Escaping `<` for the HTML script boundary and escaping U+2028/U+2029 for compatibility solve two distinct problems.**

## 25. HTML-Safe Transformations Must Keep JSON Parseable

You can write an encoder for `<script>` embedding using **post-serialization transforms**. Node.js example:

```javascript
function jsonForScriptElement(value) {
  const json = JSON.stringify(value);

  if (typeof json !== "string") {
    throw new TypeError("JSON object expected");
  }

  return json
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const original = {
  title: "</script><p>& ' \"</p>",
  note: "Dòng\nmới"
};

const embedded = jsonForScriptElement(original);

console.assert(!embedded.includes("</script>"));
console.assert(
  JSON.parse(embedded).title === original.title
);
```

Key points:

1. `JSON.stringify` runs **before** replacements.
2. Replacement strings are `\` + `u` + four hex digits **inside JSON text**, not actual `<`, `>`, `&` characters.
3. Upon parsing, the original data is restored.
4. `</script>` no longer appears literally in HTML source.
5. Never use the result as an HTML attribute **without attribute escaping**.
6. If emitted into JavaScript source, CSP/script policy and control of data/root expressions remain necessary.
7. Serializers vary in options; you do not need a hand-rolled transform if your framework supplies a tested dedicated helper.

## 26. Do Not Escape First and Serialize Second

An anti-pattern is pre-processing input:

```javascript
const name = "<report>";
const preEscaped = name.replace(/</g, "\\u003c");

const json = JSON.stringify({ name: preEscaped });
```

Here `preEscaped` holds literal `\`, `u`, `0`, ... characters. `JSON.stringify` will escape the backslash a second time.

When calling `JSON.parse(json)`, the result is the literal text `\u003c`, **not the original `<`**. This is a **double encoding / wrong pipeline order** bug.

Correct order:

```text
Untrusted original data
       |
       v
Serialize as JSON
       |
       v
Apply embedding-context encoding to serialized JSON text
       |
       v
Insert into target context
```

Prefer dedicated APIs like a framework's `tojson` helper instead of stacking multiple hand-written `escape...` functions, where ordering bugs easily creep in.

## 27. Python `json.dumps`: Strictness and Unicode

Python stdlib:

```python
import json

data = {
    "filename": 'Báo cáo "An".pdf',
    "note": "Dòng 1\nDòng 2",
    "enabled": True,
    "count": 2,
    "other": None
}

encoded = json.dumps(
    data,
    ensure_ascii=False,
    allow_nan=False,
    separators=(",", ":")
)

decoded = json.loads(encoded)
assert decoded == data
```

Notes:

- `ensure_ascii=False` lets non-ASCII Unicode appear as literal characters in JSON text; ensure output encoding (usually UTF-8) matches.
- `ensure_ascii=True` (default) escapes many non-ASCII characters; **it does not automatically escape `<` or `</script>`**.
- `allow_nan=False` rejects NaN/Infinity instead of emitting nonstandard tokens.
- `separators=(",", ":")` reduces whitespace and is not a security control.
- Python `json.dumps` throws `TypeError` on non-JSON-serializable objects; define DTOs upfront.
- For decimals/money, choose an exact-precision representation rather than blindly converting to `float`.

Never concatenate JSON strings manually to "avoid heavy libraries"; the stdlib encoder handles escaping and structure reliably.

## 28. Python: HTML-Safe JSON Text for Data Blocks

When embedding JSON server-side into `<script type="application/json">` without a framework helper, call `json.dumps` and replace `<` in the **serialized text**:

```python
import json

def json_for_script_element(value: object) -> str:
    serialized = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False
    )

    return (
        serialized
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )

data = {"filename": "</script><p>Mẫu</p>"}
safe = json_for_script_element(data)

assert "</script>" not in safe
assert json.loads(safe) == data
```

Notes:

- `"\\u003c"` in Python source represents the string **backslash + `u003c`**, i.e., a JSON escape sequence preserved in output.
- `"\u2028"` in source represents the real Unicode character U+2028, while `"\\u2028"` is the JSON escape sequence to emit.
- Avoid HTML `&lt;`/`&quot;` transformations on JSON source in raw script text; HTML entity decoding there does not match HTML text context.
- This function **is not for creating HTML attribute values** without attribute escaping.
- The HTML wrapper and insertion slot remain controlled by a trusted server template.
- Insert exactly one serialized JSON value; never concatenate arbitrarily into other script language constructs.

**Never call `json_for_script_element(userProvidedJsonString)` expecting it to validate shape.** It will serialize the entire string as a single JSON string value rather than validating business structure.

## 29. Flask: `jsonify` for APIs

In Flask, return objects via `jsonify` or the app-configured JSON provider instead of building response strings manually.

```python
from flask import Flask, jsonify, abort

app = Flask(__name__)

@app.get("/api/documents/<document_id>")
def get_document_api(document_id: str):
    # Demo: load_authorized_document must exist and verify
    # permissions against the actual user/tenant.
    document = load_authorized_document(document_id)

    if document is None:
        abort(404)

    response = jsonify({
        "id": document.id,
        "filename": document.original_filename,
        "status": document.status
    })

    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
```

Implement properly:

1. `load_authorized_document` must use a verified principal/tenant from the authentication context; this snippet is not complete authorization.
2. Returned data must be a **field-allowlisted response DTO**, not a raw ORM model.
3. Configure the app's JSON provider consistently for custom types, Unicode, and non-finite numbers.
4. Never use `render_template_string` to "optimize" JSON responses.
5. For sensitive data, configure cache headers and CORS per policy.
6. For errors, use a JSON error serializer; never concatenate raw filenames into response text.

Flask versions can vary in JSON provider details and custom serializer hooks; test on your actual runtime.

## 30. Jinja2/Flask: Use the `tojson` Filter When Embedding in Scripts

Jinja2 provides the `tojson` filter specifically to serialize values to JSON suitable for **HTML documents and `<script>` contexts**, subject to specific caveats for HTML attributes.

In a developer-owned template:

```jinja2
<script id="bootstrap-data" type="application/json">
  {{ bootstrap_data|tojson }}
</script>
```

Client:

```javascript
const dataNode = document.getElementById("bootstrap-data");
const initialState = JSON.parse(dataNode.textContent);
```

Or when a JavaScript object expression is needed inside a trusted script:

```jinja2
<script nonce="{{ csp_nonce }}">
  window.initialState = {{ bootstrap_data|tojson }};
</script>
```

Protections:

- `bootstrap_data` is an object/DTO, not a pre-serialized JSON string if the filter handles serialization.
- `tojson` escapes HTML-sensitive characters per Jinja2's policy, helping prevent end-tag injection when used properly.
- It does not mean the output can be dropped into **double-quoted raw HTML attributes**; Jinja2 guidance warns to avoid or handle attributes properly.
- `nonce` in the example is server-generated and configured in CSP per request; the placeholder alone does not create a safe CSP.
- Using a `type="application/json"` data block generally reduces the need for inline code assignments.
- `|safe` is not a substitute for `|tojson` on untrusted data.

**Never apply `|tojson` and treat the output as safe for SQL, shells, URL schemes, or HTML `innerHTML`.**

## 31. Jinja2: Do Not Misuse `tojson` Inside HTML Attributes

Dangerous example if misunderstood:

```jinja2
<!-- Do not place a JSON string containing " directly in a double-quoted attribute: -->
<div data-json="{{ data|tojson }}"></div>
```

JSON serializers emit double quotes `"` around keys and string values. If Jinja2 marks the filter's output as "safe" for script context, the HTML attribute can terminate prematurely.

Better approaches:

- Use `<script type="application/json">` with `|tojson`.
- Use a dedicated template/HTML attribute serializer applying **attribute escaping after JSON serialization**.
- If using a single-quoted attribute per framework guidance, verify how the filter handles apostrophes, forbid raw/mixed source, and add regression tests.
- Put just a resource ID in `data-id` instead of embedding a large JSON object when only an ID is needed.
- Serve JSON via an API endpoint and `fetch` when hydration logic allows.

Jinja2's `autoescape` may not run a second time on a value already marked safe by a filter. **Context always dictates how output is inserted.**

## 32. Java/Jackson: `ObjectMapper` for Syntactically Valid JSON

In Java, Jackson converts DTOs into JSON text:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.List;

record DocumentResponse(
    String id,
    String filename,
    List<String> tags
) {}

public final class JsonResponseDemo {
    private static final ObjectMapper MAPPER =
        new ObjectMapper();

    public static void main(String[] args)
            throws Exception {

        DocumentResponse payload = new DocumentResponse(
            "DOC-42",
            "Báo cáo \"tháng 11\".pdf",
            List.of("report", "draft")
        );

        String json = MAPPER.writeValueAsString(payload);
        DocumentResponse restored = MAPPER.readValue(
            json, DocumentResponse.class
        );

        if (!payload.filename().equals(restored.filename())) {
            throw new AssertionError("Round trip mismatch");
        }
    }
}
```

Key points:

- `ObjectMapper.writeValueAsString` handles quotes/strings/nested values per JSON grammar.
- `record` is a code-controlled DTO, not an ORM entity exposing every field.
- Jackson annotations/custom serializers can alter field names, formats, and emitted values.
- Never broadly enable default typing/polymorphic type metadata for untrusted JSON; deserialization hazards are a separate topic.
- In HTTP APIs, Spring/JAX-RS frameworks serialize response objects automatically without manually creating `String`s.
- `ObjectMapper` JSON output **does not guarantee HTML-script-safe embedding by default**; JSON APIs and HTML inline scripts are two distinct sinks.

## 33. Java/Jackson: HTML-Safe JSON After Serialization

One approach when JSON must be embedded inside `<script>`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public final class HtmlSafeJson {
    private static final ObjectMapper MAPPER =
        new ObjectMapper();

    public static String serializeForScriptElement(
        Object value
    ) throws Exception {
        String json = MAPPER.writeValueAsString(value);

        return json
            .replace("<", "\\u003c")
            .replace(">", "\\u003e")
            .replace("&", "\\u0026")
            .replace("\u2028", "\\u2028")
            .replace("\u2029", "\\u2029");
    }
}
```

Note that Java source processors and Unicode escape preprocessing rules can cause unexpected issues when **writing literal `\uXXXX` directly in source code**. Verify output through real tests and compilation. In practice, a custom **Jackson `CharacterEscapes`** or a tested framework HTML-safe helper is preferable when embedding JSON regularly.

If `writeValueAsString` runs on objects with arbitrary getters, custom serializers may execute code or leak unintended fields. Serialize purpose-built DTOs only.

**Never enable "escape non-ASCII" and assume `<` was escaped**: `<` is ASCII and may still appear raw.

## 34. Spring MVC: Return JSON DTOs Instead of Manual Strings

REST controller example:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;

record FileDto(
    String id,
    String filename,
    boolean downloadable
) {}

@RestController
@RequestMapping("/api/files")
class FileController {
    private final FileService files;

    FileController(FileService files) {
        this.files = files;
    }

    @GetMapping(
        value = "/{fileId}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public FileDto detail(@PathVariable String fileId) {
        FileRecord file = files.loadAuthorized(fileId);

        return new FileDto(
            file.id(),
            file.originalFilename(),
            file.downloadable()
        );
    }
}
```

Assumes `FileService`/`FileRecord` exist in the real application. This illustrates the **serialization boundary**, not a complete authentication/authorization system.

- `@RestController`/HTTP message converters serialize the DTO.
- `produces` establishes the response media type contract.
- Return only fields the client is authorized to read.
- Never return a manually concatenated JSON `String` unless there is a clear reason and a dedicated serializer.
- Never embed the result as HTML raw text.
- Enforce response headers, authorization, and error handling per deployment policy.

**Response DTOs decouple serialization policy from internal entity schemas**, reducing the risk of accidentally leaking fields like `role`, `token`, or private metadata.

## 35. Go `encoding/json`: `Marshal` and Default `EscapeHTML`

Go's `encoding/json` has notable default behavior: when marshaling strings, **it escapes certain HTML-significant characters by default** such as `<`, `>`, and `&`, along with U+2028/U+2029 as documented in the implementation.

Example:

```go
package main

import (
    "encoding/json"
    "fmt"
)

type FileInfo struct {
    Filename string `json:"filename"`
    Safe     bool   `json:"safe"`
}

func main() {
    data := FileInfo{
        Filename: "</script><p>Mẫu</p>",
        Safe:     true,
    }

    out, err := json.Marshal(data)
    if err != nil {
        panic(err)
    }

    fmt.Println(string(out))
    // '<' and '>' are JSON-escaped to \u003c and \u003e.
}
```

`json.Marshal` returns `[]byte` and an error; the application must handle errors from unsupported values or custom marshalers.

Security points:

- Go's default HTML escaping helps mitigate `</script>` issues when **JSON is properly embedded in an HTML script context**, yet does not replace CSP/DOM controls.
- `json.Encoder.SetEscapeHTML(false)` disables escaping HTML-sensitive characters. Only consider it when **the output is a genuine JSON body**, never copying raw bytes into HTML.
- Always use `json.Marshal`/`json.Encoder` instead of manual string concatenation.
- Use DTOs/types for large numbers and field visibility.
- Go struct tags only control field names; they do not enforce access control.

## 36. Go `net/http`: Use `Encoder` for JSON Responses

```go
package api

import (
    "encoding/json"
    "net/http"
)

type DocumentDto struct {
    ID       string `json:"id"`
    Filename string `json:"filename"`
}

func WriteDocument(w http.ResponseWriter, doc DocumentDto) {
    raw, err := json.Marshal(doc)
    if err != nil {
        http.Error(w, "Serialization failed", 500)
        return
    }

    w.Header().Set("Content-Type", "application/json; charset=utf-8")
    w.Header().Set("X-Content-Type-Options", "nosniff")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write(raw)
}
```

The body is marshaled **before writing HTTP status/headers** so that serialization errors can still change the response cleanly. Large streams need a different mechanism with partial-write handling.

Real applications must add:

- Authentication and authorization before calling `WriteDocument`.
- Type/field allowlist in `DocumentDto`.
- Error handling/observability for write failures if needed.
- Response-size/pagination limits.
- Cache controls for sensitive data.
- Never using JSON content as HTML template source.

Using `json.NewEncoder(w).Encode(dto)` directly is also syntactically safe for JSON, though once response writing begins it is harder to change HTTP status if encoding fails mid-stream. Choose based on requirements and payload size.

## 37. .NET `System.Text.Json`: Default Encoder

`System.Text.Json.JsonSerializer` serializes DTOs into JSON. Its default encoder applies an escaping policy covering many HTML-sensitive characters when JSON text is embedded in web contexts, though exact configuration details should be verified for your version.

C# example:

```csharp
using System;
using System.Text.Json;

public sealed record FileDto(
    string Id,
    string Filename,
    bool Downloadable
);

public static class Demo {
    public static void Main() {
        var dto = new FileDto(
            "DOC-42",
            "</script><p>Mẫu</p>",
            true
        );

        string json = JsonSerializer.Serialize(dto);
        FileDto? restored =
            JsonSerializer.Deserialize<FileDto>(json);

        if (restored?.Filename != dto.Filename) {
            throw new Exception("Round trip failed");
        }
    }
}
```

**Important:** `System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping` **relaxes escaping**. In some JSON API body scenarios that may be acceptable per policy, yet **never use it carelessly if the JSON goes straight into HTML/scripts**.

Even though the default encoder escapes HTML-sensitive characters, still prefer data blocks/framework helpers or dedicated JSON endpoints and test `</script>` on the real runtime.

## 38. ASP.NET Core: `Results.Json` and JSON DTOs

In ASP.NET Core Minimal APIs:

```csharp
app.MapGet("/api/documents/{id}", async (
    string id,
    IDocumentService service,
    ClaimsPrincipal user
) =>
{
    var doc = await service.LoadAuthorizedAsync(
        user, id
    );

    if (doc is null) {
        return Results.NotFound();
    }

    var dto = new {
        id = doc.Id,
        filename = doc.OriginalFilename,
        status = doc.Status
    };

    return Results.Json(dto);
});
```

This snippet is an **architectural example**; add the required `using` directives, dependency registration, and authentication middleware. `ClaimsPrincipal user` must be populated by configured authentication, never from a request field.

`Results.Json` uses the framework's serializer and HTTP response handling. The API must still design:

- Principal and resource-level authorization.
- Response DTO/field filtering.
- JSON serialization options and errors.
- CORS, CSRF policy, cookies, and caching.
- Response sizes, pagination, and rate limits.
- Never turning JSON results into executable JS source inside HTML.

Do not mistake `JsonSerializerOptions.WriteIndented` (pretty-printing) for a security-enhancing output encoding control.

## 39. PHP `json_encode` with HEX Flags When Embedding in HTML

PHP provides `json_encode` for JSON serialization. When emitting into an HTML script element, use the flags that escape HTML-boundary-sensitive characters:

```php
<?php
$data = [
    'filename' => '</script><p>Mẫu</p>',
    'approved' => false,
    'tags' => ['a', 'b']
];

$json = json_encode(
    $data,
    JSON_HEX_TAG |
    JSON_HEX_AMP |
    JSON_HEX_APOS |
    JSON_HEX_QUOT |
    JSON_THROW_ON_ERROR
);

echo '<script type="application/json" id="bootstrap">';
echo $json;
echo '</script>';
?>
```

Flags:

- `JSON_HEX_TAG` escapes angle brackets (especially `<`) in JSON text.
- `JSON_HEX_AMP` escapes ampersands.
- `JSON_HEX_APOS` escapes apostrophes.
- `JSON_HEX_QUOT` escapes double quotes inside string values accordingly.
- `JSON_THROW_ON_ERROR` avoids silently ignoring encoding failures.

Never rely on PHP `json_encode` escaping forward slashes under certain options as a complete solution: another developer could enable `JSON_UNESCAPED_SLASHES` and reintroduce literal `</script>`. **Escaping `<` directly for the HTML boundary is far safer than relying on slash escaping.**

For JSON API bodies, use `header('Content-Type: application/json; charset=utf-8')` and `json_encode`, with no script element needed.

## 40. JSON-LD and Other Script Data Types

A page may use structured data:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Bài viết"
}
</script>
```

Although the JavaScript engine does not execute `application/ld+json` as code, **the HTML parser still enforces the script end-tag boundary**. If `headline` comes from an external source, serialize JSON and then HTML-script-safe encode it, just like `type="application/json"`.

Avoid:

- Assembling JSON-LD manually via text concatenation.
- Embedding untrusted URLs in structured data without checking scheme/origin policy.
- Assuming that because `type` is not JavaScript, `</script>` is ignored by the browser.
- Sending HTML-encoded JSON-LD into a JSON API and decoding it improperly.
- Treating JSON-LD as an XSS control for other DOM/HTML parts of the page.

A single document can host multiple JSON contexts. **Apply the right helper for each insertion slot.**

## 41. JSONP Is JavaScript Source, Not JSON

**JSONP** is a legacy pattern returning data wrapped as a JavaScript call:

```javascript
callbackName({"id":"DOC-42"});
```

This is **no longer a pure JSON response**, but JavaScript code. If `callbackName` comes from the user without a strict allowlist/grammar, the app can emit dangerous source. Moreover, a JSONP endpoint can be loaded cross-origin as a script and carries a different security model from a JSON API.

Recommendations:

- Do not support JSONP unless the product genuinely requires it.
- Use `application/json` with a strict CORS policy.
- For legacy endpoints, restrict **callback identifiers** to a narrow server-defined grammar/allowlist, never arbitrary source strings.
- Enforce cache/cookie/session policies so sensitive data is not exposed.
- Maintain a migration plan and tests to retire JSONP whenever possible.

**Never assume `JSON.stringify(data)` makes `callback + "(" + json + ")"` safe** when `callback` is arbitrarily chosen externally.

## 42. JSON and XSSI / Historical Script Inclusion

Some older systems prepend a prefix to JSON responses to mitigate **JSON hijacking/XSSI** in historical browser/script-inclusion scenarios.

Distinctions to keep clear:

- A response prefixed with `)]}',` before the JSON body **is no longer standard JSON** if fed directly to `JSON.parse`; clients need a defined protocol-stripping step.
- It does not replace authentication, authorization, CORS/cookies, or sensitive data protection.
- Modern browsers and security models differ greatly from early JSON hijacking eras; any prefix choice must match real threat models and compatibility.
- Never treat a prefix as a permission check or CSRF defense.
- Never return sensitive JSON with wildcard CORS + credentials assuming a prefix saves it.
- Never use JSONP for data needing protection.

For new APIs, prefer **proper JSON MIME, properly configured CORS, token/cookie security, authentication/authorization**, and strict caching controls.

## 43. CORS, CSRF, and JSON Encoders Are Separate Layers

An application can serialize JSON validly yet leak data if:

- It returns another tenant's data due to BOLA/IDOR.
- CORS lets an unintended origin read credentialed responses.
- Cookie/session settings lack SameSite/CSRF protections for state-changing operations.
- CDN cache keys fail to partition by tenant/user.
- The API permits bulk querying without quotas.
- The response includes secrets despite valid JSON syntax.

A JSON encoder preserves **data syntax inside JSON**; it does not govern "who may receive the data." CORS is a configured **browser-enforced cross-origin read policy**, not a substitute for server authentication.

CSRF concerns **unauthorized execution of side-effecting requests** via browser-attached credentials; it is not solved by JSON escaping.

**Authorization, cookies, CORS, CSRF, and caching must be designed independently of the serializer.**

## 44. MIME Sniffing and Misinterpreted Content

If a service returns JSON without `Content-Type` or with `text/html`, clients/proxies/browsers may interpret the bytes differently than intended.

Recommended headers:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Here `Cache-Control: private, no-store` is an **illustrative policy for sensitive data**, not mandatory for every public JSON response.

Notes:

- `nosniff` enforces MIME consistency in supporting browsers; it does not turn arbitrary JSON into safe HTML.
- `application/json` does not replace JSON schema validation on the consumer.
- Public endpoints may allow controlled caching per policy.
- Content encodings like `gzip` require byte/decompression limits on the receiver.
- A JSON response containing embedded HTML-looking text remains safe unless the client feeds it to an HTML parser via an unsafe API.
- If the server sends a JSON file download, `Content-Disposition` needs its own serializer/filename policy.

## 45. JSON Encoding Does Not Guarantee Field-Level Authorization

Example response object containing fields:

```javascript
const userEntity = {
  id: "U42",
  displayName: "An",
  email: "an@example.test",
  passwordHash: "internal-only",
  mfaSecret: "internal-only",
  isAdmin: false
};

// Wrong: serializes the whole entity even though JSON syntax is valid.
res.json(userEntity);
```

The encoder will serialize `passwordHash`/`mfaSecret` as well if those properties are enumerable and unstripped. **There is no escaping bug**, yet it is a data disclosure vulnerability.

Use a response DTO:

```javascript
res.json({
  id: userEntity.id,
  displayName: userEntity.displayName
});
```

Include `email` only if the principal is authorized to read it. The defense here is **response schema and authorization**, not changing the encoding.

Also watch out for custom serialization hooks (`toJSON`, getters, Jackson annotations, Go exported fields, .NET property serializers) that might emit unintended fields.

## 46. Unicode, UTF-8, and Escape Sequences

JSON exchanged across open systems typically uses UTF-8, and JSON grammar permits Unicode characters either as literal text or as `\uXXXX` escapes.

Points to check:

- Transport, encoder, and decoder use consistent encoding.
- Invalid UTF-8 is handled explicitly without silently turning an access-checked string into another string.
- Surrogate pairs are handled properly for code points outside the BMP.
- Serializer modes like `ensure_ascii` or `EscapeNonAscii` do not automatically make data safe for the HTML script boundary.
- Unicode normalization does not prevent injection; it governs identity, comparisons, uniqueness, and display policy.
- JavaScript string length counts UTF-16 code units, which differs from Python `len` and JSON Schema character limits.
- JSON number precision can differ across engines.

JSON escape example:

```json
{"label":"\u0110\u01a1n h\u00e0ng"}
```

After `JSON.parse`, the client gets the corresponding text; whether it **renders** safely in the DOM still depends on `textContent`/framework escaping.

## 47. Duplicate JSON Keys: Encoder and Decoder Must Agree on Policy

A JSON object with repeated field names:

```json
{"role":"viewer","role":"admin"}
```

Some parsers accept the last value, some reject duplicates, and others behave differently. If a gateway validates the first value while the backend uses the last, security decisions can diverge.

Regarding encoding:

- When building a normal object/map/DTO, serializers should not emit duplicate keys.
- Custom serializers or raw JSON merging can produce duplicates if unguarded.
- Never concatenate two JSON fragments expecting keys to "merge safely."
- At untrusted **input** boundaries, adopt a consistent policy across layers—either reject duplicates or normalize deterministically.
- At output boundaries, test how consumers/gateways handle the JSON structure per contract.
- Never conclude from a successful `JSON.parse` that data passed schema/business validation.

**JSON encoding does not fix parser discrepancies when sender and receiver make different assumptions about keys and numbers.**

## 48. Number Precision and `BigInt` Across JSON APIs

JSON defines a number grammar, yet runtimes use different numeric types.

For instance, a database integer ID or monetary value may exceed JavaScript `Number`'s exact range:

```text
Server integer: 9007199254740993
JavaScript Number: cannot represent this value accurately
```

If an API transmits that number to a browser, `JSON.parse` can lose precision.

Contract-driven solutions:

- Transmit large identifiers as **strings**.
- Represent money as **integer minor units within safe integer range**, decimal strings, or a unified decimal schema.
- Never cast `BigInt` to `Number` just to silence a `JSON.stringify` error.
- Validate numeric ranges at both producer and consumer.
- Never use JSON numbers for hash/signature canonical input without explicit canonicalization and numeric semantics.

**This is a data integrity issue**: syntactically valid encoding can still corrupt data through number-type mapping.

## 49. Date/Time and Custom Serialization

Runtimes represent time differently:

- JS `Date.toJSON()` normally emits an ISO timestamp string.
- Python `json.dumps` does not serialize `datetime` by default and requires explicit mapping.
- Java Jackson uses dedicated modules/configs for Java Time.
- .NET `System.Text.Json` provides converters for runtime date/time types.
- Go `time.Time` marshals in its standard format, whose representation can vary with precision/timezone.

An API contract should specify:

```json
{
  "createdAt": "2026-11-30T08:00:00Z"
}
```

Timestamps need a timezone/UTC policy, stable format, and producer/consumer tests.

Avoid manual construction:

```javascript
res.send('{"createdAt":"' + dateObject + '"}');
```

because `Date.toString` uses a locale/format incompatible with the JSON timestamp contract. Use typed DTOs and a configured serializer.

## 50. JSON Canonicalization, Signatures, and Hashes

JSON objects do not generally have a **single byte representation**: whitespace, member ordering, string escaping, and number formatting can differ while encoding the same logical value.

For example:

```json
{"a":1,"b":"X"}
```

and:

```json
{ "b": "\u0058", "a": 1 }
```

decode to equivalent values yet have different bytes.

When signing or hashing messages:

- Never assume `JSON.stringify` in two languages yields identical bytes.
- Use a formally specified canonicalization standard (such as JCS/RFC 8785 when applicable and implemented faithfully).
- Govern duplicate keys, numbers, Unicode handling, and encoder options.
- Sign **the exact bytes** verified by the protocol.
- Never parse and re-serialize before signature verification if the protocol signs raw bytes without defined canonicalization.
- Use appropriate signing keys/algorithms and anti-replay controls.

**A JSON serializer used for ordinary APIs is not automatically a canonical signature encoder.**

## 51. JSON Output Size and Resource Exhaustion

A response can be 100% valid JSON yet exhaust server or browser resources due to:

- Oversized object graphs.
- Circular references or recursive serializers.
- Arrays with millions of elements.
- Huge strings or heavily duplicated fields.
- Expensive custom getters/`toJSON` hooks.
- Excessive pretty-print indentation.
- Response buffering/copying and network egress.
- Logging entire massive JSON responses.
- Client-side `JSON.parse` on the main thread for huge payloads.

Limits:

1. Pagination, max page sizes, field-selection allowlists.
2. DTO construction free of unbounded graphs or cycles.
3. Bounded serialization/output bytes where feasible.
4. Streaming JSON/NDJSON when genuinely needed, with backpressure.
5. CPU/memory/time quotas for workers.
6. Per-principal caps on record counts and export jobs.
7. Never dump full responses into logs.
8. Client performance budgets.

**Security does not end when an encoder throws no exceptions.** A JSON response can cause DoS even with zero injection syntax.

## 52. Streaming JSON and JSON Lines Are Not the Same Format

Large export systems encounter:

- A standard JSON document: `[{"id":1},{"id":2}]`.
- **NDJSON/JSON Lines:** each line is one JSON value, separated by a newline.
- Custom JSON streaming fragments in a dedicated protocol.

NDJSON example:

```text
{"id":1,"filename":"a.txt"}
{"id":2,"filename":"b.txt"}
```

This is **not a single JSON document** you can pass directly to `JSON.parse`. The client needs a line-by-line/protocol parser.

When streaming:

1. Run a JSON encoder for **each record**.
2. Use newlines **only outside JSON values** as delimiters; newlines inside JSON strings must be escaped.
3. Cap max line bytes, max records, total bytes, and duration.
4. Enforce authentication/authorization before emitting sensitive records.
5. Support cancellation/backpressure and bounded memory.
6. Ensure error handling after headers are sent does not emit a deceptive partial JSON record.
7. Set the MIME type defined by the API contract, e.g., `application/x-ndjson` if agreed.
8. Never use HTML escaping as a substitute for per-record JSON serialization.

**Do not mix NDJSON and JSON array formats**; serializer and parser must share one protocol.

## 53. Error Responses Must Also Be JSON-Encoded

An API might serialize normal responses safely yet **concatenate strings manually in its error handler**:

```javascript
// Unsafe for JSON syntax and prone to reflecting data:
res.send('{"error":"' + err.message + '"}');
```

An error message containing quotes, newlines, or control characters breaks JSON. Error text may also expose stack traces, SQL fragments, paths, or request data.

Better approach:

```javascript
function sendApiError(res, code, status) {
  const allowed = new Set([
    "INVALID_INPUT",
    "NOT_FOUND",
    "FORBIDDEN",
    "INTERNAL_ERROR"
  ]);

  const safeCode = allowed.has(code)
    ? code
    : "INTERNAL_ERROR";

  return res.status(status).json({
    error: {
      code: safeCode,
      message: "Không thể hoàn thành yêu cầu."
    }
  });
}
```

Notes:

- `status` must be chosen by the server per error class/contract, never from an untrusted request.
- Never echo raw exception messages that could contain secrets.
- Return structured error codes/messages suitable for client localization.
- Never log full raw payloads/responses on error.
- Never switch a `500` error to `200` merely because the body holds valid JSON.

## 54. Double Encoding: A JSON String Containing JSON Text

Suppose the server has an object:

```javascript
const data = { id: "A1", count: 2 };
```

Correct:

```javascript
const first = JSON.stringify(data);
console.assert(JSON.parse(first).count === 2);
```

Common mistake:

```javascript
const twice = JSON.stringify(JSON.stringify(data));

const decodedOnce = JSON.parse(twice);
console.assert(typeof decodedOnce === "string");
```

After parsing once, the consumer receives a **string containing JSON text**, not an object. Some apps try to patch this with `JSON.parse(JSON.parse(payload))`, obscuring the contract and expanding the parsing surface.

Common causes:

- Server calls `json.dumps` and passes the string to `jsonify`.
- Express `res.json(JSON.stringify(object))`.
- Passing JSON text into a `tojson` template helper a second time.
- Queue producer/consumer disagreeing on message body type.
- A wrapper manually escaping quotes a second time.

**Define clearly whether each step expects an object or serialized JSON text.** If a framework serializes objects automatically, pass objects rather than pre-serializing.

## 55. Re-Encoding Received Data and Validation

An API may accept JSON, transform it, and return it:

```text
External JSON -> Parser -> DTO/schema -> Business logic
                                 |
                                 v
                              New DTO
                                 |
                                 v
                           JSON serializer
                                 |
                                 v
                           JSON response
```

Avoid the pattern:

```text
externalRawJsonFragment
         |
         v
string concatenation with trusted JSON fragments
         |
         v
response body
```

because raw fragments can introduce duplicate keys, type confusion, broken JSON syntax, or policy mismatches.

Requirements:

- Parse strictly one layer per contract.
- Validate nested schemas and allowed properties.
- Keep only permitted fields.
- Never feed user-supplied JSON objects/filters directly into NoSQL queries.
- Never use JSON strings as raw SQL expressions.
- Construct fresh response DTOs/server-owned objects.
- Serialize at the end of the pipeline with a standard encoder.
- Apply HTML script/attribute encoding **only when the sink is actually HTML**.

## 56. Why Do JSON Encoders Not Prevent SQL/NoSQL Injection?

An input string:

```json
{"sort":"created_newest","filter":{"status":"open"}}
```

even when syntactically valid, causes bugs if a service feeds `sort` into SQL syntax or `filter` directly as a raw MongoDB query object.

JSON encoders/decoders ensure JSON structure is validly serialized and parsed. They **do not know**:

- Which SQL column names are allowed in `ORDER BY`.
- Which NoSQL operators are permitted by code.
- Which tenant's records the user may access.
- Which strings could become shell arguments.
- Which templates may be compiled.
- Whether a filename/URL may be loaded.

Defenses:

- SQL values → bind parameters.
- Dynamic identifiers → allowlist of server-owned fragments.
- NoSQL filters → typed DSL and server-owned operator keys.
- File paths → resource IDs/allowlists and path policies.
- Templates → fixed source, contextual data binding.
- HTML output → context-appropriate encoding.
- Prompt/tool workflows → instruction/data separation and tool authorization.

**"Already JSON-encoded" is never a valid reason to skip other interpreter boundaries.**

## 57. When Is Escaping `/` (Solidus) Helpful?

JSON allows escaped solidus `\/` without requiring it. Some serializers provide an option to escape slashes.

For the `</script>` end tag, turning `/` into `\/` in JSON text can prevent literal `</script>` from appearing in HTML source in matching cases:

```text
</script>  ->  <\/script>
```

However, **relying on slash escaping as the sole policy is discouraged**:

- Options like `JSON_UNESCAPED_SLASHES` may later change the output.
- The HTML script parser also has state transitions involving other sequences containing `<`.
- Many serializers do not escape slashes by default.
- Reviewers have a harder time recognizing this as HTML boundary protection.
- The same JSON text may pass through multiple tools or template transformations.

**Escaping `<` as `\u003c` in JSON text** is a clearer policy for the `<script>` context because it blocks the browser from seeing the start token of an HTML tag.

## 58. CSP and Trusted Types: Defense in Depth

Browser headers and policies help limit XSS impact:

- Content Security Policy (CSP) restricts script sources and inline script execution per configuration.
- Nonces/hashes authorize server-permitted scripts.
- Trusted Types (on supporting browsers) govern selected DOM injection sinks like `innerHTML`.
- `X-Content-Type-Options: nosniff` supports consistent MIME handling.

However:

1. CSP **does not turn `</script>` into a valid JSON string inside the HTML parser**. It may block some script execution, yet DOM structure is still broken.
2. Trusted Types does not address server-side HTML string concatenation.
3. JSON output encoding does not protect against `innerHTML` when client code parses HTML.
4. Inspect the actual CSP policy (`nonce`, `unsafe-inline`, `strict-dynamic`...), not just header presence.
5. Extensions or browsers may lack support for some features; the backend must still escape properly.

**Defense in depth does not replace context-accurate encoding.**

## 59. Round-Trip Testing with Quotes, Control Characters, and Unicode

Node.js example:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("JSON.stringify round trips unusual text", () => {
  const values = [
    'quote " and apostrophe \'',
    "backslash \\ path",
    "line1\nline2",
    "carriage\rreturn",
    "tab\tinside",
    "null\u0000char",
    "Tiếng Việt có dấu",
    "\u2028separator\u2029",
    "</script><p>Mẫu</p>"
  ];

  for (const value of values) {
    const encoded = JSON.stringify({ value });
    assert.deepEqual(JSON.parse(encoded), { value });
  }
});
```

This test proves **JSON value round-tripping**. It **does not prove HTML embedding is safe**, because `JSON.stringify` can preserve literal `</script>`.

Write a dedicated test for the HTML-safe serializer as shown next.

## 60. Testing Script-Embedded JSON: No Literal End Tags

Using `jsonForScriptElement` from section 25:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("HTML-safe JSON script text preserves data", () => {
  const payload = {
    filename: "</script><p>Mẫu</p>",
    message: "A & B < C",
    separator: "\u2028\u2029"
  };

  const encoded = jsonForScriptElement(payload);

  assert.equal(encoded.includes("</script>"), false);
  assert.equal(encoded.includes("<"), false);

  assert.deepEqual(JSON.parse(encoded), payload);
});
```

Key assertions:

1. **No literal `<`** remains in text going into the script raw-text element.
2. The JSON decoder still restores the original value.
3. Encoding does not mutate the input value.
4. Negative cases containing HTML/script-boundary-looking text remain plain data.

For a real SSR app, write integration tests that parse the **HTML response** and inspect the DOM tree to prove the script element never closes early and no unexpected nodes appear. Unit-testing the encoder is necessary, yet does not replace testing full template/HTML output.

## 61. Testing HTML Attributes Containing JSON

With the Python `json.dumps` + `html.escape(quote=True)` workflow:

```python
import json
from html import escape, unescape

payload = {
    "name": "An's \"report\"",
    "markup": "<div>&</div>"
}

serialized = json.dumps(payload, ensure_ascii=False)
attribute_value = escape(serialized, quote=True)

# Simulate HTML attribute entity-decoding.
recovered_json = unescape(attribute_value)
assert json.loads(recovered_json) == payload

assert "&quot;" in attribute_value
assert "&lt;" in attribute_value
assert "&#x27;" in attribute_value
```

Real integration tests should use an **HTML parser/browser DOM** to inspect the attribute value, because raw HTML source representation differs from the DOM attribute value.

Verify:

- The attribute is wrapped in quotes.
- JSON is serialized **before** attribute escaping.
- Quotes/apostrophes/control characters do not spawn a new attribute.
- Browser `getAttribute("data-config")` returns JSON text parseable by `JSON.parse`.
- The result is never passed carelessly into inline handlers, CSS, or URLs.

## 62. Testing HTTP Responses: MIME Type and Typed Data

An integration test should issue a request through the real handler/framework and confirm:

1. `Content-Type` is `application/json` (with or without charset per framework).
2. `X-Content-Type-Options: nosniff` if required by policy.
3. The response parses via a standard JSON parser.
4. Nested types are preserved: numbers, booleans, arrays, `null`, strings.
5. Internal keys like `passwordHash`/`mfaSecret` are absent.
6. Users outside the tenant cannot retrieve the resource.
7. Error responses also carry valid JSON syntax and appropriate HTTP status codes.
8. Unintended JSONP callbacks are disabled.
9. Caching does not leak responses across users.
10. Bounded serialization and pagination work.
11. Non-finite/BigInt/circular object handling is tested per serializer.
12. Unicode and filenames with quotes/backslashes/newlines do not break the response.

Flask test client example:

```python
def test_document_api_returns_json(client, authorized_session):
    response = client.get(
        "/api/documents/DOC-42"
    )

    assert response.status_code == 200
    assert response.mimetype == "application/json"

    body = response.get_json()
    assert isinstance(body["filename"], str)
    assert "passwordHash" not in body
```

This is an **illustrative test**: `client` and `authorized_session` must be real defined fixtures; test authorization with real fixtures/mocks rather than assuming a valid session.

## 63. Testing JSON Parser Differences and Duplicate Keys

A JSON fragment with duplicate keys:

```json
{"role":"user","role":"admin"}
```

should never be generated via manual output assembly. For external input, verify:

- Do the gateway and backend agree on reject vs. last-wins vs. other handling?
- Does the schema validator run before or after keys are merged?
- Is there a raw JSON duplicate-key policy?
- Could a parser discrepancy on a sensitive field bypass logic?
- Does any custom output serializer emit duplicate fields?

Python example detecting duplicate keys on **decode**, not encode:

```python
import json

def reject_duplicate_pairs(pairs):
    obj = {}

    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key] = value

    return obj

data = json.loads(
    '{"role":"user"}',
    object_pairs_hook=reject_duplicate_pairs
)
```

**Do not try to use a JSON encoder to fix decode policy.** Producers must emit well-structured DTOs, and consumers must verify schemas, duplicate keys, and permissions.

## 64. Case Study: File Preview Page Where Filenames Break the Script Block

### 64.1. Context

A web app has a file preview page that passes metadata from server to client when rendering HTML.

The server creates an object:

```json
{
  "documentId": "DOC-42",
  "filename": "report.pdf",
  "downloadable": true
}
```

A developer calls `JSON.stringify`/`json.dumps` and concatenates it into:

```html
<script>
window.initialData = /* JSON text */;
</script>
```

The filename comes from upload metadata—a **low-trust source**.

### 64.2. Problem

When `filename` contains `</script>` and HTML-looking text, the JSON encoder still emits syntactically valid JSON, yet **the HTML parser can terminate the script element early**. The "data inside a JSON string" boundary is not respected by the HTML parser.

Wrong fixes:

- Escaping double quotes or backslashes a second time.
- Substituting HTML `&quot;` into JSON text inside raw script content.
- Blocking `</script>` with an arbitrary regex blacklist without checking HTML parser behavior.
- Enabling CSP while skipping HTML escaping.
- Switching to `<script type="application/json">` while still embedding literal `</script>`.

### 64.3. Redesigned Architecture

Option A: **Use a dedicated JSON API** and `fetch().json()`; client sets `filename` via `textContent`.

Option B: **Use an HTML-safe serializer** such as Jinja `tojson` or `jsonForScriptElement`:

```jinja2
<script id="bootstrap-data" type="application/json">
  {{ bootstrap|tojson }}
</script>
```

Client:

```javascript
const node = document.getElementById("bootstrap-data");
const state = JSON.parse(node.textContent);

document.getElementById("filename").textContent =
  state.filename;
```

Additional requirements:

- `bootstrap` is a typed response DTO with no secrets.
- File/resource access is authorized before rendering.
- JSON inside the HTML script escapes `<` with proper semantics.
- Never use `innerHTML` to display `filename`.
- Test deployment CSP and caching policies.
- Never treat JSON escaping as authorization to insert arbitrary HTML/scripts into the page.

### 64.4. Regression Tests

| Test | Expected Outcome |
|---|---|
| Normal filename | Displays accurately |
| Filename with `"`, `'`, `\` | JSON round-trips accurately |
| Filename with CR/LF/tab | Remains a valid JSON string |
| Filename containing `</script>` | HTML source contains no literal end-tag inside JSON region |
| Filename containing `<p>`, `&` | Displays as text, creates no HTML nodes |
| Vietnamese Unicode and emoji | No encoding corruption |
| U+2028/U+2029 | Passes across target runtimes/toolchains |
| Document belonging to another tenant | Not rendered / metadata withheld |
| DTO containing secret field | Secret field never serialized |
| Invalid/circular/BigInt JSON | Controlled error, no partial leak |
| HTML CSP enabled | Scripts/data blocks comply with policy |
| API with `application/json` | Browser `fetch`/`JSON.parse` works cleanly |
| Double-encoded data | Test catches contract mismatch |

### 64.5. Case Study Conclusion

The bug did not happen because `JSON.stringify` "failed to escape enough for JSON," but because **JSON text was placed into HTML**, where the outer parser follows a different grammar.

**Choose a standard JSON encoder for JSON, then choose the encoder/serializer matching the enclosing context** to keep data from crossing syntactic boundaries.

## 65. Common Misconceptions

### "`JSON.stringify` prevents XSS everywhere automatically"

False. It protects JSON grammar, not HTML script end-tags or `innerHTML`.

### "Putting it inside `<script type=application/json>` eliminates the need to escape"

False. The HTML parser still recognizes the `</script>` end tag.

### "Escaping quotes is enough to keep JSON valid"

False. Backslashes, control characters, nested structures, Unicode, and number types require a standard serializer.

### "Any JSON string can be dropped directly into an HTML attribute"

False. JSON commonly contains quotes and apostrophes; attribute grammar requires additional escaping.

### "`html.escape(jsonText)` works everywhere JSON is embedded"

False. Inside a script raw-text element, HTML entity decoding does not match HTML text/attributes.

### "JSON-encoding input before putting it in SQL makes it safe"

False. SQL needs parameter binding; JSON encoding does not make strings safe SQL literals/identifiers.

### "If `JSON.parse` succeeds, the data is authorized"

False. Parsers check syntax only; they know nothing about actors, resources, or tenants.

### "Go `json.Marshal` and JavaScript `JSON.stringify` apply the same escaping"

Not by default. Go escapes HTML-sensitive characters by default, whereas JavaScript's `stringify` preserves `<`.

### "Embedding JSON-LD has no end-tag hazard because its type isn't JavaScript"

False. The HTML parser still enforces the script element boundary.

### "JSONP is JSON"

False. JSONP is JavaScript source wrapping a JSON-like value in a function call.

### "Double-stringifying improves escaping"

False. It changes the type/contract into a JSON string holding JSON text, breaking decoders.

### "The encoder will automatically omit `passwordHash` if it shouldn't be sent"

False. Serializers do not know permissions; build a response DTO with exact fields.

### "JSON pretty-printing adds security"

False. Whitespace does not alter trust boundaries.

### "MIME `nosniff` replaces proper HTML encoding"

False. MIME handling and context-aware output encoding are separate layers.

### "Using a JSON encoder removes the need for input validation"

False. JSON encoders do not constrain nested objects, role fields, or business rules.

## 66. Codebase Review Procedure

When reviewing JSON APIs and SSR hydration:

1. **Locate JSON producers:** `JSON.stringify`, `json.dumps`, `jsonify`, `res.json`, `ObjectMapper`, `json.Marshal`, `JsonSerializer`, `json_encode`.
2. **Locate raw concatenation:** `'{"field":"' + value`, template literals building JSON, or manual string builders.
3. **Locate HTML sinks:** `<script>`, `application/json` data blocks, JSON-LD, HTML attributes, inline handlers.
4. **Locate JavaScript DOM sinks:** `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `eval`, `Function`.
5. **Identify the first parser:** HTTP JSON parser, HTML parser, JS parser, URL parser, or template engine?
6. **Identify the output contract:** JSON API, HTML, NDJSON, legacy JSONP, file download.
7. **Identify the matching encoder:** JSON serialization + additional context escapes if embedded in HTML.
8. **Check JSON in scripts:** is `<` escaped as `\u003c` or handled by an equivalent HTML-safe helper?
9. **Check JSON in attributes:** are quotes used, HTML attribute escaping applied, and apostrophes/quotes tested?
10. **Check JSONP:** do any arbitrary callback sources remain?
11. **Check JS types:** `undefined`, `BigInt`, non-finite numbers, dates, getters, cycles, custom `toJSON`.
12. **Check Unicode/numeric precision:** UTF-8, surrogate pairs, U+2028/U+2029, large IDs.
13. **Check response DTOs:** could secrets or internal fields leak?
14. **Check authorization:** user/tenant/resource scope before serialization.
15. **Check consumer parser/schema:** duplicate keys, nested objects, length/depth, field limits.
16. **Check headers:** MIME, `nosniff`, CORS, caching, credentials, and CSRF policies.
17. **Check error paths:** are errors validly JSON-encoded with secrets redacted?
18. **Check serialization budgets:** payload bytes, pagination, streaming, and memory.
19. **Check framework helpers:** Jinja `tojson`, Go `EscapeHTML`, .NET encoder options on real versions.
20. **Write regression tests:** JSON round-trips + HTML DOM/context + unauthorized data paths.

**Never look up an "escape" function name and declare safety.** What decides safety is **which sink the data reaches and which parser runs next**.

## 67. JSON Encoder Implementation Checklist

- [ ] Use a standard JSON serializer; never concatenate quotes/braces by hand.
- [ ] Pass a field-allowlisted response DTO to the serializer.
- [ ] Never serialize secrets, session tokens, or unauthorized private internal fields.
- [ ] Enforce body/parser/schema limits and authorization on JSON inputs.
- [ ] JSON APIs return `application/json` MIME and UTF-8 encoding.
- [ ] `nosniff`/CORS/CSRF/caching configured appropriately.
- [ ] Clients use `response.json()`/`JSON.parse`, never `eval`.
- [ ] Clients assign text from JSON to `textContent`/safe framework bindings.
- [ ] Never assign raw JSON string fields to `innerHTML` outside a sanitization policy.
- [ ] JSON embedded inside `<script>` is HTML-script-safe encoded.
- [ ] Literal `</script>` cannot appear inside serialized script data.
- [ ] With Jinja2, `tojson` is used in the right context, never carelessly inside double-quoted HTML attributes.
- [ ] JSON inside `data-*` attributes receives HTML attribute escaping **after JSON serialization**.
- [ ] Never use HTML entity escaping as a substitute for JSON escaping.
- [ ] Never pre-escape data before `JSON.stringify` causing double encoding.
- [ ] Never double-stringify when the framework already serializes objects.
- [ ] Create no new JSONP endpoints without explicit security justification and review.
- [ ] PHP script embedding uses HEX flags or an equivalent helper.
- [ ] In Go, account for default `EscapeHTML` and the risks of disabling it when embedding in HTML.
- [ ] In .NET, avoid `UnsafeRelaxedJsonEscaping` for HTML embedding outside policy.
- [ ] In Java/Jackson, recognize default JSON output is not an HTML-safe script serializer.
- [ ] In Python, recognize `ensure_ascii=True` does not automatically escape `<`.
- [ ] Consider Unicode U+2028/U+2029 when embedding into JS source or older toolchains.
- [ ] Preserve large integer/decimal precision per API contract.
- [ ] Define clear error/mapping policies for non-finite numbers/`BigInt`/cycles/`undefined`.
- [ ] Define clear timezone and serialization contracts for date/time fields.
- [ ] Enforce consistent duplicate-key policies across parsers/consumers.
- [ ] Use dedicated canonicalization standards for JSON signing rather than calling an ordinary encoder.
- [ ] Test JSON-LD/data blocks against HTML parser boundaries.
- [ ] Encode API error responses using the structured JSON serializer as well.
- [ ] Ensure serialization errors never emit partial output or leak stack traces/raw inputs.
- [ ] Enforce response size, pagination, and streaming limits per business rules.
- [ ] Write unit tests round-tripping quotes, backslashes, CR/LF, control chars, and Unicode.
- [ ] Write tests confirming HTML-safe output preserves data without literal script end-tags.
- [ ] Write DOM integration tests for SSR/data blocks/HTML attributes.
- [ ] Write tests verifying unauthorized users/tenants never receive protected data.
- [ ] Test JSON parsing and MIME headers on the production framework.
- [ ] Run regression tests whenever changing runtimes, template engines, or JSON serializer settings.

## 68. Connections to Other Injection Categories

A JSON encoder is an **output encoding technique tailored to JSON grammar**, sitting inside the defense-in-depth model of Injection Prevention:

| Category | Interpreter/Sink | Direct Defense |
|---|---|---|
| **JSON structure injection** | JSON parser | Standard JSON serializer; no raw concatenation |
| **XSS/HTML injection** | Browser HTML/DOM parser | Contextual HTML/attribute/script escaping, safe DOM APIs |
| **SSTI/template injection** | Template source interpreter | Trusted template source, pass context data |
| **SQL injection** | SQL parser | Parameterized queries, identifier allowlists |
| **NoSQL injection** | Query operator grammar | Typed DSL, server-owned operators |
| **OS command injection** | Shell parser | Fixed executable and `argv`, no shell concatenation |
| **Argument injection** | CLI argument parser | Operand/flag grammar, `--` where appropriate |
| **LDAP/XPath injection** | LDAP/XML query parsers | Grammar-specific variable binding/escaping |
| **CSS/URL injection** | CSS/URL parsers | CSS style policy, URL scheme/origin allowlist |
| **Headers/CRLF injection** | HTTP/email headers | Structured header serializers, control validation |
| **CSV formula injection** | Spreadsheet formula interpreter | Formula-safe CSV export policy |
| **Regex ReDoS** | Regex engine | Bounded regexes/inputs, simple grammars |
| **Deserialization DoS** | JSON/YAML/XML parsers | Byte/depth/node/time/resource budgets |
| **Prompt injection** | LLM/tool workflow | Untrusted data separation and tool authorization |
| **BOLA/mass assignment** | Business persistence | Response/request DTO allowlists, per-resource permissions |

A value originating from JSON can cross **multiple parsers in sequence**:

```text
JSON API -> JSON parser -> template -> HTML parser -> DOM
```

At every step, ensure it stays **data** within that grammar. JSON encoding at the first step does not grant an "injection immunity pass" for downstream steps.

## 69. Summary

A **JSON encoder** is the tool that converts data values into syntactically valid JSON text. It handles quotes, backslashes, control characters, Unicode, and nested structures so developers never assemble JSON by concatenating strings.

Five essential principles:

1. **Serialize JSON with standard libraries.** Use `JSON.stringify`, `json.dumps`, `res.json`, `jsonify`, Jackson, `encoding/json`, `System.Text.Json`, or `json_encode` per environment.
2. **Distinguish JSON APIs from JSON in HTML.** An `application/json` body goes directly to a JSON parser; JSON inside `<script>` hits the HTML tokenizer first. Escape `<` as `\u003c` or use a context-accurate HTML-safe helper.
3. **Never use one encoder for every sink.** HTML text, attributes, JavaScript, URLs, CSS, SQL, shells, and HTTP headers all have distinct grammars.
4. **Preserve types and enforce permissions.** JSON serializers do not enforce authorization, schema validation, field allowlists, numeric precision, or resource limits.
5. **Test both syntax and parser boundaries.** JSON round-trips must hold; SSR HTML must never be closed prematurely by `</script>`; the DOM must not parse data as markup; APIs must never leak cross-tenant fields.

A solid implementation follows the chain: **validate schema and permissions → build response DTO → serialize JSON → encode for the next sink (if any) → pass data into safe parser/DOM APIs → regression tests**.

The goal is keeping **untrusted data in its role as a value**, never letting a filename, message, or object field unexpectedly turn into JSON, HTML, or JavaScript syntax. **A JSON encoder does its job when placed in the right context; system-wide safety comes from respecting every parser boundary that follows.**
