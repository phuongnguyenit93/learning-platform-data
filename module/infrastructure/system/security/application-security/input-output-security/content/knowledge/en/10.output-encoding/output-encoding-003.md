# Do Not Encode Too Early and Store Pre-Encoded Data

Output encoding is the step of safely representing data according to the exact context where the application will output it. A string may need HTML encoding when displayed on an HTML page, JSON serialization when returned in an API, URL component encoding when placed into a query parameter, or another safe mechanism when passed to JavaScript.

If you encode too early and store the encoded result as business data, the application ties the data to an output context that may not even apply. When the data is used in another context, the application may render it incorrectly, double-encode it, break search, or still create an injection vulnerability. The safe design is to keep data in a business form that has been validated and canonicalized according to the field's requirements; perform encoding at the point of data output, right before passing the value to a specific sink.

This lesson explains why you should not store HTML/JavaScript/URL-encoded data, how to distinguish validation, canonicalization, sanitization, and output encoding, and the workflow for handling data across databases, APIs, templates, JavaScript, and logs.

## 1. Distinguishing business data from output representations

Suppose a user enters a display name:

~~~text
Mia & Sons <Support>
~~~

This is textual data that the application needs to store and process. When displayed in an HTML text node, special characters must be safely represented so the browser does not interpret them as markup. A template engine with auto-escaping might output:

~~~html
<p>Mia &amp; Sons &lt;Support&gt;</p>
~~~

The value in the database should still be the original business string, after passing appropriate checks and normalization. If the application stores the HTML-encoded string directly, other consumers may receive data containing entities like **&amp;** and **&lt;** instead of the characters the user entered.

Three layers must be distinguished:

| Layer | Purpose | Example |
|---|---|---|
| Input data | Values submitted by users or external systems | Display name, notes, search keywords |
| Validated business data | Values parsed, validated, and canonicalized per the field contract | Length-checked name; identifier normalized per policy |
| Output representation | Safe form for a specific sink | HTML text encoding, URL component encoding, JSON serialization |

Output encoding is a property of the output operation and the target context. It is not a general property of a database record.

For example, the same display name value may be used in multiple places:

- HTML page: requires encoding suited to HTML text or attributes.
- JSON API: requires a JSON serializer.
- Search URL: requires query component encoding when constructing the URL.
- Logs: requires a structured logger and control-character handling per log format.
- Email text: may require dedicated handling depending on MIME or HTML email format.

No single pre-encoded string can be safe for all of the above contexts.

## 2. Why encoding too early causes bugs

### Double encoding

When data has already been HTML-encoded and then passes through a template engine with auto-escaping, the ampersand inside an entity can be encoded again.

Example:

| Stage | Value |
|---|---|
| User input | A & B |
| First HTML encoding | A &amp; B |
| Stored encoded string | A &amp; B |
| Template engine encodes again | A &amp;amp; B |
| Browser displays | A &amp; B |

Users see the entity instead of the original ampersand character. This is a double-encoding bug. If the application tries to work around it by arbitrarily decoding entities before display, decoding can alter data unexpectedly and introduce yet another inconsistent processing point.

### A representation does not fit another context

HTML encoding is not JavaScript encoding. For example, **&quot;** is an HTML character reference, not a valid way to escape double quotes in every JavaScript position.

URL encoding is also not HTML attribute encoding. A percent-encoded query component string may still need HTML attribute encoding if the full URL is placed inside an `href` attribute.

JSON serialization does not automatically make a string safe for every position in HTML. A JSON string can be syntactically valid JSON, yet when embedded directly inside a `script` element, the HTML parser still applies its own rules for closing `script` tags.

### Breaking search, comparison, and integration data

Pre-encoded data can alter:

- Full-text search and string comparisons.
- Uniqueness rules or lookup keys.
- Reports, exports, and API integrations.
- Data reconciliation across services.
- Processing or rendering behavior in other clients.

For example, if the database stores **Tom &amp; Jerry**, another API may serialize that string into JSON. A client displaying JSON strings as plain text will literally show the entity. If the client decodes entities in response, every integrating application is forced to guess whether data is raw or pre-encoded.

### Creating a false sense of security

Encoding only protects one specific context. Storing an HTML-encoded string does not make it safe for use in SQL, the shell, a URL redirect, or JavaScript. Data must still be passed through the corresponding safe APIs.

For example, HTML encoding does not replace prepared statements. Nor does it replace validating the scheme and host of a redirect URL. Do not use output encoding as a validation or authorization mechanism.

## 3. Workflows should keep data in business form

A typical workflow:

~~~text
Untrusted input
       |
       v
Parse and enforce resource limits
       |
       v
Canonicalization per field policy
       |
       v
Syntactic / semantic validation on canonical form
       |
       v
Store business data
       |
       +--------------------+
       |                    |
       v                    v
    HTML view             JSON API
       |                    |
       v                    v
HTML context encoder    JSON serializer
       |                    |
       v                    v
HTML sink              API response
~~~

Key points:

1. Parse, enforce resource limits, and check input structure.
2. Canonicalization reduces equivalent representations to a standard form when business logic requires it.
3. Syntactic and semantic validation is applied to the exact value the application will use.
4. Business data is stored in a form aligned with the domain model.
5. Upon each output, the application chooses a serializer or encoder matching the target sink.
6. Do not convert encoded strings back into business data via arbitrary decoding.

Derived representations may be stored for search, indexing, or compatibility, provided their purpose, origin, version, and regeneration rules are clearly named and managed. Do not treat an encoded derived field as canonical domain data.

## 4. Do not confuse encoding with validation, canonicalization, and sanitization

The four techniques have distinct responsibilities:

| Technique | Question to answer | Example | Does it replace output encoding? |
|---|---|---|---|
| Input validation | Does the value match the schema and business rules? | Name does not exceed limit; quantity within allowed range | No |
| Canonicalization | Are there multiple representations that must be normalized to one canonical form? | Unicode NFC normalization for an identifier per policy | No |
| Sanitization | Which structured content is allowed to be retained? | Clean rich-text HTML using a parser and allowlist | Does not replace encoding for other sinks |
| Output encoding | How to represent the value safely at the output destination? | HTML text encoding or URL component encoding | This is the context-specific output protection step |

For instance, a notes field may accept text containing quotes, angle brackets, and Unicode characters. There is no need to strip those characters just to make the data "look safe." Validate against the field contract, store the business value, and encode upon display.

If a field intentionally accepts rich-text HTML, sanitization may be necessary to restrict allowed elements and attributes. Sanitization must use a dedicated HTML parser library with an appropriate allowlist. The sanitized HTML output must only be used at the designated HTML sink under the exact sanitizer policy; it does not become safe data for JavaScript, URLs, SQL, or the shell.

## 5. HTML context: encode at render time

### HTML text node

When displaying data such as names, titles, or text notes, use an auto-escaping template engine or assign the value through a safe text sink.

DOM example:

~~~javascript
const title = untrustedTitle;
document.querySelector("#title").textContent = title;
~~~

`textContent` creates text content. Do not use `innerHTML` to display untrusted strings:

~~~javascript
// Unsafe: the browser will parse the string as HTML.
document.querySelector("#title").innerHTML = untrustedTitle;
~~~

When using a template engine, keep default auto-escaping enabled. Helpers like raw HTML or triple-brace syntax can disable escaping; use them only when the data has been sanitized under a dedicated policy and the sink genuinely requires HTML.

### HTML attribute

Data placed into attributes must be encoded according to attribute rules. Avoid constructing markup via string concatenation. Use DOM APIs to set attributes or appropriate properties.

~~~javascript
const input = document.querySelector("#search");
input.setAttribute("title", untrustedTitle);
~~~

If the attribute is a URL such as `href` or `src`, both URL validation and HTML attribute handling are required. A URL with a dangerous scheme does not become safe merely through HTML escaping.

### URL inside an HTML attribute

Suppose an application builds a search link from a user-entered query. Two steps have separate responsibilities:

1. Use a URL API to construct the URL and encode the query component.
2. When placing the full URL into an HTML attribute, let the template engine or DOM API handle the attribute context.

~~~javascript
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", untrustedQuery);

const link = document.querySelector("#search-link");
link.href = target.href;
~~~

If the destination URL is provided by the user, it must be parsed and checked for scheme, host, port, and redirect policy before navigating. `encodeURIComponent` or `URLSearchParams` only handles component representation; they do not decide whether the destination is trustworthy.

## 6. JavaScript context: avoid interpolating data into code

JavaScript is a context with many different syntactic positions: string literals, template literals, expressions, comments, event handler attributes, and code. An escape sequence suitable for one position may not be safe in another.

The primary rule is **do not construct JavaScript code by concatenating untrusted data into source code**. Pass data via DOM APIs, event bindings, JSON requests, or framework-managed data structures.

For example, instead of generating a script block containing the username, fetch data from an API and display it via `textContent`:

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#profile-name").textContent =
  profile.displayName;
~~~

The JSON parser converts the response into JavaScript data. Rendering the name still uses `textContent` to keep it as text.

### If data must be embedded in the page

Some server-rendered applications need to send initial state to the client. The preferred approach is using the framework's bootstrap data mechanism or dedicated serializer. If JSON is embedded inside a `script` element, remember that `script` elements are parsed by the HTML parser as raw-text content; a script-closing sequence can end the element even though the JSON remains valid.

Therefore, do not simply call `JSON.stringify` and concatenate the result directly into HTML. Use a serializer safe for the HTML script context that handles characters capable of affecting the HTML parser—especially the less-than sign to neutralize script-closing sequences—along with any necessary JavaScript separators supported by the platform. Then parse the content with `JSON.parse` rather than executing it as code.

~~~html
<script type="application/json" id="bootstrap-data">
{"displayName":"Mia & Sons \u003CSupport\u003E"}
</script>
~~~

~~~javascript
const node = document.getElementById("bootstrap-data");
const initialState = JSON.parse(node.textContent);
~~~

Do not place untrusted data into inline event handlers like `onclick`, `style` attributes, or strings passed to `eval`/`new Function`. Content Security Policy (CSP) helps reduce the impact of certain script injection bugs, but does not replace choosing the right sinks and handling data safely.

## 7. JSON context: serialize data instead of manual encoding

When returning data through a JSON API, use the framework's serializer or a standard JSON library. Do not manually concatenate quotes, commas, or replace characters via ad-hoc string manipulation.

Example:

~~~javascript
app.get("/api/profile", async (request, response) => {
  const profile = await loadProfile(request.user.id);

  response
    .type("application/json")
    .send(JSON.stringify({
      displayName: profile.displayName,
      biography: profile.biography
    }));
});
~~~

Frameworks may provide methods such as `response.json` to serialize objects. Use the documented framework API. JSON serialization handles JSON syntax such as double quotes, backslashes, and control characters.

However, JSON serialization only produces valid JSON. It does not make values safe if the client subsequently passes strings into `innerHTML`, event handlers, or SQL. The client must continue using data appropriately for its own context.

Do not store JSON-escaped strings in place of domain data just because an API needs to return JSON. If the same data is used across a database, HTML views, and APIs, store the business data and serialize each response according to its respective contract.

### JSON embedded in HTML differs from a standalone JSON response

There are two distinct cases:

| Case | Mechanism to use |
|---|---|
| HTTP response with `Content-Type: application/json` | Standard JSON serializer; client parses JSON |
| JSON inside an HTML document | JSON serializer safe for HTML script context or framework's safe data-passing mechanism |

Do not apply the same assumptions to both cases. A standalone JSON response is not parsed by the HTML parser as `script` element content. When JSON is embedded in HTML, however, the HTML parser can interpret a script-closing sequence before JavaScript calls `JSON.parse`.

## 8. URL context: encode individual components when building URLs

A URL consists of scheme, authority, path, query, and fragment. Each part has its own rules. Do not encode an entire URL as a single string, and do not store percent-encoded queries as business values.

For example, for a search keyword:

~~~javascript
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", untrustedSearchTerm);

const requestUrl = url.toString();
~~~

`URLSearchParams` handles query parameter encoding. If adding a dynamic path segment, use the appropriate component-encoding API for path segments and ensure the router and server interpret them consistently.

If placing the generated URL into HTML:

- Verify the scheme and host if the URL can be chosen by users.
- Encode URL components at their proper positions.
- Place the complete URL into `href` via a DOM property or an HTML attribute encoder.
- Do not use URL encoding as a substitute for scheme allowlists or redirect validation.

Do not store strings like **hello%20world** as the canonical keyword value simply because it will appear in a URL. Store **hello world**; when constructing the URL, the URL API will produce the proper representation.

## 9. Other sinks: SQL, shell, logs, and exports

Output encoding is not a universal mechanism for every system.

**SQL:** Use prepared statements or parameterized query APIs. Do not HTML-encode, URL-encode, or manually escape strings before database storage to "prevent SQL injection." Parameterization is the mechanism that separates data from SQL syntax.

~~~javascript
const rows = await db.query(
  "SELECT id, display_name FROM users WHERE display_name = ?",
  [requestedName]
);
~~~

**Shell and processes:** Prefer APIs that accept an executable and an argument list separately. Avoid concatenating data into command strings executed through a shell. If an external tool must be invoked, validate the schema and allowed values of each argument; shell escaping depends on the specific shell and platform.

**Logs:** Use a structured logger. Record data fields separately rather than concatenating free-form strings. Handle CR/LF and control characters to prevent log injection; mask tokens, cookies, passwords, and sensitive data. Do not HTML-encode all log fields before storing them in a log database.

**CSV/exports:** When exporting data for spreadsheets, consider formula injection. A cell beginning with characters that a spreadsheet could interpret as a formula must be handled according to export policy. This is a CSV/spreadsheet format-level control, not a reason to store transformed data inside domain records.

## 10. Caching and multiple output channels

When caching business data, cache validated values in a canonical form suited to the domain. Each response applies its own encoder according to the sink.

Do not use one cache key for an HTML-encoded value and reuse that result in a JSON API. Similarly, do not share a URL-encoded string between two endpoints that construct URLs differently.

Rendered HTML responses may be cached if cache keys, access permissions, locales, and response variants are properly managed. This caches an output representation. When source data changes or encoding/template policies change, appropriate invalidation or versioning mechanisms must exist.

For data passed across multiple services, the API contract should specify whether it is business data or a rendered representation. Avoid ambiguous field names like `encodedName`. If a field truly needs to contain sanitized markup, name it clearly to show it is sanitized HTML and record the policy/version used; do not leave clients guessing.

## 11. Cases requiring transformation before storage

Not encoding early does not mean storing arbitrary input bytes unconditionally. Applications must still protect data and storage before persistence.

Operations that may need to happen before storage:

- Limiting size, item counts, and data nesting depth.
- Parsing against a schema and rejecting invalid encodings or formats.
- Syntactic and semantic validation.
- Canonicalization per business rules, such as normalizing a Unicode identifier to a published profile.
- Intentional data format normalization, such as storing timestamps in UTC or standardized currency codes.
- Sanitization when a field is explicitly defined to accept a subset of HTML or a rich-text format.

These transformations make data conform to the domain contract. They differ from output encoding, which depends on where the data will be output.

For rich text, the original content may be stored alongside a sanitized representation if the product needs re-editing or regeneration under updated policies. Clearly document which is the original source, which is the derived version, which sanitizer/version was used, and how to reprocess when policies change. Do not pass the sanitized rich-text version into JavaScript, URLs, or SQL as though it were universally safe everywhere.

## 12. Common mistakes and how to fix them

| Mistake | Consequence | Fix |
|---|---|---|
| HTML-encoding before database insert | Double encoding, corrupted display, and integration friction | Store business data; encode when rendering HTML |
| Using HTML entities to escape JavaScript | Characters are not handled per JavaScript grammar | Avoid interpolation; use a data channel or appropriate serializer |
| URL-encoding and storing raw queries | Search, comparison, and APIs see percent sequences | Store the search value; encode when constructing URLs |
| Calling `JSON.stringify` and embedding directly in `<script>` | Mismatches between JSON grammar and HTML script parsing | Use a script-safe serializer or avoid inline bootstrap |
| Disabling auto-escaping to display stored entities | Reopens XSS paths if data is out of context or uncontrolled | Keep auto-escaping; use sanitized HTML only at designated sinks |
| Decoding entities before every render | Multiple decode layers and altered data meaning | Define representations clearly; avoid arbitrary decoding |
| Using output encoding to stop SQL/shell injection | Fails to separate data from target syntax | Prepared statements and process APIs taking separate arguments |
| Using the same representation for HTML, APIs, and logs | Context mismatch, data corruption, or information disclosure | Dedicated serializer/encoder at each sink |

A common symptom of encoding too early is a database containing HTML entity strings in ordinary text fields, or an API returning percent-encoded strings even though the API contract specifies unencoded values. When discovered, do not immediately run a bulk decode across everything. First determine which data is original, which was encoded, which encoder was applied, and whether any legitimate records genuinely contained literal entity strings. Data remediation requires an audited migration, backups, and a rollback plan.

## 13. Testing workflow

A test suite should verify both stored data and how each sink renders it.

| Test | Data | Expected result |
|---|---|---|
| Storing text data | `A & B <C>` | Database retains validated domain value without premature HTML encoding |
| Rendering HTML text | Same value as above | Browser displays characters as text; markup is not executed |
| Rendering attributes | String with quotes and special characters | Attribute is not broken; value is set via context-appropriate API or encoder |
| JSON API | String with quotes, backslashes, and control characters | Response parses cleanly with a JSON parser and preserves the exact value |
| JSON in HTML script | String containing a script-closing sequence | HTML parser cannot end the script element prematurely; JSON parses cleanly |
| URL query | Keyword with spaces, `&`, Unicode | Query is component-encoded; parsing back yields the original value |
| JavaScript DOM | String containing markup | Rendered via `textContent`, creating no elements or event handlers |
| SQL query | String containing quotes and SQL syntax | Treated as a bound value without altering query structure |
| Logs | String containing CR/LF and fake tokens | Does not forge log lines; secrets are not recorded |
| Double encoding | Data passing through multiple render cycles | Each sink encodes once per context; no repeatedly encoded entities appear |

In addition to unit tests for encoders, run integration tests across the entire flow:

1. Submit input with special characters via an API or form.
2. Verify domain data is stored per contract, without sink-specific encoding.
3. Read the data via a JSON API and parse it on the client.
4. Render the same data into HTML text, attributes, and URLs.
5. Inspect the actual DOM to confirm no unexpected markup or scripts are created.
6. Check logs and exports to confirm data is processed appropriately for the target format.

Test with payloads containing single/double quotes, ampersands, less-than/greater-than signs, backslashes, CR/LF, Unicode, and strings already formatted like entities such as **&lt;**. Pre-existing entity payloads are especially useful for catching cases where an application confuses user-entered data with encoder output.

## 14. Implementation checklist

- [ ] Database stores validated/canonicalized business data, not HTML/JS/URL-encoded representations solely for rendering.
- [ ] Each sink has an encoder or serializer matching its exact context.
- [ ] HTML templates retain default auto-escaping for text and attributes.
- [ ] DOM updates use `textContent` or safe APIs; untrusted data does not go straight into `innerHTML`.
- [ ] URLs are built with URL APIs; query/path components are encoded separately and redirects validate destinations.
- [ ] JSON responses use standard serializers; JSON embedded in HTML uses script-safe serialization.
- [ ] Untrusted data is not interpolated into inline JavaScript, event handlers, CSS, or `eval`.
- [ ] SQL uses prepared statements; processes use APIs taking separate executables and arguments.
- [ ] Logs use structured logging, handle CR/LF, and mask sensitive data.
- [ ] Rich text is sanitized with a parser and allowlist; sanitized representations are explicitly managed.
- [ ] Caches distinguish domain data from rendered responses and have proper invalidation.
- [ ] Integration tests confirm stored data is not prematurely encoded, each sink renders accurately, and no double encoding occurs.

Not encoding too early and storing pre-encoded data keeps business data consistent across databases, APIs, and integration channels. Validation and canonicalization determine which data is accepted and its canonical domain form; sanitization controls structured content when needed; output encoding happens only at the sink according to the HTML, JavaScript, URL, JSON, or other target context. This separation reduces double-encoding bugs, preserves data meaning, and protects the application against injection where data is consumed.
