# Safe Content-Disposition for File Downloads

When an application returns a file over HTTP, the Content-Disposition header tells the browser whether the content should be displayed directly or offered for download, and can also provide a suggested filename to the user. This header commonly appears in report exports, invoice downloads, document downloads, attachments, and user-generated content downloads.

Filenames often come from metadata, original uploaded filenames, or business data. Inserting that name verbatim into the header can expose the application to header injection via CR/LF characters, paths containing separators, misleading display names, or parsing discrepancies between browsers and operating systems. A file with a misleading extension can also trick users into opening the wrong type of content.

This lesson falls within protecting HTTP responses under input and output data controls. The goal is to generate standards-compliant Content-Disposition headers, handle filenames safely, identify the correct content type, and test download behavior across supported browsers.

## Expected outcomes

After this lesson, developers will be able to:

- Distinguish between attachment and inline based on response purpose.
- Understand the roles of filename and filename* in Content-Disposition.
- Construct suggested filenames without inserting arbitrary data into headers.
- Prevent CR/LF injection, path disclosure, and misleading filenames.
- Handle Unicode filenames and compatible fallback names.
- Keep extensions aligned with the verified content type.
- Combine Content-Disposition with Content-Type, X-Content-Type-Options, and cache policies.
- Avoid treating attachment as a replacement for file content inspection.
- Test headers, browser behavior, proxies, and edge-case filenames.

## 1. What role does Content-Disposition serve?

Content-Disposition is an HTTP response header describing how content is presented. In file download flows, two common disposition types are:

| Value | Purpose | Expected behavior |
|---|---|---|
| attachment | Suggests the browser download the content | The browser typically opens a Save dialog or downloads the file |
| inline | Suggests displaying the content directly inside the browser if possible | The browser may render it based on Content-Type and its policies |

File download example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report-2026.pdf"
X-Content-Type-Options: nosniff
~~~

Example displaying a PDF in the browser:

~~~http
Content-Type: application/pdf
Content-Disposition: inline; filename="report-2026.pdf"
X-Content-Type-Options: nosniff
~~~

Disposition is a hint to the user agent, not an absolute guarantee. Users can configure browsers, open files after downloading, or use external applications. Certain browser-supported content types may render even when the application expects different behavior. Therefore, do not use Content-Disposition as the sole boundary protecting against dangerous content.

### 1.1 When to use attachment?

Use attachment for content the product wants users to download, for example:

- Business-generated PDF or CSV reports.
- User-authorized data exports.
- User-uploaded documents or attachments.
- Data packages or backups the user is permitted to receive.
- File formats meant to be opened by external applications.

Before sending, the server must still authenticate the user, authorize access to the exact resource, and determine the content type. Never let users guess or alter IDs in URLs to download another account's files.

### 1.2 When to use inline?

Use inline when the product intentionally wants the browser to display content, such as a PDF preview or image. Allow this only for inspected content types with an appropriate serving policy.

Be especially careful with HTML, SVG, XML, and formats capable of containing active content or external resource references. If untrusted content must be displayed, consider sanitizing, converting to a safe format, or serving from a separate origin without the main application's cookies/credentials.

Do not use inline merely because a file has a familiar-looking extension. User-supplied extensions do not verify actual content.

## 2. filename and filename*

Content-Disposition can carry a filename parameter to provide the file name. For names with non-ASCII characters, RFC 6266 describes using filename* as an extended parameter; RFC 8187 specifies how extended parameter values are encoded in HTTP headers.

A header can supply both an ASCII fallback name and a Unicode name:

~~~http
Content-Disposition: attachment; filename="report-2026.pdf"; filename*=UTF-8''B%C3%A1o%20c%C3%A1o%202026.pdf
~~~

In this example:

- filename is a fallback compatible with user agents that do not handle filename*.
- filename* explicitly specifies the UTF-8 charset and contains the name percent-encoded under extended parameter rules.
- User agents supporting filename* should prefer the extended name when both parameters appear, per RFC 6266.

Do not build headers through arbitrary string concatenation. Use HTTP APIs or libraries that understand Content-Disposition and properly support filename/filename*.

### 2.1 Why not use filename alone?

Quoted-string filename has representation and compatibility limitations for certain characters. Vietnamese, Chinese, Japanese, or other Unicode characters may be replaced, garbled, or handled differently across older clients.

filename* allows representing Unicode names via UTF-8 and percent-encoding. When supporting diverse browsers, use a library that emits both fallback filename and filename* together.

### 2.2 Do not percent-encode the entire header manually

filename* percent-encoding applies to the extended parameter value according to HTTP rules. Do not percent-encode the whole header or double-encode an already encoded string. Improper encoding can display literal percent sequences or break header syntax.

Do not call encodeURIComponent and assume the output is always a valid filename* value. Extended parameter rules define their own attr-char set and formatting. Use a well-tested standard library for Content-Disposition.

## 3. Filenames are untrusted data

Filenames can come from:

- Original filenames in multipart uploads.
- User input in forms.
- Names stored in a database.
- Metadata from integrated systems.
- Names generated from report contents or business data.
- Names extracted from an external service's URL or header.

Even when a name is stored in a database, it may still contain untrusted data. Never use the original name verbatim as a header value.

### 3.1 Separate display names from storage paths

The filename in Content-Disposition is only a suggested name for the client. It is not a filesystem path and must not be used to locate the file on the server.

Designs should separate:

- **Storage key:** an internal ID or random name used to locate content in storage.
- **Display filename:** a validated name for display or download suggestion.
- **Detected media type:** the content type determined by the upload pipeline or file inspection.
- **Approved extension:** the server-chosen extension matching the accepted media type.

Do not concatenate the display filename into server paths. Never let a request-supplied filename determine a directory or object key in storage.

### 3.2 Strip path components

Filenames may contain paths such as:

~~~text
../../private/report.pdf
C:\Users\Public\report.pdf
folder/subfolder/report.pdf
~~~

The server should extract the final segment according to platform policy or handle both forward slashes and backslashes before building the display name. Do not include path components in headers and do not disclose internal paths.

Even though filename is only advisory, clients may interpret separators differently. RFC 6266 recommends recipients treat filename as advisory and forbid path segments from specifying save locations. Servers still need to generate clean names to reduce compatibility and confusion risks.

### 3.3 Block CR/LF and control characters

CR (carriage return) and LF (line feed) are line break characters in HTTP headers. If an application concatenates raw filenames into headers, an attacker can attempt to inject new headers or corrupt response structure.

Examples of data to reject or strip per policy:

- CR and LF.
- NUL and other control characters.
- Tabs or disallowed separator characters.
- Unicode control characters.
- Path separators.
- Empty names or names consisting only of dots/whitespace.

Modern HTTP frameworks typically reject header values containing CR/LF. This is a helpful defense, but does not replace constructing safe filenames. Validate before calling the header API and handle errors explicitly; never catch an exception and silently emit an unchecked header.

### 3.4 Limit length

Very long filenames can bloat headers, cause errors in proxies, servers, or clients, and create unnecessary processing overhead.

Enforce limits in UTF-8 bytes of the final name, not merely runtime character counts. You may also bound grapheme clusters for readable display names. When truncating, preserve the server-determined extension and avoid splitting mid-code-point or mid-combining sequence.

If the name is invalid or empty, fall back to a server-generated name such as download-<id>.pdf.

## 4. Unicode, invisible characters, and misleading names

Internationalized filenames require Unicode support, yet not every code point is suitable for display names.

Common issues:

- Equivalent Unicode forms may have multiple code point representations.
- Zero-width characters make names look identical while comparing differently.
- Bidi characters can visually reverse part of a name or its extension.
- Homoglyphs from other scripts can spoof a trusted filename.
- Combining marks or control characters can hinder readability in Save dialogs.

### 4.1 Policy-driven Unicode normalization

Display names can be normalized to NFC so canonically equivalent representations become consistent. However:

- Do not blindly apply NFKC if it collapses compatibility distinctions users need to preserve.
- Do not mechanically strip all zero-width characters if supported languages legitimately require them.
- Explicitly define which control or bidi control characters are forbidden in filenames.
- Retain the original name in separate metadata if needed for auditing, with proper access controls and retention.
- Use the normalized, validated name as the suggested name in the response.

Normalization does not detect all homoglyphs. Pair it with policies for invisible characters, bidi controls, and confusing names.

### 4.2 Bidi controls and extensions

A name can visually display its extension in a different position than its code point order due to text direction controls. This can cause users to mistake an executable file for a document or vice versa.

For download filenames:

- Disallow bidi controls unless required by the use case.
- Ensure the server-appended extension appears at the end in canonical form.
- Display file type and size in the UI before download where appropriate.
- Never use the display name as proof of file type.
- Never trust uploader-provided extensions.

When preserving international names, apply Unicode-aware policies rather than simply stripping diacritics or restricting to ASCII.

## 5. Extensions must match actual content

The suggested filename should reflect the content type the server actually sends. Never keep a user-chosen extension if the content was converted or identified as a different type.

Examples:

- Server-generated PDF report → name ends in .pdf and Content-Type is application/pdf.
- Server-generated CSV → name ends in .csv and Content-Type is text/csv; charset specified if applicable.
- Verified JPEG image → name ends in .jpg and Content-Type is image/jpeg.
- Uploaded file of undetermined type → do not attach a trusted extension based solely on original name.

Use a pipeline that determines content type from data, magic bytes, or an appropriate format parser. MIME sniffing is not always accurate; for high-risk file types, require format allowlists and structural validation.

Do not rename a file extension to .pdf just to force browsers or users to treat it as a PDF. Extension, Content-Type, and content bytes must remain consistent.

### 5.1 Content-Disposition is not malware scanning

attachment does not render a malicious file harmless. Users can still open downloaded files. For user-uploaded files, run a dedicated pipeline tailored to content type:

- Check size and decompression limits.
- Verify actual format.
- Scan for malware according to product requirements.
- Quarantine files before allowing download.
- Convert or strip active content if needed.
- Enforce per-file access controls.
- Record appropriate audit events without logging sensitive contents.

Content-Disposition only controls how the response suggests presentation; it does not replace content inspection.

## 6. Generate headers with standard libraries

Do not concatenate headers manually:

~~~ts
// Unsafe: filename may contain quotes, CR/LF, or separators.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + originalFilename + '"'
);
~~~

Use a library or framework API that understands RFC 6266/8187 and handles quoting, fallback, and filename*:

~~~ts
import contentDisposition from "content-disposition";

function sendDownload(
  res: Response,
  fileBytes: Buffer,
  safeFilename: string,
  verifiedContentType: string
): void {
  const headerValue = contentDisposition(safeFilename, {
    type: "attachment"
  });

  res.setHeader("Content-Disposition", headerValue);
  res.setHeader("Content-Type", verifiedContentType);
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "private, no-store");

  res.status(200).send(fileBytes);
}
~~~

This example uses the Node.js content-disposition library to generate the header. safeFilename must still be constructed under application policy before passing it to the library. verifiedContentType must come from verified metadata or server-generated file type, not the upload client's Content-Type header.

If the framework provides a Content-Disposition builder, prefer that API. Do not write a custom header parser or encoder when standard libraries exist.

### 6.1 Build a safe name before calling the header builder

A filename helper should have clear responsibilities:

1. Accept the original name as untrusted data.
2. Strip path components and control characters.
3. Normalize Unicode per policy.
4. Reject empty names, dots, or OS-reserved device names for supported platforms.
5. Enforce UTF-8 byte length limits.
6. Select the extension from the verified media type.
7. Generate a fallback if the name cannot be used.
8. Return a display name, not a raw header string.

Pseudocode example:

~~~ts
type DownloadMetadata = {
  originalName: string;
  detectedType: "application/pdf" | "text/csv" | "image/jpeg";
};

function createDownloadFilename(file: DownloadMetadata): string {
  const extensionByType = {
    "application/pdf": ".pdf",
    "text/csv": ".csv",
    "image/jpeg": ".jpg"
  } as const;

  const extension = extensionByType[file.detectedType];

  let base = takeFinalPathComponent(file.originalName);
  base = normalizeToNfc(base);
  base = removeControlAndBidiCharacters(base);
  base = removePathSeparators(base);
  base = removeExistingUntrustedExtension(base);
  base = trimUnsafeTrailingDotsAndSpaces(base);
  base = limitUtf8Length(base, 120);

  if (!base || isReservedFilename(base)) {
    base = "download";
  }

  return base + extension;
}
~~~

The functions in this example illustrate responsibilities, not built-in standard APIs. Real implementations must use proper path and Unicode libraries, test on target operating systems, and preserve the server-determined extension.

Do not simply call basename() and assume the name is safe. You must check control characters, Unicode, length, reserved device names, and extensions.

## 7. Headers that should accompany download responses

Content-Disposition must be coordinated with other headers based on content type and file sensitivity.

| Header | Role | Notes |
|---|---|---|
| Content-Type | Declares media type | Based on verified content type |
| X-Content-Type-Options: nosniff | Limits browser MIME sniffing in applicable contexts | Does not replace format verification |
| Cache-Control | Controls caching | Personal files usually need private or no-store |
| Content-Length | Response size if known upfront | Must match actual byte count |
| Content-Disposition | Suggests inline or attachment and filename | Built via header builder |
| Referrer-Policy | Restricts referrer when navigation pages are involved | Overall application policy |

Example response for a personal file:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice-2026.pdf"; filename*=UTF-8''hoa-don-2026.pdf
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
Content-Length: 184320
~~~

The example above illustrates structure only. When using filename*, the value must be properly encoded as an extended parameter; in production let a library generate it. Send Content-Length only when the server knows the exact byte size.

### 7.1 Cache policy

Downloaded files may contain personal or confidential data. Do not let shared caches store per-user responses if the cache key does not isolate identity and permissions.

- Use private to restrict caching to the client side when appropriate.
- Use no-store when sensitive content must avoid caching.
- Do not default to public simply because files are served via a CDN.
- If using signed URLs, restrict expiration, file scope, and permissions; avoid logging unnecessary tokens.
- Test cache behavior across CDN, reverse proxy, and browser.

Cache-Control must align with security and performance requirements. Neither filename nor Content-Disposition controls caching.

## 8. Range requests and large file downloads

Browsers or download managers may send Range requests to fetch partial content or resume downloads. The server may return 206 Partial Content and Content-Range when supported.

When using Range:

- Content-Disposition must remain consistent between 200 and 206 responses.
- Content-Type must match the representation's content.
- Content-Length must reflect the byte count of the current response part.
- Do not allow ranges exceeding file size.
- Verify access permissions on every request, including resumed downloads.
- Do not allow download URLs to keep working after access is revoked if policy requires enforcement.
- Limit the number of ranges or reject complex multi-range requests if unneeded.

Never assume a user calls the download endpoint only once. Range requests can generate multiple requests for the same file.

## 9. Error handling and fallback filenames

If a filename is invalid, the server should use a server-generated fallback rather than reflecting raw input in errors or headers.

Examples:

- download.pdf
- export-2026-12-12.csv
- attachment-<opaque-id>.bin

Fallback names should not contain emails, account numbers, tenant secrets, or personal data. If incorporating a user-provided name, validate and bound it first.

On error:

- Do not send a partially constructed header.
- Do not log raw filenames containing CR/LF.
- Do not return filesystem paths or internal storage keys.
- Use stable error codes for clients.
- Do not disclose whether a file exists if anti-enumeration policy requires uniform responses.
- Ensure streams are properly closed or aborted if an error occurs mid-download.

## 10. Serving untrusted files from a separate origin

If an application allows users to upload HTML, SVG, PDF, or formats capable of containing active content, serving them from the same origin as the main application can increase impact when browsers render the content.

Consider:

- Serving uploaded content from a separate domain that does not share cookies with the main application.
- Using attachment for file types that do not need previewing.
- Using inline only when the format and content are approved for preview.
- Sanitizing or converting files with active content.
- Using accurate Content-Type and nosniff.
- Enforcing CSP or sandbox restrictions for preview pages if architecture supports it.
- Never using uploaded files as HTML pages within an origin holding login sessions.

A separate subdomain that still shares broad-domain cookies may not provide sufficient isolation. Review cookie scope, origin policy, CORS, storage, and callback paths.

## 11. Testing Content-Disposition

Testing must verify both header syntax and how browsers handle the file.

### 11.1 Filename test cases

- Simple ASCII names.
- Vietnamese names with diacritics.
- Names containing single and double quotes.
- Names containing semicolons and backslashes.
- Names with CR/LF or NUL.
- Names with slashes and backslashes resembling paths.
- Empty names, dots only, or whitespace only.
- Very long names.
- Unicode names with combining marks.
- Names containing zero-width or bidi controls.
- Windows reserved device names.
- Names whose extension differs from the actual media type.

### 11.2 Response test cases

- attachment and inline.
- filename and filename* appearing together.
- Browsers lacking filename* support or exercising fallback behavior.
- Correct and incorrect Content-Type.
- X-Content-Type-Options: nosniff.
- Cache-Control with personal files.
- 206 Range requests.
- Whether proxies/CDNs alter or merge headers.
- Error responses before and during streaming.
- Non-existent files and files the caller lacks permission to download.

### 11.3 Verification criteria

- New headers cannot be injected via CR/LF.
- Headers parse cleanly per standard with no ambiguous duplicate parameters.
- Filenames contain no path components.
- Unicode names display properly across supported browsers and operating systems.
- Extensions match the verified media type.
- Personal files are not cached in shared caches.
- File download requests always check permissions.
- Untrusted content is not rendered inline outside policy.
- No raw filenames or storage paths appear in public logs.
- No download request mistakenly returns HTML or another user's response.

Header tests can run in integration tests by reading response headers and parsing them with an RFC-compliant library. Browser tests are also needed to verify the actual suggested filename; comparing header strings alone misses user-agent differences.

## 12. Common implementation mistakes

- **Concatenating raw filenames into headers:** can cause CR/LF injection or broken quoting.
- **Using filename alone for Unicode:** some clients may display garbled characters.
- **Building filename* with encodeURIComponent:** can violate extended parameter syntax rules.
- **Putting filesystem paths in filename:** leaks internal structure and yields unpredictable save names.
- **Keeping user-submitted extensions:** filenames may not match actual content.
- **Stripping only forward slashes:** misses backslashes, control characters, and Unicode issues.
- **Relying only on header APIs rejecting CR/LF:** leaves misleading or incompatible filenames unhandled.
- **Treating attachment as malware protection:** users can still open dangerous files.
- **Using inline for HTML/SVG uploads:** can introduce same-origin active content risks.
- **Skipping permission checks on Range requests:** resumed downloads can bypass permission changes.
- **Caching personal files like public assets:** can leak data via shared caches.
- **Trusting client-sent Content-Type:** MIME types can be spoofed.
- **Skipping real browser testing:** fallback filenames and rendering behavior vary.

## 13. Pre-release checklist

- [ ] Every file download endpoint checks authentication and authorization.
- [ ] Storage keys are separated from display filenames.
- [ ] Filenames are treated as untrusted data.
- [ ] Path components, slashes, backslashes, and control characters are stripped or rejected.
- [ ] CR/LF cannot enter header values.
- [ ] Unicode is normalized per policy; bidi and invisible characters are handled intentionally.
- [ ] Filenames enforce byte-length limits and fall back when empty.
- [ ] Extensions are chosen by the server from verified media types.
- [ ] Content-Disposition is generated using framework APIs or RFC 6266/8187 libraries.
- [ ] filename and filename* are generated properly with a compatible fallback.
- [ ] No manual header concatenation or custom encoders are used when standard libraries exist.
- [ ] Content-Type is based on verified content.
- [ ] X-Content-Type-Options: nosniff is set per policy.
- [ ] Cache-Control aligns with personal data and CDN rules.
- [ ] inline is used only for formats and content approved for preview.
- [ ] Uploaded files pass through an appropriate verification, isolation, or scanning pipeline.
- [ ] Range requests enforce permissions and keep response metadata consistent.
- [ ] Tests cover CR/LF, paths, Unicode, extensions, fallbacks, and browser behavior.
- [ ] Logs do not contain sensitive raw filenames or internal paths.

## Conclusion

Content-Disposition helps browsers know whether a response should be offered for download or displayed, and supplies a suggested filename. Use attachment for file downloads, inline only for content approved for preview, and generate filename/filename* with standards-aware libraries instead of string concatenation. Treat original names as untrusted data: strip path components, block CR/LF and control characters, apply Unicode policies, enforce length limits, and select extensions from verified content types. Combine Content-Type, nosniff, cache policies, authorization, and file content inspection. Test headers alongside browser, proxy, and Range request behavior to prevent injection, metadata leakage, and misleading downloads.
