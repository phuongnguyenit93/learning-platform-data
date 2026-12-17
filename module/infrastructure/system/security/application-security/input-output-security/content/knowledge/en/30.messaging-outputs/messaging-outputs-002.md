# Canonicalization Between Producer and Consumer

In a multi-service system, data often passes through multiple producers (components that create or send data) and consumers (components that receive, parse, or use data). The same value can be represented in several ways: precomposed or combining Unicode characters, percent-encoded delimiters in URLs, paths with dot-dot segments, escaped JSON strings, or filenames sent over multipart requests. If a producer, proxy, gateway, and consumer interpret those representations differently, security checks may inspect one value while the actual operation uses another.

Canonicalization is the process of converting a representation into an agreed canonical form so that components compare and process the same meaning. In input and output security, the goal is to ensure producer and consumer share the same interpretation of data, validate the exact value that will be used, and then encode outputs for the target context. Canonicalization helps prevent injection, XSS, path traversal, and authorization bypasses caused by parsing differentials; on its own, it does not replace validation, sanitization, access control, or output encoding.

## 1. Why Must Producer and Consumer Agree on a Canonical Form?

Suppose a gateway inspects a path string before forwarding, while the backend service URL-decodes it one more time. The gateway might see a string without a double-dot segment, whereas the final consumer receives a path containing a traversal segment. Similarly, one service might check an account name in Unicode NFC form while another compares it in unnormalized form. Attackers exploit the gap between two interpretations to bypass filters, access unintended resources, or corrupt data.

Differences commonly appear at the following boundaries:

- **Transport encodings:** URL percent-encoding, HTML entities, JSON escapes, Base64, multipart, and protocol encoding layers.
- **Character sets:** UTF-8 versus other charsets, precomposed Unicode strings versus combining mark sequences, invalid or replacement characters.
- **Data structures:** JSON with duplicate keys, inconsistent data types, whitespace, large numbers, or null values.
- **Paths and resource names:** forward/backslashes, single-dot or double-dot segments, encoded delimiters, symbolic links, and operating system differences.
- **Parser rules:** proxies, WAFs, gateways, and applications may handle headers, delimiters, or malformed data differently.

A key principle is that every component handling the same data must share an explicit contract on encoding, charset, parser, normalization rules, and the form of the value being checked. Never assume data is safe simply because it came from an internal service or passed through a gateway.

## 2. Distinguishing Canonicalization, Validation, Sanitization, and Output Encoding

These four operations have distinct goals and usually must work together:

| Operation | Goal | Example | What it does not solve |
|---|---|---|---|
| **Canonicalization** | Convert equivalent representations into a single canonical form using defined rules. | Normalize identifiers to Unicode NFC; parse URLs with a standard parser; resolve paths after protocol-accurate decoding. | Does not by itself prove data is valid or harmless. |
| **Validation** | Check whether a value conforms to allowed structure, type, value domain, and business rules. | Accept only order IDs matching the published pattern; limit file size; check URL scheme against an allowlist. | Does not convert data to canonical form; checking before canonicalization can miss equivalent representations. |
| **Sanitization** | Remove or transform content to retain only the subset allowed for a specific purpose. | Use an HTML sanitizer with an allowlist of tags, attributes, and URL schemes when allowing users to submit rich HTML. | Does not replace validation or encoding; ad-hoc rules stripping a few dangerous strings are usually insufficient. |
| **Output encoding** | Encode data at the output sink so it is treated as data in the target context rather than executable syntax. | HTML-escape text; use a JSON serializer; pass arguments via a process API instead of concatenating a shell string. | Cannot fix business-invalid data or broken authorization decisions. |

The usual order is to decode according to the protocol, parse, canonicalize, validate the canonical value, check permissions, and run business logic. When emitting data, use a serializer or output encoding appropriate for the target context. Sanitization is added only when the product genuinely needs to accept active content types, such as formatted HTML.

Do not "clean" all input upon arrival by stripping quotes, brackets, slashes, or keywords like `script`, `select`, or `../`. That approach can corrupt legitimate data, produce a value different from what the user sent, and still miss alternative representations. Normalize per contract, validate against an allowlist, and protect the point of use with parameterized APIs or context-aware encoding.

## 3. Data Contract at the Producer–Consumer Boundary

Producer and consumer should agree on at least the following items:

1. **Format and version:** content type, schema, schema version, and how unrecognized fields are handled.
2. **Encoding and charset:** e.g., UTF-8 JSON; define how invalid bytes or strings are handled. Do not guess the charset when the protocol specifies it.
3. **Decoding rules:** which layer is responsible for decoding, which components are decoded, and how many times decoding runs. Each protocol encoding layer is processed exactly once.
4. **Canonical form:** which fields require Unicode normalization, casing rules, URL or path normalization, and which fields must preserve original raw bytes.
5. **Validation:** types, lengths, value domains, allowlists, relational constraints, and behavior when data is invalid.
6. **Security semantics:** from which trusted source identity, tenant, owner, and permissions are obtained; never trust client-asserted fields for authorization decisions.
7. **Errors and limits:** rejecting malformed or ambiguous data, size limits, nesting depth, element counts, and parsing timeouts.

Reference flow:

~~~mermaid
flowchart TD
    A[Producer creates typed data] --> B[Validate schema and business rules]
    B --> C[Normalize per contract if needed]
    C --> D[Protocol serializer and encoding]
    D --> E[Transport / gateway]
    E --> F[Consumer checks limits and Content-Type]
    F --> G[Decode exactly once and parse]
    G --> H[Canonicalize values per contract]
    H --> I[Validate canonical values]
    I --> J[Check authorization and business logic]
    J --> K[Serializer / output encoding at sink]
~~~

Producers should emit typed data using a reliable serializer rather than manually concatenating JSON, URLs, or messages. Producers may validate data against the schema to catch errors early, but consumers must still validate independently because data passing through queues, caches, partner integrations, or service accounts may be altered or produced by a different version.

Consumers must clearly distinguish raw data from parsed data. Avoid passing the same variable across multiple layers with unclear assumptions about whether it has already been decoded or normalized. Using distinct data types or variable names reflecting state—such as `raw_payload`, `parsed_request`, and `canonical_resource_id`—reduces the risk of double decoding or skipped validation.

If digital signatures, MACs, hashes, or integrity checks are used, both sides must agree on the exact bytes or representation being signed. Do not normalize after signature verification and still treat the result as the signed content. If the protocol specifies signing over a canonical form, both sides must use the exact same canonicalization algorithm, version, and field ordering; if it signs raw bytes, preserve raw bytes for verification.

## 4. Safe Canonicalization Rules

### 4.1 Decode at the Right Layer, Exactly Once

Decoding must follow the protocol format and designated parser. For instance, URL percent-encoding is handled by the URL parser; JSON escapes are handled by the JSON parser; multipart is handled by the multipart parser. Do not apply a generic decode chain to every input.

- Reject malformed escape sequences, invalid UTF-8 bytes, or unsupported charsets if the application has no explicit rule to handle them.
- Do not decode repeatedly in a loop until a string "looks clean." One layer of percent-encoding can turn into a literal percent sign after one decode; if a downstream layer decodes again, the meaning can change.
- Do not manually decode data and then feed it into a parser that automatically decodes the same layer.
- Document which component owns decoding responsibility. If both a proxy and an application decode a field, inspect the configuration and actual behavior of both.

### 4.2 Normalize Before Comparing and Validating

When multiple representations share the same meaning in a data domain, convert them to canonical form before comparing, looking up, or checking against an allowlist. Rules must align with field semantics:

- For Unicode identifiers, NFC can be specified so canonically equivalent strings share the same representation. Apply the same rule when creating, storing, looking up, and comparing identifiers.
- For domain names, use an IDN-capable library and appropriate DNS rules instead of manually converting characters.
- For enum values or technical codes, prefer ASCII character sets and explicit casing rules.
- For passwords, cryptographic keys, signatures, opaque tokens, or binary data, do not arbitrarily trim, change case, or Unicode-normalize. Such transformations can alter the secret itself or the bytes under verification.
- Unicode normalization does not eliminate homoglyphs and does not solve all spoofing risks. Where display names carry confusion risks, enforce separate policies for registration, display, and warnings.

Do not use simple string prefix matching to test whether two paths share the same root directory. For example, `C:\data-private` shares a text prefix with `C:\data`, yet it is not a subdirectory of it. Use platform path APIs, resolve paths according to filesystem rules, and then verify the directory relationship.

### 4.3 URLs and Paths

URLs have multiple components with distinct rules: scheme, host, port, path, query, and fragment. Use a standard URL parser to split components, then validate each component for its intended purpose. Do not validate URLs using simple string checks like "starts with `https://`".

- Allow only required schemes, typically `https`; reject executable or unsupported schemes such as `javascript:` in user-supplied links.
- Compare hostnames after the parser handles case, dots, and IDN according to the chosen rules. Verify exact hosts or an allowlist, not suffix matching without domain boundaries.
- Explicitly define whether relative URLs, user-info, arbitrary ports, private IP addresses, or redirects are accepted.
- Do not manually decode percent-encoded delimiters and reassemble URLs via string concatenation. Characters like `/`, `?`, `#`, and `%2F` can alter structure if processing layers disagree.
- For filesystem paths received from users or archives, parse and decode per source format, reject absolute paths unless permitted, resolve the path beneath the intended root directory, and confirm the resolved path stays within that directory.
- Account for backslashes on Windows, OS separators, null bytes, symbolic links, and differences between existing paths and not-yet-created paths.

For example, when extracting a ZIP archive, do not write each entry name directly to the destination directory. For each entry, resolve the target path against a fixed extraction directory; reject the entry if the resolved path escapes that directory. Simultaneously enforce limits on total extracted size, entry count, compression ratio, and directory depth to mitigate archive bombs.

### 4.4 JSON and Structured Data

JSON parsers must be configured and used consistently across services. Ambiguous cases—such as duplicate keys, out-of-range numbers, excessive nesting depth, oversized payloads, and schema-invalid types—must be rejected or handled strictly per contract. One parser may keep the last value of a duplicate key while another keeps the first; this difference can affect authorization checks or signature verification.

After parsing, validate schema and data types. Do not treat syntactically valid JSON as business-valid data. For instance, a `role` field may be a valid JSON string, yet the consumer must never use a client-supplied value to grant privileges. Permissions must be derived from authenticated sessions, policies, and trusted data sources.

When producing JSON output, use the platform serializer and set the appropriate `Content-Type`, usually `application/json` with the contracted charset. Do not manually concatenate JSON strings or escape quotes by hand. If JSON must be embedded inside an HTML document, handle the HTML script-data context separately; a plain JSON serializer does not guarantee a string is safe to insert anywhere in HTML.

### 4.5 Charsets and Text Data

Lock in UTF-8 or a specific charset in the API contract. Validate `Content-Type` and charset before parsing; do not sniff encoding from content when the protocol specifies it. Reject malformed byte sequences when components lack a unified interpretation. Avoid situations where a gateway replaces bad characters with replacement characters while the consumer rejects or interprets them differently.

Normalize newlines or whitespace only when field semantics allow. Do not trim data indiscriminately: leading or trailing whitespace can be significant in passwords, signatures, keys, or text content. If an identifier field specifies no whitespace is allowed, validation should reject it instead of silently turning it into a different identifier.

## 5. Context-Specific Output Encoding After Canonicalization

Canonicalization produces a consistent value for checking and processing. When a value exits to a sink, protect it according to that sink's syntax. A canonicalized string is not inherently safe for HTML, JavaScript, URLs, JSON, SQL, shell, or logs.

| Output context | Appropriate handling | What to avoid |
|---|---|---|
| HTML text | Use an auto-escaping template engine or text-setting API such as `textContent`. | Concatenating strings into `innerHTML`; replacing a few characters and assuming XSS is prevented. |
| HTML attribute | Use a template engine that encodes attributes; restrict attribute names and values by design. | Placing data into event handlers such as `onclick`, `onerror`, or dangerous attributes. |
| URL in HTML | Parse the URL, validate scheme/host against an allowlist, then encode the value when placing it into an HTML attribute. | Only HTML-escaping the URL without checking the scheme; a `javascript:` URL remains dangerous. |
| JavaScript | Avoid interpolating untrusted data into source code. Pass data via JSON or DOM APIs; if embedding is unavoidable, use a serializer specific to the embedding position. | Concatenating strings into scripts, event handlers, or JavaScript expressions. |
| JSON response | Use a JSON serializer and the exact `Content-Type`. | Building JSON via string concatenation or returning internal objects containing secret fields. |
| SQL | Use prepared statements or query parameters for values; maintain a separate allowlist for table/column names if dynamically selected. | Concatenating SQL strings from input; assuming canonicalization replaces parameterization. |
| Shell / process | Invoke processes using an API that passes an argument array, `shell=false`, or equivalent; control the executable and options. | Concatenating input into a command string or invoking a shell with untrusted data. |
| Log | Use structured logging, encode fields according to log format, and mask secrets. | Writing raw CR/LF from input, tokens, passwords, cookies, or sensitive info directly. |

For XSS, pinpoint whether data enters HTML text, attribute, URL, JavaScript, or CSS. Each context has distinct encoding rules; HTML encoding does not automatically protect JavaScript or CSS. If the product needs to accept user-generated HTML, use a well-maintained sanitizer with an allowlist of tags, attributes, and schemes, and still render content in the right context. Never write custom regex-based sanitizers.

For shell injection, the primary defense is not building commands via string concatenation. Pass the executable and each argument separately via a process API, restrict callable executables, validate values against business domains, and use an end-of-options marker such as `--` when supported. Manual string quoting is shell- and platform-dependent and easily breaks across environments.

For APIs, syntactically valid JSON output encoding is insufficient to prevent data leaks. Construct response DTOs containing only publicly permitted fields; never directly serialize internal entities holding tokens, secrets, cross-tenant data, or administrative attributes. Client-facing errors should use safe error codes and messages; stack traces, queries, and internal configuration belong only in controlled observability systems.

For logs, use a logger supporting structured fields instead of assembling log lines manually. Strip or escape CR/LF per log format to prevent log injection; mask access tokens, refresh tokens, cookies, passwords, API keys, and personal data per policy. Log only necessary correlation identifiers, avoiding full request bodies or sensitive headers.

## 6. Examples of Cross-Layer Differentials

### 6.1 Double URL Decoding

A path percent-encoded across multiple layers can change meaning with each decode pass. If a gateway decodes once to inspect it while a downstream consumer or library decodes a second time, the gateway's allowlist no longer reflects the value the consumer uses.

Countermeasures:

1. Identify which URL parser is responsible for decoding the path and at which layer.
2. Do not manually decode paths before passing them into a router or framework that already parses them.
3. Canonicalize the path using the same rules as the component that accesses the resource.
4. Check authorization against the normalized resource identifier and use that exact identifier for the subsequent operation.
5. Reject malformed escapes, forbidden double encoding, or ambiguous forms per contract.

### 6.2 Multiple Unicode Representations

Two visually identical strings can have different code point sequences. If a producer registers a name in NFC while a consumer searches using an unnormalized string, users may encounter two visually identical accounts or name policies may mismatch stored data.

Countermeasures:

- Select the normalization form suited to the identifier type and document it in the contract.
- Apply the same rule during creation, update, storage, and lookup.
- Enforce uniqueness on the canonical value in the database with appropriate constraints to prevent race conditions.
- Do not apply that rule to passwords or opaque data unless specified by the protocol.
- Consider anti-confusable policies for homoglyphs at registration and display layers.

### 6.3 Duplicate JSON Keys

A payload with two fields sharing the same name—such as two `tenantId` values—can be handled differently across parsers. A gateway may validate one value while the application uses the other.

Countermeasure: use a parser capable of detecting duplicate keys and rejecting ambiguous payloads; validate schema after parsing; derive tenant from authenticated identity or trusted context rather than trusting a client-supplied field.

### 6.4 Archive Paths Escaping the Target Directory

Entry names inside an archive may contain absolute paths, cross-platform separators, or directory traversal segments. Simply joining the entry name onto the target directory can write extracted files outside the intended area.

Countermeasure: normalize using the host OS filesystem rules, resolve the destination, verify directory containment with path APIs, reject paths escaping the root, check symlinks, and enforce extraction resource limits. For regular file uploads, generate server-managed random storage names and store files outside the web root; retain the original filename only as controlled metadata.

## 7. Handling Untrusted Files and Content

Filename canonicalization is only part of upload security. Client-supplied filenames, extensions, and `Content-Type` values can all be spoofed. Consumers should:

- Limit request size, file count, decompressed size, and processing time.
- Generate server-managed storage names; never use client-supplied paths directly as write targets.
- Check extensions against an allowlist, verify MIME types and magic bytes with an appropriate library; do not rely on a single signal.
- Parse formats using up-to-date libraries, isolate complex file processing, and scan for malware when required by the risk model.
- Store files outside the web root or in non-executable areas; serve downloads via handlers enforcing access control and appropriate `Content-Disposition`.
- For archives, block path traversal, unsafe symlinks, archive bombs, and anomalous entry counts.
- Do not serve uploaded file content directly as active HTML or SVG within a trusted origin without proper isolation policies.

If files traverse multiple services, agree on checksums over raw bytes, validated metadata, and scan status. Never let one service inspect one version of a file while another service processes a swapped version. Use immutable content identifiers or content-addressed storage while enforcing access control independently.

## 8. Common Design Mistakes

- **Trusting internal producers:** skipping validation at the consumer because data "was already checked by another service." Producers can have bugs, be compromised, or emit older schema versions.
- **Validating before canonicalizing:** inspecting one representation while using another after decoding or parsing.
- **Double decoding:** each layer decodes on its own due to unclear ownership, creating differentials between WAF, gateway, and application.
- **Over-normalizing:** trimming, lowercasing, or Unicode-normalizing every field, altering passwords, signatures, tokens, or exact-meaning data.
- **Using regex instead of parsers:** parsing URLs, HTML, JSON, or paths with hand-written expressions that fail to capture full format grammars.
- **Using one encoder everywhere:** HTML escaping does not replace JavaScript string encoding, URL validation, JSON serialization, or shell argument handling.
- **Trusting Content-Type or extensions:** client-declared metadata does not prove actual file type.
- **Checking permissions on a different value than used:** canonicalizing after authorization or rebuilding resource paths under different rules.
- **Data leakage via errors and logs:** returning stack traces, logging secrets, or logging CR/LF input allowing log forging or disclosure.

## 9. Implementation and Testing Workflow

When designing a new producer–consumer pipeline or fixing an existing one, use the following workflow:

1. **Map the data path:** list producer, queue/API, proxy, gateway, parser, consumer, and final sink.
2. **Mark trust boundaries:** identify where data can be modified, where identity is authenticated, and where permissions are decided.
3. **Write a representation contract:** format, charset, parser, schema, canonicalization rules, limits, and malformed-data handling.
4. **Assign decode ownership:** each encoding layer is decoded once at a designated component; avoid duplicate processing.
5. **Canonicalize then validate:** inspect the exact value that business logic and authorization will use.
6. **Preserve integrity-sensitive data:** define whether raw bytes or a specific canonical representation is signed, hashed, or stored as evidence.
7. **Protect sinks:** use parameterized queries, process APIs, serializers, and context-aware output encoding.
8. **Verify errors and observability:** reject ambiguous input, limit resources, return safe errors, and emit structured logs with sensitive data masked.

Test suites should include both normal and adversarial cases:

- Single percent-encoding, double encoding, malformed escapes, and encoded delimiters.
- Unicode NFC/NFD, combining marks, homoglyphs, invalid UTF-8 bytes, and null characters.
- Forward/backslashes, absolute paths, single/double-dot segments, symlinks, and filenames with special characters.
- JSON with duplicate keys, wrong types, out-of-range numbers, oversized payloads, and excessive nesting.
- URLs with exotic schemes, deceptive hostnames, user-info, ports, redirects, and relative URLs.
- HTML containing markup, attributes, event handlers, dangerous URLs, and script-closing sequences when embedded.
- Inputs with CR/LF, fake tokens, personal data, or shell-like command strings.
- Data passing through multiple versions of producers, gateways, and consumers to uncover parser differentials.

Include compatibility tests feeding the same dataset through the parsers and canonicalizers of all involved components. For normalized fields, verify normalization stability per contract; for untransformed fields, verify raw bytes or values remain intact. Specifically, verify that authorization and the final operation use the exact same normalized resource identifier.

## 10. Review Checklist

- [ ] Producer and consumer agree on schema, version, charset, and parser.
- [ ] Decoding ownership of each layer is explicitly documented; no duplicate decoding.
- [ ] Malformed or ambiguous data is rejected under a consistent policy.
- [ ] Canonicalization is applied only to fields with clear business rules.
- [ ] Validation runs on the canonical value before that value is used.
- [ ] Authorization and resource operations use the exact same validated value.
- [ ] Signatures, hashes, tokens, and opaque data are not altered outside protocol rules.
- [ ] HTML, JavaScript, URLs, JSON, SQL, and shell are protected per context.
- [ ] Uploads and archives enforce path, file type, size, and content controls.
- [ ] API responses include only allowed fields; logs mask secrets and prevent log injection.
- [ ] Tests cover double encoding, Unicode, parser differentials, and malformed data.

Canonicalization is effective when it is a well-defined part of the data contract from producer to consumer. When every layer parses the same meaning, validates the same value, and protects the point of use, the system reduces injection, XSS, path traversal, and data leaks arising from representation differentials.
