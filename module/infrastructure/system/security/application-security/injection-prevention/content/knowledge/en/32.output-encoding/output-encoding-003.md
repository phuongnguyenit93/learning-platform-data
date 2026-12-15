# JavaScript Encoder: Context-Aware Data Encoding for JavaScript and the HTML Boundary

## Learning Objectives

After completing this lesson, learners can:

1. Explain what **JavaScript output encoding** is, and how it differs from HTML escaping, JSON serialization, URL encoding, Unicode normalization, and input validation.
2. Distinguish three commonly confused locations: **JavaScript strings in JS files/scripts**, **JavaScript code inside HTML `<script>`**, and **JavaScript appearing inside HTML attributes/event handlers**.
3. Understand why `JSON.stringify` handles JSON/JavaScript string syntax yet **is insufficient when embedded directly inside HTML `<script>` content** without handling the HTML parser boundary.
4. Apply an **HTML-safe JSON serializer** when unavoidable to pass data from the server into an inline `<script>`; understand why escaping `<` prevents script-closing sequences.
5. Choose safer alternatives: **`application/json` endpoints + `fetch`**, `textContent`, typed DOM APIs like `dataset`/`setAttribute`, and event handlers via `addEventListener`.
6. Identify contexts that cannot be rescued by a generic "JavaScript encoder": `eval`, `Function`, string-based `setTimeout`, inline event attributes, `javascript:` URLs, dynamic module imports, and template source.
7. Test special characters: quotes, backslashes, newlines, control characters, `<`, `&`, Unicode line separators U+2028/U+2029, and alternative representations.
8. Analyze consecutive parser layers **HTML → JavaScript → URL/DOM/SQL/template**, avoiding the assumption that a string encoded once is safe at every sink.
9. Design unit/integration tests for SSR, hydration/bootstrap data, CSP, encoding regressions, and second-order injection.
10. Separate **syntactic safety** from **data authorization**: output encoding does not replace authentication, authorization, schema validation, or least privilege.

## 1. What Is a JavaScript Encoder?

In the injection prevention module, **output encoding** transforms the representation of a value **at the moment it enters a specific interpretation context**, so the target parser treats it as **data** rather than a delimiter, operator, or executable code.

With JavaScript, a common scenario is when the server needs to place a user-supplied string into JS source code:

```html
<script>
  const displayName = "DỮ_LIỆU_TỪ_SERVER";
</script>
```

If the value is **concatenated directly into source code**, `"`, `\`, newlines, or special content can alter the structure of the literal. When the JS source resides inside HTML, there is also an **HTML parser** running **before the JavaScript parser**.

A **JavaScript encoder** in this lesson refers to a function or strategy that places data into **exactly one JS data literal** (typically via JSON serialization) while simultaneously handling **all enclosing parsers** for the position where it appears.

There is no single encoder valid for **every** place JavaScript appears. Output sitting in:

- A JavaScript string literal;
- A JavaScript template literal;
- A JavaScript object/JSON literal inside `<script>`;
- An `onclick` HTML attribute;
- A URL with the `javascript:` scheme;
- Dynamic source passed to `eval`;

...has very different rules. Above all, **never let untrusted data become source code**, even after passing through an escape function.

## 2. Why Does This Relate to Injection?

Example of a server-side template generating a script:

```html
<!-- UNSAFE: server prints raw displayName into JS source. -->
<script>
  const displayName = "SERVER_INSERTS_RAW_NAME_HERE";
  renderProfile(displayName);
</script>
```

There are two risks:

1. **JavaScript string breakout**: data is inserted inside quotes without escaping per JavaScript syntax, altering the JS source tokens.
2. **HTML script element breakout**: even if the value is escaped as a JS string, the HTML parser can still detect a **`</script>` closing tag** when scanning raw text inside `<script>`, before the JavaScript engine ever inspects the string.

Illustrative examples of data to handle, not an exploitation lab:

```text
A display name containing:
- single or double quotes;
- backslashes \;
- newlines;
- the < character;
- text resembling a closing script tag;
- Unicode line separators.
```

Writing code that is "data-semantically sound" keeps all of these cases **as the exact same displayed string**, without creating extra elements, statements, or event handlers.

**Safety is bound to the sink**: data sitting safely inside a JS string can still cause DOM XSS if passed onward to `innerHTML`. The initial encoding grants no permission for arbitrary use at downstream sinks.

## 3. Three Parser Layers to Distinguish

```mermaid
flowchart LR
    A["Data: name, notes, status"] --> B["Server serializer"]
    B --> C["HTML document"]
    C --> D["HTML parser: script/raw text"]
    D --> E["JavaScript parser: literal/expression"]
    E --> F["Runtime value (string/object)"]
    F --> G["DOM text, URL, HTML, query, log..."]
    G --> H["Encoder/policy matching the next sink"]
```

Key rules:

| Target | Primary Parser | Strategy |
| --- | --- | --- |
| Separate JSON response | Client-side JSON parser | Proper JSON serializer, right Content-Type, no JS source injection |
| String in **JS file/JS source** | JavaScript parser | Emit a **complete literal** via serializer or avoid dynamic source generation |
| Data literal in HTML `<script>` | **HTML parser then JS parser** | HTML-safe JS/JSON literal, avoid raw `<` in script data |
| JSON data in `<script type="application/json">` | **HTML parser then JSON parser** | HTML-safe JSON serialization; read `textContent`, parse JSON |
| HTML text node | HTML parser | HTML text escaping or `textContent` |
| HTML attribute | HTML attribute parser | HTML attribute encoding; prefer DOM APIs |
| Inline event handler attribute | HTML parser → JS source | **Never put data in handler source**; use `addEventListener` |
| URL attribute | HTML + URL parser | URL parsing, allowed schemes/origins, HTML attribute encoding if rendering HTML |
| CSS property/style | CSS parser | CSS-specific property/value policy, not a JS encoder |
| `eval`/`Function` | JavaScript source compiler | **Never pass untrusted input as code** |

**HTML encoding and JavaScript encoding are not interchangeable.** `&quot;` is an HTML entity, yet inside `<script>` raw text the HTML parser **does not decode character references as it does in normal text/attributes**. The exact same string can be interpreted differently when moved from HTML text into an attribute or script content.

## 4. JavaScript String Literals: Characters to Know

A JS string literal can be written with single or double quotes:

```javascript
const a = "hello";
const b = 'hello';
```

Special characters that can affect syntax:

| Character/Group | Why Must It Be Handled? |
| --- | --- |
| `"` | Can terminate a double-quoted literal |
| `'` | Can terminate a single-quoted literal |
| `\` | Starts an escape sequence or alters the next character's meaning |
| Literal `\n` and `\r` | Line terminators can break a directly written literal |
| Control characters | Must be validly represented to avoid ambiguity |
| U+2028/U+2029 | Historical difference between JSON and JavaScript source; can be escaped for broad compatibility |
| `<` | Not special in a JS string itself, yet **special to the HTML parser** inside `<script>` |
| `&` | Carries meaning in HTML attributes/text; often escaped conservatively in inline scripts |
| `/` | Appears in `</script>`; needs no separate escape once `<` is escaped |
| `\uXXXX` | Unicode escape syntax in JS source; distinct from the decoded character in runtime strings |

**Do not merely replace `"` with `\"`.** A proper encoder must handle `\`, control characters, line breaks, literal boundaries, and every enclosing parser layer.

Modern JS engines and JSON share conventions for many literal forms, yet **do not stitch together a couple of `replace` calls and claim full syntactic correctness**. Using a serializer with a clear contract to emit a **complete literal** is the better choice.

## 5. What Does `JSON.stringify` Help With?

In JavaScript, `JSON.stringify` converts a JSON-supported value into **JSON text**:

```javascript
const name = 'An "Minh" \\ Team';
const serialized = JSON.stringify(name);

console.log(serialized);
// A valid JSON string literal, with quotes/backslashes escaped.
```

If you are **building a JavaScript expression from a data literal** in an environment without an enclosing HTML parser, JSON text for JSON-compatible types is a syntactically appropriate literal form.

Conceptual example:

```javascript
// safeStringLiteral is the result of JSON.stringify(value) for a string.
const source = "const name = " + safeStringLiteral + ";";
```

However, **do not treat `JSON.stringify` as a general HTML/JavaScript sanitizer**:

- It is not designed to prevent raw `</script>` from making the HTML parser close an element.
- It does not replace checking `href`/`src` values or URL schemes.
- It does not make `eval` safe if you pass the output as source code in the wrong way.
- It does not replace HTML attribute encoding.
- It may invoke `toJSON` and access object properties; avoid serializing arbitrary objects with getters/side effects without schema control.
- `JSON.stringify(undefined)` returns `undefined` rather than a JSON string; functions, symbols, and cycles also have distinct behaviors. Ensure the input is a **schema-validated data-only DTO**.

**In short:** JSON serialization handles most JSON data syntax; embedding JSON text inside **HTML `<script>`** is **a separate step** requiring HTML-safe handling.

## 6. Critical Pitfall: The HTML Parser Can Close `<script>`

Suppose the server renders:

```html
<script>
  window.__BOOTSTRAP__ = {"message":"DỮ_LIỆU_JSON_RAW"};
</script>
```

Even though the middle went through `JSON.stringify`, if the serialized data contains a **text sequence beginning like a closing script tag**, the HTML parser can terminate the script element right there.

That is why **JS quote escaping alone is not enough**. The HTML parser runs **before** the JS parser and does not care that the sequence sits inside a JavaScript double-quoted string.

Common strategy:

- Never let raw `<` from data appear literally inside HTML script element content.
- Represent it as the JS/JSON Unicode escape `\u003C`.
- Optionally also escape `>` and `&` conservatively to avoid other HTML/parser interactions.
- Escape U+2028/U+2029 if compatibility with environments having older JSON/JS parsing behavior is required.
- Only place **JSON data** inside script content; never insert into **identifiers, expression fragments, callbacks, or raw code**.

After serialization, the JS/JSON runtime parser converts `"\u003C"` back into the `<` character in the string value. **Data is restored accurately**, while the HTML parser sees no raw `<` to interpret as a tag delimiter.

## 7. HTML-Safe JSON Serialization in JavaScript/Node.js

Example helper for **JSON-representable data**:

```javascript
const ESCAPE_FOR_HTML_SCRIPT = Object.freeze({
  "<": "\\u003C",
  ">": "\\u003E",
  "&": "\\u0026",
  "\u2028": "\\u2028",
  "\u2029": "\\u2029",
});

function serializeJsonForHtmlScript(value) {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Giá trị không có biểu diễn JSON ở top-level");
  }

  return json.replace(
    /[<>&\u2028\u2029]/g,
    (ch) => ESCAPE_FOR_HTML_SCRIPT[ch]
  );
}
```

Use with a **server-validated DTO**:

```javascript
const bootstrap = {
  theme: validatedTheme,
  displayName: validatedDisplayName,
  unreadCount: validatedUnreadCount,
};

const safeLiteral = serializeJsonForHtmlScript(bootstrap);

// Server template places safeLiteral only inside a JS expression
// within a server-owned <script> element.
```

Example result:

```javascript
window.__BOOTSTRAP__ = {
  "displayName": "\u003Csample\u003E",
  "theme": "dark",
  "unreadCount": 3
};
```

That is a **JSON/JS data expression**, not raw input. The runtime string value remains `<sample>`, while during HTML document parsing, no raw `<` appears in the **data fragment**.

**Mandatory assumptions:**

1. `value` is a **controlled JSON DTO/primitive**, not an object with malicious getters/`toJSON`.
2. The function is **not** intended for HTML attributes, CSS, URLs, or event handlers.
3. The HTML template must place the output in the **exact data literal slot**, not nested inside an already-quoted string literal.
4. Do not arbitrarily chain `htmlEscape` after the helper; double encoding or entity text inside raw scripts can render data unparseable.
5. Never pass the helper's output as **executable source code** to `eval` or `Function`.
6. If non-standard JSON values exist (non-finite numbers, `BigInt`, cycles), define an explicit contract instead of hoping the serializer fixes them.
7. Appropriate response-level CSP, caching/privacy, and authorization are still required; the helper does not authorize sending data to the client.

### Why Escape `>` and `&` as Well?

Escaping `<` already blocks tag initiation in data. Escaping `>` and `&` is commonly a **conservative safeguard** helpful for avoiding certain HTML/parser interactions, though not the sole condition. Escaping U+2028/U+2029 provides compatibility with older engines' handling of line separators in JS source.

**Do not modify the helper to replace only the exact substring `</script>`.** HTML parsers accept case variations and other tokenization states; escaping every `<` in data is simpler and avoids fragile substring matching.

## 8. Using the Helper Correctly in Server-Rendered HTML

Conceptual example of a server-controlled HTML template:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"></head>
<body>
  <div id="app"></div>
  <script nonce="SERVER_GENERATED_NONCE">
    window.__BOOTSTRAP__ = SERVER_GENERATED_SAFE_JSON_LITERAL;
  </script>
  <script src="/assets/app.js" defer></script>
</body>
</html>
```

`SERVER_GENERATED_SAFE_JSON_LITERAL` in this example must be replaced with the output of `serializeJsonForHtmlScript`, **not** raw `JSON.stringify` and not request-supplied text.

Other concerns that still must be handled:

- The CSP nonce must be a **suitably random per-response value** paired with the CSP policy, not a fixed illustrative string.
- Inline scripts must be evaluated against the app's CSP. If policy forbids inline scripts, prefer **external JS + a JSON data endpoint** rather than relaxing `unsafe-inline` for convenience.
- Bootstrap data must never contain server-side secrets, access tokens, or data unauthorized for the browser.
- Responses may be cached on a CDN; configure caching/privacy per user/tenant.
- The client app must validate/deserialize data against its contract before performing privileged actions.

When using a template engine, know its **raw** vs. **escaped** output syntax: default HTML autoescaping targets HTML text/attributes, which **is not necessarily right when inserting a JSON literal into raw-text script content**. Only trusted, HTML-safe JS-serialized data may go into this slot.

## 9. `<script type="application/json">` Is Still an HTML Script Element

A common way to avoid executing inline bootstrap code is placing JSON inside a data-holding element:

```html
<script id="app-data" type="application/json">
SERVER_GENERATED_HTML_SAFE_JSON_TEXT
</script>
```

Then in a separate JS file:

```javascript
const dataElement = document.getElementById("app-data");
if (!dataElement) throw new Error("Thiếu bootstrap data");

const data = JSON.parse(dataElement.textContent);
renderApplication(data);
```

Strengths:

- A script with `type="application/json"` is a **data block**, not executed as regular JavaScript.
- Application JavaScript code can live in an **external file**.
- Separates data from source code more cleanly.

**However:** the HTML parser must still scan for `</script>` to close the element **regardless of the `type` attribute**. Thus, when the server embeds raw JSON into a data block, **HTML-safe JSON serialization** is still needed; bare `JSON.stringify` is insufficient if the data can contain tag-closing sequences.

Never use `innerHTML` to read the data block; `textContent` is the right choice for text content. `JSON.parse` yields data values, not permissions.

## 10. When to Use an `application/json` Endpoint Instead of Inline Scripts?

In modern applications, **avoiding dynamic JavaScript source generation** is usually the safest and easiest approach to review.

Server:

```javascript
// Express skeleton: backend verifies authorization itself.
app.get("/api/me/preferences", async (req, res) => {
  const principal = requirePrincipal(req);
  const prefs = await loadAuthorizedPreferences(principal);

  res.type("application/json");
  res.set("X-Content-Type-Options", "nosniff");
  res.json({
    theme: prefs.theme,
    notifications: prefs.notifications,
  });
});
```

Browser:

```javascript
async function loadPreferences() {
  const response = await fetch("/api/me/preferences", {
    credentials: "same-origin",
  });
  if (!response.ok) throw new Error("Không tải được preferences");

  const data = await response.json();
  // Validate schema/fields in the consumer per architectural requirements.
  return data;
}
```

Benefits:

- The JSON response **is outside HTML `<script>` raw-text context**.
- No need to turn JSON into JavaScript source.
- Strict CSP and external JS are easier to manage.
- Clean separation between data access permissions and rendering.

Ensure `Content-Type: application/json` and `X-Content-Type-Options: nosniff` per policy; never use JSONP/callback wrapping to generate JS source from data. CORS, cookies, CSRF for state-changing operations, authentication/authorization, cache headers, and secret minimization still need proper design.

**Just because an API returns JSON does not mean it is safe to render via `innerHTML`.** Data reaches the DOM later and must follow sink-specific controls.

## 11. DOM `textContent`: When You Only Need to Display Text

Example of displaying a username:

```javascript
const titleElement = document.querySelector("#profile-name");
titleElement.textContent = profile.displayName;
```

`textContent` sets the data as **text node content**, without parsing it as HTML markup. When `displayName` contains strings resembling HTML tags, the browser renders them as text.

Avoid:

```javascript
// UNSAFE with unsanitized data:
titleElement.innerHTML = profile.displayName;
```

Why does a "JavaScript encoder" topic still emphasize DOM APIs?

- Once data is **already a runtime JS string**, you usually **do not need to encode it into JS source** again.
- What is needed is choosing a **text-accepting sink** (`textContent`) instead of an HTML-source sink (`innerHTML`).
- If business logic truly needs to render HTML from input, use an appropriate **HTML sanitizer** and Trusted Types/CSP defense in depth where supported.
- JS escaping/JSON serialization **never acts as an HTML sanitizer**.

**Do not call `JSON.stringify(profile.displayName)` and assign the result to `textContent`** just to be "safe." That adds extra quotes and backslash escapes to the display; choosing the right DOM text sink already solved the problem.

## 12. HTML Attributes: A JavaScript Encoder Is Insufficient

A server might want to render a `data-user` attribute:

```html
<div id="profile" data-user="SERVER_INSERTS_VALUE_HERE"></div>
```

This is an **HTML attribute context**, not a JavaScript string context.

For server-side HTML generation, use **HTML attribute escaping** matching the chosen quote delimiter, or framework autoescaping. Never insert a raw JSON literal into an attribute hoping `JSON.stringify` escaped enough `"` or `&` characters.

Once the DOM element exists, you can use DOM APIs:

```javascript
const element = document.querySelector("#profile");

element.dataset.user = profile.displayName;
// Or:
element.setAttribute("data-user", profile.displayName);
```

`dataset` and `setAttribute` with **fixed attribute names lacking executable semantics** avoid manually constructing HTML source.

However:

- `setAttribute("onclick", value)` is a dangerous **event handler source context**.
- `setAttribute("href", value)` needs a **URL policy**; calling a DOM API does not make every URL safe.
- `setAttribute("style", value)` involves **CSS grammar**; use CSSOM and a value allowlist.
- Dynamic attribute names also require policy; use only permitted names.

You cannot say "`setAttribute` is always safe" if the attribute can trigger scripts, navigation, or CSS interpretation.

## 13. Inline Event Handlers: Never Use Data to Write Source Code

Dangerous HTML pattern:

```html
<!-- UNSAFE: never build event handlers from data. -->
<button onclick="showUser('SERVER_INSERTS_NAME')">
  Xem hồ sơ
</button>
```

Inside `onclick`, there are **two parser contexts**:

1. HTML attribute parsing (quotes and character references).
2. JavaScript source parsing of the event handler.

JS escaping alone can be broken by the HTML attribute layer; HTML encoding alone does not preserve JS literal semantics. Complex layered escaping choices are unnecessary in new designs.

Replace with a **constant JS handler**:

```html
<button id="show-profile">Xem hồ sơ</button>
```

```javascript
const button = document.querySelector("#show-profile");

button.addEventListener("click", () => {
  showUser(profile.displayName);
});
```

Here `profile.displayName` is **runtime data**, never placed into a string used to construct code. Avoid `new Function`, `eval`, or properties like `element.onclick = new Function(value)` to build handlers from input.

**Conclusion:** For event handlers, the primary advice is to **eliminate inline JavaScript**, not search for a JavaScript encoder "strong enough" for every attribute nesting.

## 14. `javascript:` URLs Are Not a "String Escaping Problem"

Suppose the client can select a URL that the app places into a link:

```javascript
// UNSAFE if href can hold arbitrary schemes.
link.setAttribute("href", userSuppliedUrl);
```

`setAttribute` does not parse HTML markup, yet `href` has **URL/navigation semantics**. If the string is interpreted as an **executable URL scheme** or an off-policy destination, JS string encoding cannot stop the effect.

One handling approach:

```javascript
function allowHttpUrl(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new TypeError("URL sai kiểu/độ dài");
  }

  const url = new URL(rawUrl, window.location.origin);
  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new TypeError("Scheme không được phép");
  }

  // Example: app only permits same-origin paths.
  if (url.origin !== window.location.origin) {
    throw new TypeError("Origin không được phép");
  }

  return url.href;
}
```

This example uses a **same-origin policy** for illustration; apps linking externally may need a separate origin allowlist. Beyond `protocol`/`origin`, you must also consider redirects, host canonicalization, credentials/userinfo, ports, and SSRF if the backend makes HTTP requests.

`encodeURIComponent` is suitable for encoding a **URL component**, not for "sanitizing an arbitrary URL" or neutralizing a `javascript:` scheme. A JS encoder also cannot validate URLs, and URL attribute output encoding is **a separate context**.

## 15. Template Literals: Another Delimiter and Expression Interpolation

JavaScript template literals use backticks and support expression interpolation:

```javascript
const product = "Notebook";
const message = `Đang xem: ${product}`;
```

If a server places data directly into the **source of a template literal**, it can encounter:

- Backticks closing the literal.
- `\` altering escaping.
- Syntax sequences starting with `${` and closing with `}`, causing JavaScript to **evaluate an expression**.
- Raw `<` inside HTML `<script>` interpreted by the HTML tokenizer.
- Template tags or other constructs carrying distinct semantics.

Pattern to avoid:

```javascript
// UNSAFE: dynamic JS source built by concatenating input into backticks.
const source = "const greeting = `" + userSuppliedGreeting + "`;";
```

Do not think escaping double quotes or using a JSON string encoder covers template literals. **Different grammars require separate rules.**

Correct approach: keep the **template literal in static code** and pass data via **runtime binding**:

```javascript
const greeting = String(profile.displayName);
const message = `Xin chào, ${greeting}`;

document.querySelector("#greeting").textContent = message;
```

Here `greeting` never becomes template literal source; its value is simply interpolated by a **static expression written by the developer**.

**Tag functions are not sanitizers by default.** When using `html`, `css`, or a library's tagged-template API, know whether it encodes/interpolates as data, builds raw HTML, or concatenates SQL/DOM source. Protection comes from the **API's contract**, not from backticks.

## 16. `eval`, `Function`, and String-Based Timers: No "JS Encoder" Saves Every Case

APIs accepting **source code** rather than data are high-risk points:

```javascript
// UNSAFE with untrusted values.
eval(userSuppliedExpression);
new Function("value", userSuppliedBody);
setTimeout(userSuppliedCodeString, 1000);
```

When business logic genuinely needs to select among a few behaviors, use **enum/typed dispatch**:

```javascript
const ACTIONS = Object.freeze({
  show: () => showPanel(),
  hide: () => hidePanel(),
});

function runAction(actionName) {
  if (typeof actionName !== "string" ||
      !Object.hasOwn(ACTIONS, actionName)) {
    throw new TypeError("Action không hợp lệ");
  }
  ACTIONS[actionName]();
}
```

For timers:

```javascript
setTimeout(() => refreshDashboard(), 1000);
```

The callback is a **function**, not a code string. For user-authored rules or formulas, choose a **restricted expression language, parser/AST, allowlisted operations, budgets, and an appropriate sandbox** instead of feeding raw text to the JavaScript compiler.

If code genuinely must generate JS source under a trusted build process, separately review source generation, compiler capabilities, CSP, and supply chain. **Never reuse a data serialization helper as a code-execution authorization policy.**

## 17. External JS Files and Dynamic Data

A file like `/assets/app.js` is **JavaScript source**. In web applications, it is best to:

- Build JS from reviewed source code.
- Never template `app.js` dynamically with raw user data.
- Load data via JSON APIs or a server-generated HTML-safe JSON data block when SSR is needed.
- Set appropriate `Content-Type` and cache/`nosniff` headers.
- Use CSP to restrict allowed script origins.
- Use Subresource Integrity (SRI) for external static resources where required by the environment.

If an endpoint returns JavaScript source per request, that surface requires its own **output source generation policy**. Avoid JSONP and logic that "returns JavaScript code with a URL-supplied callback name" just to support legacy frontends.

**Be careful with module import URLs:** `import(userSuppliedUrl)` or dynamic `<script src=...>` is a **code loading decision**, not string literal escaping. Enforce a module/resource allowlist and CSP, never letting input dictate arbitrary executable sources.

## 18. JSONP: When Data Is Wrapped into JavaScript Source

JSONP is a legacy technique returning **JavaScript code calling a callback**, not pure JSON:

```text
callbackName(<serialized-data>);
```

If the client chooses `callbackName` and the server concatenates it directly into the response source, the **callback name** is **part of JavaScript syntax**. JSON serialization of the inner data **does not protect** a manipulated callback identifier/source.

The modern approach is an **`application/json` endpoint + strict CORS policy** when cross-origin access is needed. If legacy constraints require keeping JSONP:

1. Never accept arbitrary callback expressions.
2. Only allow callback identifiers from a reviewed allowlist/grammar.
3. Enforce appropriate origin/consumer/authorization checks.
4. Never expose private data via an endpoint permitting cross-origin script inclusion.
5. Maintain a deprecation plan.

A callback that looks like a valid identifier still does not mean the request is authorized to read sensitive data. **JSONP also turns data into an executable script context**, which is unsuitable for most modern architectures.

## 19. Unicode Escapes, Backslashes, and "Value" vs. "Representation"

Distinguish carefully:

- An actual `<` character in data.
- The source sequence `\u003C` instructing the JS/JSON parser to produce the value `<`.
- A literal six-character text sequence of backslash + `u003C`, if business logic wants to display `\u003C` literally.

Example:

```javascript
const actualLessThan = "\u003C";
const literalBackslashSequence = "\\u003C";

console.log(actualLessThan === "<");          // true
console.log(literalBackslashSequence === "<"); // false
```

A good encoder **preserves the logical value** after parsing/deserialization, altering only the representation to stay valid at the sink. If the data already contains a literal backslash, the JSON serializer must represent that backslash per JSON rules before an HTML-safe step replaces `<`.

An anti-pattern is **manually replacing `\u003C` with `<` on the server and printing raw text**; doing so **decodes before the HTML parser boundary** and can restore characters that needed escaping.

**Never double-decode arbitrarily.** Especially when data flows through URL decoding, `JSON.parse`, the HTML parser, a template engine, and a custom unescape utility, define **exactly one decode per layer** per protocol.

## 20. U+2028 and U+2029: Compatibility and Test Cases

Two Unicode characters often mentioned in JavaScript encoding:

- **U+2028 LINE SEPARATOR**
- **U+2029 PARAGRAPH SEPARATOR**

Historically, these characters could cause valid JSON text **to be rejected** by certain older JavaScript source parsers; modern JavaScript has improved compatibility.

For inline JSON/JavaScript embedding needing broad environment support, you can escape them as `\u2028` and `\u2029` as in the helper in section 7.

This is a **compatibility and consistency measure**, not the only source of HTML/JS XSS. **Escaping `<` for the HTML script raw-text boundary remains the more prominent security boundary** when embedding arbitrary data.

Tests should assert:

- The runtime JSON/JS value after parsing equals the input string.
- The script element is not closed prematurely.
- The encoder introduces no syntax errors on supported browsers/runtimes.
- Other logging/serialization paths do not double-encode or corrupt Unicode.

## 21. JSON Strings Inside JS Strings: Avoid Double-Layer Quoting

A common trap is placing a JSON serializer **inside pre-written quotes**:

```html
<!-- UNSAFE BY DESIGN: data representation overlaps contexts. -->
<script>
  const configText = "SERVER_INSERTS_JSON_TEXT";
</script>
```

If `SERVER_INSERTS_JSON_TEXT` is already a complete JSON string literal, it **already includes outer quotes**. Wrapping extra `"` around it can produce invalid syntax or tempt template authors to drop escaping at some layer.

Right design when needing a **runtime string**:

```javascript
// Server emits a full JSON string literal, adding no surrounding quotes.
const message = SERVER_GENERATED_SAFE_JSON_STRING_LITERAL;
```

Right design when needing a **runtime object**:

```javascript
const config = SERVER_GENERATED_SAFE_JSON_OBJECT_LITERAL;
```

If you intentionally want to store JSON text as a string inside JS, serialize the **JSON text a second time per contract** (a string holding JSON text) and document why nesting is needed. Usually `<script type="application/json">` or a JSON endpoint is better.

**Never stitch "JSON fragments" into an expression by hand**; serialize the complete typed value.

## 22. Template Engine HTML Autoescaping Does Not Equal JS-Safe Embedding

Many template engines HTML-escape by default:

```text
"  -> &quot;
<  -> &lt;
&  -> &amp;
```

This suits **HTML text/attribute contexts** per their rules and configurations. Inside the raw content of `<script>`, however:

- HTML character references **are not decoded** the same way as in text/attributes.
- `&quot;` can become literal `& q u o t ;` characters in JavaScript source, **not the `"` JavaScript expects**.
- Some template directives disable escaping, potentially re-exposing raw `</script>` to the HTML parser.
- An expression properly escaped for HTML text is not automatically safe if placed inside a **JS string delimiter**, event handler, or URL.

Example template slots:

```text
HTML text slot        → template auto-HTML-escape
HTML attribute slot   → template attribute-escape
<script> JSON literal → dedicated HTML-safe JSON serializer
Event-handler source  → avoid; switch to addEventListener
URL href/src          → parse/allowlist URL + attribute-escape if rendering HTML
```

**Never use "triple braces/raw output" just because HTML escaping breaks JSON inside scripts.** Instead, produce a value **serialized specifically for the script data context** and use it only in that slot. Verify whether the engine runs any extra escaping after your helper.

Teams should name helpers after their exact context, e.g., `serializeJsonForHtmlScript`, rather than misleading names like `sanitize` or `escapeAll`.

## 23. Frontend Frameworks and SSR: Data Can Travel Multiple Paths

React, Vue, Svelte, Angular, and other frameworks differ in text/attribute rendering, hydration, raw HTML opt-ins, and SSR. No single rule applies identically across every framework and version.

General review points:

1. **Default text interpolation** is usually handled more safely by frameworks than raw HTML, though exact APIs must be verified.
2. Raw HTML APIs like React `dangerouslySetInnerHTML`, Vue `v-html`, or equivalents require **HTML sanitization and policy** when content is untrusted.
3. SSR/bootstrap state may be serialized into HTML. **Inspect the framework's serializer path** and how it handles `<`, scripts, and hydration data.
4. Never replace the framework's default serializer with bare `JSON.stringify` into an inline script because it seems "faster."
5. Data from props/state is runtime data; never turn it into dynamic function/template source.
6. Attribute URLs like `href` and `src` still require their own policies.
7. Only render data the authenticated principal is authorized to view, even when serialization is XSS-safe.
8. When upgrading frameworks or SSR plugins, add regression tests for HTML script boundaries.

**Hydration does not make server data automatically trusted at every sink.** A client component can still pass strings to raw HTML, iframe `srcdoc`, or custom templating.

## 24. CSP: Supplemental Defense, Not a Replacement for a JavaScript Encoder

**Content Security Policy (CSP)** can restrict allowed script execution sources, inline scripts, dynamic code evaluation, and related risks.

A typical architectural goal:

- Load JavaScript from **trusted origins**.
- Avoid inline event handlers and string-based dynamic code.
- Use nonces/hashes for genuinely necessary inline scripts under CSP.
- Avoid `unsafe-inline` and `unsafe-eval` wherever possible.
- Monitor violation reports and govern policies across endpoints.

However:

- CSP does not turn unescaped data into a **syntactically valid JS literal**.
- CSP is not a sanitizer for `innerHTML` or HTML attributes.
- If an inline script carries a **valid nonce** yet improperly interpolates data into source, CSP may **allow that script to execute**.
- CSP behavior varies across browsers/versions; test in target environments.
- CSP can mitigate some XSS impact, yet cannot replace schema validation, tenant authorization, or sink-specific encoding.

**Good design combines:** avoiding code generation from input → context-accurate serializer when unavoidable → CSP/Trusted Types defense in depth → real browser testing.

## 25. Trusted Types: Protecting Selected DOM Sinks, Not Replacing Serialization

**Trusted Types** (in supporting browsers) helps enforce policies on selected **DOM injection sinks** such as APIs accepting HTML/script/ScriptURL per the platform's supported list.

Architectural example:

```text
Raw user text
  -> render as textContent                          [preferred]

Trusted rich HTML workflow
  -> approved sanitizer + Trusted Types policy
  -> designated HTML sink                           [if needed]

Dynamic script code
  -> avoid; if truly required, dedicated security review
```

Notes:

- Never create a Trusted Types policy that simply returns raw input "for convenience."
- Trusted Types does not automatically HTML-escape every value.
- Trusted Types does not apply uniformly to **every** JavaScript expression/source context.
- Browser support and the `require-trusted-types-for` CSP directive must be verified per deployment.
- Server-side HTML/JS script serialization still requires separate controls.

A good Trusted Types policy centralizes and makes auditable an **intentional HTML rendering path**; it does not turn `eval(userData)` into sound business logic.

## 26. A JavaScript Encoder Is Not Input Validation

Output encoding and input validation answer different questions:

| Control | Question | Example |
| --- | --- | --- |
| **Type/schema validation** | Does the value have the right type, length, or enum? | `theme in {"light","dark"}` |
| **Authentication** | Who sent the request? | Principal from verified session/token |
| **Authorization** | Can the principal view/edit this object? | `profile.ownerId`, tenant scope |
| **JavaScript encoding** | Can the data be represented as a JS literal in this context? | JSON data literal with proper escaping |
| **HTML/DOM encoding** | Could the data be interpreted as HTML markup? | `textContent`, HTML text encoder |
| **URL policy** | Are destination/method/protocol allowed? | Same-origin, `https:` allowlist |
| **Resource limits** | Could input/output exhaust resources? | Body size, nesting depth, response bytes |
| **CSP** | Which scripts may the browser run? | Nonce, `script-src` |
| **Sanitization** | If intentionally accepting a markup subset, what is allowed? | HTML sanitizer |

**Validation and encoding are usually both necessary.** For example, `displayName` may accept `<` as valid data without necessarily rejecting it at input. At render time, use the right text sink or output encoding.

Conversely, a JSON field `role: "admin"` may be perfectly HTML-safe serialized yet **is not authoritative data** for granting privileges.

## 27. Passing Data to HTML Later: Second-Order XSS

Suppose the app safely places bootstrap data into a script:

```javascript
window.__BOOTSTRAP__ = {
  "displayName": "\u003Csample\u003E"
};
```

During HTML parsing, the data source is safe; runtime `displayName` is the string `<sample>`.

If the client app writes:

```javascript
// UNSAFE: data re-enters an HTML source context.
profileElement.innerHTML = window.__BOOTSTRAP__.displayName;
```

it has sent the data into **another parser**, requiring separate protection. Solution:

```javascript
profileElement.textContent = window.__BOOTSTRAP__.displayName;
```

This illustrates **data that passed a valid encoder yet still causes risk at a downstream sink**. Never attach a global flag like `isSafeString=true` and reuse the value across every context.

The same principle applies on the server: a JavaScript-encoded string used in a SQL query must still be a **bound parameter**; when used as a URL it must be parsed/validated; when used as a CSS property it must follow CSS policy.

## 28. Values from Database/Queue/Cache Are Not Automatically Trusted at Render

A username may have been written to the database months ago:

```text
Day 1: User submits displayName → stored in DB via prepared SQL.
Day 2: SSR reads displayName → prints into inline <script>.
Day 3: Frontend reads bootstrap JSON → renders into DOM.
```

SQL parameterization on Day 1 ensured the data did not alter SQL syntax during `INSERT`; **it did not make the content HTML-safe/JavaScript-safe** on Day 2 or DOM-safe on Day 3.

This creates a **stored/second-order injection** path if later a user can trigger a sink where developers trusted "data from DB."

Sources to treat as untrusted data per policy:

- Profiles/bios/comments from the database.
- Webhooks or partner APIs.
- Data in caches/queues/report jobs.
- Tenant-level config/theme/feature names.
- CMS content and rich text.
- Template variables from plugins/automations.
- Model/LLM outputs, search snippets, or external documents.
- Log lines later displayed on dashboards.

**Do not output-encode at DB save time to serve all channels.** Keep a **canonical data representation** and encode **at the sink**. If you HTML-encode at save time and later need JSON/CSV/CLI, you risk double encoding and corrupted semantics.

## 29. Redundant Encoding and Step Ordering

An error-prone pipeline:

```text
Raw value
  -> HTML escape
  -> JSON.stringify
  -> URL encode
  -> place into <script>
```

There is no guarantee the final string still represents the intended value. These encoders serve **different grammars**.

Better principles:

1. Identify the **final target of the current step**.
2. Identify **enclosing parsers** (HTML script raw text, JS expression, URL attribute...).
3. Serialize the value **once per data format** as needed.
4. Encode the **outermost boundary** the value crosses.
5. Once runtime receives the data, do not manually decode again unless protocol-required.
6. When data moves to another sink, use the **new API/encoder for that sink**.

Example for inline JS data: `serializeJsonForHtmlScript` creates a JSON literal and protects the HTML parser in one dedicated helper. Example for runtime DOM text: `textContent` needs no prior JS escaping.

**The rule is not "the more escaping the safer"**; it is "represent **each parser context accurately**, preserving the logical value."

## 30. Why `encodeURIComponent`, HTML Escaping, and Base64 Are Not JS Encoders

Commonly misused functions/representations:

| Mechanism | Proper Use | Do Not Treat As |
| --- | --- | --- |
| `encodeURIComponent` | A single URL component via UTF-8 percent-encoding | JavaScript string/source encoder |
| `encodeURI` | A structured URL per function semantics | Arbitrary URL allowlist/sanitizer |
| HTML escaping | HTML text/attribute contexts | JS source literal encoder inside `<script>` |
| `JSON.stringify` | Data JSON serialization | HTML-safe script encoder without extra steps |
| Base64 | Binary-to-text transport/storage | Security encoding against XSS |
| `RegExp.escape` (where available) | Literal text inside a regex pattern | JS source/HTML sanitizer |
| CSS escaping | Contextual CSS identifiers/strings | JavaScript/HTML encoding |
| SQL parameter binding | Values inside SQL queries | Way to construct JS literals |
| Unicode normalization | Canonical text representation per policy | Output encoding for browsers |
| HTML sanitizer | Permitted subset of HTML markup | JS expression/source sanitizer |

**Base64 is especially misunderstood:** encoding a malicious string into Base64 does not make it harmless if the app decodes it and feeds it to `innerHTML`, `eval`, or another sink. Security lies in **how data is used after decoding**, not in the Base64 alphabet.

## 31. Python: Generating HTML-Safe JSON for SSR

Whether the backend is written in JavaScript, Python, Java, or another language, the issue is identical: **JSON text embedded inside an HTML script element must avoid raw HTML tag delimiters**.

Python example producing safer JSON text for a script data context:

```python
import json
from typing import Any


def serialize_json_for_html_script(data: Any) -> str:
    """Only for JSON DTOs inside HTML <script> text."""
    json_text = json.dumps(
        data,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
    )

    return (
        json_text
        .replace("<", "\\u003C")
        .replace(">", "\\u003E")
        .replace("&", "\\u0026")
    )


bootstrap = {
    "theme": "dark",
    "displayName": "<sample>",
    "unreadCount": 3,
}

encoded = serialize_json_for_html_script(bootstrap)
assert "<" not in encoded
assert json.loads(encoded) == bootstrap
```

In this example:

- `json.dumps` escapes quotes, backslashes, and control characters per JSON.
- `ensure_ascii=True` emits non-ASCII code points as JSON Unicode escapes, including U+2028/U+2029, for consistency in environments needing compatibility. This is a choice, not mandatory for every JSON API.
- Replacing `<`/`>`/`&` is **HTML-script context hardening**.
- `allow_nan=False` forbids serializing NaN/Infinity into non-standard JSON tokens.
- `assert json.loads(encoded) == bootstrap` verifies logical value preservation.

**Never use this function as an HTML text encoder, HTML attribute encoder, or URL encoder.** Its name and docstring restrict its use case.

A Python web framework/template engine may already ship a maintained safe helper for embedding JSON in HTML. If so, use the official helper and test it on your deployed version rather than building a second unreviewed serializer.

## 32. A Separate Rule for Rich Text and Intentional HTML

Some products genuinely need to display user-supplied HTML: CMS articles, email previews, rich-text editors, formatted comments.

This is not solved by "encoding everything as a JS string and calling `innerHTML`." Proper steps depend on the contract:

1. Define the **allowed subset of HTML tags/attributes/protocols**.
2. Use a maintained sanitizer configured for the browser/server environment, disallowing arbitrary scripts/handlers/styles.
3. Keep the DOM sink in one clearly reviewed code path.
4. Combine with Trusted Types if browsers support it and the threat model fits.
5. Control `href`/`src` URLs and dangerous attributes.
6. Never accept arbitrary template/script code in rich text.
7. Test mutation XSS, nested markup, encoded attributes, and sanitizer regressions against the real library.

If only text is needed, **`textContent` is the preferred choice** and no HTML sanitizer is required.

**Never use regex to strip a few `<script>` tags** and assume HTML is safe; HTML parsers have many states, encodings, and namespaces that require a dedicated tool.

## 33. Iframes, `srcdoc`, and Other Embedded Environments

Data may also be sent into:

- `iframe.srcdoc`: entire content is parsed as an **HTML document**.
- `document.write` / `document.writeln`: accepts HTML source.
- SVG markup: has grammar/attributes and execution capabilities needing control.
- Template compilers or HTML string-to-DOM libraries.
- Browser extensions or WebView JS bridges.

A **JavaScript encoder** for string literals cannot replace HTML sanitizers or DOM text APIs for these sinks.

Avoid:

```javascript
// UNSAFE with content not permitted as HTML:
iframe.srcdoc = userSuppliedContent;
document.write(userSuppliedContent);
```

If intentional HTML preview is needed, consider a **sandboxed iframe**, sanitizer, origin separation, and proper CSP. An iframe sandbox also relies on its tokens/permissions; it is not an absolute boundary if `allow-scripts`/`allow-same-origin` are granted carelessly.

With **`postMessage`**, received data is runtime data. Still verify `origin`/`source`, schema, and permissions before using it in DOM/URL/command paths. Encoding does not verify the sender.

## 34. Unit Testing the JavaScript Serializer: Preserving Data and Removing Raw `<`

A context encoding helper must have **direct regression tests**, not only happy-path tests with ordinary names.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

// Assumes importing serializeJsonForHtmlScript from the implemented module.

test("HTML-safe JSON preserves data after parsing", () => {
  const samples = [
    "",
    "An",
    'An "Minh"',
    "O'Reilly",
    "backslash \\ and newline \n next line",
    "<sample>",
    "</script>",
    "<!-- <script> -->",
    "\u2028 and \u2029",
    "\\u003C literal text",
    "á / 漢字 / 😊",
    { theme: "dark", displayName: "<sample>" },
    [null, true, 0, "abc"],
  ];

  for (const original of samples) {
    const encoded = serializeJsonForHtmlScript(original);

    assert.equal(typeof encoded, "string");
    assert.equal(encoded.includes("<"), false);
    assert.equal(JSON.stringify(JSON.parse(encoded)),
                 JSON.stringify(original));
  }
});

test("top-level undefined is not treated as JSON", () => {
  assert.throws(
    () => serializeJsonForHtmlScript(undefined),
    TypeError
  );
});

test("escaped script delimiter does not emit raw close-tag", () => {
  const data = {
    message: "</ScRiPt><div>text</div>",
  };
  const encoded = serializeJsonForHtmlScript(data);

  assert.doesNotMatch(encoded, /<\/script/i);
  assert.equal(JSON.parse(encoded).message, data.message);
});
```

**Test limitation:** `JSON.parse` checks JSON semantics yet **does not simulate the full HTML parser**. To verify a real SSR template, you need **integration/browser tests** that generate the HTML document, parse it, and verify script element count, JSON data, and the absence of unintended DOM nodes/scripts.

This test alone does not guarantee the app avoids `innerHTML` later or avoids returning unauthorized data.

### Testing Data Outside the JSON Contract

Add cases when using the helper for endpoints:

- Top-level `undefined`, functions, symbols.
- `BigInt` and circular references causing serialization errors.
- NaN/Infinity when disallowed by business rules.
- Objects with unauthorized `toJSON` or getters.
- Excessively large or deeply nested objects/arrays.
- Duplicate keys from raw JSON if parsed before serialization.

Enforce **schema validation and resource quotas** before building a bootstrap payload. Do not measure size only after serialization, since serializing a huge object graph may already exhaust CPU/RAM.

## 35. Integration/Browser Test for the HTML Script Boundary

An SSR template may use a **script data block**:

```html
<script id="bootstrap" type="application/json">
SERVER_GENERATED_HTML_SAFE_JSON
</script>
```

In a browser test you can:

1. Have a test server render the page with display names containing quotes, backslashes, `</script>`, `<!--`, U+2028/U+2029, and Unicode.
2. Open the page with the application's actual CSP.
3. Verify the `#bootstrap` element remains intact and `textContent` parses into the original data.
4. Verify **no extra script elements, event handlers, or HTML nodes** are generated from the data.
5. Verify the frontend renders `displayName` as text.
6. Verify script sources and CSP nonces/hashes work as expected.
7. Verify other users'/tenants' information does not appear in bootstrap data.
8. Verify page caching never mixes data across principals.

A browser testing framework like Playwright can inspect the DOM after the HTML parser runs; illustrative code:

```typescript
// Pseudocode/test skeleton: renderTestPage is a fixture to implement.
test("SSR data stays data", async ({ page }) => {
  const payload = {
    displayName: "</script><span>TEST_MARKER</span>",
  };

  await renderTestPage(page, payload);

  const value = await page.locator("#bootstrap").evaluate((el) => {
    return JSON.parse(el.textContent ?? "{}");
  });

  expect(value.displayName).toBe(payload.displayName);
  expect(await page.locator("span").filter({
    hasText: "TEST_MARKER"
  }).count()).toBe(0);
});
```

This example only checks a test marker as a `span` element; in a real system, choose markers, selectors, and page fixtures that do not collide with valid application content.

**Never use "no alert fired" as sole proof of XSS safety.** Check DOM structure, output semantics, and CSP violations/console behavior per test design.

## 36. Multi-Layer Testing: Encoded Data Still Must Not Be Used as Code

An end-to-end test suite should map across trust boundaries:

| Boundary | Input Test | Expected Outcome |
| --- | --- | --- |
| HTTP/schema | Display name with quotes and `<` | Accepted if policy allows text |
| Database | Saved via parameter binding | Value preserved, SQL syntax unaltered |
| JSON endpoint | `application/json` | `JSON.parse` receives exact value |
| HTML script data | String resembling `</script>` | Does not close element prematurely |
| JS literal | Quotes/backslashes/newlines | Creates no extra statements/expressions |
| JS template literal | Text resembling `${...}` | Not evaluated as template source |
| HTML text | Markup characters in value | Displayed as plain text |
| HTML attribute | Quotes/& and encoded text | Creates no new attribute |
| Event handler | Handler-like input | Never enters inline event source |
| URL href | Scheme outside allowlist | Rejected before navigation |
| CSS | Dynamic class/property | Separate property/value policy |
| DOM rich HTML | If HTML is supported by contract | Sanitizer + Trusted Types when needed |
| JSONP | Client callback | No arbitrary executable callback |
| `eval`/`Function` | JS-looking text | Never executed as code |
| PostMessage | Message from unknown origin | Reject origin/schema before DOM |
| SSR cache | Tenant A/B | No bootstrap data leakage |
| Repeated encode | Text containing `&lt;` | Preserves logical value per schema |
| Oversized input | Huge body or bootstrap | Rejected/capped before serialization |
| CSP | Inline scripts under strict policy | Never requires enabling `unsafe-inline` |
| Browser versions | Unicode separators | No syntax errors across support matrix |

**A test checking only HTTP 200 or an "escaped" string is insufficient.** Results must be accurate in **data value, DOM structure, and access control**.

## 37. Case Study: SSR Dashboard Page with Customer Names and Orders

A SaaS platform has a dashboard showing customer name, order count, and activity list. A Node.js backend renders the HTML page and wants to pass data to JavaScript.

### 37.1. Legacy Design

```javascript
// UNSAFE: raw data concatenated into JavaScript/HTML source.
const html =
  "<script>window.bootstrap = {" +
  "name: '" + user.displayName + "'," +
  "count: " + user.orderCount +
  "};</script>";
```

Flawed across multiple layers:

1. `displayName` is concatenated into a **single-quoted JS string**.
2. `'`, `\`, newlines, and raw `<` are unhandled.
3. The HTML parser can process a closing script tag inside the data.
4. `orderCount` is not verified to be a valid number.
5. Queries loading user/order data require tenant authorization.
6. If the script is inserted into a template via raw output, framework autoescaping may be bypassed.
7. If the client later calls `innerHTML`, risk continues.
8. If the SSR page is shared-cached, one tenant could receive another tenant's data.

### 37.2. New Design: JSON Endpoint (Preferred)

```text
GET /dashboard
  -> render HTML shell
  -> load /assets/dashboard.js (static JS)
  -> fetch /api/dashboard/bootstrap
       -> authenticate principal
       -> authorize tenant/orders
       -> typed DTO with bounded fields
       -> Content-Type: application/json
  -> render with textContent/framework text bindings
```

Benefits:

- No need to generate JS source from data.
- Simpler HTML/JS parser boundaries.
- Easier to enforce strict CSP.
- API has independent authorization, caching, and logging.

### 37.3. If SSR Requires Inline Bootstrap Data

```javascript
const bootstrap = {
  displayName: validatedUser.displayName,
  orderCount: validatedOrderCount,
  theme: validatedTheme,
};

const safeLiteral = serializeJsonForHtmlScript(bootstrap);

// Server template owns the element:
// <script id="bootstrap" type="application/json">SAFE_LITERAL</script>
```

Frontend:

```javascript
const element = document.getElementById("bootstrap");
const bootstrapData = JSON.parse(element.textContent);

const nameEl = document.getElementById("customer-name");
nameEl.textContent = bootstrapData.displayName;
```

Requirements to guarantee:

- Data is filtered/authorized per principal/tenant.
- No secret tokens or unnecessary internal fields are returned.
- The helper is placed strictly in the **script text node**, never used as an attribute or HTML text.
- Static JS never calls `eval` and never passes `displayName` into `innerHTML`.
- CSP/nonces, if inline executable scripts exist, are properly configured.
- Even JSON/data blocks must be HTML-safe serialized.
- Responses/caching are scoped strictly by user and tenant.

### 37.4. Storing and Rendering Across Multiple Systems

Suppose a customer name is entered in a CRM, travels through a queue, and is saved in the database:

```text
CRM webhook
  -> JSON parser / schema
  -> parameterized DB insert
  -> background synchronization
  -> SaaS dashboard SSR bootstrap
  -> browser DOM render
```

None of those prior steps turned `displayName` into **"trusted JavaScript/HTML."** Only when rendering data into HTML/JS do we apply the context-appropriate encoder; if the browser subsequently passes data to an HTML sink, it must choose a text API or sanitizer.

### 37.5. Acceptance Tests

- Normal names display accurately.
- Names with quotes, backslashes, newlines, and Unicode are preserved.
- Names containing raw `<` or closing-script-like strings do not break HTML structure.
- The data block parses JSON into exact values.
- No unintended DOM elements/event handlers/scripts arise from input.
- `orderCount` is strictly a valid schema number; raw JS expression strings are rejected.
- Tenant A never sees Tenant B's user/order data, even in View Source, network responses, or cached SSR HTML.
- Unknown fields and oversized payloads are rejected/capped.
- Code does not introduce `unsafe-inline`/`unsafe-eval` merely for serialization.
- Regression tests run after upgrading template engines/frameworks/SSR libraries.

## 38. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`JSON.stringify` is always enough inside `<script>`" | The HTML parser still has a raw-text closing tag boundary |
| "Escaping JS quotes alone finishes the job" | Backslashes, control chars, and the HTML script tokenizer remain |
| "HTML escaping also works for JS literals" | HTML entities inside raw script text behave differently |
| "Escaping lowercase `</script>` is enough" | HTML parsers have case/lexer states; escaping every `<` in data is far safer |
| "`<script type=application/json>` needs no escaping" | Still an HTML script element; the parser scans for the closing tag |
| "An escaped JS string can be passed to `innerHTML`" | Runtime strings are data; DOM HTML sinks need separate policy |
| "`textContent` needs `JSON.stringify` first" | Text sinks do not parse markup; extra serialization corrupts display |
| "`setAttribute` is always safe" | `onclick`, `href`, `style`, and dynamic attribute names carry distinct semantics |
| "JavaScript encoding makes `javascript:` URLs safe" | URL schemes/destinations require a URL policy |
| "`encodeURIComponent` replaces JS string encoding" | Percent-encoding is for URL components, not JS grammar |
| "Base64 is a sanitizer" | Decoding and feeding into a dangerous sink still carries risk |
| "Template literals need no escaping" | Source containing backticks and `${...}` has execution semantics |
| "CSP replaces output encoding" | A nonced script can still suffer unsafe data interpolation |
| "Trusted Types protects all JavaScript source" | Covers a set of DOM injection sinks; does not replace serializers or authz |
| "TypeScript proves data inside scripts is safe" | Runtime values still require schema validation and serialization |
| "Data from the database is clean" | Stored/second-order injection happens at the new sink |
| "JSONP is safe because the payload is JSON" | Callback wrapping is JavaScript source |
| "The more encoding layers the better" | Each encoding targets one parser; double encoding corrupts data |
| "Escaping once works for every output" | Each sink (HTML, JS, CSS, URL, SQL) requires dedicated handling |
| "No alert popup means no XSS" | Inspect DOM/side effects and browser behavior |
| "Safe script serialization means any data can be made public" | Data permissions and cache privacy are independent |

## 39. Code Review Checklist for JavaScript Encoders

1. Which inputs enter **JS source**, and why are they not passed as runtime JSON/data?
2. Can inline scripts be replaced with **static JS + an `application/json` endpoint**?
3. If inline data is required, does the serializer emit a **complete JSON literal** rather than a fragment?
4. Is raw `<` escaped in **HTML `<script>` data** to prevent premature closing tags?
5. Is there a compatibility policy for `>`/`&` and U+2028/U+2029?
6. Are tests verifying value preservation when parsing JSON after encoding?
7. Is `JSON.stringify` output mistakenly nested inside **pre-written JS quotes**?
8. Is data placed into template literal source or dynamic expressions?
9. Are inline event handlers like `onclick`/`onload` concatenated from input?
10. Are `eval`, `new Function`, string-based `setTimeout`, or dynamic import sources built from input?
11. Are `href`/`src`/`javascript:` URLs user-chosen without parsing/allowlisting?
12. Are `encodeURIComponent` or Base64 confused with JS encoders?
13. Is `textContent` used for text, avoiding `innerHTML` and `document.write`?
14. Is rich HTML sanitized per policy and Trusted Types where applicable?
15. When emitting HTML attributes, is proper HTML attribute encoding or a DOM setter used?
16. Is the code blindly relying on template autoescaping for script contexts without verification?
17. Is `<script type=application/json>` still HTML-safe serialized?
18. Are framework SSR/hydration serializers maintained and tested on the actual deployed version?
19. When data later flows to DOM/URL/CSS/SQL sinks, is each sink protected separately?
20. Are data-only DTOs used instead of serializing arbitrary objects with getters/`toJSON`?
21. Are body size, nesting depth, response bytes, and serialization cost bounded?
22. Are `undefined`, `BigInt`, cycles, and non-finite numbers handled per explicit schema?
23. Are authentication/authorization and PII/secret minimization enforced before sending data to browsers?
24. Do SSR/JSON responses use proper cache headers and tenant/user partitioning?
25. Is CSP configured properly without relaxing `unsafe-inline`/`unsafe-eval`?
26. Are there browser tests for quotes, backslashes, newlines, raw `<`, and closing script strings?
27. Do tests verify HTML DOM structure adds no extra nodes/scripts for special inputs?
28. Are U+2028/U+2029 and other Unicode characters tested across the support matrix?
29. Are JSONP/dynamic callback JavaScript sources blocked or restricted on legacy endpoints?
30. Are parser/serializer failures tested to **fail closed** instead of falling back to raw output?
31. Are template/SSR changes audited after dependency upgrades?
32. Does logging avoid dumping raw HTML/JSON containing sensitive user data?
33. If using `postMessage`/WebViews, is there an origin/schema/bridge permission policy?
34. Do developers distinguish **encoded representation** from **parsed logical value** when debugging?
35. Are context-named helpers such as `serializeJsonForHtmlScript`, `renderText`, and `validateUrl` clearly owned?

## 40. Key Takeaways

A **JavaScript encoder** is not just quote replacement in a string. When passing data from the server into **JavaScript source**, you must ensure it becomes a **syntactically valid data literal**. When that source sits inside **HTML `<script>`**, you must also protect the **HTML raw-text parser**: `JSON.stringify` alone is insufficient if the data contains raw `<`; an **HTML-safe JSON serializer** should escape `<` as `\u003C`, optionally adding `>`, `&`, and U+2028/U+2029 per policy.

A **safer design** avoids generating JavaScript code from input: use **static JS + JSON endpoints**, `<script type="application/json">` with HTML-safe serialization when SSR requires it, `textContent` for text, and `addEventListener` for handlers. **Never use encoding to legitimize `eval`, inline event attributes, or `javascript:` URLs.**

Every encoding targets a **destination context**. Data safely placed into a JS string can still become XSS in `innerHTML`, URL misuse in `href`, or SQL injection if concatenated into a query. Encode at **each sink**, keep schemas/authorization/resource limits independent, and test real browsers across script boundaries.

Model to remember: **untrusted value → data-only DTO → context-right serializer → HTML/JS parser → runtime data → sink-specific API/policy**. The goal is for data to remain data across every parser layer, never silently becoming control syntax or execution privilege.
