# Output Encoders at Every Sink

An input value may pass through multiple processing layers before being displayed or transmitted outside the application. It might be stored in a database, sent through a message queue, read from an import file, or received from a partner service. When the value reaches its final point of use (sink), that sink's parser interprets it according to a specific grammar: HTML, JavaScript, URL, CSS, JSON, SQL, shell, HTTP headers, logs, or the filesystem.

A secure architecture must preserve data semantically throughout processing and apply output encoding or a safe API right at each sink. No single encoded string is safe for every context. HTML encoding does not protect SQL; URL encoding does not verify the destination URL; JSON serialization does not make data safe when arbitrarily embedded into HTML; shell escaping does not replace an argument array.

This lesson explains how to design source-to-sink flows, select encoders or APIs matching the final parser, avoid double encoding, and test every output point. The module's goal is to control untrusted data entering and leaving the application, distinguishing validation, canonicalization, sanitization, and output encoding to prevent injection, XSS, unsafe file handling, and data leaks.

## 1. A Sink Is Where Data Is Interpreted

A sink is not necessarily an HTML page. Any component that receives data and interprets it according to a format can be a sink:

- Browser parser reading HTML, attributes, JavaScript, or CSS.
- URL parser and router interpreting scheme, host, path, query, and fragment.
- JSON parser or client SDK reading responses.
- Database parser processing SQL statements.
- Shell or child process parsing commands and arguments.
- HTTP server/client processing headers and protocol metadata.
- Log collector, SIEM, terminal, or dashboard displaying logs.
- Spreadsheet opening CSV or TSV.
- Filesystem interpreting paths, filenames, symbolic links, and permissions.
- Email client or notification renderer interpreting subject, headers, and HTML body.

A single value may flow to multiple distinct sinks. For example, an uploaded filename might appear in an HTML dashboard, logs, a `Content-Disposition` response header, a CSV export, and object storage metadata. Each emission must apply controls suitable for its recipient.

## 2. Source-to-Sink Architecture

The design should clearly separate stages:

~~~text
Untrusted sources
 request / file / message / database / partner API
             |
             v
 Parse per format + resource limits
             |
             v
 Canonicalize per contract (if needed)
             |
             v
 Validate schema + business rules + authorization
             |
             v
 Store data semantically, not pre-encoded for UI
             |
             v
 Select final sink
   +---------+---------+---------+
   |         |         |         |
  HTML      URL       SQL      Shell
   |         |         |         |
  HTML     URL API   Bind     Arg array
 encoder   + allow   params   shell=false
   |         |         |         |
   +---------+---------+---------+
             |
             v
    Log / JSON / CSV / Header / File
      separate control at each sink
~~~

The decision point is where the data is finally interpreted. Do not encode prematurely merely because the data is about to be stored. Do not take a value encoded for a previous context and assume the next context is also safe.

## 3. Distinguishing Control Layers

| Layer | Purpose | Example |
|---|---|---|
| Parsing | Convert bytes/text into structured data per format | JSON parser, URL parser, multipart parser |
| Canonicalization | Convert to a canonical representation per contract | Decode URL component once, Unicode NFC when required by business logic |
| Validation | Check types, ranges, formats, lengths, and business rules | `pageSize` within bounds; enum within allowed set |
| Authorization | Check whether the caller has permission to perform the operation on the resource | Check tenant/owner before returning a file |
| Sanitization | Retain allowed structure within a structured format | Parser- and allowlist-based HTML sanitizer |
| Output encoding | Represent data so the sink's parser treats it as data | HTML text encoding, attribute encoding |
| Safe API / parameterization | Avoid building source code from data | `textContent`, SQL bind parameters, process argument arrays |

These layers complement one another. Validation does not replace output encoding; output encoding does not replace authorization; sanitization does not replace parser limits; SQL parameterization does not protect HTML output.

## 4. Control Selection Matrix by Sink

| Sink | Preferred | Must not rely on |
|---|---|---|
| HTML text | `textContent`, text nodes, template auto-escaping | `innerHTML` with plain text |
| HTML attribute | DOM properties/framework binding, attribute encoding, fixed attribute names | Concatenating raw values into markup or event handlers |
| URL | URL parser, scheme/host/port allowlist, proper component encoding | Percent-encoding as proof of a safe URL |
| JavaScript | Never embed data into source; JSON endpoints and DOM APIs | String concatenation, `eval`, inline handlers |
| CSS | Fixed classes/tokens, property allowlists | Concatenating input into stylesheets or selectors |
| JSON | Standard serializer and DTO field allowlist | Manually building JSON via string concatenation |
| SQL | Prepared statements/bind parameters; identifiers via allowlist | HTML/URL encoding or manual escaping |
| Shell/process | Fixed executable, argument array, `shell: false` | Concatenating command strings or custom shell quoting |
| HTTP header | Header creation API, reject CR/LF and control characters | Concatenating raw input into header lines |
| Log | Structured logging, validation, redaction | Concatenating raw input into log lines |
| CSV/spreadsheet | CSV serializer and formula injection policy | Merely quoting fields and assuming spreadsheets will not execute formulas |
| Filesystem | Server-generated names, containment, least-privilege ACLs/permissions | String encoders or client-supplied paths |

## 5. HTML Text: Encode at Render Time

For content that only needs to be displayed, use APIs that create text nodes. The browser renders special characters as text rather than parsing them as elements:

~~~js
const message = document.createElement('p');
message.textContent = untrustedMessage;
container.append(message);
~~~

In server-side templates, keep auto-escaping enabled and verify the framework escapes the HTML text context properly. Do not use `raw`, `safe`, triple braces, or `innerHTML` helpers to display untrusted text.

For example, a string resembling markup must be rendered verbatim when the product requires only plain text:

~~~text
Input:  <img src=x onerror=alert(1)>
Desired output on page: display the literal string as text
~~~

There is no need to hand-roll character replacement functions when the framework already provides context-appropriate encoders. Hand-rolled encoders easily miss characters, entity rules, or parser quirks.

## 6. HTML Attributes: Attribute Names and Types Must Be Fixed

Attribute context differs from HTML text. Prefer DOM properties or framework bindings with fixed attribute names:

~~~js
const image = document.createElement('img');
image.alt = untrustedAltText;
image.title = untrustedTitle;
image.src = validatedImageUrl;
container.append(image);
~~~

Do not let data choose attribute names, and never place input into event attributes like `onclick`, `onerror`, or `onload`. Use quoted attributes in templates and encoders targeting the HTML attribute context.

If an attribute holds a URL, two separate steps are required: validate the URL against policy and protect the HTML attribute boundary. Attribute encoding does not block `javascript:` or non-allowlisted hosts; URL validation does not replace attribute encoding when building markup.

## 7. URLs in `href`, `src`, and Redirects

URLs have multiple components, each with its own rules. `encodeURIComponent` is suitable for a single component like a query value; it is neither a full-URL encoder nor a destination allowlist.

Use the URL API to construct queries:

~~~js
const url = new URL('/search', 'https://app.example.com');
url.searchParams.set('q', untrustedSearchText);
const href = url.pathname + url.search;
~~~

If accepting a full URL from a user, parse it first and then validate scheme, host, port, and business constraints:

~~~js
function validateRedirectTarget(raw) {
  const url = new URL(raw, 'https://app.example.com');
  const allowedOrigins = new Set(['https://app.example.com']);

  if (!allowedOrigins.has(url.origin) ||
      !['https:', 'http:'].includes(url.protocol)) {
    throw new Error('Redirect target is not allowed');
  }
  return url.pathname + url.search + url.hash;
}
~~~

The example above permits redirects only to the configured origin. If business logic requires external hosts, use an exact allowlist and restrict ports. Do not use `startsWith`, `includes`, or loose hostname regexes. Do not derive the base origin from an untrusted `Host` header.

After a URL is validated, placing it into HTML `href`/`src` still requires DOM properties or attribute encoding. For HTTP redirects, use the framework's redirect response API and validate the target before calling it.

## 8. JavaScript Context: Avoid Embedding Data in Source

The safest approach is not to interpolate data into JavaScript source at all. Fetch data via a JSON API and update the DOM with safe APIs:

~~~js
const response = await fetch('/api/profile');
const profile = await response.json();
document.querySelector('#display-name').textContent = profile.displayName;
~~~

Do not build scripts using template literals with user data, do not place input into inline event handlers, and do not pass strings to `eval`, `Function`, or `setTimeout`.

If a legacy system forces embedding JSON into HTML, use a serializer specifically designed for the HTML script context that handles sequences capable of closing the `script` element and parser-sensitive characters. `JSON.stringify` alone does not guarantee safety across all HTML embedding positions. Prefer a separate JSON response endpoint.

## 9. CSS Context: Avoid Dynamic CSS from Input

CSS has its own grammar. A value harmless in plain text can become syntax when interpolated into a stylesheet, selector, or `style` attribute.

Prefer mapping user selections to fixed classes or tokens:

~~~js
const themes = new Map([
  ['compact', 'theme-compact'],
  ['comfortable', 'theme-comfortable']
]);

const className = themes.get(requestedTheme);
if (!className) throw new Error('Unsupported theme');
element.classList.add(className);
~~~

Do not concatenate input into CSS selectors, property names, stylesheets, or `style` attributes. If forced to accept a CSS value such as a color, parse it against the narrow grammar of that specific property and allowlist values/formats; there is no general-purpose CSS encoder that replaces validation.

## 10. JSON Responses: Serializers and Schemas

A JSON serializer preserves proper JSON grammar for quotes, backslashes, and control characters. Do not assemble responses via string concatenation:

~~~js
res.json({
  id: record.id,
  displayName: record.displayName,
  status: record.publicStatus
});
~~~

Use a response DTO or schema to return only allowed fields. Valid JSON does not imply the data is authorized to be disclosed; never return tokens, password hashes, internal flags, or fields belonging to other tenants.

If JSON is embedded directly into HTML or a script, that is a different context from an HTTP JSON response. Use a dedicated serializer/embedding helper or move the JSON to a separate endpoint.

## 11. SQL: Parameterization Instead of Output Encoding

SQL injection occurs when data is mixed into SQL source statements. HTML, URL, or JSON encoding does not protect a SQL parser. Use prepared statements or bind parameters for all values:

~~~js
const result = await pool.query(
  'SELECT id, display_name FROM users WHERE email = $1',
  [email]
);
~~~

Table names, column names, operators, and sort directions typically cannot be bound as values. Map selections to fixed fragments from an allowlist; do not concatenate arbitrary identifiers.

After reading data from the database, it still must be encoded for the next output sink. A record queried safely with parameters can still contain user-entered HTML and cause stored XSS if rendered with `innerHTML`.

## 12. Shell and Processes: Pass Arguments Separately

When invoking system programs, use a fixed executable and an argument array; disable shell parsing. Validate options and values against the target program's contract:

~~~js
spawn('/usr/local/bin/report-tool', ['--format', 'pdf', '--', inputPath], {
  shell: false,
  cwd: jobDirectory,
  env: { PATH: '/usr/bin:/bin' }
});
~~~

An argument array prevents the shell from interpreting metacharacters as shell syntax, yet the child program still has its own option semantics. Use `--` when supported by the tool to mark the end of options; validate paths, and restrict process privileges and working directory.

Do not concatenate command strings from requests, and do not write a generic quoting function across shells. Child process stdout/stderr is also untrusted data: bound its size, log it structurally, and encode it when displayed.

## 13. HTTP Response Headers

Headers have their own syntax, and control characters such as CR/LF can cause response splitting or corrupt headers if concatenated directly. Use the framework's header API, reject CR/LF, and bound length:

~~~js
function setDownloadName(res, fileName) {
  if (typeof fileName !== 'string' || /[\r\n\u0000]/.test(fileName) ||
      Buffer.byteLength(fileName, 'utf8') > 255) {
    throw new Error('Invalid download filename');
  }
  res.attachment(fileName);
}
~~~

For `Content-Disposition` and Unicode filenames, prefer framework APIs/libraries that build headers per RFC 6266/5987 rather than concatenating strings manually. Do not use a raw filename as a storage path. Validating header values does not replace authorization or file access policies.

## 14. Logs and Audit Output

Logs are a sink. Raw input may contain newlines, tabs, control characters, or sensitive content. Use structured logging so fields are serialized separately:

~~~js
logger.info({
  event: 'document.exported',
  requestId: validatedRequestId,
  documentId: document.id,
  outcome: 'success'
});
~~~

Limit field lengths, redact tokens/cookies/PII, and do not log raw request bodies solely for debugging. If logs are exported to plain text, CSV, or an HTML dashboard, apply additional handling for the target format. Do not assume JSON logs are automatically safe when rendered via `innerHTML`.

## 15. CSV and Spreadsheet Formula Injection

CSV quoting protects the delimiter/quote structure of CSV, yet spreadsheets can interpret cells beginning with characters such as `=`, `+`, `-`, or `@` as formulas. Therefore, CSV serialization must be distinguished from formula injection defense.

When exporting data from untrusted sources:

- Use a compliant CSV serializer to quote delimiters, quotes, and newlines.
- Identify the target spreadsheet clients and the policy for cells that could be interpreted as formulas.
- Optionally prefix an apostrophe or transform cells according to a published export policy; test how Excel/LibreOffice open the file.
- Do not alter the underlying stored data solely to accommodate CSV.
- Consider exporting another format if exact data preservation is required without triggering formula evaluation.

No single prefix measure guarantees identical behavior across every spreadsheet and import method. Test with actual user applications and document data trade-offs.

## 16. Filesystem and Filenames

The filesystem is not protected by output encoding. Paths are resource identifiers that require design-level controls and OS permissions:

- Generate random storage names on the server; store the original name separately as metadata.
- Reject absolute paths and separators when a field is strictly a filename.
- Resolve paths beneath a fixed base directory and verify containment.
- Handle symbolic links/reparse points and race conditions using platform APIs.
- Use exclusive file creation operations to prevent overwrites.
- Store uploads in quarantine outside the web root with least-privilege workers.

Do not concatenate client-supplied filenames directly into paths. Do not treat `path.normalize` or `path.resolve` as a complete sandbox; filesystem permissions must limit blast radius if path checks fail.

## 17. Rich HTML: Sanitization Differs from Encoding

If the product allows users to author rich HTML, HTML text encoding will render markup as literal text, whereas raw HTML can introduce XSS. Use a parser-based sanitizer with an allowlist of tags, attributes, and URL schemes:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});
richContent.innerHTML = clean;
~~~

This is only an illustrative policy. Keep the sanitizer updated, validate URLs in `href`, configure according to product needs, and write regression tests. A sanitized HTML fragment is suitable only for an HTML fragment sink; never reuse it in JavaScript, CSS, SQL, shell, or logs.

Sanitization should happen when accepting or preparing rich-text content under a defined policy; output must still be rendered in the right context. If the data moves to another sink, do not carry over the assumption that it is safe.

## 18. Store Raw Semantic Data or Encoded Data?

Normally, store data in its business semantic form—do not pre-store HTML-encoded, JavaScript-escaped, or URL-encoded values just for the convenience of one screen. Encoding at storage time ties data to a single output format, causing double encoding or garbled display when the same data is used in another context.

Exceptions exist when the storage format is explicitly defined, such as rich HTML content sanitized under a versioned policy. In that case, document the semantics, sanitizer/policy version, and how to reprocess when policy changes. Never label that data a "safe string" usable everywhere.

When reading legacy data, treat it as untrusted until its origin, schema, and processing history are known. Databases, caches, queues, and file imports can all contain data from unprotected flows.

## 19. Avoiding Double Encoding and Wrong-Order Encoding

Double encoding occurs when the same value is encoded multiple times for the same context. For example, `&` becomes `&amp;`, and then `&` inside the entity is encoded again into `&amp;amp;`. The rendered output is corrupted and can lead to inconsistent decoding across layers.

Ways to reduce mistakes:

- Keep raw semantic values in the domain model.
- Avoid generic variable names like `safeValue`; use names expressing context where needed, such as `htmlText` or `urlQueryValue`.
- Encode at the final sink, right before invoking the output API.
- Do not re-decode already parsed data unless the contract explicitly requires it.
- Do not reuse an encoder from a previous context for a later context.
- Test round-trips and actual output against the target parser.

If a value is rendered across two sinks, perform two independent transformations from the original semantic value. Do not take an HTML-encoded string and feed it onward into JavaScript or SQL.

## 20. Frameworks and Libraries: Choose APIs with Clear Contracts

Prefer APIs with explicit semantics rather than building custom encoders:

| Need | API/pattern to look for |
|---|---|
| HTML text | Template auto-escaping, DOM `textContent` |
| HTML attribute | Framework binding, DOM properties, attribute encoders |
| Rich HTML | Maintained parser-based sanitizer |
| URL | WHATWG URL API, `URLSearchParams`, policy allowlist |
| JSON | Framework JSON serializer |
| SQL | Driver prepared statements/query builders with bind parameters |
| Shell | Process APIs taking executable and arguments separately |
| HTTP headers | Framework header APIs and validation |
| Logging | Structured loggers and redaction processors |
| CSV | CSV writers/serializers, spreadsheet export policy |

Read documentation for your exact framework version. An API named `escape`, `sanitize`, or `safe` is not enough to determine which context it protects. Verify input types, output context, error behavior, and options that disable escaping.

## 21. Testing Output at the Sink

Tests must verify how the target parser interprets the result, not just check whether the output string contains expected characters.

Test groups:

- HTML text: markup-like input renders as text; no elements or events are created.
- HTML attribute: quotes, whitespace, and control characters do not break out of the attribute; dynamic attribute names are disallowed.
- URL: schemes/hosts/ports outside the allowlist are rejected; query components are properly encoded; relative URLs resolve against a fixed base.
- JavaScript: input cannot close a script element or become executable source; prefer no dynamic inline source.
- CSS: non-allowlisted tokens are rejected; no arbitrary selectors/properties are created.
- JSON: serializer outputs valid JSON; DTOs do not expose internal fields; HTML embedding is tested separately.
- SQL: values containing quotes/keywords stay bound; identifiers come solely from an allowlist.
- Shell: metacharacters do not become shell syntax; option semantics and paths are checked.
- Headers: CR/LF and control characters are rejected; Unicode filenames use standard APIs.
- Log/CSV: newlines, formula prefixes, Unicode, and sensitive data follow policy.
- Filesystem: traversal, absolute paths, symlinks, and overwrites are controlled.

Use integration tests with a real browser/parser for HTML, URL, and CSP-related behavior when needed. Unit tests covering only a helper can miss a framework disabling auto-escaping or a template using a raw helper on another route.

## 22. Taint Flow Testing and Code Review

During code review, trace sources and sinks rather than merely scanning for suspicious strings. Common sources:

- HTTP request body, query, path, headers, and cookies.
- File uploads, filenames, archive entries, and document metadata.
- Message brokers, webhooks, caches, and legacy database records.
- CSV/XML/JSON imports and partner data.
- Child process stdout/stderr and error messages from external services.

Common sinks:

- `innerHTML`, raw template output, DOM insertion, and inline scripts.
- Redirects, `href`, `src`, CSS, and navigation APIs.
- SQL execution, raw queries, and shell/process invocations.
- Response headers, logs, audit events, CSV exports, and emails.
- File paths, archive extraction, object metadata, and public downloads.

Review every path: identify the parser, verify the safe API, confirm the encoder runs right at the sink, check that no decoding/transform occurs after the encoder, and confirm tests cover secondary outputs too.

## 23. Common Implementation Mistakes

| Bad practice | Risk | Remediation |
|---|---|---|
| Encode input once and reuse everywhere | Encoder does not fit the new context | Encode independently at each sink |
| Encode when saving to database | Double encoding and format coupling | Store semantically, encode at output |
| Use HTML encoding to stop SQL injection | SQL parsers do not treat HTML entities as bind mechanisms | Prepared statements |
| URL-encode and trust the URL is valid | Malicious schemes/hosts can still be parsed | Parse URL and allowlist destination |
| JSON.stringify then embed directly in script | HTML parser may close the script context | Avoid embedding; use dedicated serializer or separate endpoint |
| Sanitize HTML with regex | Misses grammar and parser behavior | Parser-based sanitizer with allowlist |
| Use `innerHTML` for text | Stored/reflected XSS | `textContent` or auto-escaping |
| Manually quote command strings | Discrepancies between shell and option parsers | Argument array, `shell: false`, validate options |
| Structured JSON logs but dashboard uses `innerHTML` | XSS in log viewer | Render fields as text and encode per UI context |
| Quote CSV without handling formulas | Spreadsheets can interpret cells as formulas | CSV serializer plus formula policy |
| Normalize path and assume sandboxed | Symlinks/races/permissions can still escape | Containment, safe open APIs, and OS permissions |

## 24. Example: One Value Flowing Through Multiple Sinks

Suppose `displayName` is received from an API, saved in the database, and later used in three places:

1. Profile page: read semantic value and assign to `textContent`.
2. Search query: bind semantic value as a SQL parameter.
3. Audit log: write as a field in a structured event, applying redaction if sensitive data is present.

~~~js
const displayName = record.displayName;

profileNode.textContent = displayName;

const matches = await pool.query(
  'SELECT id FROM users WHERE display_name = $1',
  [displayName]
);

logger.info({
  event: 'profile.viewed',
  displayName: redactIfSensitive(displayName)
});
~~~

There is no need to create a shared `encodedDisplayName`. Each sink uses an API with its own contract; if the name is later included in a CSV export or HTML email, controls for the new sink must be added.

## 25. Architecture Checklist

- [ ] Enumerate untrusted data sources and all final sinks.
- [ ] Parsers/Content-Types are explicitly chosen; byte, depth, and resource limits are enforced.
- [ ] Canonicalization/decoding runs the exact number of times per contract.
- [ ] Validation checks schema, range, enum, length, and business rules.
- [ ] Authorization is independent of validation and output encoding.
- [ ] Domain model holds semantic values; never store HTML/JS/URL-encoded strings as general-purpose data.
- [ ] HTML text uses text APIs or auto-escaping.
- [ ] HTML attributes use context-appropriate bindings/encoding and fixed attribute names.
- [ ] URLs are parsed, checked for scheme/host/port, and encoded per component properly.
- [ ] JavaScript/CSS are never constructed by concatenating input into source.
- [ ] JSON uses a serializer and DTO field allowlists.
- [ ] SQL uses bind parameters; dynamic identifiers come from allowlists.
- [ ] Shell/processes use fixed executables and argument arrays.
- [ ] Headers are built with standard APIs; CR/LF/control characters are rejected.
- [ ] Logs are structured, redacted, and dashboards render them as text.
- [ ] CSV has a tested formula injection policy.
- [ ] Filenames/paths are server-managed, with containment and OS permissions enforced.
- [ ] Rich HTML uses a maintained sanitizer with an owned allowlist policy.
- [ ] Encoders run at the sink; encoded output is not reused for other contexts.
- [ ] Integration tests cover every critical sink and regressions when new sinks are added.

## 26. Process for Introducing a New Sink

When a feature adds a new output, reviewers should require the following information before merging:

1. What is the sink and which parser will read the output?
2. Who can control the source, and what parsing/transformation steps has the data gone through?
3. Which specific safe API or encoder has been selected?
4. What validation, canonicalization, or sanitization is required beyond encoding?
5. Could the data be cached, persisted, or forwarded to another downstream consumer?
6. Which tests prove the output is interpreted as intended?
7. Who owns the policy/allowlist and updates it when dependencies change?

If the final parser cannot be answered, there is not yet enough basis to select an encoder. If output passes through multiple parsers, document each boundary and its controls.

Placing output encoders directly at every sink is an architectural principle ensuring untrusted data is always interpreted as data in the right context. Keep semantic values in the domain, use safe APIs to separate code from data, and encode or sanitize only according to the target parser at output time. When adding a new sink, update the source-to-sink map, review, and corresponding tests; never reuse one encoded string as though it were safe everywhere.
