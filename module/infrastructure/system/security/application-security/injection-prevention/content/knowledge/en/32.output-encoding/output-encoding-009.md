# Encoding Order: The Sequence of Decoding, Normalization, Validation, and Output Encoding at the Sink

## 1. Core Problem: The Right Encoder at the Wrong Time Is Still Dangerous

**Encoding order** governs **when** data is decoded, canonicalized, validated, sanitized for structured content, and output-encoded/escaped for display. In application security, a value may pass through multiple parsers, each interpreting different characters and representations. If a developer places encoding at the wrong step or reuses an encoded result in another context, data can be:

- **Interpreted as syntax** rather than text, such as HTML/XSS or JavaScript.
- **Altered in meaning across multiple decodes**, causing validation bypasses, path/URL confusion, or business bugs.
- **Encoded twice**, making the UI render literal `&lt;` instead of `<`, corrupting search and stored data.
- **Mixed across contexts**, such as using HTML escaping for a JavaScript string and assuming the script is safe.
- **Corrupted in identity**, such as encoding a string before computing a signature, comparing usernames, or querying a database.

In the **Output encoding** chapter of the **Injection Prevention** module, the key principle is: **keep data in its business-meaningful form throughout most of the pipeline; when passing data to an interpreter or renderer, apply the defense matching the final output context**.

There is no single `escape()` function for HTML, URLs, CSS, JavaScript, SQL, command lines, JSON, and templates. **The transformation order must follow the actual parsing path**, not a mechanically memorized list of techniques.

### Learning Objectives

After this lesson, you can:

1. Distinguish **transport decoding, Unicode normalization, validation, HTML sanitization, and output encoding**.
2. Determine the proper sequence when data enters **HTML text, HTML attributes, URLs, JavaScript, JSON, the DOM, and CSS**.
3. Explain why **"encode as early as possible"** is not a sound XSS defense principle.
4. Understand why **"inner context first, outer context second"** is a conditional rule only when nested contexts cannot be avoided.
5. Prevent **double encoding, double decoding, decode-after-validation**, and misordered serialize-sanitize-mutate steps.
6. Use **structurally safe APIs** instead of manually assembling strings for interpreters.
7. Write unit/integration tests proving data renders accurately without executing.

## 2. A Single Data Flow Crosses Multiple Parsers

A display name field might travel through this pipeline:

```text
HTTP bytes → URL/JSON parser → application string → database
           → template engine → browser HTML parser → DOM
           → JavaScript reading textContent/dataset → further rendering
```

**Each arrow can change representation.** For example, a raw query containing `%3C` can be turned into `<` by the URL parser. At an HTML text sink, `<` must render as data rather than creating an HTML tag. When the browser parses `&lt;` in HTML source, the DOM text node holds `<` normally—that is the **expected outcome**, not a "suspicious decode" on its own.

### Boundary Diagram

```mermaid
flowchart TD
    A["Untrusted transport bytes"] --> B["Protocol parser/decoder"]
    B --> C["Canonical value per data contract"]
    C --> D["Type/shape validation + business authorization"]
    D --> E["Store/pass structured data"]
    E --> F{"Which sink is targeted?"}
    F -->|"HTML text/attribute"| G["HTML contextual encoding / safe templating"]
    F -->|"DOM text"| H["textContent / createTextNode"]
    F -->|"URL component"| I["URL APIs + component encoding + policy"]
    F -->|"JSON response"| J["JSON serializer + accurate MIME"]
    F -->|"Rich HTML"| K["Policy-based HTML sanitizer"]
    G --> L["Browser HTML parser"]
    H --> M["DOM"]
    I --> N["URL parser / navigation"]
    J --> O["Client JSON parser"]
    K --> L
```

**Note:** "canonical value" simply means applying transformations **permitted by the data contract**. Do not automatically URL-decode a JSON string, NFKC-normalize every person's name, or repeatedly unescape HTML entities. On identity fields like usernames, identity transformations must be explicitly defined to prevent collisions.

## 3. Five Operations: Different Goals, Different Timing

| Operation | Purpose | Example | Do Not Confuse With |
| --- | --- | --- | --- |
| **Decode** | Read a protocol representation into a value | URL `%3C` → `<` during query parsing | Input "cleanup" |
| **Canonicalize/normalize** | Choose a standard business representation | Unicode NFC for a policy-governed identifier | Universal sanitizer |
| **Validate** | Verify type, grammar, bounds, permissions | Order ID matches format and authorized tenant | HTML/SQL escaping |
| **Sanitize** | Strip/transform **permitted structured content** | Rich HTML allows only certain tags/attributes | Encoding all text as entities |
| **Output encode/escape** | Keep a **data value** from becoming sink syntax | `<` → `&lt;` in HTML text source | Source authentication or authorization |

### No Single Global Invariant Sequence

For **ordinary plain text** rendered in HTML, the sequence is typically:

```text
Parse → intentional validate/canonicalize → store as data
      → HTML text encoding at render → browser parse → text node
```

For **permitted rich HTML**, it may be:

```text
Parse input format → validate quotas → HTML sanitizer policy
      → store sanitized version or sanitize at render
      → insert via safe HTML sink, without double-encoding all markup
```

For a **URL inside an HTML attribute**:

```text
Parse/validate URL policy → encode URL components structurally
      → serialize URL → HTML attribute encoding when emitting HTML source
```

For a **JSON API**, use a JSON serializer and accurate `Content-Type`; **do not HTML-encode all JSON strings** simply because a browser may read the response. A field `"<b>Lan</b>"` inside JSON can be valid data. When the client places that field into HTML, safe rendering is the responsibility of the **client's sink**.

## 4. Golden Rule: Encode at the Output Sink, Matching the Sink's Context

Suppose the server receives a name:

```text
Logical name: A&B <C>
```

To render this name as **HTML text**:

```html
<p>A&amp;B &lt;C&gt;</p>
```

After the browser parses it, the user sees:

```text
A&B <C>
```

That is **one context-appropriate HTML text encoding**, not "putting entities into the database."

### Why Not Encode Immediately When Receiving the Request?

If the application stores `A&amp;B &lt;C&gt;` in the database instead of the original name:

- UIs using autoescaping will emit `A&amp;amp;B &amp;lt;C&amp;gt;` in HTML source, displaying literal entities on screen.
- Search, uniqueness checks, sorting, or exports operate on a representation that no longer reflects business data.
- Other sinks like JSON, logs, URLs, PDFs, or emails must guess whether data **has already been HTML-encoded**.
- A developer might try to "decode back before displaying," introducing another error-prone boundary.

**Recommendation:** store data per **data contract**, never saving an HTML-escaped copy just for reuse. If structured safe HTML must be stored, manage it explicitly as **sanitized rich HTML with policy/version metadata**, distinct from plain text.

### Do Not Encode the Entire Template/Document

```text
Wrong idea: HTML-encode all of "<p>" + name + "</p>"
Right: trusted "<p>" + encodeHtmlText(name) + trusted "</p>"
Better: template engine autoescape or DOM text APIs
```

If you encode the whole template, the `<p>` tag turns into plain text. If you encode only a data value and later pass it into another context, re-evaluate from the new sink.

## 5. HTML Text Context: Data Must Not Create Tags

HTML text appears between element tags:

```html
<div class="customer-name">UNTRUSTED_TEXT_HERE</div>
```

Critical characters when serializing HTML text are `&` and `<`; many encoders also escape `>` and single/double quotes for consistency and API reuse.

### Small Illustrative Encoder Example

```js
function encodeHtmlText(value) {
  const entities = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#x27;",
  };
  return String(value).replace(/[&<>"']/g, ch => entities[ch]);
}

console.assert(
  encodeHtmlText('A&B <C>') === "A&amp;B &lt;C&gt;"
);
```

This is an **illustrative transform example**, not an endorsement to build a custom HTML library in large applications. Prefer template engine autoescaping or **`textContent`**. Ensure the value is genuinely a string; never silently coerce `null`/objects to strings in sensitive APIs unless allowed by data contract.

### DOM APIs Are Often Easier to Control

```js
const name = "A&B <C>";
const element = document.querySelector("#customer-name");
element.textContent = name;
```

`textContent` does not parse data as HTML markup. To build a new text node, use `document.createTextNode(name)`. **Never HTML-encode strings before assigning to `textContent`**: `&lt;` will render literally as entity text because this API already keeps the value as text.

### Anti-Pattern: `innerHTML`

```js
// Wrong if userName is an untrusted string.
element.innerHTML = userName;

// Right when only text is needed.
element.textContent = userName;
```

Never use `innerHTML` merely because words like `script` or a few brackets were stripped. HTML parsers support many elements, attributes, namespaces, and event handlers; **blacklists are not HTML sanitization**.

## 6. HTML Attribute Context: Quote and Escape in the Right Place

HTML attributes are a distinct context from HTML text:

```html
<input value="UNTRUSTED_VALUE_HERE">
```

When building **HTML source as a string** on the server, wrap attribute values in quotes and apply HTML attribute escaping matching the quote delimiter; libraries typically encode `&`, `<`, `>`, `"`, and `'`.

```js
function encodeHtmlAttribute(value) {
  return encodeHtmlText(value); // Illustrative: encodes all 5 characters above.
}

const label = 'Lan" autofocus data-x="1';
const html = '<input value="' + encodeHtmlAttribute(label) + '">';
// Quote characters in data turn into &quot;, never closing the value attribute.
```

**Never drop quotes** around attribute values thinking `<` was already encoded. In unquoted attributes, whitespace, `=`, backticks, and other characters follow separate rules; risk is higher and oversights are easy.

### URL, Event Handler, and Style Attributes Are Not Plain Text Attributes

Even with proper HTML attribute escaping, attributes like `href`, `src`, `onload`, or `style` carry **embedded sub-languages/semantics**:

- `href`: has a URL parser, scheme, and navigation policy.
- `onload`/`onclick`: JavaScript source; **never put untrusted text here**.
- `style`: CSS syntax and URL-valued properties; requires dedicated API/allowlists.
- `srcdoc`: holds another HTML document; requires an HTML sandbox/sanitization policy.

**HTML attribute escaping protects only the HTML syntactic boundary**; it does not verify that a URL is HTTPS or that JavaScript source is safe.

## 7. Multi-Layer Rule: Identify Inner Parser First, Outer Parser Second

When you truly must serialize a value inside **two nested contexts**, escaping may need to run **from the inner context outward to the outer context**, because the browser parses the **outer** layer first and hands its content to the **inner** parser.

Example of a URL query value inside an HTML attribute:

```text
Logical value:     "red & blue"
URL component:     red%20%26%20blue
URL query:         /search?q=red%20%26%20blue&sort=new
HTML source attr:  href="/search?q=red%20%26%20blue&amp;sort=new"
Browser URL:       /search?q=red%20%26%20blue&sort=new
URL query parser:  q = "red & blue"; sort = "new"
```

Here **URL component encoding runs first**, followed by **HTML attribute encoding on the final URL string**. The two operations cannot be arbitrarily swapped: HTML-encoding first would percent-encode `&amp;` as part of the URL value, changing query semantics.

### This Rule Is Not Permission to Put Data in Executable Contexts

Documentation sometimes describes "JavaScript string escaping then HTML attribute escaping" for a value inside an inline event handler. While that models the parser layers, **you should never design event handler attributes from untrusted data**. A far more durable approach is **eliminating inline JavaScript** and using `addEventListener` with data held in safe text/attributes.

**In summary:** the **inner first, outer last** order serves to **analyze nested-context serialization**; it does not replace picking a **safe sink** or enforcing policies on permitted URLs, code, or styles.

## 8. URL Component Encoding Must Pair with URL Policy

URL encoding, often called *percent-encoding*, represents a **component** within URL syntax rather than making an arbitrary URL "safe." For example, when a user searches for `A&B`:

```js
const queryValue = "A&B";
const encoded = encodeURIComponent(queryValue);
console.assert(encoded === "A%26B");
```

Concatenating raw values into a query string lets `&` be read by the URL parser as a **parameter separator**. Conversely, encoding an entire URL indiscriminately alters `:`, `/`, or `?` needed for URL structure.

### Prefer URL APIs for Structural Construction

```js
function buildSearchUrl(query) {
  if (typeof query !== "string" || query.length > 200) {
    throw new Error("INVALID_QUERY");
  }
  const url = new URL("/search", "https://app.example.test");
  url.searchParams.set("q", query);
  url.searchParams.set("sort", "recent");
  return url;
}

const url = buildSearchUrl("A&B <C>");
console.assert(url.searchParams.get("q") === "A&B <C>");
```

`URLSearchParams` handles escaping per query parameter semantics. Never HTML-encode `query` **before** calling `searchParams.set()`; doing so causes the server's query parser to receive `&amp;` instead of the original `&`.

### When Rendering a URL into HTML Source

```js
const destination = buildSearchUrl("A&B <C>");
const markup =
  '<a href="' + encodeHtmlAttribute(destination.href) + '">Tìm kiếm</a>';
```

Here the **URL object is constructed first**, and serializing the URL into a **quoted HTML attribute** then requires HTML attribute escaping. With DOM APIs, manual HTML serialization is unneeded:

```js
const link = document.createElement("a");
link.href = buildSearchUrl("A&B <C>").href;
link.textContent = "Tìm kiếm";
document.body.append(link);
```

### URL Encoding Does Not Block Dangerous URL Schemes

```text
Untrusted URL → encodeURIComponent(url) ≠ verified destination/scheme
```

Client-supplied URLs must be parsed and checked against policies such as `https:`, trusted hostnames/origins, and redirect/network limits as required. HTML attribute escaping for `href="..."` **does not block** a URL with a forbidden scheme. If the server fetches the URL, also evaluate **SSRF**, DNS/IP ranges, redirects, and network privileges.

## 9. Validate URLs **After Parsing**, Before Using

Example feature permitting links only to a documentation domain:

```js
function approveDocsUrl(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("INVALID_URL");
  }

  let url;
  try {
    url = new URL(input);
  } catch {
    throw new Error("INVALID_URL");
  }
  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.test" ||
      url.port !== "" ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}

const safeHref = approveDocsUrl(
  "https://docs.example.test/start?topic=A%26B"
);
```

Crucial **ordering** points:

1. Never use checks like `startsWith("https://docs.example.test")` to decide hostname validity.
2. Let the `URL` parser extract hostname, scheme, port, and credentials.
3. Validate **the parsed components** against the business allowlist.
4. Only then assign to `href`/DOM properties or HTML-attribute-encode when serializing markup.

Lookalike hostnames from Unicode/punycode or similar spellings still require an explicit policy if internationalized domains are permitted. **Never percent-decode a whole URL multiple times** before parsing; browsers, proxies, and backends may differ in semantics.

### Path Segments Differ from Full Paths

If users control only a **path segment** like `documentId`, construct the URL from segments with a narrow grammar or use an appropriate URL API. `encodeURIComponent("a/b")` yields `a%2Fb`, yet **downstream servers/routers may handle encoded slashes differently**. Never rely on percent-encoding alone to prevent path traversal: path traversal must be enforced at the filesystem/resource authorization boundary.

### Fragments and Queries Are Not "Harmless by Default"

Fragments can be read by client JavaScript as DOM sources; queries can enter SQL, templates, or redirect logic. URL parsing/encoding protects only **URL syntax**, not how each extracted value is used **after parsing**.

## 10. JSON Escaping Is Not HTML Escaping

JSON has its own parser and escape syntax: strings may hold quotes, backslashes, and control characters in escaped form. Use a JSON serializer:

```js
const payload = {
  customerName: 'A&B <C> "D"',
  note: "dòng một\ndòng hai",
};

const jsonBody = JSON.stringify(payload);
const parsed = JSON.parse(jsonBody);
console.assert(parsed.customerName === payload.customerName);
```

In a pure JSON response (`Content-Type: application/json`), **do not HTML-encode all string values before `JSON.stringify`**. Otherwise, clients receive entities instead of the original data.

### Distinguish Representation-Specific Escaping

| Context | Example Purposeful Transform |
| --- | --- |
| HTML source text | `<` → `&lt;` |
| JSON string literal | `"` → `\\"` inside JSON source |
| URL query component | `&` → `%26` |
| JavaScript string literal | Quotes/backslashes/control chars per JS grammar |
| SQL value | **Bind parameter**, never self-escaped via HTML/JSON |
| Process `argv` | Pass an argument array, never concatenate shell source |

### JSON APIs Can Still Be Misrendered on the Client

```js
// Client receives valid JSON yet feeds text into HTML source:
const name = apiResponse.customerName;
element.innerHTML = name; // Wrong for untrusted plain text.

// Right:
element.textContent = name;
```

**A JSON parser is not responsible for making values safe for the HTML DOM.** Any new context arising **after parsing JSON** must be protected at that new sink.

### Accurate `Content-Type` and Browser Behavior

APIs returning JSON should emit `application/json` MIME along with appropriate HTTP security controls. Never serve user-containing JSON as `text/html` expecting JSON escaping to defeat the HTML parser. `X-Content-Type-Options: nosniff` helps mitigate MIME confusion where supported, yet **does not replace using the right parser and sink**.

## 11. JavaScript String Context: Escaping Differs from HTML and JSON

If code constructs **JavaScript source** by concatenating user input:

```js
// Conceptual anti-pattern:
const scriptSource = "const name = '" + untrustedName + "';";
```

A quote or backslash in input can alter JavaScript semantics. HTML encoding is wrong for JavaScript string literals, and `encodeURIComponent` is not JS escaping either.

### Best Solution: Avoid Generating Dynamic JavaScript Source

```js
function greet(name) {
  const message = document.createElement("span");
  message.textContent = name;
  document.querySelector("#greeting").replaceChildren(message);
}

// name is data received via fetch/JSON/data attribute.
greet(apiResponse.customerName);
```

A **static** script receiving data via a JSON API, runtime state, or DOM attributes is far easier to review than a server template interpolating data into source code.

### `JSON.stringify` Alone Is Insufficient When Embedded in HTML Scripts

A pattern that looks safe:

```text
<script>
  const initialState = JSON_STRINGIFY_RESULT;
</script>
```

`JSON.stringify` protects **JSON/JavaScript string** syntax, yet the browser **parses HTML before JavaScript**. A string containing `</script>` inside data can be seen by the HTML parser as closing the script element **even inside a JavaScript string literal**.

Therefore, if JSON data must be embedded inside a script element, use an **HTML-script-safe JSON serializer** handling HTML parser hazards (especially `<` and script closing sequences) rather than bare `JSON.stringify`. The preferred approach remains **fetching JSON separately** or using a framework API built for safe embedding.

## 12. JSON Inside a Script Element: Two-Parser Order and Conditional Safety

Suppose the server must embed state for client bootstrapping:

```html
<script id="initial-data" type="application/json">SAFE_JSON_HERE</script>
```

**Warning:** Even though `type="application/json"` stops execution as JavaScript code, **the HTML parser still recognizes closing `</script>`**. Thus raw `JSON.stringify` is insufficient when a string contains `<`.

### Serialize JSON, Then Escape for the HTML-Script Context

```js
function jsonForHtmlScript(value) {
  return JSON.stringify(value).replace(/</g, "\\u003C");
}

const source = {
  name: 'A&B <C>',
  note: '</script><span>data only</span>',
};

const safeSerialized = jsonForHtmlScript(source);
console.assert(!safeSerialized.includes("<"));
console.assert(JSON.parse(safeSerialized).note === source.note);
```

When placed inside the HTML script element **verbatim as text**:

```html
<script id="initial-data" type="application/json">
{"name":"A&B \u003CC>","note":"\u003C/script>\u003Cspan>data only\u003C/span>"}
</script>
```

This HTML merely illustrates that **`</script>` no longer appears in the HTML source**; in real rendering, the serializer must emit the full bytes and place the escaped value **once**. `\u003C` inside JSON source is restored to `<` by `JSON.parse`.

### Extract Data via `textContent` and `JSON.parse`

```js
const node = document.getElementById("initial-data");
const initialData = JSON.parse(node.textContent);

// Never use node.innerHTML to extract JSON, and never manually HTML-unescape.
const nameNode = document.getElementById("name");
nameNode.textContent = initialData.name;
```

**Never call a manual HTML entity decoder** before `JSON.parse` when the representation is properly encoded script text; doing so can alter data or cause parser mismatches. Avoid inserting extra markup into script content **after** the serializer protects it.

### Note on Template Engines and Default Escaping

A template engine may automatically HTML-encode `safeSerialized` into entities, making the JSON unparseable or changing backslashes/ampersands. When embedding JSON, use your **framework's official script-safe JSON helper** and test the final HTML source. Never disable autoescaping across the whole template to "fix JSON," since other HTML positions still rely on escaping.

## 13. HTML Parsing Differs from JavaScript Parsing: Order Causes Misconceptions

Browsers ingest HTML source and build the DOM. For `<script>`, the HTML parser determines the boundaries of the script element **before** the JavaScript engine parses the script syntax. Consequently:

1. **Outer HTML context** determines where the script element ends.
2. **Inner JavaScript/JSON context** determines how content inside is parsed.
3. Escaping only for step 2 cannot prevent data from altering step 1.

Similarly, in an inline event handler `onclick="..."`, the HTML parser resolves HTML entities to form the attribute value before the browser executes that value as JavaScript source. An encoded entity is not a **reliable source-code boundary**.

### Why Not Manually Assemble Strings for `onclick`?

```html
<!-- Anti-pattern: data must not be interpolated into JavaScript source -->
<button onclick="handleUserValue('UNTRUSTED_DATA')">Gửi</button>
```

Replace with:

```js
const button = document.querySelector("#submit-button");
const userValue = apiResponse.userValue;

button.addEventListener("click", () => {
  handleUserValue(userValue);
});
```

With this pattern, data stays in a **JavaScript variable**, never parsed by the JS parser as new source code. If `handleUserValue` later passes the value into `innerHTML`, `eval`, or dynamic SQL, protect it at that **new sink**.

## 14. Use DOM Attribute/Property APIs to Eliminate an Escaping Layer

When constructing an element via the DOM, use **property/attribute APIs** instead of serializing raw HTML:

```js
const name = 'A&B "Lan" <C>';
const input = document.createElement("input");
input.type = "text";
input.value = name;
input.setAttribute("aria-label", name);
document.querySelector("#form").append(input);
```

DOM APIs keep the value as an attribute/property without requiring manual HTML entity escapes. The browser handles serialization with proper encoding if the DOM is serialized later.

### Do Not Mistake This for "Every `setAttribute` Is Safe"

```js
// Needs a URL scheme policy, not just the API:
link.setAttribute("href", userSuppliedUrl);

// Never turn user input into code:
element.setAttribute("onclick", untrustedJavaScript);
```

`setAttribute` prevents **breaking out of HTML attribute syntax** when you avoid HTML strings, yet **attribute values still carry their own semantics**. For URLs, invoke a parser/allowlist first; for event handlers, never assign raw code; for `style`, use CSS property APIs with controlled values.

### `dataset` and Second-Order Rendering

```js
button.dataset.label = userValue;

// Later reading data:
const label = button.dataset.label;
target.textContent = label; // Right for text.
// target.innerHTML = label; // Wrong without rich HTML sanitization.
```

**Passing through `dataset` does not "clean" data.** If read out and sent to another interpreter, re-evaluate context and defend at that sink.

## 15. Template Engine Autoescaping: Trust Defaults, Do Not Mark Safe Carelessly

Template engines such as Jinja2, Django templates, or Thymeleaf normally escape HTML text and common attribute values safely. Prefer syntax rendering **data values** and avoid raw HTML syntax unless strictly required.

### Python/Jinja2

```python
from jinja2 import Environment, select_autoescape

env = Environment(autoescape=select_autoescape(
    enabled_extensions=("html", "xml"),
    default_for_string=True,
))

template = env.from_string("<p>{{ display_name }}</p>")
result = template.render(display_name='A&B <C>')
assert "&amp;" in result and "&lt;C&gt;" in result
```

**Never HTML-escape `display_name` before calling `render`** when the template already autoescapes. When a value genuinely contains literal entity text like `&lt;`, autoescaping preserves it on screen rather than trying to "decode once so it looks nice."

### `|safe` and `Markup` Markers

```jinja2
<!-- Use for plain text -->
<p>{{ display_name }}</p>

<!-- DO NOT use for untrusted text -->
<p>{{ display_name | safe }}</p>
```

`safe`/`Markup` essentially asserts the content is already safe for the HTML context. **It performs no sanitization.** Use it only for code-managed markup or output from a verified sanitizer, noting that safe markings can propagate across string operations.

### Never Render Template Source from Input

```python
# Anti-pattern:
# env.from_string(user_template_source).render(context)

# Recommended:
template = env.get_template("profile.html")  # Code-managed template source.
html = template.render(display_name=user_display_name)
```

Output encoding stops data from **becoming HTML syntax** at render time; it cannot prevent **server-side template injection (SSTI)** if users control **template source**. Protect that trust boundary before the template compiler parses anything.

## 16. Django Templates, Java/Thymeleaf, and Server-Side HTML

### Django Templates

```django
<p>{{ user_display_name }}</p>
```

Under Django's default autoescaping, values are escaped when rendered to HTML. Never apply `|safe` or `{% autoescape off %}` to untrusted content merely to avoid `&lt;` appearing in source.

If the product must render user-supplied HTML snippets, build a dedicated sanitizer/policy instead of disabling escaping globally.

### Thymeleaf/Spring

```html
<!-- Renders escaped text per HTML output -->
<span th:text="${profile.displayName}"></span>

<!-- Risky with untrusted rich HTML -->
<div th:utext="${profile.bioHtml}"></div>
```

`th:text` renders escaped text, while `th:utext` emits unescaped HTML. Never pass plain untrusted input to `th:utext`. If rich HTML is required, use a maintained sanitizer with explicit tag/attribute/URL policies, verifying framework version and output context.

### JSP and `c:out`

In legacy JSP applications, escaping tags like JSTL `<c:out>` can suit HTML text:

```jsp
<c:out value="${user.displayName}" />
```

Across JSP/EL and template engines, never assume **every interpolation syntax** escapes automatically. Check the **specific directive/tag** and engine version/config rather than applying one blanket assumption.

### Do Not Assume Autoescape Covers JS/CSS/URL Semantics

If a template inserts data into `<script>`, `style`, `href`, or inline event handlers, HTML autoescaping is usually **insufficient** to control those embedded languages. Keep data out of executable contexts or use dedicated APIs.

## 17. React, Vue, Angular, Svelte: What Frameworks Handle and What They Do Not

Frontend frameworks typically escape **plain text interpolations** automatically, making them safer than manual `innerHTML`. Still, escaping covers only **specific APIs/sinks**.

### React: Children Text vs. Raw HTML

```jsx
function Profile({ displayName }) {
  return <p>{displayName}</p>; // Data rendered as text.
}

// Needs a sanitizer if HTML is genuinely permitted by business rules:
function UnsafeBio({ bio }) {
  return <div dangerouslySetInnerHTML={{ __html: bio }} />;
}
```

React does not sanitize raw HTML passed via `dangerouslySetInnerHTML`. Similarly, `href={userUrl}` requires a URL scheme/origin policy per use case; JSX text escaping does not replace URL validation.

### Vue: Interpolation and `v-html`

```vue
<template>
  <p>{{ displayName }}</p>
  <!-- Use only when richHtml passed a policy-compliant HTML sanitizer -->
  <div v-html="richHtml"></div>
</template>
```

Vue text interpolation differs from `v-html`. `v-html` injects parsed HTML markup into the DOM; use it only for trusted sources or properly sanitized output, never letting user data drive privileged bindings or scripts.

### Angular: Bindings and Bypass APIs

Angular provides **contextual sanitization** for bindings like HTML and URLs, yet calling `bypassSecurityTrust...` explicitly **opts out** of that protection for the value type. Never invoke bypass APIs on raw untrusted input or use `ElementRef.nativeElement.innerHTML` to dodge template rules.

### Svelte and Raw HTML

```svelte
<p>{displayName}</p>

<!-- Only for properly sanitized richHtml -->
{@html richHtml}
```

Normal Svelte interpolation differs from `{@html}`. Across all frameworks, third-party widgets or direct DOM libraries can hit raw HTML sinks outside default escaping.

### Cross-Framework Rule

**Default to rendering plain text via text bindings.** Allow rich HTML only through an **explicitly marked, controlled API**, validate URL schemes/attributes, and never construct inline handlers or dynamic script source from raw input.

## 18. Rich HTML Needs a Sanitizer, Not Blanket Encoding

A forum/CMS app might let users submit:

```html
<p>Xin chào, <strong>mọi người</strong>!</p>
```

Encoding all markup as plain text displays literal `<p>` and `<strong>`—violating UX expectations. Yet passing raw HTML to `innerHTML` lets attackers inject disallowed tags, attributes, or URLs into the DOM.

**HTML sanitization** differs from output encoding: it runs a **maintained HTML parser and sanitizer** to strip or transform disallowed structures.

### Example Policy

| Category | Allowed (Example) | Disallowed (Example) |
| --- | --- | --- |
| Tags | `p`, `br`, `strong`, `em`, `ul`, `li`, `a` | `script`, `iframe`, `object`, `form` per use case |
| Attributes | `href` on `a` per URL policy, select needed `aria-*` | `onload`, `onclick`, arbitrary `style` |
| URL schemes | `https:`, optionally `mailto:` if needed | Schemes/protocols outside allowlist |
| Media | Possibly disallowed, or image proxy/CDN only | Raw external embeds or uncontrolled SVG |
| CSS | No inline styles, or a very narrow subset if required | Arbitrary CSS syntax |

**This list is illustrative only.** Sanitizers must understand HTML parsing rules, entity decoding, namespaces (SVG/MathML), URL canonicalization, malformed markup, and browser mutation behavior. Never write a regex like `/<script.*?>.*?<\/script>/` and call it an HTML sanitizer.

### Order When Handling Rich HTML

```text
Raw rich HTML input → HTML parser/sanitizer per policy
                   → safe HTML representation
                   → pass into HTML markup sink per contract
```

Never run **unescaping, template replacement, linkification, or uncontrolled DOM mutation after the sanitizer**. If a post-processing transform creates new HTML/URL syntax, the transformed output must be **re-sanitized per policy**.

### When Using Markdown

Markdown text is converted to HTML by a renderer. Sanitization normally sits **after the Markdown renderer emits HTML** (and after any planned markup transforms), right before the HTML sink:

```text
Untrusted Markdown → Markdown renderer → HTML sanitizer → HTML sink
```

Never assume a Markdown renderer blocks all raw HTML, protocol links, images, or dangerous plugins by default. When policy forbids **raw HTML**, configure the renderer to disable raw HTML and still sanitize if other HTML-producing paths exist.

## 19. Sanitization Order and Mutation XSS Risks

**Mutation XSS (mXSS)** occurs when differences in how a sanitizer, serializer, and browser parse/normalize HTML produce a final DOM structure the sanitizer did not anticipate.

A more common hazard is **transforming HTML after sanitizing**:

```text
Untrusted rich HTML → sanitizer PASS
                  → helper concatenates raw user string as markup
                  → innerHTML/render
```

The sanitizer did its job properly, yet the subsequent transform **broke its guarantee**. Calling `sanitize()` at one point does not attach a "permanently safe" badge across later transformations.

### Coordination Principles

1. Define a **single pipeline** authorized to produce permitted HTML.
2. Use a maintained parser-aware sanitizer, pin its version, and update on advisories.
3. Pass output only into the designated HTML sink; never unescape entities and feed them back into raw HTML.
4. If an editor/renderer rewrites anchors, images, or markup afterward, inspect/re-sanitize **after the rewrite**.
5. Avoid turning a sanitized fragment into **template source** or executable content.
6. When DOM-specific policies apply, test the **final DOM** rather than only comparing HTML strings.

### CSP and Trusted Types Support, Not Replace, Sanitizers

Content Security Policy (CSP) restricts script sources and execution behaviors. Trusted Types in supporting browsers can require selected DOM injection sinks to accept only policy-backed values. **Both are defense in depth**; if a policy blindly wraps raw input as "trusted HTML" or CSP allows broad inline scripts, the underlying flaw remains.

## 20. Double Encoding: Encoding the Same Value Multiple Times

Suppose the original data is `<`. One pass of HTML encoding:

```text
<  →  &lt;
```

If an encoder processes the **already-encoded** string again:

```text
&lt;  →  &amp;lt;
```

When the browser parses `&amp;lt;` as HTML text, the text node contains `&lt;` rather than `<`. Users see literal entity text. Double encoding usually causes **display and data-quality bugs**, yet can become a security risk when the system later **decodes again** and sends the value into an interpreter.

### Example to Avoid

```js
const original = "<b>Lan</b>";
const htmlEncoded = encodeHtmlText(original);
const encodedAgain = encodeHtmlText(htmlEncoded);

console.assert(htmlEncoded === "&lt;b&gt;Lan&lt;/b&gt;");
console.assert(encodedAgain === "&amp;lt;b&amp;gt;Lan&amp;lt;/b&amp;gt;");
```

### Why Not Auto-Decode to "Fix Display"?

A developer seeing entity text might add an HTML entity decoder before `innerHTML`. That can introduce **HTML syntax** from a value originally meant as plain text. The sustainable fix is **clarifying data representation and removing the redundant encoding step**, not decoding unconditionally.

### When Storing Entity-Encoded Data Is an Intentional Contract

Some legacy systems store HTML-safe fragments. If that cannot change immediately, **document the format explicitly in the schema/contract**, tracking policy version and distinguishing plain text vs. sanitized markup. During migration, use a tested pipeline rather than guessing how many `html.unescape` calls to run.

## 21. Double Decoding: A Later Layer Reinterprets Checked Data

Double decoding happens when the same encoding layer is **decoded multiple times** outside contract. Percent-encoding example:

```text
Raw value:     %253C
Decode 1:      %3C
Decode 2:      <
```

If a validator sees literal `%3C` after the first decode and permits it, while a downstream service decodes a second time and puts `<` into raw HTML, the earlier check no longer applies to the **value actually used at the sink**.

### Verification in JavaScript

```js
const raw = "%253C";
const once = decodeURIComponent(raw);
const twice = decodeURIComponent(once);

console.assert(once === "%3C");
console.assert(twice === "<");
```

**There is no rule saying "decode until no `%` remains."** For most APIs, **each parser should decode only the layer it owns**, per the published protocol. Applications must know whether the framework already parsed/URL-decoded queries/paths **before** controllers receive data.

### Decode-After-Validation Is a Broken Boundary

```text
Validate(rawRepresentation) → decode → useDecodedValue
```

If decoding alters the character set or structure, the validator checked a value **different from the value actually used**. In filesystems, URLs, template selectors, and identity fields, this pattern readily causes bypasses.

### "Always Decode Before Validation" Must Also Be Understood Properly

Never blindly apply **URL decoding** to a JSON string simply because it contains `%xx`. A field `productCode="X%20Y"` may contain `%` as valid literal data. Decode only when the **field contract** states the value is URL-encoded, or when the protocol parser already decoded that representation.

**Right question:** "What is the canonical representation accepted by contract, and is that exact value what enters the sink?"

## 22. Unicode Normalization, Charsets, and Inspection Order

Unicode allows multiple representations for visually equivalent strings. For example, an accented character can be a precomposed code point or a base letter plus a combining mark.

```python
import unicodedata

decomposed = "e\u0301"
composed = unicodedata.normalize("NFC", decomposed)

assert decomposed != composed
assert len(decomposed) != len(composed)
```

This is not an XSS bug by itself. Yet if an ID is **validated in form A** and normalized/case-folded into **form B** afterward, permission checks, uniqueness, or file paths can diverge.

### Choose Policy by Data Type

| Data Type | Approach |
| --- | --- |
| Opaque ASCII technical ID | Keep strict grammar; avoid NFKC without clear reason |
| Identity username | Define normalization/case policy, unique index, and collision handling |
| Personal/place names | Allow appropriate Unicode; never force ASCII to "stop XSS" |
| Files/paths | Parser/platform-specific canonicalization, path confinement, and permissions |
| Plain HTML text | Encode at render per HTML context regardless of diacritics |
| URL hostname | Use URL parser/IDN handling; apply scheme/host policy on parsed values |

**NFC and NFKC are not interchangeable.** NFKC applies compatibility mappings that merge visually or presentationally distinct characters. On identity fields, establish migration/collision policies and matching DB collation/comparisons.

### Do Not Treat Encoding as a Unicode Validator

`html.escape` or template autoescaping does not validate Unicode policy, UTF-8 validity, or length. When reading raw bytes, use an explicit charset decoder with a clear error policy (reject vs. replacement character) and field quotas. **Output encoding** protects the HTML parser; **input decoding/normalization** belongs to the data contract.

### Inconsistent Length Units

In JavaScript, `string.length` counts UTF-16 code units; in Python, `len(str)` normally counts Unicode code points; in UTF-8 bytes, one character can take multiple bytes. Grapheme clusters correspond closer to user-perceived characters. Body byte caps, string lengths, and visual character limits are **three distinct decisions**.

## 23. Misordered Processing Across Gateways, Frameworks, and Backends

A request can traverse a WAF/CDN, reverse proxy, API gateway, web framework, and backend service:

```mermaid
flowchart LR
    A["Raw HTTP request"] --> B["CDN/WAF URL parser"]
    B --> C["Reverse proxy path routing"]
    C --> D["Web framework decoding"]
    D --> E["Application validation"]
    E --> F["DB / URL / HTML sink"]
    B -.-> G["Never check one representation and use another"]
    E -.-> H["Never decode arbitrarily again"]
```

### A Typical Scenario

The gateway checks the raw path before URL decoding, while the framework decodes encoded delimiters into path components later. Consequently, gateway and application can **disagree** on which resource the request targets.

**Defense:** define clearly which component parses/canonicalizes URLs/paths, reject ambiguous representations per contract, and test **end-to-end** through the real proxy/router topology. You cannot fix parser mismatches by slapping `html.escape` inside a controller.

### Two Core Principles

1. **The exact same value is checked and used**: if input can transform between two steps, enforce policy after the transformation or redesign the pipeline.
2. **Never decode arbitrarily after authorization**: a path, tenant slug, or redirect URL changing meaning after permission checks can expose different resources.

### Do Not Confuse WAFs with Sink Protection

WAF signatures can spot certain patterns, yet parser differences and encoding variations mean a WAF cannot replace contextual HTML encoding, SQL parameterization, or URL validation. Treat WAFs as an auxiliary layer, never as a place to "pre-encode inputs safe."

## 24. CSS Context: CSS Escaping Does Not Equal CSS Value Validation

When data is placed into CSS text or `style` attributes, CSS syntax has its own escaping and parser. Even so, **accepting untrusted CSS source** is a risky design, even if HTML attribute quotes/escaping are handled properly.

### Pick from an Allowlist Instead of Accepting Arbitrary CSS

```js
const COLOR_BY_CHOICE = Object.freeze({
  normal: "#334155",
  warning: "#b45309",
  success: "#15803d",
});

function setStatusColor(element, choice) {
  if (!Object.hasOwn(COLOR_BY_CHOICE, choice)) {
    throw new Error("COLOR_NOT_ALLOWED");
  }
  element.style.color = COLOR_BY_CHOICE[choice];
}
```

Here the client picks only a **business key**, and code supplies the literal CSS property/value. No HTML/CSS escaping of raw CSS declarations is needed because raw declarations are never accepted.

### `CSS.escape` Applies Only to CSS Selector Identifiers

```js
const selector = "#" + CSS.escape(userProvidedElementId);
const element = document.querySelector(selector);
```

`CSS.escape` encodes data for use as a **CSS identifier/selector component**. It does not make a string safe for `style` property values, `url(...)`, or CSS stylesheet source. When using dynamic selectors, also enforce bounds/authorization if selectors target sensitive elements.

### CSS URL Properties

If users may choose a background image, the URL must pass a **URL scheme/origin/host policy**, and permitted properties must be tightly scoped. Forbid arbitrary user `style` strings rather than expecting an HTML encoder to neutralize CSS URL functions.

### Avoid `<style>` Source from Input

Never concatenate raw user data into `<style>...</style>` or CSS files expecting HTML text escaping to suffice. If an editor genuinely needs custom CSS, treat it as a **structured language** requiring its own parser/sandbox and policy, keeping it out of high-privilege same-origin DOM when unnecessary.

## 25. SQL, NoSQL, Command Lines, and LDAP: Output Encoding Does Not Replace Safe APIs

A classic mistake is HTML-encoding input to "stop all injections" and then feeding the encoded value into SQL or a shell. Those parsers do not treat HTML entities as safe syntax and follow completely different grammars.

### SQL: Bind Values

```js
// Anti-pattern: HTML escaping does not protect a SQL parser.
// const sql = "SELECT * FROM users WHERE name='" + encodeHtmlText(name) + "'";

// Right for a value in PostgreSQL:
const rows = await db.query(
  "SELECT id, name FROM users WHERE name = $1",
  [name]
);
```

After fetching `name` from the DB and rendering it into HTML, **then apply HTML contextual encoding** or text binding. If outputting `name` in JSON, use a JSON serializer.

### NoSQL: Typed Query Objects and Operator Policies

```js
// Anti-pattern if users control the entire filter object:
// await collection.find(req.body.filter).toArray();

// Idea: schema permits text values only while code owns fields/operators.
const docs = await collection.find({
  customerName: validatedName,
}).toArray();
```

Validation of `validatedName` must verify type and contract. Accepting regex patterns or operators like `$ne`/`$where` from users grants **query structure control**, which HTML escaping cannot fix.

### Shell: Fixed Executable + `argv`

```python
import subprocess

subprocess.run(
    ["/usr/bin/tool", "--input", trusted_input_path],
    shell=False,
    check=True,
    timeout=10,
)
```

Paths/arguments still require option/filename semantics and filesystem authorization; `shell=False` + `argv` avoids shell parsing, though it does not stop **argument injection** into the tool itself. Never HTML-escape arguments before passing them, as that corrupts real filenames.

### LDAP, XPath, and Expression Languages

Each parser has its own escaping/parameterization rules. LDAP filter escaping differs from LDAP DN escaping; XPath query construction and template/expression evaluation require APIs/DSLs separating source from data. **Never use HTML encoding as a generic escape.** When retrieved values are later emitted into HTML, HTML encoding still happens at **that output**.

## 26. Email, CSV, and Log Contexts: Same Value, Different Sinks

A customer name might be used in HTML email bodies, plain-text emails, CSV exports, and application logs. You cannot store one HTML-escaped copy and reuse it everywhere.

| Sink | Required Mechanism | Avoid |
| --- | --- | --- |
| Plain-text email body | Format text body directly, not as HTML | HTML entities to "escape email" |
| HTML email body | HTML contextual encoding / sanitizer for rich HTML | Raw untrusted HTML bodies |
| Email headers | Mail library header encoding/validation stopping CRLF/header injection | Concatenating raw names/subjects into SMTP headers |
| CSV cell | CSV writer quoting; plus formula-injection policy when opened in spreadsheets | HTML escaping or comma-only replacement |
| Structured JSON log | Structured logger/JSON serializer, bounded/redacted secrets | Concatenating raw user text into plain log lines |
| Plain log line | Escape control chars/newlines and fix event metadata | Treating log input as trusted syntax |

### CSV Formula Injection Is Separate from CSV Quoting

CSV writers quote and escape separators so files are **syntactically valid CSV**, yet spreadsheet viewers may evaluate cells starting with prefixes such as `=`, `+`, `-`, or `@` as formulas depending on the app. When exported data is opened in spreadsheets, enforce a dedicated **text-cell/formula policy** and test on target software. This is neither an HTML escaping nor a JavaScript encoding problem.

### Log Forging

A customer name containing newlines can forge log entries if written via `logger.info("User: " + name)` in line-oriented logs. Structured logging, redaction, and control-character handling mitigate this. **Never HTML-encode names in the DB** to prevent log forging; defend at the logging sink.

## 27. Encoding Does Not Replace Authentication, Authorization, or Semantic Validation

Suppose a user submits a document name `report-A`, which is properly HTML-encoded and rendered as text, yet the backend lets them download another tenant's document. Output encoding plays **zero role in access control**.

### Separate Questions

1. Does the string match the expected **data type, length, and grammar**?
2. Is the caller **authorized for the object/tenant/operation**?
3. Is the output interpreter kept in **data mode**?
4. Was the URL/path/source identifier chosen from a **trusted origin**?
5. Could encoding/decoding alter the semantics of the response or stored content?

### Business ID Example

```python
def get_order(order_id: str, principal, repository):
    if not valid_order_id(order_id):
        raise ValueError("INVALID_ORDER_ID")
    order = repository.find_for_tenant(order_id, principal.tenant_id)
    if order is None or not can_read_order(principal, order):
        raise PermissionError("NOT_ALLOWED")
    return order
```

After retrieving `order.customer_name`, escape it inside the template when rendering HTML. **Never replace `valid_order_id` or `can_read_order` with `html.escape`**: those functions answer completely different questions.

### "Already Sanitized" Also Does Not Mean Authorized

A rich HTML document that passed sanitization can still leak another tenant's data or link to internal resources. Sanitization controls HTML semantics, not read permissions or object ownership.

## 28. Matrix for Choosing Encoding Order by Output Sink

Each row describes a **typical data path**, not a substitute for inspecting the full parser pipeline. **Parse/validate** steps always apply per data contract and source trust.

| Logical Input | Final Sink | Primary Order | Common Pitfall |
| --- | --- | --- | --- |
| Customer name | HTML text | Parse → validate → HTML text encoder/autoescape → render | HTML-encoding on DB save, then autoescaping twice |
| Search term | DOM text | JSON parse → `textContent` | HTML-encoding before assigning `textContent` |
| Form value | HTML quoted attribute | Validate → HTML attribute escape → HTML parser | Unquoted attributes or skipping quote escaping |
| Query string value | URL query parameter | Validate → `URLSearchParams`/component encoding | Raw `&` concatenation or encoding entire URL as one component |
| URL in HTML `href` | HTML URL attribute | Build/parse URL → allow scheme/origin → serialize URL → HTML attribute escape | Only HTML-escaping `javascript:` URLs |
| Link via DOM API | `link.href` | Parse URL → policy → set DOM property | Assuming `setAttribute` validates schemes automatically |
| JSON response | Client JSON parser | Data schema → JSON serializer → `application/json` | HTML-encoding JSON string values |
| JS runtime text | `textContent` from JS data | Parse JSON → JS variable → `textContent` | Passing into `innerHTML` or `eval` |
| Initial state in `<script>` | HTML parser then JSON parser | JSON serializer → HTML-script-safe escape → script text → `JSON.parse` | Using bare `JSON.stringify` in HTML source |
| Raw inline event handler | JS parser inside HTML attr | **Keep untrusted values out of source**; replace with `addEventListener` | Only escaping HTML attribute |
| Rich text HTML | HTML markup sink | Policy-based HTML parse/sanitize → safe HTML sink | Regex script stripping or mutating after sanitizer |
| User Markdown | Rendered HTML | Markdown parser → HTML sanitizer → HTML sink | Sanitizing Markdown source before renderer generates new HTML |
| Selected CSS color | DOM style property | Enum → trusted CSS literal → `element.style.color` | Accepting arbitrary `style` strings |
| CSS selector ID | `querySelector` | Validate scope → `CSS.escape` on identifier → selector | Using CSS escape for URLs or CSS values |
| SQL value | DB statement | Schema validation → parameter binding | HTML/JSON escaping instead of prepared statements |
| SQL sort key | SQL identifier | Enum → mapped SQL literal/query builder | Binding column names as values or raw concatenation |
| Process argument | CLI `argv` | Validate value/tool policy → `argv` array | HTML-escaping then concatenating shell strings |
| CSV report | Spreadsheet cell | Typed data → CSV writer → text/formula policy | Only CSV quoting while ignoring formula semantics |
| Application log | Structured logger | Data minimization/redaction → structured serialization | Raw newlines in plain lines or HTML-encoding all data |

### One Data String May Need Different Encoders Across Output Paths

```text
                           ┌─> HTML template → HTML escape
Customer name in DB ───────┤
                           ├─> JSON API → JSON serializer
                           └─> CSV export → CSV writer + cell policy
```

Never create a `name_html_escaped` database column and feed it to JSON and CSV too. If a product caches pre-rendered HTML for performance, treat it as a **derived artifact with its own context, sanitizer/version, and cache invalidation policy**, never replacing the canonical value.

## 29. JavaScript Unit Tests: Single-Pass HTML Encoding, No Double Encoding

Examples using `node:test` and `node:assert/strict`. Functions `encodeHtmlText`, `jsonForHtmlScript`, and `buildSearchUrl` were defined earlier; in real projects, import the **actual production implementation** so tests never drift into testing a duplicate copy.

```js
import assert from "node:assert/strict";
import test from "node:test";

test("HTML text encoding preserves content when browser parses", () => {
  const raw = 'A&B <C> "D"';
  const encoded = encodeHtmlText(raw);
  assert.equal(
    encoded,
    "A&amp;B &lt;C&gt; &quot;D&quot;"
  );
});

test("Do not HTML-encode data twice", () => {
  const original = "<profile>";
  const once = encodeHtmlText(original);
  const twice = encodeHtmlText(once);
  assert.equal(once, "&lt;profile&gt;");
  assert.equal(twice, "&amp;lt;profile&amp;gt;");
  assert.notEqual(twice, once);
});

test("URL query value does not alter query param semantics", () => {
  const url = buildSearchUrl("A&B <C>");
  assert.equal(url.searchParams.get("q"), "A&B <C>");
  assert.equal(url.searchParams.get("sort"), "recent");
});

test("HTML-script-safe JSON contains no tag-opening delimiter", () => {
  const input = {
    name: '</script><img src="x">',
    notes: "A&B <C>",
  };
  const safe = jsonForHtmlScript(input);
  assert.ok(!safe.includes("<"));
  assert.deepEqual(JSON.parse(safe), input);
});

test("Data types preserved through JSON serializer", () => {
  const original = { label: "<tag> & text" };
  assert.deepEqual(JSON.parse(JSON.stringify(original)), original);
});
```

**Unit test limitation:** string comparisons do not prove how the real HTML parser or browser DOM behaves. For nested contexts, write **browser integration tests** inspecting DOM/runtime side effects rather than just `!encoded.includes("<")`.

### Negative Tests for URL Schemes

```js
test("Accept URLs only from approved domain", () => {
  assert.equal(
    approveDocsUrl("https://docs.example.test/start"),
    "https://docs.example.test/start"
  );

  for (const url of [
    "https://docs.example.test.evil.test/",
    "http://docs.example.test/start",
    "https://other.example.test/",
    "javascript:alert(1)",
    "https://user@docs.example.test/",
  ]) {
    assert.throws(() => approveDocsUrl(url));
  }
});
```

This only verifies the **policy of the illustrative function**. Features performing redirects or server-side fetches need separate tests for redirects, DNS/IP policies, browser navigation, and network egress.

## 30. Python Tests: HTML Escaping and Cross-Layer Representations

Python stdlib provides `html.escape` to represent plain text in HTML and `html.unescape` to turn HTML character references back into characters. **They serve opposite purposes.**

```python
from html import escape, unescape

raw = "A&B <C>"
encoded = escape(raw, quote=True)

assert encoded == "A&amp;B &lt;C&gt;"
assert unescape(encoded) == raw

# Encoding twice changes representation:
assert escape(encoded, quote=True) == "A&amp;amp;B &amp;lt;C&amp;gt;"
```

**Never call `unescape` in production code merely because data contains `&lt;`.** A technical article's real value may literally be `"&lt;"`; unescaping alters user-entered content.

### Testing with Jinja2 Autoescape

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ value }}</p>")

assert template.render(value="<b>Lan</b>") == (
    "<p>&lt;b&gt;Lan&lt;/b&gt;</p>"
)

already_encoded = "&lt;b&gt;Lan&lt;/b&gt;"
assert template.render(value=already_encoded) == (
    "<p>&amp;lt;b&amp;gt;Lan&amp;lt;/b&amp;gt;</p>"
)
```

The second test **does not mean Jinja has a bug**: Jinja behaved properly when given a text string containing literal entities. The issue lies in the **caller's data contract**: the caller handed an HTML-escaped representation to a sink expecting plain text.

### Testing Single vs. Double URL Decoding

```python
from urllib.parse import unquote

raw = "%253C"
once = unquote(raw)
twice = unquote(once)

assert once == "%3C"
assert twice == "<"
```

This test **explains representation differences**; it is not advice to decode twice. In real APIs, specify how many decode steps belong to the protocol and forbid transformers from altering values after authorization.

## 31. End-to-End Testing: Observing Final DOM and Side Effects

Tests comparing only HTML source can miss cases where the browser decodes HTML entities during parsing, JavaScript reads `dataset` and passes it into `innerHTML`, or a renderer mutates markup after sanitization.

### Integration Flow to Verify

```mermaid
flowchart LR
    T["Test input: <, &, quote, URL, Unicode"] --> A["API parser / schema"]
    A --> B["DB or message store"]
    B --> C["Server template / JSON API"]
    C --> D["Browser HTML/JSON parser"]
    D --> E["DOM / client-side rendering"]
    E --> F["Assert text, links, elements, events"]
    B -.-> G["Verify logical data is not pre-encoded"]
    E -.-> H["No unintended script/event side effects"]
```

### Useful Test Assertions

- Displayed text matches the **exact logical content**, including `<`, `&`, quotes, and Unicode, without showing `&amp;lt;` when the user typed `<`.
- The DOM contains no extra tags/attributes created from input outside policy.
- User data never triggers event handlers or scripts; use a **harmless counter/spy** in lab tests.
- Final `href`/`src` attributes match allowed URL schemes/origins, even when input contains percent-encoding.
- Data flowing through HTML attributes → `dataset` → text rendering **does not become markup**.
- Sanitized Markdown/rich-editor HTML obeys allowed tags/attributes/URLs.
- JSON APIs return **original schema values**, not HTML-escaped text.
- CSV/logs/other outputs enforce **their own policies**, independent of HTML representation.
- Inputs exceeding size/depth limits are rejected before expensive parsing/rendering.
- Rejected requests trigger no business side effects and leak no out-of-scope data.

### Illustrative Browser Test with Playwright (Conceptual)

```ts
import { test, expect } from "@playwright/test";

test("display name stays text and creates no markup", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/profile-test");
  await page.locator("#name-input").fill("<strong>Lan</strong>");
  await page.locator("#save").click();

  const rendered = page.locator("#profile-name");
  await expect(rendered).toHaveText("<strong>Lan</strong>");
  await expect(rendered.locator("strong")).toHaveCount(0);
});
```

This is a **schematic test**: URLs, pages, and IDs must exist in your project's fixture. It tests plain-text binding without destructive payloads. Run it on your target browsers/runtimes and verify data state/service behavior when used as a security release gate.

## 32. Self-Assessment Scenarios: Real-World Transformation Order Bugs

### Scenario A — HTML-Encoding Names at Registration

The backend receives `"A&B"`, turns it into `"A&amp;B"`, and saves it in `users`. Jinja2 templates have autoescaping enabled; the profile page displays `A&amp;B` as literal text.

**Analysis:** This is **double encoding**. Store the name per data contract and let templates HTML-encode at render time. Never fix it by disabling autoescape globally or unescaping in the UI.

### Scenario B — Embedding `JSON.stringify` Output Inside `<script>`

The server calls `JSON.stringify({name: userName})` and concatenates it directly into HTML between `<script>` and `</script>`.

**Analysis:** JSON serialization does not address the HTML parser boundary. Use **HTML-script-safe JSON serialization** or, preferably, a dedicated JSON API. Test with strings resembling closing script tags and verify DOM/scripts are unaltered.

### Scenario C — Putting a Name into `dataset`, Then Passing to `innerHTML`

The frontend safely sets `element.dataset.name = userName`. Another component reads `dataset.name` and runs `innerHTML = name`.

**Analysis:** `dataset` does not turn input into "trusted HTML." Every time a value switches sinks, apply the new sink's policy. For plain text, use `textContent`; for permitted rich HTML, use an appropriate sanitizer.

### Scenario D — HTML-Encoding a URL Query Before Building the URL

The application turns `"A&B"` into `"A&amp;B"` before calling `URLSearchParams.set("q", ...)`.

**Analysis:** The query value no longer matches the original data; the URL parser sees literal `A&amp;B`. Build URL queries from **logical values** via URL APIs, then HTML-attribute-encode the entire URL only when serializing it into HTML source.

### Scenario E — Escaping `href` Without Checking Scheme

The backend builds `<a href="...">` from a raw user URL, HTML-escaping quotes and `&`. Reviewers conclude every link is safe.

**Analysis:** Attribute syntax may be protected, yet the URL can hold an off-policy scheme or host. Parse and validate protocol/host/origin **before** assigning `href`. If the backend fetches URLs, also enforce SSRF policies.

### Scenario F — Button Using Inline `onclick`

A page renders `onclick="show('...')"` with `userName` and only HTML-escapes `userName`.

**Analysis:** The HTML parser decodes entities before the attribute value is interpreted as JavaScript source. Never treat HTML escaping as protecting JS grammar. **Eliminate the inline event handler**, bind events via `addEventListener`, and pass data via closures or state.

### Scenario G — Sanitizing Markdown Before Rendering It

A system runs an HTML sanitizer on **raw Markdown text**, then invokes a Markdown renderer to emit HTML into a raw HTML sink.

**Analysis:** The sanitizer never saw the final HTML elements/attributes, so it cannot guarantee output HTML safety. Order the pipeline as **Markdown render → HTML sanitizer → HTML sink**, or use a strictly configured renderer and audit all plugins.

### Scenario H — Sanitized HTML Mutated by a Linkify Plugin

Rich HTML input passes sanitization cleanly. Afterward, a plugin replaces URL text with raw `<a>` strings concatenated from input and injects into the DOM.

**Analysis:** Transformations **after sanitization** can introduce new out-of-policy markup. Ensure plugins use DOM-safe APIs or re-sanitize **final HTML** before the HTML sink; review the entire transform chain.

### Scenario I — Reverse Proxy Decodes Paths Differently from Backend

The gateway applies regex checks to raw `%25...`, while the application framework decodes paths across multiple stages and passes a different string to file selection.

**Analysis:** This is a **parser/canonicalization mismatch**, unfixable by HTML output escaping. Enforce a unified decoding contract, validate on the canonical resource representation, and apply filesystem authorization.

### Scenario J — React Renders Text Safely Yet Leaves Links Unvetted

A React component renders `{displayName}` safely as text while setting `href={userProvidedUrl}` without a URL allowlist.

**Analysis:** Text context and URL semantics are **two different sinks**. Safe text rendering does not prove navigation URLs are allowed. Enforce URL parsing/scheme policies rather than relying on React text escaping.

### Scenario K — HTML-Encoding Query Values Before DB Lookup

A search API receives `A&B`, turns it into `A&amp;B`, and binds it as a SQL parameter.

**Analysis:** SQL parameterization already separates values from SQL grammar; HTML encoding here **corrupts the search value**. Bind the original/canonical search term, then HTML-encode when rendering results.

### Scenario L — "HTML-Escaping" a CSS Value

An app accepts a client CSS declaration string, HTML-escapes angle brackets, and concatenates it into `style="..."`.

**Analysis:** CSS retains its own grammar, functions, and URL semantics. HTML encoding does not validate CSS values. Use enums or CSS style APIs with strictly controlled properties and values.

### Scenario M — CSV Export Using Only HTML Escaping

A text field starts with a character spreadsheets evaluate as a formula. The backend applies `&amp;` and `&lt;` before writing CSV, with no cell-type policy.

**Analysis:** HTML entities do not solve CSV grammar or **spreadsheet formula interpretation**. Use a CSV writer and a formula/text-cell policy tailored to target spreadsheet apps, reserving HTML encoding for HTML outputs.

### Scenario N — Normalizing Usernames After Authorization Checks

An API checks permissions on the raw username string before Unicode normalization, while the repository queries the normalized form to look up the account.

**Analysis:** The application **authorized one identity and acted on another**. Choose a canonicalization contract, handle collisions, and use the **exact same representation** for identity lookup, uniqueness, authorization, and persistence.

### Scenario O — Dropping All Escaping Because CSP Is Enabled

A team turns on CSP and assumes raw user text can go into `innerHTML` because inline scripts will be blocked.

**Analysis:** CSP is defense in depth; markup injection, browser misinterpretation of data, and CSP policy changes remain risks. Use safe sinks and contextual encoding/sanitizers even with CSP active.

### Scenario P — Calling an HTML Entity Decoder on JSON "for Consistency"

The backend returns JSON containing the literal text `"&lt;script&gt;"` entered by a user. After `JSON.parse`, the client calls an HTML entity decoder and assigns the value to `innerHTML`.

**Analysis:** The decoder turns a text representation into characters carrying HTML syntax; the raw HTML sink compounds the bug. For plain text, keep the value as-is and use `textContent`. Never apply HTML entity decoding unless the data contract explicitly defines the input as HTML-entity-encoded text.

## 33. Code Review Checklist for Encoding Order

### Data and Parser Identification

1. Have **input sources**, all parse/decode steps, and the **actual sink** been traced?
2. Are URL-encoded representations, JSON strings, HTML entities, Unicode normalization, and raw bytes clearly distinguished?
3. Is it clear **which component owns each decode**, avoiding extra decodes after the parser?
4. Does validation run on the **final value actually used** rather than a different raw representation?
5. Is Unicode normalization/case folding governed per **data type**, without arbitrary NFKC?
6. Are type/length/schema validation and authorization kept separate from output escaping?
7. Do you avoid HTML-encoding plain text **at DB save time** just to reuse across outputs?
8. If storing sanitized HTML/derived markup, do schema/metadata track format and policy version?

### HTML/DOM

9. Does plain text pass through template autoescaping or `textContent`/`createTextNode`?
10. Are quoted HTML attributes encoded properly without raw unquoted interpolation?
11. Do `href`/`src` enforce URL scheme/host/origin policies **beyond HTML escaping**?
12. Are inline event-handler attributes and dynamic script sources kept free of raw input?
13. Are `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or raw HTML APIs ever called with untrusted text?
14. Is HTML autoescaping bypassed anywhere via `safe`, `th:utext`, `v-html`, `dangerouslySetInnerHTML`, `{@html}`, or sanitizer bypass APIs?
15. When calling DOM `setAttribute`, are semantics of URL/JS/CSS attributes validated?
16. Is data passed through `dataset` or attributes re-validated whenever routed to a new sink?

### Nested Contexts

17. Is embedding JSON/JS inside HTML script elements avoided when a dedicated JSON API works?
18. If JSON must be embedded, does the serializer escape HTML parser delimiters like `<` and script-closing sequences?
19. Is arbitrary HTML-escaping/URL-escaping order avoided when URLs appear inside HTML attributes?
20. Are URL query values encoded as **components** via URL APIs, never encoding whole URLs as single components?
21. Is HTML escaping kept out of JavaScript/CSS/SQL/shell/LDAP contexts?
22. For CSS, are enums/properties/`CSS.escape` applied strictly to matching selector/value contexts?

### Rich HTML and Transformations

23. Does rich HTML pass through a **parser-based sanitizer** with explicit tag/attribute/URL policies?
24. When the source is Markdown, does sanitization run **after HTML rendering** or via a verified end pipeline?
25. Do any transforms **after sanitization** generate new HTML/URL markup unchecked?
26. Are malformed HTML, namespaces, entity forms, and the deployed sanitizer version tested?
27. Are CSP and Trusted Types treated as **defense in depth**, not substitutes for sanitizers/contextual encoding?

### Data, Errors, and Operations

28. Do JSON APIs use a JSON serializer and accurate MIME without HTML-encoding JSON fields?
29. Do SQL values use parameter binding, and SQL identifiers use allowlists/query builders?
30. Do process/shell invocations use structured `argv`/command policies without relying on HTML escaping?
31. Do CSV writers, spreadsheet formula policies, email headers, and logs apply their own sink defenses?
32. Do error/log outputs avoid exposing raw inputs/secrets and prevent CRLF/newline framing issues?
33. Are request size, Unicode byte/character lengths, and parser resource quotas enforced per contract?

### Testing

34. Do unit tests exercise `&`, `<`, `>`, quotes, apostrophes, slashes, backslashes, percent signs, and Unicode?
35. Are **double-encoding** tests catching literal entity rendering?
36. Are **double-decoding** and "decode after validation" tested against the real router/gateway topology?
37. Is URL query parsing tested with `&`/`=`/spaces alongside scheme/origin policies?
38. Is script-embedded JSON tested so the HTML parser never encounters an input-created closing delimiter?
39. Do browser integration tests assert the **final DOM and side effects**, not just HTML source strings?
40. Is rich HTML/Markdown retested after all transformations and whenever sanitizers/renderers are upgraded?
41. Is the same value tested across **HTML, JSON, CSV, and logs** to ensure no context mismatch?
42. Are object/tenant authorization and business state tested instead of concluding "it's encoded so it's safe"?
43. When upgrading parsers, proxies, or frameworks, do regression tests cover decoding order, charsets, and unsafe sinks?

## 34. Diagnosing and Fixing Encoding Order Bugs

When data displays incorrectly or input can turn into executable syntax, never patch by **adding blind escapes without checking context**. Build a transformation map:

```text
Raw input
   ↓  [transport parser? URL/JSON/form]
Application value
   ↓  [normalize? validate? authorize?]
Stored/processed value
   ↓  [render/serialize? template/URL/JSON]
Output source
   ↓  [browser HTML/URL/JS parser]
DOM/runtime sink
```

### Diagnostic Process

1. **Pick a harmless test value** such as `A&B <C> "D"`; observe its representation at each boundary without logging sensitive data.
2. Determine **how many times input is actually decoded** and which parser owns each decode.
3. Identify any normalization, sanitizer, or encoder altering **logical data** before storage or comparison.
4. Pinpoint the **final sink** (HTML text, attribute, JavaScript, URL, CSS, JSON, SQL, shell...).
5. Prefer **safe structured APIs**: text bindings, URL APIs, JSON serializers, parameterized queries, `argv`; avoid building source strings.
6. If nested contexts must be serialized, prove the **inner → outer order**, enforce per-parser policies, and test the final HTML/DOM.
7. Check for **double encoding** where both a service and framework encode; fix the representation boundary rather than blindly disabling autoescaping.
8. If any decoder runs **after validation/authorization**, redesign so checks and use operate on the same canonical value instead of blacklisting payloads.
9. For rich HTML, verify sanitization runs **after all final HTML-producing transforms** and cannot be bypassed.
10. Add regression tests along the **real path**, including DB storage, reverse proxy, template engine, browser, client-side rendering, and side effects.

### Distinguishing Display Bugs from Execution Bugs

| Observation | Likely Cause | Check First |
| --- | --- | --- |
| UI shows `&lt;b&gt;` instead of `<b>` | Double encoding or data was literally entity text | Data contract / DB value / template autoescape |
| UI creates unintended tags | Raw HTML insertion / faulty sanitization | DOM sink and HTML source |
| URL loses `&` or alters query meaning | Wrong URL encoding / HTML attribute order | `URLSearchParams` / DOM `href` after browser parse |
| JSON API returns `&amp;` instead of `&` | HTML encoding before JSON serializer | API data representation |
| Query fails to find names containing `&` | HTML encoding before SQL value binding | Value passed to parameter |
| WAF passes yet backend picks different path | Double decoding / parser mismatch | Gateway/proxy/framework path parsing |
| Rich HTML retains unsafe elements after sanitizer | Post-sanitizer transform or missing sanitizer policy | Final HTML/DOM and sanitizer config |
| CSP blocks a script yet markup changes | Unsafe HTML sink despite CSP | Contextual encoding/sanitizer and markup source |

### Fix the Root Cause, Not the Symptom

Never fix an **early-encoding bug** with a late decode, as that compromises identity and trust boundaries. Never fix **raw HTML injection** with a regex blacklisting a few tags. And never fix a **URL scheme failure** with HTML escaping. Every bug must be fixed at the **component responsible for its parser boundary**.

## 35. Summary

**Encoding order is the sequence of applying transformations with distinct purposes so a single value never shifts meaning as it crosses multiple parsers.** Encoding too early corrupts stored data or causes double encoding. Decoding after validation/authorization lets the application act on a different value than the one checked. Encoding for the wrong context lets input become HTML, JavaScript, CSS, URL, or other unintended syntax.

A reliable pipeline requires:

1. **Parsing/decoding intentionally per protocol**, without arbitrary extra decodes.
2. **Canonicalizing per data contract**, validating types/limits, and checking authorization on the representation actually used.
3. **Keeping plain data in logical form** across databases, services, and JSON APIs; never pre-HTML-encoding "just in case."
4. **Choosing the safe sink for the final context**: template autoescaping, DOM text APIs, URL APIs, JSON serializers, CSS property policies, parameterized SQL, or `argv`.
5. **For nested contexts**, analyzing each parser, applying **inner first, outer second** transforms when unavoidable, and preferring designs that eliminate executable string contexts.
6. **When content must retain markup**, using an HTML parser/sanitizer and never breaking its guarantees with unchecked post-processing transforms.
7. **Testing real DOM and side effects**, not just comparing an encoded source snippet; keeping regression tests whenever upgrading frameworks, proxies, or parsers.

**Remember:** *Encoding is not a permanent "cleaned" state attached to a string.* It is a **context-specific representation matching a parser at a particular boundary**. Data may pass through HTML, JSON, URLs, or the DOM multiple times; at every context shift, re-verify **who parses the data, in which language, and whether the value remains strictly in its role as data**.
