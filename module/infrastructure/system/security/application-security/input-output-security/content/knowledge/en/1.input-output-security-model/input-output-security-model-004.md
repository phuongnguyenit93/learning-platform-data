# Untrusted Data Can Come from Requests, Databases, and Other Services

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module and focuses on designing controls for untrusted data entering and leaving an application. The goal is to properly distinguish **input validation**, **canonicalization**, **sanitization**, and **output encoding** across HTML, JavaScript, URL, JSON, database query, and shell contexts. These controls help prevent injection, Cross-Site Scripting (XSS), unsafe file handling, and data leakage through logs or APIs.

## 1. No data source automatically becomes trustworthy

Browser-originating data is an obvious untrusted source, but it is not the only one. An application typically receives data from:

- Requests: query strings, route parameters, headers, cookies, forms, JSON bodies, multipart uploads, and WebSocket messages.
- Databases: user-created records, data imported from legacy systems, modified data, or content stored before current validation rules existed.
- Other services: responses from internal or third-party APIs, queue messages, webhooks, caches, imported files, and search engine results.
- Runtime environment: filenames, environment variables, operator-provided configuration, and data passed via administrative scripts.

Data in a database can still originate from a malicious request. An authenticated internal service can also send malformed, buggy, or compromised data. Therefore, **storage location and the identity of the sending service do not replace checking data at the usage boundary**.

Data must be treated as untrusted until the application has verified its structure, bounds, and safe usage. A value may be valid in one context yet dangerous in another. A valid display name string can be stored in a database, yet it still must be encoded when placed into HTML. A syntactically valid URL can still point to a scheme or host that the application does not allow.

The model to track is:

1. **Source:** where data enters the application.
2. **Transformation:** parsing, decoding, normalizing, validating, combining, or storing data.
3. **Sink:** where data is interpreted as HTML, JavaScript, URL, SQL statements, OS commands, filenames, or log contents.

A common bug occurs when an application checks the source while ignoring the sink. For example, a display name is validated during account creation, but later retrieved from the database and inserted into an admin page using an unsafe HTML operation. Passing through the database does not remove that value's potential to cause XSS.

## 2. Distinguishing four control techniques

The four techniques have distinct purposes and cannot substitute for one another.

| Technique | Question to answer | How to implement | What it cannot solve |
|---|---|---|---|
| **Input validation** | Does the value have the right type, structure, length, range, and business rules? | Parse into the expected type, allowlist formats, limit sizes, and check business conditions. | Does not make strings safe in HTML, SQL, or shells. |
| **Canonicalization** | Are equivalent representations reduced to a single unified form before comparison or validation? | Normalize Unicode, decode according to protocol, normalize paths, and handle case according to domain rules. | Does not prove data is valid and does not remove all dangerous content. |
| **Sanitization** | If accepting a subset of content, can elements outside the permitted subset be removed or transformed? | Use a parser and an allowlist-based sanitizer library, especially for rich-text HTML. | Not a generic filter for all sinks; output safe in HTML is not automatically safe in JavaScript or shells. |
| **Output encoding** | How do we ensure data is understood as data in the target syntax rather than interpreted as code or structure? | Encode according to the exact context at the output point; prefer auto-encoding APIs or templates. | Does not validate business meaning, grant permissions, or replace parameterized queries. |

### Input validation

Validation checks whether data satisfies the input contract. Prefer **allowlists**: explicitly define accepted types, syntaxes, and value ranges. For example:

- Country codes must belong to the list of supported codes.
- Quantities must be positive integers and not exceed business limits.
- Display names must be strings of reasonable length containing only characters permitted by the product.
- Date fields must parse into valid dates in the published format.
- IDs must have the right type and structure; afterward, the caller's permission to access that object must still be checked.

Do not merely search for a few forbidden strings and treat the rest as safe. Blocklists often miss encoding variants, homoglyph Unicode characters, new syntax, or differing parser interpretations. Validation also needs size limits before performing expensive parsing.

Check data types explicitly. A query parameter may appear multiple times and be returned by the framework as an array; a JSON field may be an object when the application expects a string. Do not automatically coerce every value into a string and continue processing.

### Canonicalization

Canonicalization converts data into a canonical form that validation and usage steps can interpret consistently. If layers within a system normalize differently, attackers can exploit the discrepancy to bypass checks.

Common cases:

- **Unicode:** two visually identical strings can have different code point representations. NFC can be used when the data domain needs a unified Unicode form. NFKC performs stronger transformations and can alter the meaning of certain characters, so use it only when business rules permit.
- **URL:** the framework may have already percent-decoded paths or queries before passing values to handlers. Know clearly which layer decodes and avoid decoding a second time.
- **File paths:** normalize paths before checking whether they reside inside the permitted root directory. Components such as `..`, absolute paths, varying separators, and symbolic links must be handled.
- **Identifier comparison:** convert letter case only if identifier rules specify case-insensitive comparison. Do not arbitrarily transform tokens, passwords, or opaque values.

A practical rule is to define the canonical form at the protocol boundary, normalize once according to the chosen rule, and validate on that canonical form. Avoid processing chains where proxies, frameworks, middleware, and the application decode or normalize the same value under different rules. Do not normalize passwords, signatures, tokens, or binary data unless their specifications explicitly require it.

### Sanitization

Sanitization is appropriate when the product needs to accept a subset of structured content, such as posts permitting certain formatting HTML tags. Use an HTML-parser-based sanitizer library and configure an allowlist of permitted tags, attributes, and URL protocols. Do not use regex to attempt to strip all suspicious tags or strings: HTML has nested syntax, error-recovery rules, and browser-specific interpretations.

If a field is only plain text, keep it as plain text and use output encoding at the point of display. There is no need to transform user content at storage time just because a current page displays it. If business logic genuinely requires rich text, store and process it under a clearly defined sanitizer policy; keep the sanitizer library updated and re-test when the policy changes.

Sanitization is meaningful only in the context the library was designed to handle. Sanitized HTML is not a safe string to concatenate into SQL statements, JavaScript, CSS, or shells.

### Output encoding

Output encoding transforms data into literal form in the target syntax. You must select the encoder matching the exact position where data appears. Encoding HTML text differs from encoding an HTML attribute; encoding a URL component differs from encoding an entire URL. If a value traverses multiple nested contexts, each layer must be handled in the correct order or redesigned to avoid nesting.

Prefer template engines with default auto-escaping and safe DOM APIs. Do not write a generic escape function and reuse it across all output types. Also avoid blindly encoding multiple times: double-encoding can corrupt content, while encoding the wrong layer leaves vulnerabilities intact.

## 3. Data processing workflow at application boundaries

A workflow applicable to requests, messages, file imports, and service responses:

1. **Limit resources early:** limit request/body size, element count, JSON depth, file size, processing time, and retry attempts. Reject oversized data before resource-intensive parsing or decompression.
2. **Parse per contract:** use a format-appropriate parser, verify types, and reject unexpected structures. Do not manually parse arbitrary strings into objects or commands.
3. **Canonicalize when needed:** normalize according to protocol and data domain; avoid repeated decoding or transformations that alter meaning.
4. **Validate:** verify syntax, value ranges, lengths, consistency, and business rules. Return structured input errors and do not proceed with invalid values.
5. **Authorize separately:** valid data does not mean the caller has permission to perform the action or access the record. Check object-level and action-level permissions on the server.
6. **Use safe APIs at sinks:** parameterized queries for databases, DOM APIs for browsers, URL builders for URLs, and separate argument passing for OS processes.
7. **Encode or sanitize for the output context:** perform this close to the output point, where HTML, attributes, JavaScript, URLs, JSON, or other formats are explicitly known.
8. **Log safely:** record only necessary fields, use a structured logger, strip or mask secrets, and prevent input data from forging log structures.

Not all data requires every step. For instance, an internal ID may not need HTML sanitization; a rich-text snippet may need a sanitizer; a value used as an SQL parameter requires parameter binding. Select controls based on the actual data path and point of use.

## 4. Choosing controls by output context

| Point of use | Preferred control | Mistakes to avoid |
|---|---|---|
| HTML text node | Template auto-escaping or DOM `textContent`. | Assigning data to `innerHTML`, `document.write`, or templates with escaping disabled. |
| HTML attribute | Template attribute encoder; place values in quoted attributes and validate URLs separately if `href`/`src`. | Concatenating attribute strings, creating event handlers like `onclick`, or putting data in dangerous attributes. |
| JavaScript | Do not interpolate untrusted data into script code; fetch data via a JSON endpoint or use a safe serializer for HTML script context. | Calling `JSON.stringify` alone and concatenating directly into a `script` tag; concatenating strings into code or event handlers. |
| URL | Use a URL builder; encode individual path/query components; allowlist schemes and hosts when needed. | Encoding an entire URL as one component, or accepting `javascript:` and out-of-policy hosts. |
| JSON | Use the framework's serializer and `Content-Type: application/json`. | Manually concatenating JSON strings or assuming a JSON response is safe if the client inserts it into HTML via `innerHTML`. |
| SQL/NoSQL/LDAP | Prepared statements, query builders, or parameterized APIs; allowlist for dynamic column names/operators. | Concatenating data into queries or directly accepting arbitrary filter objects/operators from clients. |
| Shell/process | Invoke library APIs or run an executable with a separate argument list without enabling a shell; allowlist executables and options. | Concatenating input into a command string or assuming separating `argv` prevents all option injection. |
| CSS/selector | Avoid generating dynamic CSS from data; if selector identifiers are needed, use a selector-specific escape API. | Using an HTML encoder or `CSS.escape` as a universal encoder for entire CSS declarations. |

### HTML and DOM

HTML parsers distinguish text nodes, attributes, tags, URL attributes, and special contexts. When displaying user-supplied names, titles, or messages, place them into a text node:

~~~js
nameElement.textContent = profile.displayName;
~~~

With template engines, keep auto-escaping enabled and do not use "raw HTML" syntax for regular data. Avoid sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and event handler attributes when values can be influenced by users. If elements must be created, create nodes and assign `textContent` and attributes through appropriate APIs.

If a feature requires rendering rich text, sanitize it using a dedicated HTML library with a narrow allowlist. Illustrative example with DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href"]
});

richTextContainer.innerHTML = cleanHtml;
~~~

This applies only to rich-text content after a policy has been defined. Keep DOMPurify updated, do not expand the allowlist arbitrarily, and validate the URL policy for links. For regular text, `textContent` is simpler and safer.

### JavaScript

JavaScript has multiple embedding locations: script body, string literals, template literals, event handlers, DOM properties, and JSON data placed inside HTML. A string that is safe in a text node is not automatically safe when placed inside a script.

The best design is usually to keep JavaScript code static and fetch data via a JSON API:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();

nameElement.textContent = profile.displayName;
~~~

If JSON data must be embedded into HTML, use the framework's dedicated serialization mechanism for script context. Plain JSON serialization is insufficient when output is placed inside a `script` tag: a string containing a closing tag sequence like `</script>` can still be processed by the HTML parser before the JavaScript parser. Do not build your own serializer by replacing a few characters if the framework already provides a verified mechanism. Avoid interpolating data into inline scripts, event handlers, or `eval`.

### URL

URLs have a structure comprising scheme, authority/host, path, query, and fragment. When inserting data into a URL, use a URL builder instead of string concatenation. For example:

~~~js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", searchTerm);
link.href = url.toString();
~~~

`searchParams.set` handles encoding for the query component. If data must become a path segment, encode that segment individually using the appropriate API; do not encode the entire URL because it will corrupt structural delimiters.

If users are permitted to supply a destination URL, check the scheme and host against policy before using it as a link or redirect:

~~~js
const candidate = new URL(untrustedUrl, trustedBaseUrl);

if (!["https:", "http:"].includes(candidate.protocol)) {
  throw new Error("URL scheme is not allowed");
}

if (!allowedHosts.has(candidate.hostname)) {
  throw new Error("URL host is not allowed");
}
~~~

Policy may permit only HTTPS or a specific list of hosts. Consider internal redirects, IDN hostnames, ports, and host comparison rules. Do not merely check whether a URL string starts with `https://`, because string checking is not equivalent to parsing the URL.

### JSON and API responses

When generating JSON, use the framework's serializer:

~~~js
res.status(200).type("application/json").json({
  displayName: profile.displayName
});
~~~

Do not manually concatenate JSON strings. Set the proper content type so clients interpret the response as JSON. JSON encoding protects JSON structure, but does not automatically protect when a client extracts a field from the response and passes it into `innerHTML`, SQL, or a shell. The client must still use APIs appropriate for the sink.

Return only the fields the API needs to expose. Use response DTOs or projection allowlists rather than serializing raw database objects. Fields such as password hashes, reset tokens, access tokens, internal secrets, private notes, or operational details must not appear in responses simply because they exist on the entity. Check access permissions before returning data and prevent API errors from exposing stack traces, SQL statements, server paths, or internal configurations.

### SQL, NoSQL, and LDAP

For SQL, use prepared statements or parameterized queries so the database separates commands from values:

~~~js
const result = await db.query(
  "SELECT id, display_name FROM users WHERE account_id = ?",
  [accountId]
);
~~~

Placeholder syntax varies by driver, but the principle remains constant: data values must be passed separately, never concatenated into the statement. Parameter binding generally does not apply to table names, column names, or ORDER BY keywords. If dynamic selection is needed, map input to a fixed allowlist:

~~~js
const sortColumns = {
  createdAt: "created_at",
  displayName: "display_name"
};

const sortColumn = sortColumns[requestedSort] ?? "created_at";
~~~

Only values taken from the fixed mapping may be used to construct identifier parts of the statement. For NoSQL, use structured query APIs and do not directly accept filter objects or operators sent by clients unless business logic permits it. For LDAP, use an escaping/filter-builder library aligned with LDAP syntax rather than an HTML or SQL encoder.

### Shell and OS processes

Do not concatenate user data into a command string and pass it to a shell. Prefer libraries that perform the task directly. If an external process must be invoked, select a fixed executable and pass arguments as separate elements:

~~~js
spawn("image-tool", ["--", serverGeneratedPath], {
  shell: false
});
~~~

The `--` option only works if the invoked program supports it. Passing separate `argv` prevents the shell from interpreting characters like semicolons or pipes, but does not eliminate every risk: the target program may still interpret a value beginning with a dash as an option. Use server-generated paths, validate argument types and ranges, allowlist options, and read the executable's documentation. Do not allow clients to arbitrarily select executables or command-line flags.

## 5. Handling uploaded files and archives

Client-supplied filenames, extensions, MIME types, and file contents are all untrusted. A file can declare an image MIME type while containing non-image content; extensions can be spoofed; filenames can contain control characters or path components.

A secure upload workflow should include:

1. Limit request size, file size, file count, and processing time upfront.
2. Allowlist file types the feature actually needs to support. Check extension, MIME type, and content signature (magic bytes) as complementary signals; do not trust client-sent MIME headers alone.
3. Parse using an appropriate, up-to-date library. For images, consider decoding and re-encoding into an allowed format to strip metadata or anomalous structures when business logic permits.
4. Generate a random storage name on the server. Keep the original name only as controlled metadata, never directly as a file storage path.
5. Store outside the web root or in non-executable storage. Enforce access control, quarantine before processing, and scan for malware when required by the risk model.
6. Upon download, verify permissions, set the right content type, prefer `Content-Disposition: attachment` for file types that do not need inline rendering, and enable `X-Content-Type-Options: nosniff` when appropriate.

Do not concatenate client-supplied filenames into paths. If working with paths, resolve them against the configured root directory and verify the resulting path remains inside that directory. Simple prefix string checks can fail because `/data/uploads-old` also starts with `/data/uploads`. Compute relative paths and check for absolute paths or parent-directory traversal. Also consider symlinks: lexical path checks are insufficient if an attacker can create links pointing outside the directory. Use server-generated filenames, exclusive file creation operations, real-path verification, and isolated write permissions to reduce this risk.

When extracting archives, inspect every entry before writing. Reject absolute paths, parent-directory traversal components, disallowed symlinks, and destinations outside the extraction directory. Limit total decompressed size, entry count, compression ratio, and directory depth to defend against archive bombs. Do not assume that once a file is stored in an isolated area, its content is safe to parse or display.

## 6. Safe logging and preventing data leakage

Logs aid incident investigation but are also a data egress channel. A malicious request can contain newlines or control characters to forge additional log entries, obscure tracks, or break analysis tools. This is log injection.

Use a structured logger to record separate fields rather than concatenating entire inputs into free-form log lines. If untrusted data must be logged, encode or strip control characters per the log format and ensure every event retains a clear structure. Do not insert large or arbitrary request contents directly into log messages.

Avoid logging the following unless there is an explicit operational requirement, safeguards, and an appropriate retention period:

- Passwords, access tokens, refresh tokens, session cookies, API keys, private keys, and authorization headers.
- Payment data, personally identifiable information, or private content unnecessary for investigation.
- Full request/response bodies that may contain secrets or user data.
- Stack traces, queries containing sensitive data, internal paths, or secret configurations in broadly accessible logs.

Use request IDs or correlation IDs to link events without logging full payloads. Mask or strip sensitive fields before logging; restrict log read permissions, retention periods, and log export to external systems. Redaction must be implemented intentionally at the logger or data layer, rather than relying solely on developers remembering not to log it.

## 7. Common design mistakes

- **Validating only when receiving requests:** data may be imported, written directly to the database, or sent from another service. Re-check contracts at trust boundaries and use encoders at sinks.
- **Treating database data as safe:** stored XSS often occurs when malicious content is stored first and later displayed to others. Encoding at render time remains necessary.
- **Using one escape function everywhere:** HTML encoding is not JavaScript encoding, URL encoding, SQL parameterization, or shell escaping.
- **Sanitizing with regex:** regex is not an HTML parser and struggles to cover syntax variants. Use dedicated sanitizers when rich text is needed.
- **Decoding or normalizing multiple times:** different processing layers can turn an apparently harmless string into a dangerous structure after validation.
- **Confusing validation with authorization:** a correctly formatted ID does not prove the caller has permission to read or modify the record bearing that ID.
- **Returning raw entities via API:** responses can accidentally expose internal fields when database schemas change. Use DTOs and field allowlists.
- **Trusting filenames or MIME types:** client metadata can be forged; inspect content, limit resources, and isolate storage.
- **Logging full payloads for easy debugging:** logs can become a leak source for tokens, personal data, or injected log lines.
- **Assuming separating arguments is enough for shells:** the target program still has its own option parser. Use fixed executables, allowlisted arguments, and libraries whenever possible.

## 8. Example combining controls in a workflow

Suppose an application receives a display name via a request, stores it in the database, and returns it to the browser. Validation can happen on input; parameterized queries protect database operations; the JSON serializer protects response structure; `textContent` keeps the display name as plain text during rendering:

~~~js
function parseDisplayName(rawValue) {
  if (typeof rawValue !== "string") {
    throw new Error("displayName must be a string");
  }

  const value = rawValue.normalize("NFC").trim();
  const characterCount = Array.from(value).length;

  if (
    characterCount < 1 ||
    characterCount > 80 ||
    Buffer.byteLength(value, "utf8") > 240
  ) {
    throw new Error("displayName has an invalid length");
  }

  if (!/^[\p{L}\p{M} .'-]+$/u.test(value)) {
    throw new Error("displayName contains unsupported characters");
  }

  return value;
}

const displayName = parseDisplayName(req.body.displayName);

await db.query(
  "UPDATE users SET display_name = ? WHERE id = ?",
  [displayName, authenticatedUser.id]
);

res.status(200).type("application/json").json({
  displayName
});
~~~

On the client, even though data comes from an internal API, render it as text:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#display-name").textContent =
  profile.displayName;
~~~

This example illustrates defense layers with distinct responsibilities. Validation ensures the name fits the field's contract; NFC produces a consistent Unicode form per policy; parameter binding separates the value from SQL syntax; the JSON serializer creates a properly formatted response; `textContent` prevents the browser from interpreting the name as HTML. If the same name is used in a URL, HTML attribute, or log, select the corresponding control for each of those contexts.

## 9. Implementation review checklist

- [ ] Listed all data sources: requests, databases, services, queues, caches, files, and configurations.
- [ ] Each field has a clear contract for type, format, length, range, and business rules.
- [ ] Size and complexity limits are enforced before parsing, decompression, or expensive processing.
- [ ] Canonicalization is defined per protocol; no unintended repeated decoding or normalization.
- [ ] Validation uses appropriate allowlists and is not confused with authorization.
- [ ] SQL/NoSQL/LDAP uses parameterized APIs or builders; dynamic identifiers come from allowlists.
- [ ] HTML uses auto-escaping or safe DOM APIs; rich text passes through a dedicated sanitizer.
- [ ] JavaScript does not directly interpolate untrusted data into code; URLs are parsed and checked for scheme/host.
- [ ] JSON is serialized by the framework; APIs return only permitted fields.
- [ ] Shells do not receive command strings concatenated from input; executables and options are controlled.
- [ ] Uploads and archives enforce resource limits, content verification, server-generated storage names, and safe storage areas.
- [ ] Logs are structured, protected against log injection, strip secrets, and limit sensitive data.
- [ ] Tests cover wrong data types, out-of-bounds values, Unicode equivalents, multi-layer encoded data, malicious HTML, disallowed URL schemes, traversal filenames, and sensitive fields in APIs/logs.

## 10. Conclusion

Input/output security is a chain of decisions at data boundaries. Identify where data comes from, parse and canonicalize per contract, validate against allowlists, check permissions separately, use parameterized or structured APIs at sinks, and encode or sanitize for the exact output context. Stored data, data from internal services, and validated data still require proper handling at the point of use. When each layer owns a single responsibility, the application reduces the risk of injection, XSS, unsafe file handling, and information leakage through logs or APIs.
