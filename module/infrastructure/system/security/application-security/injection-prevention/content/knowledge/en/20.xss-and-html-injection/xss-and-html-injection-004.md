# HTML context encoding: context-appropriate output encoding to prevent XSS and HTML injection

## 1. What is HTML context encoding?

**HTML context encoding** is the representation of untrusted data using safe characters/sequences for a **specific position within an HTML document**, preventing the browser from interpreting that data as unintended tags, attributes, or active syntax.

For example, an application wants to display the exact string `<b>Test</b>` entered by a user. If inserted directly into HTML text, the browser may create a `<b>` tag. If encoded for the HTML text context, the output contains `&lt;b&gt;Test&lt;/b&gt;` and the browser renders the original character string as text, **without creating a new tag**.

In the **XSS and HTML injection** chapter of the **Injection Prevention** module, HTML context encoding is an essential defensive principle. XSS (*Cross-Site Scripting*) occurs when untrusted data enters a context that the browser can interpret as active code/syntax; HTML injection can alter document structure, UI, and behavior, not necessarily executing JavaScript in every case.

Alongside SQL/NoSQL, OS command, LDAP, XPath, template, and prompt injection, the common problem is **preventing data from being interpreted as instructions**. Yet systems use different grammars: SQL parameterization, LDAP filter escaping, and HTML text encoding **cannot substitute for one another**.

### What should you be able to do after this lesson?

1. Identify the exact *output context* before choosing an encoding method.
2. Distinguish HTML text, quoted attributes, URL attributes, JavaScript, CSS, and HTML regions where arbitrary data should not be inserted.
3. Use template autoescaping, DOM `textContent`, and appropriate APIs instead of concatenating raw HTML.
4. Understand why HTML escaping **does not automatically guarantee safety** for `href`, inline event handlers, `script`, `style`, or user-authored HTML.
5. Distinguish output encoding, input validation, URL allowlists, and HTML sanitization.
6. Write tests confirming data is displayed without creating unintended DOM nodes or behavior.

## 2. The deciding point is where the data goes

There is no single universal `escape(input)` operation that works properly everywhere in HTML. A string that displays normally in HTML text can be dangerous if inserted into an **event attribute**, URL, or JavaScript source.

```mermaid
flowchart TD
    A["Input from client / DB / external API"] --> B["Identify output context"]
    B --> C{"HTML sink"}
    C -->|"HTML text"| D["HTML text encoding / textContent"]
    C -->|"Quoted attribute"| E["HTML attribute encoding + fixed attr name"]
    C -->|"href / src URL"| F["Validate scheme/host/path + encode for URL and HTML"]
    C -->|"JavaScript / CSS / event handler"| G["Change design: use data APIs, avoid raw source"]
    C -->|"Permitted rich HTML"| H["Verified HTML sanitizer + policy"]
    D --> I["Browser parses/renders"]
    E --> I
    F --> I
    G --> I
    H --> I
```

| Where input is used | Illustrative example | Priority defense |
| --- | --- | --- |
| **HTML text node** | `<p>VALUE</p>` | HTML text encoding; DOM `textContent` |
| **Quoted attribute** | `<input value="VALUE">` | Keep attribute name fixed; autoescape/HTML attribute encoding; always quote |
| **Unquoted attribute** | `<input value=VALUE>` | **Do not use this style** with untrusted input; switch to quoted attribute |
| **URL attribute** | `<a href="VALUE">` | Allow scheme/host/path per policy, URL component encoding, then HTML attribute encoding |
| **Inline event handler** | `<button onclick="VALUE">` | **Do not put data into code**; use `addEventListener` |
| **Script block** | `<script>const x = VALUE</script>` | Avoid inserting into JS source; pass data via safely serialized JSON or DOM data |
| **CSS/style** | `<div style="VALUE">` | Allow property/value per policy; use CSSOM or predefined classes |
| **Tag/attribute name** | `<VALUE>`, `<div VALUE="x">` | Do not take raw identifiers from client; select from enum/registry |
| **HTML comment** | `<!-- VALUE -->` | Do not place untrusted text into comments; delimiters can alter structure |
| **Rich HTML** | Article content allowing tags | Dedicated sanitizer with tag/attribute/URL allowlists and resource limits |

Note: many *template engines* escape HTML text and quoted attributes by default, yet protection depends on the engine, configuration, final sink, and whether bypasses like `safe` are enabled. Do not assume a library can automatically detect and protect **all nested contexts**.

## 3. Encoding in the HTML text context

### 3.1. Special characters

When building HTML source with a **text node**, notable characters include:

| Original data | Common HTML entity form | Meaning |
| --- | --- | --- |
| `&` | `&amp;` | Starts a character reference in HTML |
| `<` | `&lt;` | Can start markup/tag |
| `>` | `&gt;` | Closes markup structure; commonly encoded with `<` |
| `"` | `&quot;` | Important in double-quoted attributes |
| `'` | `&#x27;` or `&#39;` | Important in single-quoted attributes |

In **plain HTML text**, encoding `&` and `<` is central to stopping the parser from creating markup; many reliable encoders also encode `>` and quotes for a consistent policy. Do not extrapolate an algorithm for other sinks from this table alone.

Example data:

```text
User-entered data:
Tom & Jerry <b>QA</b>

Result safely inserted into HTML text:
<p>Tom &amp; Jerry &lt;b&gt;QA&lt;/b&gt;</p>

Browser displays:
Tom & Jerry <b>QA</b>

The <b> part is just text, not an HTML element.
```

**When to encode:** when passing data to a **specific output sink**. Normally store the original value (or business-defined normalized form) in the database; do not pre-store HTML entities because the data may also be needed in JSON, plain-text email, SQL, LDAP, or other contexts.

### 3.2. JavaScript example illustrating HTML text escaping

In applications with a template engine, **prefer the engine's autoescape**. The function below only illustrates the mechanism on a text string when forced to generate an HTML text snippet; it is not an HTML sanitizer and not a universal encoder:

```js
function escapeHtmlText(value) {
  const entities = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#x27;",
  };

  return String(value).replace(/[&<>"']/g, (ch) => entities[ch]);
}

const raw = 'Tom & Jerry <b>QA</b>';
const html = "<p>" + escapeHtmlText(raw) + "</p>";
// <p>Tom &amp; Jerry &lt;b&gt;QA&lt;/b&gt;</p>
```

**Limitations:** this function is intended for the **text portion of HTML**. Do not use it to protect JavaScript, CSS, raw URLs, tag names, attribute names, event handlers, or rich HTML. `String(value)` in the example is for demonstration; real APIs should validate the `string` type before rendering rather than coercing arbitrary objects to text.

Do not replace `escapeHtmlText` with `encodeURIComponent`; URL percent-encoding does not handle the HTML parser's grammar. Also do not use `JSON.stringify` as an HTML encoder.

## 4. Quoted HTML attribute context

When data resides inside an attribute:

```html
<input type="text" value="USER_NAME">
```

The application must keep the **attribute name** and quote characters owned by code, while the **value** is encoded for attribute context. In double-quoted attributes, `"` must be escaped so it does not close the attribute; `&` must also be escaped to prevent unintended HTML entities. A common HTML encoder encodes `<`, `>`, `"`, and `'` when outputting untrusted strings.

Example:

```text
Input value:
Alice "QA" & Bob

HTML source with encoded value:
<input type="text" value="Alice &quot;QA&quot; &amp; Bob">

Attribute value read by the DOM:
Alice "QA" & Bob
```

This is a crucial distinction: **the HTML source is encoded** so the parser does not misread syntax boundaries; after parsing, the value in the DOM returns to the original text the application intended.

### Why avoid unquoted attributes?

```html
<!-- UNSAFE if value is user-controlled -->
<input value=UNTRUSTED>

<!-- Better-structured approach -->
<input value="ENCODED_VALUE">
```

In unquoted attributes, whitespace and characters such as `=`, `>`, `'`, `"`, or backticks can affect how the parser tokenizes. Do not try to invent a function that “escapes enough for all unquoted attributes.” **Switch to quoted attributes** and let the template engine handle the value position properly.

### Attribute names and values have different policies

A completely HTML-valid string can still be dangerous if the caller can choose the **attribute name**:

```text
Unsafe:
  client sends attributeName = "onclick"
  server concatenates <div attributeName="...">

Safer:
  server specifies fixed attribute "title" or "aria-label"
  client only sends validated text value
```

Do not accept raw `tagName`, `attributeName`, `eventName`, `data-*` keys, or syntax helpers and treat them as text to escape. For dynamic tags/attributes, pick from a **server-defined** set of identifiers and verify business permissions.

## 5. URL attributes: HTML escaping does not check URLs

Suppose a template is structured properly:

```html
<a href="USER_SUPPLIED_URL">View details</a>
```

Even when the value is **HTML attribute-encoded**, the browser still interprets the result as a **URL**. A string starting with a disallowed scheme may not break out of the attribute yet still violate the security policy. Escaping `"` and `&` alone does not govern scheme, host, or access permissions.

### 5.1. Choose an application-controlled URL structure

If the path is constructed from a business ID, there is no need to accept raw URLs:

```ts
function orderDetailPath(rawId: unknown): string {
  if (typeof rawId !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(rawId)) {
    throw new Error("INVALID_ORDER_ID");
  }

  // Contains no URL scheme, host, slashes, or dots from client.
  return "/orders/" + encodeURIComponent(rawId);
}
```

Then pass `orderDetailPath(id)` into a **quoted `href` attribute** using template autoescape or a DOM API. Backend authorization checking permission to view that order ID remains mandatory; a syntactically valid URL does not automatically imply authorization.

### 5.2. When accepting a full URL is unavoidable

Parse the URL with a standard API, then apply a **scheme + host + credentials + redirect** policy. For example, if business rules only accept HTTPS links to a specific host:

```ts
function validatedHelpUrl(raw: unknown): string {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("INVALID_URL");
  }

  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      url.hostname !== "help.example.org" ||
      url.username !== "" ||
      url.password !== "" ||
      url.port !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}
```

Policy notes:

- `new URL(raw)` can throw if the string is invalid; call it in the validation layer and map to an appropriate input error.
- Check `url.hostname` strictly; do not use vague `endsWith("example.org")` or trust lookalike text near the hostname.
- When policy requires same-origin, compare **`url.origin`** against the configured origin and verify actual redirects if server-side fetching occurs.
- Shortened URLs, redirects/open redirects, or compromised valid domains still carry risks outside XSS; consider click/fetch behavior and threat model.
- **After** URL validation, if the URL is placed in HTML source, HTML attribute encoding is still required. URL validation **does not replace** HTML encoding.
- `encodeURIComponent` is only for URL **components** such as path segments/query parameters, not as a way to “sanitize” a complete URL.
- For values that do not need arbitrary links, the safest approach remains building links from validated routes/IDs.

Attributes `src`, `srcset`, `formaction`, and other URL-bearing attributes have distinct parsers/semantics. Do not assume all share the same policy as `href`; restrict attribute lists and resource types to actual requirements.

## 6. JavaScript context: avoid placing data into script source

### 6.1. HTML encoding is not JavaScript encoding

This is an anti-pattern:

```html
<!-- UNSAFE with user-supplied name -->
<script>
  const displayName = 'UNTRUSTED';
</script>
```

Browsers process `script` contents under special rules of both the HTML parser and JavaScript parser. **HTML entity encoding does not automatically turn data into a safe JavaScript string literal.** Moreover, a string containing the closing sequence `</script>` in HTML source can cause the parser to end the `script` element before the JavaScript engine even begins running, even if the developer thinks the string is inside JavaScript quotes.

Do not write:

```js
// UNSAFE: userName is concatenated into JavaScript source.
const source = "const displayName = '" + userName + "';";
```

Concatenating input into JavaScript, CSS, or script templates cannot be solved by an HTML escaping function used in text contexts.

### 6.2. Use DOM data instead of inline scripts

If JavaScript needs a display name, render the name as data in HTML text or a quoted/encoded `data-*` attribute, then read the value via DOM APIs:

```html
<div id="profile" data-display-name="HTML_ATTRIBUTE_ENCODED_VALUE"></div>
```

```js
const profile = document.getElementById("profile");
const name = profile.dataset.displayName;

const textNode = document.createElement("span");
textNode.textContent = name;
profile.appendChild(textNode);
```

Note: the `data-display-name` string **must not** be used directly as a URL, CSS, SQL, selector, or JS source in the next step. It was only protected for the **HTML attribute context** when the browser parsed it. Every new sink has its own contract.

### 6.3. JSON data island when structured data must be passed

For complex data, JSON can be placed in a dedicated data element and parsed in JavaScript. Crucially, you must **serialize JSON** and **protect the HTML script element boundary**; calling `JSON.stringify` alone does not guard against `</script>` in HTML source.

Conceptual server-side example (Node.js):

```js
// data is schema-validated and includes only permitted fields.
const jsonText = JSON.stringify(data)
  .replace(/</g, "\\u003c");

// Use jsonText only inside an application/json script element
// whose tag structure is built by the server; do not concatenate raw objects as JS code.
```

Markup built by a trusted template:

```html
<script id="page-data" type="application/json">PROCESSED_JSON_TEXT</script>
```

In the browser:

```js
const rawJson = document.getElementById("page-data").textContent;
const pageData = JSON.parse(rawJson);
```

`\u003c` in the **JSON output** is a Unicode escape representing the `<` character; in **JavaScript source code**, the replacement string must be written as `"\\u003c"` to produce the literal backslash in JSON. Consequently, the JSON value in HTML source contains no `<` character that could begin a closing tag. This is a **specific technique for JSON inside an HTML script data element**, not a universal JavaScript/HTML encoder. In practice, prefer a framework's proven serialize-into-HTML helper, and test with values containing `</script>`, `<`, `&`, Unicode characters, and multiline data.

**Do not take JSON output and pass it into `eval`, `new Function`, or `innerHTML`.** `JSON.parse` parses JSON data; `eval` interprets JavaScript code.

## 7. CSS context and HTML regions to avoid entirely

### 7.1. CSS is a separate language

Example:

```html
<!-- UNSAFE if rawStyle is user-controlled -->
<div style="RAW_STYLE">Content</div>
```

Even when quotes are HTML-encoded, the browser still parses **CSS grammar** inside the `style` attribute. If the caller only needs to pick a color, do not let them enter a CSS snippet; use an **enum** or controlled color list.

```js
const COLOR_BY_KIND = {
  info: "royalblue",
  warning: "darkorange",
  success: "seagreen",
};

function setBadgeKind(badge, rawKind) {
  if (!Object.hasOwn(COLOR_BY_KIND, rawKind)) {
    throw new Error("INVALID_KIND");
  }

  badge.style.color = COLOR_BY_KIND[rawKind];
}
```

This keeps control over the **CSS value** in code. If the product needs custom colors, validate the exact value type (e.g., strictly a matching hex color code), rather than accepting arbitrary CSS declarations or `url(...)` and placing them in styles.

### 7.2. Places where raw data should not be stuffed

- **Tag names or attribute names:** use elements/attributes selected from an allowlist; do not create markup with arbitrary names.
- **HTML comments:** comment-closing sequences can alter structure; do not use comments as a channel to store input.
- **`<style>`, `<script>`:** raw text regions with their own parsers; do not substitute HTML text encoding for CSS/JS rules.
- **Event attributes like `onclick`, `onload`:** the attribute value itself is code in certain contexts; HTML encoding does not turn code into data.
- **`iframe srcdoc`:** content is interpreted as another HTML document; a quoted/HTML-encoded value does not make that document safe.
- **SVG and MathML:** have distinct syntax, links, and attributes; do not assume every markup string is ordinary HTML text.

If only text needs to be shown, `textContent` or framework text bindings are far simpler and lower-risk than constructing HTML source.

## 8. Browser programming: prefer safe DOM APIs

### 8.1. `textContent` instead of `innerHTML`

```js
const rawName = userProfile.displayName;

// Unsafe if intending to display as text.
document.querySelector("#name").innerHTML = rawName;

// Safer for a text node.
document.querySelector("#name").textContent = rawName;
```

`textContent` creates text content; the browser does not parse `rawName` as HTML. This does not mean every property assignment is safe: `location.href`, `iframe.src`, `element.style`, and behavioral attributes still require validation matching each sink's semantics.

### 8.2. Create elements and properties with fixed names

```js
const label = document.createElement("label");
label.htmlFor = "display-name";
label.textContent = "Display name";

const input = document.createElement("input");
input.id = "display-name";
input.type = "text";
input.value = userProfile.displayName;

const container = document.getElementById("form");
container.append(label, input);
```

Here, tags and property names are fixed in code while values are data. The browser does not need to parse an HTML string containing a user-supplied name. You still must validate size/data types at boundaries and enforce permissions on the backend.

### 8.3. Events: use listeners, do not concatenate handler attributes

```js
const button = document.getElementById("open-profile");

// Do not take raw input to write "onclick=..." in HTML.
button.addEventListener("click", () => {
  // Path is chosen from validated route/ID.
  window.location.assign(orderDetailPath(verifiedOrderId));
});
```

`addEventListener` lets the application keep the callback as developer-written JavaScript, instead of turning an input string into handler code. However, the navigation destination must still stay within permitted scope; merely using a listener API **does not validate URLs**.

## 9. Template engines and framework autoescaping

### 9.1. Jinja2/Flask with fixed HTML templates

Flask example:

```python
from flask import Flask, render_template, request, abort

app = Flask(__name__)

@app.get("/profile")
def profile():
    name = request.args.get("name", "")
    if not (1 <= len(name) <= 80):
        abort(400)

    # Template source is a server-managed file.
    return render_template("profile.html", display_name=name)
```

Template `templates/profile.html`:

```jinja2
<h1>{{ display_name }}</h1>
<input type="text" value="{{ display_name }}">
```

When using `.html` templates in standard Flask configurations, autoescaping is enabled; `<`/`&` and quote characters in data are converted to HTML entities at output time. The browser receives text/attribute values, not input markup.

However, avoid:

```jinja2
{# UNSAFE if display_name is untrusted #}
<h1>{{ display_name | safe }}</h1>
```

The `safe` filter skips escaping for that value. Likewise, do not insert data into template source and call `render_template_string` on the concatenated source.

**Limitations:** template autoescape does not validate URL schemes in `href`, does not stop data from being used in `onclick` or raw JavaScript source, and does not grant permission to read another user's profile. Additional context-specific APIs/helpers may be necessary.

### 9.2. React JSX and Vue templates

In React, text expressions:

```tsx
function UserName({ name }: { name: string }) {
  return <span>{name}</span>;
}
```

Normally React renders `name` as text without parsing as HTML markup. Yet APIs like `dangerouslySetInnerHTML` are **raw HTML sinks** and must not be used with data lacking an appropriate sanitizer. Similarly, Vue `{{ name }}` escapes text content per framework rules, whereas `v-html` renders raw HTML and requires source control or sanitization.

Do not assume every library or rendering approach autoescapes identically. Mechanisms like `unsafeHTML`, raw slots, `safe` helpers, triple braces, runtime template compilation, and DOM injection can cross the data-vs-markup boundary.

## 10. When the product genuinely allows user-entered HTML

Sometimes business requirements call for rich-text content with tags like `<strong>`, `<em>`, lists, or links. In that case, **encoding every `<`** causes all tags to appear as text, failing the requirement.

There are two design directions:

1. **Store schema-validated rich-text data structures** (an editor's document model/AST) and render using allowed elements/attributes.
2. **Sanitize HTML** with an up-to-date dedicated library using tag/attribute/protocol allowlists and standards-compliant DOM parsing.

Illustrative browser example with a trusted sanitizer:

```js
// Example: DOMPurify installed and configured per application policy.
const cleanedHtml = DOMPurify.sanitize(userSuppliedHtml, {
  ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"],
});

richTextContainer.innerHTML = cleanedHtml;
```

**This does not replace policy review.** Ensure the sanitizer library is used in the right runtime and up-to-date version, URL protocols are controlled, no text/raw HTML is concatenated after sanitization, parser/sanitizer disagreements are avoided, and clean output is never passed into a **different semantic sink** like JavaScript or CSS.

If the application only needs to display comments as text, **do not use a sanitizer to allow HTML**; use text bindings/`textContent`. Sanitization has a different goal from output encoding: it permits a **small subset of markup** inside content.

### Distinguishing encoding and sanitization

| Problem | Appropriate tool |
| --- | --- |
| Display entered text literally | Output encoding or safe text API |
| Insert data into quoted attribute | Attribute encoding + fixed attribute name |
| Custom links | URL validation/allowlist + attribute encoding |
| Accept limited rich-text HTML | Dedicated HTML parser/sanitizer + policy |
| Run user-written HTML/JS/CSS | Do not treat escaping as a sandbox; requires separate permissions and isolation design |

## 11. Defense in depth: CSP, Trusted Types, and data controls

### 11.1. Content Security Policy (CSP)

**CSP** is a policy sent via HTTP header to restrict script/style sources and certain execution behaviors on the page. A well-designed CSP (e.g., using nonces/hashes for approved scripts, avoiding unnecessary `unsafe-inline`, setting `object-src 'none'` and `base-uri 'none'` as needed) can **mitigate the impact** of some XSS.

However, CSP **does not replace context-appropriate encoding**:

- HTML injection can still alter the UI or mislead users even when scripts are blocked.
- An overly broad CSP, containing `unsafe-inline` or untrusted script sources, may fail to reduce risk as intended.
- Some DOM sinks or features lie outside script policy scope.
- CSP must be tested on the actual target browsers and violation reports monitored.

### 11.2. Trusted Types

On supported browsers, **Trusted Types** paired with a CSP policy like `require-trusted-types-for 'script'` helps control certain dangerous DOM injection sinks by forcing data through application-designated transformation policies.

Trusted Types does not clean input on its own and **is not supported identically across all browsers**. Writing a policy that returns untrusted input unchanged defeats the mechanism's purpose. Treat it as a layer supporting safe-API enforcement, not a universal encoder.

### 11.3. Validation, authorization, and data lifecycle

- **Input validation:** bound type, length, character set when business requires, structure, and data provenance; do not treat it as replacing output encoding.
- **Output encoding:** apply right at the final sink; do not bake one HTML form into the database.
- **Authorization:** render only information the caller is authorized to view; proper encoding does not prevent leaking PII from another tenant's record.
- **Audit:** inspect where data from requests, databases, logs, Markdown, or LLM responses is concatenated into HTML/DOM.
- **Dependency security:** update frameworks/template engines/sanitizers; disable unnecessary raw output mechanisms.
- **Caching:** data already encoded for one context may be **unsuitable for another context**; avoid reusing “already safe” variables across multiple sinks.

## 12. HTML context encoding test matrix

Test in an isolated environment using non-sensitive test data. The objective is to prove the **DOM is constructed with the right structure** and input does not alter behavior, rather than merely comparing an escaped HTML string.

| Test case | Input/scenario | Expected outcome |
| --- | --- | --- |
| Simple HTML text | `Alice & Bob` | Renders `&` accurately; HTML source encodes `&amp;` when needed. |
| Fake tags in text | `<strong>QA</strong>` | Displays as text; creates no new `strong` node. |
| Unwanted HTML tag | `<img src=x>` | No `img` element created by data appears. |
| Quotes in attribute | `Alice "QA"` | Does not close `value="..."`; DOM value matches exact text. |
| Single quotes | `O'Reilly` | Safe in single-quoted attributes via attribute encoding or double-quoted template with autoescape. |
| Whitespace/equals | `hello world=x` | Creates no new attribute; no unquoted attributes used. |
| Literal HTML entity | `&lt;demo&gt;` | When rendered as text, displays exact input characters without unintended double decoding. |
| Disallowed URL scheme | A URL with a scheme outside policy | Rejected before assigning to `href`. |
| Lookalike host | Host visually resembling allowlisted domain | Exact parsed URL comparison, no substring matching. |
| Path ID | `orderId` containing slash or `..` | Rejected by validation policy; produces no unintended route. |
| Script closing marker | `</script>` string in data | Does not break out of script data island or create new DOM/script. |
| JS-looking string | `"; something(); //` as text | Not inserted into JavaScript source. |
| Arbitrary CSS | Raw `style` value in request | API rejects; only permitted property/value enums applied. |
| Event handler | Request asks for `onclick` attribute | Attribute names cannot be chosen; no inline handler created. |
| `iframe srcdoc` | Caller submits HTML document | Not passed raw; separate policy required if feature genuinely uses iframes. |
| Valid rich text | `<strong>OK</strong>` | If rich text is permitted, sanitizer keeps only allowed markup. |
| Rich text with forbidden attr | Tag carrying event attribute | Sanitizer strips disallowed attribute. |
| Second-order | Text saved in DB resembling markup | When read back, still encoded at HTML sink. |
| Raw output helper | Template with `safe`/`v-html`/`innerHTML` | Review/tests detect encoding bypasses. |
| Different contexts | Same input enters text, href, JS, and CSS | Each sink applies its own policy; HTML encoding not reused as universal fix. |
| Cross-tenant | Structurally valid record out of scope | Authorization denies before rendering. |
| Unicode/emoji | UTF-8 strings, combining marks, emoji | Displays properly; does not break HTML structure or cause encoding errors. |
| Long/large input | Text exceeding limits | Validation/quota enforced and no resource exhaustion. |
| CSP/Trusted Types | Tested on target browsers | Policy helps block unintended sinks without breaking valid functionality. |

### 12.1. Testing the DOM instead of only matching HTML source

In a browser test, you can assert:

```js
const rawName = "<strong>QA</strong>";
const container = document.createElement("div");
container.textContent = rawName;

console.assert(container.textContent === rawName);
console.assert(container.querySelector("strong") === null);
```

What matters is that **no node created by input appears in the DOM**. A unit test checking only for `&lt;` strings can miss cases where data enters an attribute, URL, or gets decoded/rendered a second time.

### 12.2. Integration and end-to-end

Besides encoder/safe DOM API unit tests, verify:

1. A request to the server with test text → HTML response → browser parse → DOM tree contains no unintended elements/attributes.
2. A text value stored in the database and retrieved → encoded on output, without assuming it was already safe when saved.
3. Templates and frameworks do not enable raw/safe helpers on untrusted fields.
4. Links with disallowed schemes/hosts are rejected **even when HTML attribute quoting is correct**.
5. Data in JSON script islands does not prematurely close tags; `JSON.parse` restores the exact original value.
6. Sanitizers handle URLs, SVG/MathML, attributes, and HTML parsers per the real policy.
7. CSP/Trusted Types reports show no broken legitimate features or known policy bypasses.

## 13. Common misconceptions

- **“Escaping `<` suffices for every context.”** Quoted attributes, URLs, JavaScript, and CSS have different grammars.
- **“HTML encoding blocks dangerous URLs.”** URLs are interpreted by the browser after parsing the attribute; scheme, host, and link purpose must be checked.
- **“`encodeURIComponent` is HTML encoding.”** It is for URL components, not the HTML parser.
- **“`JSON.stringify` can go straight into any script tag.”** When JSON sits inside an HTML script element, HTML boundaries such as closing `</script>` must also be protected.
- **“`innerHTML` and `textContent` are the same if input looks harmless.”** `innerHTML` parses markup; `textContent` handles text.
- **“Once encoded, data is safe everywhere.”** Encoding is context-specific, and later processing/decoding can change the context.
- **“Autoescape makes every attribute safe.”** Event handlers, URL schemes, and script/style still require different design/validation.
- **“HTML sanitizers should be used for all text.”** Plain text is better served by output encoding or safe DOM APIs; sanitizers are for permitted HTML.
- **“Allowing raw HTML but stripping `<script>` strings suffices.”** Parser-based allowlist sanitizers and URL/attribute policies are required; string blacklists miss many paths.
- **“CSP replaces output encoding.”** CSP is only defense in depth and has policy/browser limitations.
- **“Having Trusted Types means input cleans itself.”** Trusted Types needs safe transformation policies; it does not sanitize on its own.
- **“Without JavaScript, HTML injection isn't a worry.”** Spoofed markup, fake links, fake forms, or UI distortion can still cause harm.
- **“XSS only happens on HTTP input.”** Content from DBs, queues, logs, files, other APIs, or LLMs remains untrusted when output.
- **“Regex banning tags suffices.”** Browser parsers have complex rules; sink-specific encoding/sanitization is safer.

## 14. Code review checklist: HTML context encoding

1. For every place inserting data into HTML, is it clearly identified as text, quoted attribute, URL, JavaScript, CSS, raw HTML, or DOM sink?
2. For HTML text, is template autoescape or `textContent` used instead of concatenating raw strings into `innerHTML`?
3. Are attributes holding data quoted and encoded; are attribute/tag names fixed or allowlisted?
4. Are inline event handlers, `srcdoc`, client-chosen tag/attribute names, and raw script/style avoided with untrusted input?
5. For `href`/`src`/`formaction`, are URL schemes/hosts/paths validated and HTML attributes encoded after constructing the URL?
6. Do you avoid substituting `encodeURIComponent`, `JSON.stringify`, SQL escaping, or Unicode normalization for HTML context encoding?
7. When passing data to JavaScript, are DOM data or HTML-script-context-safe JSON serialization used instead of concatenating JS source?
8. Are DOM APIs like `textContent`, `createTextNode`, `createElement`, and appropriate property setters used instead of manually building markup?
9. Is template engine autoescaping enabled properly; have bypasses like `safe`, `raw`, `v-html`, `dangerouslySetInnerHTML`, and double rendering been checked?
10. When rich HTML is permitted, does the sanitizer use a dedicated parser/allowlist, stay version-updated, and check protocols/attributes/namespaces?
11. Are CSP and Trusted Types properly configured, browser-tested, and not treated as replacements for output encoding?
12. Is data from databases, caches, files, partner APIs, logs, or LLMs treated as untrusted at output sinks?
13. Are user/tenant data read permissions verified before rendering?
14. Do tests confirm DOM tree, attribute/URL semantics, and second-order data, not only HTTP status or output strings?
15. Are input/output size limits, error logging policies, and protections preventing HTML/diagnostics from leaking secrets or private content in place?

**Core principle:** **encoding must match the context in which the browser will parse the data**. HTML text should be inserted with text bindings/`textContent`; attributes must be quoted and encoded; URLs must be validated by scheme/host; JavaScript/CSS should avoid interpolating data as source; and rich HTML requires a dedicated sanitizer. Combine authorization, template autoescape, safe DOM APIs, CSP/Trusted Types, and real-DOM testing to prevent XSS and HTML injection across multiple layers.
