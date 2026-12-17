# Client-Declared Content-Type Is Insufficiently Trustworthy

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **File and path input** chapter. It explains why the `Content-Type` header sent by clients does not prove a file's actual content type, how to build an independent format detection and verification workflow, and how to store/serve uploaded files safely. The focus is separating client-declared metadata from server-executed inspection results.

During upload, browsers or request tools may supply a filename, extension, and MIME type inside a multipart part. These values help with user experience and preliminary routing, yet senders can alter them. A file may contain content differing from its declared MIME type, be corrupted, embed multiple formats simultaneously, or exploit parsers. Consequently, the server must enforce a business-driven allowlist, inspect actual bytes, parse/decode with appropriate libraries, bound resources, and decide storage/serving behavior based on verification outcomes.

## 1. What Is Client-Declared `Content-Type`?

HTTP `Content-Type` describes the media type of a message body representation. For uploads using `multipart/form-data`, the request carries an overall `Content-Type` specifying the multipart boundary, while each part can have its own `Content-Type`. For example, a part holding a file might declare `image/png`, `application/pdf`, or `text/plain`.

An upload form may transmit metadata such as:

~~~http
Content-Disposition: form-data; name="upload"; filename="report.pdf"
Content-Type: application/pdf

[bytes of the file]
~~~

In this example, both `filename` and `Content-Type` reside inside a client-constructed request. Users can rename files, edit part headers, or craft requests manually. There is no guarantee the trailing bytes are actually PDF.

Distinguish these categories of information:

| Information | Source | Trust Level |
|---|---|---|
| Request `Content-Type` | HTTP client | Used only to determine how to read the request body at the protocol level; must still parse properly and bound body size. |
| Part `Content-Type` | Client-declared in multipart upload | Does not prove the file's content format. |
| File extension/name | Client-sent via `filename` or metadata | Does not prove format; can be spoofed or contain anomalous paths/Unicode. |
| Detected media type | Server analyzing bytes via format detector | A server-determined inspection signal, yet still does not replace parser validation. |
| Validated format | Server successfully parses/decodes per policy and limits | A stronger basis for deciding how to process, store, and serve the file. |

Do not conflate request `Content-Type` with file MIME type. A `multipart/form-data` request carrying a PDF file is not a request whose raw body is `application/pdf`. The server must use a multipart parser to extract parts and verify file contents separately.

## 2. Why Can MIME Types Be Spoofed?

The MIME type in an upload is client-declared metadata. Browsers may guess types from extensions or file sources; some browsers send an empty value or `application/octet-stream` when unrecognized. Other clients can supply any arbitrary value.

Common scenarios:

- The actual file is HTML but is sent named `photo.jpg` with `Content-Type: image/jpeg`.
- The actual file is an executable or script yet declared as `application/pdf`.
- A PDF file is sent with `text/plain`, causing the system to skip PDF checks.
- A file has a valid extension yet contains corrupted bytes or anomalous structure.
- A file embeds multiple formats or trailing data (polyglot) interpretable differently across parsers.
- Clients send `application/octet-stream` for valid files when unable to determine the MIME type.

Therefore, comparing the `Content-Type` string against an allowlist only validates client-sent metadata. If a server does only this:

~~~js
const allowed = new Set(["image/png", "image/jpeg", "application/pdf"]);

if (!allowed.has(upload.contentType)) {
  throw new Error("Unsupported file type");
}
~~~

senders can still declare a permitted MIME type for bytes belonging to a completely different format. This check may serve as a preliminary step to fail fast, never as final format verification.

## 3. Build an Allowlist Based on Business Needs

Before verifying files, pinpoint exactly which formats the product needs to accept and why. Do not broaden the list simply because a library supports reading additional formats.

A policy may specify:

- Accepted formats—for example, JPEG/PNG for avatars and PDF for documents.
- Maximum size per type.
- Image dimensions, PDF page counts, or spreadsheet sheet counts where applicable.
- Whether compressed files are accepted.
- Whether SVG, HTML, XML, macro-enabled Office formats, or active-content formats are permitted.
- Whether files are stored, previewed, converted, or offered for download.
- Malware scanning, CDR, or approval workflows before publishing files.

Prefer narrow allowlists. If a feature only needs raster images, accepting every `image/*` MIME type is usually unnecessary. SVG is an XML format capable of holding active content and links; unless explicitly required, do not treat it as equivalent to PNG/JPEG.

Example policy:

| Use Case | Permitted Formats | Required Checks |
|---|---|---|
| Avatar | JPEG, PNG, WebP if product supports | Signature hint, full decode, pixel/dimension limits, re-encode. |
| Uploaded documents | PDF | Format detection, parse with updated library, page/object limits, and scanning per policy. |
| Text imports | UTF-8 plain text | Byte/character limits, strict decoding, never render as HTML. |
| Data files | CSV matching a specific schema | Size/row/column limits, proper encoding parse, and formula-safe escaping on export. |
| Compressed files | Only when business requires | Limits on compressed/decompressed size, entry count, depth, paths, and extraction time. |

The `accept` attribute on HTML file inputs only assists the UI file picker. It is not a security boundary; users can bypass it by sending custom requests. The server must enforce policy on every request.

## 4. Check Multiple Signals Instead of Relying on One Value

A sound upload workflow combines multiple independent signals:

1. **Business allowlist:** Does the format serve the feature?
2. **Client metadata:** Do `Content-Type` and extension plausibly align preliminarily?
3. **File signature:** Do leading bytes match common signatures?
4. **Format parser:** Can a dedicated parser read the file as the expected format?
5. **Semantic validation:** Does content satisfy business rules?
6. **Security processing:** Is malware scanning, re-encoding, or CDR required?
7. **Resource policy:** Are size, count, depth, and time within limits?

Client metadata helps catch mismatches and improve error messages, yet final decisions must rely on actual content and server policy.

For example, if a part declares `image/png`, has extension `.png`, shows a PNG signature, and an image decoder fully decodes it into an image within valid dimensions, the signals agree more strongly. Even then, the server should re-encode the image into a new file if preserving original bytes is unnecessary.

If signals conflict, reject or route to isolated handling per business policy. Never automatically trust whichever single signal looks most permissive while ignoring the rest.

## 5. File Signatures (Magic Bytes) Help but Are Insufficient

Many formats carry signatures near the start of the file. A detector can inspect leading bytes to infer the file type. For example:

- PNG typically begins with a characteristic 8-byte signature.
- JPEG typically has markers starting with `FF D8 FF`.
- PDF typically starts with a `%PDF-` header.
- ZIP uses signatures like `PK` at the start of certain ZIP structures.

Signatures are a stronger signal than client-sent `Content-Type`, but not complete proof:

- A file can place a valid signature upfront followed by invalid or corrupted content.
- Certain formats allow data preceding headers or support multiple variants.
- A polyglot file can be interpreted as multiple formats depending on the parser.
- Inspecting only the first few bytes does not validate the entire structure.
- A structurally valid file can still exploit parser bugs or contain malicious content.

Use a maintained format-detection library rather than writing a fragile custom signature list. After detection, use a format-specific parser/decoder to verify structure and enforce bounds. If the parser supports strict mode or rejecting anomalous trailing data, configure it per business needs.

Never mark a file "safe" simply because its signature matches. Store signature output as detected type, separate from validated/scanned status.

## 6. Actually Parse or Decode per File Type

Verification depends on the format. A single generic check cannot validate every file.

### Raster Images

For JPEG, PNG, or WebP:

- Use an updated image decoder configured with dimension/pixel limits.
- Verify the file decodes completely, not just header identification.
- Bound total pixels, width, height, frame count, and decode time.
- Consider stripping unnecessary metadata or chunks.
- Re-encode into a server-selected output format to produce a new file with normalized structure.
- Never reuse the original filename or `Content-Type` as response headers after processing.

Re-encoding strips much extraneous metadata and structure, though it does not replace keeping libraries updated, bounding resources, and inspecting content.

### PDF

PDF is a complex format capable of containing JavaScript, actions, embedded files, forms, external references, and huge object graphs. Detecting `%PDF-` does not prove a document is safe.

If the business only needs previews, run the renderer inside an isolated environment without arbitrary network/file access and with page, pixel, RAM, CPU, and time limits. If downloads are needed, still scan per policy and serve as an attachment from an appropriate origin. Consider Content Disarm and Reconstruction (CDR) if document workflows require stripping active content.

### Text and CSV

For text/CSV:

- Decode using supported encodings; reject invalid byte sequences when the contract requires UTF-8.
- Bound bytes, rows, columns, and field lengths.
- Parse CSV with a standards-compliant parser rather than splitting on commas, since quoted fields can contain delimiters or newlines.
- Validate schemas and data types for each column.
- When exporting CSV for users to open in spreadsheets, mitigate formula injection for values starting with characters spreadsheets may evaluate as formulas.

Never render text/CSV directly as HTML. When displaying content, use text sinks; when exporting CSV, use serializers and policies suited to consumers.

### Office and Macro-Enabled Formats

Office files may be ZIP packages containing XML and other components. A `.docx` extension or declared MIME type does not prove valid package structure. Macro-enabled formats can carry active content. Specify permitted product file types, inspect packages using appropriate parsers, bound entry counts/sizes, and consider CDR or stripping macros when unnecessary.

## 7. Extensions and Content-Type Must Be Cross-Checked Under Control

Extensions are useful for UX and naming, not content verification. Normalize extensions under explicit rules:

- Extract the basename from the parsed filename, discarding client-supplied paths.
- Normalize case per policy.
- Reject control characters, separators, and empty names.
- Apply Unicode normalization if names are used for display or comparison.
- Check the final extension against the allowlist; never trust extensions before the final dot.
- Cross-check the extension against the detected/validated format using a server mapping.

Never rely on the extension alone to pick a parser. If a filename is `photo.jpg.exe`, do not pick `.jpg` from the middle as the format. If a file carries `.jpg` while the parser identifies PDF, policy should reject it or ask the user to re-upload in the proper format—never silently serve it using the client-declared MIME type.

Rename stored files to server-generated random IDs and keep sanitized original names separately for display. Never use raw filenames as filesystem paths, object storage keys, or `Content-Disposition` headers.

## 8. Part-Level vs. Overall Request Content-Type

Multipart uploads involve two `Content-Type` layers requiring separate handling:

- Request-level `Content-Type` indicates a `multipart/form-data` body and supplies the boundary.
- Part-level `Content-Type` is sent by the client to describe each individual part.

Servers must use a standard multipart parser to split parts. Never parse multipart bodies via regex or string splitting; boundaries, quoting, encoding, and binary data can break hand-rolled parsers.

Some middleware auto-populates a `mimetype` field directly from part headers. That field name does not imply the library inspected bytes. Read middleware documentation to know which values are client-supplied and which steps perform actual detection.

If a request lacks a valid `Content-Type` or has a malformed boundary, reject it at the protocol layer. Never guess arbitrarily and pass bytes to file parsers. If clients send `application/octet-stream`, you can still handle it if the use case supports binary uploads and the server verifies the format independently.

## 9. Safe Upload Workflow Example

The pseudocode below illustrates the order of checks. `detectFormat`, `decodeImage`, and `scanFile` represent appropriate libraries/services chosen by the application; they are not built-in standard APIs across all runtimes.

~~~js
async function handleUpload(part) {
  const maxBytes = 5 * 1024 * 1024;

  // 1. Bound stream before accumulating entire file.
  const bytes = await readBounded(part.stream, maxBytes);

  // 2. Client metadata is only a preliminary signal.
  const declaredType = normalizeMediaType(part.contentType);
  const originalName = sanitizeDisplayFilename(part.filename);

  // 3. Server detects content from bytes.
  const detected = detectFormat(bytes);

  if (!UPLOAD_POLICY.has(detected.format)) {
    throw new Error("UNSUPPORTED_FILE_FORMAT");
  }

  // 4. Cross-check metadata and format per policy.
  if (!isConsistent(declaredType, originalName, detected.format)) {
    throw new Error("FILE_TYPE_MISMATCH");
  }

  // 5. Parser/decoder validates structure and resource limits.
  const validated = await parseAndValidate(
    detected.format,
    bytes,
    FILE_LIMITS[detected.format]
  );

  // 6. Additional security processing if needed.
  await scanFile(validated.bytes);

  // 7. Create server-generated storage name, store in quarantine.
  const storageKey = createRandomStorageKey();
  await quarantineStore.put(storageKey, validated.safeBytes);

  return {
    storageKey,
    displayName: originalName,
    mediaType: validated.serverMediaType,
    status: "PENDING_REVIEW"
  };
}
~~~

In production systems, not every file must go through the exact same pipeline. For example, avatars can be decoded and re-encoded; PDFs can be scanned and rendered inside isolated workers; CSVs can be schema-parsed. Crucially, clients never dictate the parser or response MIME type via metadata alone.

If `isConsistent` returns false, never simply rewrite client metadata to force the file through. Policy must clearly dictate whether mismatches are rejected, quarantined, or require re-upload. For formats where clients cannot reliably declare MIME types, the server may ignore the declared MIME type and rely on its own pipeline, provided that decision is designed deliberately upfront.

## 10. Resource Limits and Special Files

Small files do not guarantee low processing costs. Some formats can compress, nest, or spawn huge object graphs during parsing.

Limits should include:

| Limit | Control Example |
|---|---|
| Upload bytes | Count actual bytes received from the stream; never trust `Content-Length` alone. |
| Decompressed bytes | Count output during extraction rather than extracting completely before checking. |
| Image pixels | Bound width, height, total pixels, frames, and decode duration. |
| PDF complexity | Bound pages, object counts, embedded files, render time, and memory. |
| Archive entries | Bound entry counts, total expanded size, nesting depth, and compression ratio. |
| Text/CSV | Bound rows, columns, field lengths, and total character count. |
| Parser time | Enforce real timeouts capable of killing workers; bound CPU/RAM. |
| Concurrent jobs | Bound simultaneous files parsed, scanned, or previewed. |

For ZIP or other archives, validate entry paths to prevent path traversal during extraction; reject absolute paths, `..`, anomalous separators, and colliding names causing overwrites. Never trust compressed size as decompressed size. If a feature does not need archives, do not accept them.

File parsers should run in workers or containers with minimal privileges. Deny parsers access to secrets, source code, metadata services, or broad application filesystems. Disable network egress unless needed; bound temporary directories and clean up once jobs complete.

## 11. Polyglot Files and Active Content

A polyglot file is crafted to parse validly under more than one format or parser. For instance, a file can contain a valid image structure alongside trailing data of another format. Checking only leading file signatures may miss embedded secondary content.

Mitigations:

- Accept only formats genuinely needed by the business.
- Use complete parsers/decoders with strict mode where available.
- Reject trailing data or anomalous structures if the format and use case do not need them.
- Re-encode or apply CDR to generate fresh outputs where appropriate.
- Never serve arbitrary uploaded files inline from sensitive application origins.
- Quarantine files until scanning and validation finish.

Formats supporting active content such as HTML, SVG, XML, PDF, or Office require dedicated policies. Never assume a MIME type starting with `text/*` or `application/*` determines risk level. Evaluate parsers, browser behaviors, and how files are served.

## 12. Storing Uploaded Files

After verification, store files under server-generated identifiers. Avoid using raw filenames as paths. Persist separate metadata containing:

- Random storage key.
- Owning user/tenant and access permissions.
- Sanitized original filename for display only.
- Client-declared `Content-Type`, if kept for audit, explicitly marked as client-supplied.
- Server-determined detected format and validated media type.
- Byte size, checksum, and upload timestamp.
- Scan/processing/review status.
- Version of parser, policy, or pipeline used.

Store files outside the web root or in private object storage. Prevent web servers from automatically executing uploaded files. Enforce access controls on downloads; guessing a storage key must never substitute for authorization. In multi-tenant systems, enforce tenant ownership server-side on every read.

If files await scanning, keep them in quarantine and block downloads or previews by other users until status transitions to approved. Processing jobs must be idempotent and clean up on failure.

## 13. Serving Files and Response `Content-Type`

After upload, the server may return files to browsers. Response `Content-Type` must come from the server-verified format or transformed output, never copied verbatim from the client's part `Content-Type`.

Principles:

- Select response `Content-Type` from a server-controlled mapping of validated formats.
- Send `X-Content-Type-Options: nosniff` so browsers do not sniff MIME types where the header applies.
- Use `Content-Disposition: attachment` for files not meant for inline rendering or higher-risk types.
- Build filenames for `Content-Disposition` using APIs/header builders supporting proper encoding; never concatenate raw filenames into headers.
- Never serve arbitrary HTML/SVG or active content inline from origins holding login sessions.
- Consider serving files from a separate origin that does not share cookies with the main application.
- Enforce authorization, rate limits, and auditing on download endpoints.

`nosniff` is a browser-side protection upon receiving responses; it does not validate uploaded files or replace accurate `Content-Type` values. Likewise, `Content-Disposition: attachment` does not make malicious files safe; it only instructs browsers to download rather than render inline in applicable scenarios.

If previews are a product requirement, generate converted previews in safer formats inside isolated workers. Never serve raw HTML or SVG simply because browsers can render them.

## 14. Malware Scanning and Content Disarm and Reconstruction

MIME detection and parser validation do not catch every malware payload. For documents or files from external sources, products may require antivirus/malware scanning or CDR.

Workflows must specify:

- Which file types require scanning.
- Whether scanning occurs before or after extraction/conversion.
- Whether scanners access files inside quarantine under resource limits.
- Whether scan results capture scanner/signature database versions and timestamps.
- Whether files are held or accepted when scanners time out or are unavailable.
- Which business data CDR preserves and which active content it strips.
- Whether post-CDR files undergo re-parsing/re-validation.
- Who is authorized to release files from quarantine and whether releases are audited.

Never treat scan results as an absolute guarantee. Scanners can miss novel variants, parsers can harbor bugs, or files can exploit client applications post-scan. Minimizing processing surfaces, updating dependencies, and isolating workers remain essential.

## 15. Logging and Error Responses

Upload logs should record enough context for investigation without persisting sensitive content or raw payloads.

Log:

- Request ID, user/tenant ID per identifier-minimization rules.
- Actual received byte size.
- Declared MIME type explicitly tagged as client input.
- Detected/validated format.
- Parser, scanner, and policy outcomes.
- Rejection reason codes such as `FILE_TYPE_MISMATCH`, `UNSUPPORTED_FORMAT`, `FILE_TOO_LARGE`, or `PARSER_TIMEOUT`.
- Relevant library/policy versions.

Never log entire files, raw binaries, document contents, cookies, or secrets. Original filenames can also hold personal info or characters causing log injection; encode/redact before logging.

External responses should return stable errors such as "Unsupported file format" or "File exceeds limit." Never disclose internal paths, parser names, stack traces, or scanner details. Avoid overly distinct responses across sensitive branches if that creates an exploitable oracle.

## 16. Testing Content-Type Spoofing

Tests must submit real requests through the multipart parser and upload pipeline rather than calling a MIME validation helper in unit tests alone.

| Test Case | Input | Expected Result |
|---|---|---|
| Valid metadata | Valid PNG, MIME `image/png`, extension `.png` | Parsed/decoded within limits; processed per policy. |
| Spoofed MIME | HTML or other content declaring `image/png` | Rejected or quarantined per policy; never treated as an image. |
| Spoofed extension | PDF bytes with filename `.jpg` | Mismatch detected; never served as JPEG. |
| Missing MIME | `application/octet-stream` or absent part `Content-Type` | Accepted only if server pipeline verifies format and policy permits. |
| Spoofed signature | Leading bytes mimic signature yet structure is invalid | Rejected by parser/decoder. |
| Corrupted file | Plausible header yet truncated content | Parse/decode fails safely. |
| Polyglot/trailing data | File with extra structure disallowed by policy | Strict validation fails, re-encoded, or rejected. |
| Oversized | Body/file exceeds byte limit | Stream reading halts and rejects before consuming more resources. |
| Decompression bomb | Small compressed archive with huge expanded size | Extraction halts when exceeding quota. |
| Parser stress | Extreme image dimensions or PDF complexity | Worker times out/hits quota; service does not exhaust. |
| Anomalous filename | Unicode, separators, CR/LF, path segments | Raw name never used as path or header. |
| Download response | Verified file | `Content-Type` from server mapping, `nosniff`, and disposition per policy. |

Add tests for multiple parts, duplicate part names, requests missing boundaries, interrupted uploads, concurrent uploads, scanner timeouts, and quarantine cleanup. Verify unapproved files remain inaccessible and other users/tenants cannot download unauthorized files.

## 17. Common Mistakes

- **Trusting multipart part `Content-Type`:** This is client-declared metadata, not byte analysis.
- **Trusting HTML file input `accept`:** That attribute only assists UI file selection.
- **Checking extensions alone:** Filenames can be spoofed and do not reflect contents.
- **Checking magic bytes alone:** Signatures do not verify full structure or safety.
- **Comparing MIME types against an allowlist alone:** Attackers can send valid MIME headers for invalid bytes.
- **Using one parser for all file types:** Each format needs its own parser/decoder and policy.
- **Parsing files inside the main process:** Parsers can exhaust CPU/RAM or introduce memory/security bugs.
- **Checking size only after decompression:** Data may already have exhausted memory or disk.
- **Using filenames as storage paths:** Risks traversal, overwrites, and collisions.
- **Copying client `Content-Type` into responses:** Browsers can interpret files under the wrong type.
- **Serving uploads inline from sensitive origins:** Active content can compromise application sessions.
- **Treating antivirus as a guarantee:** Scanners do not replace parser limits, isolation, and dependency updates.

## 18. Implementation Checklist

- [ ] Clearly distinguish request-level `Content-Type` and part-level `Content-Type`; parse multipart using standard libraries.
- [ ] Never use client `Content-Type` or filenames as proof of format.
- [ ] Maintain a business-driven format allowlist with explicit decisions on SVG, HTML, XML, PDF, Office, and archives.
- [ ] Use signature detection as a signal; follow up with dedicated parsers/decoders.
- [ ] Cross-check extensions against detected/validated formats per policy.
- [ ] Bound actual received bytes, expanded sizes, dimensions, pages, entries, depth, and time.
- [ ] Run parsers inside least-privilege, quota-bound workers/containers.
- [ ] Re-encode images or apply CDR to documents where use cases require.
- [ ] Keep unscanned/unapproved files in quarantine.
- [ ] Generate storage keys server-side; store files outside the web root or in private object storage.
- [ ] Separate client-declared type from server-detected/validated type in metadata.
- [ ] Select response `Content-Type` from server mappings; never copy client headers.
- [ ] Enforce download authorization, `X-Content-Type-Options: nosniff`, and appropriate `Content-Disposition`.
- [ ] Never serve active content inline from sensitive application origins.
- [ ] Redact filenames/payloads in logs and tag declared MIME explicitly as client-supplied.
- [ ] Maintain integration tests for MIME spoofing, mismatches, malformed files, resource limits, quarantine, and download responses.

## 19. Conclusion

`Content-Type` and filenames in uploads are client-declared metadata that never prove actual bytes match a format. Establish a business-driven allowlist, read bounded streams, use signature detection as an initial signal, and fully parse/decode using dedicated libraries while checking contents against policy. Enforce resource limits, isolate parsers, scan or re-encode where needed, store files under server-generated keys, and serve only with server-verified `Content-Type` headers. Securing uploads and securing download responses are separate steps; both must be enforced on the server.
