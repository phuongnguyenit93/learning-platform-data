# Context-Aware Output Encoding: Keeping Untrusted Data in Its Proper Role When Rendered

## Learning Objectives

After completing this lesson, learners can:

1. Explain why **output encoding** must depend on the **output context**, and why a single generic escape function cannot be used for HTML, attributes, URLs, JavaScript, and CSS.
2. Distinguish **data** from **syntax** of the target interpreter (*sink*), thereby identifying where data can cross a trust boundary and become dangerous markup, commands, or URLs.
3. Choose the appropriate handling when data is placed inside an **HTML text node, quoted attribute, URL component, JavaScript string, JSON embedded in HTML, CSS value, DOM API**, and template engines.
4. Know when **allowlisting/validation** or **HTML sanitization** is required instead of character escaping alone; recognize sinks that arbitrary data should not enter.
5. Apply the auto-escaping mechanisms of React, Vue, Angular, Django/Jinja2, Thymeleaf, and Handlebars without accidentally disabling protection.
6. Understand common pitfalls: **encoding at the wrong layer or in the wrong order, double encoding, decoding after validation, nested contexts, client-side DOM injection, dangerous URL schemes**, and content stored in a database.
7. Combine output encoding with **CSP, Trusted Types, authorization, input validation, parameterization, and resource controls**, without confusing the role of each control.
8. Design unit/integration/E2E tests to prove that data is displayed accurately and **does not become executable HTML/JavaScript**.

This lesson belongs to the **Output encoding** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; it also focuses on parameterization, output encoding, testing, and context-aware defense. The direct focus of this lesson is **Context-Aware Output Encoding**: choosing a safe data representation **at the exact place where data is emitted**, depending on which parser or runtime will process it.

## 1. Why Must Encoding Depend on Output Context?

A string such as:

~~~text
<b>Xin chào</b>
~~~

may be **plain text the user wants displayed literally**, or **HTML markup** instructing the browser to create a `<b>` element. With the exact same byte sequence, the effect differs purely because of **the context in which the parser sees it**.

For example, an admin page displays a customer name:

~~~javascript
const name = '<b>Khách hàng A</b>';

// Safe: treats name as text data.
document.querySelector("#customer-name").textContent = name;

// Unsafe when name is untrusted or unsanitized.
document.querySelector("#customer-name").innerHTML = name;
~~~

The first case creates a **text node**, while the second asks the **HTML parser** to interpret the data as markup. The difference does not lie in the variable name, database, or API source; it lies in the **sink**.

**Output encoding** is the representation of characters that carry syntactic meaning at the destination in a form that is **safe for a specific context** so that data remains data. For example, in HTML text, `<` is represented as `&lt;` in the HTML source, and the browser still displays `<` to the reader.

There is no single `sanitizeEverything(value)` function that protects every context.

## 2. Source → Transform → Sink Diagram

~~~mermaid
flowchart TD
    A["Form, URL, API, webhook, database, queue"] --> B["Untrusted value"]
    B --> C["Type/business validation"]
    C --> D["Business logic + authorization"]
    D --> E{"Output sink / target parser?"}
    E -->|HTML text| F["HTML text escaping / textContent"]
    E -->|HTML attribute| G["Quoted attribute + attribute encoder"]
    E -->|URL| H["URL construction + allowlisted scheme"]
    E -->|JavaScript| I["Avoid inline JS; serialize safely"]
    E -->|CSS| J["Typed CSS property / allowlist"]
    E -->|Rich HTML| K["Policy-based HTML sanitizer"]
    F --> L["Browser or downstream consumer"]
    G --> L
    H --> L
    I --> L
    J --> L
    K --> L
~~~

**Untrusted sources** can include:

- User input submitted in the current request.
- Product/file names, comments, bios, and ticket contents stored in the database.
- Metadata from payment systems, CRM, partners, or third-party APIs.
- CSV/JSON/import files, markdown, chatbot/AI-generated text.
- Resource names or error messages from internal services, if an external user could ever influence their content.

A value **does not become trusted markup** merely because it has passed through storage, a queue, an internal API, or a JSON serializer. When emitted into HTML/DOM, the output context creates a **new trust boundary**.

## 3. Context-Based Defense Selection Matrix

| Context (sink) | Example | Preferred Defense | Avoid |
|---|---|---|---|
| HTML text | `<p>DATA</p>` | Autoescape HTML text or `textContent` | Concatenating DATA into `innerHTML` |
| HTML quoted attribute | `title="DATA"` | Attribute encoding, context-aware template autoescape | Concatenating raw into attribute string |
| Unquoted attribute | `title=DATA` | **Do not place untrusted data here**; add quotes | Relying on an HTML text encoder |
| HTML `href`/`src` | `href="URL"` | URL scheme/target validation + attribute-safe serialization | Only HTML-escaping a dangerous URL |
| URL query parameter | `?q=DATA` | `URLSearchParams` or URL component encoding | Raw query concatenation |
| URL path segment | `/items/DATA` | Component/path-segment encoding + route constraints | Allowing DATA to carry separators/path traversal |
| JavaScript inline string | `<script>...DATA...</script>` | Avoid inline; pass data via JSON/DOM, appropriate JS serializer | HTML escaping instead of JS encoding |
| JSON in HTML `<script>` | `<script type="application/json">JSON</script>` | JSON serialization **and** HTML raw-text closing protection | `JSON.stringify` inserted directly |
| CSS property value | `style.color = DATA` | Typed property, allowlist/validation | Putting raw CSS text into `style` |
| Dynamic HTML fragment | Rich comment/editor | Policy-based HTML sanitizer + safe sink | Using HTML encoding and expecting markup to remain |
| DOM text node | `element.textContent` | Text sink, no manual HTML encoding needed | Pre-encoding then assigning to textContent |
| SQL/OS/LDAP/XPath | Resolver/worker | Bind/argument separation/context-specific parser API | HTML escaping to stop other injections |

**Decision rule:** before choosing an encoder, ask **which parser reads the value last**. If a value passes through multiple nested parsers, **each boundary must be analyzed separately**, and preferably the design should be changed to avoid embedding data into multiple syntactic languages.

## 4. How Output Encoding Differs from Validation, Sanitization, and Parameterization

| Measure | Question Addressed | Example |
|---|---|---|
| **Input validation** | Does the value match the expected type, length, domain, and business rules? | `pageSize` 1–100; status is an enum |
| **Output encoding** | Is the value rendered as data rather than sink syntax? | `<` in HTML text becomes `&lt;` |
| **HTML sanitization** | If the user is allowed to submit **some HTML**, what is permitted to remain? | Keep `<strong>`, strip scripts/event handlers |
| **Parameterization/binding** | Separates data from query/command syntax? | SQL placeholders, XPath variables |
| **Authorization** | Does the user have permission to view/edit the resource or field? | Do not return admin notes to regular users |
| **CSP/Trusted Types** | Reduces execution capability when a bug occurs in a DOM/HTML sink | Block inline scripts, constrain HTML sinks |

You cannot conclude that "valid input needs no encoding." A valid name may contain quotes, `<`, `&`, or Vietnamese diacritics that the user wants preserved; it **still requires safe output handling**.

Similarly, **HTML encoding is not HTML sanitization**: if the requirement allows controlled bold/italic/links, encoding everything turns markup into plain text. If you drop encoding and accept raw HTML, XSS risk returns. You need a **sanitizer** with a concrete policy and then a proper sink.

## 5. HTML Text Context: Where HTML Escaping Works

Suppose the server renders:

~~~html
<p>Xin chào, USER_NAME</p>
~~~

`USER_NAME` sits inside an **HTML text node**, not a tag, attribute, or script. If you must construct an HTML string manually, you must encode at least the characters with markup meaning.

| Data Character | Common Form in HTML Source |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `"` | `&quot;` (depends on encoder/context) |
| `'` | `&#39;` (depends on encoder/context) |

Example:

~~~text
Input:
  <b>Lan & Minh</b>

HTML source after escaping:
  &lt;b&gt;Lan &amp; Minh&lt;/b&gt;

Text seen by user:
  <b>Lan & Minh</b>
~~~

**Note:** inside an HTML text node, `<` and `&` are especially critical. A general encoder typically also escapes `>` and quotes for consistent defense, but you should not assume an HTML-text encoder is suitable for **JavaScript strings, CSS, or URLs**.

### Illustrative Encoder Example

~~~javascript
function escapeHtmlText(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Expected text");
  }
  return raw
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

const value = '<img src="x"> & friends';
console.log(escapeHtmlText(value));
// &lt;img src=&quot;x&quot;&gt; &amp; friends
~~~

This function is only for situations where you are **building HTML source from a string** known to be an HTML text context. In real applications, prefer **template autoescaping** or **DOM text APIs** so you do not have to write and maintain your own encoder.

## 6. HTML DOM Text Sink: `textContent` and `createTextNode`

When manipulating the DOM directly, avoid building HTML strings:

~~~javascript
function showCustomerName(element, name) {
  if (typeof name !== "string") {
    throw new TypeError("Expected name");
  }
  element.textContent = name;
}

const name = '<img src=x onerror=alert(1)>';
showCustomerName(
  document.querySelector("#customer-name"),
  name
);
~~~

Result: the browser creates a **text node**, not an `img` element from the string. This is a **non-executing** input test illustration showing the difference between text and HTML.

A similar alternative:

~~~javascript
const label = document.createElement("span");
label.appendChild(document.createTextNode(userProvidedText));
container.appendChild(label);
~~~

**Do not HTML-encode before assigning `textContent`:**

~~~javascript
// Visually wrong: literal "&lt;" will be displayed.
element.textContent = escapeHtmlText("<b>Lan</b>");
~~~

`textContent` already guarantees the data is placed into a text context via the DOM API without an HTML source parsing step. Manual encoding at this layer easily causes **double encoding / display corruption**.

## 7. HTML Quoted Attributes Require Attribute Encoding and Properly Typed Attributes

Example:

~~~html
<input type="text" value="USER_NAME">
<span title="DESCRIPTION">...</span>
~~~

The value sits inside a **double-quoted attribute**. If building HTML source via string concatenation, you must protect the quote character that could terminate the attribute, along with HTML special characters.

~~~javascript
// Using the illustrative escapeHtmlText function: it also escapes quotes.
const html =
  '<span title="' +
  escapeHtmlText(description) +
  '">Chi tiết</span>';
~~~

This example is safe with respect to the **quoted attribute boundary** when the `title` attribute is fixed in code and the encoder handles all required characters. However:

- You cannot take an arbitrary `attributeName` from the user to place inside `<span ...>`.
- You cannot use this same approach for **event handler** attributes like `onclick`, because the attribute value will be processed by the **JS interpreter**.
- For `href`, `src`, `formaction`, and other URL-bearing attributes, **attribute encoding is not enough**; you must enforce URL semantics.
- For `style`, the value enters the **CSS grammar**, which must be handled via CSS/property policy.

### DOM API for Ordinary Attributes

~~~javascript
const input = document.createElement("input");
input.type = "text";
input.value = userProvidedName;

const span = document.createElement("span");
span.title = userProvidedDescription;
span.textContent = "Chi tiết";
~~~

Setting strings on **textual/non-executable** attributes using DOM APIs is usually safer than concatenating HTML source. However, calling `setAttribute("onclick", raw)` or `element.href = raw` **does not guarantee safety**: each attribute still has its own semantics.

## 8. Unquoted Attributes: Avoid This Design Instead of Hunting for a Universal Encoder

Avoid:

~~~html
<div data-label=USER_VALUE></div>
~~~

In an unquoted attribute context, many characters such as whitespace, `=`, `>`, quotes, and backtick carry meaning in the HTML tokenizer. An encoder that only escapes `<` and `&` for HTML text is **insufficient** to protect unquoted attributes.

**The design should wrap attributes in quotes and use an attribute-safe encoder**, or use DOM APIs:

~~~html
<div data-label="ENCODED_VALUE"></div>
~~~

If your project uses an autoescaping template engine, ensure templates **emit quoted attributes**. Never turn a trusted HTML string value into a raw attribute fragment simply because it was escaped at an earlier layer.

## 9. Attribute Names and Dynamic Template Structure: Use Allowlists

Output encoding protects a **value** inside a known attribute, not user control over **attribute names, tag names, or HTML fragments**:

~~~javascript
// WRONG: rawAttributeName participates in HTML syntax.
const html =
  "<div " + rawAttributeName + '="' +
  escapeHtmlText(rawValue) + '"></div>';
~~~

If the UI needs a selectable variant, pick from an exact allowlist:

~~~javascript
const ATTRIBUTE_NAMES = Object.freeze({
  tooltip: "title",
  label: "aria-label"
});

function assignApprovedAttribute(element, kind, value) {
  if (!Object.prototype.hasOwnProperty.call(
    ATTRIBUTE_NAMES, kind
  )) {
    throw new TypeError("Unsupported attribute");
  }
  if (typeof value !== "string") {
    throw new TypeError("Expected text");
  }
  element.setAttribute(ATTRIBUTE_NAMES[kind], value);
}
~~~

Here attribute names are **chosen by code** and exclude handler, CSS, or URL sinks. Do not expand the allowlist with names like `onload`, `onclick`, or `style` without analyzing the corresponding parser. For class names, allow the client to pick from defined **enum class tokens** rather than concatenating an arbitrary raw class string.

## 10. URL Query Parameter Encoding Differs from HTML Attribute Encoding

Suppose the application lets users search for a phrase containing `&`, `?`, `#`:

~~~javascript
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", 'a&b?c#d');

console.log(url.pathname); // /search
console.log(url.search);   // ?q=a%26b%3Fc%23d
~~~

`URLSearchParams` handles the **URL query component** according to its semantics; it does not encode an HTML attribute so you can paste a raw URL into an HTML string. If creating a link in the DOM:

~~~javascript
const link = document.createElement("a");
link.textContent = "Xem kết quả";
link.href = url.href;
~~~

If the server must render:

~~~html
<a href="URL_HERE">Xem kết quả</a>
~~~

the URL is constructed from a **trusted origin/path + encoded query components**, and then **safely serialized into the quoted HTML attribute** by the template/attribute encoder. Do not encode the entire URL string with `encodeURIComponent`, because it will turn `:`, `/`, and `?` into escapes and alter the link structure.

### Do Not Concatenate Raw Queries

~~~javascript
// WRONG: a query with special characters can change the URL structure.
const unsafeUrl = "/search?q=" + rawSearchText;

// Better:
const safeUrl = new URL("/search", "https://app.example.test");
safeUrl.searchParams.set("q", rawSearchText);
~~~

**URL encoding** ensures a value does not unintentionally alter the structure of a URL component. It **does not by itself determine** whether the final URL has a safe scheme/host.

## 11. URL Path Segments: Encoding Does Not Replace Path Validation

An application might construct a link:

~~~text
/files/{fileId}/download
~~~

If `fileId` is a **URL path segment**:

~~~javascript
function fileDownloadPath(rawFileId) {
  if (typeof rawFileId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(rawFileId)) {
    throw new TypeError("Invalid file ID");
  }

  return "/files/" +
    encodeURIComponent(rawFileId) +
    "/download";
}
~~~

Here:

- The allowlist enforces the **identifier schema and structure**, rejecting path separators or special path segments.
- `encodeURIComponent` protects embedding a value into a **path segment**.
- Server-side resource authorization must still verify owner/tenant and download permission; a valid file ID format **is not authorization**.

Do not just take `encodeURIComponent(raw)` and assume every string is safe. Different URL/route components may handle dots, encoded characters, and percent-decoding differently. For instance, `encodeURIComponent("..")` still produces `".."`; URL normalization or routers may have traversal semantics. Therefore, use **opaque IDs with a narrow grammar**, and a **single-decode, right-layer** policy.

### Distinguishing URL Encoding from Path Validation

`/files/tenant-A/../../secret` can cause path traversal if the backend uses the URI path directly to open filesystem paths. URL component encoding only protects URL syntax; the backend should **not use raw URL paths as filesystem paths**, and should instead look up a storage key from an authorized ID.

## 12. URL Scheme and Destination: `href` Has Its Own Semantics

Suppose a user enters a contact website. HTML escaping for:

~~~html
<a href="USER_URL">Website</a>
~~~

does not guarantee the URL is safe. `javascript:...` does not need to **break out of the attribute quote** to be interpreted by the browser as a dangerous navigation behavior. `data:`, `blob:`, `file:`, and other schemes require explicit policy and must not be permitted by default.

### Example URL Check for External Links

~~~javascript
function requireExternalHttpsUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 ||
      raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported URL scheme");
  }
  if (url.username || url.password) {
    throw new TypeError("Credentials are not allowed");
  }
  return url.href;
}

const link = document.createElement("a");
link.textContent = "Website";
link.href = requireExternalHttpsUrl(
  "https://docs.example.test/start"
);
~~~

This example allows **any HTTPS host**, suitable for a controlled external link use case. If the product only permits links to specific domains, add an **exact hostname allowlist** based on the `URL` object rather than string comparisons like `startsWith("https://trusted")`; lookalike hostnames can fool prefix checks.

**Security note:** if the URL is used for a **backend fetch** instead of rendering a link, HTTPS-only is not sufficient to prevent **SSRF**. You must validate host/IP, DNS rebinding, redirects, network egress, and URL parser behavior according to your threat model.

### `target="_blank"` and `rel`

If an external link opens in a new tab, use:

~~~javascript
link.target = "_blank";
link.rel = "noopener noreferrer";
~~~

This mitigates certain tab/opener and privacy risks, **not** URL scheme validation. Do not conflate URL validation with HTML string escaping and assume one step suffices.

## 13. `href`, `src`, `formaction`, and `srcset` Are Not Like Text Attributes

Certain HTML attributes carry **URL syntax or lists of URLs**, not plain text data:

| Attribute | Related Parser/Semantics | Rule |
|---|---|---|
| `href` | Navigation URL | Scheme/destination policy, safe attribute serialization |
| `src` | Resource URL | Only load media/scripts per source policy |
| `formaction` | Form submission destination | Do not let users freely choose submission endpoints |
| `srcset` | Multiple URL candidates and descriptors | Do not apply single-URL encoding to the whole `srcset` |
| `poster` | Media poster URL | URL policy and serialization |
| `action` | Form submit URL | Server-controlled path/allowed endpoint |
| `data-*` | Text data per app convention | Safe attribute insertion; validate when consumers reuse it |

With `srcset`, commas and whitespace have meaning in the candidate list grammar. If you need users to choose an image, it is better for the **server to issue an image asset ID** or build `srcset` from an approved list of URLs rather than accepting raw `srcset`.

**Important:** merely HTML-escaping `"` does not stop a dangerous URL from navigating; calling `encodeURI` also does not turn a disallowed URL into a safe URL.

## 14. JavaScript Context: Avoid Embedding Data into Source Code

Server-side rendering example:

~~~html
<script>
  const currentUserName = "USER_NAME";
</script>
~~~

This is a **JavaScript string literal inside an HTML `<script>` raw-text element**. It is not an HTML text context. A string with quotes, backslashes, line terminators, or `</script>` can alter JavaScript syntax **or** close the `script` element at the **HTML parser layer before the JavaScript parser receives the source**.

### Do Not Use an HTML Text Encoder for JS Strings

~~~javascript
// WRONG: fails to handle both JS string and HTML script boundaries.
const html =
  '<script>const name = "' +
  escapeHtmlText(rawName) +
  '";</script>';
~~~

Inside `<script>`, HTML character references like `&quot;` **are not decoded like in a text node**, because script content is in a different HTML tokenizer state. The result can be corrupted data or a remaining vector when concatenating source.

### Preferred Designs

1. Server-render text/attributes using context-aware template autoescaping.
2. Put data into **`<script type="application/json">` with HTML-safe JSON serialization**, or send it via a fetch API and parse JSON on the client.
3. Client-side JavaScript reads the data and assigns it to `textContent` or safe DOM APIs.
4. Do not construct JavaScript statements, function bodies, or code fragments from user input.

If you truly must emit a JavaScript literal inside HTML source, you need a **serializer designed for both JS literals and the HTML script raw-text boundary**, not manual string concatenation/quote replacement.

## 15. JSON Response vs. JSON Embedded in HTML

A REST API returning JSON directly:

~~~http
Content-Type: application/json

{"message":"<b>Lan</b>","count":3}
~~~

Here the **JSON serializer** produces valid JSON syntax; `<` inside a JSON string **does not automatically become an HTML tag** when consumed as JSON. If the frontend wants to display `message`, it must use a text sink:

~~~javascript
const data = await response.json();
messageElement.textContent = data.message;
~~~

You do not need HTML escaping on **every** JSON string when storing or exchanging data. What needs protection is **where JSON data is reused**, such as `innerHTML`, `href`, or templates.

### When JSON Sits Inside `<script>`, the Context Changes

~~~html
<script type="application/json" id="initial-data">
  {"message":"..."}
</script>
~~~

The content of a `script` element, including `type="application/json"`, is still processed by the **HTML parser** as raw text. A `</script>` sequence inside a JSON string can terminate the element before the frontend calls `JSON.parse`.

Therefore **`JSON.stringify(data)` is insufficient** if the raw string is then inserted into an HTML `<script>`. You need a serializer that protects the HTML raw-text boundary.

## 16. HTML-Safe JSON Serialization When Embedding Script Data

Illustrative example for Node.js server rendering:

~~~javascript
function serializeJsonForHtmlScript(value) {
  // JSON.stringify guarantees JSON grammar.
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Expected JSON-serializable value");
  }

  // Replace < with a JSON escape sequence in JSON text.
  // Browser never sees literal "</script" or "<!--".
  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const state = {
  description: '</script><b>test fixture</b>',
  count: 2
};

const safeJson = serializeJsonForHtmlScript(state);

// Server template: only safeJson is placed in the raw-text <script> element.
// Use a helper/template API dedicated to JSON script data.
~~~

**Key point:** the string `"\\u003c"` in the JavaScript source above produces **backslash-u characters** in the JSON text, not the `<` character. When the client reads `textContent` and calls `JSON.parse`, the original data is restored as a string containing `<`, while the HTML parser never sees a literal `</script>` in the source. U+2028/U+2029 are also emitted as JSON escapes for broader compatibility.

In a real codebase, use a **verified framework/template helper specifically built for JSON script embedding**. Do not put HTML-escaped JSON containing `&quot;` inside `<script type="application/json">` expecting `JSON.parse` to decode it: character references are not processed like HTML text inside a script element.

### Reading JSON on the Client

~~~javascript
const element = document.getElementById("initial-data");
if (!element || element.tagName !== "SCRIPT") {
  throw new Error("Missing initial state");
}

const initialState = JSON.parse(element.textContent);
document.querySelector("#description").textContent =
  initialState.description;
~~~

`JSON.parse` does not execute scripts from a valid JSON string; however, fields on the parsed object **remain untrusted data** at subsequent DOM sinks.

## 17. Do Not Embed JSON into Event Handler Attributes

An error-prone design:

~~~html
<button onclick="showDetails(USER_JSON)">Xem</button>
~~~

This is a **nested** context: an HTML attribute value containing JavaScript source, and JavaScript source containing a JSON/JS literal. Using HTML attribute encoding alone, `JSON.stringify` alone, or URL encoding alone **is not enough** for all boundaries.

### Redesign Without Inline Handlers

~~~javascript
const button = document.createElement("button");
button.type = "button";
button.textContent = "Xem";
button.addEventListener("click", () => {
  showDetails(approvedData);
});
~~~

If you need to associate the button with a record, place an opaque record ID in a `data-*` attribute and resolve/fetch the data by ID with authorization. Do not serialize complex objects into `onclick` just to reconstruct state.

**Avoid placing untrusted input into code-interpreted positions** such as inline event handlers, `javascript:` URLs, `eval`, `new Function`, string-based timers, or dynamic code execution. For these sinks, **eliminating the sink** is far better than trying to escape layer by layer.

## 18. CSS Value Context: Use Typed Properties and Allowlists

Suppose the UI lets users pick a text color. Do not accept an arbitrary CSS string:

~~~javascript
// Avoid: rawCss carries CSS grammar and may contain resource references.
element.setAttribute("style", rawCss);
~~~

CSS has its own syntax: quotes, comments, functions, `url(...)`, escapes, property declarations, and values with property-specific semantics. HTML escaping does not make arbitrary raw CSS safe.

### A Simple Contract for Hex Colors

~~~javascript
function requireHexColor(raw) {
  if (typeof raw !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(raw)) {
    throw new TypeError("Expected six-digit hex color");
  }
  return raw;
}

function setApprovedColor(element, rawColor) {
  element.style.color = requireHexColor(rawColor);
}
~~~

The value is validated against a **narrow grammar**, then assigned to the exact property via the DOM style API. If multiple choices are needed, use a semantic enum `success/warning/default` mapped to application-owned CSS classes.

### Each Property Has Its Own Semantics

- `color` differs from `background-image`.
- `font-size` needs numeric bounds and unit constraints.
- `background-image` can carry `url(...)`; if URLs are permitted, enforce an independent destination policy.
- CSS custom properties can be reused across multiple declarations; do not treat an arbitrary `--user-value` as safe simply because the property name starts with `--`.

CSS escaping represents CSS identifiers/string tokens; it is **not a mechanism for authorizing arbitrary CSS behavior**. If the product does not need user-authored CSS, do not expose raw CSS input.

## 19. CSS Selectors: `CSS.escape` Does Not Replace CSS Value Validation

When a dynamic value is used as a **CSS identifier inside a selector**, such as a DOM ID:

~~~javascript
const selector = "#" + CSS.escape(rawDomId);
const target = document.querySelector(selector);
~~~

`CSS.escape` represents data as a **CSS identifier token** within a selector. It does not "escape all CSS" and is not meant for an arbitrary selector source:

~~~javascript
// Do not let users dictate selector grammar.
const selected = document.querySelector(rawSelector);
~~~

If you are only looking up by ID, `document.getElementById(rawDomId)` is even simpler: it avoids constructing selector grammar altogether.

**Distinction:** `CSS.escape` does not replace `requireHexColor`, and URL encoding does not replace CSS escaping. Every piece of data must be handled according to **which token type of the target grammar** it occupies.

## 20. Output Encoding at the Right Time: At the Sink or Just Before Rendering

A system may store:

~~~json
{
  "comment": "<b>Chào bạn</b>"
}
~~~

If the product treats this as **plain text**, store the literal string and use **text escaping** when rendering an HTML template, `textContent` when rendering via DOM, or proper JSON serialization when returning JSON.

**Do not store an HTML-escaped string as the canonical data just to be "safer":**

~~~text
User enters:        <b>Chào bạn</b>
Wrong DB storage:   &lt;b&gt;Chào bạn&lt;/b&gt;
~~~

Problems:

- When rendered via `textContent`, the user sees literal `&lt;`.
- When exported to CSV, plain-text email, or mobile APIs, the data is no longer faithful to the original.
- When the application decodes entities or switches templates, it can introduce **double decoding / second-order risks**.
- A string escaped for HTML text is **unsuitable** for CSS/URL/JavaScript.

The right design is **clearly classified data**, encoded per context **each time it is emitted**. If business logic stores sanitized rich HTML, record its policy/version and continue treating it as constrained data; never assume it can be embedded into any sink.

## 21. Nested Contexts: Never "Escape Once, Use Everywhere"

A value may be processed by **several parsers in sequence**:

~~~text
Untrusted text
  -> JSON serializer
  -> HTML script raw-text parser
  -> JavaScript / JSON parser
  -> DOM HTML parser (if passed to innerHTML)
~~~

Or:

~~~text
Untrusted search term
  -> URL query component
  -> HTML attribute
  -> Browser URL parser
  -> Server route
  -> SQL parameter
~~~

Both flows share the same data source but require different controls at each step. For example:

1. Use `URLSearchParams` for the **query component**.
2. Use template engine autoescape for the **HTML attribute** wrapping the URL.
3. Enforce a **URL scheme/host policy** if the URL destination can be influenced by the user.
4. On the server, verify the user is authorized to read the resource before querying the DB.
5. Use **SQL parameterization** when the data becomes a SQL argument.

If you replace every step with a single `escapeHtmlText` at input time, the system can still fail at other boundaries and easily suffer **double encoding** wherever plain text is expected.

### A Nested-Language Anti-Pattern That Is Hard to Protect

~~~html
<a href="javascript:showData('USER_VALUE')">Xem</a>
~~~

Here the value sits inside a **JavaScript string**, embedded in a **`javascript:` URL**, embedded in a **quoted HTML attribute**. Replace it with:

~~~javascript
const link = document.createElement("button");
link.textContent = "Xem";
link.addEventListener("click", () => showData(userValue));
~~~

There is no need to calculate three layers of escaping when you can **eliminate the nested code contexts altogether**.

## 22. React/JSX: Text Interpolation and Key Caveats

React normally renders a string inside JSX as **text**, rather than interpreting it as HTML markup:

~~~jsx
function CustomerCard({ customer }) {
  return (
    <section>
      <h2>{customer.displayName}</h2>
      <p title={customer.note}>{customer.note}</p>
    </section>
  );
}
~~~

The string values `customer.displayName` and `customer.note` are not treated as raw HTML source in these positions. However:

- **Do not let users supply dynamic tag/component types** without an allowlist.
- Attributes like `href`, `src`, and `formAction` still carry **URL semantics**. Enforce a URL policy instead of relying solely on the React version.
- `style` accepts an object of CSS property values; do not let users control arbitrary properties/values when business logic only needs a color or size.
- `dangerouslySetInnerHTML` bypasses text escaping. Its content must pass through a trusted HTML sanitization pipeline.
- Refs and `useEffect` can call DOM APIs directly; `ref.current.innerHTML = raw` remains a DOM XSS sink.
- A third-party widget/chart/Markdown renderer may parse HTML from a string even if the parent JSX is safe.

### Do Not Pre-Encode Before Placing into JSX

~~~jsx
// Unnecessary, and can make the user see "&lt;".
<p>{escapeHtmlText(customer.displayName)}</p>
~~~

React handles text nodes; data should stay unencoded and be rendered in its proper context. If the server/API already stored an HTML-encoded string, fix the data contract and run a migration rather than decoding via `innerHTML`.

## 23. React `dangerouslySetInnerHTML` and Rich HTML

When a product has an editor supporting rich text, it may need to display a subset of HTML:

~~~jsx
// UNSAFE with unsanitized HTML:
function UnsafePreview({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

One approach is to **sanitize with a maintained HTML-aware library**, using an allowlist of tags/attributes/URL schemes and browser compatibility rules, and then render into a rich HTML sink:

~~~jsx
// Application pseudocode: sanitizeRichHtml must be a security function
// implemented with a trusted sanitizer, not regex.
function RichPreview({ submittedHtml, sanitizeRichHtml }) {
  const approvedHtml = sanitizeRichHtml(submittedHtml);
  return (
    <div dangerouslySetInnerHTML={{ __html: approvedHtml }} />
  );
}
~~~

Remaining requirements:

1. Never write a sanitizer using regex or `replace(/<script.../)`.
2. Choose tags and attributes strictly as needed: e.g., `strong`, `em`, `p`, `ul`, `li`, `a` after URL validation.
3. Do not allow `style`, event handlers, `iframe`, scripts, `svg`, `math`, `form`, or custom tags by default.
4. Validate `href/src` and URL-bearing attributes directly within the sanitizer policy.
5. Do not pass sanitized HTML into a **JavaScript string, CSS, attribute, or URL** and assume it is safe everywhere.
6. Do not modify or concatenate raw markup **after sanitizing**; concatenating fragments can create new structures or break the sanitizer's assumptions.

If the product does not genuinely need user-authored HTML, **plain text** is clearly the lower-risk option.

## 24. Vue: Interpolation Is Safer Than `v-html` for Untrusted Data

Vue template:

~~~vue
<template>
  <div>
    <h3>{{ profile.displayName }}</h3>
    <p :title="profile.note">{{ profile.note }}</p>
  </div>
</template>
~~~

`{{ ... }}` interpolation displays text and does not turn strings into HTML markup. Binding `:title` targets a textual attribute, whereas attributes with URL/CSS semantics must be validated per context.

Conversely:

~~~vue
<template>
  <!-- UNSAFE if html is unsanitized. -->
  <div v-html="userProvidedHtml"></div>
</template>
~~~

`v-html` instructs the browser to render raw HTML. There is no guarantee user content is safe simply because it passed through a Vue component or store. For rich content, use an approved sanitizer or a component model with restricted nodes/marks.

### Dynamic Components

If the user can choose a layout:

~~~javascript
const APPROVED_COMPONENTS = {
  compact: CompactCard,
  expanded: ExpandedCard
};
~~~

Map from an enum to approved components. Do not compile a user-submitted Vue template string into a runtime template with application privileges: that is a different expression language, not merely an HTML escaping issue.

## 25. Angular: Binding Contexts and Sanitizer Bypasses

Angular provides template escaping/sanitization mechanisms for specific contexts, but **the level of protection depends on the binding type and actual API**:

~~~html
<p>{{ profile.displayName }}</p>
<span [title]="profile.note">Chi tiết</span>
~~~

For string text, template interpolation renders text. For bindings like `[innerHTML]`, Angular applies sanitization behavior according to the HTML security context; this is **fundamentally different** from writing directly into the DOM with native `innerHTML` or calling bypass APIs.

### Operations Requiring Careful Review

- `DomSanitizer.bypassSecurityTrustHtml(...)` **marks data as trusted** without sanitizing raw user HTML; never call it on unapproved input.
- Similar APIs for URL/resource URL/style cover **different privileged contexts**; do not use bypasses to work around validation errors.
- `ElementRef.nativeElement.innerHTML = raw` does not carry the guarantees of Angular template binding.
- Dynamic templates and third-party components may execute/parse content under different contexts.

The preferred solution is **context-appropriate template binding**, combined with URL policies, structured data, and a proper sanitizer whenever rich HTML is genuinely required. Never name a string `safeHtml` and treat the name as a trust certificate.

## 26. Svelte, Handlebars, and Raw HTML Escape Hatches

Svelte normally escapes strings rendered via expressions:

~~~svelte
<p>{profile.displayName}</p>
~~~

However, Svelte provides a raw HTML construct:

~~~svelte
<!-- UNSAFE if userHtml is unsanitized. -->
{@html userHtml}
~~~

With Handlebars:

~~~handlebars
<p>{{displayName}}</p>
~~~

By default `{{...}}` escapes HTML per the library when given an ordinary string, whereas `{{{...}}}` produces **unescaped output**:

~~~handlebars
<!-- Use only if content has been approved as safe HTML. -->
<div>{{{approvedHtml}}}</div>
~~~

Some engines provide `SafeString`, mark-safe, or similar types. They are not sanitizers; they are **declarations to skip escaping**. Only create them from content reviewed under the right policy and **in the right context**.

## 27. Server Templates: Jinja2/Django/Thymeleaf

Server-side template engines have different escaping mechanisms and bypass modes.

### Jinja2

~~~jinja2
<p>{{ user.display_name }}</p>
~~~

With **autoescape enabled for HTML templates**, strings are escaped as HTML text. If using `|safe`:

~~~jinja2
{# Only when approved_html has actually passed a trusted HTML policy. #}
<div>{{ approved_html | safe }}</div>
~~~

`|safe` disables escaping: never apply it directly to user input. In Jinja2, verify that the real environment **has autoescape enabled** for the relevant templates; do not assume every file extension/type is automatically safe.

### Django Templates

~~~django
<p>{{ user.display_name }}</p>
~~~

Django templates support autoescaping and provide the `safe` filter to mark trusted HTML. If user input is marked safe, text escaping protection is bypassed. Additionally, **HTML autoescape is not a JavaScript string encoder**: when data is placed inside `<script>`, use appropriate JSON/script data serialization (such as the framework's dedicated helper) instead of raw interpolation.

### Thymeleaf

~~~html
<!-- th:text produces escaped text for HTML output. -->
<p th:text="${user.displayName}">Tên</p>

<!-- Do not use th:utext with unvetted data. -->
<div th:utext="${richTextHtml}"></div>
~~~

`th:text` is for text output; `th:utext` produces **unescaped text/HTML**. If the product must support rich HTML, run a trusted sanitizer/allowlist first. For JavaScript inlining in Thymeleaf or similar template engines, use the **JS-specific serializer/inliner** designed for that context rather than assuming `th:text` covers every position.

**Do not infer from the name "autoescape" that it is safe across all parser states.** Some frameworks implement strong contextual autoescaping, while others only do general HTML escaping; check the data position and actual library/version.

## 28. Markdown and Rich Text: Rendering Is a New Trust Boundary

Markdown is text data, yet it can **be converted into HTML**:

~~~text
User enters Markdown
 -> Markdown parser
 -> HTML renderer
 -> DOM/browser
~~~

Depending on the library and configuration, Markdown may support raw HTML, links, images, custom extensions, or plugins. Therefore, "the input is Markdown" does not by itself prove the rendered output is safe.

One design approach:

1. If only **plain text** is needed, display it literally with `textContent`.
2. If Markdown formatting is required, use a maintained parser/render library and **disable raw HTML passthrough** if the feature does not need it.
3. **Sanitize the HTML output** or use a renderer that only emits approved nodes/marks, depending on the library and policy.
4. Validate/allowlist **link URLs and image sources** per scheme/host/product policy.
5. Do not let Markdown plugins execute arbitrary script/template code or create iframes from untrusted input.
6. Verify the final output in a real browser, including link encoding and nested constructs.

### Example Rich-Text Policy

| Element | Suggested Policy |
|---|---|
| Bold/italic/paragraph | May allow |
| Heading/blockquote/list | May allow per UX |
| Link `<a href>` | Only http/https or valid relative links |
| Image | If allowed, use approved asset ID/proxy |
| Raw HTML tags | Disabled by default unless required |
| Event handler attributes | Not allowed |
| User `style` | Not allowed unless under a very narrow CSS policy |
| `script`, `iframe`, `object`, `embed` | Not allowed by default |
| SVG/MathML | Requires dedicated policy; disabled by default in generic rich text |

Sanitization must follow **HTML parser semantics**, not regex chains like `replace("<script>", "")`. In some applications, an editor's **rich text JSON AST** with allowlisted nodes/marks can be easier to control than raw HTML, though the final renderer must still use safe DOM sinks.

## 29. HTML Sanitizers: What They Can Do and What They Do Not Guarantee

HTML-aware sanitizers such as DOMPurify (when properly installed and configured) can strip tags/attributes/schemes that violate policy.

Architectural example:

~~~javascript
// Pseudocode: sanitizeHtml is a real, configured sanitizer.
function renderApprovedRichHtml(container, rawHtml, sanitizeHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 50_000) {
    throw new TypeError("Invalid rich HTML");
  }

  const approved = sanitizeHtml(rawHtml, {
    allowedTags: ["p", "strong", "em", "ul", "li", "a"],
    allowedAttributes: {
      a: ["href", "title", "rel"]
    },
    allowedUrlSchemes: ["http", "https"]
  });

  // Valid only if sanitizeHtml actually enforces a real policy.
  container.innerHTML = approved;
}
~~~

**The code above is an interface/pseudocode, not the exact options API of a specific library.** Sanitizers use different config syntax; do not copy this options object into DOMPurify and assume it will be recognized. Read the real API and ensure compatibility with the runtime (browser vs. server-side DOM implementation).

Remaining risks:

- Outdated sanitizer or an overly permissive allowlist configuration.
- Sanitized rich HTML later undergoing **DOM mutation, raw string concatenation, or re-decoding**.
- Placing sanitized output into an **attribute, script, CSS, or URL context** instead of an HTML fragment sink.
- Browser/parser mutation creating an unintended structure (*mutation-based XSS*).
- Link/image URL policy not matching product policy.
- Field/resource permissions or data privacy still unchecked.

A sanitizer safe for an **HTML fragment context** does not turn into a "universally safe string" usable anywhere.

## 30. SVG, MathML, Iframes, and Uploads: Do Not Treat All Markup as HTML Text

SVG and MathML have their own parsing rules, attributes, and namespaces. Uploaded SVGs can be processed differently by browsers depending on how they are embedded: `<img>`, inline SVG, `<object>`, `<iframe>`, or direct navigation.

### Risk-Reducing Design

- If the feature only needs to display images, prefer **raster formats** or a sandboxed image proxy/conversion service; do not inline raw SVG into HTML without a policy.
- If SVG must be accepted, apply an **SVG-specific sanitizer**, checking resource URLs, event handlers, scripts, animation/foreign content, and how browsers render it.
- Do not treat the `.svg` extension or `image/svg+xml` MIME type as proof a file is safe.
- For attachments that may contain HTML/SVG, consider serving them as **downloads** (`Content-Disposition: attachment`) with accurate `Content-Type` and `nosniff` per threat model.
- If untrusted HTML documents must be displayed, use a **sandboxed iframe / isolated origin with capability restrictions** rather than embedding directly into the main DOM. Configure sandbox attributes carefully; do not grant `allow-scripts`/`allow-same-origin` indiscriminately.

**Output encoding for HTML text is not sufficient protection for a file/DOM subtree capable of holding executable languages.** When a product permits active content, an isolation model is required.

## 31. HTTP Headers and Download Filenames: Different Context from HTML

An API producing a file download:

~~~http
Content-Disposition: attachment; filename="report.csv"
~~~

If a raw display name is concatenated into the response header, CR/LF characters, quotes, backslashes, Unicode, and excessive length can cause parsing errors/header injection or alter the downloaded filename.

### Do Not Use an HTML Encoder for Headers

~~~javascript
// Not the right solution:
const downloadName = escapeHtmlText(rawFileName);
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + downloadName + '"'
);
~~~

HTML entity encoding does not follow `Content-Disposition` grammar. Use a standard header library/builder supporting **RFC-compatible filename parameter encoding**, handling `filename` and `filename*` fallbacks where appropriate, alongside checks for control characters, length, and filename display policy.

### Separate Storage Key and Download Name

~~~text
storageKey: tenant-42/objects/2abf0c.bin
displayName: Báo cáo tháng 11.csv
download header: safely generated by the HTTP framework serializer
~~~

Never use raw `displayName` as a server filesystem path, and do not treat a name fetched from the DB as a trusted header fragment. Check resource authorization before downloading; `Content-Disposition` serialization does not grant access.

## 32. CSV, Logs, and Email: Same Data, Different Contexts

If a user enters:

~~~text
=SUM(1,1)
~~~

this value can be safely displayed using `textContent` on the web, yet if exported to CSV and opened in a spreadsheet application, it may be interpreted as a **formula** depending on the client and configuration. This is a *CSV/formula injection* boundary, distinct from HTML XSS.

Controls:

- Generate CSV using a standard serializer, checking cell values starting with formula prefixes per threat model and supported spreadsheet clients.
- Apply an environment-appropriate **CSV/spreadsheet-safe cell policy**; do not assume CSV quoting alone prevents formula evaluation.
- Log via a structured logger with bounded fields, preventing CR/LF/control characters from forging log records.
- For HTML email bodies, escape data according to the **email template's HTML context**, and do not use HTML encoding for plain-text bodies.
- For email links, enforce URL destination policy; for `Subject` and address headers, use a mail serialization library rather than concatenating raw user fields.

An "HTML-encoded" string does not protect CSV formulas, log boundaries, or email headers. Every downstream system has **its own parser and semantics**.

## 33. Unicode, Normalization, and Entity Decoding

Common issues:

- A string may contain Unicode combining marks, emoji, right-to-left control characters, or visually similar characters (*confusables*).
- HTML character references like `&lt;` are decoded by the **HTML parser** in text/attribute contexts according to specific rules.
- URL percent-encoding like `%2F` is processed by the **URL/router**, not HTML entity decoding.
- JavaScript string escapes like `\\u003c` belong to **JavaScript/JSON grammar**, not `&lt;`.
- CSS escapes belong to the **CSS parser**, not URL decoding.

### Canonicalization Does Not Replace Output Encoding

If business logic needs to compare usernames/IDs in a standard form, define an explicit Unicode normalization policy for **identifiers or comparisons**. Do not blindly normalize all user text content, as it may alter meaning or rendering.

Do not run `decodeURIComponent` or HTML entity decoding **after validation** and pass the result to a sink with a different parser without revalidating. The transformed data may carry syntax unseen by the initial check.

### Example of Non-Interchangeable Encodings

~~~text
HTML text source: &lt;demo&gt;
URL query value:   %3Cdemo%3E
JSON string value: "<demo>"
JS string literal: "\u003cdemo>"
~~~

These strings represent related content, yet **they are decoded by different parsers**. They are not interchangeable security filters.

## 34. Double Encoding, Double Decoding, and "Already Sanitized"

If data has already been HTML-escaped once:

~~~text
Original: <i>Hi</i>
Encoded:  &lt;i&gt;Hi&lt;/i&gt;
~~~

Passing it through an HTML encoder **again**:

~~~text
&amp;lt;i&amp;gt;Hi&amp;lt;/i&amp;gt;
~~~

The browser may display `&lt;i&gt;Hi&lt;/i&gt;` instead of `<i>Hi</i>` under text semantics. Double encoding commonly degrades UX/data fidelity; if a downstream developer "fixes the display" by decoding before inserting into `innerHTML`, XSS can be reopened.

### A Reliable Pipeline Rule

1. **Classify data** as plain text, URL, rich HTML, CSS token, or structured object.
2. Store and exchange it in its proper type rather than turning every value into an HTML-safe string.
3. Each consumer verifies authorization and **selects the sink/encoder for the current context**.
4. Do not decode a result deemed "safe" under one grammar and assume it remains safe in another.
5. If rich HTML has been sanitized, track its policy/version and avoid mutating its structure afterward.

This is why **encoding at output** is far more reliable than "sanitizing and HTML-encoding all input on arrival" when an application serves multiple output formats (web, JSON, PDF, CSV, mobile).

## 35. Content Security Policy (CSP) Is Defense in Depth, Not an Encoder

CSP lets an application declare a policy for which sources the browser may load or execute. A well-configured CSP can reduce the impact of XSS in several contexts, especially by restricting inline scripts, script origins, and object embeds.

Illustrative **policy skeleton**, not a CSP to copy verbatim into every application:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REQUEST_NONCE'; object-src 'none'; base-uri 'self'
~~~

`REQUEST_NONCE` must be a sufficiently random nonce generated **fresh for every response** and attached to scripts authorized by the policy. It is not a fixed string or literal placeholder for production.

### What Does CSP Help With?

- Restricts origins from which scripts can execute.
- Blocks many unauthorized inline scripts/event handler patterns.
- Restricts `object` embeds and `base` tags through appropriate directives.
- Can support tracking migration away from inline JavaScript sinks.

### What Does CSP Not Solve?

- Does not automatically encode data in HTML text/attributes.
- Does not turn `innerHTML = raw` into a safe API for rendering rich text.
- Does not replace URL scheme validation, field authorization, or server-side SQL parameterization.
- Does not automatically block all DOM XSS, logic attacks, or malicious content within an allowed script source.
- Does not replace editor sanitizers or resource/attachment controls.

**CSP must be tailored to the app and tested in real browsers.** Do not carelessly add `unsafe-inline` and assume protection remains equivalent to a proper nonce/hash policy.

## 36. Trusted Types: Controlling Selected DOM Injection Sinks

**Trusted Types** is a browser security feature that requires applications to pass **typed trusted values** into selected DOM injection sinks rather than raw strings, where supported by the browser and configured via CSP.

Conceptual example:

~~~javascript
// Pseudocode: policy name and sanitizer must undergo security review.
const richTextPolicy = trustedTypes.createPolicy("rich-text", {
  createHTML(input) {
    return approvedHtmlSanitizer(input);
  }
});

const trustedHtml = richTextPolicy.createHTML(rawRichText);
richContainer.innerHTML = trustedHtml;
~~~

Safety **does not come from the name `TrustedHTML` itself**, but from `approvedHtmlSanitizer` genuinely restricting HTML via an allowlist. If a policy merely returns raw input unchanged, the type mechanism simply blesses dangerous data.

### When Using Trusted Types

1. Inventory sinks such as `innerHTML`, `outerHTML`, and dynamic script sinks controlled by the feature/browser.
2. Enable `require-trusted-types-for 'script'` via CSP when appropriate and supported.
3. Govern the list of policy names and code creating policies.
4. Never create a generic "trust everything" policy just to silence errors.
5. Combine sanitizers, text sinks, CSP, tests, and browser support detection/fallbacks per threat model.

Trusted Types **is not an output encoding standard for every API, URL, or CSS value**; it narrows the surface for passing strings to specific browser sinks.

## 37. Stored XSS and Second-Order Output Encoding

A string can be saved as data and only become dangerous when displayed on another page:

~~~text
User A submits comment
  -> API saves comment in database
  -> admin dashboard fetches comment via JSON
  -> frontend uses innerHTML to render comment
  -> HTML parser interprets data as markup
~~~

This is a **stored XSS / second-order injection** boundary: no code necessarily executes at storage time; the danger arises when data enters an output sink later.

### Do Not Trust Data Simply Because It Is in the DB

Examples:

- Usernames/vendor names on an admin page.
- Status lines ingested from a webhook and shown in an HTML email.
- Stack traces or backend errors reflecting raw request fields.
- Attachment descriptions in a ticket.
- Reports generated from CRM data.
- Strings produced by an AI assistant and displayed in the UI.
- Rich text migrated from a legacy sanitizer policy.

Enforce authorization before fetching data and render safely **at every consumer**. A field that only holds HTML text on page A may be placed into `href` on page B; page B needs a **URL policy**, not faith that page A once HTML-escaped it.

## 38. Context-Aware Rendering and the "Typed Data" Discipline

Large systems can reduce confusion by classifying data types at the application layer:

~~~text
PlainText              -> textContent / HTML text escaping
ApprovedExternalUrl    -> validated URL -> href
ApprovedImageAssetId   -> server URL builder -> src
ApprovedHexColor       -> style.color
ApprovedRichHtml       -> sanitized HTML fragment -> trusted HTML sink
OpaqueFileId           -> authorized storage lookup, not raw file path
~~~

These "types" can be actual types/constructors, validators, or DTO conventions; they do not have to be separate classes. What matters is **never lumping them all into `string` and calling a single generic `escape` function**.

Factory-style JavaScript example:

~~~javascript
function approvedExternalUrl(input) {
  return Object.freeze({
    value: requireExternalHttpsUrl(input)
  });
}

function renderLink(anchor, approved, label) {
  // Call only from application flows that verified source/authorization.
  anchor.href = approved.value;
  anchor.textContent = label;
}
~~~

This example is not an **unforgeable security type system**: JavaScript code elsewhere could fabricate an object `{value: ...}`. In a real codebase, use module-private classes/brands or validate right at the sink rather than trusting shape alone. Regardless of mechanism, URL policy and field authorization must still be enforced.

## 39. Template Review: Tracing *Source → Parser → Sink*

When reviewing code like:

~~~javascript
const html =
  '<a href="' + account.link + '">' +
  account.displayName +
  "</a>";
~~~

do not stop at "encode both values with `escapeHtmlText`." Both values have **different roles**:

1. `account.link`: must first pass a **URL policy** and be serialized inside a quoted attribute, or assigned via DOM `anchor.href = approvedUrl`.
2. `account.displayName`: rendered as an **HTML text node**, so use `textContent` or template autoescape.

Redesigned:

~~~javascript
function renderAccountLink(container, account) {
  const a = document.createElement("a");
  a.href = requireExternalHttpsUrl(account.link);
  a.textContent = account.displayName;
  container.replaceChildren(a);
}
~~~

If the product only links to internal profiles rather than external sites, even better:

~~~javascript
function profilePath(profileId) {
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(profileId)) {
    throw new TypeError("Invalid profile ID");
  }
  return "/profile/" + encodeURIComponent(profileId);
}
~~~

**Do not turn the problem into a regex blocking `<` and `>` across all inputs.** Users may legitimately enter those characters in notes or names, and input type validation does not replace safe output handling.

## 40. Unit Tests: HTML Text and DOM Text Sinks

The functions `escapeHtmlText` and `showCustomerName` were described in sections 5–6. Use `node:test` and `assert` to verify HTML escaping:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import { escapeHtmlText } from "./output-context.js";

test("HTML text encoder preserves text while escaping markup", () => {
  const raw = '<b title="a&b">Lan</b>';
  const encoded = escapeHtmlText(raw);

  assert.equal(
    encoded,
    "&lt;b title=&quot;a&amp;b&quot;&gt;Lan&lt;/b&gt;"
  );
  assert.equal(encoded.includes("<b"), false);
});

test("HTML text encoding rejects non-string input contract", () => {
  for (const value of [null, 12, false, {}, []]) {
    assert.throws(() => escapeHtmlText(value), TypeError);
  }
});

test("ampersand is escaped before other replacements", () => {
  assert.equal(escapeHtmlText("&lt;"), "&amp;lt;");
  assert.equal(escapeHtmlText("A&B"), "A&amp;B");
});
~~~

Testing `&lt;` becoming `&amp;lt;` only proves the function **escapes a literal original string** correctly; it does not mean repeated encoding is a good strategy. In application flows, never call the encoder multiple times on already-encoded data; use plain text + safe DOM APIs whenever possible.

### Testing DOM Text Sinks with a DOM Environment

With `jsdom` or a browser test environment:

~~~javascript
// Pseudocode test: document is provided by the test DOM environment.
const host = document.createElement("div");
const raw = '<img src="invalid" onerror="alert(1)">';
host.textContent = raw;

console.assert(host.textContent === raw);
console.assert(host.querySelectorAll("img").length === 0);
~~~

This test only creates a **text node**. It does not execute the code inside `onerror`; the goal is to prove the string is not parsed into an element.

## 41. Unit Tests: URL, Path Segment, Attribute, and CSS

The functions `requireExternalHttpsUrl`, `fileDownloadPath`, and `requireHexColor` are the policy helpers presented earlier:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("only HTTPS URLs with no credentials pass this policy", () => {
  const approved = requireExternalHttpsUrl(
    "https://example.test/docs?q=a%26b"
  );
  assert.equal(new URL(approved).protocol, "https:");

  for (const value of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///etc/hosts",
    "http://example.test",
    "/relative/path",
    "https://alice:secret@example.test/",
    "not a URL",
    "",
    null
  ]) {
    assert.throws(() => requireExternalHttpsUrl(value));
  }
});

test("query parameter encoding preserves URL structure", () => {
  const url = new URL("/search", "https://example.test");
  const raw = "a&b?c#d";
  url.searchParams.set("q", raw);

  assert.equal(url.pathname, "/search");
  assert.equal(url.searchParams.get("q"), raw);
  assert.equal(url.search, "?q=a%26b%3Fc%23d");
});

test("file ID maps to a single route segment", () => {
  assert.equal(
    fileDownloadPath("file_42"),
    "/files/file_42/download"
  );
  for (const invalid of [
    "../secret", "a/b", "..", ".", "%2F", "/etc/passwd", ""
  ]) {
    assert.throws(() => fileDownloadPath(invalid));
  }
});

test("CSS property policy accepts exact hex color only", () => {
  assert.equal(requireHexColor("#a1B2c3"), "#a1B2c3");
  for (const invalid of [
    "red", "url(https://example.test/x)",
    "#12", "#abc", "blue; position:fixed",
    "", null
  ]) {
    assert.throws(() => requireHexColor(invalid));
  }
});
~~~

**Limitation:** this is a policy for an arbitrary external HTTPS link and a narrow-grammar file ID route. If the app may only link to trusted domains, add a **hostname allowlist** and tests for suffix/prefix confusables. These tests do not replace checking URL behavior on different HTML attributes such as `srcset`, `formaction`, or `background-image`.

## 42. Unit Tests: Safe JSON Inside HTML Script

With `serializeJsonForHtmlScript` from section 16:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("JSON is round-tripped without literal script end tokens", () => {
  const raw = {
    description: "</script><b>demo</b>",
    angle: "<",
    unicode: "\u2028\u2029"
  };

  const serialized = serializeJsonForHtmlScript(raw);

  assert.equal(serialized.includes("<"), false);
  assert.equal(serialized.toLowerCase().includes("</script"), false);
  assert.equal(serialized.includes("\u2028"), false);
  assert.equal(serialized.includes("\u2029"), false);
  assert.deepEqual(JSON.parse(serialized), raw);
});

test("HTML entity escaping is not JSON script serializer", () => {
  const raw = { text: '<span title="test">hi</span>' };
  const json = JSON.stringify(raw);
  const wronglyEscaped = escapeHtmlText(json);

  // The data is no longer a valid JSON string inside raw-text script.
  assert.throws(() => JSON.parse(wronglyEscaped));

  const safeJson = serializeJsonForHtmlScript(raw);
  assert.deepEqual(JSON.parse(safeJson), raw);
});

test("script serializer rejects non-serializable top-level value", () => {
  assert.throws(
    () => serializeJsonForHtmlScript(undefined),
    TypeError
  );
});
~~~

**This test specifically governs embedding JSON in an HTML script context.** Do not automatically insert `serializeJsonForHtmlScript` output into HTML text, URL attributes, or CSS values. When sending standalone HTTP JSON, `JSON.stringify` or the framework JSON serializer is the primary boundary; the frontend must still render fields into safe sinks.

### Do Not Infer from `JSON.parse` That the Object Is Safe Everywhere

After parsing:

~~~javascript
const state = JSON.parse(serialized);
element.textContent = state.description; // Text sink.
// element.innerHTML = state.description; // Do not do this with raw values.
~~~

The value `state.description` is restored literally and **remains untrusted** if later fed into an HTML parser.

## 43. Unit Tests: Template Autoescape and Raw HTML Bypass

Templates should be tested at the rendering level, not solely through an `escapeHtmlText` helper.

### Sample Test Case

Input:

~~~text
Tôi thích <strong>HTML</strong> & "quotes"
~~~

For a **plain text** field, assertions must check:

1. HTML source or DOM text preserves the **user's content**.
2. No `strong` element is created from the user string.
3. No `script`, `img`, or event handler is created from the data.
4. No literal `&lt;` appears in the UI from pre-encoding before a text sink.
5. Different template routes (admin, HTML email, public profile) all use safe contexts.

For an **approved rich HTML** field, assertions differ:

1. Allowed tags such as `strong` and `em` still render.
2. Event handlers, dangerous URLs, and disallowed iframe/SVG/script elements are gone after sanitization.
3. Link URLs after sanitization conform to the URL scheme/destination policy.
4. No raw HTML is concatenated after sanitization.
5. The UI does not use the raw HTML field to construct `onclick`, `style`, or JS source.

### Do Not Use Snapshots as Sole Proof

Snapshot tests can catch HTML output string regressions, but they do not verify which elements the browser actually parses, what side effects occur, or whether CSP/Trusted Types are enforced. Combine them with **DOM assertions** in browser tests across all routes consuming the same data.

## 44. Playwright E2E: Verify the Real DOM, Not Just HTML Source

When an application displays data in a browser, verify the **DOM structure after parsing**. Example using `@playwright/test` on a test-owned fixture page:

~~~javascript
import { test, expect } from "@playwright/test";

test("untrusted text remains text, not a DOM element", async ({ page }) => {
  await page.setContent('<div id="customer-name"></div>');

  const raw = '<img src="invalid" onerror="alert(1)">';
  await page.locator("#customer-name").evaluate(
    (element, value) => {
      element.textContent = value;
    },
    raw
  );

  await expect(page.locator("#customer-name")).toHaveText(raw);
  await expect(page.locator("#customer-name img")).toHaveCount(0);
  await expect(page.locator("#customer-name script")).toHaveCount(0);
});

test("approved URL is a link, label remains text", async ({ page }) => {
  await page.setContent('<div id="host"></div>');

  await page.locator("#host").evaluate((host) => {
    const a = document.createElement("a");
    a.href = "https://example.test/docs";
    a.textContent = "<b>Docs</b>";
    host.appendChild(a);
  });

  const link = page.locator("#host a");
  await expect(link).toHaveAttribute(
    "href",
    "https://example.test/docs"
  );
  await expect(link).toHaveText("<b>Docs</b>");
  await expect(page.locator("#host b")).toHaveCount(0);
});
~~~

These two tests **do not need to execute an XSS payload**: they simply verify that the browser DOM does not create unexpected nodes. In a real application, test the actual routes/components in use, including stored data (creating a record via an API test and reading it back via the UI).

### E2E for JSON-Embedded Scripts

In an E2E fixture, generate HTML containing `<script type="application/json">` using `serializeJsonForHtmlScript`. Check:

1. After `page.setContent`, the script element still exists and can be parsed with `JSON.parse(element.textContent)`.
2. The data string still preserves the original `<` characters and quotes.
3. No `b`/HTML element appears outside the data block due to premature parsing of a literal `</script>`.
4. The client renders content via `textContent`, without turning it into HTML.

### E2E for Rich HTML

If the product allows certain markup, test **the exact allowed data types**: bold renders as markup while `onerror`, scripts, disallowed elements, and unsafe `href` schemes are stripped/neutralized. Ensure tests **exercise the real HTML sanitizer** rather than mocking away the layer under evaluation.

**Never attempt exploits against production.** Use isolated test pages/fixtures and DOM assertions; when evaluating CSP/Trusted Types, test in an officially supported browser/version with real response headers.

## 45. Context-Aware Output Encoding Test Matrix

| ID | Data / Context | Expected Outcome |
|---|---|---|
| OE-01 | HTML text containing `<b>` | User sees literal `<`, no `b` element created |
| OE-02 | HTML text containing `&` | Represented as data, no unexpected entity |
| OE-03 | HTML text containing single/double quotes | Does not alter output structure |
| OE-04 | `textContent` with HTML-looking text | No DOM markup created |
| OE-05 | `createTextNode` with raw text | No HTML parsing |
| OE-06 | Pre-encode then `textContent` | Test detects double-encoded UI |
| OE-07 | Quoted `title` containing `"` | Does not break out of attribute |
| OE-08 | `data-*` with newlines/Unicode | Safe insertion; downstream consumer validates separately |
| OE-09 | Unquoted attribute with whitespace | User content forbidden in unquoted context |
| OE-10 | Dynamic attribute name `onclick` | Rejected by exact allowlist |
| OE-11 | Dynamic tag name from user | Rejected or enum-mapped to component |
| OE-12 | `href` is an HTTPS URL | Accepted per policy |
| OE-13 | `href` is `javascript:` | Rejected even if attribute is HTML-escaped |
| OE-14 | `href` is `data:` | Rejected if not permitted by URL policy |
| OE-15 | URL containing credentials | Rejected if not permitted by policy |
| OE-16 | URL with trusted-prefix lookalike host | Hostname allowlist handles accurately |
| OE-17 | URL query containing `&?=#` | `URLSearchParams` keeps a single parameter |
| OE-18 | URL path ID containing `/`, `..` | Rejected by opaque-ID grammar |
| OE-19 | Already percent-encoded URL query | Not decoded/encoded in the wrong order |
| OE-20 | `srcset` with multiple candidates | Per-URL builder/allowlist, not a single-URL sanitizer |
| OE-21 | `formaction` from user | Cannot select unauthorized endpoints |
| OE-22 | Dynamic raw `style` string | Rejected or replaced with typed property |
| OE-23 | CSS color `#a1B2c3` | Accepted by allowlist |
| OE-24 | CSS color followed by extra declarations | Rejected |
| OE-25 | CSS selector ID with special characters | `CSS.escape` or `getElementById` |
| OE-26 | CSS `url(...)` from user | Independent URL/property policy |
| OE-27 | JSON API response containing `<` | JSON serializer preserves string |
| OE-28 | JSON data assigned to `textContent` | No HTML parsing |
| OE-29 | Raw JSON containing `</script>` embedded in `<script>` | HTML-safe JSON serializer required |
| OE-30 | Embedded HTML-safe JSON | `JSON.parse` restores exact value |
| OE-31 | HTML-escaped JSON inside `<script>` | Test catches unparseable JSON / corrupted display |
| OE-32 | `onclick="f(USER_DATA)"` | Do not embed user data into JS handler |
| OE-33 | `javascript:` href with user input | Do not use this sink |
| OE-34 | `eval`/dynamic `Function` with data | Eliminate code-evaluation sink |
| OE-35 | React JSX text interpolation | Does not create HTML tags from strings |
| OE-36 | React `dangerouslySetInnerHTML` with raw user HTML | Disallow raw; require sanitizer policy |
| OE-37 | React URL prop from user | Separate URL scheme/destination policy |
| OE-38 | Vue `{{value}}` | Text escaping active |
| OE-39 | Vue `v-html` with raw string | Do not render raw if unsanitized |
| OE-40 | Angular `[innerHTML]` and bypass APIs | Do not grant trust via bypass for raw user HTML |
| OE-41 | Svelte `{@html}` | Rich HTML policy before use |
| OE-42 | Handlebars `{{...}}` vs `{{{...}}}` | Do not bypass escaping outside approved HTML |
| OE-43 | Jinja2 `|safe` on untrusted string | Never apply directly |
| OE-44 | Django `safe` or autoescape disabled | Review/restore proper context |
| OE-45 | Thymeleaf `th:text` vs `th:utext` | Choose the right content type |
| OE-46 | Markdown allowing raw HTML | Disable passthrough/sanitize output |
| OE-47 | Markdown link using unsafe scheme | Renderer URL policy blocks it |
| OE-48 | Rich HTML with event handler | Sanitizer strips handler |
| OE-49 | Rich HTML with disallowed iframe/SVG | Sanitizer/sandbox handles per policy |
| OE-50 | Sanitized HTML concatenated with raw markup | Test catches new out-of-allowlist structure |
| OE-51 | Uploaded SVG inlined into DOM | Forbidden without an SVG-specific policy |
| OE-52 | Untrusted HTML document in iframe | Sandbox/isolated-origin policy |
| OE-53 | `Content-Disposition` filename with CRLF | Header serializer handles/rejects |
| OE-54 | UTF-8 download filename | Serializer emits valid header syntax |
| OE-55 | CSV cell starting like a formula | Spreadsheet-safe cell policy |
| OE-56 | Log message containing newlines | Structured bounded logging |
| OE-57 | HTML text encoded twice | Test catches double-encoded UI |
| OE-58 | Percent-decoding after validation | Revalidate/decode at the proper layer |
| OE-59 | Rich HTML in DB from older sanitizer version | Reassess against current policy at render |
| OE-60 | Comment shown on user page and admin dashboard | Each sink applies proper encoding |
| OE-61 | CSP disallowing inline scripts | Browser enforcement verified in test |
| OE-62 | Trusted Types policy returning raw HTML | Rejected in security review |
| OE-63 | `safeHtml` string reused in CSS/JS | Never carry trust labels across contexts |
| OE-64 | DB record from another tenant properly encoded | Still blocked by authorization |
| OE-65 | HTML text with emoji/combining marks | Unicode preserved when rendered safely |
| OE-66 | API/HTML payload exceeding size limit | Body/response/resource budgets enforced |

### How to Interpret Test Results

- For **text output**, verify the displayed data **matches the original value** with no unintended markup.
- For **attributes/URLs**, verify both **no extra attributes** and **permitted URL/semantics**.
- For **rich HTML**, verify allowed tags/attributes survive and disallowed capabilities are stripped.
- For **stored data**, verify every consumer actually uses a safe sink, not only when input is saved.
- For **CSP/Trusted Types**, verify enforcement in a supported browser, not merely a response header snapshot.
- For **authorization**, never let unauthorized data reach the browser even if output encoding is flawless.

## 46. Misconceptions That Cause Output Encoding Bugs

| Misconception | Why It Is Wrong | Better Approach |
|---|---|---|
| "HTML escaping is enough for everything" | JavaScript, CSS, URLs, and headers have different grammars | Choose encoder per output sink |
| "Validated input doesn't need encoding" | Valid data can still contain markup characters | Validation + context-specific output |
| "Just encode when saving to DB" | Multiple consumers/sinks; double encoding | Store typed data; encode at render |
| "`innerHTML` auto-escapes" | It instructs the HTML parser to interpret the string | `textContent` or trusted sanitizer |
| "`setAttribute` is always safe" | Event/URL/style attributes still have semantics | Only use approved attributes |
| "Escaping `<` is enough in attributes" | Quotes can terminate the attribute | Quoted attribute + attribute encoder |
| "Quoted attributes make any URL safe" | URL scheme can still be dangerous | URL allowlist/validation |
| "`encodeURI` prevents XSS in `href`" | Does not block disallowed schemes/destinations | URL policy + attribute serialization |
| "`encodeURIComponent` stops path traversal" | Dot segments/decoders/filesystems behave differently | Opaque IDs, route/path authorization |
| "`JSON.stringify` suffices for JSON in HTML script" | `</script>` closes the raw-text element | HTML-safe JSON serializer |
| "HTML entities are decoded inside script content" | Script is a raw-text parsing context | Use JSON/script serializer |
| "JS string escaping also handles HTML script tags" | HTML parser runs before JS parser | Avoid inline JS, HTML script-boundary encoding |
| "Using inline `onclick` with JSON stringify is fine" | Multiple nested grammars | `addEventListener` with separate data |
| "React/Vue/Angular block all XSS automatically" | Raw HTML/DOM bypasses and URL sinks exist | Framework-safe binding + review bypasses |
| "A string named `SafeString` is sanitized" | Safe markers usually skip escaping | Only mark from a trusted policy |
| "A regex removing `<script>` is a sanitizer" | HTML parsing is too complex | HTML-aware sanitizer |
| "Markdown isn't HTML so it's safe" | Renderers may permit raw HTML/links | Markdown policy + sanitizer |
| "SVG is an image so it's always harmless" | Embedding methods and active content vary | SVG-specific policy/isolation |
| "CSP replaces all output encoding" | Does not stop all logic/DOM/sink bugs | Defense in depth |
| "A Trusted Types policy returning raw strings is safe" | The policy can bless dangerous data | Use sanitizer and policy review |
| "HTML encoding prevents CSV formulas" | Spreadsheet parsers have a different grammar | CSV-specific cell safety |
| "HTML-escaped filenames are safe in headers" | HTTP header grammar differs from HTML | Header serialization |
| "Sanitized rich HTML can be used in CSS" | Trust applies only to HTML fragment context | Revalidate/convert for the new sink |
| "XSS can't happen if data passed through the DB" | Second-order rendering still hits dangerous sinks | Every consumer enforces output policy |
| "Output encoding stops cross-tenant reads" | It does not enforce resource permissions | Separate authorization |

## 47. Code Review Checklist: Context-Aware Output Encoding

### A. Data Sources and Data Contracts

1. Is the value coming from a form, query string, database, webhook, queue, file import, or third-party API?
2. Can anyone outside the server modify this value initially or during the data lifecycle?
3. Is this field **plain text, URL, filename, image asset ID, rich HTML, CSS token, or structured object**?
4. Is the **raw original data** preserved instead of pre-storing an HTML-escaped representation?
5. When the field passes through DB/cache/queue, is the trust boundary re-evaluated at the consumer?
6. Are length, type, format, and business authorization enforced at appropriate layers?

### B. Identifying the Output Context

7. Does the data ultimately enter **HTML text**, a quoted attribute, a URL, a script, CSS, JSON, or another language?
8. Is HTML source being built via string concatenation?
9. Can string HTML construction be replaced with **DOM text APIs or framework bindings**?
10. When rendering text, are `textContent`, `createTextNode`, or template HTML autoescaping used?
11. Are `&`, `<`, and context-sensitive characters encoded properly for the HTML text context?
12. If the output is an HTML attribute, is the value **wrapped in quotes** with attribute-safe escaping?
13. Are attribute names or tag names user-controlled without an exact allowlist?
14. Are event handler attributes or `javascript:` URLs used as code sinks?
15. Is `setAttribute` for URL/JS/CSS being mistaken for a textual attribute?

### C. URL, CSS, and JavaScript

16. Do `href`, `src`, `action`, `formaction`, and `srcset` enforce an appropriate **scheme/destination policy**?
17. Are URL query parameters built using `URLSearchParams` or component encoding?
18. Do URL path segments enforce identifier grammar, authorization, and segment-specific encoding?
19. Is `encodeURIComponent` mistakenly applied to an entire URL, breaking its semantics?
20. If the backend fetches a URL, are SSRF/network policies enforced beyond browser URL validation?
21. Are raw CSS strings or user-supplied `style` values present without a property allowlist?
22. Do dynamic CSS selectors apply `CSS.escape` in the right spot or use an API that avoids selectors?
23. Is untrusted data placed into JavaScript source, `eval`, `Function`, string-based `setTimeout`, or inline handlers?
24. Is JSON inside `<script>` serialized for **both JSON and HTML script raw-text contexts**?
25. Can `</script>` or HTML comment markers slip past the JSON embedding serializer?
26. After `JSON.parse`, is data passed only into safe DOM sinks?

### D. Framework Templates and Rich HTML

27. Do React/Vue/Angular/Svelte templates use safe bindings or fall back to raw HTML bypasses?
28. Are `dangerouslySetInnerHTML`, `v-html`, `{@html}`, triple mustaches, `|safe`, `th:utext`, or native `innerHTML` used?
29. If rich HTML is permitted, is a **maintained HTML-aware sanitizer** used with tag/attribute/URL allowlists?
30. Does the sanitizer configuration actually match the **API/version** in use?
31. Is sanitizer output used only in the **HTML fragment context**, not assumed safe in scripts/URLs/CSS?
32. Is raw markup mutated, appended to, or decoded **after sanitization**?
33. Does the Markdown renderer disable or filter raw HTML and unsafe links?
34. Are SVG, MathML, iframes, and uploaded HTML handled with appropriate policies/sandboxes?
35. Is autoescaping enabled across all required server templates?
36. Are template "safe" markers created exclusively from trusted sanitizers/policies?

### E. HTTP, Other Outputs, and Defense in Depth

37. Are `Content-Disposition`/HTTP headers built via a dedicated serializer rather than HTML escaping?
38. When exporting CSV, is spreadsheet formula injection checked for supported clients?
39. When writing logs/emails, are encoding/serialization applied per the new sink's grammar?
40. Is an appropriate CSP configured with proper nonces/hashes and restricted inline scripts where applicable?
41. If Trusted Types are used, do policies genuinely sanitize rather than passing raw strings through?
42. Is user/tenant/field authorization checked before rendering sensitive information?
43. Are rate/response-size/attachment quotas enforced for large outputs?
44. Is output encoding clearly separated from SQL/NoSQL/OS/LDAP/XPath parameterization?

### F. Testing and Operations

45. Do unit tests verify that **displayed text is preserved** without creating unintended markup?
46. Do URL tests cover `javascript:`, `data:`, wrong hosts, relative paths, and encoded components?
47. Do JSON script tests cover `</script>`, Unicode, round-trips, and HTML parser behavior?
48. Do template tests cover both safe bindings and raw HTML bypass APIs?
49. Do E2E tests inspect the browser DOM rather than only HTML string snapshots?
50. Is stored input tested across **multiple pages/contexts**?
51. Are CSP/Trusted Types tests run in supported browsers with real response headers?
52. When fixing a bug, does the fix eliminate the dangerous sink or pick the right encoder instead of just "escaping one more time"?

This checklist is a tracing tool: **which source, which sink, which parser, which encoding/validation, which permissions**. Do not use it as a substitute for reading the code and running tests against the exact framework and sanitizer deployed.

## 48. Case Study: Multi-Tenant Customer Support Dashboard

A SaaS platform manages tickets and documents. Users can:

- Set ticket titles and descriptions.
- Enter a contact website URL.
- Pick a label color from a palette.
- Write Markdown for internal notes.
- Upload documents that the system makes downloadable.
- Receive HTML notification emails; support staff read the same data on an admin dashboard.

The backend stores JSON metadata in the database, a worker sends emails, and the React frontend uses a Markdown library.

### Problematic Legacy Design

~~~javascript
// WRONG: mixes multiple contexts into one HTML source string.
function unsafeTicketHtml(ticket) {
  return (
    '<h2>' + ticket.title + '</h2>' +
    '<a href="' + ticket.website + '">Website</a>' +
    '<div style="' + ticket.labelStyle + '">' +
    ticket.markdownHtml +
    '</div>'
  );
}
~~~

This is not a **single bug** but multiple trust boundary failures:

1. `title` is used as **HTML text**, needing escaping/a safe text sink.
2. `website` is a **URL inside a quoted attribute**, needing URL scheme/destination policy and attribute serialization.
3. `labelStyle` is **raw CSS**, needing replacement with an enum/class or typed property.
4. `markdownHtml` may contain an **HTML fragment**, needing a Markdown renderer + policy-based sanitizer/allowlist; it must not be trusted simply because it was converted.
5. The same data also appears in **HTML emails, the admin dashboard, and download headers**, each with its own output rules.
6. All records must enforce **tenant/role authorization** before display.

### Proposed Data Contract

~~~json
{
  "ticketId": "ticket_73d2",
  "title": "Ghi chú <hôm nay>",
  "websiteUrl": "https://docs.example.test/guide?q=a%26b",
  "labelColor": "warning",
  "markdownSource": "**Đã xác nhận** & cần xử lý tiếp",
  "attachmentId": "file_f20a",
  "attachmentDisplayName": "Báo cáo tháng 11.csv"
}
~~~

Each field has a clear responsibility:

| Field | Data Type | Usage |
|---|---|---|
| `title` | PlainText | JSX text/`textContent`, email HTML autoescape |
| `websiteUrl` | URL | HTTPS/host validation, `href` binding |
| `labelColor` | Enum | Code-controlled class mapping |
| `markdownSource` | Markdown text | Markdown parser + trusted HTML policy |
| `attachmentId` | Opaque ID | Authorization + server download URL builder |
| `attachmentDisplayName` | Display filename | Download header serializer, text rendering |

### Safer React Frontend

~~~jsx
const LABEL_CLASSES = Object.freeze({
  default: "label-default",
  warning: "label-warning",
  success: "label-success"
});

function TicketSummary({ ticket }) {
  const cssClass = LABEL_CLASSES[ticket.labelColor];
  if (!cssClass) {
    throw new TypeError("Invalid label color");
  }

  const websiteHref = ticket.websiteUrl
    ? requireExternalHttpsUrl(ticket.websiteUrl)
    : null;

  return (
    <section>
      <h2>{ticket.title}</h2>
      <span className={cssClass}>Trạng thái</span>
      {websiteHref && (
        <a href={websiteHref} rel="noopener noreferrer">
          Website
        </a>
      )}
      <TicketMarkdown source={ticket.markdownSource} />
      <AttachmentLink fileId={ticket.attachmentId} />
    </section>
  );
}
~~~

`TicketMarkdown` and `AttachmentLink` are **components to be implemented separately**. `TicketMarkdown` must not embed raw user HTML without sanitization; `AttachmentLink` must build URLs from validated file IDs and the download backend must enforce tenant/permission checks. `requireExternalHttpsUrl` was defined earlier. If the product uses a host allowlist, add it to the helper.

### Email HTML and Download Headers

For email, the template engine must HTML-escape `title` and any text fields, validate URLs before placing them in `href`, and sanitize/render Markdown under an email-specific HTML policy if applicable. Email clients have different capabilities and CSS support than browsers; never copy raw user HTML straight from the dashboard into email.

For downloads, `attachmentId` points to an authorized object. The backend uses a **header builder** to construct `Content-Disposition` from `displayName` after checking length/control characters; never HTML-encode the name and concatenate a header string.

### Recommended Processing Flow

~~~mermaid
flowchart TD
    A["Ticket input + attachment metadata"] --> B["Type/length/schema validation"]
    B --> C["Auth + tenant scope"]
    C --> D["DB stores typed data"]
    D --> E{"Output consumer?"}
    E -->|Admin web| F["React text + URL policy + Markdown sanitizer"]
    E -->|Email HTML| G["Contextual template escaping + URL policy"]
    E -->|REST JSON| H["JSON serializer"]
    E -->|Download| I["Authorized file ID + header serializer"]
    F --> J["E2E browser tests"]
    G --> K["Email render tests"]
    H --> L["JSON schema/contract tests"]
    I --> M["Header/authz tests"]
~~~

### Mandatory Test Suite

1. `title` containing `<b>`, `"`, `&`, and emoji displays as **literal text**, not HTML markup.
2. `websiteUrl` with valid HTTPS renders properly; `javascript:` or `data:` is rejected.
3. URLs containing `&`, `?`, `#` in the query are built and parsed without distorting components.
4. `labelColor` outside the enum is rejected; raw CSS strings never reach the DOM.
5. Markdown bold renders per policy; raw HTML/event handlers outside the allowlist are stripped.
6. The email worker does not insert raw `title` or `websiteUrl` into HTML source in the wrong context.
7. `attachmentDisplayName` containing CRLF and quotes does not inject extra HTTP headers.
8. A properly formatted file ID belonging to another tenant is denied download before streaming.
9. Records with metadata entered in an older version still pass safe rendering on the new dashboard.
10. The admin dashboard does not pass plain text from an internal API into `innerHTML`.
11. Initial JSON state embedded in an HTML script uses an HTML-safe JSON serializer.
12. CSP/Trusted Types policies are not bypassed via a generic trust-all helper.
13. E2E tests confirm the browser DOM creates no unexpected tags from plain text.
14. When upgrading the sanitizer or Markdown renderer, regressions in links/images/raw HTML are retested.
15. Logs/metrics do not record massive raw HTML/text or unnecessary private data.

### Evaluation Criteria

A correct solution must clearly specify **which data belongs to which type** and **which sink requires which handling**. It is insufficient to just add `escapeHtmlText` to every field, because URLs/Markdown/CSS/HTTP headers each have different grammars; it is also insufficient to run one generic `sanitize` and then pass the result arbitrarily to `innerHTML` and `href`. The task is complete when each consumer checks authorization, handles the exact parser context, preserves accurate data, and has tests proving no unintended effects occur.

## 49. Self-Check Questions

1. What is an **output context**, and why can a string be safe in a text node yet dangerous in an HTML parser?
2. Distinguish input validation, output encoding, HTML sanitization, parameterization, and authorization.
3. Why must data fetched from a database or internal service still be treated as untrusted when rendered?
4. What meaning do `&`, `<`, `>`, and quotes have in HTML text and attributes?
5. Why should `textContent` be used instead of `innerHTML` to display plain text?
6. What happens if you HTML-encode a string and then assign it to `textContent`?
7. Why should unquoted HTML attributes never be used with user input?
8. Does quoted attribute encoding automatically protect `onclick`, `href`, and `style`?
9. When a user selects a dynamic attribute name, why must an exact allowlist be used?
10. How does URL query parameter encoding differ from URL path segment encoding?
11. When should you use `URLSearchParams` or `encodeURIComponent`?
12. Why should you not call `encodeURIComponent` on an **entire URL**?
13. Why can an HTML-escaped `href` still carry a dangerous scheme?
14. Is `https:` validation enough for a backend to fetch a URL safely without SSRF?
15. Compare `href`, `srcset`, and `formaction` in how browsers interpret their data.
16. Why can a `..` URL segment still be dangerous even after calling `encodeURIComponent`?
17. Does the browser parse `<script>` content with the HTML parser first or the JS parser first?
18. Why is HTML text escaping unsuitable for building JavaScript string literals?
19. Is `JSON.stringify` enough to embed arbitrary JSON into an HTML `<script>`?
20. Why can `</script>` inside a JSON string close a script element, even with `type="application/json"`?
21. How does an HTML-safe JSON serialization helper typically handle `<`?
22. After `JSON.parse` restores data, can it be passed directly into `innerHTML`?
23. Why should a JSON object not be embedded inside an inline `onclick` attribute?
24. When is a CSS property allowlist required instead of HTML escaping?
25. Does `CSS.escape` for CSS identifiers/selectors replace validation for `style.color`?
26. In React JSX, how does string interpolation differ from `dangerouslySetInnerHTML`?
27. In Vue, at what trust boundary do `{{...}}` and `v-html` differ?
28. In Angular, why must `bypassSecurityTrustHtml` not be called on raw user HTML?
29. In Svelte, what security constraints apply to `{@html}`?
30. In Handlebars, how do `{{...}}` and `{{{...}}}` differ?
31. What do `|safe` in Jinja2/Django and `th:utext` in Thymeleaf mean?
32. Why can you not write a proper HTML sanitizer with a regex deleting `<script>`?
33. When permitting rich HTML, what policies do tags, attributes, and URL schemes need?
34. Is Markdown automatically safe when rendered to HTML?
35. Why must SVG uploads and iframes be treated as separate contexts?
36. Can an HTTP `Content-Disposition` filename rely on HTML escaping?
37. How does CSV spreadsheet formula injection differ from HTML XSS?
38. Why should data be encoded at the output sink rather than stored entity-encoded in the DB?
39. What UX issue does double encoding cause, and why is decoding to "fix" it risky?
40. When Unicode normalization or URL decoding alters data, at what boundary must revalidation occur?
41. CSP can reduce XSS impact, but which protective layers can it never replace?
42. Which types of sinks does Trusted Types protect, and why is a trust-all policy insufficient?
43. Does stored XSS happen at input time, or can it appear only when another page renders the data?
44. Why is a string named `safeHtml` not automatically safe when placed into CSS/JavaScript?
45. If the UI needs a user-defined color, why is an enum or hex-color validator better than raw CSS?
46. What test proves an HTML-looking string renders as text without creating DOM nodes?
47. What test proves JSON embedded in a script round-trips properly without the HTML parser closing the script early?
48. Why are HTML snapshot tests insufficient, requiring browser DOM/E2E assertions?
49. If the same comment is displayed via an admin dashboard, HTML email, and JSON API, what must each consumer do?
50. A new fix only replaced raw HTML with `escapeHtmlText`, while still allowing arbitrary user URLs and skipping tenant checks—what risks remain?

## Conclusion

**Context-aware output encoding** is the principle of keeping untrusted data **in its proper role as data** as it passes through different interpreters. HTML text, quoted attributes, URL components, URL destinations, JavaScript/JSON inside `<script>`, CSS values, rich HTML, HTTP headers, and CSV **do not share a single grammar**; therefore you cannot "escape once, use everywhere." For plain text, prefer **framework autoescaping, `textContent`, and `createTextNode`**. For attributes, use **quotes and attribute-safe insertion**; for URLs, combine **component encoding with a URL scheme/host/route policy**; for JS source, prefer **eliminating inline code sinks**, passing data via JSON/DOM and using HTML-safe JSON serialization when script data must be embedded. For CSS, use **property/enum allowlists**; for rich HTML/Markdown, use a **verified HTML-aware sanitizer or structured content policy renderer**.

Store **data in its canonical semantic form and encode at the point of emission**, without permanently stamping a string as safe after HTML escaping or sanitization in another context. Review **stored data, admin views, email templates, third-party widgets, URL attributes, downloadable files, and browser DOM**, because second-order injection frequently surfaces at downstream consumers. Combine output encoding with **authorization, input validation, SQL/NoSQL parameterization, CSP, Trusted Types, quotas, and browser testing**, always keeping clear which boundary each defense protects. The proof of success is that **data renders accurately, is never interpreted as unintended commands or markup, and is disclosed only to authorized principals** across every output context the application supports.
