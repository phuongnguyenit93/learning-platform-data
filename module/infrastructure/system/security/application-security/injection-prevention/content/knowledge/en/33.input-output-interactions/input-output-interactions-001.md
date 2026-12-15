# Validation Does Not Replace Encoding

## Learning Objectives

After this lesson, you can:

- Distinguish **input validation** (verifying that data conforms to the business contract) from **contextual output encoding** (representing data so it does not become syntax at the output destination).
- Explain why input that has already been validated, character-allowlisted, or normalized can still cause **HTML injection/XSS, URL injection, SQL/NoSQL injection, command/argument injection, LDAP/XPath injection, or CSV formula injection** if passed into a sink through an inappropriate API.
- Identify **source → transformation → sink → parser** and determine the exact context: HTML text, HTML attribute, URL component, JavaScript literal, CSS, HTTP header, JSON body, SQL value/identifier, CLI argument, and spreadsheet cell.
- Distinguish **encoding**, **escaping**, **serialization**, **parameter binding**, **sanitization**, and **authorization**; do not treat them as different names for a single mechanism.
- Avoid **encoding too early**, **double encoding**, decoding after validation, and reusing a "cleaned" string across multiple contexts.
- Design safe output with DOM APIs (`textContent`, controlled `setAttribute`, `URL`), template autoescaping, React, JSON serializers, and prepared statements.
- Write tests proving that data remains **text at the sink**, is not interpreted as structure by the browser/DB/shell, and preserves the functionality of valid input.

This lesson belongs to the **Input and output relationship** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module explores injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax; its scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-specific defenses. This lesson focuses on the relationship between **input acceptance conditions** and **how that input is used/output**. `SPECIAL_NOTE` is passed as empty, with no additional conditions.

## 1. The same string can be safe here and dangerous elsewhere

A user enters a product name:

~~~text
Áo thun "Classic" <Mùa hè>
~~~

This name can be completely valid from a business standpoint: it contains Unicode characters, double quotes, and angle brackets. The application does not need to ban all punctuation just because the string might reach HTML.

If the web page does the following:

~~~js
// UNSAFE: data is concatenated into HTML source.
container.innerHTML = "<h2>" + productName + "</h2>";
~~~

then the browser may treat the special characters as markup, no longer merely as the product name.

If a text API is used:

~~~js
const heading = document.createElement("h2");
heading.textContent = productName;
container.appendChild(heading);
~~~

the browser receives a text node. There is no need to alter the product name or strip all special punctuation.

**Key takeaway:** Validation answers "is this product name valid?", while the rendering method answers "is the browser allowed to interpret that name as HTML?". Those are two different questions.

## 2. Definition of input validation

**Input validation** is the process of confirming whether a value satisfies the **data and business contract** at the input boundary or at the time of use.

For example, a `productName` field may require:

- Data type is a string, not an object/list.
- Non-empty after whitespace handling according to policy.
- Length limit measured in characters or UTF-8 bytes.
- Valid Unicode, with a clear normalization rule.
- No control characters unsupported by the business domain.
- No duplicate name under a uniqueness constraint if products require it.
- The caller has permission to create/edit this product.

Validation may **reject**, **intentionally normalize**, or **convert to a stronger data type**. However, it must not conclude that the string is "safe everywhere."

For example:

~~~js
function validateProductName(value) {
  if (typeof value !== "string") {
    throw new Error("Expected text");
  }

  const normalized = value.normalize("NFC").trim();

  if (normalized.length < 1 || normalized.length > 120 ||
      /[\u0000-\u001F\u007F]/u.test(normalized)) {
    throw new Error("Invalid product name");
  }

  return normalized;
}
~~~

This function enforces an illustrative contract. **It does not HTML-escape, URL-encode, SQL-escape, or make a shell command invocation safe**.

## 3. Definition of contextual output encoding

**Contextual output encoding** is representing the special characters of a value so that when the value is placed into a **target grammar**, the parser interprets it as **data**, not as a delimiter or control syntax.

For example, with HTML text:

~~~text
Original data:
  Áo <Classic> & Friends

Data represented in HTML source:
  Áo &lt;Classic&gt; &amp; Friends
~~~

But if the string goes into:

~~~text
HTML attribute value
URL query parameter
JavaScript string literal
CSS property value
SQL query parameter
OS process argv
CSV spreadsheet cell
~~~

then **the appropriate mechanism can be completely different**. HTML entity encoding does not automatically protect SQL. URL percent encoding does not automatically protect HTML. `JSON.stringify` is not a sufficient solution for every position in an HTML page.

In many cases, the best approach is not writing a custom escape function yourself, but using a **typed API**: DOM text node, SQL parameter binding, URL builder, JSON serializer, HTTP header builder, or CSV writer.

## 4. Diagram: validation and encoding at two boundaries

~~~mermaid
flowchart TD
  S["Untrusted source: HTTP, DB, queue, partner, LLM"] --> P["Parse according to protocol"]
  P --> V["Validate type, length, schema, domain"]
  V --> A["Authorize principal/resource/action"]
  A --> D["Keep data as values"]
  D --> X{"Which sink does the data go to?"}
  X -->|"DOM text"| H["textContent / HTML autoescape"]
  X -->|"URL"| U["URL builder + scheme/origin policy"]
  X -->|"SQL"| Q["Bound query parameters"]
  X -->|"JSON"| J["JSON serializer"]
  X -->|"CLI"| C["argv array + fixed executable/options"]
  X -->|"CSV"| F["CSV writer + spreadsheet-text policy"]
  X -->|"HTML-rich"| R["Trusted sanitizer + controlled rendering"]
  V -. "Does not prove safe for all sinks" .-> X
~~~

The important point is that **every time a value changes context**, the system must re-evaluate how it is passed into the new parser. A string validated at the HTTP boundary may be stored in a database, returned via GraphQL, passed into React, exported to CSV, and sent in an HTTP header. The same value has **multiple sinks**.

## 5. Source, transformation, sink, and parser

| Role | Example | Security question |
| --- | --- | --- |
| **Source** | Form, URL param, webhook, DB record, queue message | Who controls the bytes? |
| **Transform** | URL decode, Unicode normalize, trim, cast, concatenate | Does the value change semantics? |
| **Validation** | String length, enum, schema, allowlist | Does the value match the contract? |
| **Authorization** | Principal, tenant, resource, action | Does the caller have permission? |
| **Sink** | `innerHTML`, SQL driver, `href`, process execution, CSV export | Which API receives the data? |
| **Parser** | Browser HTML parser, SQL parser, shell, CSS parser, spreadsheet | Which syntax has special meaning? |
| **Protection** | DOM APIs, context encoder, parameter, sanitizer | How are data and syntax separated properly? |

**Do not permanently label a value as "trusted"** just because it has passed through a database, cache, or a validation step. An attacker-supplied value remains attacker-controlled data when passed into a parser at a later step.

## 6. Why "alphanumeric only" is not a general strategy

A regex such as:

~~~js
/^[a-zA-Z0-9]+$/
~~~

may be valid for an **opaque machine identifier** but is unsuitable for usernames, international full names, addresses, product descriptions, or Markdown content.

Problems with banning all special characters:

- Breaks legitimate data and user experience.
- Does not solve authorization, SQL structure, URL schemes, or unsafe DOM APIs.
- Easily bypassed by Unicode normalization or downstream transformations.
- Creates a false sense that data has been "cleaned."
- Some sinks accept dangerous syntax **without punctuation** (for example, a URL scheme or a valid option name under another API).
- An alphanumeric-only ID can still reference another tenant's resource.

**Validate according to business rules**, while separating data from syntax according to the sink. A strict character allowlist can be used when the business contract genuinely requires it, but that is not a reason to skip output encoding.

## 7. When can validation be very strict?

Some fields only have a finite set of values:

~~~json
{
  "sort": "PRICE_ASC",
  "pageSize": 20
}
~~~

The schema can require:

~~~text
sort ∈ {PRICE_ASC, PRICE_DESC, NEWEST}
1 <= pageSize <= 100
~~~

If the code uses the `PRICE_ASC` enum to select **a fixed SQL fragment** written by the developer, the allowlist is governing the choice of SQL **structure**. For `pageSize`, use a typed integer and a bound value.

~~~js
const SORT_SQL = Object.freeze({
  PRICE_ASC: "p.price_cents ASC",
  PRICE_DESC: "p.price_cents DESC",
  NEWEST: "p.created_at DESC"
});

function orderBy(sort) {
  if (!Object.hasOwn(SORT_SQL, sort)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[sort];
}
~~~

In this case, validation/allowlisting plays a critical role because **SQL identifiers/keywords generally cannot be parameterized like values**. However, you cannot infer from this that a free-form content field can be concatenated raw into HTML or SQL without the appropriate output/sink mechanism.

## 8. HTML text context

Data placed between two HTML tags must be **text**, not HTML source.

Wrong:

~~~js
box.innerHTML = "<p>" + reviewText + "</p>";
~~~

Right approach:

~~~js
const p = document.createElement("p");
p.textContent = reviewText;
box.appendChild(p);
~~~

With server-side templates, use the framework's **autoescape** in HTML text positions:

~~~html
<p>{{ reviewText }}</p>
~~~

The example above is only safe when the template engine **actually has HTML autoescaping enabled** for `{{ ... }}`. Do not assume all template engines or syntaxes behave the same. Some engines have raw/unescaped output syntax; avoid using it with untrusted data.

If you must construct HTML source manually, an HTML text encoder must minimally escape context-specific special characters such as `&` and `<`; `>` is often escaped as well for easier verification. However, **DOM APIs/template autoescape** reduce the surface area introduced by writing custom encoders.

## 9. HTML attribute context differs from HTML text context

Example of building an attribute via concatenation:

~~~js
// Unsafe: string interpolation into HTML source.
box.innerHTML =
  '<input value="' + inputValue + '">';
~~~

The `"` character can terminate a quoted attribute. If an attribute is unquoted, whitespace and other delimiters become significant.

Preferred approach:

~~~js
const input = document.createElement("input");
input.type = "text";
input.value = inputValue;
box.appendChild(input);
~~~

Or in a template that autoescapes a **quoted attribute**:

~~~html
<input type="text" value="{{ inputValue }}">
~~~

Distinguish among:

- **Normal data attribute** such as `title`, `aria-label`, `data-description`: DOM APIs/HTML attribute encoding is appropriate.
- **URL-bearing attribute** such as `href`, `src`, `formaction`: must also check URL scheme/origin.
- **Event-handler attribute** such as `onclick`: is JavaScript source, **do not use untrusted strings**.
- **Style attribute**: passes data into CSS grammar; requires typed/style APIs and allowlists.

**Attribute encoding does not turn a `javascript:` value into a safe URL**. It may not break out of quotes, yet it still carries dangerous semantics where the browser navigates.

## 10. Do not place untrusted input in inline event handlers

Wrong:

~~~html
<button onclick="showMessage('{{ message }}')">
  Open
</button>
~~~

Even if `message` is HTML-escaped as an attribute, the browser may **decode HTML entities** before the JavaScript engine parses the inline handler content. This is a **nested context** (HTML attribute → JavaScript source), easily broken by using the wrong encoder or decoding at a subsequent layer.

Use event listeners and pass data through runtime values:

~~~js
const button = document.querySelector("#openMessage");

button.addEventListener("click", () => {
  showMessage(message);
});
~~~

Here `message` is a JS string value, not compiled source code.

Similarly, avoid:

- Building `javascript:` URLs from input.
- Attaching untrusted content to `onerror`, `onload`, or `on*` attributes.
- Using `eval`, `new Function`, or string-based timers for user content.
- Writing raw data into `<script>` via HTML interpolation.

**There is no practical reason to use an inline event handler as a container for untrusted text** when the event listener API is available.

## 11. URL component encoding differs from URL policy

A search parameter:

~~~text
Báo cáo & thuế
~~~

When building a URL query, do not concatenate raw:

~~~js
// Wrong: value can alter the query string structure.
const href = "/search?q=" + rawSearch;
~~~

Use a URL builder:

~~~js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", rawSearch);
link.href = url.pathname + url.search;
~~~

`URLSearchParams` serializes data as a query parameter instead of letting `&` or `=` inside the value turn into delimiters.

However, with a full URL supplied by the client:

~~~text
javascript:...
https://untrusted.example.test/path
~~~

**URL encoding does not verify scheme, host, origin, redirect target, or SSRF policy**. You must parse the URL and check an allowlist per use case: `https:`, trusted hosts, protocol restrictions, credentials, ports, redirects, and IP ranges (for server-side fetches). Do not use `encodeURIComponent` as the sole defense against open redirects or `javascript:` schemes.

## 12. JavaScript literals in HTML: serialization has an outer HTML layer

An anti-pattern:

~~~html
<script>
  const profileName = "{{ profileName }}";
</script>
~~~

HTML autoescaping is typically designed for **HTML text/attributes**, not by default for **JavaScript literals**. Even when JSON-serializing an object, placing it directly inside an HTML `<script>` element still exposes **script element closing syntax** to the HTML parser; JS string grammar does not completely control the HTML parser.

Preferred design approach:

1. Do not embed untrusted values into inline scripts if avoidable.
2. Transfer data via an HTTP JSON endpoint and `fetch()`/client state.
3. If bootstrapping data in HTML is needed, use a **dedicated framework helper** with encoding for both HTML and script embedding, such as escaping `<` to a Unicode escape so the HTML parser does not see a script end tag.
4. Set an appropriate CSP to reduce impact if XSS occurs; do not use CSP to replace context encoding.
5. Do not use `eval` or `new Function` on a JSON response.

Example of safe communication over the network:

~~~js
const response = await fetch("/api/profile", {
  credentials: "same-origin"
});

if (!response.ok) throw new Error("Profile request failed");

const profile = await response.json();
document.querySelector("#profileName").textContent =
  profile.displayName;
~~~

**`JSON.parse`/`response.json` turns bytes into data**; `textContent` keeps the data as text when entering the DOM. Both steps are equally important.

## 13. JSON serialization: JSON data and HTML embedding differ

When an API returns JSON separately:

~~~js
app.get("/api/profile", (req, res) => {
  const data = {
    displayName: profile.displayName
  };

  res.type("application/json");
  res.json(data);
});
~~~

The framework JSON serializer escapes quotes, backslashes, and control characters according to JSON syntax. The client uses `response.json()` to parse the data. However, two points must be distinguished:

- **JSON syntax safety** does not equate to **HTML/DOM safety** after parsing. Assigning `data.displayName` to `innerHTML` is still unsafe.
- **JSON embedded directly inside an HTML script element** is not the same as an `application/json` response. The HTML parser can still recognize element opening/closing delimiters before the JavaScript parser processes the string.

If bootstrapping JSON in HTML is necessary, use a framework utility designed to serialize properly for the **script HTML context** and covered by tests. Avoid manual concatenation:

~~~js
// UNSAFE if object contains untrusted text.
const html = "<script>window.DATA = " +
  JSON.stringify(data) + "</script>";
~~~

Do not assume `JSON.stringify` suffices to protect every way of embedding JSON in HTML source. For separate API responses, set the proper `Content-Type` and do not try to turn a JSON response into executable JavaScript.

## 14. CSS context must not be handled with an HTML encoder

CSS values have their own semantics, such as URL functions, identifiers, strings, declarations, and selectors. A snippet like:

~~~js
// Do not build style source from an arbitrary string.
element.setAttribute("style", rawStyle);
~~~

allows the caller to control multiple CSS declarations, which can expose/distort the UI, create overlays, or affect URL-bearing CSS values depending on the situation.

If the business logic only needs colors from a finite set:

~~~js
const THEMES = Object.freeze({
  light: "theme-light",
  dark: "theme-dark",
  contrast: "theme-contrast"
});

function setTheme(element, themeKey) {
  if (!Object.hasOwn(THEMES, themeKey)) {
    throw new Error("Unsupported theme");
  }

  element.className = THEMES[themeKey];
}
~~~

For typed values, use the DOM/CSSOM API:

~~~js
function setProgress(element, percentage) {
  if (!Number.isFinite(percentage) ||
      percentage < 0 || percentage > 100) {
    throw new Error("Invalid percentage");
  }

  element.style.width = percentage + "%";
}
~~~

`CSS.escape()` is designed for **CSS identifiers** such as selector names, not as a universal sanitizer for arbitrary declarations, URLs, or `style` strings. **HTML escaping does not replace CSS policy**.

## 15. React/JSX: safe text rendering does not mean every prop is safe

React normally escapes text interpolations:

~~~jsx
function Review({review}) {
  return <p>{review.text}</p>;
}
~~~

The data appears as text; it does not become HTML source. However:

~~~jsx
function ReviewHtml({review}) {
  return (
    <div
      dangerouslySetInnerHTML={{__html: review.html}}
    />
  );
}
~~~

switches to a sink that accepts HTML source. If the content is user-supplied rich HTML, a reputable HTML sanitizer and a policy tailored to the use case are required. **Input validation `typeof html === "string"` does nothing at this sink**.

Props also differ:

- `{value}` inside a text node: the rendering engine treats it as text.
- `href={url}`: requires checking the appropriate URL scheme/target.
- `style={{width: numericWidth}}`: typed properties are preferable to a string style source.
- `onClick={handler}`: the handler is a code-owned function, not a raw code string.
- `dangerouslySetInnerHTML`: requires a rich content policy.
- Third-party components: check whether they use raw DOM HTML sinks internally.

**Framework autoescaping is a defense layer for the contexts it controls**, and does not allow omitting all validation, URL policies, and component reviews.

## 16. Template engines: autoescape must actually be enabled and match the context

Example of Jinja2 with HTML autoescaping configured:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True
    )
)

template = env.from_string(
    "<p>{{ description }}</p>"
)

html = template.render(
    description='Áo "Classic" <2026>'
)
~~~

Here the template engine encodes data for the **HTML text context**. Note, however:

- Some template engines or file types **do not enable autoescape by default**.
- `safe`, `raw`, triple braces, or similar mechanisms can bypass escaping.
- URL-bearing attributes must still validate URL scheme/origin.
- Inline JavaScript/CSS have different contexts than HTML text.
- Constructing HTML via concatenation outside the engine can bypass autoescaping.
- Server-side templating does not make data safe if client JS later uses `innerHTML` on another value.

**Template source must be managed by trusted code; user-provided content goes into template data.** If a user controls the template source, that can lead to **server-side template injection (SSTI)**, which is not solved merely by autoescaping output.

## 17. Escaping and sanitization for rich HTML are different

If the product requires users to compose text with links, lists, or bold formatting using `<strong>` or `<a>`:

- **Full HTML encoding** will display markup as literal text, which fits text-only UIs but does not satisfy rich text requirements.
- **HTML sanitization** parses markup, retains only allowed structure/attributes/URL schemes, and strips dangerous components.
- **Validation** can restrict size, MIME, content type, node count, nesting, and business policy.

A workflow:

~~~text
Untrusted rich text / Markdown
       ↓
Parse into document structure using a trusted library
       ↓
Sanitize rendered HTML against tags/attributes/URLs allowlist
       ↓
Render through a controlled sink
       ↓
CSP/Trusted Types as defense in depth when appropriate
~~~

Specifically for Markdown:

1. Raw Markdown **is not safe HTML**.
2. A Markdown renderer may generate anchor tags, images, and raw HTML depending on configuration.
3. Sanitization usually needs to run on the **rendered HTML output**, per library/version, and avoid unsafe transformations after the sanitizer.
4. Do not use regex instead of a dedicated HTML parser/sanitizer.
5. Do not mark user HTML as "safe" just because it passed a character validator.

If only plain text is needed, **not accepting HTML** is the simpler choice.

## 18. SQL: use parameter binding, do not try to apply HTML encoding

A valid product name may contain a single quote:

~~~text
O'Reilly guide
~~~

If building a query via concatenation:

~~~python
# UNSAFE: value becomes SQL source.
sql = "SELECT id FROM products WHERE title = '" + title + "'"
cursor.execute(sql)
~~~

HTML escaping is not SQL escaping. For instance, representing `&apos;` only changes how an HTML browser interprets data; the database is under no obligation to interpret HTML entities according to the application's intent.

The right approach with a DB-API driver supporting placeholders:

~~~python
cursor.execute(
    "SELECT id FROM products WHERE title = %s",
    (title,)
)
~~~

Placeholder syntax varies across drivers; use the exact syntax of the driver in use. Parameter binding keeps `title` as a **value**, not a SQL expression.

Key points:

- Do not build a SQL string from raw input and "sanitize" it by replacing quotes.
- Do not URL-encode/HTML-escape input before SQL binding.
- Do not encode once and store the encoded string instead of the original value unless required by business rules.
- For table/column names/`ORDER BY`, parameter placeholders generally cannot replace SQL identifiers. Use identifier mapping/allowlists and an appropriate query builder API.
- Prepared statements **do not replace authorization**: separate tenant/owner/resource conditions are required.

## 19. SQL identifier/ORDER BY is structure, not a value

An API allows selecting a sort order:

~~~json
{
  "sort": "NEWEST"
}
~~~

Do not use:

~~~js
// Wrong: client-controlled sort field enters SQL source.
const sql = "SELECT id, title FROM products ORDER BY " +
  req.body.sort;
~~~

Use a registry:

~~~js
const SORT = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  PRICE_ASC: "price_cents ASC, id ASC",
  PRICE_DESC: "price_cents DESC, id DESC"
});

function sqlOrderBy(sortKey) {
  if (!Object.hasOwn(SORT, sortKey)) {
    throw new Error("Unsupported sort");
  }
  return SORT[sortKey];
}

async function listProducts(db, tenantId, sortKey) {
  const sql =
    "SELECT id, title, price_cents FROM products " +
    "WHERE tenant_id = $1 ORDER BY " +
    sqlOrderBy(sortKey);

  return (await db.query(sql, [tenantId])).rows;
}
~~~

In this code, interpolation only inserts **literal SQL fragments from the developer**, not raw user bytes. `tenantId` is a bound value and must come from a trusted authorization context. This is a case where an **input allowlist determines a bounded syntactic choice**.

**Do not use a single generic `escape()` function for both SQL values and identifiers**; use APIs suited to the semantics of each position.

## 20. NoSQL: valid JSON can still contain operators

A JSON parser can read data:

~~~json
{
  "status": "ACTIVE"
}
~~~

but that does not prove an arbitrary object is safe enough to pass directly into a MongoDB query or search DSL.

Avoid:

~~~js
// WRONG: client determines the entire query shape/operators.
const results = await collection.find(req.body.filter).toArray();
~~~

Replace with a typed filter and code-constructed structured query:

~~~js
function buildSafeFilter(input, principal) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid filter");
  }

  const filter = {tenantId: principal.tenantId};

  if (input.status !== undefined) {
    if (!["ACTIVE", "ARCHIVED"].includes(input.status)) {
      throw new Error("Unsupported status");
    }
    filter.status = input.status;
  }

  if (input.minPrice !== undefined) {
    if (!Number.isSafeInteger(input.minPrice) ||
        input.minPrice < 0) {
      throw new Error("Invalid price");
    }
    filter.priceCents = {$gte: input.minPrice};
  }

  return filter;
}
~~~

Here `$gte` is a **code-defined** operator, while `minPrice` is typed data. Do not spread raw input into the filter; add permission checks on fields/operators and a cap on the number of records that can be read.

**A JSON parser is a data parser**, but when a JSON object is used as a database query document, it crosses into a **new grammar** requiring its own allowlist.

## 21. OS commands: URL/HTML escaping does not replace argv APIs

A filename with spaces is valid:

~~~text
Báo cáo cuối năm.pdf
~~~

Wrong:

~~~python
import os

# UNSAFE: filename becomes shell source.
os.system("file-tool " + user_filename)
~~~

Right direction:

~~~python
import subprocess

# storage_path is server-generated, not raw client filename.
subprocess.run(
    ["file-tool", "--", str(storage_path)],
    shell=False,
    check=True,
    timeout=30
)
~~~

`subprocess.run` with an argument list and `shell=False` avoids passing the whole string through a shell parser; however:

- `--` only has meaning for tools that support end-of-options.
- If `filename` starts with `-`, **argument/option injection** may still occur if the tool lacks a boundary.
- Do not let the client choose the executable, flags, or subcommand.
- `storage_path` must be server-controlled to prevent path traversal/symlinks.
- Process permissions, resource limits, and content parser security are still required.

**There is no such thing as "HTML-escape and then run in a shell safely"**: the two grammars are completely different.

## 22. LDAP/XPath: escape according to the target grammar and prefer typed APIs

For LDAP filters, characters with special meaning in filter grammar such as `*`, `(`, `)`, `\`, and NUL must be properly represented according to filter escaping rules if data is placed into a filter string.

Conceptual example:

~~~text
Trusted filter template:
  (&(objectClass=person)(uid=<value>))

Untrusted value:
  username string from API

Protection:
  use an LDAP filter-escaping library / structured API
  do not concatenate raw uid directly into the filter
~~~

Distinguish **LDAP filter escaping** from **DN escaping**: they are two different grammars; one function cannot replace the other.

For XPath/XQuery, prefer APIs that support **variable binding** or structured expression builders; do not concatenate raw strings into XPath predicates:

~~~python
# UNSAFE: string interpolation into XPath expression.
expr = "//user[name='" + username + "']"
~~~

Choose a safe API suited to the XML/XPath library and version. HTML entity encoding of `username` is not a general defense for XPath expressions.

**Valid schema validation (e.g., username is a string up to 64 chars)** still does not mean it can be freely inserted into LDAP/XPath grammar.

## 23. HTTP headers: require a dedicated serializer and policy

A suggested download filename:

~~~text
Báo cáo "Mùa hè".pdf
~~~

If concatenated raw into HTTP header source:

~~~js
// DO NOT: raw value enters HTTP header parameter grammar.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + displayName + '"'
);
~~~

Quotes, CR/LF, and Unicode have dedicated serialization rules; many modern runtimes reject CR/LF in headers, but that **does not replace building `Content-Disposition` properly**.

Right approach:

- Validate display filename as metadata; do not use it as a filesystem path.
- Use the framework's download helper/header builder, supporting `filename`/`filename*` as needed.
- Do not manually serialize full error messages or user strings into header names/values.
- Do not let an attacker choose header names or the HTTP status line from external data.
- For the `Location` redirect header, in addition to URL serialization, check the redirect target/origin policy.

**HTML attribute encoding, URL percent encoding, and HTTP header serialization are not interchangeable**.

## 24. CSV writers differ from spreadsheet formula safety

A product name may contain commas, quotes, or newlines:

~~~text
Bàn, ghế "Nội thất"
~~~

When exporting CSV, a CSV writer is needed to protect **column/row boundaries**. Do not concatenate:

~~~js
const csvLine = item.id + "," + item.name;
~~~

A CSV writer will quote/escape according to CSV rules. However, if a user opens the file in Excel, LibreOffice, or a spreadsheet tool, a cell starting with characters interpreted as a formula (e.g., `=`, `+`, `-`, `@`) may be evaluated instead of displayed as text.

Two distinct layers:

1. **CSV serialization:** preserves field boundaries.
2. **Spreadsheet formula policy:** ensures untrusted field sources are imported as text if required by security needs.

Formula handling varies by importer, encoding, CSV import settings, and version; do not rely solely on adding CSV quotes. For XLSX files, you can set the **cell type to text** via the library; for CSV, a policy/text-escaping strategy tested on the target software is needed.

**Validation of a product name does not replace CSV quoting or spreadsheet formula prevention**.

## 25. One piece of data passing through multiple sinks in the same feature

Consider the `reportTitle` field:

~~~text
Title: Báo cáo "Q4" & Operations
~~~

It may be used in multiple places:

| Step | Sink | Corresponding defense |
| --- | --- | --- |
| API POST | JSON parser / schema | Parse + validate type/length |
| Database | SQL INSERT value | Parameter binding |
| API GET | JSON response | JSON serializer, content type |
| Web UI | HTML text node | `textContent`/template autoescape |
| Download | `Content-Disposition` filename | Header builder + filename policy |
| Notification | Email HTML | Context-appropriate template autoescape |
| Export | CSV field | CSV writer + formula policy |
| CLI report builder | Process argv | Fixed executable, argv array, option boundary |
| Search URL | URL query param | `URLSearchParams` |
| Audit log | Structured event | Safe field list/redaction |

**No single "sanitize at ingress" step replaces all the APIs in the table above.** Keep data as values close to its original meaning, then transform it according to the sink at the point of use.

## 26. Encoding too early can corrupt data and hide design flaws

An anti-pattern is HTML-encoding data **before storing it in the database**:

~~~text
Input:
  Áo <Classic> & Co.

Stored:
  Áo &lt;Classic&gt; &amp; Co.
~~~

Consequences:

- The JSON API returns HTML-encoded data, even though JSON does not need that representation.
- Mobile apps display the literal string `&lt;` instead of the actual name.
- An autoescaping template **encodes it a second time** and displays `&amp;lt;`.
- When searching/sorting is needed, data in the DB is no longer the original business value.
- Developers may look for ways to `decode` it to fix display issues, creating a dangerous transformation step before another sink.
- An HTML-encoded name cannot be safely reused as a SQL value, URL path, or CSV cell.

Good design:

~~~text
Input validation
    ↓
Store canonical business value
    ↓
Read as typed data
    ↓
Output encoding/serialization for the current sink
~~~

Some specialized systems may intentionally store data in a transformed representation, but must define a **clear data type and contract**, not call it generically a "sanitized string." Do not store HTML entities just to prevent XSS when you can keep text and render it safely.

## 27. Double encoding and displaying entity characters

Example:

~~~text
Original data:
  <img>

HTML encoding once:
  &lt;img&gt;

Encoding a second time:
  &amp;lt;img&amp;gt;
~~~

If users expect to see `<img>` as literal text, encoding once when generating HTML source is appropriate; encoding twice causes the UI to show `&lt;img&gt;` instead of `<img>`.

Conversely, if a developer tries to "fix" double encoding by decoding HTML entities and then using `innerHTML`, the data may become markup again.

Principles:

1. Identify whether a value is currently **raw business text** or an **encoded representation**.
2. Avoid mixing both types in the same field.
3. Let the template/DOM API encode **once at the proper sink**.
4. If rich HTML has been sanitized, keep it in a separate type/trust boundary from plain text.
5. Test round-trips for `&`, `<`, `>`, quotes, Unicode, `+`, `%`, and entities.
6. Do not "decode to make it look right" before HTML/JS sinks without reviewing the trust boundary.

**Double encoding is usually a symptom of placing encoding at the wrong layer**, not a signal to remove the encoder.

## 28. Canonicalization and step ordering matter greatly

The same value can have different representations:

~~~text
Relative path:
  ../report.txt

URL-encoded:
  %2e%2e%2freport.txt

Double-encoded:
  %252e%252e%252freport.txt
~~~

If the system checks one representation but downstream decodes again, path or URL constraints may no longer hold.

Example of a weak flow:

~~~text
Raw request
    ↓
String blacklist checks "../"
    ↓
URL decode pass 1
    ↓
Additional decode in router/worker
    ↓
File path is used
~~~

Do not fix this by "decoding everything until no `%` remains": decoding repeatedly without a clear contract can break legitimate data and create discrepancies between layers.

Right direction:

- Parse according to the **actual protocol**, identifying decode steps at the router/framework.
- Validate the **canonical value that will actually be used** against the contract.
- Do not use raw URL paths as filesystem paths; use server-generated file IDs.
- Have no unchecked transforms between validation and sink.
- For output, serialize via URL builders/path APIs/typed sinks as appropriate, not string concatenation.
- Test across layers: gateway, router, service, worker, and OS.

**Input normalization is not output encoding**; they solve two different problems.

## 29. Unicode normalization does not make every string safe

Unicode can contain:

- A character formed by a precomposed code point or a base letter + combining mark.
- Confusable characters that look identical but have different bytes.
- Bidi/RTL controls that make display order differ from actual order.
- Zero-width marks or control characters that make debugging difficult.
- Case folding differences across languages and filesystems.

Validation may choose NFC, enforce length limits, or reject control characters or certain format characters per business requirements. For example:

~~~js
const normalizedName = rawName.normalize("NFC");
~~~

However, a valid Unicode string must still be HTML-escaped if entering HTML source, SQL-bound if used as a DB value, and URL-encoded if entering a URL component.

Do not turn `normalize("NFC")` into a security guarantee. Especially for user IDs, usernames, filesystem names, or case-insensitive identifiers, **identity/authorization** should not rely on an ambiguous display comparison.

## 30. Stored XSS: previously validated input remains dangerous when output changes

A flow:

~~~text
User submits comment author name
     ↓
Backend checks length, stores in DB
     ↓
Admin dashboard reads data from DB
     ↓
Admin UI passes text into innerHTML
     ↓
Browser interprets it as markup
~~~

If the initial user interface uses `textContent` while the admin dashboard uses `innerHTML`, the same data can be safe on the first path and dangerous on the second. This is the nature of **stored/second-order injection**.

Do not treat the **database** as a trusted zone:

- The DB can contain user-entered data.
- Webhook or partner data remains untrusted.
- Queues/async workers do not change the trust nature of a value.
- AI-generated descriptions must also be treated as text from an external source when entering a parser.
- Admin staff may hold higher privileges, so the impact of XSS in an admin UI can be severe.

Solution: inventory **output sinks**, not just ingress validations. Test every place where a value is rendered or exported.

## 31. Reflected XSS and DOM XSS: same principle, different path

**Reflected XSS** can occur when the server places request input into an HTML response as markup.

**DOM-based XSS** can occur when the browser reads a source such as `location.search`, `location.hash`, `postMessage`, or an API response and passes the value to `innerHTML` or an executable sink.

Wrong example:

~~~js
const params = new URLSearchParams(location.search);
const value = params.get("message") ?? "";

document.querySelector("#message").innerHTML = value;
~~~

Appropriate approach:

~~~js
document.querySelector("#message").textContent = value;
~~~

Even if the server validates query params, a client-side script may use `location.hash` or `postMessage` that the server never sees. You must evaluate **actual browser sources and DOM sinks**.

If using `postMessage`, also verify `event.origin`, `event.source`/protocol, schema, and authorization separately; **`textContent` only handles HTML interpretation**, not verifying permission to send messages.

## 32. CSP and Trusted Types are defense in depth

**Content Security Policy (CSP)** can restrict certain script/style sources and reduce impact when HTML injection occurs. **Trusted Types** (where supported by browsers) can help control certain DOM sinks that require HTML/script-like values.

They do not replace:

- Input schema validation.
- Contextual output encoding/safe DOM APIs.
- HTML sanitization for rich content.
- URL scheme/origin validation.
- Authorization and safe backend queries.

Example architecture goal:

~~~text
Untrusted text → textContent
Rich HTML → policy sanitizer → trusted HTML sink (if needed)
CSP → restricts unexpected script execution capabilities
~~~

Do not enable Trusted Types and then create a policy that "passes every value through a `createHTML` wrapper without sanitizing"; that simply moves the bug into another function. Do not rely on CSP to fix an API actively using `innerHTML` on user text.

## 33. Trust boundaries of APIs and frontends

A JSON API can validate input well and return:

~~~json
{
  "title": "Báo cáo <2026>",
  "downloadUrl": "https://files.example.test/r/123"
}
~~~

The frontend needs to handle each field appropriately:

~~~js
const title = document.createElement("h1");
title.textContent = data.title;
~~~

For the URL:

~~~js
function allowedDownloadUrl(raw) {
  const url = new URL(raw, "https://app.example.test");
  const allowedOrigins = new Set([
    "https://files.example.test"
  ]);

  if (url.protocol !== "https:" ||
      !allowedOrigins.has(url.origin) ||
      url.username || url.password) {
    throw new Error("Untrusted download URL");
  }

  return url.href;
}

link.href = allowedDownloadUrl(data.downloadUrl);
~~~

This is a policy **for a specific download link**, not a global URL sanitizer function. An internal API returning a URL can still suffer from database poisoning or upstream compromise. And an origin-approved URL still requires file access permissions, plus redirect/expiry checks where relevant.

## 34. Encoding can lose meaning if used at the wrong sink

Example:

~~~text
Original search term: a+b
URL query encoding:   a%2Bb
HTML source:          a+b
SQL parameter:        "a+b" (bound value)
~~~

If `a%2Bb` is passed directly to the DB to search for literal `a+b`, results may be wrong. If data is HTML-escaped and then sent to a CLI, the tool will receive a different string than expected.

Across contexts:

- HTML: encode **when generating HTML source**.
- URL: encode **URL components** when serializing a URL.
- JSON: serialize when generating a JSON response.
- SQL: **bind values** instead of building SQL source from values.
- Shell: **argv array** instead of manually escaping a command string.
- CSV: **CSV writer** and spreadsheet cell policy if needed.
- Rich HTML: **sanitize markup structure** instead of encoding everything if tags should be preserved.

This is why you should not define a single generic `sanitizeInput(value)` function and claim its output is safe for every parser.

## 35. Logging is an output sink that needs dedicated handling

A value already validated as a product name can still contain newlines or text that corrupts logs if appended directly to a log line:

~~~js
// Do not build log records using raw string concatenation.
logger.info("Product created: " + productName);
~~~

Approach:

~~~js
logger.info({
  event: "product.created",
  productId: trustedProductId,
  actorId: trustedActorId
});
~~~

If logging product name is required:

- Only store it when operationally justified and classified properly.
- Use structured logging/serializers; cap length.
- Do not log raw secrets, tokens, or personal data outside policy.
- When forwarding logs to an HTML dashboard, CSV, or alert emails, apply **contextual output handling** for the new sink.
- Avoid concluding that `JSON.stringify()` solves all log injection if downstream pipelines render logs unsafely.

**Logging is not a "clean" zone simply because it is generated on the backend**.

## 36. Attributes that must not be used as authority

An input may be valid by data type:

~~~json
{
  "ownerId": "user_B",
  "role": "admin",
  "tenantId": "tenant_B",
  "displayName": "Báo cáo"
}
~~~

If the backend uses `ownerId` or `role` directly for authorization, that can result in **mass assignment/BOLA** even if every string was HTML-escaped.

What to do:

- Restrict the request schema to accept only fields the user is permitted to edit.
- Derive owner/tenant/role from trusted authentication/authorization context.
- Enforce permissions on the resource and action.
- Create/update only reviewed fields.
- Use parameter binding at the DB.
- Encode when returning `displayName` to HTML/CSV/headers.

**Encoding does not fix authorization**, just as validation does not replace encoding. Security is the sum of independent invariants.

## 37. Source-to-sink review process

When reviewing code that uses an untrusted value, answer in order:

1. **What is the source?** Form, URL, JSON, DB, queue, partner API, AI output, or local file?
2. **Who controls the value?** Anonymous user, authenticated tenant, trusted service, or admin?
3. **Has it been parsed/decoded per protocol?** Are there any later transforms?
4. **What is the business contract?** String, enum, number, URL, file ID, HTML-rich content?
5. **Is validation faithful to the schema?** Type, length, range, allowed shape, Unicode?
6. **Is authorization checked?** Principal, tenant, resource, and action.
7. **What API is the final sink?** `textContent`, `innerHTML`, `href`, SQL driver, shell, log, CSV, header?
8. **Which parser will interpret the bytes?** HTML, JS, CSS, URL, SQL, NoSQL, shell, spreadsheet?
9. **How are data and syntax separated?** Safe DOM API, template autoescape, bound params, argv, typed builders?
10. **Are there nested contexts?** HTML attribute containing a URL, HTML script containing JSON, CSS value containing a URL?
11. **Is the data reused at another sink?** API → UI → export → email?
12. **Is appropriate defense in depth present?** CSP, Trusted Types, content type, rate limits, least privilege?
13. **Do tests hit the actual output?** Browser DOM, HTML response, SQL execution, CSV spreadsheet, headers?
14. **Is there double encoding or distortion of legitimate data?** Do Unicode, punctuation, and `&` still render accurately?

A review that only reads the validator in the controller without inspecting the output sink **does not prove the feature is safe from injection**.

## 38. Defense selection table by sink

| Actual sink | Data type | Recommended handling | Must not be considered sufficient |
| --- | --- | --- | --- |
| HTML text | Text | `textContent`, autoescape | Regex validation |
| Quoted HTML attribute | Attribute text | DOM property/autoescape attribute | HTML text escape in all cases |
| `href`/`src` | URL | URL parser + scheme/origin policy + URL builder | `encodeURIComponent` on full URL |
| Inline event handler | JavaScript source | Do not use; `addEventListener` | HTML attribute escape |
| Inline `<script>` | JS/HTML nested | Avoid; specialized safe bootstrap/JSON endpoint | `JSON.stringify` alone |
| CSS declaration | Style value | Typed CSSOM/style props + allowlists | HTML escape or general `CSS.escape` |
| Rich HTML | Markup | Policy-compliant HTML sanitizer + safe sink | String type check |
| JSON response | JSON data | Framework JSON serializer | HTML-escaping raw payload |
| SQL value | DB data | Prepared statement/bound parameter | HTML/URL encoding |
| SQL identifier/sort | Query structure | Explicit enum-to-literal mapping | Value bind placeholder in identifier position |
| NoSQL query | Query document | Structured schema/operators created by code | Raw `JSON.parse` |
| OS process | argv | Fixed executable + arguments array + option boundary | Shell string concatenation |
| LDAP filter | Filter expression | LDAP filter escaping/library | DN escape or HTML escape |
| XPath | Expression | Variable binding/typed query API | Concatenating raw predicate |
| HTTP header | Header value/parameter | Framework builder and validation | HTML encoding |
| CSV export | Delimited text | CSV serializer + spreadsheet formula policy | CSV quoting alone |
| Logs | Event data | Structured minimal logging + masking | Logging raw error/input |
| File path | Filesystem resource | Server-generated path + safe file APIs | URL-encoding raw filename |

**No row says "input validation alone is sufficient"**, because validation answers a different question from how the target parser interprets data.

## 39. Unit test: validation preserves data with punctuation

Testing with `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("business validation does not strip valid data", () => {
  assert.equal(
    validateProductName('Áo <Classic> & "Co."'),
    'Áo <Classic> & "Co."'
  );
});

test("validation rejects wrong types and controls", () => {
  for (const value of [
    null,
    42,
    {},
    "a\nb",
    "a\u0000b",
    ""
  ]) {
    assert.throws(() => validateProductName(value));
  }
});

test("validation does not auto-encode HTML", () => {
  const value = validateProductName("<b>text</b>");
  assert.equal(value, "<b>text</b>");
});
~~~

This test intentionally proves that **validation is not responsible for HTML encoding**. The test does not imply `<b>text</b>` is allowed to render as HTML; it is allowed to exist as data.

## 40. Integration test: HTML text does not become a DOM element

With a DOM test environment like `jsdom` (if used and installed in the codebase), you can verify:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const {JSDOM} = require("jsdom");

test("textContent does not create unintended markup", () => {
  const dom = new JSDOM(
    '<!doctype html><div id="preview"></div>'
  );

  const document = dom.window.document;
  const preview = document.getElementById("preview");

  const value = '<img src="x" onerror="not-executed">';
  preview.textContent = value;

  assert.equal(preview.textContent, value);
  assert.equal(preview.querySelector("img"), null);
});

test("DOM API preserves punctuation in content", () => {
  const dom = new JSDOM(
    '<!doctype html><p id="name"></p>'
  );

  const name = 'O\'Reilly & <Friends>';
  const node = dom.window.document.getElementById("name");
  node.textContent = name;

  assert.equal(node.textContent, name);
});
~~~

`jsdom` verifies **DOM shape**, not a complete browser security engine. For cases involving CSP, navigation, URL behavior, Trusted Types, or HTML parser/browser differences, integration/E2E tests in a real browser are needed.

No dangerous exploit payloads are required: simply verify that the test value remains a **text node** and creates no unintended elements or attributes.

## 41. Integration test: values enter SQL via parameters

Instead of merely searching for the word `sanitize` in code, verify that the repository calls the driver with a **static** query and separate values:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("product name is not concatenated into SQL source", async () => {
  const calls = [];
  const fakeDb = {
    async query(text, values) {
      calls.push({text, values});
      return {rows: []};
    }
  };

  async function findByTitle(db, title, tenantId) {
    return db.query(
      "SELECT id FROM products " +
      "WHERE tenant_id = $1 AND title = $2",
      [tenantId, title]
    );
  }

  const title = "O'Reilly & <Friends>";
  await findByTitle(fakeDb, title, "tenant-1");

  assert.equal(calls.length, 1);
  assert.equal(calls[0].text.includes(title), false);
  assert.deepEqual(calls[0].values, ["tenant-1", title]);
});
~~~

A test with a fake driver proves that **the code path passed the value separately from the SQL string**, but does not prove all real DB behaviors or that `tenantId` was authenticated. Integration tests with a real database/test tenant are required to verify permissions, driver SQL syntax, and actual query behavior.

## 42. Validation and encoding test matrix

| Source/sink | Test input or scenario | Expectation |
| --- | --- | --- |
| Product name | `O'Reilly & <Friends>` | Validates successfully if contract allows |
| HTML text | Tag-like string | Displays verbatim, creates no elements |
| HTML attr | Quotes and angle brackets | Creates no additional attributes |
| Event handler | User-supplied text | Does not enter inline handler |
| URL query | `a+b & c=d` | Stays a single query parameter |
| URL navigation | URL with scheme outside allowlist | Rejected by URL policy |
| JavaScript bootstrap | HTML script terminator-like text | Does not break HTML/JS boundaries |
| React | JSX text expression | Does not become markup |
| Rich HTML | Disallowed link/HTML | Sanitizer preserves only allowlist |
| CSS | Theme name outside enum | Rejected |
| SQL value | Single quote in name | Bound value, query structure unchanged |
| SQL sort | Column name outside enum | Rejected |
| NoSQL | Nested object/operator-like key | Does not become query operator |
| CLI | Filename with spaces or leading `-` | Argv without shell; option boundary |
| LDAP | Special filter characters | Filter-escaped per grammar |
| XPath | Value with quotes | Variable binding |
| HTTP header | CR/LF in filename | Cannot generate additional headers |
| CSV | Comma/quote/newline | Does not alter column/row count unexpectedly |
| Spreadsheet | Formula-looking cell text | Text policy per importer |
| Stored value | HTML-looking text in admin UI | Creates no markup |
| Double encoding | `&`, `<`, entities | Does not display wrong entities |
| URL decoding | Encoded/double-encoded separators | Does not bypass path policy |
| Unicode | NFC/NFD, bidi controls | Clear schema/presentation policy |
| Cross-tenant | Valid ID belonging to another tenant | Authorization denies |
| API JSON | Data containing `<` | Valid JSON, UI sink still checked |
| Logs | Text with newline/control chars | Structured logging and no secret leaks |
| Browser E2E | UI components across paths | All render according to context |

Do not check only HTTP `200`: inspect **DOM structure, request URLs, SQL driver arguments, response headers, spreadsheet import types, and permissions** at the corresponding sinks.

## 43. Anti-patterns to avoid

| Anti-pattern | Why it is insufficient |
| --- | --- |
| "Input has been validated as a safe string" | Does not specify which sink it is safe for |
| "Accept only alphanumeric for every field" | Breaks valid data, does not replace output protection |
| Storing HTML entities in database to prevent XSS | Causes double encoding and wrong representation |
| `innerHTML = userText` | Text becomes HTML source |
| HTML-escaping and placing into `onclick` | Nested HTML attribute + JS context |
| HTML-escaping and placing into `href` | URL scheme still has distinct semantics |
| `encodeURIComponent(fullUrl)` to allow redirects | Does not validate target/origin |
| Using `JSON.stringify` directly inside `<script>` | HTML parser still recognizes script terminator |
| `CSS.escape(value)` for all style strings | Only handles identifier escaping |
| `dangerouslySetInnerHTML` with a validated string | Requires an HTML sanitization policy |
| HTML-escaping then concatenating into SQL | Wrong grammar for SQL |
| Generic `escape()` for SQL values and identifiers | Two different context types |
| `JSON.parse` then spreading into MongoDB filter | Raw keys become operators/query semantics |
| Concatenating filename into shell command string | Command/option injection |
| CSV writer while omitting spreadsheet formula policy | CSV syntax differs from formula interpretation |
| Encoding only at ingress | Cannot reuse data across multiple sinks |
| Decoding again after validation | Can create new semantics |
| Assuming DB/cache data is trusted by default | Can contain stored user input |
| CSP alone to fix XSS | CSP is defense in depth, does not replace safe sinks |
| Output encoding alone to fix BOLA | Authorization is a separate boundary |

## 44. Practice exercises

**Exercise A — Fix product name preview.** Allow the name `Áo <Classic> & Friends` and display it safely.

*Suggested answer:* Validator checks the business contract; UI uses `textContent` or template autoescaping to display it verbatim.

**Exercise B — Build a search button.** User query string contains `&` and `+`.

*Suggested answer:* `URLSearchParams` keeps it as a single parameter; do not concatenate raw. Check `href`/origin if the target URL comes from outside.

**Exercise C — Sort data.** API receives `PRICE_ASC`, `PRICE_DESC`, `NEWEST`.

*Suggested answer:* Use an enum allowlist mapped to fixed SQL fragments, bind all data values. Never put raw `sortKey` into `ORDER BY`.

**Exercise D — Upload filename.** User sets a filename with spaces, then the server invokes a converter.

*Suggested answer:* Server-generated storage path, process argv array with fixed executable, appropriate option handling; display name can be kept as metadata.

**Exercise E — Rich Markdown.** Users can compose a description with links/bold text.

*Suggested answer:* Parse Markdown with proper configuration, sanitize rendered HTML under tag/attribute/URL policies, render only through a controlled sink.

**Exercise F — CSV export.** Display name starts with `=`, but is valid in the business domain.

*Suggested answer:* CSV writer for syntax; add a spreadsheet text-cell policy so it is not interpreted as a formula upon import.

**Exercise G — Legacy database record.** Admin UI reads text from the DB and uses `innerHTML`.

*Suggested answer:* Data remains untrusted after storage; replace with `textContent` or a rich HTML sanitizer depending on requirements.

**Exercise H — Input was `escapeHtml()`'d and then encoded again.**

*Suggested answer:* Separate business values from HTML representation; encode once at the sink, fix the data flow rather than arbitrarily decoding.

**Exercise I — GraphQL field `customerName` returns text.** Client displays it in React.

*Suggested answer:* Text expression is safe for text context; still need read permission on the field, query safety, and URL policy if the data is used in a URL.

**Exercise J — User sends a properly formatted `tenantId` belonging to another tenant.**

*Suggested answer:* Format validation/encoding does not prove permission. Verify membership/resource/action using a trusted auth context.

## 45. Implementation and code review checklist

- [ ] Input validation is schema/contract-based, not a single generic regex for all fields.
- [ ] Distinguish raw business values, validated values, sanitized rich HTML, and encoded representations.
- [ ] Do not store HTML-encoded text instead of original data without a clear contract.
- [ ] Do not implicitly decode again after validation before a sink.
- [ ] Every source-to-sink path has its parser and output context identified.
- [ ] HTML text uses `textContent`/template autoescaping.
- [ ] HTML attributes are quoted and serialized via DOM/template APIs.
- [ ] URL-bearing attributes are parsed and checked for scheme/origin.
- [ ] Untrusted strings are not placed into inline event handlers or JavaScript source.
- [ ] JSON in HTML scripts uses a dedicated embedding mechanism or a separate JSON endpoint.
- [ ] CSS uses style APIs/typed values and allowlists, not raw style source.
- [ ] Rich HTML/Markdown has a sanitizer enforcing tag/attribute/URL policy.
- [ ] React/third-party components do not unintentionally bypass escaping.
- [ ] SQL values use placeholders/binding; SQL identifiers/sorts come from allowlists.
- [ ] NoSQL query operators/fields are decided by code, not spread from raw client filters.
- [ ] OS commands run with an argv array, fixed executable/options, and least privilege.
- [ ] LDAP filters/DNs and XPath use grammar-specific escaping/binding.
- [ ] HTTP headers/download names use a framework serializer, not raw value concatenation.
- [ ] CSV exports use a writer and spreadsheet formula policy tailored to the importer.
- [ ] Logs use structured events/redaction and avoid raw secrets.
- [ ] Output encoding does not replace principal/tenant/resource authorization.
- [ ] CSP/Trusted Types are defense in depth, not a replacement for sink protection.
- [ ] Valid cases are tested with Unicode, quotes, `&`, `<`, URLs, and filenames.
- [ ] Tests cover double encoding/decoding, DOM markup, nested contexts, and stored data.
- [ ] Tests cover DB parameter binding/SQL identifier mapping/NoSQL operators.
- [ ] Tests verify actual CSV import, browser DOM, headers, and authorization.
- [ ] Regression tests run when changing frameworks/template engines/libraries/versions.

## 46. Takeaways

- **Validation does not replace encoding.** Validation checks whether data matches a contract; encoding/serialization keeps data as **data** when entering a specific grammar.
- **There is no universal "safe string".** A valid string may go into HTML text, attributes, URLs, JavaScript, CSS, SQL, shells, CSV, or headers — each sink requires a different API/policy.
- **Prefer APIs that separate data from syntax:** `textContent`, DOM props, autoescaped templates, `URLSearchParams`, JSON serializers, SQL bound parameters, typed NoSQL builders, and process argv.
- **Encoding too early, double encoding, and decoding after validation** often corrupt data or break trust-boundary protections.
- **HTML sanitization is only needed when accepting rich markup.** If plain text is needed, display text; if HTML is needed, use a reliable sanitizer and appropriate context.
- **Authorization and injection prevention are independent.** Proper escaping does not allow a user to read or modify unauthorized resources.
- **Testing at the actual sink** is the best verification: DOM nodes, database query arguments, URLs/headers, spreadsheet cells, proxies, and browser behavior.
- Resilient design maintains **typed data + contract-based validation + contextual output handling + authorization + defense in depth + end-to-end regression tests**.
