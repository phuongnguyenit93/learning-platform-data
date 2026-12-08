# Browser download: downloading files safely in the browser

## Learning objectives

After this lesson, learners can:

1. Distinguish downloading files using links, the `download` attribute, `Content-Disposition`, Fetch/Blob, and object URLs.
2. Explain the roles of the browser, server, origin, and CORS in a download flow.
3. Protect file download endpoints with authentication, authorization, and per-resource permission checks.
4. Design appropriate `Content-Type`, `Content-Disposition`, and `X-Content-Type-Options`.
5. Generate safe filenames, avoiding path traversal, header injection, and extension spoofing.
6. Handle HTML, SVG, PDF, and formats with active content.
7. Manage Blob URLs, memory, and large file downloads.
8. Understand the limits of the `download` attribute, user activation, and automatic downloads.
9. Protect signed URLs, caches, referrers, redirects, and logs.
10. Test download flows using Chrome DevTools and a test matrix.

> **Context:** The Browser Security module analyzes the security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; it also practices defending against XSS, CSRF, and clickjacking with CSP, Trusted Types, and security headers. Browser download is the intersection between the application, server, browser, and operating system. It requires authenticating download permissions, serving the right content type, controlling filenames, and preventing sensitive data from leaking through URLs or caches.

## 1. What is a browser download?

A browser download is the process in which a browser receives data from a URL or from an object in a page and saves it as a file according to the user's choice and browser policy. Depending on response headers, content type, user actions, and settings, the browser may:

- Display the content directly in a tab.
- Download the file to the device.
- Ask the user where to save or how to open the file.
- Block the download due to policy, sandbox, mixed content, or protection mechanisms.
- Show a security warning for suspicious files or sources.

A download flow involves multiple components:

    User action
        |
        v
    Browser creates navigation or Fetch request
        |
        v
    Server authenticates and checks permissions
        |
        v
    Server returns bytes and response headers
        |
        v
    Browser decides to render, download, or block
        |
        v
    User saves or opens file with an appropriate application

A successful download does not prove the file is safe. The fact that the browser received bytes does not mean the content has been checked for malware, file structure, or behavior when opened.

### Three security questions

For every download feature, you must answer:

1. **Who is allowed to download?** The server authenticates the user and enforces authorization on the specific resource.
2. **What content does the browser receive?** The server sends the proper `Content-Type`, `Content-Disposition`, and related policies.
3. **How will the file be handled?** Do not assume a file is safe just because the browser finished downloading it; formats with active content must be isolated and controlled.

## 2. Ways to download files in the browser

### Direct navigation links

The simplest method is linking to an endpoint:

    <a href="/downloads/reports/monthly.pdf">
      Download report
    </a>

The server returns an appropriate response, usually with `Content-Disposition: attachment`. The browser handles the download flow itself.

Advantages:

- No need to hold the entire file in JavaScript memory.
- Suitable for large files.
- The browser manages progress, resume, or download UI according to its capabilities.
- Works with same-origin session cookies without putting tokens into the URL.

This is usually the best choice for server-provided files.

### The anchor download attribute

The `download` attribute hints to the browser to download the URL instead of navigating to display it:

    <a
      href="/downloads/report.pdf"
      download="monthly-report.pdf">
      Download report
    </a>

The name in `download` is a suggested filename. The browser has the right to adjust or ignore it according to policy, URL type, and user settings.

This attribute mainly applies to same-origin URLs, blob URLs, and data URLs. For cross-origin URLs, browsers typically do not allow a page to force a download solely via the `download` attribute; the destination server may need to return `Content-Disposition: attachment`.

Do not rely on the `download` attribute to protect files. The server must still authenticate, check permissions, and return a safe response.

### Content-Disposition

The server can instruct the browser to download a file using the header:

    Content-Disposition: attachment; filename="report.pdf"

Or instruct it to display inline if the browser supports the content type:

    Content-Disposition: inline

`attachment` typically causes the browser to download instead of rendering directly. `inline` allows the browser to handle the content according to `Content-Type`. With untrusted content, rendering inline can create script or active content risks.

`Content-Disposition` is an instruction to the browser, not an authorization mechanism or antivirus. Users can still open the downloaded file with other applications.

### Fetch then create a Blob

An application can use Fetch to retrieve data, inspect the response, and then create a Blob URL:

    async function downloadReport() {
      const response = await fetch("/api/reports/monthly", {
        credentials: "same-origin"
      });

      if (!response.ok) {
        throw new Error("Download failed");
      }

      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = objectUrl;
      link.download = "monthly-report.pdf";
      link.click();

      setTimeout(() => {
        URL.revokeObjectURL(objectUrl);
      }, 1000);
    }

This flow is useful when the application needs to add an `Authorization` header, check status, or process the response before downloading. However, `response.blob()` typically must hold the entire content in memory; it is not suitable for very large files.

Note on user activation: some browsers restrict script-triggered downloads if the initial click happened too long ago or activation expired while waiting on the network. If an automatic download after `await` is blocked, display a button or download link once the Blob is ready so the user can click again. Do not create hidden clicks or repeat clicks to bypass browser restrictions.

### Blob URL

`URL.createObjectURL(blob)` creates a temporary URL for the browser to access a Blob:

    const blob = new Blob(["Report content"], {
      type: "text/plain"
    });

    const objectUrl = URL.createObjectURL(blob);

    downloadLink.href = objectUrl;
    downloadLink.download = "report.txt";

A Blob URL is not a public URL on a server. It is tied to the environment that created it and has a lifecycle that must be managed. When no longer needed, call `URL.revokeObjectURL()`.

Do not create large numbers of Blob URLs and abandon them. Living object URLs can keep resources and data in memory.

## 3. The download attribute and user activation

Browsers restrict automatic downloads to reduce drive-by downloads and behaviors that force users to download files.

### Tie downloads to user actions

Example:

    downloadButton.addEventListener("click", async () => {
      const response = await fetch("/api/export");
      if (!response.ok) return;

      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");

      link.href = objectUrl;
      link.download = "export.csv";
      link.click();

      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    });

Initiate the flow from an explicit user action. Some browsers may restrict synthetic clicks, multiple consecutive downloads, or downloads without user activation.

### Do not try to bypass download protections

Do not automatically trigger bulk downloads, create chains of hidden clicks, or use redirects to force downloading multiple files. If a feature needs to download multiple files, display a list and ask the user to confirm, or create an explicit archive.

### The browser decides the save location

A web page cannot arbitrarily write a file to any path on the user's machine using an anchor `download`. The browser manages the save location, prompts, and file system access permissions.

A filename suggested by a page does not allow the page to pick arbitrary directories or overwrite user files outside browser mechanisms.

## 4. Content-Disposition and safe filenames

### filename and filename*

The `Content-Disposition` header can carry a filename:

    Content-Disposition: attachment; filename="report.pdf"

For Unicode names, you can provide `filename*` per RFC 6266 and UTF-8 encoding:

    Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf

Clients/browsers may prefer `filename*` when supported. The server should use a library/framework to handle the header rather than concatenating strings arbitrarily.

### Filenames are untrusted input

If a filename comes from a user or file metadata, it must be sanitized before being placed into a header.

Risks:

- Path separators such as slash or backslash.
- Control characters and CR/LF causing header injection.
- Excessively long filenames.
- Special names or OS-reserved names.
- Trailing dots or spaces in the name.
- Different Unicode normalization forms.
- Bidi characters controlling text direction to spoof the displayed extension.
- Multiple extensions such as `invoice.pdf.exe`.
- Characters causing confusion between extension and MIME type.

### Rules for generating filenames

- Allow only a reasonable character set according to business needs.
- Strip slashes, backslashes, control characters, and CR/LF.
- Never allow a client-supplied path to determine the save location.
- Limit length.
- Normalize Unicode according to system rules.
- Block or replace reserved names for the target operating system if needed.
- Derive the extension from the content type verified on the server.
- Consider generating a new filename server-side rather than keeping the uploaded name.

Pseudo-code example:

    function safeDownloadName(inputName, extension) {
      const base = removePathAndControlCharacters(inputName);
      const normalized = normalizeUnicode(base);
      const safeBase = keepAllowedCharacters(normalized)
        .slice(0, 80);

      return ensureSafeExtension(
        safeBase || "download",
        extension
      );
    }

The illustrative functions must be implemented using a battle-tested library for the server platform. Do not write a simple regex yourself and assume the filename is safe across every operating system.

### Do not trust client-sent extensions

A filename `.pdf` does not prove the content is a PDF. Users can rename an executable file to `.pdf` or send malformed content.

The server must determine the content type using an appropriate process: format allowlist, signature/magic byte checks, specialized parsers, and scanning if required by the threat model. The extension is only part of the display name.

## 5. Content-Type and MIME sniffing

`Content-Type` describes the media type of the response:

    Content-Type: application/pdf

Other examples:

| Data type | Common MIME type |
| --- | --- |
| PDF | application/pdf |
| CSV | text/csv |
| JSON | application/json |
| ZIP | application/zip |
| PNG | image/png |
| JPEG | image/jpeg |
| Plain text | text/plain |
| Unknown data | application/octet-stream |

The server must send a `Content-Type` that matches the actual content and how the browser is expected to handle it.

### X-Content-Type-Options: nosniff

You can send:

    X-Content-Type-Options: nosniff

This header tells the browser not to sniff MIME types in certain specified contexts, particularly for scripts/styles. It helps reduce certain types of MIME confusion, but it is not a malware scanner and does not guarantee that every file type will not be processed actively.

Combine:

    Content-Type: application/octet-stream
    Content-Disposition: attachment; filename="download.bin"
    X-Content-Type-Options: nosniff

for untrusted files or files without a reliable MIME type, depending on product design. For files with a known format, send the accurate `Content-Type` and choose `inline`/`attachment` based on risk.

### Do not use nosniff in place of content inspection

If a server declares `application/pdf` while the actual bytes are HTML or an executable, the header does not turn the content into a safe PDF. You must verify the content before serving it.

### HTML, SVG, and formats with active content

Some formats can contain scripts, links, forms, or interactive content:

- HTML.
- SVG.
- XML, which may reference external resources depending on the parser.
- PDF, which may have actions or interactive content depending on the viewer.
- Certain office formats that contain macros or external links.

If a file is untrusted, avoid rendering it inline on the main origin that holds session cookies and application data.

## 6. Origin isolation when serving untrusted files

Serving user-uploaded HTML/SVG from the same origin as the application can create risks if the file is opened inline or handled by the browser under that origin.

Example:

    https://app.example.test
    https://files.example.test

A separate subdomain can reduce some risks, but you must check cookie `Domain`. If a session cookie sets `Domain=.example.test`, the `files` subdomain may still receive that cookie under cookie rules.

For untrusted active content, consider using a separate site/domain that shares no cookies with the main application, along with appropriate response headers and sandboxing. Do not rely on a separate subdomain if cookies or trust boundaries are still shared.

### Download attachment instead of inline

For files that do not need preview:

    Content-Disposition: attachment

This asks the browser to download the file rather than rendering it directly in the tab where supported. When the user opens the downloaded file, an external application can still execute active content. `attachment` is not a sanitizer.

### Preview in a sandbox

If the product needs to preview untrusted HTML or documents, use an isolated origin and strict sandboxing. For example, a sandboxed iframe can restrict scripts, forms, navigation, and downloads; grant only the sandbox tokens needed.

Do not add `allow-scripts`, `allow-same-origin`, or `allow-downloads` just to make a preview work without evaluating the impact. For untrusted content, prefer disallowing scripts and never sharing origin/cookies with the main application.

## 7. Protecting download endpoints

Hiding URLs or using hard-to-guess filenames is not authorization. Every file download request must be authenticated and authorized by the server.

### Per-resource permission checks

Example endpoint:

    GET /api/documents/123/download

The server must:

1. Authenticate the session or access token.
2. Look up document 123.
3. Verify the user has permission to read/download that document.
4. Check tenant, status, retention, and business policies.
5. Record an appropriate audit event.
6. Return the file with proper headers.

Do not merely check whether the user has the "member" role. You must check that the user has permission for that exact document, tenant, or project.

### IDOR in downloads

If a user changes:

    /documents/123/download

to:

    /documents/124/download

the server must check permission for document 124. UUIDs or long IDs do not replace authorization.

### Download URLs must not mutate state

A `GET` download should only read data. Do not delete, charge, confirm, or transfer permissions simply because a user opens a download URL.

If a business action occurs before downloading, execute it with an appropriate request method, CSRF defenses when using cookies, and user confirmation. Only then return the URL/file.

### Do not expose files via a static public path

If private files are placed in a public directory without authorization, an attacker can access them directly bypassing the API. Use private storage and an authorized endpoint or scoped signed URLs.

## 8. Signed URLs and bearer capabilities

Object storage or a CDN can issue signed URLs for direct downloading without proxying all bytes through the application.

Illustrative example:

    https://storage.example.test/object/report.pdf?signature=...&expires=...

A signed URL typically acts as a bearer capability: anyone holding the URL within its validity period can perform the signed action.

### Restricting signed URLs

- Short TTL according to need.
- Allow only a single object or a very narrow prefix.
- Bind the `GET` method if only for downloading.
- Disallow write/delete via the download URL.
- Restrict `Content-Disposition` or response overrides if supported.
- Support revoking/rotating signing keys or revoking access via policy when needed.
- Do not log query strings containing signatures.
- Do not send the URL through analytics or error reporting.
- Do not leak the URL in `Referer` to external pages.

### Signed URLs can be shared

A recipient can copy the URL and send it to someone else. Checking authorization when issuing the URL does not by itself guarantee the final downloader is still an authorized user.

If the data is highly sensitive, consider proxying downloads through the backend, very short lifetimes, per-request session checks, or per-user authorization mechanisms.

### Referrer-Policy for signed URLs

If a page navigates to a signed URL, configure a strict referrer policy for the page or link:

    Referrer-Policy: no-referrer

Or:

    <a href="SIGNED_URL" referrerpolicy="no-referrer">
      Download file
    </a>

Do not place signed URLs on pages with unnecessary third-party scripts. `Referrer-Policy` reduces one leak path; it does not prevent browser history, proxy logs, or users copying the URL.

## 9. Downloads with Fetch, CORS, and credentials

### Same-origin Fetch

Example:

    const response = await fetch("/api/files/123/download", {
      credentials: "same-origin"
    });

    if (!response.ok) {
      throw new Error("Download failed");
    }

    const blob = await response.blob();

Same-origin cookies are sent according to browser policy. The server must still authenticate the session and check file permissions.

### Cross-origin Fetch

If JavaScript uses Fetch to read a file from another origin, the browser applies CORS. The server must return an appropriate CORS policy.

For credentialed cross-origin Fetch:

- The client uses `credentials: "include"`.
- The server returns `Access-Control-Allow-Origin` set to a specific origin.
- The server returns `Access-Control-Allow-Credentials: true`.
- Cookies remain subject to `SameSite`, `Secure`, and third-party cookie policies.
- Never use `Access-Control-Allow-Origin: *` with credentials.

Example:

    fetch("https://files.example.test/download/123", {
      credentials: "include"
    });

### Navigation downloads differ from Fetch

A navigation link to a cross-origin file is not the same mechanism as JavaScript Fetch reading a response. CORS primarily governs whether scripts can read responses via Fetch/XHR; it is not authorization and does not replace server policy.

With cross-origin anchors, the `download` attribute may be ignored by the browser. The destination server should return `Content-Disposition: attachment` if it wants the browser to handle it as a download.

### Authorization header

Fetch can set an `Authorization` header:

    fetch("/api/files/123/download", {
      headers: {
        Authorization: "Bearer " + accessToken
      }
    });

Normal anchors do not let JavaScript arbitrarily attach an `Authorization` header. If downloading with a bearer token is needed, you can use Fetch then Blob for moderately sized files, or design a BFF/session/short-lived signed URL for large files.

Do not put long-lived bearer tokens into query strings just to make an anchor download work.

### Exposing Content-Disposition

If a cross-origin Fetch needs to read the filename from `Content-Disposition`, the server must expose the header:

    Access-Control-Expose-Headers: Content-Disposition

Without exposing it, JavaScript may not be able to read that header even though the browser received the response. Handle CORS for the actual request and preflight if custom headers are present.

## 10. Large file downloads, Range requests, and memory

### Avoid Blob for very large files if JavaScript processing is unnecessary

`response.blob()` typically builds a Blob from the entire response. For large files, the browser may have to hold substantial data in memory or temporary storage.

Prefer native navigation/download endpoints when:

- The file is large.
- Client-side transformation of the content is not needed.
- The server can authenticate via cookies/session or signed URLs.
- You want the browser to manage download UI and resume capabilities where supported.

### Range requests

Browsers or download managers can send `Range` requests to retrieve portions of a file:

    Range: bytes=0-1048575

The server may respond with:

    HTTP/1.1 206 Partial Content
    Accept-Ranges: bytes
    Content-Range: bytes 0-1048575/5000000

If the endpoint requires authentication, every `Range` request must enforce the same authentication and authorization. Do not let subsequent part requests bypass permission checks simply because the first request was authenticated.

### Cache control and validators

`ETag`, `Last-Modified`, and `If-Range` support caching/partial downloads. For private files:

    Cache-Control: private, no-store

Practical policy must balance resume capability, performance, and sensitivity. Never let a shared cache serve user A's file to user B because the cache key lacks session/authorization context.

### Content-Length and limits

`Content-Length` can help display expected file size, but it is not always present or trustworthy in every flow. The server must enforce file size limits by policy rather than relying solely on client-side checks.

## 11. Server-side filenames and content types

The server should maintain verified metadata for files:

- Internal storage key.
- Determined MIME type.
- Allowed extension.
- Size.
- Hash or checksum if needed.
- Owner/tenant.
- Scan status.
- Access permissions and retention.

Never use a filename from a request as a storage path. Display names and storage keys should be kept separate.

### MIME detection

A file identification workflow may include:

1. Checking the extension against an allowlist.
2. Checking magic bytes/file signatures.
3. Parsing with an appropriate library for complex formats.
4. Checking size and structure.
5. Scanning for malware or sandboxing if needed.
6. Saving the verified metadata.

Magic bytes alone are also insufficient to prove a file is completely safe; some formats can contain active payloads or parser exploits.

### Compressed files

ZIP/TAR archives can contain:

- Path traversal upon extraction.
- Very large files after decompression.
- Many small entries causing resource exhaustion.
- Nested archives.
- Symlinks or special metadata.

Browser downloads do not automatically resolve risks when users or applications extract archives. If the backend processes archives, limit entry count, total decompressed size, nesting depth, and post-canonicalization paths.

## 12. HTML, SVG, PDF, and active content

### HTML and SVG

HTML/SVG can contain scripts, event handlers, external resources, and navigation. If an untrusted file is served inline on the application origin, that content may interact with the browser under the origin's privileges depending on how it is served.

Countermeasures:

- Use `Content-Disposition: attachment` if only downloading is required.
- Do not serve untrusted HTML/SVG inline on an origin containing session cookies.
- If preview is required, use an isolated origin/site and sandboxing.
- Set the exact `Content-Type`.
- Use an appropriate CSP for the preview origin.
- Never insert file contents into the main application's DOM using `innerHTML`.

### PDF

Browser PDF viewers have their own sandboxes and behaviors depending on the browser. Never assume every PDF is harmless; PDFs can contain links, forms, actions, or parser/viewer exploits.

For untrusted PDFs:

- Verify the source and download permissions.
- Consider scanning.
- Do not automatically render inline if the threat model disallows it.
- Keep browsers/viewers updated.
- Do not rely on the `.pdf` extension.

### Office files and executables

Macro-enabled office documents, script files, installers, and executables carry higher risk. Never automatically download or open them merely because the server returned status 200.

Display the file type and source clearly. Respect browser and OS warnings. Do not try to bypass SmartScreen/Safe Browsing or device management policies.

## 13. Downloads in iframes and sandboxes

An iframe `sandbox` can restrict downloads initiated from within the frame. Example:

    <iframe
      src="https://preview.example.test/"
      sandbox="allow-scripts"
      title="File preview">
    </iframe>

Without `allow-downloads`, downloads from a sandboxed frame may be blocked under sandbox flags. Only add `allow-downloads` if the frame genuinely needs to download files and the content/source has been evaluated.

Do not mechanically grant `allow-scripts` and `allow-same-origin` together for untrusted content. That combination can substantially weaken the sandbox when the frame shares the parent's origin.

### CSP sandbox

CSP `sandbox` can apply sandbox restrictions to a document. If downloads must be allowed, consider the `allow-downloads` token per policy and browser support. Do not use a sandbox as a substitute for authorization or malware scanning.

## 14. Automatic downloads and drive-by downloads

A drive-by download is a scenario where a page attempts to download unexpected files or pressures the user into opening a file.

Modern browsers may:

- Require user activation.
- Limit multiple automatic downloads.
- Display prompts or warnings.
- Block downloads from sandboxed iframes.
- Warn on suspicious sources or files.
- Apply enterprise-managed policies.

Applications should:

- Initiate downloads only after an explicit user action.
- Display the filename and file type before downloading when appropriate.
- Not automatically download multiple files on page load.
- Not use popups/redirects to bypass warnings.
- Not pressure users into opening files.
- Provide a way to cancel or go back.

Do not rely on browser warnings as the sole layer of defense. The server must still validate permissions and files.

## 15. Redirects, Referrer, and URL leakage in downloads

Download URLs may contain signed tokens or temporary codes. These URLs can appear in logs, history, and referrers.

### Redirect chains

Example:

    /download/123
         |
         v
    302 Location: https://storage.example.test/file?signature=...
         |
         v
    File response

Checks:

- Redirect only to configured hosts.
- Do not accept arbitrary destination URLs from query parameters.
- Do not forward `Authorization` headers or tokens to untrusted origins.
- Signed URLs must have short TTLs and narrow scopes.
- Query strings containing signatures must be redacted from logs.
- `Referrer-Policy` must prevent sending sensitive URLs to other resources.

### Referrer-Policy

For pages downloading files with signed URLs:

    Referrer-Policy: no-referrer

This policy reduces the browser sending the source page URL in `Referer`. It does not remove the URL from history, access logs, proxies, or the clipboard.

### Do not allow open redirects

Do not let arbitrary `next`/`url`/`redirect` parameters control `Location` to any domain. Use route keys or an exact origin allowlist. This is especially important if download URLs contain capabilities.

## 16. Caching and private data

Personal files, financial reports, or profile records need clear cache policies.

Example private response:

    Cache-Control: private, no-store
    Pragma: no-cache

`no-store` instructs HTTP caches not to store the response per HTTP caching semantics. It does not delete already-downloaded files from the user's device and does not clear logs.

If allowing private caching to support resume or performance, clearly determine:

- Who can reuse the cache.
- Whether the cache key depends on identity/authorization.
- Whether the file contains sensitive data.
- Whether old caches remain accessible after permissions are revoked.
- Whether browsers and intermediaries honor the intended policy.

Do not use a public shared cache for personalized files unless user and tenant isolation is guaranteed.

## 17. Reference header set for downloads

Example of a verified PDF file meant to be downloaded:

    Content-Type: application/pdf
    Content-Disposition: attachment; filename="report.pdf"
    X-Content-Type-Options: nosniff
    Cache-Control: private, no-store
    Referrer-Policy: no-referrer

Example of an unknown MIME or untrusted file:

    Content-Type: application/octet-stream
    Content-Disposition: attachment; filename="download.bin"
    X-Content-Type-Options: nosniff
    Cache-Control: private, no-store
    Referrer-Policy: no-referrer

These are reference templates. Choose the `Content-Type` matching the verified file; `application/octet-stream` does not replace scanning or validation.

If a cross-origin endpoint needs JavaScript to read `Content-Disposition`:

    Access-Control-Expose-Headers: Content-Disposition

If the endpoint needs credentialed CORS, configure the specific origin and `Access-Control-Allow-Credentials` appropriately. CORS does not replace authorization.

## 18. Testing browser downloads with DevTools

Test in local/staging with dummy files and test accounts. Do not download real executables or malicious documents onto work devices.

### Step 1 — Inspect the response

1. Open DevTools → Network.
2. Click the file download button.
3. Select the download request.
4. Inspect URL, method, status, and redirect chain.
5. Inspect `Content-Type`, `Content-Disposition`, `Content-Length`, and `Cache-Control`.
6. Confirm no tokens or PII are in the URL outside a controlled design.

### Step 2 — Check authorization

1. Download the file as authorized user A.
2. Try the same URL as unauthorized user B.
3. Try changing the document ID.
4. Try the request without a session/token.
5. Confirm the server rejects invalid cases.

### Step 3 — Test filenames

Use test filenames containing:

- Slashes/backslashes.
- CR/LF or control characters.
- Unicode and bidi characters.
- Very long names.
- Multiple extensions.
- OS-reserved names.

Confirm the server generates a safe filename and prevents header injection or path traversal.

### Step 4 — Test Fetch and Blob URLs

1. Download a small file via Fetch.
2. Check `response.ok` before reading the Blob.
3. Create an object URL and trigger the download from a user action.
4. Verify the Blob URL is revoked after the browser begins handling it.
5. Run repeatedly and observe memory to detect leaked object URLs.

### Step 5 — Test CORS

1. Call the download via Fetch from another origin in staging.
2. Check preflight if `Authorization`/custom headers are present.
3. Confirm ACAO matches the allowed origin.
4. Check credentials if using cookies.
5. Confirm `Content-Disposition` is exposed if JavaScript needs to read it.
6. Test native link navigation separately to distinguish it from Fetch.

### Step 6 — Test sandboxes and active content

1. Embed a test preview in a sandboxed iframe.
2. Try downloading without `allow-downloads`.
3. Enable `allow-downloads` in tests only if the use case requires it.
4. Confirm untrusted HTML/SVG files do not execute in the main application origin.
5. Check how the browser handles `attachment` versus `inline` differently.

### Test matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| Same-origin link | Endpoint returns attachment | Browser downloads per policy |
| Download attribute | Same-origin URL | Browser may use suggested filename |
| Cross-origin link | Server lacks attachment | `download` attribute may be ignored |
| Cross-origin attachment | Server returns `Content-Disposition: attachment` | Browser handles per header |
| Unauthorized | No session/token | Server rejects |
| IDOR | Change document ID to another user's file | Server rejects |
| Filename traversal | Name contains `../` or slash | Filename sanitized, storage path unchanged |
| Header injection | Filename contains CR/LF | Server/framework rejects or strips characters |
| MIME mismatch | Extension and bytes do not match | Server detects or handles per policy |
| nosniff | Response includes header | Browser applies supported nosniff rules |
| Untrusted HTML/SVG | Preview requested | Not rendered on origin holding session |
| Blob URL | Download test Blob | Object URL revoked after use |
| Large file | Download via native navigation | No need to hold entire file in JS memory |
| Range request | Download per byte range | Each request remains authorized |
| Expired signed URL | Use URL after TTL | Storage/CDN rejects |
| Wrong object signed URL | Change object key | Signature invalid |
| Referrer | Download from page with `no-referrer` | `Referer` not sent |
| Private cache | User-specific file | Not stored in shared cache |
| Sandbox download | Frame lacks `allow-downloads` | Browser blocks per sandbox policy |
| Automatic download | Triggered on page load | Browser may block; app requires user action |

## 19. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `download` attribute is always obeyed | Browser may ignore by origin/policy | Use `Content-Disposition` on server |
| Thinking `attachment` makes a file safe | File can still be dangerous when opened | Validate, scan, and isolate active content |
| Trusting client-sent extensions | File masquerades as another type | Check bytes and parse against allowlist |
| Putting raw filenames in headers | Header injection or misleading names | Sanitize and use safe header APIs |
| Checking permissions only on the button page | Endpoint can be called directly | Enforce authorization on every download request |
| Using UUIDs instead of authorization | IDOR still exists | Check object-level permissions |
| Putting bearer tokens in query strings for anchors | Token leaks via logs/history/referrer | Session/BFF or short-lived signed URLs |
| Using Blob for multi-GB files | Consumes memory and may crash tabs | Native download endpoint |
| Not revoking Blob URLs | Retains unnecessary resources | Call `URL.revokeObjectURL()` |
| Treating CORS as authorization | Non-browser clients can still call API | Authenticate and authorize on server |
| Using wildcard credentialed CORS | Browser rejects response and policy is overly broad | Specific origin and proper ACAC |
| Serving uploaded HTML inline on same origin | XSS or access to application data | `attachment` or isolated origin/site |
| Relying on `nosniff` to scan malware | Malicious file can still be downloaded/opened | Separate scanning and validation |
| Authorizing only the first Range request | Subsequent requests may leak bytes | Authorize every request/range |
| Logging signed URLs | Capability URL exposed | Redact query strings at CDN/proxy/APM |
| Letting iframes download freely | Embedded content can force downloads | Sandbox and grant `allow-downloads` only when needed |
| Auto-downloading multiple files on page load | Drive-by download and blocked by browser | User action and explicit confirmation |

## 20. Reinforcement questions

**Question 1.** What does `Content-Disposition: attachment` do?

**Answer:** Instructs the browser to treat the response as an attachment to download rather than displaying inline where applicable. It does not authenticate permissions and does not sanitize the file.

**Question 2.** Does the `download` attribute work with all cross-origin URLs?

**Answer:** No. Browsers restrict this attribute; for cross-origin URLs, the server typically needs to return `Content-Disposition: attachment`.

**Question 3.** Why should user-supplied filenames not be trusted?

**Answer:** Filenames can contain path separators, CR/LF, control characters, Unicode bidi, or spoofed extensions. The server must generate a safe name.

**Question 4.** Does `X-Content-Type-Options: nosniff` replace antivirus?

**Answer:** No. It reduces certain MIME sniffing behaviors, does not scan content, and does not guarantee a file is safe.

**Question 5.** When should Fetch then Blob be used?

**Answer:** When a custom `Authorization` header or client-side response processing is needed and the file size is appropriate. For large files, native downloads are usually more memory-efficient.

**Question 6.** Why do signed URLs need a short TTL?

**Answer:** The URL acts as a bearer capability; anyone holding the URL can use it within the signed scope and window. A short TTL limits abuse duration if the URL leaks.

**Question 7.** Does CORS protect download endpoints?

**Answer:** No. CORS governs whether JavaScript can read cross-origin responses; the endpoint must still perform authentication and authorization.

**Question 8.** Why must every Range request be authorized?

**Answer:** Each `Range` is a request that can retrieve bytes. Subsequent requests must not bypass permissions just because the initial request was authenticated.

**Question 9.** Does `attachment` protect HTML files from XSS?

**Answer:** It requests a download instead of inline rendering, though the file can be opened later. For untrusted active content, isolate origins and validate content.

**Question 10.** How should Blob URLs be handled?

**Answer:** Create when needed, use for the download, and revoke after the browser begins handling it to free resources.

## 21. Summary

Browser downloads can start from an anchor, `Content-Disposition`, Fetch/Blob, or an object URL. For most server-provided files, native download endpoints are simpler and save memory. The `download` attribute is only a hint, especially restricted cross-origin; `Content-Disposition` is the server-side instruction for browsers to handle `attachment` or `inline`.

The server must authenticate and authorize every file, never relying on hard-to-guess URLs. Filenames, extensions, and MIME types all need verification; use safe `Content-Disposition`, accurate `Content-Type`, and `X-Content-Type-Options: nosniff` as a supporting layer. Untrusted HTML, SVG, and active formats should be downloaded as `attachment` or served from an isolated origin/site.

With Fetch/Blob, check `response.ok`, handle CORS and credentials properly, and revoke Blob URLs. For large files, prefer native downloads and protect every `Range` request. Signed URLs are bearer capabilities so they need short TTLs, narrow scopes, and redaction. Combine `Referrer-Policy`, `Cache-Control`, sandboxing, automatic download restrictions, and authorization testing to secure the entire flow.

## References

1. [WHATWG — HTML Standard: Links and downloads](https://html.spec.whatwg.org/multipage/links.html): `download` attribute and download algorithm.
2. [RFC 6266 — Content-Disposition in HTTP](https://www.rfc-editor.org/rfc/rfc6266): `attachment`, `inline`, `filename`, and `filename*`.
3. [MDN — Content-Disposition](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Disposition): how browsers handle response disposition.
4. [MDN — HTMLAnchorElement.download](https://developer.mozilla.org/en-US/docs/Web/API/HTMLAnchorElement/download): limitations and behavior of the `download` attribute.
5. [MDN — URL.createObjectURL()](https://developer.mozilla.org/en-US/docs/Web/API/URL/createObjectURL_static): creating an object URL from a Blob.
6. [MDN — URL.revokeObjectURL()](https://developer.mozilla.org/en-US/docs/Web/API/URL/revokeObjectURL_static): releasing an object URL.
7. [MDN — X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options): reducing MIME sniffing in supported contexts.
8. [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): checking file types, storage, and handling untrusted content.
