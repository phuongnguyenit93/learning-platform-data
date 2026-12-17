# Input Validation and Output Encoding Solve Different Problems

Input validation and output encoding are both data security controls, but they address two different questions. Validation determines whether incoming data has the correct type, structure, and is permitted under business rules. Output encoding transforms data into a safe form when placed into a specific output context, so that the browser, parser, or operating system does not mistake that data for executable code.

A value can be valid for business logic yet still dangerous when displayed. For example, a display name `Minh <script>...</script>` may be a valid string under length limits, yet inserting it directly into HTML lets the browser interpret the script tag. Conversely, an HTML-encoded string can still violate business rules, be too long, contain a nonexistent identifier, or lack authorization. Therefore, applications need multiple layers of controls in the right places.

This lesson falls within the scope of designing controls for untrusted data entering and leaving an application: distinguishing validation, canonicalization, sanitization, and encoding across HTML, JavaScript, URL, JSON, log, API, and shell contexts, thereby reducing injection, XSS, unsafe file handling, and data leakage.

## 1. Tracking data across trust boundaries

Treat data coming from browsers, mobile apps, partner APIs, uploaded files, queues, webhooks, environment variables, and external systems as untrusted until the application checks it. Data retrieved from a database is not inherently safe either: it may have been written by an older version of the application, a user with different privileges, an import job, or a compromised source.

A processing flow typically includes the following checkpoints:

1. **Ingestion and parsing:** determine the format, enforce size limits, and decode according to the protocol exactly once.
2. **Canonicalization:** convert representations to a canonical form so subsequent layers interpret the same value.
3. **Input validation:** check type, structure, value range, limits, and business rules.
4. **Semantic processing:** enforce authorization, query the database with parameters, and invoke services via safe APIs.
5. **Pre-output control:** strip sensitive fields, choose the right format, and encode or serialize for the target recipient.

Not all data needs all four techniques. Choose based on the data type and where the data will be used. A username field requires validation against naming rules and encoding when rendered in HTML. A user-authored HTML snippet may require a sanitizer aligned with an allowed HTML policy. A file path requires canonicalization and verification that it remains inside a permitted directory.

## 2. Four techniques with distinct goals

| Technique | Question to answer | When typically used | Does not replace |
|---|---|---|---|
| Input validation | Does the value have the right type, structure, limits, and business rules? | At the data ingestion boundary and before sensitive operations | Context-aware encoding, parameterized queries, authorization |
| Canonicalization | Do different representations refer to the same value? | Before validation, comparison, authorization, or path checks | Validation and encoding |
| Sanitization | If accepting active content, can dangerous structures be removed according to a permissive policy? | When the product needs to preserve a subset of content such as rich-text HTML | Universal encoding, business validation, SQL/shell protection |
| Output encoding | How do we ensure the value is interpreted as data in the exact target context? | Right at the point where data enters HTML, JavaScript, URL, JSON, or other outputs | Validation, HTML sanitizers, parameterized queries |

Keep these goals separate in your design. Validation can reject an invalid string, but it does not make every valid string safe in HTML. Sanitization can retain certain HTML tags, but it does not make the output safe to concatenate into JavaScript or a shell command. HTML encoding also does not protect an SQL query.

## 3. Input validation: confirming data is permitted

Validation checks whether data conforms to the feature's input contract. The contract should be clearly defined in terms of data type, structure, length, value range, format, and business rules.

Prefer **allowlists**: define the exact values or structures permitted. For example:

- `pageSize` is an integer in the range 1–100.
- `sortOrder` accepts only `asc` or `desc`.
- `countryCode` belongs to the list of country codes supported by the product.
- `email` must pass a parser and validation rules appropriate for the feature; do not rely solely on an overly simplistic regex.
- `displayName` has length limits, character rules, and Unicode handling suited to the product.
- `amount` must be a finite number with appropriate precision and limits; also check business rules such as balance or quota limits.

Example of validating a pagination parameter in TypeScript:

~~~ts
function parsePageSize(value: unknown): number {
  if (typeof value !== 'number' || !Number.isInteger(value)) {
    throw new Error('pageSize must be an integer');
  }
  if (value < 1 || value > 100) {
    throw new Error('pageSize is out of range');
  }
  return value;
}
~~~

This is an example of a type and range contract, not a generic anti-injection filter. Do not try to strip every character such as quotes, slashes, or brackets from all inputs. Those characters can be valid in names, content, addresses, or international data. Rules must be based on the semantics of the field.

Browser-side validation helps users catch errors early, but it does not establish a trust boundary. Clients can be modified or bypassed. The server must re-validate all data that affects state, access rights, or resources.

Validation is also not an authorization mechanism. A `accountId` in valid UUID format can still belong to someone else. After confirming the format, the application must still verify whether the caller is authorized to perform the operation on that specific account.

For dynamic data used to select column names, table names, operators, or sort orders, SQL parameters usually cannot substitute for SQL identifiers. Map the input value through a fixed identifier allowlist:

~~~ts
const sortColumns = new Map([
  ['created', 'created_at'],
  ['name', 'display_name'],
]);

if (typeof input.sortBy !== 'string') throw new Error('Unsupported sort field');
const column = sortColumns.get(input.sortBy);
if (!column) throw new Error('Unsupported sort field');

if (input.direction !== 'asc' && input.direction !== 'desc') {
  throw new Error('Unsupported sort direction');
}
const direction = input.direction === 'desc' ? 'DESC' : 'ASC';
const sql = `SELECT id, display_name FROM users ORDER BY ${column} ${direction}`;
~~~

In this example, the column name and sort direction come from two validated fixed sets. Regular data values in query conditions must still be passed through placeholders or prepared statements. Never concatenate arbitrary input strings into SQL queries.

## 4. Canonicalization: unifying interpretation

A value can have multiple representations. If the validator and the consuming component interpret them differently, an attacker can bypass controls in an earlier layer and exploit a later layer. Canonicalization converts data into a canonical representation before comparing or applying policies.

Common examples:

- Paths with `.` or `..`, different separators, percent-encoded characters, or similar Unicode separators.
- URLs with percent encoding, mixed-case hostnames, or different IP address representations.
- Unicode text that can use precomposed or combining character sequences to display identically.
- Values that may be decoded multiple times across proxies, frameworks, and business logic.

A safe process defines which layer is responsible for protocol decoding, normalizes once according to domain rules, and then validates and uses the same canonical representation in subsequent steps. Avoid repeated decoding across multiple layers. If one layer checks `%2e%2e` while another layer decodes it further into `..`, the initial check no longer reflects the value actually used.

For Unicode, select an appropriate normalization such as NFC when business requirements need to compare equivalent forms. Do not arbitrarily strip accents or convert all strings to ASCII; doing so can alter the meaning of names and multilingual data. Normalization rules must be consistent with how data is stored, searched, and compared.

For file paths, do not merely check whether the string contains `..`. Normalize the path using OS APIs, resolve the real path, and then verify that it still lies inside the permitted root directory. Use safe file-manipulation APIs and avoid concatenating paths from arbitrary strings. Also consider symbolic links and path changes between check time and open time.

Canonicalization does not prove data is valid. It only ensures that validation and usage see the same representation. After normalization, the application must still check types, bounds, permissions, and business rules.

## 5. Sanitization: retaining intended content under policy

Sanitization transforms content to remove or neutralize disallowed structures within a specific format. It is useful when the product intentionally allows users to submit formatted content, such as posts with links, lists, or emphasis.

If user-supplied HTML must be accepted, use a maintained HTML sanitizer library based on an HTML parser and an allowlist policy. The policy should clearly specify:

- Which tags are allowed, e.g., `p`, `strong`, `em`, `ul`, `li`.
- Which attributes are allowed on each tag; avoid event attributes such as `onerror` or `onclick`.
- Which URLs are allowed in `href` or `src`; check scheme and hostname policies when needed.
- Whether images, embedded content, CSS, or SVG are allowed; each type significantly increases the attack surface.
- How to handle malformed content, control characters, and cases where the parser repairs the HTML tree.

Do not use simple regexes to remove suspicious tags or strings. HTML has complex parsing rules; a text-filtering pattern cannot fully replicate how browsers interpret markup.

Sanitization must be tied to a specific format and policy. Sanitized HTML can be used as an HTML fragment in a location designed for HTML content, but that does not make it safe to place inside an HTML attribute, JavaScript, URL, or shell. When the sanitizer policy changes, consider reprocessing stored content and testing compatibility.

If the feature only needs plain text, do not accept active HTML. Store plain text and display it using text-setting APIs; that is usually the simpler and lower-risk choice.

## 6. Output encoding: context-appropriate protection at the point of use

Output encoding transforms special characters so the target parser treats them as data. You must choose the encoder matching the exact context and perform it right at the sink—the point where data enters the output. There is no single escape function that works for every context.

### HTML text and HTML attributes

When inserting data into HTML text content, characters with markup meaning such as `&` and `<` must be encoded according to HTML rules. When inserting data into an attribute, use a quoted-attribute encoder and always wrap the value in quotes. Avoid placing data into event attributes, the `style` attribute, or positions with executable semantics.

Example with the DOM API:

~~~js
const message = document.querySelector('#message');
message.textContent = userInput;
~~~

`textContent` sets the string as text. `innerHTML` tells the browser to parse the string as markup and can create XSS if the string contains unsafe content. Only use HTML sinks when markup is genuinely required and the content has been processed by a suitable sanitizer.

In template engines, keep auto-escaping enabled by default. Do not disable escaping simply to make characters display as desired. If a template allows marking a value as safe HTML, use that only for sanitizer output with a clear origin and policy.

### JavaScript

Avoid concatenating untrusted data directly into inline JavaScript code, script strings, expressions, or HTML event attributes. The safe approach is usually to place data into DOM elements using appropriate APIs or fetch data from a JSON endpoint and handle it as data.

If data must be passed into JavaScript, use a serializer tailored for that format and the framework's safe embedding mechanism. `JSON.stringify` produces valid JSON strings, but by itself it does not guarantee safety when the result is embedded directly into an HTML document inside a `script` tag; the HTML parser still has its own rules, such as closing script tag sequences. Prefer a separate JSON endpoint or framework-verified data embedding helpers.

### URLs

URLs require two separate steps. First, validate the URL against application policy: allowed schemes, allowed hostnames or origins, valid ports, and valid paths. Encoding does not prevent a dangerous URL like `javascript:` if the application accepts that scheme. Next, encode individual components such as path segments or query parameters using dedicated URL APIs.

Example of building a query parameter:

~~~js
const target = new URL('/search', window.location.origin);
target.searchParams.set('q', userQuery);
link.href = target.href;
~~~

The code above places the value into a query parameter instead of concatenating strings arbitrarily. If users are permitted to supply a complete destination URL, parse the URL and enforce a scheme/host allowlist before assigning it to `href` or redirecting. Do not encode an entire URL as though it were a single component.

### JSON

When returning JSON from an API, use the framework's serializer or a standard JSON library; do not manually concatenate strings to build JSON. Set the correct `Content-Type: application/json` and restrict returned fields according to the API contract. A serializer guarantees valid JSON syntax, but does not replace stripping sensitive data or checking access permissions.

If a JSON string is subsequently inserted into HTML, it passes through an additional HTML context. JSON serialization does not automatically make a string safe for all HTML sinks. Maintain clear format boundaries and use the framework's safe data embedding mechanisms when truly needed.

### SQL, shell, and languages with command syntax

SQL and shells demonstrate why a single generic encoder cannot be used. For SQL, use prepared statements or parameterized queries so the database separates statement structure from values. Do not use HTML encoding for SQL. For dynamic table names, column names, or operators, use a fixed identifier allowlist.

For shells, avoid constructing a command string from user data. Invoke programs via process-creation APIs that accept an executable and separate arguments, disable shell mode if supported by the API, allowlist programs, and validate arguments against command semantics.

~~~js
import { spawn } from 'node:child_process';

// revision must be validated against the commit format permitted by the application.
const child = spawn('git', ['show', validatedRevision], { shell: false });
~~~

Separating arguments prevents the shell from interpreting semicolons, pipes, or substitution characters as command syntax. However, the invoked program can still treat an argument starting with a dash as an option. Therefore, command-specific validation, allowlists, and option delimiters like `--` (if supported by the program) are still necessary.

## 7. Frequently overlooked output points

### Logs and observability systems

Untrusted data written to logs can forge log lines or corrupt record structures. Use structured logging so data fields are serialized separately, and let the library handle control characters or newlines. Do not concatenate input directly into multiline log formats.

Logs are also a data leakage channel. Do not log passwords, access tokens, session cookies, secret keys, or full personal payloads unless there is a clear operational need and explicit safeguards. Mask or strip sensitive fields before writing; restrict read permissions, retention periods, and log forwarding to external systems.

### APIs and error messages

Validate request schemas on the server, and limit body size, content types, and element counts. When returning responses, serialize in the proper format and include only fields the caller is authorized to see. Do not arbitrarily return raw internal objects or ORM entities because they may contain tokens, internal flags, personal data, or unauthorized relationships.

Error messages for clients should be sufficient for handling without disclosing stack traces, queries, internal paths, configuration, keys, or another user's data. Write diagnostic details to protected logs alongside a correlation ID for lookup. When reflecting user data in HTML responses, still encode it for the HTML context.

HTTP headers are also structured output. Do not allow untrusted data to freely construct header names or values. Use framework APIs and reject CR/LF newline characters in values that may enter headers to avoid response splitting.

### File uploads and downloads

Filenames, extensions, MIME types, and file contents can all be spoofed. For uploads, combine multiple checks:

- Allowlist the file types the feature genuinely needs; check extensions after normalizing the filename.
- Do not trust browser-sent MIME types; inspect format signatures or parse with an appropriate library.
- Limit size, count, processing time, decompressed size, and nesting depth to mitigate anomalous compressed files.
- Rename stored files to server-generated identifiers; keep the original name only as controlled metadata.
- Store outside the web root or in isolated storage; do not execute and do not allow direct serving as active content.
- Scan for malware or use an isolated processor when risk level and file type warrant it.
- Check ownership and access permissions on every download; do not rely on the user knowing the URL.

When returning files, choose the appropriate `Content-Type`, consider `Content-Disposition: attachment` for file types meant to be downloaded, set `X-Content-Type-Options: nosniff`, and do not allow filenames to construct arbitrary headers. HTML, SVG, or formats capable of containing scripts require a separate policy, potentially served from an isolated origin.

## 8. A sample processing flow

Suppose an API receives a display name and stores it in the database. On the server, check type and bounds per the contract, query using parameters, and return JSON via the serializer:

~~~ts
const input = request.body?.displayName;

if (typeof input !== 'string') {
  return response.status(400).json({ error: 'Invalid displayName' });
}

const displayName = input.normalize('NFC').trim();
if (displayName.length < 1 || displayName.length > 80) {
  return response.status(400).json({ error: 'Invalid displayName' });
}

await database.execute(
  'INSERT INTO profiles (user_id, display_name) VALUES (?, ?)',
  [authenticatedUser.id, displayName]
);

return response.status(201).json({ displayName });
~~~

This is an illustrative skeleton; character rules, normalization, length, and return types must fit the actual framework, driver, and business domain. A validated value must still be treated as untrusted data when placed into HTML. In the UI, display it using `textContent` or template auto-escaping. If the API returns JSON, the serializer handles JSON syntax; if the same value is used in a URL, the URL must be validated and the corresponding URL component encoded.

This example shows that each layer has its own responsibility: normalization provides a consistent representation, validation satisfies the contract, parameterized queries keep data separate from SQL syntax, the serializer builds valid JSON, and HTML encoding in the UI prevents data from becoming markup.

## 9. Common design mistakes

| Mistake | Why it is insufficiently safe | Proper approach |
|---|---|---|
| Validate only, then insert string into HTML | A valid string can still contain markup or characters meaningful in HTML | HTML-encode at the sink or use a DOM text-setting API |
| HTML-encode data immediately upon receipt | Data is coupled to an unknown output context; may double-encode or break search and business logic | Store data semantically; encode at each sink |
| Use one escape function for HTML, JavaScript, URLs, and SQL | Each parser has its own syntax and rules | Use context-appropriate encoders/serializers or safe APIs |
| Strip dangerous characters with regex | Can miss syntax variants and corrupt valid data | Field-level allowlists; use dedicated parsers/sanitizers when needed |
| Trust client-sent MIME types or filenames | Metadata can be spoofed and content may differ from the extension | Combine allowlists, signature checks, limits, and isolated storage |
| Escape shell command strings and concatenate into a command | Quoting rules depend on the shell and errors can arise in other layers | Invoke executable with separate argument list, `shell: false`, allowlist, and validation |
| Serialize JSON and embed directly into HTML script | Valid JSON is not guaranteed safe inside the HTML parser | Use a JSON endpoint or the framework's safe embedding helpers |
| Log full requests and tokens | Logs become a store of secrets and personal data | Structured logging, redaction, restricted permissions, and retention limits |

## 10. Design and review checklist

- [ ] Identify data sources, trust boundaries, and every sink the data can reach.
- [ ] Parse according to protocol, enforce size limits, and avoid repeated decoding.
- [ ] Canonicalize before validation, comparison, authorization, or path checks when required by the data domain.
- [ ] Validate server-side by type, structure, allowlist, value range, and business rules.
- [ ] Enforce access control checks independently of format validation.
- [ ] Use prepared statements for SQL values and safe process-creation APIs for OS commands.
- [ ] Sanitize only when active content must be preserved; use a parser-based library with an allowlist policy.
- [ ] Encode at the output point matching the exact HTML text, attribute, JavaScript, URL, or JSON context.
- [ ] Serialize API responses using standard libraries; restrict returned fields and strip sensitive data.
- [ ] Protect logs from control characters, record forging, and secret leakage.
- [ ] Handle uploads with multi-layer checks, isolated storage, and download access control.
- [ ] Test data with special characters, Unicode equivalents, percent-encoding, double-decoding, XSS payloads, directory-escaping paths, and dash-prefixed arguments.

When reviewing a data flow, ask in sequence: what value is the data interpreted as, is it valid for business logic, does the next operation separate data from command syntax, and in what context will the final sink interpret it? Answering these four questions helps place the right control at the right boundary, rather than expecting a single input filter to protect all downstream uses.
