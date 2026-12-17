# Do Not Double Encode Across Multiple Layers

## Objectives and Scope

A text value can pass through multiple layers before reaching the user: an HTTP handler, service, database, API, template engine, browser, logger, or an integrating service. Each layer has its own responsibility. If multiple layers encode the value for the same context, already-escaped characters may be escaped again; users see strings like `&amp;lt;` instead of the intended content. Conversely, if a layer decodes data to "fix" it without knowing which rules were used to encode it, the data can revert to meaningful syntax and cause injection or XSS.

This lesson belongs to the **Output encoding** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving the application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. The goal here is to maintain a consistent data representation across layers and encode strictly according to context at the point of output.

Key points to remember:

- Store and pass business data as text/parsed values per contract; do not store an HTML-escaped copy just to reuse everywhere.
- Each sink is responsible for selecting an encoder or safe API for the target context.
- Each context should be encoded only the required number of times. A value inside nested contexts may require multiple different layers of encoding; that is not double encoding if each layer protects a distinct grammar.
- Do not decode arbitrarily to reverse encoding. Decode only at defined protocol boundaries and strictly once per contract.

## 1. Understanding double encoding properly

Output encoding converts data into a representation that the target context's parser treats as data instead of syntax. For example, in HTML text, `<` is typically encoded as `&lt;`; in URL query components, spaces are percent-encoded; in JSON, quotes and control characters are represented by the serializer according to JSON syntax.

**Double encoding** occurs when the same encoding operation for the same context is applied repeatedly to already-encoded output. Example:

| Value | Result |
| --- | --- |
| Original data: `<` | Single HTML encoding: `&lt;` |
| Passing the above result through an HTML encoder again | `&amp;lt;` |

The browser renders `&amp;lt;` as the literal text `&lt;`, rather than displaying `<` as expected. This is commonly a display bug, but it can also cause application layers to disagree on whether data is raw or already escaped.

Double encoding commonly appears when:

- A controller manually calls HTML escape and the template engine then auto-escapes again.
- A service stores an escaped string in the database, and another screen escapes it again.
- An API returns HTML-escaped data even though clients may consume it in JSON, mobile UI, or another context.
- Middleware, helpers, and components all apply an encoder without a clear responsibility contract.
- A developer encodes a URL component in a service, and another layer encodes that same component again.

Not every string containing multiple escape sequences is a bug. If a value is placed inside a URL query component and that URL is placed inside an HTML `href` attribute, the application must protect both URL component syntax and HTML attribute syntax. Two different encoders protect two nested contexts; this is context-appropriate encoding, not repeated application of the same encoder.

## 2. Separating raw data, canonicalization, and output encoding

To avoid ambiguity, distinguish the following data forms:

| Form | Meaning | Example |
| --- | --- | --- |
| Input bytes | Bytes from HTTP/file/queue before decoding | UTF-8 bytes of a request body. |
| Parsed value | Unicode string or typed value after parser and validation | Display name string `An & Bình`. |
| Canonical value | Standardized representation per business rules, if needed | Username normalized to NFC per policy. |
| Encoded value | Representation specific to a single sink | HTML text `An &amp; Bình`. |

Canonicalization is not output encoding. Unicode normalization, URL normalization, or path normalization aims to unify interpretation before comparison or checking. Output encoding aims to protect the syntax of the destination where data is inserted. Sanitization transforms structured content against an allowlist, such as rich-text HTML. Do not conflate these techniques.

The processing flow should typically follow:

```text
Input bytes
    │ decode once per protocol
    ▼
Parse + validation
    │
    ▼
Canonicalize if business logic requires
    │
    ▼
Business value (stored/transmitted in canonical form)
    │
    ├── HTML text      → HTML text encoder / textContent
    ├── HTML attribute → attribute encoder / template auto-escape
    ├── URL component  → URL API / percent-encode component
    ├── JSON           → JSON serializer
    ├── SQL            → prepared statement
    └── Log            → structured logger + redaction
```

Do not apply generic labels such as `safeString` or `alreadyEncoded` without specifying the context. A string safe in HTML text is not necessarily safe in an HTML attribute, JavaScript, URL, CSS, SQL, or the shell.

## 3. Rules of responsibility across layers

### 3.1. Decode at boundaries, encode at sinks

On input, the protocol parser is responsible for decoding bytes into values according to the declared encoding. For example, a framework parses query strings or JSON bodies under HTTP/API rules. On output, the layer actually constructing HTML, URLs, JSON, or queries is responsible for protecting that context.

Practical rules:

1. Identify the input protocol and encoding; decode strictly once using a standard parser.
2. Validate and canonicalize according to field semantics before storing or using in logic.
3. Store business data in canonical form, without tying it to a specific UI's encoding.
4. At output time, identify the exact sink and use the encoder or API dedicated to that sink.
5. Check whether the framework already encodes automatically; avoid adding manual encoders if templates or serializers already do so.
6. Do not decode output to "unescape" it before passing it to another sink. Return to the canonical value from a trusted source or pass it via an explicit data contract.

### 3.2. Each layer performs only its assigned role

| Layer | Responsibility | Should not do |
| --- | --- | --- |
| HTTP/parser | Parse protocol, decode per declared charset/encoding, reject malformed data | Guess encoding or repeatedly decode parsed data. |
| Validation/domain | Check types, value ranges, and business rules | HTML-escape all strings prior to storage. |
| Service/repository | Process and store canonical business values | Return UI-specific escaped strings as a shared contract. |
| API serializer | Serialize objects into standard JSON | Manually JSON-escape values and then call the serializer again. |
| Template/view | Encode per HTML context or use safe DOM APIs | Manually escape and also rely on auto-escaping without understanding configuration. |
| Client UI | Render text via text APIs or escaping-aware components | Assign untrusted data to `innerHTML` to "decode entities". |
| Logging | Record structured fields, escape control characters, and redact | Log HTML-escaped strings or raw tokens as a generic safe record. |

Responsibility boundaries must be documented in architecture and checked during code review. If an application uses an auto-escaping template engine, the convention can be that controllers always return un-HTML-escaped values and templates encode automatically. If a component requires sanitized HTML, its data type and API must make clear that it expects sanitized rich text.

## 4. HTML: avoiding double escaping

In HTML, the data's position determines the encoder needed. HTML text nodes, quoted attributes, URLs inside attributes, and JavaScript inside `script` tags are distinct contexts.

### 4.1. HTML text nodes

For plain text, use template engine auto-escaping or a DOM API such as `textContent`:

```js
const message = "An & Bình";
messageElement.textContent = message;
```

The browser renders `An & Bình` as text. There is no need to call HTML escape before assigning to `textContent`; the API handles placing content into the text node.

When using a template engine:

```html
<p>{{ displayName }}</p>
```

In this example, assume `{{ ... }}` is the configured auto-escaping syntax of the template engine. The controller passes `displayName` as a business value. If the controller already turned `&` into `&amp;`, the template may escape `&` a second time, producing `&amp;amp;`.

Do not disable auto-escaping just to fix a screen suffering from double encoding. First find which layer is encoding redundantly and fix that layer's contract. Disabling auto-escaping can turn a display bug into an XSS vulnerability.

### 4.2. HTML attributes

Values placed in attributes must be quoted and encoded for the HTML attribute context. Use template engine auto-escaping or DOM APIs:

```js
linkElement.setAttribute("title", displayName);
```

Do not concatenate strings to build markup:

```js
// Avoid concatenating markup strings from untrusted data.
const markup = '<span title="' + displayName + '">...</span>';
```

Assigning a value to a fixed attribute via an API lets the browser manage attribute boundaries. Do not allow input to determine attribute names, add event attributes like `onclick`, or construct arbitrary markup.

### 4.3. URLs inside HTML attributes

This is an important example of valid multi-layer encoding. Suppose you need to build a search link with a user-supplied query. First, a URL API must encode the query component; then, when the URL is placed into an HTML `href`, the template must encode the HTML attribute.

```js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", searchTerm);
const href = url.toString();
```

The template can render:

```html
<a href="{{ href }}">Search</a>
```

Here `URLSearchParams` handles the query component. Template auto-escaping handles the HTML attribute. For example, a URL containing `&` between query parameters will be represented in the HTML source as `&amp;`; when the HTML parser reads the attribute, the URL value is restored with the exact `&`. Two encoding layers protect two distinct grammars.

Do not call an HTML encoder before passing `href` into an auto-escaping template. Nor should you use an HTML encoder to replace URL component encoding. Avoid `encodeURIComponent()` on the entire URL because it encodes structural delimiters such as `:`, `/`, `?`, and `&`.

### 4.4. Rich-text HTML

If the product allows users to write rich text, an allowlist-based HTML sanitizer can transform content to keep only permitted tags, attributes, and protocols. This is sanitization, not output encoding.

The workflow should be:

- Parse and sanitize using a dedicated, maintained library with a specific allowlist.
- Store sanitized rich-text content under an explicit separate contract if reuse is needed.
- When rendering, use the exact API/template slot designated for sanitized HTML and do not mix it with plain text.
- Do not call the sanitizer repeatedly as a substitute for managing data state; also do not trust a "sanitized" label if the content was edited afterward.

A template engine will escape the entire rich-text string into plain text if a standard text slot is used. Rendering sanitized HTML requires an intentional API that stands out clearly in code review. Do not use `innerHTML` for plain strings merely to avoid displaying entities.

## 5. URLs and percent-encoding

URL encoding applies per component according to URL rules, typically path segments or query parameters. Percent-encoding converts component bytes into `%HH` form. It is not the same as HTML encoding and should not be applied repeatedly.

For example, the string `A&B` when used as a query value must be represented so that `&` does not become a delimiter between two parameters. Use a URL API:

```js
const url = new URL("https://app.example/search");
url.searchParams.set("q", "A&B");
console.log(url.toString());
```

The URL API is responsible for serializing query parameters. Do not call `encodeURIComponent()` first and pass the already-encoded string into `searchParams.set`, because `%` can be encoded as `%25`, creating double encoding.

### 5.1. Encode each component

Do not encode an entire URL as a single string. A URL consists of scheme, authority, path, query, and fragment. Use a URL parser/builder to set each part:

- Path segment: encode individual segments without encoding the `/` separators between segments.
- Query parameter: use `URLSearchParams` or an equivalent API.
- Fragment: encode using appropriate component rules if data is placed in the fragment.
- Scheme and host: parse and validate against an allowlist; percent-encoding does not prove a URL is safe for redirection.

### 5.2. Do not decode repeatedly

Frameworks typically parse and percent-decode query/path parameters before passing values to handlers. If the application invokes decoding a second time, a string containing `%25` or encoded sequences may transform into different characters after initial validation.

Example of a workflow bug:

```text
Raw URL component
    │ framework parse/decode
    ▼
Application value
    │ decode again (violates contract)
    ▼
Value differs from validated value
```

Decode only at the protocol boundary, using the proper parser and strictly once. If an API receives literal `%2F` as text data, keep it as the post-parse text value per contract; do not additionally interpret it as `/`.

## 6. JSON: let the serializer take responsibility

A JSON serializer converts objects into JSON text and escapes necessary characters according to the JSON standard. Do not manually call JSON escaping on individual fields before passing the object to `JSON.stringify()` or the framework serializer.

```js
const payload = {
  displayName: "An & Bình",
  note: "First line\nSecond line"
};

const json = JSON.stringify(payload);
```

Clients receiving JSON should parse it with a JSON parser. If the server stored `&amp;` in `displayName`, the JSON serializer will serialize that literal entity string; a client displaying it via a text component will show `&amp;` instead of `&` to the user.

JSON encoding is not HTML encoding. A JSON response returned with `Content-Type: application/json` should not be HTML-escaped prior to serialization. When the client inserts a JSON field into the DOM, the client must use text APIs or template auto-escaping at the display point.

Avoid embedding raw JSON into `script` tags via string concatenation. If data must be passed from server to page, prefer a JSON endpoint or a framework mechanism designed safely for the script context. `JSON.stringify()` guarantees JSON syntax, but does not automatically resolve every risk when the result is placed directly inside an HTML `script` context.

## 7. JavaScript and CSS contexts

Do not place untrusted data directly into JavaScript or CSS code. HTML output encoding does not automatically protect these contexts.

Prefer:

- Passing data via JSON/APIs and using it in JavaScript as data.
- Assigning text via `textContent`, fixed attributes via DOM APIs, and URLs via URL APIs.
- Not concatenating input into inline event handlers, script sources, CSS selectors, or style strings.
- If a legacy architecture forces embedding data into a script, use a serializer/encoder dedicated to that exact script context and test closing tags, quotes, slashes, and special Unicode characters. Removing direct embedding is usually the better solution.

For example, instead of constructing script from strings:

```js
// Avoid: data becomes part of source code.
const script = "showName('" + displayName + "')";
```

keep data separate from source code:

```js
showName(displayName);
```

CSS also has its own grammar and parser. Do not concatenate client data into CSS rules or selectors. If a class needs to be selected, map the input value through an enum/allowlist to a fixed class.

## 8. SQL, shell, and logs: do not use an HTML encoder

Double encoding often occurs when a single "escape everything" helper is used across many places. This is wrong because each sink has its own mechanism:

| Sink | Correct approach | Avoid |
| --- | --- | --- |
| SQL | Prepared statements / parameterized queries; allowlist column names / sort directions | HTML-escaping or concatenating SQL strings. |
| Shell/process | Dedicated API; pass executable and arguments separately, avoid invoking a shell if possible | URL/HTML encoding then concatenating into a command string. |
| Log | Structured logger, escape control characters, and redact secrets | HTML-escaping entire logs or logging raw tokens/cookies directly. |
| HTTP response header | Header-setting API, validate values, and reject disallowed CR/LF | Using an HTML encoder or concatenating headers manually. |

SQL example:

```ts
await db.query(
  "SELECT id, display_name FROM users WHERE email = ?",
  [email]
);
```

Query parameters are transmitted as data by the driver. Do not HTML-escape `email` before parameterizing; doing so can alter stored data or cause comparisons to fail to match.

For logs, use structured fields such as `actorId`, `requestId`, and `validationErrorCode`; redact `Authorization`, session cookies, passwords, tokens, and sensitive personal data. The logger must handle newlines/control characters so a single value cannot forge fake log entries. HTML entities are not a log protection mechanism.

## 9. Storing and passing data across multiple services

### 9.1. Store business values, not a version escaped for one screen

Suppose a display name is `An & Bình`. If the API layer HTML-escapes and stores `An &amp; Bình`, other clients will receive HTML-coupled data. A mobile app may show `&amp;` literally; an email template may escape it again; a CSV export job may write incorrect content.

Store business values in a standard storage encoding—typically Unicode in the database—after parsing, validating, and canonicalizing per field rules. When displaying in HTML, HTML-encode; when serializing JSON, use a JSON serializer; when generating CSV, apply CSV rules; when logging, use a structured logger.

Do not use the database to store "safe HTML" unless that column is explicitly defined as rich-text content sanitized under a specific policy. Even when sanitized, rendering must still follow the API dedicated to sanitized HTML.

### 9.2. Contracts between services

Internal services also need clear contracts. A service should return business values over JSON, not `htmlEscapedName`, unless the API genuinely serves HTML. Receiving services should not guess and decode HTML entities.

Define clearly:

- Wire format encoding, such as UTF-8 JSON.
- Which fields are plain text, which are sanitized rich text, and which are URLs or identifiers.
- Which service is responsible for parsing/validating and canonicalizing.
- Which layer constructs the final HTML/URL/JSON and which encoder is used.
- How versioning is handled when schemas or sanitizer policies change.

When data crosses multiple services, preserve field types and semantics in the schema. Do not use generic field names like `safeValue` without stating which context it is safe in.

### 9.3. Do not "unescape" via general decoding

When the UI displays `&amp;lt;`, reflexively calling an HTML entity decoder may mask the symptom while introducing risk. If the value comes from an unknown source, decoding can turn entities back into syntactic characters that then reach an unsafe sink.

To fix:

1. Identify the first layer that encoded the value.
2. Identify which layer is encoding it again and why.
3. Fix the contract so business data is stored/transmitted in canonical form.
4. Let the proper sink encode once according to context.
5. Only convert legacy data via a migration aware of each record's source and state; do not bulk-decode all strings because doing so may alter valid user-entered content.

## 10. End-to-end example

Suppose a user enters the search term `Cà phê & trà`. The application needs to save search history, return a JSON API response, and display a result link.

```ts
// 1. Request parser has decoded the query per HTTP.
const query = parseSearchQuery(request);

// 2. Validate and canonicalize per search rules.
const term = validateSearchTerm(query.q);

// 3. Store business value without HTML/URL encoding.
await historyRepository.save({ actorId: actor.id, term });

// 4. Construct URL using API; query parameter is component-encoded.
const resultUrl = new URL("/search", PUBLIC_BASE_URL);
resultUrl.searchParams.set("q", term);

// 5. API returns object via framework's JSON serializer.
return response.json({ term, resultUrl: resultUrl.toString() });
```

On the client:

```js
// Client's JSON parser has created the object.
searchTermElement.textContent = response.term;
resultLinkElement.setAttribute("href", response.resultUrl);
```

Here `textContent` renders the search term as text; `URLSearchParams` handles the query component; the DOM API sets the link attribute. If the server renders HTML instead of returning JSON, template auto-escaping must handle HTML text and the `href` attribute. Do not HTML-escape `term` before saving or returning JSON.

## 11. Testing double encoding and context-specific encoding

Testing should verify both business values and final representations at each sink. Looking at a single output string may not tell you whether it was encoded properly or repeatedly.

### 11.1. Testing by layer

- Parser unit tests: bytes/queries are decoded per contract; no repeated decoding occurs.
- Domain/service unit tests: stored and returned values preserve business content after canonicalization.
- Template/renderer unit tests: HTML text and attributes are automatically encoded strictly once.
- API integration tests: JSON is properly serialized; `Content-Type` is accurate; fields are not HTML-escaped prior to serialization.
- Browser tests: content renders as text; URLs navigate properly; data is not interpreted as markup.
- Log tests: newlines/control characters do not forge log records; secrets are redacted.

### 11.2. Suggested test dataset

| Business input | Expected HTML text in source | What to confirm |
| --- | --- | --- |
| `An & Bình` | `An &amp; Bình` | Displays `&` properly, not `&amp;`. |
| `A < B` | `A &lt; B` | Displays as text, creating no HTML element. |
| `"Xin chào"` | Quotes properly encoded when in an attribute | Attribute stays inside quotes and is not broken. |
| `&lt;` (user enters literal) | `&amp;lt;` | Displays literal `&lt;`, does not auto-decode into `<`. |

The case where a user enters literal `&lt;` is very important. The encoder must treat this as original data and escape `&`; it must not assume every entity-looking string is the output of prior encoding. If the application auto-decodes entities before rendering, user content can be altered.

For URL components, test values containing spaces, `&`, `=`, `%`, `#`, `?`, Vietnamese diacritics, and Unicode. Check that the URL parses back to the exact original query value once. Verify there is no extra `%25` from repeated encoding and no additional decoding after the framework has parsed it.

### 11.3. Detecting repeated encoding in legacy data

If the system previously stored HTML-escaped strings, you cannot safely conclude that every value containing `&amp;` was encoded. Users may genuinely have entered `&amp;` as text. Inspect the write source, code version, timestamp, and field type; use an audited migration with backups, verification sampling, and rollback capability. Do not run a single decode command across the entire database.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Escaping in the controller and template auto-escaping again | Entities are encoded twice, rendering incorrectly. | Choose one layer to own HTML encoding and pass canonical data to the template. |
| Storing HTML-escaped strings in the database | Every consumer in other contexts must deal with entities; prone to double encoding or corrupted display. | Store business data; encode at output time. |
| HTML-escaping before JSON serialization | Clients receive HTML entities as actual data. | Use a JSON serializer; clients render using text APIs or appropriate templates. |
| Calling `encodeURIComponent` then `URLSearchParams.set` | `%` gets re-encoded, producing wrong query values. | Pass raw values to the URL API so it component-encodes once. |
| Encoding the entire URL | Breaks scheme/path/query structure and produces invalid URLs. | Parse the URL and encode each component separately. |
| Decoding entities to fix UI display | Can turn data into syntax at a subsequent sink. | Fix the redundant encoding layer; do not decode speculatively. |
| Disabling auto-escaping to fix double encoding | Can open a path to XSS. | Keep auto-escaping; remove redundant encoders in earlier layers. |
| Using a single `escape()` function for all sinks | Encoder mismatches context, potentially corrupting data while failing to protect the sink. | Use dedicated APIs for HTML, URLs, JSON, SQL, shell, and logs. |
| Calling a sanitizer multiple times or treating it as an encoder | Content changes unpredictably; may still render in the wrong context. | Separate sanitization from output encoding and explicitly manage rich-text types. |

## 13. Review checklist

- [ ] Data is decoded at protocol boundaries per defined encoding without repeated decoding.
- [ ] Validation and canonicalization are performed before using data in business logic.
- [ ] Databases and services store/transmit business values, not an HTML-escaped version for a single UI.
- [ ] Each sink clearly identifies its context: HTML text, attribute, URL component, JavaScript, JSON, SQL, shell, or log.
- [ ] Framework auto-escaping/serializers are verified; no manual encoders duplicate automatic ones.
- [ ] URLs are parsed/built with standard APIs; individual components are encoded rather than the entire URL.
- [ ] For nested contexts, each layer uses the proper encoder for its grammar (e.g., URL component then HTML attribute).
- [ ] JSON uses the right serializer; clients parse JSON and render text using safe APIs.
- [ ] Rich text is rendered only through an allowlist sanitizer flow and dedicated API; plain text does not enter `innerHTML`.
- [ ] Do not decode to "unescape" without knowing the exact origin, encoding, and number of encodings.
- [ ] SQL uses parameterized queries; processes use argument-passing APIs; logs are structured and redact secrets.
- [ ] Tests cover `&`, `<`, quotes, literal entity strings, `%`, `#`, Unicode, and multi-layer data flows.
- [ ] Legacy pre-encoded data is handled via audited migration with rollback, not speculative bulk decoding.

## Conclusion

Avoid double encoding by keeping business data in canonical form across parsers, services, and storage; encode only at the sink according to the exact context. Template engines and JSON serializers typically provide automatic mechanisms, so understand the framework's responsibilities before adding manual encoders. When data resides in nested contexts, multiple different layers of encoding may be required, such as URL components followed by HTML attributes; what must be avoided is repeating the same encoding or arbitrarily decoding to reverse it. Clear rules between layers keep UI display accurate, APIs consistent, and reduce the risk of XSS, injection, and interpretation bugs.
