# Request bodies, form fields, and multipart uploads

Request bodies, form fields, and every part of a multipart upload are untrusted data. Senders can modify requests with arbitrary tools, bypass the UI, send unexpected data types, repeat fields, alter headers, or send large payloads crafted deliberately to break parsers or handlers. This remains true even when requests travel over HTTPS, originate from the same website, or are sent by an authenticated user.

This lesson places these data channels within the application's trust boundary. The goal is to read data with limits, parse consistently, validate against contracts, handle files safely, and pass data to downstream sinks only through context-appropriate mechanisms.

## Learning outcomes

After this lesson, you can:

- Distinguish JSON bodies, URL-encoded forms, and `multipart/form-data`; identify unsafe assumptions about headers, data types, and repeated fields.
- Design ingestion pipelines with limits on size, depth, element counts, and processing time.
- Distinguish input validation, canonicalization, sanitization, and output encoding.
- Control how data is passed into database queries, HTML, JavaScript, URLs, JSON, shells, and logs.
- Build workflows to receive, store, inspect, and serve uploaded files without trusting client-sent filenames or MIME types.

## 1. Defining the trust boundary

Data in a request is externally controlled input. You cannot conclude data is safe merely because it was validated by the browser, typed in TypeScript, placed in a client-side DTO, or sent by a valid account. Client-side checks help user experience; the server must still validate independently before using the data.

Common body formats:

| Content-Type | How data is represented | Controls needed |
|---|---|---|
| application/json | Objects, arrays, strings, numbers, booleans, and null | Data types, nested structures, depth, element counts, duplicate keys, and body size |
| application/x-www-form-urlencoded | Key/value pairs encoded per form rules | Repeated fields, percent-decoding, plus signs, charset, and length limits |
| multipart/form-data | Multiple parts containing text fields and possibly files | Boundary, part count, per-part size, part headers, repeated fields, and file streams |
| Other types | Text, XML, or custom formats | Accept only when the application has a clear need and the parser is securely configured |

The `Content-Type` sent by the client is only a declaration. The server must match it against the target endpoint and reject unsupported media types. Do not automatically try multiple parsers until one accepts the body. Doing so easily creates discrepancies in how proxies, middleware, and the application interpret the same request.

`Content-Length` is also not a reliable security limit. Requests may be sent with chunked transfer encoding, or the header may be missing or mismatched with the actual byte count. Limit the actual bytes read, while also configuring limits at the reverse proxy, web server, and application layers. Layered limits reduce load before a request travels deep into the system.

### Easily overlooked scenarios

- **Repeated fields:** `role=user&role=admin` may be interpreted by one parser as the first value, by another as the last value, or as an array. The API contract must clearly specify which fields may repeat; reject ambiguous cases if the endpoint expects a single value.
- **Duplicate JSON keys:** Some parsers keep the first value, while others keep the last. Use a parser that can detect and reject duplicate keys so different layers of the system do not interpret the request differently.
- **Wrong data types:** The string `"10"` is not necessarily equivalent to the number `10`; boolean `false` is not equivalent to the string `"false"`; `null`, a missing field, and an empty string are three distinct states.
- **Extra fields outside the contract:** An object may include extra fields like `isAdmin`, `ownerId`, or `price`. Never bind the entire body directly to a persistence model.
- **Excessively deep or large structures:** Deeply nested JSON, very long arrays, numerous parts, or huge strings can exhaust CPU, memory, and time even when the total request size is modest.
- **Multi-encoded values:** A string can carry different percent-encoding or Unicode forms. If each layer decodes one more time, checks in earlier layers can be bypassed.

## 2. Designing the data ingestion pipeline

A pipeline applicable across many frameworks:

1. **Enforce resource limits before parsing.** Set limits on total request bytes, read timeout, minimum throughput if appropriate, field count, part count, field length, and structure depth. Fail early when limits are exceeded.
2. **Validate content type and charset.** Endpoints should accept only declared media types. Standardize charset handling, typically preferring UTF-8; do not guess encoding from content.
3. **Parse with an appropriate library.** Use standard, up-to-date parsers configured with limits. Do not write custom JSON, multipart, or URL-encoded parsers. Disable unnecessary parser features.
4. **Decode the transport layer exactly once.** Let the parser handle percent-encoding, boundaries, and escapes according to the format. Do not invoke arbitrary decode functions in downstream layers.
5. **Canonicalize intentionally.** Normalize only fields with clear representation rules, before comparing or validating against those rules.
6. **Validate against schema and business rules.** Check types, required fields, value domains, lengths, formats, enums, and cross-field relationships. Do not rely solely on regex.
7. **Map to internal objects with explicit permissions.** Assign only properties the endpoint allows to be modified. Authenticate identity and check authorization against the target resource.
8. **Handle at the sink with the corresponding mechanism.** Use parameterized queries, safe file-handling APIs, serializers, and context-appropriate output encoding. Passing validation does not make data safe for every usage context.

### Limits must exist at multiple levels

An overall body limit does not replace per-field limits. A small request can still contain nested structures that consume CPU; a multipart request can contain thousands of tiny parts; an image with a small file size can consume huge memory when decompressed.

Define limits based on the actual capacity and needs of each endpoint:

- Maximum bytes for the entire request and for each part.
- Number of fields, number of files, field name length, and multipart header size.
- JSON object depth, array element count, and number of keys in an object.
- Time limits for reading, parsing, decompression, virus scanning, and image processing.
- Request rates per user, IP, or resource; storage quotas and concurrent upload limits.

Limit values should be recorded as testable and adjustable configuration. Avoid setting one arbitrary number for every endpoint: a profile update form and a video upload endpoint have very different resource demands.

## 3. Distinguishing the four protective measures

These four concepts solve different problems. Misusing them easily creates a false sense of security.

| Measure | Question to answer | How to apply |
|---|---|---|
| Input validation | Does the value conform to the contract and business rules? | Check type, format, length, value domain, enum, required fields, and data relationships; reject invalid data |
| Canonicalization | Are there multiple ways to represent the same value? | Convert to a specified canonical representation before comparison or validation; avoid repeated decoding |
| Sanitization | Do we need to keep part of user-supplied content while removing dangerous structures? | Use a dedicated allowlist filter for the exact format, such as rich-text HTML |
| Output encoding | When placing a value into a specific context, how do we ensure it is treated as data rather than syntax? | Encode at the output point for HTML text, HTML attribute, JavaScript, URL, or serialize JSON |

### Input validation

Validation decides whether a value is allowed to proceed according to the application's contract. For example, `quantity` must be an integer within an allowed range; `status` accepts only one of the published enums; `displayName` has a length limit; `returnUrl` must comply with the redirect policy.

Validation should have both layers:

- **Structural:** data types, required fields, optional fields, element counts, lengths, and formats.
- **Business:** quantities must be positive, end dates cannot precede start dates, state transitions are valid in the lifecycle, and the user is authorized to modify the object.

Do not use a blocklist of forbidden characters as a general validation strategy. Such lists often miss alternative representations and can falsely reject valid data. Prefer allowlists for types, value domains, and structure. For free-form text, enforce appropriate bounds and business rules instead of assuming all dangerous strings can be enumerated.

### Canonicalization

Canonicalization converts equivalent representations into one canonical form so comparison, authorization, and validation behave consistently. For example, form parsers decode percent-encoding once according to format rules; an application might normalize Unicode to NFC if identifier rules require equivalent Unicode forms to be treated as the same value.

Do not apply normalization mechanically:

- Normalize only fields with a clear policy. Do not arbitrarily alter letter casing for data that the system treats as case-sensitive.
- Unicode NFC and NFKC have different effects. NFKC can fold compatibility characters and alter visual meaning; use it only when product policy permits.
- For paths, standardize decoding, separator handling, dots, and symbolic links before checking the actual location. Even better, do not use client-supplied paths as file storage paths.
- Do not decode percent-encoding multiple times. For instance, `%252e%252e%252f` becomes `%2e%2e%2f` after one decode; if another layer decodes again, the result becomes `../`. Layers must agree on which component is responsible for decoding.
- Perform comparisons and authorization checks on values canonicalized using the same rules as the operation that consumes them.

Canonicalization is not a way to clean every string. For opaque data or data whose exact bytes must be preserved, keep the value intact and handle it according to its format.

### Sanitization

Sanitization transforms content to retain allowed parts and strip disallowed structures. It is appropriate when a product genuinely needs to accept user-generated structured content, such as a description editor allowing an HTML subset.

If accepting HTML, use a maintained sanitizer library configured with allowlists for tags, attributes, and URL protocols. Allow only necessary elements; strip scripts, event handlers, dangerous attributes, and URLs like `javascript:`. Re-verify the configuration when upgrading the library or changing the supported tag set.

There is no universal `sanitize()` function that makes any string safe for SQL, shell, HTML, JavaScript, and URLs. Do not sanitize ordinary text data by stripping special characters. Do not pre-HTML-escape a value, store it, and reuse it everywhere; that corrupts data and fails to protect other contexts.

### Output encoding

Output encoding is performed when data reaches a specific output sink. The same string may be safe in a text node yet unsafe when placed in JavaScript or a URL. Therefore, encoding must match the exact syntactic context.

| Context | Preferred handling | Common mistake |
|---|---|---|
| HTML text | Use auto-escaping templates or text-setting APIs like `textContent` | Concatenating strings into `innerHTML` |
| HTML attribute | Use templates that auto-encode attributes; place only in appropriate attributes | Only HTML-text encoding then inserting into event attributes |
| JavaScript | Avoid embedding untrusted data into code; pass data via JSON/API and use DOM APIs | Concatenating strings into scripts, using `eval`, or generating code from input |
| URL | Parse URL, validate scheme/host/path against allowlist, then let framework encode when placing in HTML attributes | Percent-encoding only without checking `javascript:` or open redirects |
| JSON | Use standard JSON serializer and set proper `Content-Type` | Manually concatenating strings to build JSON |
| SQL | Use parameterized queries or prepared statements | Concatenating input into SQL statements |
| Shell | Avoid invoking shells; pass arguments as an array with `shell=false` and command/argument allowlists | Concatenating input into a command string |
| Log | Use structured logging, strip or safely represent control characters, and mask sensitive data | Writing raw requests or strings with CR/LF into plain text logs |

For SQL and shells, parameterized queries and passing separate arguments are mechanisms to separate data from syntax; they are not output encoding. The table groups all sinks together to emphasize that each sink requires its own protection mechanism.

JSON serialization does not automatically make a string safe when embedded in HTML or `<script>` tags. Similarly, HTML encoding does not protect a string when used as a URL, SQL, or shell argument. Each output point must use its own proper API.

## 4. Controls by data type and usage sink

### Text fields and business data

For each endpoint, define a clear schema. For example, a profile update endpoint may accept `displayName` and `locale`; the endpoint should not accept `role`, `isAdmin`, `ownerId`, or other internal attributes if they are not part of the contract.

After parsing and validating, map each allowed field to the business command. Avoid updating an entire ORM/model object directly from the body. This reduces mass assignment bugs and prevents clients from overwriting properties that only the server should decide.

IDs in the request also do not prove access rights. A user can replace `accountId` or `documentId` with someone else's ID. After authentication, the server must verify the user is authorized to perform the action on that specific resource. Do not rely on hard-to-guess IDs as a substitute for authorization.

### SQL and data queries

Validation keeps data within the business domain; parameterized queries ensure data is processed as values rather than SQL syntax. Use both:

~~~text
db.execute(
    "SELECT * FROM orders WHERE order_id = ? AND owner_id = ?",
    [validatedOrderId, authenticatedUserId]
)
~~~

Table names, column names, or sort directions generally cannot be passed as value parameters. If the application needs to select them from the request, map the choice to a fixed list of server-defined identifiers. Never concatenate client-sent strings directly into queries.

### HTML and JavaScript

When displaying names, descriptions, or form content, prefer templates with auto-escaping. On the client, set text using APIs that treat values as plain text:

~~~javascript
nameElement.textContent = profile.displayName;
~~~

Do not use `innerHTML` for untrusted data. If the product needs to render user-generated HTML, an allowlist sanitizer must run beforehand, and its configuration must match the tags/attributes the UI actually supports.

Do not generate JavaScript code by concatenating strings containing input. Avoid `eval`, `new Function`, inline event handlers, and APIs that accept strings and interpret them as code. A simpler approach is returning data as JSON, reading it in the application, and updating the DOM via safe APIs.

### URLs and redirects

If a field is used as a URL, parse it with the platform's URL library and check policy rules. For example, an endpoint that allows redirects only to registered HTTPS hosts:

~~~javascript
const target = new URL(input.returnUrl);
if (
  target.protocol !== "https:" ||
  !allowedHosts.has(target.hostname) ||
  target.username !== "" ||
  target.password !== ""
) {
  throw new Error("Invalid redirect target");
}
~~~

The example above illustrates a host allowlist policy; an application may also need to allow relative URLs or restrict ports/paths by design. Define a clear policy for each endpoint. When placing a valid URL into `href`, still let the template/framework encode the HTML attribute for that context. URL encoding does not replace scheme and host validation.

### JSON APIs and error responses

Construct the response object according to the publicly allowed schema and serialize it with a JSON library. Set an appropriate `Content-Type: application/json; charset=utf-8` on the response. Never concatenate JSON strings manually because quotes, slashes, control characters, and Unicode require exact handling by a serializer.

APIs should use response DTOs or field allowlists to avoid accidentally returning password hashes, tokens, internal flags, personal data, or internal model properties. Errors returned to clients should have error codes and actionable messages; do not return stack traces, SQL queries, internal paths, environment variables, or parser internals.

### Shells and external processes

Do not concatenate request data into a command string. If invoking an external program is genuinely necessary, use an API that passes the executable and each argument separately, disable the shell, restrict programs and arguments via an allowlist, and enforce process permissions and resource limits.

Pseudocode example:

~~~text
run_process(
    executable = FIXED_TOOL_PATH,
    arguments = ["--", validatedObjectKey],
    shell = false
)
~~~

`shell=false` removes shell interpretation but does not automatically prevent all forms of argument injection. The target program may still interpret a value starting with a hyphen as an option. Use `--` only if the program supports it, and validate arguments against the program's contract. If an alternative library API exists, prefer that API.

### Logs and observability data

Do not log full request bodies, cookies, authorization headers, passwords, tokens, payment data, or uploaded files. Log only information needed for investigation such as request ID, endpoint code, error code, allowed file type, and validation result.

Use structured logging so values are stored as data fields. If you must write user-controlled strings into plain-text logs, handle CR, LF, control characters, and delimiters so content cannot forge an extra log line or corrupt the format. Mask or strip sensitive data before logging; log read permissions and retention periods should also be restricted.

## 5. Handling multipart uploads safely

Multipart requests contain both text fields and files. Every part is untrusted. Filename, extension, MIME type, declared size, content, and part order are all controlled by the client.

### Limits and parsing

- Use a maintained multipart parser and process as a stream whenever possible; avoid loading entire files into memory.
- Set limits on total request size, per-file size, text field size, file count, part count, part header size, and upload duration.
- Clearly specify which fields may repeat. Reject duplicate or unrecognized parts if the endpoint contract does not allow them.
- Count actual bytes while reading the stream. Do not rely solely on `Content-Length` or client-declared sizes.
- Use timeouts, quotas, rate limits, and concurrent upload limits to reduce DoS risk.

### File inspection

Do not trust `filename` or `Content-Type` in the part. Clients can send an executable with an image filename, declare `image/png` for other data, or use filenames containing `../`, path separators, null bytes, control characters, and OS-reserved names.

A typical inspection workflow includes:

1. Check the extension against the feature's allowlist. Normalize names per policy, but never use the client name as the storage path.
2. Read file signatures (magic bytes) and verify the actual format with an appropriate parser library. Signatures can also be forged; do not use a single check to conclude a file is safe.
3. Validate structure and content limits per format. For images, limit width, height, total pixels, and decode time. For archives, control extraction paths, entry counts, total decompressed size, and compression ratio to prevent zip bombs.
4. Depending on risk, scan for malware or use Content Disarm and Reconstruction (CDR). Process in an isolated environment with CPU, memory, and time limits.
5. Transition a file to an allowed-for-use state only after all mandatory checks complete. Files awaiting scanning should stay in a separate quarantine area.

SVG, HTML, PDF, Office documents, and archives can contain active content, macros, links, or complex structures. Allow only formats the product genuinely requires; consider converting to safer formats or serving as downloads rather than rendering inline.

### Storage and delivery

- Generate random storage keys or server-managed identifiers. Store files outside the web root or in private object storage; never concatenate client names into system paths.
- Prevent overwriting existing files; apply least-privilege permissions and bind files to authorized owners/resources.
- Store necessary metadata such as storage key, measured size, verified format, scan status, and owner. Original names are display metadata only and must be encoded on output.
- Do not execute uploaded files. Do not allow files to be served automatically as active content from the same origin carrying application cookies or privileges.
- On download, check authorization on the server, set `Content-Type` matching the verified format, use a safe `Content-Disposition` (typically `attachment`), and enable `X-Content-Type-Options: nosniff`. Filenames in headers must be properly handled by the library/framework.
- Maintain a cleanup process for rejected files, incomplete uploads, and expired files; cleanup must avoid accidentally deleting files that are still referenced.

A typical design streams uploads into a quarantine zone, generates a new storage key, writes metadata with status `pending`, enqueues an inspection job, and transitions status to `available` only after checks succeed. The download endpoint serves only files in an allowed state and after checking the requester's permissions.

### Text fields in multipart requests

Non-file parts still require the same validation as normal forms. For example, a `description` field could contain an overly long string, a `category` field could be repeated, and an `ownerId` field could be forged. Never assume a multipart request only needs file checks; schema validation, access control, and property mapping apply to the entire request.

## 6. Processing workflow examples

Pseudocode example for a JSON profile-update endpoint:

~~~text
rawBody = readRequestBodyWithLimit(request, MAX_BODY_BYTES)
requireMediaType(request, "application/json")

payload = parseJsonStrict(
    rawBody,
    maxDepth = MAX_JSON_DEPTH,
    rejectDuplicateKeys = true
)

normalized = canonicalizeDocumentedFields(payload)
input = validateSchema(
    normalized,
    allowedFields = ["displayName", "locale"],
    maxDisplayNameLength = 80,
    allowedLocales = SUPPORTED_LOCALES
)

actor = authenticate(request)
profile = loadProfile(validatedRouteProfileId)
authorize(actor, "update", profile)

profile.displayName = input.displayName
profile.locale = input.locale
save(profile)

return serializeJson(toPublicProfileResponse(profile))
~~~

This illustrates the sequence of steps, not a specific framework API. In this example, `profileId` comes from the route; the server must still parse and validate the route parameter against the endpoint contract. If the ID comes from the body, that field must be declared in the schema and checked for authorization on the corresponding resource. The key point is that the server limits and parses the body, accepts only declared fields, checks authorization on the resource, assigns each property explicitly, and serializes the response via a library.

For multipart, the workflow can be described as:

~~~text
requireMediaType(request, "multipart/form-data")
parts = parseMultipartStream(request, configuredLimits)

for part in parts:
    if part.isTextField:
        validateDeclaredTextField(part.name, part.value)
    else:
        metadata = validateUploadPolicy(part)
        storageKey = generateRandomStorageKey()
        streamToPrivateQuarantine(storageKey, part.stream)
        enqueueFileInspection(storageKey, metadata)

return acceptedResponseWithPendingStatus()
~~~

Background tasks verify the format, scan, and update the status. The client receives the final processing result only via a status API; files must not be downloaded or displayed merely because the server finished receiving bytes.

## 7. Controlled errors and responses

Choose status codes matching the API contract: `400` for malformed or invalid requests, `413` when size limits are exceeded, `415` for unsupported media types, and `429` when rate limits are exceeded. Some APIs use `422` for parseable data that violates business rules; stay consistent across the entire system.

Messages to the client should indicate which field or rule needs correction without leaking internals. For example, return `unsupported_file_type` instead of parser paths or stack traces. Server-side logs can retain more detailed error codes along with a request ID, without storing raw malicious payloads or user secrets.

## 8. Design and review checklist

Before putting an endpoint into production, verify:

- [ ] The endpoint clearly declares media types, schema, and repeated-field policies.
- [ ] The server limits actual bytes read, read duration, field/part counts, depth, and individual value sizes.
- [ ] Standard parsers are securely configured; duplicate JSON keys and ambiguous inputs are handled consistently.
- [ ] Validation runs on the server and covers both structural and business rules.
- [ ] Canonicalization is defined per necessary field; there is no repeated decoding across layers.
- [ ] The entire request is never bound directly to models; sensitive properties are decided only by the server.
- [ ] Authorization is checked on the target resource, not based on client-sent IDs.
- [ ] SQL uses parameterized queries; shells do not receive command strings concatenated from input.
- [ ] HTML, JavaScript, URLs, and JSON are handled according to their exact context at output points.
- [ ] Logs are structured, contain no secrets, and prevent CR/LF log record forging.
- [ ] Uploads use format allowlists, content inspection, quarantine, server-generated storage keys, and download authorization controls.
- [ ] Archives/images have resource limits during decompression or parsing; rejected files and incomplete uploads are cleaned up safely.

## Conclusion

Request bodies, form fields, and multipart uploads are critical entry points into an application. A sound design combines resource limits, consistent parsing, schema validation, intentional canonicalization, isolated file handling, and protection at every data output sink. Treat data as untrusted throughout its lifecycle; apply the right mechanism for the right context whenever data is queried, rendered, logged, passed to processes, or served via APIs.
