# File downloads must use an appropriate Content-Disposition

When returning a file over HTTP, the server must decide whether the browser should display the content directly inside the page or handle the response as a file download. The `Content-Disposition` header conveys this instruction and can provide a suggested filename for saving. Misconfiguration can cause content intended for download to be rendered by the browser, increasing risk when the file contains HTML, SVG, or other active content; unsafe filenames can also cause header errors, misleading displays, or dangerous client-side paths.

For user-uploaded files or untrusted content, the default choice is usually `Content-Disposition: attachment`, accompanied by a server-generated or strictly validated filename. Only use `inline` when the product genuinely needs the browser to display that content type and controls are in place for MIME type, serving origin, access permissions, and content inspection. The `filename` value is a hint to the browser, not a file storage path and not proof that the file is safe.

Do not place raw filenames, paths, CR/LF, or client-declared metadata directly into response headers. Store files under server-generated storage keys, verify access rights by file ID, retrieve validated metadata from the data store, and use the framework's API/header builder to serialize valid syntax. For Unicode names, provide an ASCII fallback in `filename` and a UTF-8 encoded name in `filename*` per supported standards.

## Learning outcomes

After this lesson, you will be able to:

- Explain the role of `Content-Disposition` in file download responses.
- Choose `attachment` or `inline` based on content type and threat model.
- Construct safe `filename` and `filename*` values, including Unicode names.
- Prevent CR/LF injection, path traversal, and filename spoofing.
- Separate display names from storage paths and file identifiers.
- Combine `Content-Type`, `X-Content-Type-Options: nosniff`, and content-serving policies.
- Protect download endpoints with authorization, cache policies, and resource limits.
- Test browser, proxy, range request, and filename behavior across supported platforms.

## 1. What does Content-Disposition do?

`Content-Disposition` is a response header describing how the user agent should handle the content. For file download responses, two common disposition types are:

| Value | Meaning | Use cases |
|---|---|---|
| `attachment` | Suggests the browser download/save the content as a file | Exported documents, uploaded files, archives, data to be saved locally |
| `inline` | Allows the browser to process/render the content within the display context if supported | Content approved for direct viewing, such as images or PDFs with appropriate policies |

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report-2026.pdf"
X-Content-Type-Options: nosniff
~~~

With `attachment`, browsers typically show a save dialog or follow configured download behavior. A browser may still display the file in download UI, open it with an external application, or apply user preferences. The header is guidance to the user agent and does not guarantee identical UI across all browsers and settings.

Inline example:

~~~http
Content-Type: image/png
Content-Disposition: inline
X-Content-Type-Options: nosniff
~~~

Only use `inline` when the content type and source have been evaluated. In particular, HTML, SVG, XML, and several other formats can contain scripts, links, or active content. Do not allow untrusted files to render on the same origin as a sensitive application just for convenient previews.

### Content-Disposition is not an access control

This header does not authenticate users, verify file read permissions, or stop clients from calling the URL directly. Download endpoints must still:

- Authenticate the actor.
- Check whether the actor has permission to read the specific file.
- Verify tenant/owner and file state.
- Enforce policies for quarantined, deleted, or revoked files.
- Never let a guessable file ID act as an authorization mechanism.

## 2. Choosing attachment or inline

The decision depends on the content type, file source, executability of the content, and product requirements.

### Use attachment as the default for untrusted files

Cases that should generally use `attachment`:

- User-uploaded files being downloaded back.
- HTML, SVG, XML, or content that can contain scripts/active content.
- Archives, office documents, configuration files, or files not safely rendered by browsers.
- Export files containing personal data or business data.
- Files with uncertain MIME types or mismatched extensions.
- Content generated from unverified templates or external data.

Example:

~~~http
Content-Disposition: attachment; filename="user-upload.bin"
~~~

The filename here is a fixed example. In a real system, select the extension and suggested name from verified metadata rather than using a raw filename submitted in the request.

### Use inline only with a content allowlist

If a feature requires preview, define a MIME type allowlist and serving approach for each type. For instance, raster images decoded and re-encoded by a trusted pipeline may be displayed inline. PDFs may require inline preview if the product needs it and browser support has been tested.

Do not infer safety from `.png`, `.pdf`, or `.txt` extensions alone. A sender can rename a file or declare an arbitrary `Content-Type`. Classify based on actual content via an appropriate verification pipeline and, when possible, convert into a controlled format.

For untrusted HTML/SVG, prefer `attachment` or serving from a separate origin without access to the main application's cookies. If preview is required, use sandboxing and appropriate isolation policies; do not rely solely on `Content-Disposition: inline` or a generic CSP.

### Do not use inline to "save a download step"

Inline can open a file inside the browser and cause content to run within a privileged origin. If the file comes from a user, it may contain scripts, phishing links, forms, or parser-exploiting payloads. Weigh the preview experience against origin, cookie, CORS, CSP, and download risks. Safe previews can be produced by rendering files in an isolated service and returning raster images instead of serving the original content.

## 3. filename and filename*

The header can include a filename parameter:

~~~http
Content-Disposition: attachment; filename="annual-report.pdf"
~~~

`filename` is the broadly compatible parameter, typically using an ASCII fallback value. Unicode names should be transmitted via `filename*` using extended parameter encoding per RFC 8187:

~~~http
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
~~~

In this example, browsers supporting `filename*` can select the UTF-8 name; `filename` provides a fallback for older user agents. Parameter ordering and how parsers pick names must follow standards and real testing. Do not concatenate raw Unicode into the header as an arbitrary string.

### Generating an ASCII fallback

The fallback should be readable, stable, and free of control characters:

- Transliterate or replace non-ASCII characters per product rules.
- Preserve the server-approved extension.
- Replace invalid characters with underscores or hyphens.
- Enforce a length limit.
- Avoid empty names, `.`, `..`, or names consisting solely of dots/whitespace.
- Ensure the fallback does not drop the safe extension chosen by the server.

Do not use the fallback as a file validation mechanism. It is strictly a suggested display name.

### Encoding filename* per RFC 8187

`filename*` uses extended parameter syntax, such as `UTF-8''...`. The portion after the second single quote is percent-encoded UTF-8 following the standard's `attr-char` rules. Use a library or framework supporting RFC 8187 instead of writing a generic custom encoder; `encodeURIComponent` does not automatically guarantee all header parameter serialization details are accurate.

Do not double-encode filenames. Encode once from a Unicode string normalized according to policy, then let the header builder construct the value. Do not decode header values multiple times downstream.

## 4. A display filename is not a storage path

Separate three concepts:

1. **File ID:** an opaque server-generated identifier used to look up records and check permissions.
2. **Storage key/path:** an internal server-generated location not derived from client filenames.
3. **Download filename:** a validated and serialized hint for the browser.

Do not use client-submitted filenames as paths on a filesystem or object storage. Do not concatenate them into download directories, shell commands, or URLs without dedicated design.

Model example:

~~~json
{
  "fileId": "file_8f31c2",
  "storageKey": "objects/2026/12/7a/7a0d9c...",
  "displayName": "Báo cáo tháng 12.pdf",
  "mediaType": "application/pdf",
  "scanStatus": "clean"
}
~~~

This is illustrative internal metadata. The client receives only the file ID and needed display name; `storageKey` does not need to be exposed externally. The download handler looks up the file ID, verifies the actor, checks `scanStatus`, and reads the object from the stored `storageKey`.

### Do not trust path segments in filenames

Strings with dot segments (`..`) along with slashes, backslashes, drive prefixes, or UNC paths must never control file storage locations. Even though browsers typically strip path components when saving, do not rely on the browser to protect the server. Extract basenames using platform-independent rules, reject control characters, and never use the result as a storage path.

## 5. Preventing header injection and filename spoofing

A filename arriving from a client is untrusted input. If a raw value is placed into a header, CR/LF characters can cause response header injection in layers that do not validate properly. Modern frameworks typically reject header values containing newlines, but you should not rely solely on that behavior.

Controls:

- Reject CR, LF, NUL, and other control characters per policy.
- Reject or replace path separators and path components.
- Enforce byte/character length limits and total header limits.
- Prevent filenames from containing unescaped quotes or backslashes that break syntax; use a standard serializer for escaping.
- Never accept raw header values from clients.
- Build headers via framework APIs, not manual string concatenation.
- Return clear validation errors when names are invalid; do not silently substitute values that could be misinterpreted.

Pseudocode example:

~~~javascript
function validateDisplayName(value) {
  if (typeof value !== "string" || value.length === 0) {
    throw new Error("Invalid filename");
  }

  if (/[\u0000-\u001F\u007F]/u.test(value)) {
    throw new Error("Control character in filename");
  }

  if (/[\/\\]/u.test(value)) {
    throw new Error("Path separator in filename");
  }

  if (value === "." || value === ".." || value.length > 180) {
    throw new Error("Invalid filename");
  }

  return value.normalize("NFC");
}
~~~

This example is only a display-name validation step; bidi controls, reserved names, and filesystem/browser rules must also be handled if the product stores names anywhere. For download headers, use a library that serializes `Content-Disposition`; do not manually assemble strings from this output.

### Unicode and display-control characters

Valid Unicode names can include lookalike characters, combining characters, or bidi controls that reverse text direction. Depending on the product, reject or strip unnecessary format/control characters, especially bidi overrides/isolates if they cause UI confusion. Do not arbitrarily strip Unicode in ways that make two different files collapse to the same name. Store display names per policy, generate safe fallback names, and display the file ID or file type alongside when disambiguation is needed.

## 6. Extension and Content-Type must be decided by the server

Do not trust the extension or `Content-Type` declared during client upload. A sender can name HTML content `invoice.pdf` or declare `image/png` for a different file.

The ingestion pipeline should:

1. Limit upload size and file count.
2. Inspect the declared media type as a secondary signal, never as truth.
3. Inspect magic bytes/containers and decode using an appropriate library.
4. Validate format, structure, and parser limits.
5. Scan for malware or apply processing pipelines per product requirements.
6. When applicable, re-encode into a safe format.
7. Store the server-determined media type and extension metadata.
8. Allow downloads only when scan/processing status satisfies policy.

When constructing the response, pull `Content-Type` from server-verified metadata or an allowlist mapping. Do not echo the request `Content-Type` or raw extension.

### Content-Type and nosniff

Example:

~~~http
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
~~~

`X-Content-Type-Options: nosniff` instructs the browser not to guess MIME types in certain resource-loading contexts. It is an extra layer; it does not replace setting an accurate `Content-Type`, choosing the right disposition, or isolating untrusted content.

If the file type cannot be determined, consider `application/octet-stream` with `attachment`. Do not assign an active MIME type like `text/html` just because the filename ends in `.html`.

## 7. Serving untrusted content from a separate origin

If the product permits previewing user-uploaded files, consider serving them from a separate origin that does not share cookies with the main application. The separate origin should:

- Have no session cookies from the main application.
- Have no automatic credentials or access to internal APIs.
- Not broaden CORS arbitrarily.
- Have appropriate CSP and sandboxing if rendering occurs.
- Avoid using a host controllable by another tenant if cookie/domain policies span across it.
- Verify file access permissions on every request.

A separate subdomain that still receives `Domain=.example.com` cookies may not isolate as intended. Use a distinct domain/site when the threat model calls for stronger isolation, and do not issue shared cookies.

### Inline previews require sandboxing

If previewing HTML/SVG or formats capable of executing scripts, do not render directly inside the application's DOM. Use a sandboxed iframe with a restrictive policy, an isolated origin, and appropriate CSP. Do not enable `allow-same-origin` or `allow-scripts` if not needed; evaluate the combination of sandbox flags and tokens. If isolation cannot be guaranteed, return `attachment`.

## 8. Download endpoints must enforce authorization

An endpoint like `/files/{id}/download` must not let anyone who knows the ID download the file. Random IDs reduce guessability but do not replace authorization.

Flow:

1. Parse the file ID against the schema.
2. Fetch metadata from storage/database by ID.
3. Authenticate the actor.
4. Check whether the actor is authorized to read the file within the tenant/resource context.
5. Verify file status: clean, not deleted, not quarantined, not expired.
6. Select `Content-Type` and disposition per policy.
7. Construct the validated display filename.
8. Stream the file from storage using the internal key.
9. Log a minimal audit event without logging URL tokens or file contents.

Do not accept storage path, bucket, tenant ID, filename, or MIME type as free-form parameters to read a file. Those values must come from controlled metadata after authorization succeeds.

### Signed URLs

If signed URLs are used, tokens must have limited scope, short expiration, specific permissions, and revocation capability by design. Do not log full URLs because the query string may contain signatures. Do not let callers freely choose filenames or response dispositions if that alters policy; the server may offer response overrides only by allowlisting values and tying them to file permissions.

## 9. Caching, privacy, and sensitive downloads

Downloaded files can contain personal data or business secrets. Choose a cache policy based on the content and use case:

~~~http
Cache-Control: private, no-store
Content-Disposition: attachment; filename="statement.pdf"
~~~

For sensitive data, `no-store` instructs browsers and shared caches not to store the response under HTTP rules. Verify that proxies/CDNs obey the policy and do not cache regardless of headers. Never allow a shared cache to serve user A's cookie-authorized file to user B.

If a file is public and cacheable, use explicit URL/content versioning, appropriate cache keys, and session-independent metadata. Do not apply a single cache policy to every file.

### Do not put secrets in URLs

Avoid placing access tokens or session secrets in download URL query strings. URLs can appear in access logs, browser history, `Referer`, and analytics. If temporary download links are required, use signed URLs with expiry and scope, log redaction, referrer policies, and appropriate revocation procedures.

## 10. Range requests, streaming, and HEAD

Large files commonly support `Range` so browsers can download in chunks or resume downloads. When supporting ranges:

- Validate `Range` syntax and limit the number of ranges per implementation.
- Return `206 Partial Content` and an accurate `Content-Range`.
- Keep `Content-Type` and `Content-Disposition` consistent across partial responses.
- Ensure authorization is checked before streaming any range.
- Do not allow ranges to exceed file size or incur abnormal processing cost.
- Support `HEAD` per policy, returning matching metadata without streaming the body.
- Close streams and release resources when the client disconnects.

Do not let range/stream handlers bypass authorization or quarantine status. If using a CDN, verify that `206` responses and disposition headers are neither stripped nor altered.

### Filenames should not change across chunks

A download resumed via range requests should have consistent metadata. If the filename or `Content-Type` changes between responses due to state or query parameters, browsers can exhibit unpredictable behavior. Use stored server metadata and the same policy across full responses, partial responses, and `HEAD`.

## 11. Frameworks and header builders

Do not manually concatenate headers:

~~~javascript
// Unsafe: raw filename can break syntax or contain CR/LF
response.setHeader(
  "Content-Disposition",
  "attachment; filename=\"" + uploadedFilename + "\""
);
~~~

Use a framework API or an up-to-date dedicated library that supports quoting and RFC 8187:

~~~javascript
const safeName = buildSafeDownloadName(fileMetadata);
const disposition = contentDisposition(safeName, {
  type: "attachment",
  fallback: buildAsciiFallback(safeName)
});

response.setHeader("Content-Disposition", disposition);
~~~

These function names illustrate a header builder library; check the actual API, version, and behavior of your chosen package. Ensure the library handles Unicode filenames, quotes, backslashes, control characters, and fallbacks. Even when using a library, still validate business policy and never pass raw storage paths.

### Check headers before sending

Headers must be set before the body stream begins. In streaming frameworks, set status and all headers before piping. If an error occurs after headers are sent, do not try to change disposition or return a new JSON response on the same connection; close the stream and log a safe error code.

## 12. Testing browser and platform behavior

Browsers can differ in how they select filenames, handle `filename*`, process Unicode characters, treat reserved characters, handle extensions, and show download prompts. Operating systems also have their own filename rules. Test across the browsers and OSes your product supports.

### Filename matrix

| Input/display name | Expected result |
|---|---|
| Normal ASCII | Correct fallback and suggested name |
| Vietnamese Unicode | `filename*` UTF-8 displays properly in supporting browsers |
| Quotes/backslashes | Header serialized safely without breaking syntax |
| CR/LF/NUL | Rejected before header construction |
| `../` or `..\` | Does not affect storage path; display name rejected/normalized per policy |
| Very long name | Truncated/bounded; safe extension preserved |
| Dots/whitespace only | Rejected or replaced with a server-generated name |
| Bidi/control format | Handled per policy, does not produce misleading names |
| Two files with same display name | File ID and authorization distinguish them; storage is not overwritten |

### Response matrix

- `attachment` and `inline` per MIME allowlist.
- Accurate `Content-Type` and `nosniff`.
- Clean, pending-scan, quarantined, and deleted files.
- Authorized users and unauthorized users.
- Cache hits/misses through proxy/CDN.
- Full GET, HEAD, and Range/206.
- 4xx/5xx responses do not leak storage paths or signed URLs.
- Downloads on supported browsers and OSes.
- Unicode filenames with `filename` and `filename*` fallback.
- Untrusted HTML/SVG files are not rendered on a sensitive origin.

### Testing header injection

Use test fixtures containing CR, LF, NUL, quotes, backslashes, delimiters, and very long strings. Verify:

- The framework rejects them or the serializer encodes them properly.
- No new header is injected.
- No response splitting occurs.
- The final response has only a single valid `Content-Disposition`.
- Logs do not record raw filenames containing control characters.

Do not send injection tests into production. Use test environments and dummy files.

## 13. Common mistakes and fixes

| Mistake | Why it is dangerous | Remediation |
|---|---|---|
| Omitting `Content-Disposition` for uploaded files | Browsers may process content in unintended MIME/contexts | Default to `attachment` for untrusted content |
| Using `inline` for all files | HTML/SVG or active content may execute in the browser | Use `inline` only with a MIME allowlist and isolation |
| Concatenating raw filenames into headers | Can cause CR/LF injection or malformed headers | Validate and use a standard header builder |
| Using filename as filesystem path | Path traversal and reading/writing wrong locations | Use server-generated storage keys |
| Checking only file extensions | Extensions can be spoofed | Inspect content, scan, and apply server-side MIME mapping |
| Trusting upload `Content-Type` | Clients can declare false MIME types | Determine type in the server pipeline |
| Setting only `filename`, omitting `filename*` | Unicode names may render incorrectly | Provide ASCII fallback + RFC 8187 UTF-8 parameter |
| Rolling your own encoding with `encodeURIComponent` | May violate extended parameter grammar | Use a tested RFC 8187 library |
| Letting callers pick disposition freely | Could switch `attachment` to `inline` | Server dictates policy |
| Not checking permission by file ID | IDOR or downloading another tenant's files | Enforce actor/resource authorization |
| Caching personal files in a shared cache | Data leaks across users | Use `private`/`no-store` and test CDN |
| Range handler bypassing authorization | Can read parts of files without permission | Check authorization before every stream/range |
| Logging full signed URLs | Leaks signatures and temporary download access | Redact queries; log route/file references |
| Allowing untrusted file previews on the same origin | Content can access same-origin cookies/APIs | Use `attachment` or a separate origin and sandbox |

## 14. Design and code review checklist

- [ ] Every download response has a `Content-Disposition` following an explicit policy.
- [ ] `attachment` is the default for untrusted files; `inline` is used only when there is a use case and MIME allowlist.
- [ ] `filename` is a validated display name, not a path or storage key.
- [ ] `filename*` uses UTF-8 extended parameters per RFC 8187; `filename` provides an ASCII fallback.
- [ ] Framework/header builder serializes quotes, backslashes, Unicode, and parameters properly.
- [ ] CR, LF, NUL, and control characters are rejected before constructing headers.
- [ ] Path separators, dot segments, reserved names, and overly long filenames are handled per policy.
- [ ] Extension and `Content-Type` are determined by the server from verified files, never trusted from the client.
- [ ] `X-Content-Type-Options: nosniff` is set where appropriate.
- [ ] Untrusted HTML/SVG or active content is not rendered on a sensitive origin.
- [ ] Storage keys are server-generated; downloads use file IDs and actor/tenant authorization.
- [ ] Quarantined, pending-scan, deleted, or expired files cannot be downloaded.
- [ ] `Cache-Control` matches sensitivity; CDN/proxies do not cross-cache across users.
- [ ] Signed URLs have scope, expiry, and log redaction; tokens are not logged.
- [ ] `Range`, `HEAD`, and streaming preserve headers and enforce permission checks.
- [ ] Browser/OS testing covers Unicode filenames, fallbacks, `attachment`/`inline`, and file types.
- [ ] Tests cover header injection, response splitting, MIME mismatch, and authorization.

## Conclusion

Download responses must include a `Content-Disposition` suited to the content type and trust level of the file. Use `attachment` as the default for untrusted files; use `inline` only under an allowlist and isolation. A filename is server-controlled display metadata separated from storage paths; serialize `filename` and `filename*` with standards-compliant libraries, reject control characters, and never allow clients to select disposition arbitrarily. Combine MIME validation, `nosniff`, authorization, cache policies, and browser testing to prevent files from rendering in the wrong context or being downloaded by the wrong user.
