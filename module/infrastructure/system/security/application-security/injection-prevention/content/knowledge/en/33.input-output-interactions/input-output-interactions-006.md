# Encode at the Sink: Encode Data Only When You Know Exactly Where It Will Be Interpreted

## Learning Objectives

After this lesson, learners can:

1. Define a **sink** as the point where data is handed to a parser, interpreter, or side-effecting API; distinguish sinks from sources, intermediate variables, and storage.
2. Explain the **encode at the sink** principle: keep data in its meaningful form throughout processing; when outputting to **a specific context**, apply the encoding/serialization/parameterization appropriate for that context.
3. Demonstrate why **HTML-encoding right upon receiving input** fails to protect sinks such as URLs, JavaScript, CSS, SQL, logs, or CSV, while causing double encoding.
4. Trace a field from HTTP request → database → API → email/admin/browser/export and select the right protection at **each point of use**.
5. Use **text sinks** and template autoescaping instead of manually assembling HTML strings; identify sinks that must be **eliminated or allowlist-restricted** rather than rescued with a generic encoder.
6. Distinguish **validation, canonicalization, authorization, output encoding, sanitization, binding, and sandboxing**, understanding when they must work together.
7. Identify *decode after validation*, *double encode*, *nested context*, *stored XSS*, *unsafe deserialization*, *second-order injection*, and premature "safe" data labeling.
8. Design tests verifying **encoding placement**, output correctness, zero parser side effects, and zero privilege violations.

This is the **Encode at the sink** lesson in the **Input and output relationship** chapter, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module studies injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax; covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, and context-based testing. This lesson develops one overarching principle: **do not encode too early, do not decode and over-trust, and do not reuse a string encoded for one sink in another sink**.

## 1. What Is a Sink in Application Security?

A **source** is where data enters the system: HTTP body, URL query, file upload, webhook, database record, queue event, AI/tool output, or partner-supplied data. A **sink** is where data is consumed according to the semantics of an API, parser, or runtime.

Example:

~~~javascript
const message = req.body.message;      // Source.
const normalized = message.trim();     // Transformation.
await commentsRepo.save(normalized);   // Storage.

const comment = await commentsRepo.load(id);
element.textContent = comment.message; // Text sink.
element.innerHTML = comment.message;   // HTML parsing sink.
~~~

In a real application, the last line can cause DOM XSS if `comment.message` is user-controlled. `trim()` and passing through a database do not turn it into trusted HTML.

**Not every sink requires explicitly calling an encoder function.** `textContent`, parameter binding, and a template engine autoescaping in the right context are **APIs that place data into its proper role**; they avoid building syntax strings and escaping manually.

## 2. What Does "Encode at the Sink" Mean and Not Mean?

A notification body might be:

~~~text
<b>Khách hàng A</b> & bạn bè
~~~

This is **plain text** if business logic wants to display `<`, `>`, `&` verbatim. Data can be stored in the database as literal UTF-8 text. At a **specific sink**:

- HTML text source → use HTML text escaping or autoescape.
- DOM text node → use `textContent`/text node API, no pre-encoding needed.
- JSON API → use JSON serializer, do not manually HTML-escape every field.
- HTML email → use template HTML escaping in text positions.
- URL query parameter → use URL component serialization.
- CSV cell → use CSV serializer and spreadsheet formula-safety policy.

This principle **does not require waiting until the last nanosecond to validate**. Type, length, business domain, and permission checks may need to happen right at ingress and the data layer. "Encode at the sink" addresses **converting data into the representation suited to the target parser**, not postponing all defenses until render time.

## 3. Diagram: Source → Transforms → Sinks

~~~mermaid
flowchart TD
    A["Input: form/API/webhook"] --> B["Type/length/business validation"]
    B --> C["Canonical data model"]
    C --> D["Storage/queue"]
    D --> E["Authorization on read/use"]
    E --> F{"Consumer/sink?"}
    F -->|Web HTML| G["Text binding / HTML autoescape"]
    F -->|REST JSON| H["JSON serializer"]
    F -->|Link URL| I["URL policy + URL builder"]
    F -->|Report SQL| J["SQL bound parameters"]
    F -->|Email HTML| K["HTML email template escaping"]
    F -->|CSV| L["CSV cell policy + serializer"]
    G --> M["Browser"]
    H --> N["API client"]
    I --> M
    J --> O["Database"]
    K --> P["Email client"]
    L --> Q["Spreadsheet"]
~~~

A single string can pass through **multiple sinks** over its lifecycle. There is no "sanitized once, usable anywhere" step when output contexts differ.

### Three questions to answer during review

1. **Who can control the data?** Not only the user submitting the current request, but also prior sources in the DB, jobs, or tools.
2. **Which destination interprets it?** HTML tokenizer, JavaScript parser, SQL engine, shell, URL parser, CSS, CSV viewer, or log reader?
3. **Does the application intend data or syntax?** If data, use APIs/encoding to keep it as data; if the business genuinely requires user-written syntax, appropriate permissions/policies/sandboxes are required.

## 4. Contextual Encoding and Other Defense Layers

| Mechanism | Goal | Primary location |
|---|---|---|
| Type/format validation | Does value match contract? | Ingress, service, and before operations |
| Canonicalization | Consistent value comparison/identification? | Per domain contract |
| Authorization | Is caller permitted to view/act on resource? | Before read, update, publish |
| Output encoding | Does data avoid becoming syntax at output sink? | At render/serialization point |
| Parameterization | Does data avoid becoming SQL/LDAP/XPath query structure? | When building queries/commands |
| HTML sanitization | For rich HTML subset, strip disallowed markup/capabilities? | On rich HTML ingest/output per policy |
| Sandbox/resource budget | Limit impact when running privileged parsers/tools | Execution boundary |
| CSP/Trusted Types | Mitigate DOM/script sink risk on supporting browsers | Browser response/runtime |

**Do not call every technique output encoding.** SQL prepared statements are **parameterization**; URL scheme allowlists are **validation/policy**; `textContent` is a **safe DOM text sink**. They share the goal of preventing data from becoming commands, yet their semantics differ.

## 5. Why Is HTML-Encoding on DB Write Wrong in Many Systems?

Suppose an API saves a note:

~~~javascript
// Anti-pattern: acting as though the DB serves only a single HTML page.
const encoded = escapeHtmlText(req.body.note);
await notesRepo.insert({ note: encoded });
~~~

If a user enters `<xin chào>`, the DB stores `&lt;xin chào&gt;`. Later:

~~~javascript
// DOM text sink already handles raw text.
noteElement.textContent = record.note;
~~~

The UI displays `&lt;xin chào&gt;` literally instead of `<xin chào>`. If a developer "fixes" it via `innerHTML = record.note`, the system begins **relying on the HTML parser to decode data**, creating another XSS path when values are decoded or mixed with raw fields.

In other outputs such as CSV, SMS, or JSON, entity-encoded text corrupts data. If a text field is passed into a URL query, HTML entities **do not protect URL component semantics**.

### Replace with a better model

~~~javascript
const note = requirePlainText(req.body.note); // Type/length rule.
await notesRepo.insert({ note });            // Store literal text.
~~~

And at each consumer:

~~~javascript
// Browser.
noteElement.textContent = record.note;

// Server HTML template: {{ note }} with autoescape enabled.
// JSON API: res.json({ note: record.note }).
// CSV/email: use the serializer/template of that output itself.
~~~

**Distinction to note:** if an application **deliberately stores sanitized rich HTML as a distinct data type** (allowlisted and tagged with a policy version), that is not merely "HTML-encoding input." Proper rules for consuming an HTML fragment sink are still required.

## 6. When Should Encoding Happen?

Practical phrasing: **encode as close to the sink as possible, once the context is known and no uncontrolled transformations remain before the parser reads it**.

Server template example:

~~~html
<p>{{ comment.body }}</p>
~~~

If the template engine autoescapes properly for the HTML text context, that *is* **encoding at the render sink**. An extra `escapeHtmlText` call from the controller is unnecessary.

Browser example:

~~~javascript
const text = await loadCommentText(commentId);
document.querySelector("#comment").textContent = text;
~~~

There is no `escapeHtmlText` call, yet **HTML parsing has been avoided**. Here "encode at the sink" can be implemented by **choosing an API that does not interpret markup**.

If a renderer lacks safe APIs and must build HTML source manually, escape according to the **exact insertion position**, not a generic screen type. One HTML page can simultaneously contain text, attributes, URLs, JS source, and CSS values.

## 7. Classifying Sinks: Data-Only, Parser, and Code Execution

| Sink group | Example | Strategy |
|---|---|---|
| **Text-only DOM** | `textContent`, `createTextNode` | Pass text directly |
| **Safe template text binding** | JSX text interpolation, escaped HTML template | Context-appropriate autoescape |
| **HTML parser** | `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Avoid for raw text; sanitized rich HTML if needed |
| **URL parser/navigation** | `href`, `src`, `location.assign` | URL construction + scheme/destination policy |
| **CSS parser** | `style.cssText`, dynamic CSS text | Typed CSS properties/allowlists |
| **JavaScript evaluator** | `eval`, `new Function`, inline handlers | Never pass raw user data as code |
| **SQL/NoSQL/search/LDAP/XPath** | Query builders and resolvers | Parameterization/typed structures |
| **Shell/CLI parser** | `exec("...")`, args to CLI | No shell concatenation; fixed argv/allowlist |
| **HTTP header** | `Content-Disposition` | Header builder/encoding per header grammar |
| **Spreadsheet** | CSV cells | CSV serialization + formula safety |
| **Log parser/UI** | Structured logs, admin log viewer | Structured fields + encode in viewer |

**No single `escape` function can support every row.** When a sink expects executable code, it is best to avoid putting arbitrary data into that context rather than hunting for a perfect string-escaping trick.

## 8. HTML Text: Use an Encoder Only When Actually Building HTML Source

Suppose the server must build an HTML string:

~~~javascript
function escapeHtmlText(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Expected plain text");
  }
  return raw
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderCommentHtml(comment) {
  return "<p>" + escapeHtmlText(comment) + "</p>";
}
~~~

Input:

~~~text
<strong>An & Bình</strong>
~~~

HTML source:

~~~html
<p>&lt;strong&gt;An &amp; Bình&lt;/strong&gt;</p>
~~~

The browser displays the content **as text**. No `strong` element is created from input. However, **this is the HTML text context**, not a JavaScript, CSS, or URL value encoder. If the controller does not know where the template will place the data, the controller **should not HTML-encode prematurely**.

## 9. DOM Text: Do Not Pre-Encode Before `textContent`

~~~javascript
function renderPlainText(host, rawText) {
  if (typeof rawText !== "string") {
    throw new TypeError("Expected string");
  }
  host.textContent = rawText;
}

renderPlainText(
  document.querySelector("#preview"),
  '<img src=x onerror=alert(1)>'
);
~~~

The string is inserted as a **text node**, creating no `img` element. This is the right defense when business logic needs **plain text**.

Anti-patterns:

~~~javascript
// Wrong for display: browser shows literal entities.
host.textContent = escapeHtmlText("<b>Xin chào</b>");

// Wrong for safety when rawText is unvetted.
host.innerHTML = rawText;
~~~

`element.innerText` works with rendered text yet differs in layout/visibility handling and can trigger layout; it is unnecessary merely for safety against HTML parsing. `textContent` or `replaceChildren(document.createTextNode(...))` is simpler for displaying text.

### An important exception for `textContent`

Do not conclude that assigning `textContent` is safe on **every element type**:

~~~javascript
const script = document.createElement("script");
script.textContent = userControlledJavaScript; // Code sink!
document.head.appendChild(script);             // Can execute.
~~~

For `style`, `textContent` can likewise create **CSS source**. The text-sink reasoning applies to **ordinary text-display elements**, not elements with executable/stylesheet semantics.

## 10. HTML Attributes: Identify the Attribute Name First, Then Encode the Value

Server-rendered example:

~~~html
<span title="USER_DESCRIPTION">Chi tiết</span>
~~~

Inside a **quoted attribute**, you must protect the quote character that could terminate the value as well as HTML special characters. If building HTML source strings, use an **attribute-context encoder** with proper guarantees; a general text encoder *that also escapes quotes* can cover a specific quoted textual attribute, yet must not be treated as a validator for arbitrary attribute names.

With DOM APIs:

~~~javascript
const span = document.createElement("span");
span.title = userDescription;
span.textContent = "Chi tiết";
~~~

`title` is a textual attribute. However:

- `setAttribute("onclick", raw)` places content into **event handler code**.
- `a.href = raw` places the value into a **URL navigation sink**.
- `element.style.cssText = raw` places the value into the **CSS parser**.

Hence a **safe insertion API** must match both **attribute name** and **value semantics**. If attribute names are user-selected, map an enum to an allowed set like `title`, `aria-label`; never accept raw `on*` or `style`.

## 11. URL Sinks: Component Encoding and Destination URL Validation

Suppose a user enters search string `a&b?c#d`. The input is treated as a **query value**, not URL source:

~~~javascript
function buildSearchUrl(rawQuery) {
  if (typeof rawQuery !== "string" || rawQuery.length > 200) {
    throw new TypeError("Invalid query");
  }
  const url = new URL("/search", "https://app.example.test");
  url.searchParams.set("q", rawQuery);
  return url;
}

const url = buildSearchUrl("a&b?c#d");
console.log(url.search); // ?q=a%26b%3Fc%23d
~~~

**Encode at the sink** here means using `URLSearchParams` when building the URL query component, rather than converting data into a percent-encoded string upon form input. If input has `&`, `#`, `?`, the URL builder keeps them inside the **value** instead of altering URL structure.

If the server generates HTML source:

~~~html
<a href="URL_BUILT_BY_BUILDER">View results</a>
~~~

the URL must still be **safely serialized into the quoted attribute**. This is a **nested context**: URL structure → HTML attribute. With DOM APIs:

~~~javascript
const link = document.createElement("a");
link.textContent = "View results";
link.href = url.href;
~~~

There is no need to HTML-escape `url.href` before assigning the property. **Yet the URL builder must still ensure the destination is valid.**

### Dynamic paths and authorized resources

~~~javascript
function documentDownloadHref(fileId) {
  if (typeof fileId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(fileId)) {
    throw new TypeError("Invalid file ID");
  }
  return "/files/" + encodeURIComponent(fileId) + "/download";
}
~~~

A properly formatted/URL-segment-safe ID does not mean permission to download the file. The backend must check principal, tenant, resource, and operation. Avoid using raw route strings as filesystem paths if possible; use server-issued IDs to look up authorized storage keys.

## 12. URL Scheme Is Validation, Not HTML Escaping

For a user-entered external link, even when properly HTML-escaped for an attribute:

~~~html
<a href="USER_URL">Website</a>
~~~

a URL with a **disallowed scheme** still carries distinct semantics. A policy like this is required:

~~~javascript
function approvedHttpsLink(rawUrl) {
  if (typeof rawUrl !== "string" ||
      rawUrl.length === 0 ||
      rawUrl.length > 2048) {
    throw new TypeError("Invalid URL");
  }
  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new TypeError("Malformed URL");
  }
  if (url.protocol !== "https:" ||
      url.username ||
      url.password) {
    throw new TypeError("URL not allowed");
  }
  return url.href;
}
~~~

This example illustrates an **HTTPS-only external link policy**, not an SSRF filter for a backend. If restricting to a set of hosts, compare hostnames against an approved exact host allowlist rather than `startsWith("https://example.test")`. If the server fetches the URL, add network egress restrictions, DNS/redirect/IP rules; HTTPS-only does not prevent SSRF against internal HTTPS endpoints.

**Protections at the two places have two distinct jobs:** checking where the URL is allowed to go (validation/policy), and placing the URL into DOM/HTML syntactically safely (safe sink/attribute serialization).

## 13. JavaScript Context: Do Not Build Code Strings from Data

A server-side template may have:

~~~html
<script>
  const userName = "USER_NAME";
</script>
~~~

This is an **HTML script raw-text context** containing a **JavaScript string literal**. If concatenating raw input:

~~~javascript
// WRONG: building JavaScript and HTML source from raw data.
const html =
  '<script>const userName = "' + rawName + '";</script>';
~~~

at least two parsers are involved: the HTML tokenizer and the JavaScript parser. Quotes, backslashes, line terminators, and `</script>` can alter syntax; **HTML text escaping alone is not JavaScript literal escaping**.

### Design to reduce nested languages

- Use external JS code and load data via JSON APIs.
- If SSR must pass initial state, use an **HTML-safe JSON serializer** inside a properly placed `<script type="application/json">` element.
- Client reads JSON and passes values into safe DOM sinks.
- Never insert raw input into `eval`, `new Function`, inline handlers, string timers, or JavaScript URLs.

### Do not embed data in event handler attributes

~~~html
<!-- Flawed design: HTML attribute contains JS source. -->
<button onclick="showUser(USER_JSON)">View</button>
~~~

Replace with:

~~~javascript
button.addEventListener("click", () => {
  showUser(userObject);
});
~~~

There is no need to construct a JavaScript literal string and place it in an attribute. That **eliminates a sink**, reducing the number of escaping mechanisms you have to prove.

## 14. JSON APIs and HTML-Embedded JSON Are Two Different Sinks

HTTP JSON response:

~~~http
Content-Type: application/json

{"message":"<strong>Chào bạn</strong>"}
~~~

When data is handled as JSON with the right content type, `<` does not automatically become an HTML tag. Use a serializer:

~~~javascript
res.json({ message: record.message });
~~~

Do not pre-encode `record.message` into HTML entities merely because the data might be displayed on the web. **Only the client knows the final sink**:

~~~javascript
const data = await response.json();
messageElement.textContent = data.message;
~~~

### However, JSON inside an HTML `script` differs

~~~html
<script type="application/json" id="initial-state">
  USER_SERIALIZED_JSON
</script>
~~~

Even with `type="application/json"`, the HTML tokenizer can still recognize a **literal closing script tag** inside a JSON string. `JSON.stringify` produces valid JSON grammar; it **does not protect the HTML raw-text boundary**.

Illustrative helper:

~~~javascript
function serializeForHtmlScript(rawData) {
  const json = JSON.stringify(rawData);
  if (typeof json !== "string") {
    throw new TypeError("Not a serializable JSON value");
  }

  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

const original = {
  text: "</script><b>test fixture</b>"
};
const serialized = serializeForHtmlScript(original);
console.log(JSON.parse(serialized).text === original.text); // true
~~~

`"\\u003c"` must produce a **literal backslash-u escape** in the serialized JSON, not the `<` character. The browser no longer sees literal `</script>` in source, while `JSON.parse` restores the original text verbatim.

**Do not put an HTML-escaped string like `&quot;` into script JSON and expect `JSON.parse` to work**. HTML character references are not decoded like text nodes inside script raw-text content. In real applications, prefer a **framework-specific, tested** helper designed for script data embedding.

## 15. CSS Sinks: Typed Properties Instead of Raw Stylesheet Text

If the UI only needs colors, choose a narrow value grammar:

~~~javascript
function requireHexColor(raw) {
  if (typeof raw !== "string" ||
      !/^#[0-9a-fA-F]{6}$/.test(raw)) {
    throw new TypeError("Invalid color");
  }
  return raw;
}

function renderLabelColor(label, rawColor) {
  label.style.color = requireHexColor(rawColor);
}
~~~

This is not **general CSS escaping for every context**. If a user controls raw strings in:

~~~javascript
element.style.cssText = userCss;
~~~

they can affect declaration lists, CSS functions, URL-bearing properties, and UI behavior depending on the engine. HTML text escaping **does not protect CSS grammar**.

### CSS values and CSS identifiers differ

`CSS.escape(id)` helps when placing a **CSS identifier** into a selector:

~~~javascript
const element = document.querySelector("#" + CSS.escape(rawId));
~~~

It is not a way to validate `color`, `background-image`, or `width`. If looking up solely by ID, `document.getElementById(rawId)` avoids constructing a CSS selector altogether.

For a user-selected class/color/font choice, it is better to map an enum → application-owned CSS classes/tokens; do not accept arbitrary stylesheet source unless required by the business.

## 16. SQL/Query Sinks: Parameterize at Query Construction Time

An API receives `searchTerm` from JSON and queries a database:

~~~javascript
// WRONG: raw value participates in SQL grammar.
const sql =
  "SELECT id FROM products WHERE name = '" +
  searchTerm +
  "'";
~~~

HTML-encoding input before running a query **is not a SQL injection defense**. Replace with **parameterization**:

~~~javascript
const result = await db.query(
  "SELECT id, name FROM products " +
  "WHERE tenant_id = $1 AND name = $2",
  [auth.tenantId, searchTerm]
);
~~~

Here there is **no HTML encoder**, because the target parser is SQL. Parameter binding separates values from SQL source; `tenant_id` from authenticated context protects **data scope**. Length limits, pagination, and rate limits remain separately required.

If `result.rows[0].name` is later rendered on the web, **that is a new sink**; use `textContent` or HTML template autoescaping. SQL parameter binding does not turn DB output into trusted HTML.

### Dynamic identifiers differ from parameter values

Drivers typically do not allow binding an arbitrary `ORDER BY columnName` as a value parameter. If the UI allows choosing a sort field:

~~~javascript
const SORT_COLUMNS = Object.freeze({
  newest: "created_at",
  name: "name"
});

const column = SORT_COLUMNS[userSortKey];
if (!Object.prototype.hasOwnProperty.call(
  SORT_COLUMNS, userSortKey
)) {
  throw new TypeError("Invalid sort option");
}

// column takes values exclusively from the code allowlist.
const sql =
  "SELECT id, name FROM products " +
  "WHERE tenant_id = $1 ORDER BY " + column;
~~~

**Limitation:** this snippet illustrates building SQL structure from an allowlist; it does not replace database-level authorization, limits, or overall query policies. Never concatenate raw column strings from requests.

## 17. OS Command Sinks: Argv Is Not an HTML String

A worker may need to invoke an image-processing tool. The `fileId` value is only used to look up an authorized file:

~~~text
fileId
 -> check principal/tenant
 -> look up server-owned storage path
 -> select fixed executable
 -> argv with structured flags/arguments
 -> sandbox + resource limits
~~~

Anti-pattern:

~~~javascript
// WRONG: building command source from raw filename.
exec("converter " + originalFileName + " output.png");
~~~

Closer to the proper boundary:

~~~javascript
import { execFile } from "node:child_process";

function runConverter(approvedInputPath, approvedOutputPath) {
  return execFile(
    "/usr/local/bin/converter",
    ["--input", approvedInputPath, "--output", approvedOutputPath],
    { shell: false, timeout: 3000 }
  );
}
~~~

`approvedInputPath`/`approvedOutputPath` must be generated within a **server-controlled workspace**, after authz and path policies; executable names and flags are illustrative and must be verified against the real CLI. `shell: false` does not prove the tool is free of **option injection**, nested parsers, or parser bugs. Do not HTML-escape argument values, since the target parser is not HTML.

## 18. NoSQL, LDAP, XPath, or Search DSL Sinks

A GraphQL/REST value may already have the right `String` type yet enter another parser downstream:

~~~text
REST JSON string
 -> server
 -> Mongo filter/aggregation
 -> search DSL
 -> LDAP filter
 -> XPath expression
~~~

Unsafe example if the client sends raw Mongo operators:

~~~javascript
// WRONG if rawFilter is an untrusted object containing operators.
await collection.find(rawFilter).toArray();
~~~

A better design accepts **typed allowed fields** and constructs the query structure on the server, with the tenant condition from context:

~~~javascript
const filter = { tenantId: auth.tenantId };
if (typeof input.status === "string" &&
    ALLOWED_STATUSES.has(input.status)) {
  filter.status = input.status;
}
const items = await collection
  .find(filter)
  .limit(50)
  .toArray();
~~~

LDAP and XPath have their own parameter/binding or query-builder APIs depending on the engine. Do not HTML-encode and concatenate into filter expressions; use **the grammar protection mechanism of the parser actually receiving the value**. If the business lets users write a DSL as a feature, restrict grammar/permissions and resource budgets.

## 19. Log Sinks: Structured Fields and Viewer-Side Escaping

A user-supplied record can contain newlines/control characters or HTML-looking text. When logging:

~~~javascript
logger.info({
  event: "comment_saved",
  userId: auth.userId,
  commentId,
  preview: note.slice(0, 120)
});
~~~

Structured logging and length caps prevent raw strings from looking like **multiple log records** or causing overload. A log aggregator must **serialize** fields per the actual log format.

If a dashboard displays log `preview`, there is an **HTML/DOM sink** again:

~~~javascript
logPreview.textContent = logEntry.preview;
~~~

Avoid the anti-pattern `logPreview.innerHTML = logEntry.preview` or concatenating raw fields into HTML templates. Passing through internal logging systems does not make logs trusted HTML. Do not log tokens/secrets or sensitive raw user data solely for rendering.

## 20. CSV/Spreadsheet Sinks: Serialization and Formula Semantics

A customer name:

~~~text
=SUM(1,1)
~~~

displays as text on the web, yet when exported to CSV and opened in a spreadsheet app, the leading character may be interpreted under **formula semantics** depending on the client/settings. CSV quoting handles delimiters/quotes/newlines; it **does not always disable formula evaluation**.

### Distinct defense layers

1. Generate CSV using a compliant CSV serializer, not by joining raw fields with commas.
2. Apply a **spreadsheet-safe cell policy** to strings that could be treated as formulas, tailored to supported clients.
3. Keep proper data types: an actual numeric field should use a numeric schema, not default to a raw string starting with `=`.
4. When exporting multiple formats, each formatter handles semantics for its format.
5. If a UI displays raw CSV contents on the web, use a **text sink** in the UI.

**Do not use HTML-escaped strings as CSV source data.** They do not protect formula semantics and alter displayed text. For files potentially containing formulas, control downloads, access permissions, and how spreadsheet apps consume them.

## 21. HTTP Header Sinks: Do Not Use an HTML Encoder for Filenames

When downloading a file:

~~~http
Content-Disposition: attachment; filename="report.csv"
~~~

If `displayName` has quotes, CR/LF, Unicode, or control characters, concatenating raw strings into headers can cause syntax errors or header splitting/log injection risks if the platform lacks controls.

~~~javascript
// WRONG: HTML entities are not Content-Disposition grammar.
const header =
  'attachment; filename="' + escapeHtmlText(displayName) + '"';
~~~

Solution: use the framework/library's **HTTP header builder**, handling both `filename` and `filename*` as needed, rejecting control chars, capping length, and setting headers after verifying download permissions. For file storage, store an **opaque storage key** separate from `displayName` so display data never determines paths.

In the web UI, the same `displayName` simply needs:

~~~javascript
fileNameElement.textContent = record.displayName;
~~~

Two output consumers use **two different representations from the same plain text**. This is a classic example of encoding at the sink.

## 22. HTML Sanitizers Are for Rich HTML, Not Text Encoders

If the business permits formatting such as **bold, lists, and links**, input is **no longer plain text**. It may be Markdown or an HTML fragment.

~~~text
Raw rich content
 -> Parser / structured document model
 -> Allowlist elements, attributes, URLs
 -> Approved HTML fragment
 -> HTML-rendering sink
~~~

### What to avoid

~~~javascript
// WRONG if rawHtml is user input.
container.innerHTML = rawHtml;

// Not a sanitizer:
container.innerHTML = rawHtml.replaceAll("<script>", "");
~~~

A sanitizer must be **HTML-aware**, handling browser parsing, namespaces, URL-bearing attributes, event handlers, markup nesting, and only truly allowed features. Use a maintained library with a policy matched to the exact API/version; never regex string replacement.

### Architectural pseudocode

~~~javascript
function renderRichHtml(target, rawHtml, sanitizer) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 50_000) {
    throw new TypeError("Invalid rich text");
  }

  const approved = sanitizer.sanitizeForRichText(rawHtml);
  // Only when the sanitizer genuinely enforces an allowlist:
  target.innerHTML = approved;
}
~~~

`sanitizeForRichText` is a **hypothetical interface**; it does not exist natively in the DOM or every library. With CSP Trusted Types on supporting browsers, return `TrustedHTML` through a policy that exclusively calls the approved sanitizer, never creating a trust-all policy that passes raw input.

### "Sanitize on save" or "sanitize on render"?

Either can be chosen per data contract, provided you **explicitly define the stored representation**:

- **Plain text**: do not HTML-encode on save; render as text at the sink.
- **Raw Markdown/rich source**: run parser/sanitizer when outputting HTML; re-evaluate policy when the renderer changes.
- **Stored sanitized HTML**: still bound to a policy/version and usable only at an **approved HTML fragment sink**. If HTML is later placed into a JavaScript string/attribute or mutated post-sanitization, the old policy no longer guarantees safety.

Naming a field `safeHtml` does not make it a **safe URL, safe CSS, or safe JavaScript**.

## 23. Framework Autoescaping Is Effectively Encoding at the Render Sink

Many frameworks automatically perform context-safe handling when placing data in ordinary positions:

~~~jsx
// React JSX: string is rendered as text, not HTML source.
function Note({ note }) {
  return <p>{note.body}</p>;
}
~~~

~~~vue
<template>
  <p>{{ note.body }}</p>
</template>
~~~

~~~handlebars
<p>{{body}}</p>
~~~

With HTML templates where **autoescaping is enabled**, the controller/model should supply **raw text**, and the template handles escaping in the right position. This avoids encoding prematurely in the business layer.

### Bypass APIs requiring dedicated review

| Framework/engine | Plain text binding | Raw HTML/bypass to watch out for |
|---|---|---|
| React | `{string}` in JSX | `dangerouslySetInnerHTML`, DOM ref `innerHTML` |
| Vue | `{{ value }}` | `v-html`, runtime template compilation |
| Angular | Text interpolation | `bypassSecurityTrustHtml`, native DOM sinks |
| Svelte | `{value}` | `{@html value}` |
| Handlebars | `{{value}}` | `{{{value}}}`, SafeString |
| Jinja2 | `{{ value }}` with HTML autoescape | `|safe`, autoescape disabled |
| Django templates | `{{ value }}` with autoescape | `safe`, autoescape off |
| Thymeleaf | `th:text` | `th:utext` |

A framework escaping HTML text **does not prove every URL/style/JS binding is safe**. Verify the version and semantics of each property/template engine. For URLs, scheme/host validation is still needed when constructing links.

## 24. Server-Side Rendering (SSR): Data Across Templates, Scripts, and Hydration

An SSR page may hold three versions of one field:

~~~html
<h1>DISPLAY_NAME_TEXT</h1>
<a href="PROFILE_URL">Profile</a>
<script type="application/json" id="state">INITIAL_STATE</script>
~~~

If the controller pre-encodes `displayName` once and feeds that string into all three places, there is no reason it would be right for every context.

### Separation of responsibilities

1. Controller/service returns **typed data** (`displayName: PlainText`, `profileId: OpaqueID`).
2. HTML template uses **text binding/HTML escaping** for `h1`.
3. URL builder builds the profile path from ID; template uses **safe attribute rendering** for `href`.
4. Initial state is serialized via an **HTML-safe JSON script data context**, avoiding raw `JSON.stringify` inside `<script>`.
5. Client hydrates/parses data and uses safe framework bindings; never decode HTML entities and insert into `innerHTML`.

Hydration can introduce a new dataflow loop: safe server rendering does not protect a `useEffect` or third-party library if the client subsequently uses `innerHTML`.

## 25. BFF, REST, and Microservices: Do Not Label Data "Escaped" Across Services

A system spanning browser → BFF → GraphQL → database → email worker:

~~~mermaid
flowchart LR
    A["Browser/API caller"] --> B["BFF"]
    B --> C["GraphQL resolver"]
    C --> D["Database"]
    D --> E["Email worker"]
    D --> F["Admin UI"]
    E --> G["HTML email"]
    F --> H["DOM text/link/rich HTML"]
~~~

An anti-pattern is an API returning:

~~~json
{
  "displayNameHtmlSafe": "&lt;Minh&gt;",
  "website": "https://example.test",
  "commentHtmlSafe": "&lt;b&gt;Hi&lt;/b&gt;"
}
~~~

The field name `HtmlSafe` describes **only one representation**, not suitability across all sinks. An email worker may need HTML text escaping, the UI may need `textContent`, a mobile app needs the raw Unicode string, and a PDF exporter needs a different renderer.

### Resilient data contract

~~~json
{
  "displayName": "<Minh>",
  "websiteUrl": "https://example.test",
  "commentText": "<b>Hi</b>"
}
~~~

The API uses a JSON serializer; each client/worker applies its own output policy. Consumers requiring rich HTML text must receive a **separate typed rich-content field** rather than silently upgrading `commentText` into HTML.

## 26. "Decode Then Validate" Differs from "Validate Then Decode"

Example of a percent-encoded URL value or a record containing HTML entities:

~~~text
%2e%2e%2f
&lt;script&gt;
~~~

These strings are **text**, and may be decoded differently by a URL router, framework, HTML parser, or application helper.

### Ordering error

~~~text
Validation(rawText)
  -> decodeURIComponent(rawText)
  -> use altered result in file path/query/URL
~~~

If validation assumed the data contained no `/`, a percent-encoded slash can change structure **after** validation. Every transformation can produce new data carrying special syntax for the next sink.

### Safe principles

1. Define **which boundary owns decoding** and how many times each data type is decoded.
2. Validate the **canonical, decoded representation** at the proper layer before using it as a path/identifier/URL.
3. Do not perform arbitrary double-decoding or allow two proxies/frameworks to interpret paths differently.
4. For HTML output, never HTML-decode an already-escaped string and pass it into `innerHTML`.
5. If the framework automatically decodes body/query, application validation must inspect **the value provided by the framework**, not a raw version from elsewhere.

**Canonicalization** serves consistency and validation, not **contextual encoding at output sinks**. Each parser decodes differently; do not use a single global encode/decode pass for everything.

## 27. Double Encoding: A Symptom of Placing the Encoder at the Wrong Layer

Input:

~~~text
<i>Lan & Bình</i>
~~~

HTML-encoded once:

~~~text
&lt;i&gt;Lan &amp; Bình&lt;/i&gt;
~~~

Encoded a second time:

~~~text
&amp;lt;i&amp;gt;Lan &amp;amp; Bình&amp;lt;/i&amp;gt;
~~~

If the UI displays `&lt;i&gt;` instead of `<i>`, the cause is usually **encoding before the sink or encoding multiple times**. Do not fix it by "decoding once to look nice" and feeding it into an HTML parser. Identify whether the incoming data is **plain text or an HTML fragment** and move encoding to the right consumer.

### Limits of an "idempotent encoder"

An ordinary HTML escape function should not be expected to be **idempotent**: running it twice on an already-escaped string escapes `&` again. Instead of writing heuristics like "skip encoding if `&lt;` is present," manage **typed data/representations** explicitly and encode **once at the right sink**.

## 28. Unicode: Accurate Data and Output-Safe Are Independent Properties

A username with Vietnamese diacritics, emojis, combining marks, or RTL characters:

~~~text
Nguyễn Lan 🌿
~~~

must be preserved in a representation meaningful to the business. There is no reason to turn every Unicode character into HTML entities or ASCII escapes upon storage. Browsers/template renderers can display Unicode as text when using the right encoding/charset.

Issues to address separately:

- **UTF-8/charset handling** across HTTP, storage, and templates.
- Unicode normalization/case folding if business logic compares IDs/usernames.
- Confusable characters/homoglyphs to prevent display name spoofing.
- Directionality controls in the UI when mixing multilingual text.
- Length limits measured in bytes/code points/graphemes depending on the field.

**HTML output encoding does not solve all Unicode spoofing**; conversely, normalization applied to identifiers does not make text safe when passed into an HTML parser.

## 29. Type-Oriented Thinking: Do Not Treat Every Value Merely as `string`

Once a field crosses multiple services, type `string` conveys too little meaning: `commentText`, `websiteUrl`, `approvedHtml`, and `fileId` are all strings yet carry different permissions and parsers.

A useful convention:

~~~text
PlainText             -> safe DOM text / HTML text template
OpaqueResourceId      -> lookup + authorization, never raw path
ApprovedExternalUrl   -> safe URL property, scheme/host policy
ApprovedColorToken    -> style.color / CSS class
ApprovedRichHtml      -> trusted HTML fragment sink, exact policy/version
SqlBoundValue         -> DB parameter binding, never concatenated into SQL source
~~~

This does not require a separate class for every field. You can use DTO schemas, TypeScript branded types, module-scoped constructors, or a render service with a narrow API.

### Illustrative narrow render API

~~~javascript
function renderTitle(host, title) {
  if (typeof title !== "string") {
    throw new TypeError("Title must be text");
  }
  host.textContent = title;
}

function renderExternalLink(anchor, url, label) {
  anchor.href = approvedHttpsLink(url);
  anchor.textContent = label;
  anchor.rel = "noopener noreferrer";
}

function renderColor(label, color) {
  label.style.color = requireHexColor(color);
}
~~~

There is no `renderWhateverAsSafeString` function, avoiding reducing context-specific requirements to a global `isSafe: true` flag across the codebase.

### Do not trust a `{ value: ... }` object solely by shape

A TypeScript codebase with an `ApprovedUrl` type helps the compiler warn, yet **runtime JavaScript or JSON can forge a structurally matching object**. Trusted wrappers must be constructed by vetted code and never bypassed when data arrives from the network, storage, or queues.

## 30. API Design: Separate Permitted Render Entrypoints

Instead of a generic render function:

~~~javascript
// WRONG: flag controls using HTML parser without a clear contract.
function render(host, value, isHtml) {
  host.innerHTML = isHtml ? value : escapeHtmlText(value);
}
~~~

The function above always routes data through `innerHTML` and lets callers decide when it is "trusted." If a caller gets `isHtml` wrong, raw data enters the parser.

Separate-API design:

~~~javascript
function setPlainText(host, rawText) {
  if (typeof rawText !== "string") {
    throw new TypeError("Expected plain text");
  }
  host.textContent = rawText;
}

function setApprovedRichHtml(host, value, sanitizer) {
  if (typeof value !== "string") {
    throw new TypeError("Expected rich text source");
  }
  // Sanitizer must be a reviewed HTML-aware implementation.
  host.innerHTML = sanitizer.toApprovedHtml(value);
}
~~~

`toApprovedHtml` is an illustrative interface, **not a universal API across all sanitizers**. With Trusted Types, the rich HTML flow can return `TrustedHTML` instead of a string, provided the policy genuinely invokes the sanitizer.

### Why not simply name it `safeHtml`?

A string that is HTML text-escaped is safe only when parsed as **HTML text**. A string sanitized as an HTML fragment may be rendered only under the **HTML fragment policy**. Passing that same string into JavaScript source or a CSS declaration renders the `safeHtml` label meaningless.

## 31. One Piece of Data Used in Two Sinks in the Same Component

Example UI with two positions:

~~~html
<h2>USER_NAME</h2>
<a href="USER_WEBSITE">Website</a>
~~~

Do not write:

~~~javascript
// WRONG: same encoder for text and URL.
const html =
  "<h2>" + escapeHtmlText(userName) + "</h2>" +
  '<a href="' + escapeHtmlText(website) + '">Website</a>';
~~~

The `h2` portion may be escaped properly for HTML text syntax, yet the `website` link still needs a URL scheme/host/destination policy. DOM design:

~~~javascript
function renderProfile(host, profile) {
  const title = document.createElement("h2");
  title.textContent = profile.displayName;

  const link = document.createElement("a");
  link.textContent = "Website";
  link.href = approvedHttpsLink(profile.websiteUrl);
  link.rel = "noopener noreferrer";

  host.replaceChildren(title, link);
}
~~~

**We do not need to "encode as much as possible"**; we need to **never mistake where interpretation is permitted**. Data remains unchanged in the model and passes through two specialized APIs.

## 32. Hidden Sinks in Third-Party Components

`innerHTML` does not always live inside the application team's code. A widget might accept:

~~~javascript
thirdPartyChart.setTooltipContent(record.description);
markdownRenderer.render(record.markdown);
tableWidget.setCellHtml(record.name);
~~~

An API named `setTooltipContent` might use `textContent`, build a DOM subtree, or use `innerHTML`. You cannot infer from the name alone. When choosing dependencies:

1. Determine the **data contract**: text or HTML markup?
2. Inspect the implementation/docs/version of the library in use.
3. If the library supports callbacks returning DOM nodes, prefer **text node construction** over raw HTML strings.
4. If HTML input is unavoidable, choose an HTML-aware sanitizer and specific output policy.
5. If the library uses template expressions or `eval`, treat it as an **execution sink**, not merely UI text.
6. Maintain regression tests after every version upgrade.

### Example callback building a node instead of HTML source

~~~javascript
function makeTooltipNode(description) {
  const span = document.createElement("span");
  span.className = "tooltip-text";
  span.textContent = description;
  return span;
}
~~~

If the widget only accepts an HTML string, understand its contract and limits rather than converting raw data to HTML and trusting the library to escape it.

## 33. Async Workers: Old Data Can Reach New Sinks

A system accepts `ticket.description`, stores it in the DB, and the next day generates an email and a CSV report:

~~~text
Ticket API
 -> validate + store plain text
 -> queue event with ticket ID
 -> email worker -> HTML email template
 -> reporting worker -> CSV serializer
 -> admin web -> DOM text
~~~

**Second-order injection** occurs when data seen as harmless on ingest becomes syntax at a later consumer. To prevent this:

- Queues should carry **resource IDs** and operation types rather than free-form HTML source strings.
- Workers look up data under the current principal/tenant/permissions.
- At the email sink, use HTML template autoescaping and URL policies.
- At the CSV sink, use a spreadsheet-safe cell policy and CSV serializer.
- At the admin dashboard, use DOM text or an approved rich HTML renderer.
- Never mark a record as "trusted output" simply because it was rendered on another screen previously.

### When permissions change between enqueue and run

If a user loses read access to a document after a job is enqueued, the worker must not use an admin service account to email unauthorized content just because the task ID exists. **Encoding at the sink does not replace authorization when releasing data.**

## 34. SSR Streaming, Partial Templates, and Split Boundaries

Some servers render HTML in streaming chunks. User data can be inserted at different times, even across split fragments:

~~~text
Chunk 1: <div title="
Chunk 2: USER_DATA
Chunk 3: ">...</div>
~~~

If a consumer encodes for HTML text instead of the **currently open quoted attribute context**, quote boundaries can break. Therefore:

1. Use a template engine/compiler **aware of the entire output context**.
2. Never let a service return a raw HTML fragment when callers do not know whether it enters text/attribute/script.
3. Never "pre-encode" in a producer service and let consumer services concatenate arbitrarily.
4. Maintain a **type contract per fragment**, such as plain text, sanitized HTML fragment, or URL.
5. Test output after the **browser parses the full response**, not just inspecting individual chunk strings independently.

In streaming SSR, a chunk temporarily having an unclosed quote/tag is not a vulnerability by itself; the risk lies in how untrusted data is appended to **parser state** and in layers losing context information.

## 35. Taint Analysis: Tracing Dataflow to Real Sinks

In code review or static analysis, mark sources and sinks:

~~~text
Source: req.query.name
  -> normalizeName(...)
  -> customerRepo.save(...)
  -> customerRepo.get(...)
  -> renderAdminCustomer(...)
  -> element.innerHTML = customer.name
     ^^^ HTML parsing sink
~~~

If a reviewer only greps for `req.query.name` or checks only ingress validation, they can miss **stored XSS** several hops downstream.

### Analysis workflow

1. **Sources:** request/user-generated text, webhooks, file metadata, DB/queue records, AI output.
2. **Transforms:** trims, decoders, normalizers, serializations, string concatenations, template helpers.
3. **Context changes:** JSON → HTML, URL → HTML attribute, Markdown → HTML, plain text → SQL/CLI, CSV → spreadsheet.
4. **Sinks:** DOM `innerHTML`, dangerous URLs, script, CSS, SQL strings, OS commands, response headers, CSV cells.
5. **Guards:** authorization, validation, trusted builders, context encoders, sanitizers, parameterized APIs.
6. **Evidence:** source code paths and tests confirming the guard sits **before the actual sink**.

### On "sanitizers" in static analysis

Do not configure static analysis tools to treat `escapeHtmlText` as a **global** sanitizer. It is meaningful only in the HTML text context. If the result goes through `decodeEntities` or into URL/SQL/JS, flag the **context switch** and re-evaluate the data.

## 36. Function and Variable Names Do Not Prove Data Is Safe

Names like these carry zero guarantees without verifying their implementations:

~~~javascript
const safeString = raw;
const sanitized = raw.replace("<script>", "");
const trustedUrl = "https://" + rawHost;
const secureHtml = escapeHtmlText(raw);
~~~

- `safeString` is just a name.
- `replace("<script>", "")` is not an HTML parser/sanitizer.
- `"https://" + rawHost` still does not validate host/URL parser semantics.
- `secureHtml`, even if properly HTML-text-escaped, is safe **only in the HTML text context**, not inside scripts or URLs.

### Code review principle

Do not ask "has the value been sanitized?"; ask:

> "Which parser will it enter; which API/context guard is used, at which line of code, and is there any transformation after the guard?"

This answer must trace a **concrete data path**, not merely assert broadly that the backend validated input.

## 37. CSP and Trusted Types: Supplemental Defense Close to HTML/DOM Sinks

An application can deploy a **Content Security Policy** to restrict inline scripts and sources, combined with **Trusted Types** on supporting browsers to govern certain DOM injection sinks.

Conceptual CSP example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REQUEST_NONCE'; object-src 'none'; base-uri 'self'
~~~

`REQUEST_NONCE` is a placeholder: a real system must generate a sufficiently random, fresh nonce per response and configure it accurately for permitted scripts. Never copy a placeholder as a fixed nonce.

### What these layers cannot replace

- HTML text still needs safe text rendering.
- URL destinations and attributes still need appropriate policies.
- Rich HTML still needs a sanitizer.
- SQL/OS/NoSQL still need parser-specific defenses.
- Users still need authorization to read data.

Trusted Types helps restrict certain string-to-DOM sinks, yet **does not sanitize automatically**. A policy can create `TrustedHTML` from a verified sanitizer; a policy returning raw user HTML merely turns a bug into an unsafe "trusted" value. Browser support and CSP enforcement must be verified in the actual target environment.

## 38. Testing Strategy: Verify Both Accurate Display and Zero Side Effects

A test asserting only the string `"&lt;...&gt;"` can **miss the actual sink issue**. For example, HTML source may be properly escaped yet a client script decodes it and calls `innerHTML`, or a URL attribute may contain a disallowed scheme.

Split tests into tiers:

| Tier | Verifies | Limitation |
|---|---|---|
| **Unit encoding** | Exact characters/representation for one context | Does not simulate browser DOM/authorization |
| **Component DOM** | No extra DOM nodes/handlers created from plain text | May not check server/DB |
| **Integration source→sink** | Data flows through API/storage/renderer to the right sink | Needs full fixtures and permissions |
| **Browser E2E** | HTML parser, DOM, event behavior, CSP | Runs in an actual supporting browser |
| **Downstream query tests** | SQL/CLI/NoSQL receive proper parameters/argv | Does not prove all authz/resource limits |
| **Authorization tests** | Unauthorized data is never read/displayed/exported | Must test data access, not just DOM |

An input **containing a valid `<`** must not be corrupted merely to pass security tests. The right criterion is **accurate content display without unintended parser interpretation**.

## 39. Node.js Unit Tests: Encode HTML Source at the Sink

Assuming `escapeHtmlText` and `renderCommentHtml` from Section 8 are exported from the application module:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("HTML source string escapes plain-text comment", () => {
  const raw = '<strong title="a&b">Lan</strong>';
  const html = renderCommentHtml(raw);

  assert.equal(
    html,
    "<p>&lt;strong title=&quot;a&amp;b&quot;&gt;" +
      "Lan&lt;/strong&gt;</p>"
  );
  assert.equal(html.includes("<strong"), false);
});

test("ampersand must be escaped before other characters", () => {
  assert.equal(escapeHtmlText("a&b"), "a&amp;b");
  assert.equal(escapeHtmlText("&lt;"), "&amp;lt;");
});

test("HTML encoder does not coerce arbitrary objects to text", () => {
  for (const value of [null, 42, false, {}, []]) {
    assert.throws(() => escapeHtmlText(value), TypeError);
  }
});
~~~

These tests verify **HTML text source escaping**, not authorizing use of that function as a URL validator or JavaScript string encoder. Add browser DOM tests at actual rendering sites.

### Testing double encoding as a data bug

~~~javascript
test("pre-encoded value differs from the canonical text", () => {
  const source = "<i>Mai</i>";
  const htmlEncoded = escapeHtmlText(source);
  const twice = escapeHtmlText(htmlEncoded);

  assert.equal(htmlEncoded, "&lt;i&gt;Mai&lt;/i&gt;");
  assert.equal(twice, "&amp;lt;i&amp;gt;Mai&amp;lt;/i&amp;gt;");
  assert.notEqual(twice, htmlEncoded);
});
~~~

This test shows encoding is **not idempotent**. Do not use it as a reason to write a "smart decoder" to strip encoding; store canonical data and encode at the consumer.

## 40. DOM Tests: Same Text, Two Sinks Yield Different Results

Example running in a configured browser or `jsdom`:

~~~javascript
const host = document.createElement("div");
const raw = '<b title="fixture">Chào bạn</b>';

host.textContent = raw;
console.assert(host.textContent === raw);
console.assert(host.querySelector("b") === null);

// Use a separate host solely to observe parser behavior.
const parserHost = document.createElement("div");
parserHost.innerHTML = raw;
console.assert(parserHost.querySelector("b") !== null);
~~~

In the example, `innerHTML` creates a `b` node without running malicious code. **That demonstrates different sink behaviors**, not a recommendation to use `innerHTML` for rendering user input.

### Standalone test for `textContent`

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("safe text sink does not create HTML elements", () => {
  const element = document.createElement("div");
  const raw = '<img src="invalid" onerror="alert(1)">';

  element.textContent = raw;
  assert.equal(element.textContent, raw);
  assert.equal(element.querySelectorAll("img").length, 0);
  assert.equal(element.childNodes.length, 1);
  assert.equal(element.firstChild.nodeType, Node.TEXT_NODE);
});
~~~

This test requires a DOM environment (browser/jsdom); bare Node.js `node:test` does not have `document`. For browser E2E, test the actual page/route where the application consumes the data.

## 41. Unit Tests: URL Policy Must Not Be Replaced by HTML Escaping

Example with `approvedHttpsLink`, `buildSearchUrl`, and `documentDownloadHref`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("HTTPS link policy rejects unwanted schemes", () => {
  assert.equal(
    approvedHttpsLink("https://example.test/docs"),
    "https://example.test/docs"
  );

  for (const invalid of [
    "javascript:alert(1)",
    "data:text/html,fixture",
    "file:///etc/hosts",
    "http://example.test/docs",
    "https://user:pass@example.test/",
    "/relative/path",
    "",
    null
  ]) {
    assert.throws(() => approvedHttpsLink(invalid));
  }
});

test("search URL builder keeps raw text in one parameter", () => {
  const value = 'a&b?c#d "test"';
  const url = buildSearchUrl(value);

  assert.equal(url.pathname, "/search");
  assert.equal(url.searchParams.get("q"), value);
  assert.equal([...url.searchParams.keys()].length, 1);
});

test("file route accepts opaque IDs but not traversal strings", () => {
  assert.equal(
    documentDownloadHref("file_42"),
    "/files/file_42/download"
  );
  for (const raw of [
    "../secret", "..", "a/b", "a%2Fb", "", null
  ]) {
    assert.throws(() => documentDownloadHref(raw));
  }
});
~~~

**Limitation:** an HTTPS link can still point to a phishing site or a domain not permitted by the product; if the app requires a trusted host allowlist, add dedicated policies and tests. If the server fetches the URL, SSRF controls are needed; encoding at the link sink does not replace network authorization.

## 42. Unit Tests: JSON HTML-Safe Script Data Round Trip

Assuming `serializeForHtmlScript` from Section 14:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("script JSON serialization does not expose closing tag", () => {
  const raw = {
    text: "</script><b>example</b>",
    quote: "O'Neil",
    unicode: "\u2028\u2029"
  };

  const serialized = serializeForHtmlScript(raw);

  assert.equal(serialized.includes("<"), false);
  assert.equal(serialized.toLowerCase().includes("</script"), false);
  assert.equal(serialized.includes("\u2028"), false);
  assert.equal(serialized.includes("\u2029"), false);
  assert.deepEqual(JSON.parse(serialized), raw);
});

test("script JSON serializer rejects undefined top level", () => {
  assert.throws(() => serializeForHtmlScript(undefined), TypeError);
});
~~~

With `<script type="application/json">`, include a **browser integration test** verifying the HTML parser does not break the element. A JSON round-trip test verifies only the serializer; a browser test proves embedding into HTML source creates no unintended tags.

### JSON responses do not need the script serializer blindly

If data is returned over HTTP `Content-Type: application/json`, the JSON serializer is the right mechanism. If a client then renders a JSON value using `innerHTML`, the server having used an HTML-safe script serializer **does not turn every JSON value into safe HTML**. At the client sink, pick `textContent` or an approved rich HTML policy.

## 43. Integration Test: SQL Binding and Rendering Text

An integration test following the chain:

~~~text
POST comment
 -> validate plain text
 -> save raw text via SQL bound parameter
 -> GET comment as JSON
 -> render textContent
~~~

Assertions:

1. DB layer receives `comment` via a **bound parameter**, without concatenating raw text into SQL.
2. DB stores the exact original string (no HTML entities stored).
3. GET API returns `application/json` with `comment` restored accurately.
4. Frontend receives JSON and uses `textContent`, creating no HTML elements from text.
5. Another tenant's user cannot retrieve the comment at the API at all, regardless of safe UI rendering.

### Parameterized query spy example

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("database stores unescaped text as a bound value", async () => {
  let captured;
  const db = {
    query: async (sql, args) => {
      captured = { sql, args };
      return { rowCount: 1 };
    }
  };

  const raw = "O'Neil <b>test</b> & QA";
  await db.query(
    "INSERT INTO comments (tenant_id, body) VALUES ($1, $2)",
    ["tenant-A", raw]
  );

  assert.equal(captured.sql.includes(raw), false);
  assert.deepEqual(captured.args, ["tenant-A", raw]);
});
~~~

This tests only **how the driver is invoked**, not proving that a service authenticates `tenant-A` itself; in a real application, tenant must come from authenticated context. A true integration test must run through the repository/service under test and check permissions across different tenants, not just invoke a mock `db.query` directly.

## 44. Playwright E2E: Stored Text Must Reach the Right Browser Sink

Example using `@playwright/test`; the first test demonstrates DOM behavior with an isolated fixture:

~~~javascript
import { test, expect } from "@playwright/test";

test("a stored-looking string remains text", async ({ page }) => {
  await page.setContent('<div id="comment"></div>');
  const source = '<img src="invalid" onerror="alert(1)">';

  await page.locator("#comment").evaluate((host, raw) => {
    host.textContent = raw;
  }, source);

  await expect(page.locator("#comment")).toHaveText(source);
  await expect(page.locator("#comment img")).toHaveCount(0);
  await expect(page.locator("#comment script")).toHaveCount(0);
});

test("link label stays text and destination is a URL", async ({ page }) => {
  await page.setContent('<div id="host"></div>');

  await page.locator("#host").evaluate((host) => {
    const link = document.createElement("a");
    link.textContent = "<b>Profile</b>";
    link.href = "https://example.test/profile";
    host.appendChild(link);
  });

  await expect(page.locator("#host a")).toHaveText("<b>Profile</b>");
  await expect(page.locator("#host b")).toHaveCount(0);
});
~~~

### More important E2E scenario than isolated fixtures

For the real product:

1. Log in to tenant A with a test account.
2. Create a comment through the authorized API using a string containing HTML-looking text.
3. Read the comment back via API: the returned value **remains unchanged**.
4. Open the comment in the user page, admin dashboard, and preview dialog.
5. Verify **no HTML nodes/handlers are created** when the field is plain text.
6. Open email preview and CSV export fixtures: each output follows its dedicated policy.
7. Log in to tenant B: must not receive tenant A's data even via the API.

Never run harmful payloads or operations against production. Assertions on DOM structure and server calls using team-owned fixtures suffice to prove rendering boundaries.

## 45. "Encode at the Sink" Test Matrix

The table below uses **harmless test inputs in an authorized environment**. Expectations must be evaluated per **data type and sink**, not a single escaping scheme.

| ID | Data path or sink | Expectation |
|---|---|---|
| ES-01 | Plain text `<b>` → DB | DB stores meaningful original data |
| ES-02 | Plain text DB → JSON API | JSON serializer preserves exact string |
| ES-03 | JSON API → DOM `textContent` | Displays `<b>` as text, spawns no elements |
| ES-04 | Plain text → HTML template text | Autoescaped in template, creates no markup |
| ES-05 | Plain text → HTML source string | HTML text encoder protects `&`, `<` |
| ES-06 | HTML-encoded input → `textContent` | Test catches double-encoded UI |
| ES-07 | Text encoded once → encoded again | Test catches wrong representation |
| ES-08 | Text → direct `innerHTML` | Code path disallowed or replaced with safe alternative |
| ES-09 | `textContent` of `script` → attached to DOM | Not mistaken for a text-display sink |
| ES-10 | `textContent` of `style` | Not mistaken for a plain text display sink |
| ES-11 | Quoted `title` attribute with quotes | Does not break out of attribute |
| ES-12 | Unquoted HTML attribute with whitespace | User values not placed in unquoted contexts |
| ES-13 | User selects attribute name `onclick` | Rejected by exact allowlist |
| ES-14 | Dynamic tag name from user | Enum/component allowlist |
| ES-15 | Search text with `&`, `?`, `#` → URL query | Single query parameter with exact value |
| ES-16 | URL path segment containing `/` or `..` | Rejected per ID grammar |
| ES-17 | Valid file ID belonging to another tenant | Server authz denies |
| ES-18 | Valid `https:` external URL | Permitted by link policy |
| ES-19 | `javascript:` external URL | Rejected by scheme policy |
| ES-20 | `data:` external URL | Rejected if unsupported by product |
| ES-21 | External URL with username/password | Rejected per illustrative policy |
| ES-22 | Trusted-prefix lookalike host URL | Cannot bypass exact hostname allowlist |
| ES-23 | Server fetches internal HTTPS | SSRF controls block unless authorized |
| ES-24 | URL inside HTML `href` | URL policy + quoted attribute serialization |
| ES-25 | URL inside `srcset` | Handle multi-candidate grammar separately |
| ES-26 | User input in inline `onclick` | Sink eliminated, switched to listener |
| ES-27 | User input in JavaScript source string | No source concatenation, pass data separately |
| ES-28 | JSON HTTP response with `</script>` | Valid JSON; consumer renders text |
| ES-29 | JSON embedded in HTML `script` | HTML-safe JSON serializer protects closing tag |
| ES-30 | HTML-escaped JSON inside `script` | Test catches broken `JSON.parse`/representation |
| ES-31 | JSON script value parsed then put into `innerHTML` | Blocked at the new sink |
| ES-32 | CSS `color` with valid hex | Accepted by typed property/allowlist |
| ES-33 | CSS `color` with extra declarations | Rejected |
| ES-34 | Raw `style.cssText` from user | Rejected or replaced with typed properties |
| ES-35 | Dynamic CSS identifier | `CSS.escape` or DOM lookup without selector |
| ES-36 | User input → SQL query | Bind parameters, no SQL source concatenation |
| ES-37 | SQL result → web | Still requires DOM/text-safe handling |
| ES-38 | Dynamic sort column → SQL | Server-owned identifier allowlist |
| ES-39 | Raw NoSQL operators from JSON | Object not passed directly into query |
| ES-40 | User string → command line | No shell concatenation; argv/CLI policy |
| ES-41 | Raw filename → `Content-Disposition` | HTTP header serializer, not HTML encoding |
| ES-42 | Filename containing CRLF | Rejected/serialized, no header splitting |
| ES-43 | Formula-like CSV cell | Spreadsheet-safe policy per target clients |
| ES-44 | Log message containing CRLF | Structured, bounded logging |
| ES-45 | Log DB field → admin UI | HTML text sink/autoescape |
| ES-46 | Raw Markdown → HTML renderer | Disable/sanitize raw HTML per policy |
| ES-47 | Disallowed Markdown link URL | URL scheme policy |
| ES-48 | Valid rich HTML with `strong` | Markup kept if in allowlist |
| ES-49 | Rich HTML with event handler | Sanitizer strips handler |
| ES-50 | Sanitized rich HTML then concatenated raw markup | Catch post-sanitizer bypass |
| ES-51 | Approved HTML fragment → JavaScript source | Do not reuse trust across contexts |
| ES-52 | React JSX plain text | Creates no markup from string |
| ES-53 | React `dangerouslySetInnerHTML` | Used only in reviewed rich HTML flows |
| ES-54 | Vue `v-html` | Sanitizer/allowlist before sink |
| ES-55 | Jinja2 `|safe` with raw text | Must not bypass |
| ES-56 | SSR stream split inside HTML attribute value | Template preserves context across chunks |
| ES-57 | URI decode after validation | Revalidate transformed value before sink |
| ES-58 | HTML entity decode then `innerHTML` | Never use on plain text |
| ES-59 | Stored comment from legacy version → admin | Use safe sink per current policy |
| ES-60 | Queue record → HTML email | Email template autoescape, resource authz |
| ES-61 | Queue record → CSV export | CSV-specific cell policy, not HTML encoding |
| ES-62 | Third-party tooltip API taking string | Verify whether API uses text or HTML sink |
| ES-63 | Sanitized rich text → link destination | Check `href` scheme/host policy |
| ES-64 | CSP disallows inline scripts | Browser enforcement as configured |
| ES-65 | Trusted Types trust-all policy | Rejected in review |
| ES-66 | User B views Tenant A record | Denied before read/render despite valid HTML escaping |
| ES-67 | Unicode/emoji plain text → multiple outputs | Renders accurately without double encoding |
| ES-68 | Data passed through multiple serializers/deserializers | Verify round-trip and context at new consumer |
| ES-69 | Error message containing HTML-looking text | Error UI displays as text |
| ES-70 | Fallback renderer when rich text sanitizer errors | Fail closed, never fall back to raw `innerHTML` |

### Assertions must reflect the principles

- **Data is preserved:** plain text retains `<`, quotes, `&`, and Unicode as sourced, unless intentionally disallowed by business validation.
- **No grammar injection:** browser spawns no new nodes/handlers; database receives bound values; shell receives no raw command source.
- **Protected at the right consumer:** the same record renders across web/JSON/email/CSV without reusing an HTML-escaped field.
- **No privilege bypass:** unauthorized tenant/role data never reaches output despite safe rendering.
- **No dangerous fallback:** if URL/sanitizer/validator fails, never silently fall back to a raw sink.

## 46. Common Misconceptions

| Misconception | Reason | Correction |
|---|---|---|
| "Encode as early as possible" | Context unknown, breaks data model | Encode at sink, validate early per schema |
| "DB stores `&lt;` so no XSS" | UI might decode and re-parse | Store text; render via safe sink |
| "One HTML escape works everywhere" | URL/JS/CSS/SQL have different grammars | Context-specific API |
| "`textContent` is always safe on every element" | `script`/`style` have code/CSS semantics | Use only on ordinary text elements |
| "`innerHTML = escapeHtmlText(raw)` is always good" | May work for HTML text but invokes parser needlessly | `textContent` |
| "`setAttribute` never executes" | Event handlers/URL/style attributes have special semantics | Name allowlist + sink policy |
| "HTML escaping turns a URL into a trusted link" | Scheme/destination remain dangerous | URL parser + policy |
| "`encodeURIComponent` replaces path authorization" | ID can still point to wrong resource | Opaque ID + server authz |
| "`JSON.stringify` is an HTML script sanitizer" | `</script>` at HTML parser boundary | HTML-safe JSON serializer |
| "`&quot;` suffices for JS strings" | HTML entities differ from JS literal grammar | Do not generate inline JS code |
| "`CSS.escape` works for all CSS" | Designed for CSS identifiers | Property-specific policy |
| "SQL parameterization protects HTML output" | Returned data can still be markup | Encode at browser/template sink |
| "HTML encoding prevents SQL injection" | SQL parser has its own grammar | Prepared statements/parameters |
| "NoSQL filter JSON is data so skip checking" | Operators have their own syntax | Typed fields/query builder |
| "`SafeString` means sanitized" | Many engines merely skip escaping | Construct from approved policy |
| "One generic `sanitize` helper suffices" | Ignores parser context | Typed helper with explicit contract |
| "Markdown has no HTML injection" | Renderers have raw HTML/link features | Restrict renderer + sanitize |
| "Data from DB is trusted HTML" | Passing storage does not change control | Recheck at consumer |
| "Sanitized last year stays valid forever" | Policies/browsers/libraries change | Version/review/revalidate |
| "Encode in repository and return `safeHtml`" | Other API consumers have different contexts | Repository returns typed canonical data |
| "URL percent decode after validation is fine" | Transformed string has new syntax | Decode at right layer, revalidate |
| "Double encoding only affects aesthetics" | Devs may decode/bypass to fix it | Fix data flow, test sink |
| "HTML snapshot proves no XSS" | Browser parsing/DOM mutation can differ | E2E DOM assertions |
| "CSP replaces contextual encoding" | CSP does not fix data/sink bugs | Defense in depth |
| "Trusted Types returning raw string is secure" | Trust-all policy legitimizes unsafe input | Real sanitizer + policy review |
| "Output encoding confirms read permissions" | Encoding is not authorization | Check field/resource/tenant scope |

## 47. Code Review Checklist: Is the Encoder Truly at the Sink?

### A. Sources, data types, and context changes

1. Does data originate from user, URL, database, queue, file, partner, or AI/tool output?
2. Who can modify the data at any point in time?
3. Is it **plain text, raw rich source, sanitized HTML, URL, ID, CSS token, binary data**, or a query parameter?
4. Is data stored literally or per clear data contract, without being HTML-escaped solely for DB storage?
5. Does any layer automatically decode/normalize? Is decode/validate order explicitly defined?
6. Does data move from JSON to HTML, HTML to JS, URL to file path, or text to SQL/CSV?
7. Does a new consumer reuse a field previously assumed "safe" in an older context?
8. Are legacy/queue data treated as untrusted at new sinks?

### B. DOM/HTML output sinks

9. For plain text, are `textContent`, text nodes, or template text interpolation used?
10. Is `textContent` ever applied to `script`/`style` elements?
11. Are `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write` used with user content?
12. When constructing HTML source, is the encoder chosen **based on actual insertion position**?
13. Are HTML attributes quoted around values with quotes escaped?
14. Can input determine raw tag names or attribute names?
15. Are event handler attributes or dynamic code URLs stripped?
16. Is autoescaping enabled for the exact template/file type and parser context?
17. Does the controller pre-encode data so the framework escapes it a second time?
18. Are there workarounds decoding entities and passing to `innerHTML` to fix UI display?

### C. URL, script, CSS, and nested contexts

19. Are URL query/path values built with a component-aware URL API?
20. Do `href`, `src`, `formaction`, and `srcset` have dedicated scheme/destination policies?
21. If the server fetches URLs, are SSRF/redirect/egress policies enforced?
22. Do URL path IDs have a narrow schema and server resource authorization?
23. Is user input concatenated into JavaScript source, inline handlers, or `eval`?
24. Does JSON inside HTML `script` use HTML-safe JSON serialization?
25. Are literal closing script sequences and JSON round-trips tested?
26. After `JSON.parse`, does the client render data via safe DOM APIs?
27. Is raw CSS or dynamic property naming prohibited/allowlisted properly?
28. Is `CSS.escape` (identifier) confused with CSS property value policies?
29. Do SSR/streaming templates maintain parser state across fragments?

### D. Frameworks, rich content, and libraries

30. Are bypasses like `dangerouslySetInnerHTML`, `v-html`, `{@html}`, triple mustache, `|safe`, or `th:utext` present?
31. Do those bypass points genuinely invoke an approved sanitizer with an explicit policy?
32. Does the sanitizer operate per the **actual API/version**, not a guessed configuration?
33. Are strings concatenated, DOM mutated, or data decoded **after sanitization**?
34. Does the Markdown renderer restrict raw HTML and URL schemes?
35. Do third-party charts/editors/tooltips use HTML parsing sinks internally?
36. If outputting uploaded SVG/HTML/iframes, are sandboxing or media-specific policies in place?
37. Do Trusted Types policies genuinely sanitize rather than creating trust-all wrappers?

### E. Non-HTML sinks and permissions

38. Do database queries use prepared statements/bind parameters rather than HTML encoding?
39. For NoSQL/LDAP/XPath/search DSLs, are grammar-appropriate builders/bindings used?
40. Do OS commands avoid shell strings and use argv/executable policies?
41. Are HTTP headers built by header serializers rather than HTML entity encoding?
42. Does CSV export have both a serializer and formula-safe cell policies where needed?
43. Do logs use structured fields, length caps, and text rendering in viewers?
44. Does HTML email have context escaping separate from email headers/plain text?
45. Is field/resource/tenant authorization enforced **before reading and outputting data**?
46. Are resource/time/response-size budgets applied to large outputs and workers?

### F. Tests and operations

47. Do unit tests verify exact representation without double encoding?
48. Do browser/DOM tests verify no HTML elements/handlers are created from plain text?
49. Do URL tests cover `javascript:`, `data:`, wrong hosts, encoded separators, and credentials?
50. Do JSON script tests check both the HTML parser boundary and round-trips?
51. Are there cross-consumer tests for web/JSON/email/CSV using the same record?
52. Do tests catch decoding/sanitization bypasses at later steps?
53. Are **stored data** and legacy records tested after migrations?
54. Do tests cover object/field/tenant authorization, not just XSS?
55. Do tests prove invalid input is rejected **before side effects**?
56. When changing sanitizer/template/framework versions, do regression tests cover affected sinks?
57. When a policy check fails, does it **fail closed** instead of falling back to raw HTML/SQL/URL?
58. Do logs/metrics avoid raw PII and unbounded-cardinality data?

**Checklist conclusion:** correct code must answer **source → transformations → consumer → parser/sink → guard → tests**. "Already escaped" is not proof unless you state **escaped for which grammar, at which position**.

## 48. Comprehensive Scenario: Multi-Tenant Ticket SaaS with Multiple Outputs

A customer support system has these features:

- Create tickets with `title`, `note`, `contactWebsite`, `labelColor`.
- Store tickets in a database and let staff view them on an admin dashboard.
- Send HTML notification emails for new tickets.
- Export tickets to CSV and download attached files.
- Run a worker generating scheduled reports per tenant.

A customer may enter:

~~~json
{
  "title": "Lỗi <thanh toán> & phụ phí",
  "note": "Nhờ kiểm tra <b>trước 16:00</b>",
  "contactWebsite": "https://docs.example.test/search?q=fee%26tax",
  "labelColor": "warning"
}
~~~

### Flawed legacy design

~~~javascript
// WRONG: pre-encodes some fields early, then concatenates raw fields at other sinks.
async function createTicket(body, repo) {
  return repo.insert({
    title: escapeHtmlText(body.title),
    note: escapeHtmlText(body.note),
    contactWebsite: body.contactWebsite,
    labelColor: body.labelColor
  });
}

function ticketCardHtml(ticket) {
  return (
    "<h3>" + ticket.title + "</h3>" +
    '<a href="' + ticket.contactWebsite + '">Website</a>' +
    '<div style="' + ticket.labelColor + '">' +
    ticket.note + "</div>"
  );
}
~~~

The flaws extend beyond an unescaped `<`:

1. `title`/`note` are **HTML-encoded on save**, causing double encoding in text frameworks or altering CSV contents.
2. `contactWebsite` acts as a **URL destination**, needing a URL policy rather than just HTML escaping.
3. `labelColor` is used as a raw CSS declaration; business logic only needs a **class enum**.
4. The same ticket renders in **admin web, HTML email, JSON, CSV**, yet the repo returns ambiguous "HTML-safe" fields.
5. `ticketId` or `tenantId` is no proof of permission; every consumer/worker must check resource authorization.

### Replacement typed-data contract

~~~json
{
  "ticketId": "ticket_73d2",
  "tenantId": "tenant-A",
  "title": "Lỗi <thanh toán> & phụ phí",
  "noteText": "Nhờ kiểm tra <b>trước 16:00</b>",
  "contactWebsite": "https://docs.example.test/search?q=fee%26tax",
  "labelColor": "warning"
}
~~~

In practice, `tenantId` belongs to **server-side metadata from authenticated context**, never accepted from clients to access out-of-scope data. Plain text `title`/`noteText` are stored verbatim in the DB; `contactWebsite` is validated against URL scheme/host policies on acceptance and rechecked at use if policy changes. `labelColor` belongs to an exact enum.

### Ticket ingestion API

~~~javascript
const LABEL_COLORS = new Set([
  "default", "warning", "success"
]);

function requirePlainText(raw, maxLength) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > maxLength) {
    throw new TypeError("Invalid text");
  }
  return raw;
}

function parseNewTicket(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new TypeError("Expected object");
  }

  const title = requirePlainText(body.title, 120);
  const noteText = requirePlainText(body.note, 4000);
  const websiteUrl = approvedHttpsLink(body.contactWebsite);

  if (typeof body.labelColor !== "string" ||
      !LABEL_COLORS.has(body.labelColor)) {
    throw new TypeError("Invalid label color");
  }

  return {
    title,
    noteText,
    websiteUrl,
    labelColor: body.labelColor
  };
}
~~~

In a production API, add strict JSON body-size/schema/unknown-fields policies and product-specific input validation. `approvedHttpsLink` was defined in Section 12 and in this example allows any HTTPS host; if restricting to specific partners, add a hostname allowlist.

### Store in DB without HTML encoding

~~~javascript
async function createTicket(principal, rawBody, services) {
  if (!principal?.tenantId) {
    throw new Error("Unauthenticated");
  }

  const input = parseNewTicket(rawBody);
  const ticket = await services.tickets.createForTenant({
    tenantId: principal.tenantId,
    actorId: principal.userId,
    title: input.title,
    noteText: input.noteText,
    websiteUrl: input.websiteUrl,
    labelColor: input.labelColor
  });

  return {
    ticketId: ticket.id,
    status: "created"
  };
}
~~~

`services.tickets.createForTenant` is a **hypothetical interface** and must enforce tenant scope, SQL parameter binding, and business permissions in the data layer. Never pass raw client HTML into SQL source or store "HTML safe" strings.

### Render browser DOM

~~~javascript
const LABEL_CLASSES = Object.freeze({
  default: "label-default",
  warning: "label-warning",
  success: "label-success"
});

function renderTicketSummary(host, ticket) {
  const cls = LABEL_CLASSES[ticket.labelColor];
  if (!cls || !Object.prototype.hasOwnProperty.call(
    LABEL_CLASSES, ticket.labelColor
  )) {
    throw new TypeError("Unsupported label");
  }

  const title = document.createElement("h3");
  title.textContent = ticket.title;

  const note = document.createElement("p");
  note.textContent = ticket.noteText;

  const link = document.createElement("a");
  link.href = approvedHttpsLink(ticket.websiteUrl);
  link.textContent = "Website";
  link.rel = "noopener noreferrer";

  const label = document.createElement("span");
  label.className = cls;
  label.textContent = "Status";

  host.replaceChildren(title, note, link, label);
}
~~~

This is one **consumer**. Other consumers require their own sinks:

- **Email HTML:** template engine HTML-escapes `title`/`noteText` in exact text positions, validates `websiteUrl`, and quotes/serializes `href`.
- **REST JSON:** JSON serializer returns data literally, never reusing HTML-escaped text from email.
- **CSV:** CSV serializer and spreadsheet-safe cell policy, keeping names/notes accurate when opened.
- **Attachment download:** file ID checked for permissions, `Content-Disposition` built via header builder, never using raw filenames as paths.
- **Report worker:** rechecks tenant/resource permissions and quotas when the job executes, never bypassing with admin service credentials.

### System test cases

1. Ticket title containing `<`, `&`, quotes, or Unicode is stored and returned via JSON **verbatim**.
2. Web UI uses text nodes: creates no `b`, `script`, or `img` from `noteText`.
3. Email HTML encodes text while links use validated URLs + attribute-safe rendering.
4. Website URLs with unsafe schemes or out-of-policy hosts are rejected.
5. `labelColor` is an enum, creating no arbitrary CSS declarations.
6. CSV exporter enforces its own formula-safe policy without using HTML entities.
7. File download builder produces no header splitting from display filenames.
8. Stored tickets from legacy versions are never rendered via raw `innerHTML`.
9. Tenant B clients cannot read tenant A's tickets even by guessing valid IDs.
10. Workers retried after permission changes still enforce authorization.
11. SSR initial data uses HTML-safe JSON serialization if embedded in `script`.
12. Browser tests verify DOM structure and accurate text display, not just HTML snapshots.
13. No generic helper takes `isSafe=true` and bypasses all sinks.
14. When sanitizers (for other rich-content fields) error, the app **fails closed** instead of using raw HTML.
15. Metrics/logs contain no raw PII or unbounded user text.

### Completion criteria

A solution is sound when **a record is preserved in its exact data form in storage**, and every consumer has **sink-specific serialization** alongside permission checks. Merely adding `escapeHtmlText` before saving or at the BFF layer without checking URL/CSV/headers/DOM leaves the problem unsolved.

## 49. Self-Check Questions

1. How do **source**, **transformation**, **storage**, and **sink** differ?
2. Why does a record stored in a database not automatically become trusted HTML?
3. What problem does the **encode at the sink** principle solve?
4. Does encoding at the sink mean postponing **all validation** until render time?
5. Why does HTML-encoding on input and saving to DB usually corrupt data contracts?
6. When is an HTML text encoder needed versus simply `textContent`?
7. Why can pre-encoding and then assigning `textContent` make the UI display literal `&lt;`?
8. Why is `textContent` of a `script` element not an ordinary text sink?
9. Do HTML text and quoted HTML attributes share identical escaping rules?
10. Is `setAttribute` always safe when the attribute name is `onclick` or `href`?
11. When a user selects a dynamic attribute name, how should it be handled?
12. Why does URL query data need `URLSearchParams`/URL component encoding?
13. Why does HTML-escaping a URL not block a `javascript:` destination?
14. Why can checking HTTPS alone be insufficient for backend URL fetches?
15. Does URL encoding replace resource authorization for a file ID?
16. Which nested parsers are involved in JavaScript source inside `<script>`?
17. Why is `JSON.stringify` alone insufficient to embed JSON inside an HTML script?
18. Why is `</script>` inside JSON text an **HTML parser** problem?
19. What is the purpose of `"\\u003c"` in an HTML-safe JSON serializer?
20. After `JSON.parse`, can an arbitrary string be placed into `innerHTML`?
21. Why should inline event handlers containing user JSON be avoided?
22. How does a CSS `color` value differ from a CSS selector identifier?
23. Can `CSS.escape` replace a policy for `style.cssText`?
24. Why are SQL prepared statements suited to data values rather than HTML escaping?
25. When a database returns data from a prepared query, does the UI still need context-safe rendering?
26. Should dynamic SQL identifiers use parameter binding or allowlists?
27. Why do NoSQL operators in raw JSON filters still require separate validation?
28. When a filename enters an OS command, what mechanism replaces HTML escaping?
29. Why must HTTP `Content-Disposition` use a header serializer?
30. Does CSV serialization automatically prevent spreadsheet formula evaluation?
31. How can a log message containing newlines affect log storage/viewers?
32. How does Markdown rendered to HTML create a new trust boundary?
33. How does a rich HTML sanitizer differ from HTML text encoding?
34. If sanitized HTML is placed inside a JavaScript string, do its guarantees still hold?
35. Where do framework text interpolations in React/Vue/Handlebars place the encoder?
36. Why must raw HTML bypass APIs be reviewed differently from text bindings?
37. In SSR, why might the same field need three different serializations?
38. Can client hydration cause DOM XSS even if initial SSR output was safe?
39. Why must streaming HTML chunks retain context across attributes/text/scripts?
40. What can `decodeURIComponent` alter after validating a path string?
41. Why is an ordinary HTML encoder not idempotent?
42. How do you avoid double encoding without writing a heuristic "smart decoder"?
43. Is a string named `safeHtml` safe when placed into URL/CSS/SQL?
44. Which context bugs do narrow data types or render APIs prevent?
45. Why does a method name `setTooltipContent` not prove a third-party widget uses a text sink?
46. When a worker re-runs a job after the user lost permissions, what must be checked besides encoding?
47. Which steps from input to sink must taint analysis track?
48. Do CSP and Trusted Types replace contextual encoding/authorization?
49. Which test proves an HTML-looking string stays text rather than becoming DOM markup?
50. Why must **browser DOM** be tested rather than only HTML source snapshots?
51. When the same ticket is exported to web/JSON/email/CSV, where should encoding occur?
52. If a sanitizer errors, why is falling back to raw `innerHTML` wrong?
53. May a properly formatted resource ID belonging to another tenant be rendered?
54. If a fix only adds `escapeHtmlText` in the repository, which sinks remain unprotected?

## Conclusion

**Encode at the sink** is the principle of defending the boundary between **data** and the **language/interpreter at the point where data is used**. Input can be validated and canonicalized per business rules early, yet **must not be HTML-encoded before the consumer is known**. Plain-text data should be kept literally in databases, queues, and JSON; when rendered as HTML text, use template autoescaping; when setting DOM text, use `textContent`; when building URLs, use component-aware builders plus scheme/destination policies; when setting CSS, use property/enum allowlists; when calling SQL/NoSQL/OS/LDAP/XPath, use parser-appropriate bindings/structured APIs. Rich HTML needs a dedicated sanitizer and policy, not HTML text escaping.

When **one value has multiple outputs**, each consumer must choose the guard matching its real sink. Never reuse a string marked `safe` for HTML text in CSS, URLs, or JavaScript; never double-encode, and never decode after validation while skipping re-evaluation of the boundary. Across SSR, browser hydration, third-party components, email workers, and legacy data, trace **source → transforms → storage → output context → sink**, not merely the initial request handler. Encoding also does not replace **authorization**: before outputting data, the system must verify user/tenant/field permissions and appropriate resource limits.

Proof of a sound implementation is not "an escape function was called," but that **data is preserved accurately, disclosed only to authorized principals, and cannot become unintended syntax or side effects at the actual sink**. Verification combines **unit tests for serialization, integration tests for dataflow and permissions, browser DOM/E2E tests, and downstream parser tests**. That is why encoding **in the right place, for the right context** is far more resilient than encoding **early and generically**.
