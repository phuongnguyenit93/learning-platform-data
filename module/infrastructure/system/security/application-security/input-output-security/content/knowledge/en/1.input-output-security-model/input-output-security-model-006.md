# Defenses Must Cover the Entire Data Flow

## Objectives

A secure application must control data from the moment it is received, throughout processing, until it is sent outward or passed to another component. Checking data only at an input form is insufficient: data can arrive from APIs, uploaded files, databases, queues, caches, third-party services, or internal jobs; it is then placed into queries, HTML pages, JavaScript, URLs, logs, operating system commands, or API responses.

This lesson explains how to coordinate four techniques with distinct purposes:

- **Input validation** determines whether data matches the structure and business rules accepted by the application.
- **Canonicalization** converts data into a canonical representation when a value can be written in multiple equivalent ways.
- **Sanitization** removes or transforms disallowed content in a format where a functional subset must be preserved, such as rich-text HTML.
- **Output encoding** represents data so that special characters are not interpreted as syntax or executable code by the target interpreter.

These techniques complement one another. No single generic "cleaning" function can replace them all. The right control depends on the data source, format, point of use, and context the data enters.

After this lesson, learners can:

1. Identify trust boundaries in a data flow.
2. Choose the right technique among validation, canonicalization, sanitization, and output encoding.
3. Prevent injection in SQL, shells, HTML, JavaScript, URLs, and APIs.
4. Build a secure uploaded-file handling workflow.
5. Reduce risks of log forging, secret exposure, and information leakage through responses.
6. Design tests to confirm data remains safe at every point of use.

## 1. Data flow and trust boundaries

Treat data as untrusted until the application has parsed, validated, and applied appropriate rules to it. "Coming from an internal system" does not mean "safe": a database record may have originated from a user, a queue message may have been produced by a compromised service, and cached data may be stale or malformed.

Common sources include:

- Browsers, mobile applications, webhooks, and partner APIs.
- Files, images, documents, compressed archives, and bulk data imports.
- Databases, caches, queues, event buses, and mutable configurations.
- Results from third-party services, search engines, or identity systems.
- Data entered by staff via admin tools and data reprocessed from logs.

A typical flow can be illustrated as follows:

    Data source
        |
        v
    Parse proper format and enforce size limits
        |
        v
    Normalize representation when needed
        |
        v
    Check structure, type, value range, and business rules
        |
        v
    Check permissions on related resources
        |
        v
    Process using APIs, parameterized queries, and safe operations
        |
        +------> Write structured logs with sensitive data stripped
        |
        v
    Select proper encoding for each data output target
        |
        v
    HTML / JavaScript / URL / JSON / files / other systems

Each arrow crossing a boundary is an opportunity for data to change or be interpreted in a new context. A username field may be displayed in HTML, written to logs, and sent via an API. The same value must be handled differently at each destination.

Three questions must be kept distinct:

- **Is the data valid?** This is the question of validation.
- **What representation is the data in?** This is the question of canonicalization and parsing.
- **How will the destination interpret the data?** This is the question of output encoding or the corresponding safe API.

Access control is a separate control. An ID that is properly formatted and exists still does not mean the caller is allowed to read or modify the resource bearing that ID.

## 2. Four techniques and their roles

### 2.1. Input validation: accepting only necessary valid data

Validation checks whether data satisfies the input contract. The contract should clearly specify:

- Data types: string, integer, decimal, boolean, datetime, enum, or nested structure.
- Minimum and maximum length; element count limits and structural depth.
- Value ranges, units, precision, and formats.
- Business rules, such as an end date not preceding a start date.
- Required fields, optional fields, and how undeclared fields are handled.

Prefer **allowlists**: accept only values or structures known to be valid. For example, if an order status can only be **pending**, **paid**, or **cancelled**, check for that exact set of values instead of trying to block a list of dangerous keywords.

Type and range checks must be performed after parsing data with an appropriate parser. Do not rely on loose type coercion, such as accepting an empty string as zero or accepting the leading numeric prefix of a string while ignoring the rest.

Validation is not a complete anti-injection control. A string can be completely valid under business rules yet still dangerous if concatenated directly into SQL, HTML, or a shell command. A display name like O'Connor is valid data; the application must use parameterized queries and appropriate output encoding rather than banning apostrophes.

When input is invalid, return clear errors at the level the user needs to know, without revealing stack traces, queries, internal paths, or configurations. For APIs, use a stable error structure, appropriate error codes, and messages free of sensitive data.

### 2.2. Canonicalization: unifying representation before making decisions

A value sometimes has multiple equivalent representations. For example:

- Paths may contain single-dot or double-dot components, varying separators, or symbolic links.
- URLs may contain percent-encoded characters.
- Unicode text may represent the same character using different combining forms.
- Domain names may have uppercase letters, lowercase letters, or internationalized representations.
- Data may be encoded across multiple layers by proxies or intermediate components.

Canonicalization converts data into the canonical form defined for that data domain. When needed, normalize before validation, comparison, permission checks, or path checks. If one representation is validated while another component subsequently decodes or normalizes differently, the application may validate one value and use another.

A secure workflow requires the following principles:

1. Identify the exact format and protocol decoding rules.
2. Parse and normalize under one consistent rule at the appropriate boundary.
3. Validate the value after normalization.
4. Pass the canonical form through subsequent steps; avoid unintended repeated decoding or normalization.
5. If a downstream component must apply its own normalization rules, verify both sides share the same interpretation.

Do not normalize every string mechanically. For example, do not arbitrarily alter passwords, tokens, cryptographic signatures, or binary data; even minor changes can corrupt the value or break verification. Normalize only when the data type contract explicitly specifies how to do so.

Example with file paths: checking a raw string for two dots and allowing it otherwise is insufficient. Resolve the path according to OS rules, determine the real path after processing relative components and symbolic links, and verify the result remains inside the permitted root directory. Comparisons must account for directory boundaries; simple string prefix checks can mistake a directory named uploads-old as a child of uploads.

### 2.3. Sanitization: retaining a permitted subset

Sanitization is appropriate when the product needs to accept structured content and retain some of its functionality. A typical case is an editor allowing users to submit HTML with formatting such as paragraphs, lists, and links.

A safe HTML sanitizer must:

- Use a real HTML parser; never use regular expressions to attempt to parse HTML.
- Allowlist permitted tags, attributes, and URL protocols.
- Remove dangerous tags, event attributes such as click handlers, and executable content.
- Validate URLs in link and image attributes, including allowed schemes.
- Properly handle nested structures, malformed attributes, and cases where the parser auto-repairs HTML.
- Use a maintained library with explicit configuration, and update it when security patches are released.

Sanitization is not synonymous with output encoding. If the application only needs to display plain text, keep the data unchanged and encode when placing it into HTML. Use a sanitizer only when a subset of markup genuinely must be permitted. A sanitizer also does not replace validation for length, ownership, or business rules.

Do not sanitize a string once and treat it as safe in every context. Sanitized HTML can still be unsafe when inserted into JavaScript, CSS, URLs, SQL, or shells. If content is transformed after sanitization, re-evaluate it because the transformation can introduce new structures.

### 2.4. Output encoding: protecting per exact usage context

Output encoding converts special characters into representations that the target parser understands as data. You must choose the encoder for the **exact context at the insertion point**. HTML text, HTML attributes, JavaScript, URLs, and JSON have different rules.

Encoding too early and storing the result in the database often causes double-encoding, corrupts display, and hinders data reuse. Store data in the business domain's canonical form and encode right before placing it into a specific destination.

## 3. Selecting controls by output context

| Target of use | Recommended handling | Mistakes to avoid |
|---|---|---|
| HTML text content | Template engine with auto-escaping or DOM API like **textContent** | Concatenating strings into **innerHTML** |
| HTML attribute | Quoted attributes, encoder for HTML attributes; validate attribute values | Placing data into event attributes or dangerous attributes |
| JavaScript | Avoid interpolating data into code; pass data via JSON serializer or safe framework mechanism | Concatenating strings then using **eval** or generating dynamic code |
| URL | Encode individual URL components; validate allowed scheme, host, and destination | Treating URL-encoding as a safe-destination check |
| JSON | Use a JSON serializer and correct Content-Type | Manually building JSON via string concatenation |
| SQL | Parameterized queries; allowlist for dynamic table names, columns, or sort directions | Manually escaping then concatenating query strings |
| Shell / OS process | Process invocation API with fixed executable and argument array; disable shell if possible | Concatenating input into a shell command string |
| Log | Structured logger, field limits, strip or mask sensitive data | Writing untrusted data verbatim into log lines |

### 3.1. HTML: distinguishing content and attributes

When displaying a name or comment as text, the template engine must encode special characters for the HTML context. For DOM manipulation, prefer assigning **textContent** or creating text nodes.

Do not place untrusted data into **innerHTML**, **outerHTML**, **document.write**, event attributes like **onclick**, or CSS content. If the product must display user-generated HTML, sanitize it using a dedicated library with an appropriate allowlist.

Example:

    // Safe for text content:
    element.textContent = userComment;

    // XSS risk if userComment is untrusted data:
    element.innerHTML = userComment;

In templates, know the framework's default escaping mode. Some "raw HTML" or "safe" syntaxes disable escaping; use them only when data has been properly sanitized and the scope of use is controlled.

### 3.2. JavaScript: data must not become code

Avoid embedding user-controlled strings directly into JavaScript blocks. A safer approach is passing data as JSON via the framework's safe serialization mechanism, or fetching from a JSON endpoint and parsing with a standard parser.

Do not use **eval**, **Function**, self-generating code template processors, or string-executing APIs to handle data. If an application must embed JSON in an HTML document, use a serialization mechanism designed specifically for HTML embedding; valid JSON by itself does not guarantee safety when placed inside a script tag, because the HTML parser still has its own rules. Prefer placing data in a separate JSON response or using framework-verified helpers.

### 3.3. URL: encode components and validate destinations

URL-encoding protects the syntax of a URL component, such as a query parameter value or a path segment. It does not confirm whether the URL points to a trusted location.

If users provide a URL for redirecting, loading resources, or creating links, check the scheme and host against policy. For example, if only HTTPS links to a known set of domains are allowed, parse the URL using a standard library, verify the scheme and hostname after parsing, and only then use it. When rendering the URL inside an HTML attribute, still handle the HTML attribute context properly.

Do not build URLs via arbitrary string concatenation. Use a URL builder to encode each component separately and avoid cases where question marks, ampersands, hashes, separators, or Unicode characters alter the structure.

### 3.4. JSON and APIs: serialize properly, expose just enough

When returning JSON, use the platform's serializer and set Content-Type to **application/json** with an appropriate charset. Do not manually concatenate JSON strings. Clients must parse JSON with a standard parser and continue encoding data per context when displaying it in the UI.

APIs should validate schemas on both requests and responses at necessary boundaries. For requests, limit body size, depth, element count, and data types; reject disallowed fields if required by the contract. Do not bind entire client objects directly into sensitive entities or models: doing so can allow modifying fields such as role, ownerId, payment status, or admin privileges. Explicitly map the fields permitted by the endpoint.

For responses, return only the fields the caller needs. Do not send passwords, tokens, secret keys, unnecessary personal data, internal information, or debug fields. Error messages should suffice for client handling without exposing queries, stack traces, server paths, table names, or configurations.

## 4. Preventing injection where data is interpreted

Context-aware output encoding is one part of defense. For systems with dedicated query languages or command syntaxes, use APIs that separate data from syntax.

### 4.1. SQL and data queries

Use prepared statements or parameterized queries for all values. For example, a query filtering by email must pass the email through a separate parameter rather than concatenating it into the SQL string.

    // Conceptual pattern: value passed via parameter
    db.query(
      "SELECT id, display_name FROM users WHERE email = ?",
      [email]
    );

Parameterization generally does not apply directly to table names, column names, or sort keywords. If dynamic column or sort direction selection is needed, map the input to a fixed allowlist of identifiers. Do not use manual escaping as a substitute for parameterization.

### 4.2. Shells and invoking processes

Avoid building a command string from input data. Prefer process-launching APIs that take a fixed executable and a separate argument array, and disable execution through a shell. If the target program supports an end-of-options marker, use it to prevent an argument from being interpreted as a command flag; arguments must still be validated against the program's contract.

Restrict process privileges, working directory, environment variables, runtime, and resources. Do not run processes with administrative privileges merely for convenience. If a task can be performed using an in-application library, prefer the library over an OS command.

### 4.3. Templates, expressions, and other parsers

Anywhere an interpreter exists, injection risk exists: template engines, search filters, expressions, NoSQL queries, LDAP, XPath, CSV parsers, or configuration languages. Look for parameterized APIs or safe AST-building APIs. If dynamic syntax must be constructed, allowlist each component and keep data separate from syntax.

## 5. Handling uploaded files as an untrusted data stream

Client-sent filenames and extensions do not prove the true content of a file. Content-Type headers can also be spoofed. An upload workflow should combine multiple layers:

1. **Ingestion limits:** limit total request size, file size, file count, processing time, and resource usage.
2. **Name handling:** generate a new server-assigned storage filename; never use the raw client name as a path. If the display name must be kept, store it separately as metadata and encode when rendering.
3. **Content type checking:** compare allowed extensions, parsed MIME, and format signatures (magic bytes). Do not rely on a single indicator.
4. **Safe parsing:** use up-to-date parsers; enforce limits on page count, image dimensions, entry count, directory depth, and decompression ratio. Account for compressed files that can exhaust CPU or memory.
5. **Isolation and scanning:** temporarily store in a quarantine area, scan for malware, or use a risk-appropriate content inspection workflow. Move to the serving area only after checks complete.
6. **Storage and permissions:** store outside the web root or in separate object storage; use random identifiers; apply least privilege and check download permissions on every request.
7. **Serving files:** set Content-Type accurately based on verified content, consider Content-Disposition as attachment, and enable **X-Content-Type-Options: nosniff** when appropriate. Do not let browsers sniff untrusted content types.

For images, consider decoding and re-encoding into a supported format to strip metadata or unnecessary structures. For complex documents, conversion in an isolated environment may be necessary. Malware scanning does not replace resource limits and access controls.

When handling paths, map file IDs to server-managed storage locations. Do not directly concatenate client-sent paths onto a root directory. If relative paths must be accepted, canonicalize, verify the real path lies within the permitted area, and account for symbolic links and concurrent changes.

## 6. Safe logging and preventing data leakage

Logs often contain user-controlled data. If written verbatim, an attacker can inject newlines or delimiters to forge events, corrupt log structures, or hinder investigation.

Recommendations:

- Use a structured logger with separate fields, rather than concatenating messages into a free-form line.
- Normalize or strip control characters, CR/LF, and log-format delimiters before writing untrusted fields.
- Limit field lengths to prevent log flooding and abnormal storage costs.
- Mask or remove passwords, access tokens, refresh tokens, cookies, API keys, payment data, and unnecessary personal information.
- Log correlation identifiers and essential events rather than full requests or responses.
- Restrict log read permissions, encrypt storage when appropriate, set retention periods, and monitor access.
- Ensure log data is not reused as HTML or commands without passing through handling for the new context.

Do not log full headers, bodies, or request objects by default. If payloads must be stored for investigation, define permitted fields, purpose, retention period, and authorized personnel. Avoid putting secrets into error messages or telemetry.

## 7. Designing controls across the lifecycle

Good design attaches controls to each boundary and point of use.

| Stage | Question to answer | Typical controls |
|---|---|---|
| Ingestion | Is the request properly formatted and within limits? | Standard parser, body limits, timeouts, schema |
| Normalization | Are there multiple representations for the same value? | Rule-based canonicalization, avoid repeated decoding |
| Validation | Does the value match the contract and business rules? | Allowlists, types, lengths, value ranges |
| Authorization | Does the caller have permission on this object? | Server-side authorization, per-resource permission checks |
| Processing | Could data be interpreted as syntax or commands? | Parameterized APIs, safe builders, separate arguments |
| Storage | Is data kept in an appropriate form? | Store business-domain values, access controls, data classification |
| Output | Which context will the destination interpret the value in? | HTML/attribute/URL/JavaScript encoding or JSON serializer |
| Logging | Is there a risk of log forging or secret exposure? | Structured logs, limits, redaction, and access control |

Architectural principles that reduce errors:

- Define shared schemas while still validating at each service's trust boundary; never assume every caller has already validated.
- Use standard framework libraries and APIs; avoid writing custom encoders, parsers, or sanitizers.
- Place encoding logic at the presentation layer or output adapter, close to where data enters the target parser.
- Store data in the business domain's canonical form; do not store HTML-encoded versions for reuse across multiple places.
- Maintain data classification and provenance when traceability is needed; a field that has passed through a database can still be untrusted data.
- Separate secrets from display data and logs; grant least privilege to each component.
- Track versions of parsers, sanitizers, and frameworks and apply security patches.

## 8. Comprehensive example: a user comment

Suppose a user submits a comment via an API. The comment is stored in the database, displayed on a web page, returned via API, and partially recorded in audit logs.

Appropriate workflow:

1. The API parses JSON using a standard parser, enforces body limits, and checks the schema: the comment must be a string, within length limits, and belong to a valid target object the user is permitted to comment on.
2. The server checks permission to create a comment on the object. Do not trust client-sent userId or ownerId; derive identity from the authenticated session or token.
3. Store content in its original text form that satisfied the contract. Do not HTML-encode before storing.
4. When rendering on a page, use a template engine with auto-escaping or DOM **textContent**. If the product allows formatted HTML, run a dedicated sanitizer with an allowlist and still evaluate how the result is inserted into the page.
5. When returning via API, serialize the object with a JSON serializer and return only necessary fields.
6. When logging, record event ID, actor ID, object ID, timestamp, and outcome. Do not log the full comment content if unnecessary; limit and handle control characters if text fields are included.

A string can be valid in step 1 yet still require output encoding in step 4. A comment stored in a database must still be treated as untrusted data when displayed. This is why controls must cover the entire flow.

## 9. Common design mistakes

- **Validating only in the UI:** clients can be bypassed or requests modified. Critical checks must reside on the server.
- **Using keyword blocklists:** blocklists often miss cases and can reject valid data. Define contracts and allowlist needed values.
- **Assuming database data is safe:** data may originate from external sources or have been modified.
- **Using one escape function everywhere:** an HTML encoder does not replace URL, JavaScript encoders, or parameterized APIs.
- **Encoding before storing:** causes double-encoding and makes data hard to reuse; encode at the output point.
- **Using regex to clean HTML:** HTML is a structured language; use dedicated parsers and sanitizers.
- **Checking only file extensions:** client extensions and MIME types can be forged; verify content and limit parsers.
- **Concatenating strings to build SQL or shells:** data can be interpreted as syntax; use parameters or separate-argument APIs.
- **Logging full requests:** can leak tokens, cookies, personal data, and enable log line forging.
- **Validating before normalizing:** different representations can pass checks and then be interpreted as the same dangerous value later.
- **Reusing encoded data in different contexts:** encoding is meaningful only for a specific parser and position.

## 10. Testing and completion criteria

Tests should cover valid inputs, malformed inputs, and data capable of altering how target parsers interpret content.

Required test categories:

- **Schema:** missing fields, extra fields, wrong types, empty strings, out-of-range values, oversized numbers, overly long arrays, and overly deep structures.
- **Canonicalization:** letter case, Unicode equivalents, percent-encoding, separators, relative paths, paths with symbolic links, and multi-layer encoded data.
- **HTML/XSS:** special characters in content and attributes, malformed markup, event attributes, disallowed URLs, and HTML processed by a sanitizer.
- **Injection:** quotes and syntactic characters in SQL values, command parameters containing spaces or hyphens, and data in dynamic queries.
- **Files:** mismatched extensions and MIME types, invalid format signatures, oversized files, anomalous compressed files, path-confusing filenames, and disallowed files.
- **API:** sensitive fields sent by clients, errors not leaking stack traces, responses omitting internal fields, and correct Content-Type.
- **Logs:** CR/LF, control characters, overly long fields, tokens or cookies in payloads, and log access permissions.
- **Data flow:** the same value passing through databases, caches, queues, and multiple output points; verify each destination applies its own controls.

During security testing, use test data in an authorized environment and inspect outcomes as well as logs, responses, and stored data. Do not check only that a request is rejected; verify there are no side effects such as partial data writes, uncleaned temporary files, or secrets written to logs.

A data flow can be considered protected when:

- Every input source has an appropriate parser, limits, and schema.
- Values are canonicalized in the right place and are not interpreted differently across components.
- Validation and authorization are performed on the server.
- All query or process invocations separate data from syntax.
- Every output point uses a context-appropriate serializer or encoder.
- Rich-text HTML content is sanitized with a dedicated library.
- Files are verified, isolated, stored, and served according to policy.
- Logs are structured, tamper-resistant, and free of unnecessary secrets.
- Paths through APIs, databases, caches, queues, and third-party services are all tested.

Input/output defense is effective only when treated as a cross-cutting responsibility of application architecture. Validation determines which data is accepted; canonicalization unifies understanding; sanitization restricts allowed structured content; output encoding protects the parser at the point of use. Properly combining these layers reduces injection, XSS, unsafe file handling, and data leakage while preserving valid business data.
