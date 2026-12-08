# Content-Disposition: controlling how browsers handle downloaded files

`Content-Disposition` is an HTTP response header that indicates whether content should be handled by the browser as inline display or downloaded as an attachment. This header can also suggest a filename for the save operation.

A file download response typically combines `Content-Disposition`, `Content-Type`, and appropriate cache/security headers. `Content-Disposition: attachment` does not authenticate users, does not sanitize files, does not guarantee content safety, and does not replace server-side access control.

This lesson focuses on choosing between `inline` and `attachment`, passing Unicode-compatible filenames with `filename` and `filename*`, handling untrusted filenames, preventing header injection, identifying MIME types, and serving files safely through web applications.

## Learning objectives

After this lesson, you can:

- Explain the role of `Content-Disposition` in an HTTP response.
- Distinguish `inline` and `attachment`.
- Understand `filename` and `filename*` according to RFC 6266 and RFC 8187.
- Generate Unicode filenames with an ASCII fallback compatible with older browsers.
- Understand why `filename` is only a hint, not a trusted file storage path.
- Sanitize filenames, extensions, and user-supplied data.
- Prevent CRLF/header injection and parameter ambiguity.
- Combine `Content-Disposition` with `Content-Type` and `X-Content-Type-Options`.
- Protect downloaded files with authentication, authorization, cache policies, and signed URLs.
- Handle `Range` requests, streaming, large downloads, and transfer errors.
- Distinguish response `Content-Disposition` from `multipart/form-data` requests.
- Test downloads across multiple browsers and security scenarios.

## 1. Where does Content-Disposition live?

When a browser sends a file download request, the server returns an HTTP response. The `Content-Disposition` header describes how the browser should present the content.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 48291
X-Content-Type-Options: nosniff
Cache-Control: private, no-store

%PDF-1.7...
~~~

In the example:

- `Content-Type` describes the media type of the response.
- `Content-Disposition: attachment` instructs the browser to treat the content as a downloaded file.
- `filename="report.pdf"` is the suggested filename.
- `Content-Length` indicates the response size if known in advance by the server.
- `X-Content-Type-Options: nosniff` helps prevent certain types of MIME sniffing.
- `Cache-Control: private, no-store` restricts storing sensitive responses in caches.

This header belongs to the response. It is not a JavaScript command and does not grant permission to download the file. The server must still authenticate and check permissions before returning the content.

### 1.1 Two common disposition types

| Value | Expected behavior | Example |
|---|---|---|
| `inline` | Browser may display the content if it supports the MIME type | PDF or image |
| `attachment` | Browser prompts to download the content as a file | PDF, CSV, ZIP |

Example displaying a PDF:

~~~http
Content-Type: application/pdf
Content-Disposition: inline
~~~

Example downloading a PDF:

~~~http
Content-Type: application/pdf
Content-Disposition: attachment
~~~

If `Content-Disposition` is omitted, the browser decides how to handle it based on the MIME type, user configuration, and browser policy. Setting `inline` also does not force the browser to display it if the browser does not support that content type or the user has configured downloads.

### 1.2 attachment is not a sandbox

`attachment` is a response presentation directive. It does not make malicious content safe.

An HTML, SVG, or document with active content can still be dangerous when opened by a user with an appropriate application. If serving user-uploaded files, consider storing and downloading them from a separate origin that does not share authentication cookies with the main application.

## 2. Content-Disposition structure

RFC 6266 defines `Content-Disposition` for HTTP responses. General structure:

~~~http
Content-Disposition: disposition-type; parameter=value
~~~

Common parts:

- Disposition type: `inline`, `attachment`, or an extension token.
- `filename`: filename as a quoted-string or token per HTTP syntax.
- `filename*`: extended filename with charset and percent-encoded octets.

Example:

~~~http
Content-Disposition: attachment; filename="report.pdf"
~~~

There may be other extension parameters depending on the application, but you should not invent duplicate parameter names or rely on how browsers handle ambiguous headers.

### 2.1 filename is a hint

`filename` is not a file path on the server. It is only a suggested name for the browser to show in the download dialog or use as the default name.

Do not send absolute paths like:

~~~http
Content-Disposition: attachment; filename="/var/private/reports/secret.pdf"
~~~

Do not send path traversal like:

~~~http
Content-Disposition: attachment; filename="../../../../etc/passwd"
~~~

Modern browsers generally strip path components when interpreting `filename`, but the server must still sanitize the name itself. Do not rely on the browser to prevent path traversal in the application or storage system.

### 2.2 Differences between filename and filename*

`filename` is the widely compatible form, usually using ASCII to reduce differences across older browsers.

`filename*` supports encoding via extended parameter syntax, allowing Unicode names. RFC 6266 uses the mechanism defined in RFC 5987; RFC 8187 updates the extended HTTP parameter encoding mechanism.

Example:

~~~http
Content-Disposition: attachment; filename="bao-cao.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
~~~

Browsers that understand `filename*` typically prioritize that value when both appear. `filename` acts as a fallback for clients that do not understand extended parameters.

### 2.3 Rules for sending both

When a filename contains Unicode, send:

1. `filename` with a safe ASCII fallback.
2. `filename*` with UTF-8 percent-encoded bytes.

Example:

~~~http
Content-Disposition: attachment; filename="bao-cao-2026.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o-2026.pdf
~~~

Do not specify the same parameter multiple times:

~~~http
Content-Disposition: attachment; filename="a.pdf"; filename="b.pdf"
~~~

RFC 6266 requires senders not to create multiple instances of the same parameter name in one field value. Duplicate parameters cause inconsistent parsing results and can create discrepancies between proxies, libraries, and browsers.

## 3. filename* and Unicode

An extended parameter has the form:

~~~text
charset'language'percent-encoded-value
~~~

Example:

~~~text
UTF-8''b%C3%A1o-c%C3%A1o.pdf
~~~

- `UTF-8` is the charset.
- The part between the two single quotes is the language tag; it can be left empty.
- The last part is the UTF-8 octets percent-encoded.

### 3.1 Percent-encode UTF-8 bytes

Do not encode individual Unicode code points arbitrarily and concatenate them. Convert the string to UTF-8 bytes, then percent-encode those bytes according to extended parameter syntax.

The plus sign `+` is not an equivalent representation of a space in all contexts. Use standard percent-encoding for `filename*`.

### 3.2 ASCII fallback

Vietnamese name:

~~~text
báo cáo quý 4.pdf
~~~

You can send fallback:

~~~http
filename="bao-cao-quy-4.pdf"
~~~

and Unicode name:

~~~http
filename*=UTF-8''b%C3%A1o%20c%C3%A1o%20qu%C3%BD%204.pdf
~~~

The fallback does not need to preserve all Vietnamese diacritics. It needs to be safe, readable, and carry the appropriate extension.

### 3.3 Do not double-encode

If the Unicode name is already percent-encoded, do not encode `%` again. Double encoding can cause the browser to display `%C3%A1` in the filename instead of the intended Unicode character.

Use a battle-tested HTTP header library rather than building extended parameter strings manually.

## 4. Untrusted filenames and sanitization

A filename can come from:

- User uploads.
- Object names in storage.
- User-defined report names.
- Metadata from external systems.
- Filenames in a legacy database.

Never pass these values directly into a response header.

### 4.1 Path separators and traversal

Strip or replace:

- `/` and `\`.
- `.` or `..` segments.
- Control characters.
- Null bytes and platform-invalid characters.
- Empty names or names consisting only of dots/whitespace.

Examples of dangerous upload names:

~~~text
../../../../startup.sh
..\..\private\credentials.txt
~~~

The download name should be a normalized basename, for example:

~~~text
startup-report.txt
credentials-export.txt
~~~

Never use the display filename as a path to open files on the server. Retrieve the object using a verified ID or server-managed storage key.

### 4.2 CRLF and header injection

HTTP headers are delimited by CRLF. If a filename contains a carriage return or line feed and the server unsafely concatenates header strings, an attacker can attempt to inject new headers or corrupt the response.

Dangerous input:

~~~text
report.pdf\r\nSet-Cookie: attacker=value
~~~

Do not concatenate filenames into header strings yourself. Use the framework's response header API or a `Content-Disposition` library that handles quoting/encoding.

The server must reject CR (`\r`), LF (`\n`), NUL, and control characters in filenames before building the header. Modern frameworks often reject CR/LF, but do not rely solely on implicit framework behavior.

### 4.3 Unicode bidi and confusing names

Some Unicode control characters can reverse display order, making an extension look different from the real extension.

For example, a filename may display like `invoice.pdf` while the actual extension is disguised by a bidi control. Consider stripping unnecessary control characters, normalizing Unicode, and displaying the extension clearly.

Do not automatically strip all valid Unicode characters. Define a policy for display names and ASCII fallbacks.

### 4.4 Extensions must match content

Do not trust user-supplied extensions. If the content is PDF, do not name it `.html` or `.exe` to cause confusion.

- Validate MIME and format using server-side validation.
- Use an extension allowlist per file type.
- Derive the extension from verified content types.
- Disallow deceptive double extensions such as `report.pdf.exe`.
- Do not use extensions as a substitute for malware scanning or content validation.

### 4.5 Filenames are not object identifiers

A secure design separates:

- Object ID/storage key: server-generated, used to retrieve the file.
- Display filename: sanitized name, used solely for display to the downloader.

Never concatenate a display filename into a filesystem path or SQL query.

## 5. Content-Disposition combined with Content-Type

The two headers serve different roles:

| Header | Question answered |
|---|---|
| `Content-Type` | What media type is the content? |
| `Content-Disposition` | Should the browser display or download it, and what is the suggested filename? |
| `X-Content-Type-Options` | Should certain MIME sniffing behaviors be allowed? |

Example PDF download:

~~~http
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
~~~

Example CSV:

~~~http
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="users.csv"
X-Content-Type-Options: nosniff
~~~

### 5.1 MIME type must reflect content

Do not trust the `Content-Type` sent by the browser during upload. Clients can declare any file as `image/png` or `application/pdf`.

The server should verify the file type using signatures/magic bytes and an appropriate parser, combined with a use-case allowlist. Some complex formats require scanning or conversion before serving.

### 5.2 application/octet-stream

For unknown binary files or content you do not want the browser to attempt rendering, the server can use:

~~~http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
~~~

Do not use `application/octet-stream` for every file if the product requires accurate MIME types, previews, or format-specific handling. Choose the type based on verified content and serving policy.

### 5.3 nosniff does not replace file inspection

`X-Content-Type-Options: nosniff` prevents the browser from sniffing MIME types in contexts where the standard applies, especially scripts and stylesheets. It is not a malware scanner and does not guarantee that any file type is safe when opened by the user.

If HTML/SVG files are uploaded by users, serve them from a separate origin and consider CSP sandboxing along with an appropriate download policy.

## 6. inline, attachment, and active content

`inline` is appropriate when the application intentionally wants the browser to render a supported format, such as a PDF or image. Use it only for verified content allowed to display within the current origin.

`attachment` is appropriate when the user needs to save the file. However, if the browser or operating system opens the file after download, the content may still execute depending on the file type and associated application.

### 6.1 User-uploaded files

Files such as HTML, SVG, XML, or certain document formats may contain active content or reference external resources.

For untrusted files:

- Do not render them directly on an application origin containing session cookies.
- Use a separate origin for uploaded/downloaded content.
- Do not share a cookie domain with the main application.
- Apply `Content-Disposition: attachment` when appropriate.
- Set a verified MIME type or `application/octet-stream` for unknown files.
- Use `X-Content-Type-Options: nosniff`.
- Consider CSP sandboxing for content rendered in an isolated environment.
- Scan, validate, or convert files according to content type.

### 6.2 Dedicated origin for files

A separate subdomain provides strong isolation only if the application's cookies are not set with a broad `Domain` such as `.example.test`. If a shared cookie domain is used, the file subdomain may receive that cookie.

For untrusted files, consider a separate registrable domain without application credentials, without CORS credential permissions, and without loading scripts from the main application.

### 6.3 CSP sandbox

If untrusted content must be rendered in the browser, a response can use CSP `sandbox` according to the threat model, for example:

~~~http
Content-Security-Policy: sandbox; default-src 'none'
~~~

CSP `sandbox` applies restrictions to the returned document. Test required product features and avoid adding sandbox exceptions arbitrarily.

## 7. Content-Disposition headers on the server

Use framework APIs or libraries that support RFC 6266/8187. Do not concatenate user-supplied filenames directly into headers.

### 7.1 Node.js with the content-disposition library

Example using the `content-disposition` package to build the header:

~~~js
import contentDisposition from "content-disposition";

async function downloadReport(req, res) {
  const report = await loadReportById(req.params.id);

  if (!report || !canDownload(req.user, report)) {
    res.sendStatus(404);
    return;
  }

  const displayName = makeSafeDisplayName(report.displayName, "report.pdf");

  res.setHeader("Content-Type", "application/pdf");
  res.setHeader(
    "Content-Disposition",
    contentDisposition(displayName, { type: "attachment" })
  );
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "private, no-store");

  report.stream.pipe(res);
}
~~~

The example assumes `loadReportById` returns a verified file from storage and `canDownload` checks permissions on the server. `makeSafeDisplayName` must normalize the display name and never use that name to access storage.

Packages must be added and updated per the project's dependency policy. The library API handles quoting and extended filenames; you must still validate business data and test the generated header.

### 7.2 Using built-in framework helpers

Some frameworks provide helpers such as `res.download(path, filename)` or similar APIs. Helpers typically handle `Content-Disposition` and file streaming.

Before using one, verify:

- Does the helper support Unicode `filename*`?
- Is the filename properly quoted/escaped?
- Are CRLF/control characters rejected?
- Can `Content-Type` and cache/security headers be set?
- Is access authorization checked before streaming?
- How are errors occurring after the response starts handled?

Do not assume a helper automatically authenticates users or prevents path traversal.

### 7.3 Never use filename as a filesystem path

Unsafe pattern:

~~~js
const path = "/uploads/" + req.query.filename;
res.download(path);
~~~

An attacker can attempt path traversal or access files outside their permissions.

Safer pattern:

~~~js
async function openAuthorizedDownload(req, res) {
  const fileRecord = await repository.findById(req.params.fileId);

  if (!fileRecord || !canDownload(req.user, fileRecord)) {
    return res.sendStatus(404);
  }

  const stream = await storage.openReadStream(fileRecord.storageKey);
  return stream.pipe(res);
}
~~~

`storageKey` must be managed by the server, not a client-sent path.

## 8. Authentication and authorization before downloading

`Content-Disposition` is not access control. Knowing a download URL should never implicitly grant permission to retrieve the file.

Before streaming:

1. Authenticate the session or credentials.
2. Look up the file by controlled ID/key.
3. Verify the user has permission to read the file within the corresponding tenant/project.
4. Check file status, retention, and download policy.
5. Record a minimal audit event if required by business rules.
6. Only then open the stream.

### 8.1 Preventing IDOR

Do not let users download someone else's file simply by changing `fileId` in the URL.

Permissions must be checked per object, not just checking whether the user is logged in.

### 8.2 Do not let error responses leak files

When a file does not exist or the user lacks permission, consider a uniform response to avoid enumeration. Never return storage paths, internal names, or sensitive metadata in error responses.

### 8.3 Signed download URLs

Signed URLs can be useful for CDNs/object storage, but the URL itself usually acts as a bearer capability: anyone with the URL can download within the signed lifetime and scope.

If used:

- Short lifetime and scoped to a single object.
- Bind method and response headers if the provider supports it.
- Do not sign broader permissions than necessary.
- Do not record full signed URLs in logs or analytics.
- Use a strict `Referrer-Policy` for pages generating the link.
- Do not place links on public pages or in third-party telemetry.
- Have a revoke/rotate mechanism if the provider supports it.

Do not treat a signed URL as public data simply because it is not named an access token.

## 9. Caching and sensitive data

Files can contain financial reports, user profiles, or internal data. Choose a cache policy based on sensitivity.

### 9.1 private, no-store

For sensitive files:

~~~http
Cache-Control: private, no-store
~~~

- `private` prevents shared caches from storing the response per cache semantics.
- `no-store` instructs caches not to store the response.

Do not store credentials or sensitive content in a CDN cache merely because the URL looks hard to guess.

### 9.2 Cacheable public files

For public, versioned files containing no user data:

~~~http
Cache-Control: public, max-age=31536000, immutable
ETag: "sha256-content-version"
~~~

Only use long-term caching when the content is genuinely public and the URL changes whenever content changes. Do not apply this policy to private files or URLs with signed tokens without evaluating cache keys and CDN behavior.

### 9.3 Content-Disposition and cache keys

`Content-Disposition` can change the filename without changing bytes. If a CDN caches responses by URL, understand which headers the cache stores and whether it could serve the wrong filename across users.

Never share cached private responses simply because the content is identical. Cache key configuration and authorization must ensure no data leaks between users/tenants.

## 10. Range requests and large files

Browsers or download managers can send `Range` requests to resume downloads or fetch partial content.

Example:

~~~http
GET /files/123 HTTP/1.1
Range: bytes=0-999
~~~

The server may respond with:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Accept-Ranges: bytes
Content-Range: bytes 0-999/48291
Content-Length: 1000
~~~

### 10.1 Range and authorization

Every `Range` request must still go through authentication/authorization. Do not assume that because the first request was authenticated, all subsequent requests are allowed.

If using signed URLs, the lifetime must be long enough for the download by design while still limiting risk. Do not issue infinite-lifetime signed URLs just to support resuming.

### 10.2 Content-Length and streaming

If the server knows the size, it can send an accurate `Content-Length`. For streaming or dynamically compressed/transformed content, do not set an inaccurate length.

When a stream fails after headers have been sent, the server cannot reliably switch the response to a 500 JSON error. Log the error safely, close the stream, and let the client detect the incomplete download via connection closure.

### 10.3 Range is not a bypass

Do not allow `Range` requests to bypass permissions or return bytes outside the file bounds. Validate the Range parser, limit the number of ranges if needed, and return `416` when a range is invalid per protocol.

## 11. Cross-origin downloads and HTML download attribute

HTML has the `download` attribute:

~~~html
<a href="/files/123" download="report.pdf">Download report</a>
~~~

This attribute is a browser-side hint. Behavior depends on origin, browser, and response headers. For cross-origin URLs, the browser may not honor the `download` attribute as expected; a server response with `Content-Disposition: attachment` is the more reliable mechanism.

### 11.1 CORS is not permission to download a file

Navigating a user to a download URL and JavaScript using `fetch()` to read a response are two distinct cases.

- Navigation/downloads do not necessarily require CORS for the browser to download the file.
- JavaScript reading a cross-origin response via Fetch/XHR requires appropriate CORS.
- CORS does not replace authentication/authorization.
- `Access-Control-Expose-Headers: Content-Disposition` may be needed if JavaScript needs to read this header from a CORS-allowed cross-origin response.

Do not open CORS credentials to all origins just so JavaScript can download files.

### 11.2 Fetch then create a Blob URL

An application can fetch a file, read the blob, and create an object URL:

~~~js
const response = await fetch("/api/files/123", {
  credentials: "same-origin"
});

if (!response.ok) {
  throw new Error("Download failed");
}

const blob = await response.blob();
const objectUrl = URL.createObjectURL(blob);

const link = document.createElement("a");
link.href = objectUrl;
link.download = "report.pdf";
document.body.append(link);
link.click();
link.remove();

window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60000);
~~~

The example delays revoking so the browser has time to start the download; the exact duration should be tested on target browsers and can be managed by UI lifecycle. `download` here sets the client-side name, while the server still needs to send an accurate `Content-Type` and enforce permissions.

For large files, `response.blob()` can hold the entire content in memory. Prefer direct navigation or appropriate streaming when sizes are large.

## 12. Content-Disposition in multipart/form-data

Do not confuse the file download response header with `Content-Disposition` inside a `multipart/form-data` upload request body.

Multipart example:

~~~http
Content-Disposition: form-data; name="file"; filename="photo.png"
Content-Type: image/png
~~~

Here:

- `form-data` identifies a form part.
- `name` is the field name.
- `filename` is the client-declared name for the uploaded file.

The filename in multipart is untrusted data. Never use it as a storage path and never trust the client-declared MIME type.

A file download response typically looks like:

~~~http
Content-Disposition: attachment; filename="photo.png"
~~~

Both cases use the same header name, but in different locations and for different purposes.

## 13. Testing Content-Disposition

Use lab files you control. Never test downloading sensitive files belonging to others.

### 13.1 Inspecting response headers

Using curl:

~~~bash
curl -sS -D - -o /dev/null https://app.example.test/files/123
~~~

Check:

- Status code.
- `Content-Type`.
- `Content-Disposition`.
- `X-Content-Type-Options`.
- `Cache-Control`.
- `Content-Length` or `Content-Range`.

Never put real bearer tokens on the command line or in shell history. Use test environments and temporary credentials.

### 13.2 Testing Unicode names

Create a file named:

~~~text
báo cáo quý 4.pdf
~~~

Confirm the response includes an ASCII fallback and UTF-8 `filename*`. Test on Chrome, Firefox, Safari, and target browsers to verify the actual saved filename.

### 13.3 Testing malicious filenames

Test lab inputs:

- `../../secret.txt`
- `..\..\secret.txt`
- Names with CR/LF.
- Names with NUL/control characters.
- Names with quotes and semicolons.
- Names with Unicode bidi controls.
- Empty names or whitespace-only names.

The server must reject or convert them into a safe display name; never let input create extra response headers or affect the storage path.

### 13.4 Testing inline and attachment

With the same lab PDF file:

1. Return `Content-Disposition: inline`.
2. Return `Content-Disposition: attachment`.
3. Observe browser behavior.
4. Test browsers with PDF viewer enabled/disabled.
5. Confirm `Content-Type` does not change unexpectedly.

### 13.5 Testing active files

Upload a harmless HTML/SVG file in the lab. Confirm the file is served from a separate origin, receives no main application cookies, and follows the appropriate download policy.

Do not open executable payloads on a real machine. The goal is to verify origin, headers, and isolation.

### 13.6 Testing authorization and Range

- Download the file with an authorized user.
- Try the same file with an unauthorized user.
- Try changing the file ID.
- Send a `Range` request.
- Confirm each request is authorized.
- Verify the CDN does not cache private responses for other users.

## 14. Common implementation errors

### 14.1 Using attachment as the sole security measure

`attachment` only suggests downloading. It does not authenticate, authorize, or scan content.

### 14.2 Concatenating filenames directly into headers

Input containing CR/LF or special characters can cause header injection or malformed headers. Use libraries/frameworks and validate.

### 14.3 Sending only filename and omitting filename*

Unicode names may break or turn into unintended characters on some clients. Send an ASCII fallback and UTF-8 `filename*`.

### 14.4 Sending multiple filename parameters

Duplicate parameters cause parsing ambiguity. Send only one `filename` and one `filename*` following the standard pattern.

### 14.5 Trusting uploaded extensions or Content-Type

Attackers can spoof filenames or MIME declarations. Verify content and enforce server-side extension/MIME policies.

### 14.6 Using filename as a path

Filenames can contain path traversal. Retrieve files using server-managed object IDs/storage keys.

### 14.7 Letting HTML/SVG run on the application origin

Active content can execute in a context holding cookies/sessions. Isolate files on a separate origin and apply appropriate policies.

### 14.8 Using no-store instead of authorization

`Cache-Control` does not verify the user. Every file download request must still authenticate and authorize.

### 14.9 Wildcard CORS for file downloads

CORS is not access control and should not open credentials to all origins. Only expose headers to allowed origins if the application genuinely requires it.

### 14.10 Not handling Range and stream failures

Large files can download partially or resume incorrectly. Check `Range`, `Content-Length`, and stream lifecycle.

### 14.11 Assuming the download attribute always works cross-origin

Browsers may restrict the `download` attribute for cross-origin URLs. Configure the `Content-Disposition` response on the server.

## 15. Content-Disposition deployment workflow

Before releasing a file download endpoint to production:

1. Authenticate the user and check permissions per file.
2. Retrieve the file via a server-managed object ID/storage key.
3. Verify the content type and choose the appropriate `Content-Type`.
4. Choose `attachment` or `inline` based on use case.
5. Generate a safe display filename; strip path separators and control characters.
6. Use a library supporting RFC 6266/8187 to build `filename` and `filename*`.
7. Set `X-Content-Type-Options: nosniff`.
8. Choose `Cache-Control` based on sensitivity and sharing scope.
9. Isolate active or user-uploaded files from the application origin.
10. Support `Range`/streaming if needed and authorize every request.
11. Redact filenames/paths/secrets from logs if they contain personal data.
12. Test browsers, Unicode, CRLF, path traversal, MIME, CORS, and caching.

## 16. Content-Disposition review checklist

- [ ] Correct choice of `inline` or `attachment`.
- [ ] `Content-Disposition` is set on necessary responses.
- [ ] `filename` ASCII fallback provided when compatibility is needed.
- [ ] `filename*` UTF-8 percent-encoded provided for Unicode.
- [ ] No duplicate parameters generated.
- [ ] Filenames not concatenated directly into headers.
- [ ] CR/LF, NUL, and control characters rejected or stripped.
- [ ] Path separators and `..` never enter the stored name.
- [ ] Filenames never used as filesystem paths/storage keys.
- [ ] Unicode bidi/control characters handled per policy.
- [ ] Extension matches verified content.
- [ ] `Content-Type` determined server-side.
- [ ] `X-Content-Type-Options: nosniff` included.
- [ ] Untrusted HTML/SVG files isolated from application origin.
- [ ] Authentication and object-level authorization run before streaming.
- [ ] Signed URLs have limited scope and lifetime.
- [ ] `Cache-Control` appropriate for private/public data.
- [ ] `Range` requests remain authorized.
- [ ] Stream failures handled and logged safely.
- [ ] CORS opened only for necessary origins.
- [ ] Cross-origin downloads and browser behavior verified.
- [ ] Unicode, path traversal, CRLF, and MIME mismatches tested.

## 17. Hands-on exercises

Perform these on endpoints and lab files you control.

### Exercise 1: Inline and attachment

Create an endpoint returning the same PDF with both disposition types. Observe whether the browser renders the PDF or downloads the file.

### Exercise 2: Unicode filenames

Build a response with an ASCII fallback and UTF-8 `filename*`. Verify the downloaded filename on target browsers.

### Exercise 3: Sanitization

Send filenames containing path traversal, CRLF, quotes, semicolons, and bidi controls. Confirm valid headers, safe display names, and unchanged storage paths.

### Exercise 4: MIME and nosniff

Upload a lab file whose MIME declaration mismatches its content. Confirm the server uses the verified MIME type and returns `nosniff`.

### Exercise 5: HTML/SVG files

Serve a harmless active file from an isolated origin. Check cookies, CSP `sandbox`, `Content-Disposition`, and access to the main application.

### Exercise 6: Authorization and IDOR

Attempt to download a file with two different users and by changing the file ID. Confirm the server enforces per-object permissions.

### Exercise 7: Range and resume

Create a large file, send a `Range` request, and verify `206`/`Content-Range` are accurate. Try the request with an unauthorized user.

### Exercise 8: Cache and CDN

Download a private file through a lab CDN. Confirm the response is not shared-cached and never mis-served between two users.

## 18. Self-check questions

**1. What is the role of Content-Disposition?**

Tells the browser whether content should be displayed or downloaded and provides a suggested filename.

**2. How do inline and attachment differ?**

`inline` allows the browser to display if supported; `attachment` instructs the browser to handle it as a downloaded file.

**3. How do filename and filename* differ?**

`filename` is the broadly compatible filename parameter; `filename*` supports extended encodings like UTF-8 per RFC 8187.

**4. Why should both filename and filename* be sent?**

So browsers supporting extended parameters use the Unicode name, while older clients have an ASCII fallback.

**5. Is filename a server path?**

No. It is only a suggested name for the browser. Storage keys and filesystem paths must be managed by the server.

**6. What risk does CRLF in a filename pose?**

It can cause header injection or malformed response headers if the server unsafely concatenates strings.

**7. Does attachment make a file safe?**

No. Content can still be dangerous when opened by a user. Untrusted files must be verified, scanned, and isolated.

**8. How does Content-Type differ from Content-Disposition?**

`Content-Type` describes the media format; `Content-Disposition` controls presentation and the suggested filename.

**9. Is CORS required for all downloads?**

No. Navigation downloads differ from JavaScript Fetch reading cross-origin responses. CORS is only required when scripts read responses under policy.

**10. Does Content-Disposition replace authorization?**

No. The server must authenticate and check per-file permissions before returning the response.

## Key takeaways

`Content-Disposition` controls how the browser presents a response and suggests a filename. Choose `inline`/`attachment` deliberately, send an ASCII `filename` fallback alongside UTF-8 `filename*`, sanitize names, and prevent CRLF injection. Combine the header with accurate MIME types, `nosniff`, an isolated origin for untrusted files, per-object authorization, cache policies, and `Range`/download testing on target browsers.

## References

- [RFC 6266: Use of the Content-Disposition Header Field in the Hypertext Transfer Protocol (HTTP)](https://www.rfc-editor.org/rfc/rfc6266.html)
- [RFC 8187: Indicating Character Encoding and Language for HTTP Header Field Parameters](https://www.rfc-editor.org/rfc/rfc8187.html)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [MDN: Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition)
- [MDN: X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options)
- [MDN: HTML anchor download](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/a#download)
- [OWASP: File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP: HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html)
