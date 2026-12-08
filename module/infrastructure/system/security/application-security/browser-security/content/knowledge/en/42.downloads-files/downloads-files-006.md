# File origin

## 1. What is file origin?

**File origin** is how the browser determines the security boundary for content opened from a file URL, typically taking the form `file:///...`. This topic also relates to the origin of content created from file downloads, `blob:` URLs, `data:` URLs, and documents embedded in iframes.

For HTTP(S) web pages, an origin is typically the tuple **scheme + host + port**—for example, `https://app.example.com:443`. Browsers use origins to enforce the Same-Origin Policy (SOP), governing JavaScript resource reads, cross-frame DOM access, and certain storage permissions.

A file on disk does not automatically inherit the HTTP origin of the page that downloaded it. When a user opens a downloaded HTML file, the browser handles it under the `file:` scheme and the browser's local-file policy. Browsers do not share uniform compatibility behavior for `file:` origins; you should never rely on two files in the same directory being treated as same-origin.

The key takeaway is that **a file path is not a trusted origin**. Never use `file://` to share data across pages, never broadly open CORS to `Origin: null`, and never treat downloaded files as passive data merely because they sit on the user's machine. HTML, SVG, XML, or files with active content can run code when opened or previewed.

This lesson explains file origins, the relationship between file downloads and browser origins, special schemes, CORS with opaque origins, MIME/download headers, Blob URLs, file previews, and safe testing.

### Learning outcomes

After this lesson, learners can:

1. Explain the HTTP(S) origin tuple and the difference between origin and site.
2. Describe the limitations and cross-browser differences of `file:` origins.
3. Distinguish the origin of a downloading page from the origin of a file when opened.
4. Explain why `Origin: null` does not represent a single trusted origin.
5. Distinguish the origins of `blob:`, `data:`, `about:blank`, and sandboxed iframes.
6. Configure appropriate `Content-Disposition`, `Content-Type`, and `X-Content-Type-Options`.
7. Avoid executing untrusted HTML/SVG within the application origin.
8. Create and revoke Blob URLs with proper lifecycles.
9. Handle uploaded files using the File API without assuming arbitrary filesystem read access.
10. Test file origins and download flows in target browsers.

## 2. Web and file origins

### 2.1. Origin tuple

For ordinary web URLs, the origin is defined by scheme, host, and port:

| URL | Origin |
| --- | --- |
| `https://app.example.com/profile` | `https://app.example.com` |
| `https://app.example.com:8443/a` | `https://app.example.com:8443` |
| `http://app.example.com` | `http://app.example.com` |
| `https://app.example.com:443` | `https://app.example.com` |

Path, query, and fragment are not part of the origin tuple. Two pages with different paths sharing scheme/host/port remain same-origin.

### 2.2. Origin differs from site

Origin and site are two distinct concepts. Origin considers scheme, host, and port. Site in policies like `SameSite` cookies is typically based on scheme and registrable domain (plus public suffix rules). For example, `https://app.example.com` and `https://api.example.com` have different origins yet usually share the same schemeful site.

Never use same-site status to infer that JavaScript can read responses or DOM. SOP still applies per origin.

### 2.3. File URLs are not ordinary web tuples

A file URL usually looks like:

```text
file:///Users/alice/Downloads/report.html
file:///C:/Users/Alice/Downloads/report.html
file://server/share/report.html
```

There is no equivalent standard web host/port for all file URLs. The origin algorithm for the `file:` scheme has implementation-defined parts; browsers may apply proprietary policies restricting local file access.

Many modern browsers treat file documents as opaque origins in many contexts. Some legacy compatibility behaviors may permit interaction between files in the same directory or area in specific ways. This behavior can change by browser, version, configuration, and platform.

Therefore:

- Never assume two files in the same directory are same-origin.
- Never assume two files in different directories are isolated identically across all browsers.
- Never use local files as an authentication or authorization mechanism.
- Never design file access permissions for all browsers based on test results from a single browser.
- When data exchange between pages and resources is needed, use a controlled HTTP(S) origin or a user-consented file picker mechanism.

### 2.4. Opaque origin

An opaque origin is a unique origin not represented by a standard scheme/host/port tuple. When serialized in certain APIs/headers, an opaque origin is usually represented as the string `null`. That string is not a domain name or an allowlistable origin like `https://app.example.com`.

Opaque origins are used in contexts needing document isolation, such as `data:` URLs and sandboxed documents lacking `allow-same-origin`. Never deduce that two opaque origins sharing the serialized string `null` are same-origin; each opaque origin is a distinct identity.

## 3. How do browsers handle file://?

### 3.1. Opening local files

When a user opens an HTML file in a browser, the URL usually begins with `file:///`. The browser renders content under its local-file policy. That page does not become `https://app.example.com` simply because the file was once downloaded from that website.

For example, a user downloads `report.html` from an application and opens it by double-clicking. The browser opens a local file URL. Cookies for `app.example.com` do not automatically become cookies for `file:`; JavaScript inside the file also receives no arbitrary access to the downloading website's cookies or storage.

### 3.2. Local file access is restricted

Browsers typically restrict an HTML file from reading other files or accessing the filesystem arbitrarily. Exact limits vary by browser and API. A `file:` page has no blanket permission to read arbitrary files in Downloads, Documents, or on disk.

Some APIs let users explicitly select files or folders, such as `<input type="file">` or the File System Access API in supporting browsers. This access is gated by explicit user action/permission and must be handled safely; it does not mean the page can read the entire filesystem.

### 3.3. Do not run web apps by opening index.html from disk

If an application needs the Fetch API, JavaScript modules, workers, CORS, or service workers, opening `index.html` directly from `file:` can fail due to local-file origins and browser policies. Run a development server on `http://localhost` or an appropriate local HTTPS origin. Never disable browser security flags just to make a lab work.

## 4. Origin of downloaded files

### 4.1. Downloads do not inherit the calling page's origin

Suppose a user on `https://app.example.com` clicks Download and receives `invoice.pdf`. The download response is returned by the server over HTTP(S), but once saved to disk and opened later, the file is handled according to its file type and opening environment. It does not retain the `https://app.example.com` origin like a document running inside the page.

Downloading is an action of receiving bytes. The request/response origin during download, the file's location on the filesystem, and the document's origin when opened are three distinct concepts.

### 4.2. Content-Disposition attachment

The server can ask the browser to download a file instead of rendering inline:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

`Content-Disposition: attachment` directs the browser to handle the response as a download. It does not guarantee the file is harmless, does not force the OS to open it with a safe application, and does not prevent users from opening the file after downloading.

The `download` attribute on an anchor tag is a browser hint, not a security boundary; behavior can vary for cross-origin URLs. For server downloads, configure `Content-Disposition: attachment` on the response. If inline rendering is desired, use `inline` or omit attachment depending on response type. For user-uploaded files or untrusted content, avoid inline active content on the application's main origin.

### 4.3. Filenames and header injection

User-supplied filenames must not be inserted directly into headers. Strip CR/LF, control characters, path separators, and strings capable of breaking header syntax. Use libraries/frameworks supporting `Content-Disposition` and standard `filename`/`filename*` encoding.

Example showing a server-normalized filename:

```http
Content-Disposition: attachment; filename="report-2026.pdf"; filename*=UTF-8''report-2026.pdf
```

Do not trust extensions or MIME types declared on client uploads. The server must generate internal storage filenames and enforce separate download policies.

## 5. Special schemes and their origins

### 5.1. blob: URLs

A `blob:` URL is created from a Blob or MediaSource, typically via `URL.createObjectURL()`. The origin of a normal blob URL is tied to the origin of the environment that created it. For instance, if `https://app.example.com` creates a blob URL, the blob document typically carries that application's origin.

If a Blob URL is created inside an opaque-origin context, the URL may serialize with `null` as its origin part. That still does not make all `blob:null` URLs share the same origin; the creator source and opaque origin identity still matter.

This is crucial: a Blob URL is not an automatic sandbox. If an application creates a Blob with MIME `text/html` from untrusted content and navigates the browser to that blob URL, scripts in the HTML can execute with the origin of the page that created the Blob.

### 5.2. data: URLs

A `data:` URL embeds content directly inside the URL. Documents loaded from `data:` typically receive an opaque origin. Do not use `data:` as a mechanism to share same-origin access or bypass CORS.

### 5.3. about:blank

An initial `about:blank` document created from a browsing context can inherit the creator/opener's origin per HTML rules. Therefore, `about:blank` does not automatically have an opaque origin in every situation.

When opening a new window via `window.open()` and writing content into the document, evaluate opener relationships, `noopener`, and whether the data is untrusted. Never treat `about:blank` as content isolation.

### 5.4. iframe srcdoc and sandbox

`srcdoc` typically creates a document inheriting the parent's origin. When an iframe has `sandbox` without `allow-same-origin`, the document is assigned an opaque origin.

```html
<iframe
  sandbox
  referrerpolicy="no-referrer"
  srcdoc="<p>Untrusted preview text</p>">
</iframe>
```

Do not add `allow-scripts` if the preview does not need to run scripts. Especially avoid combining `allow-scripts` and `allow-same-origin` for same-origin content, because that content may be able to strip the sandbox in certain configurations.

## 6. Origin null and CORS

### 6.1. Why can Origin be null?

Some requests carry `Origin: null` when issued from an opaque-origin context, such as certain `file:` documents, `data:` documents, or sandboxed iframes. Exact header behavior depends on request type and browser.

`null` is the serialization of an opaque origin, not the origin of a domain named "null". Many unrelated pages can all serialize to `null`.

### 6.2. Do not broadly allowlist Origin: null

Dangerous configuration:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

If a server returns these headers for all `Origin: null` requests, many untrusted opaque-origin documents could be allowed to read credentialed responses under browser conditions. Never use `null` as a wildcard substitute for a specific origin.

Support opaque origins only if there is an explicitly evaluated use case, the request-originating context is controlled, and credential/cookie limitations are understood. In most web apps, there is no need to let `file:` pages call authenticated APIs.

### 6.3. CORS does not grant filesystem permissions

Adding `Access-Control-Allow-Origin` does not turn a website into an app permitted to read local files. CORS controls whether JavaScript can read cross-origin responses; it does not grant permission to read paths on disk, bypass file pickers, or replace the browser permission model.

### 6.4. Do not use fetch file:// to read local files

A web page cannot arbitrarily call:

```js
fetch("file:///C:/Users/Alice/Documents/private.txt");
```

and expect to read file contents. Browsers restrict these requests under local-file security policies. When users need to choose files, use file inputs or browser-supported picker APIs and process only files explicitly authorized by the user.

## 7. MIME types, sniffing, and how browsers handle files

### 7.1. Content-Type must reflect bytes

`Content-Type` tells the browser the media type of the response. Examples:

| Content | Common MIME type |
| --- | --- |
| PDF | `application/pdf` |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| Plain text | `text/plain; charset=utf-8` |
| HTML | `text/html; charset=utf-8` |
| SVG | `image/svg+xml` |
| JSON | `application/json` |
| Generic binary download | `application/octet-stream` |

MIME types should be determined from server-verified content types, not solely from extensions or `Content-Type` sent by browsers on upload.

### 7.2. X-Content-Type-Options: nosniff

```http
X-Content-Type-Options: nosniff
```

`nosniff` instructs the browser not to sniff MIME types in defined contexts, especially when loading scripts/styles. It helps prevent certain cases where the browser interprets content in a dangerous way differing from the server-declared MIME.

`nosniff` is not an antivirus, does not validate files, does not stop users from opening files with desktop apps, and does not replace `Content-Disposition: attachment`.

### 7.3. HTML and SVG are active content

HTML and SVG can contain scripts, event handlers, external resources, or navigation. SVG can also be rendered in the browser and carry an active context depending on how it is embedded. Never treat `.html` or `.svg` as passive images/documents.

If files are user-supplied, avoid serving active content on origins holding session cookies or same-origin APIs. Use attachment downloads or host on a separate origin/site lacking application credentials.

### 7.4. Extensions do not prove format

A file named `invoice.pdf` can contain HTML or arbitrary bytes. A `.txt` extension also does not guarantee markup-free content if the server serves it with an active MIME. Verify file signatures/content, limit sizes, use safe parsers, and decide MIME/extensions on the server.

## 8. Serving file downloads safely

### 8.1. Decouple download endpoints from file access paths

Clients should request a resource ID or short-lived opaque download token. The server authenticates the session, checks file ownership, and maps the ID to an internal storage path. Never accept arbitrary filesystem paths from query parameters like `?path=../../private/...`.

### 8.2. Express example serving a private file

```js
app.get("/downloads/:fileId", requireSession, async (req, res, next) => {
  try {
    const file = await findFileById(req.params.fileId);

    if (!file || file.ownerId !== req.user.id) {
      return res.sendStatus(404);
    }

    res.set({
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff"
    });

    res.download(file.storagePath, file.safeDownloadName, error => {
      if (error && !res.headersSent) next(error);
    });
  } catch (error) {
    next(error);
  }
});
```

`requireSession` authenticates the user; `findFileById` only looks up metadata; `ownerId` is verified before reading the file. `storagePath` and `safeDownloadName` must be managed by the server, never taken directly from unvalidated request paths or filenames.

### 8.3. Signed download URLs

Signed URLs can permit file downloads without session cookies for a short period. That URL is a bearer credential: anyone holding the URL can use it within the granted scope and window. Therefore:

- Use HTTPS and short expiry.
- Bind the URL to the file, method, and necessary scope.
- Do not place signed URLs into analytics or unredacted logs.
- Do not use long-lived URLs for sensitive files.
- Support revoke/rotate mechanisms if the platform provides them.
- Do not treat signed URLs as secret if sent over insecure chat/email.

### 8.4. Filenames and path traversal

Never concatenate user-sent filenames into filesystem paths. Store files using random IDs or server-generated keys, keeping the original name as sanitized metadata. When returning downloads, generate a separate display filename and strip path separators, control characters, CR/LF, and disallowed extensions.

## 9. Blob URLs: origin of browser-generated content

### 9.1. Creating Blob URLs for file downloads

Blob URLs are useful when the application generates files from in-memory data, such as CSV exports or reports. URLs are created via `URL.createObjectURL()` and must be revoked when no longer needed.

```js
function downloadTextFile(text, filename) {
  const blob = new Blob([text], {
    type: "text/plain;charset=utf-8"
  });

  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = objectUrl;
  link.download = filename;
  link.hidden = true;

  document.body.append(link);
  link.click();
  link.remove();

  // Keep the URL long enough for the browser to start downloading, then revoke.
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}
```

Filenames should be normalized by the application before setting `download`. Do not put sensitive content into a Blob unnecessarily; Blob URLs live in the browser context and can be used by code with access to that URL.

### 9.2. Revoking object URLs

Every call to `URL.createObjectURL()` creates a new URL reference. When the file no longer needs preview or download, call `URL.revokeObjectURL(url)`. Do not revoke before the browser starts reading the file, yet do not keep URLs alive indefinitely in the application.

If the URL is used in an `<img>`, `<iframe>`, or media element, revoke only after the element no longer needs the resource. Revoking a URL does not delete any original file on disk; a Blob URL is only a handle to in-browser data.

### 9.3. Blob URLs are not isolated origins

Anti-pattern example:

```js
const untrustedHtml = getUserSuppliedHtml();
const blob = new Blob([untrustedHtml], {
  type: "text/html"
});

const url = URL.createObjectURL(blob);
window.open(url, "_blank");
```

If an application page creates an HTML Blob and opens the Blob URL, the document usually inherits the creator's origin. Scripts in untrusted content can run in the application's security context. Starting with `blob:` does not make it a sandbox.

Never use application-created Blob URLs to execute untrusted HTML/SVG. If only downloading is needed, set an appropriate MIME type and use a download flow. If preview is needed, use text rendering or a separate sandbox/origin.

## 10. Previewing untrusted files

### 10.1. Displaying content as text

If the goal is letting users view source or text content, render using `textContent` or `<pre>` instead of assigning untrusted strings to `innerHTML`.

```js
function showTextPreview(container, fileText) {
  const pre = document.createElement("pre");
  pre.textContent = fileText;
  container.replaceChildren(pre);
}
```

`textContent` treats data as text. Using `innerHTML` allows content like `<img onerror=...>` or `<script>` to become active markup depending on context.

### 10.2. Sandboxed iframes for HTML preview

When untrusted HTML must be displayed, use a sandboxed iframe with minimal permissions. If only viewing static markup as a document is needed, grant neither scripts nor same-origin:

```html
<iframe
  sandbox
  referrerpolicy="no-referrer"
  title="Untrusted document preview">
</iframe>
```

Example inserting escaped content as text in `srcdoc`:

```js
function escapeHtml(value) {
  return value.replace(/[&<>"']/g, character => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function renderUntrustedTextInFrame(frame, value) {
  frame.setAttribute("sandbox", "");
  frame.referrerPolicy = "no-referrer";
  frame.srcdoc = "<!doctype html><meta charset='utf-8'><pre>" +
    escapeHtml(value) +
    "</pre>";
}
```

Sandboxing without `allow-same-origin` gives the frame an opaque origin; do not grant `allow-scripts` unless necessary. If interactive HTML preview is needed, evaluate the threat model and sandbox permissions separately. Never combine `allow-scripts` with `allow-same-origin` for same-origin content.

### 10.3. Separate origin for user-uploaded content

If the product must serve user-uploaded HTML/SVG or active documents, host them on a separate origin without session cookies and without internal API access. For example, host the app at `app.example.com` and untrusted files on a separate controlled site/domain like `usercontent-example.net`.

Using a separate registrable domain provides a stronger boundary than a same-site subdomain under some cookie/`SameSite` models. Never set application session cookies on a parent domain shared with the untrusted content host. Configure CORS so the content host cannot access private APIs.

### 10.4. CSP is an additional layer

CSP can restrict scripts, network access, frames, and navigation in server-served responses. For example, an isolated viewer might use a strict policy tailored to its functionality:

```http
Content-Security-Policy: default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'; sandbox
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
```

This is only an example requiring tuning per viewer. Notably, the HTTP response `CSP` header from a download is not necessarily saved as metadata and reapplied when a user later opens the local file. Do not rely on the download response's CSP header to protect a file once opened from disk; isolate the origin/viewer from the start.

## 11. File API and read permissions for user-selected files

### 11.1. File objects do not change page origin

When a user selects a file via `<input type="file">`, the browser provides a `File` object to the page. The `File` object is data selected by the user; the document retains the application's origin. Reading a `File` object does not turn the file into a same-origin document or grant permission to read other files in the same directory.

```html
<label>
  Choose document
  <input id="file-input" type="file" accept=".txt,.csv,application/pdf">
</label>
<pre id="file-info"></pre>
```

```js
const input = document.querySelector("#file-input");
const output = document.querySelector("#file-info");

input.addEventListener("change", () => {
  const file = input.files?.[0];
  if (!file) return;

  output.textContent = JSON.stringify({
    name: file.name,
    size: file.size,
    type: file.type,
    lastModified: file.lastModified
  }, null, 2);
});
```

Do not display absolute local paths. `file.name`, `file.type`, and browser/client-supplied metadata are all untrusted input.

### 11.2. Reading user-selected files

```js
async function readSelectedTextFile(file) {
  if (file.size > 2 * 1024 * 1024) {
    throw new Error("File exceeds the 2 MB limit.");
  }

  return file.text();
}

input.addEventListener("change", async () => {
  const file = input.files?.[0];
  if (!file) return;

  try {
    const text = await readSelectedTextFile(file);
    showTextPreview(output, text);
  } catch {
    output.textContent = "Unable to read the selected file.";
  }
});
```

Check size before reading an entire file into memory. For large files, use streams or chunked processing if APIs and formats permit. Never use `accept` as a verification mechanism; it is only a file picker hint.

### 11.3. Uploading files

```js
async function uploadSelectedFile(file) {
  const formData = new FormData();
  formData.append("document", file, file.name);

  const response = await fetch("/api/documents", {
    method: "POST",
    credentials: "same-origin",
    body: formData
  });

  if (!response.ok) {
    throw new Error("Upload failed.");
  }

  return response.json();
}
```

The server must authenticate the user, verify upload permissions, limit sizes, inspect actual content, rename for storage, and scan files per product requirements. Never trust `file.type`, extensions, or filenames from the client. If the endpoint uses cookie sessions, protect against CSRF like other mutations.

### 11.4. File System Access API

Some browsers support the File System Access API allowing users to pick files or directories and grant handles for reading/writing per permission. This API is not blanket filesystem access; it requires a secure context and browser-enforced user activation/permissions. Do not assume every browser supports it and never request broad permissions if only a single file is needed.

## 12. Browser security for file downloads and uploads

### 12.1. Downloading files from the server

For private files, the server must authenticate and authorize every download. An opaque file ID does not prove the user has permission. Never rely on hard-to-guess URLs as the sole authorization control.

### 12.2. Uploading and storing

Uploaded files can contain malware, polyglot content, or active HTML/SVG. Limit size, count, file types, and parsers. Store files outside the web root or in separate object storage; never allow uploads to directly become executable web server paths.

### 12.3. File previews and antivirus

Malware scanning reduces risk but does not guarantee a file is harmless. Parsers can still have bugs, files can contain macros/active content, and files can exploit desktop applications when opened. Never automatically open newly uploaded or downloaded files.

### 12.4. Content Security Policy does not replace origin separation

CSP helps curb script execution within a document, but a separate origin remains a stronger isolation boundary for user-controlled content. If untrusted files are hosted on the same origin as the application, cookies, storage, and APIs can share the same trust boundary. Separate origins first, then apply appropriate CSP and MIME policies.

## 13. Common security mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming files in the same folder are same-origin | Access permissions vary across browsers | Never use file origins to share data |
| Broadly allowing CORS for `Origin: null` | Untrusted opaque-origin documents can read responses | Allow only specific origins |
| Assuming downloaded files keep the downloading page's origin | Misjudges boundary when the file is opened | Distinguish download response from local file document |
| Opening uploaded HTML on the app origin | Scripts can run with application origin privileges | `attachment` or separate origin |
| Opening untrusted HTML Blobs in a new tab | Blobs can carry the creator's origin | Text preview or sandbox |
| Trusting client-sent `Content-Type`/extensions | MIME confusion and active content | Inspect files on the server |
| Treating `nosniff` as antivirus | Malicious files can still be opened | Validation, scanning, and isolation |
| Using the `download` attribute as a security control | Browsers may ignore cross-origin; files can still be opened | Server `Content-Disposition` and policy |
| Writing raw filenames into headers/paths | Header injection or path traversal | Sanitize, server-generated storage keys |
| Assuming download response CSP applies when opened locally | Local files do not necessarily retain HTTP headers | Protect viewers and separate origins |
| Using `file://` to run apps instead of a dev server | Origin differences; fetch/modules/workers blocked | Use localhost/HTTPS |
| Allowing file previews both scripts and same-origin | Untrusted content can access application context | Sandbox, opaque origin, or separate site |

## 14. Practice: checking file origin in the browser

Labs should run on test accounts and target browsers. Never open unknown files or untrusted content from external sources.

### 14.1. Checking the origin of an HTTP page

Open DevTools Console on an HTTP(S) test page:

```js
console.log({
  href: location.href,
  origin: location.origin,
  protocol: location.protocol
});
```

Record the origin. Try opening a same-origin page and a page on another host/port to see the origin tuple change.

### 14.2. Checking file URLs

Create a static HTML file that only displays info:

```html
<!doctype html>
<meta charset="utf-8">
<title>File origin lab</title>
<pre id="result"></pre>
<script>
  document.querySelector("#result").textContent = JSON.stringify({
    href: location.href,
    origin: location.origin,
    protocol: location.protocol
  }, null, 2);
</script>
```

Open the file in the browser and observe `location.protocol` and `location.origin`. Serialized values and interaction permissions may vary across browsers; never infer production policy from a single result.

### 14.3. Checking Blob and data URLs

On an HTTP(S) test page, run:

```js
const blob = new Blob(
  ["<!doctype html><p>Blob document</p>"],
  { type: "text/html" }
);

const blobUrl = URL.createObjectURL(blob);
console.log("Blob URL:", blobUrl);

const dataUrl = "data:text/html,<p>Data document</p>";
console.log("Data URL:", dataUrl);
```

Open each URL in the test environment and observe `location.origin`. Blob documents typically inherit the creator origin; data documents have opaque origins. Revoke the Blob URL when testing finishes:

```js
URL.revokeObjectURL(blobUrl);
```

Do not use untrusted HTML content in this origin check.

### 14.4. Checking sandboxes

Create an unprivileged sandboxed iframe:

```html
<iframe id="preview" sandbox srcdoc="<p>Sandboxed</p>"></iframe>
```

Compare with an unsandboxed `srcdoc` iframe in the test page. Observe DOM access, origin, and messaging. Do not add sandbox tokens until you understand the exact permissions being granted.

### 14.5. Checking download responses

Use a staging endpoint with a test file:

- Open Network and select the download response.
- Inspect `Content-Type`, `Content-Disposition`, `X-Content-Type-Options`, and `Cache-Control`.
- Verify private responses perform authorization checks.
- Download the file and open it in an appropriate browser/application.
- Confirm the file is treated as a local file, carrying no app session.
- If the file is untrusted HTML/SVG, test only in an isolated environment, never on a profile logged into real accounts.

## 15. File origin test matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| FILE-OR-01 | Two HTTPS pages with same scheme/host/port | Same-origin |
| FILE-OR-02 | Two pages with different ports | Cross-origin |
| FILE-OR-03 | HTTP and HTTPS on same host | Cross-origin |
| FILE-OR-04 | Opening HTML file via `file` URL | Browser enforces local-file origin policy |
| FILE-OR-05 | Two files in same directory | Never rely on same-origin assumption |
| FILE-OR-06 | HTML file fetches another local file | Browser restricts per local-file policy |
| FILE-OR-07 | Local file calls authenticated API | Do not open CORS to `null` to make request succeed |
| FILE-OR-08 | Opaque origin serializes to `null` | Do not treat `null` as a trusted domain |
| FILE-OR-09 | `data` URL document | Opaque origin per modern browser model |
| FILE-OR-10 | Blob URL from app origin | Blob document tied to creator origin in normal cases |
| FILE-OR-11 | Untrusted HTML Blob | Never open directly as same-origin document |
| FILE-OR-12 | `about:blank` initial document | Verify origin inheritance from creator |
| FILE-OR-13 | `iframe srcdoc` without sandbox | Inherits parent origin per rules |
| FILE-OR-14 | `iframe sandbox` without `allow-same-origin` | Opaque origin |
| FILE-OR-15 | `iframe sandbox` without `allow-scripts` | Scripts in preview do not run |
| FILE-OR-16 | CORS allows `Origin: null` | Do not enable broadly; test opaque-origin threats |
| FILE-OR-17 | Private file download | Server authenticates and authorizes file ID |
| FILE-OR-18 | `Content-Disposition: attachment` | Browser handles response as download |
| FILE-OR-19 | Response missing `nosniff` | Audit MIME handling and header configuration |
| FILE-OR-20 | User-uploaded HTML/SVG | Never served inline on app origin |
| FILE-OR-21 | Filename with CR/LF/path separator | Server sanitizes or rejects |
| FILE-OR-22 | Extension mismatches file signature | Server does not trust client extension/MIME |
| FILE-OR-23 | Expired signed URL | Download rejected |
| FILE-OR-24 | Unused Blob URL | URL revoked per lifecycle |
| FILE-OR-25 | File picker selects file | Only user-selected files provided |
| FILE-OR-26 | Uploaded file with spoofed MIME | Server verifies actual content |
| FILE-OR-27 | Back/preview file after logout | No session or app data leaked |
| FILE-OR-28 | CSP header on download response | Do not assume policy still applies when opened locally |
| FILE-OR-29 | Hosting files on separate origin | Shares no cookies/sessions with app |
| FILE-OR-30 | Different browsers handling file origin | Do not depend on a single implementation |

## 16. Implementation checklist

- [ ] Use the scheme/host/port origin tuple to analyze web origins.
- [ ] Distinguish origin from site and `SameSite` cookies.
- [ ] Never rely on identical file origin behavior across browsers.
- [ ] Never use file URLs as a sharing or authentication mechanism.
- [ ] Never broadly allowlist `Origin: null`.
- [ ] Never treat downloaded files as documents inheriting the downloading page's origin.
- [ ] Use `Content-Disposition: attachment` for files meant to be downloaded.
- [ ] Return accurate `Content-Type` and `X-Content-Type-Options: nosniff`.
- [ ] Set appropriate `Cache-Control` for private files.
- [ ] Authenticate and authorize every download.
- [ ] Use server-generated storage keys; prevent path traversal and header injection.
- [ ] Never serve uploaded HTML/SVG on the app origin.
- [ ] Host untrusted active content on a separate origin/site.
- [ ] Use `textContent` for text previews.
- [ ] Use sandboxed iframes with minimal permissions for HTML previews.
- [ ] Never combine `allow-scripts` and `allow-same-origin` for same-origin content.
- [ ] Understand that Blob URLs inherit creator origin; do not use them to sandbox HTML.
- [ ] Revoke Blob URLs when no longer used.
- [ ] Use the File API only with user-selected files.
- [ ] Verify MIME, signatures, sizes, and file contents on the server.
- [ ] Do not rely on download response CSP headers when files are opened locally.
- [ ] Test on target browsers and through real CDN/proxy paths.

### Key takeaway

**Downloaded files do not carry the web origin of the page that downloaded them.** When opening local files, browsers apply separate `file:` policies and behavior can differ across browsers. Opaque origins commonly serialize to `null`, so never broadly allowlist `Origin: null`. Blob URLs generally tie to the creator origin and are not sandboxes; untrusted HTML/SVG must be rendered as text, sandboxed, or served on a separate origin. Servers must authenticate downloads, set proper MIME/`Content-Disposition`/`nosniff`, and inspect uploaded files by actual content.
