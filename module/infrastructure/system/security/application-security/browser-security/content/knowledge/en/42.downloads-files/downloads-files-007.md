# Blob URL: creating and managing temporary URLs for in-browser data

## Learning objectives

After this lesson, learners can:

1. Explain how `Blob`, `File`, and Blob URLs differ.
2. Create temporary URLs using `URL.createObjectURL()` and revoke them with `URL.revokeObjectURL()`.
3. Describe the relationship between Blob URLs, creator origins, and browser storage partitioning.
4. Use Blob URLs to preview images, play audio/video, create downloadable files, and launch Workers.
5. Manage URL lifecycles to avoid memory leaks and race bugs when UI changes.
6. Distinguish Blob URLs from data URLs, HTTP URLs, and `FileReader`.
7. Understand why Blob URLs are neither a content sanitizer nor a sandbox boundary.
8. Prevent DOM XSS when Blobs contain HTML/SVG and configure resource-specific CSP.
9. Handle CORS properly when creating Blobs from cross-origin responses.
10. Choose Blob versus streaming appropriately based on data size.
11. Inspect Blob URLs with DevTools and build a test matrix.

> **Context:** The Browser Security module analyzes the security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; it also practices defending against XSS, CSRF, and clickjacking with CSP, Trusted Types, and security headers. Blob URLs help browsers reference local data within a page without uploading that data to a server. However, these URLs still carry lifecycle, origin, and security risks that must be managed.

## 1. What is a Blob?

A Blob (Binary Large Object) is an object representing immutable raw data, which can contain text, images, PDFs, audio, video, or arbitrary bytes. Browsers provide `Blob` so applications can manipulate data without turning it into an HTTP URL on a server.

Creating a Blob from text:

    const report = new Blob(
      ["Monthly report\nRevenue: 1200"],
      { type: "text/plain;charset=utf-8" }
    );

Creating a Blob from multiple parts:

    const csv = new Blob(
      [
        "name,amount\n",
        "Notebook,120\n",
        "Pen,20\n"
      ],
      { type: "text/csv;charset=utf-8" }
    );

Common properties and methods:

| API | Meaning |
| --- | --- |
| `blob.size` | Data size in bytes |
| `blob.type` | MIME type assigned to the Blob |
| `blob.slice(start, end, type)` | Creates a child Blob from a byte range |
| `blob.text()` | Reads data into a string |
| `blob.arrayBuffer()` | Reads data into an `ArrayBuffer` |
| `blob.stream()` | Creates a `ReadableStream` to read data sequentially |

Blobs are immutable once created. If new content is needed, create another Blob or assemble parts into a new Blob.

### Blob and File

`File` inherits from `Blob` and adds metadata for a file chosen by the user or created in the browser.

    const file = fileInput.files[0];

    console.log(file.name);
    console.log(file.size);
    console.log(file.type);
    console.log(file.lastModified);

`File` can be used anywhere an API accepts a `Blob`. However, `name` and `type` are metadata provided by the data source; never treat them as proof that the content is genuinely safe or valid.

### Blob.type does not verify content

When creating a Blob, an application can declare:

    const blob = new Blob(
      ["<script>example()</script>"],
      { type: "text/plain" }
    );

The `type` value is only MIME type metadata. It does not scan bytes, encode HTML, or strip scripts. If the same bytes are processed as HTML in another context, the content can still exhibit active behavior.

## 2. What is a Blob URL?

A Blob URL is a temporary URL created by the browser so a browsing context or worker can reference a `Blob` or `MediaSource`. Creation API:

    const objectUrl = URL.createObjectURL(blob);

The returned value has the general form:

    blob:https://app.example.test/550e8400-e29b-41d4-a716-446655440000

The portion after `blob:` contains the origin of the creating environment and an internal identifier. This is not an HTTP endpoint sent to a web server.

The browser maintains a mapping between the Blob URL and the referenced object. When an API such as `img.src`, `video.src`, `anchor.href`, or `fetch` uses that URL, the browser resolves the mapping and supplies the data.

### Blob URLs do not upload data

Example:

    const blob = new Blob(["Hello"], {
      type: "text/plain"
    });
    const url = URL.createObjectURL(blob);

Creating the URL sends zero bytes to a server. The data remains within browser/runtime management. Only if the application calls `fetch` to a server or sends the Blob via `FormData` is a network request carrying the data made.

### Each call can yield a different URL

Calling `createObjectURL()` multiple times on the same Blob still creates separate URLs:

    const blob = new Blob(["same data"]);

    const firstUrl = URL.createObjectURL(blob);
    const secondUrl = URL.createObjectURL(blob);

    console.log(firstUrl === secondUrl); // false

Each URL must be managed and revoked individually. Do not call `createObjectURL()` repeatedly inside renders or loops without storing references and cleaning up.

## 3. Origin and storage partitioning of Blob URLs

A Blob URL is bound to the origin of the environment that created it. For instance, the page:

    https://app.example.test

creates the URL:

    blob:https://app.example.test/<identifier>

This Blob URL does not automatically become an independent origin simply because it has the `blob:` scheme. Content loaded from a Blob URL typically carries the creator's origin according to browser rules.

This matters greatly when a Blob contains HTML or JavaScript: creating a Blob URL does not isolate that content from the application origin.

### Blob URLs are not public URLs

A Blob URL cannot be treated as a durable server URL for sharing:

- The URL is tied to the mapping inside the creating browser/runtime.
- The URL may not work in another context.
- Browsers enforce same-origin and storage partitioning restrictions.
- Once the URL is revoked or the environment closes, the mapping is gone.
- The URL cannot replace upload APIs, object storage, or signed URLs.

### Storage partitioning

Modern browsers can partition Blob URL access by storage key, including origin and certain top-level site contexts. Therefore, creating a URL in one context does not guarantee another context—even holding the URL string—can read the data.

Exact rules vary by browser and operation type. Top-level navigation to a Blob URL may behave differently from `fetch` or resource embedding. Never use Blob URLs as a cross-site sharing mechanism.

### Blob URLs from opaque origins

If the creating environment has an opaque origin, the origin part of the Blob URL string may be serialized as `null`. Do not deduce that `blob:null` is a shared origin accessible arbitrarily. Browsers still enforce access and partitioning rules.

### Blob URLs are not access control

A URL containing a hard-to-guess identifier does not constitute an authorization mechanism. Never use Blob URLs as secret tokens, session IDs, or server resource access paths. If the URL leaks, others may attempt to use it within whatever browser context policy permits.

## 4. Creating and revoking Blob URLs

### Creating a URL

    const blob = new Blob(
      ["Hello from browser"],
      { type: "text/plain" }
    );

    const objectUrl = URL.createObjectURL(blob);

### Revoking a URL

    URL.revokeObjectURL(objectUrl);

After revoking, subsequent dereferences of the URL fail. Revoke once the application is certain the URL is no longer needed.

Do not revoke too early. If an image, video, download, or worker has not finished reading the URL, revoking can cause data loading to fail.

### When should you revoke?

| Use case | Cleanup timing |
| --- | --- |
| Image preview | When the image is replaced, the component unmounts, or the preview is no longer needed |
| Audio/video preview | When changing sources or ending playback/capture |
| Download | After the browser has had time to consume the URL; there is no universal download-complete event for anchor clicks |
| Worker | After the Worker has been successfully instantiated, if the URL is not needed to spawn another Worker |
| Document preview | When closing the preview or switching documents |
| Temporary file in SPA | When the owning state is cleared or the component lifecycle ends |

### No universal download-complete event for anchors

Browsers do not provide a standard, universal event signaling that an anchor-click download has finished writing the file. Revoking immediately can trigger a race condition. You can retain the URL long enough and revoke per cleanup policy, or keep it until the page/component lifecycle ends.

A timeout is a heuristic, not proof that the download finished. Pick a duration suited to the application and avoid holding thousands of unnecessary URLs.

### Managing multiple URLs

If creating multiple previews, store URLs per item and revoke when an item is removed:

    const previewUrls = new Map();

    function addPreview(id, blob) {
      const url = URL.createObjectURL(blob);
      previewUrls.set(id, url);
      return url;
    }

    function removePreview(id) {
      const url = previewUrls.get(id);
      if (url) {
        URL.revokeObjectURL(url);
        previewUrls.delete(id);
      }
    }

When closing the page or clearing the entire list, iterate over remaining URLs and revoke each one.

## 5. Previewing images with Blob URLs

A common use case is displaying an image the user just picked before uploading.

HTML:

    <input id="image-file" type="file" accept="image/*">
    <img id="image-preview" alt="Image preview">

JavaScript:

    const input = document.querySelector("#image-file");
    const preview = document.querySelector("#image-preview");
    let currentObjectUrl = null;

    input.addEventListener("change", () => {
      const file = input.files?.[0];
      if (!file) return;

      if (currentObjectUrl) {
        URL.revokeObjectURL(currentObjectUrl);
      }

      currentObjectUrl = URL.createObjectURL(file);
      preview.src = currentObjectUrl;
    });

When switching files, revoke the old URL to free mappings and resources the browser no longer needs.

### Waiting for image load before updating UI

You can listen to `load`/`error`:

    preview.addEventListener("load", () => {
      showPreviewReady();
    });

    preview.addEventListener("error", () => {
      showPreviewError();
    });

Do not necessarily revoke immediately on `load` if the user may still open, save, or interact with the preview. Revoke when the preview is replaced or closed.

### Restricting preview files

The `accept` attribute is only a hint for the file picker. Both the server and the application must still check:

- File size.
- Allowed formats.
- Signature bytes or actual content if needed.
- Upload and view permissions.
- Whether the content has active behavior.

Never trust user-supplied `file.type` or extensions.

### SVG and untrusted images

SVG is an XML format capable of containing active content in certain contexts. How browsers process SVG via `img`, `object`, `iframe`, or navigation can vary. Never treat previewing via a Blob URL as a sanitizer.

If vector interactivity is unneeded, consider rasterizing images on the server or using validated raster formats. Avoid opening untrusted SVGs as documents on the main application origin.

## 6. Creating download files from Blobs

A Blob URL can be attached to an anchor to download browser-generated data:

    function downloadText(text, filename) {
      const blob = new Blob([text], {
        type: "text/plain;charset=utf-8"
      });

      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");

      link.href = url;
      link.download = filename;
      link.click();

      // Cleanup must be late enough for the browser to consume the URL.
      setTimeout(() => {
        URL.revokeObjectURL(url);
      }, 60000);
    }

The duration in the example is only a heuristic. Depending on browser and download type, applications may keep the URL until the user closes the view or component cleanup runs. There is no universal anchor download completion API.

### Filenames must also be safe

Never put untrusted data directly into `filename`:

    link.download = userSuppliedName;

Filenames can contain control characters, path separators, misleading names, or spoofed extensions. Use application-generated names or sanitize according to OS and target format rules.

### CSV formula injection

If a Blob contains CSV opened in a spreadsheet, cells starting with characters such as `=`, `+`, `-`, or `@` may be interpreted by some apps as formulas. When exporting user-controlled data, escape or prefix according to spreadsheet compatibility policies to reduce formula injection risk.

### User activation

Downloads should start from explicit user actions. Browsers may block multiple downloads or automatic downloads lacking user activation. If a Blob is generated after an asynchronous operation and a synthetic click is blocked, show a download button so the user clicks once the file is ready.

## 7. Blob URLs for audio and video

Blob URLs can serve as sources for `audio`/`video` elements:

    const video = document.querySelector("video");
    const videoUrl = URL.createObjectURL(videoFile);

    video.src = videoUrl;
    video.load();

When switching files or ending preview:

    video.pause();
    video.removeAttribute("src");
    video.load();
    URL.revokeObjectURL(videoUrl);

For large media files, a Blob URL still points to an already-resident Blob. If the entire dataset had to be loaded into the Blob first, the application may consume significant memory or temporary storage. Streaming media via HTTP URLs or `MediaSource` may fit better depending on the use case.

### Blob URLs and MediaSource

`URL.createObjectURL()` was also historically used to create URLs for `MediaSource`. Modern media APIs offer more direct ways to attach `MediaSource`; follow compatibility guidance for target browsers. Do not assume Blob URLs are optimal for all streaming flows.

### Do not leave URLs alive after media finishes

When the user closes the player, switches sources, or leaves the page:

- Pause media.
- Clear `src` or `srcObject` appropriately.
- Stop tracks if the source is a `MediaStream`.
- Revoke the Blob URL when no consumers remain.
- Drop references retaining the Blob if no longer needed.

Detaching the URL from the element and revoking the mapping are two distinct cleanup steps.

## 8. Blob URLs and Web Workers

An application can spawn a Worker from a JavaScript Blob:

    const workerCode = [
      "self.onmessage = (event) => {",
      "  const result = event.data * 2;",
      "  self.postMessage(result);",
      "};"
    ].join("\n");

    const workerBlob = new Blob(
      [workerCode],
      { type: "text/javascript" }
    );

    const workerUrl = URL.createObjectURL(workerBlob);
    const worker = new Worker(workerUrl);

    URL.revokeObjectURL(workerUrl);

Once the Worker has been initialized, the browser has consumed the source script; you can revoke the URL so the mapping is not held longer than necessary. If Worker creation fails, handle the error and clean up properly.

### CSP worker-src

If CSP blocks a Worker from a Blob URL, the Console may report a `worker-src` violation. Allow `blob:` only in the necessary directive:

    Content-Security-Policy: default-src 'self'; worker-src 'self' blob:

Do not broadly add `blob:` to `script-src` just to make a Worker run. `worker-src` is the dedicated directive for Worker sources; configure it minimally per application.

### Service Workers do not support createObjectURL()

`URL.createObjectURL()` and `revokeObjectURL()` are unavailable in the Service Worker global scope due to resource-retention and leak risks. If you need to build files or responses inside a Service Worker, use `Response`/`Blob`, Cache API, or appropriate streaming instead of Blob URLs.

Dedicated Workers and Shared Workers may support object URLs depending on the browser; always verify APIs in the deployment environment.

## 9. How do Blob URLs and data URLs differ?

| Characteristic | Blob URL | Data URL |
| --- | --- | --- |
| Data | Reference to a `Blob`/`MediaSource` in the browser | Data embedded directly in the URL string |
| URL size | Usually short | Can become very long |
| Creation | `URL.createObjectURL()` | Concatenating `data:` prefix with encoded data |
| Memory | Browser manages mapping and Blob data | URL string contains content, often requiring encoding |
| Cleanup | Requires revoking the object URL | No equivalent revoke API |
| Use case | File previews, downloads, worker sources | Small icons or small, controlled embedded data |

### How does FileReader differ from Blob URLs?

`FileReader` reads bytes from a `Blob`/`File` into JavaScript, such as into a Data URL, text, or `ArrayBuffer`. A Blob URL creates a reference so an element or another API can read the Blob without converting all data into a JavaScript string.

`FileReader` example:

    const reader = new FileReader();
    reader.onload = () => {
      image.src = reader.result;
    };
    reader.readAsDataURL(file);

For image previews, Blob URLs avoid Base64-encoding the entire file and avoid creating huge Data URL strings. `FileReader` fits when the application genuinely needs bytes or text inside JavaScript to analyze, transform, or send over another protocol.

### Data URLs can bloat URLs

Example:

    const dataUrl = "data:text/plain;base64,SGVsbG8=";

Base64 enlarges data relative to raw bytes and the entire payload sits in the URL string. Never use data URLs for large files.

### Blob URLs are not data encryption

A Blob URL is merely a browser-issued reference. It does not encrypt content, does not hide data from same-privilege JavaScript, and does not provide authorization.

## 10. Blob URLs and Fetch/CORS

### Same-origin Fetch Blob

Example:

    const response = await fetch("/api/export");
    if (!response.ok) {
      throw new Error("Request failed");
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

The server must still authenticate and authorize. The Blob URL is created only after JavaScript has successfully read the response.

### Cross-origin Fetch Blob

If calling:

    const response = await fetch(
      "https://files.example.test/report.pdf"
    );

the browser applies CORS. JavaScript can read the response only if the server permits the origin under CORS policy. You cannot use `createObjectURL()` to bypass CORS or read browser-blocked responses.

Correct flow:

1. Browser sends the Fetch request.
2. Server returns appropriate CORS headers.
3. Fetch resolves with a response the script is allowed to read.
4. Application converts the response into a Blob.
5. Application creates a Blob URL.

If the CORS step fails, the application never receives a Blob containing the blocked response to create a URL from.

### Blob URLs are not cross-origin proxies

Creating a Blob URL from legitimately read data does not alter the provenance or permissions of the original request. Never use Blob URLs to turn a cross-origin URL into an arbitrarily readable same-origin resource.

### Credentials and CORS

If cross-origin Fetch requires cookies:

    fetch("https://files.example.test/report.pdf", {
      credentials: "include"
    });

The server must configure credentialed CORS properly, including a specific origin and `Access-Control-Allow-Credentials: true`. Cookies remain subject to `SameSite`, `Secure`, and third-party cookie policies. CORS does not replace authorization.

## 11. Blobs containing HTML/SVG: XSS boundary

This is the most critical security aspect of Blob URLs.

Building HTML from untrusted data:

    const html = [
      "<h1>", userSuppliedTitle, "</h1>",
      "<p>", userSuppliedMessage, "</p>"
    ].join("");

    const blob = new Blob([html], {
      type: "text/html"
    });

    const url = URL.createObjectURL(blob);

    window.open(url);

If data is concatenated into HTML without encoding/sanitizing, the content can introduce XSS. Blob URLs do not sanitize themselves, and the opened document can inherit the origin of the environment that created the Blob URL.

### Why can this be dangerous?

- Blob URLs do not create a new sandboxed origin by default.
- HTML can contain scripts or event handlers.
- Scripts can run with the document's privileges under the origin bound to the Blob URL.
- Content can access same-origin resources allowed for that origin.
- XSS can read page data or send requests using existing privileges.

Never use Blob URLs as a safe way to open user-supplied HTML.

### Use textContent when only displaying text

If the data is purely text:

    const output = document.createElement("pre");
    output.textContent = userSuppliedMessage;
    document.body.append(output);

There is no need to create an HTML Blob or assign `innerHTML` just to display text.

### If HTML preview is required

Prefer one of these designs:

- Render content sanitized by a trusted sanitizer with a strict allowlist.
- Serve previews from a separate site/origin sharing no cookies with the application.
- Use a sandboxed iframe with minimal permissions and never grant `allow-same-origin`/`allow-scripts` together for untrusted content.
- Prevent previews from accessing internal APIs or the main application's session.

If scripts are needed in previews, design separate sandboxing and origin isolation; never loosen sandboxes on the main origin mechanically.

### SVG must also be treated as active content

SVG can contain event handlers, links, and other interactive capabilities depending on context. SVGs displayed via `img` are generally more restricted than SVGs opened as documents or embedded via `object`/`iframe`. Never generalize a single `img` behavior to all SVG usages.

For untrusted SVG:

- Never open directly as a document on the application origin.
- Never embed arbitrarily via `object`/`embed`.
- Consider rasterizing or sanitizing with a suitable library.
- Use `attachment` or an isolated origin if only file distribution is needed.

## 12. CSP and Blob URLs

Content Security Policy controls allowed sources for each resource type. If an application needs Blob URLs, allow them only in the corresponding directive.

Image preview example:

    Content-Security-Policy: default-src 'self'; img-src 'self' blob:; object-src 'none'

Audio/video example:

    Content-Security-Policy: default-src 'self'; media-src 'self' blob:; object-src 'none'

Worker example:

    Content-Security-Policy: default-src 'self'; worker-src 'self' blob:

Blob iframe preview example:

    Content-Security-Policy: default-src 'self'; frame-src 'self' blob:; object-src 'none'

These are isolated examples per use case, not a combined policy meant to be copied verbatim to every application.

### Allow blob: only in needed directives

Never add `blob:` to `default-src` or multiple directives at once unnecessarily. Identify which resource uses Blob URLs:

- `img-src` for images.
- `media-src` for audio/video.
- `worker-src` for Workers.
- `frame-src` for iframes/documents.
- `object-src` for `object`/`embed` if the product still uses those elements.

Keep `object-src 'none'` if plugin/object embedding is unneeded. Allowing `blob:` in one directive does not mean Blob scripts should be allowed in `script-src`.

### CSP is not a sanitizer

CSP can block certain script behaviors or loading sources, but it does not turn untrusted HTML data into safe data. Proper output encoding, sanitization, and origin isolation are still required.

## 13. Blob URLs and memory management

Blobs can hold large amounts of data. Object URLs create additional mappings the browser must manage. If an application forgets to revoke them, data and resources can be retained longer than needed.

### Signs of leaks

- Creating a new URL every time an image is selected without revoking the old URL.
- Component renders creating a new URL on every update.
- Users closing a modal while preview URLs stay stored in state/global maps.
- Creating URLs inside a loop to export multiple files without cleanup.
- Workers finishing while Blob URLs remain alive.

### Management principles

1. Create URLs only when actually needed.
2. Store URLs alongside an explicit owner/lifecycle.
3. Revoke old URLs when replacing content.
4. Revoke when the component or view ends.
5. Never revoke before consumers have read the URL.
6. Drop Blob references when no longer needed.
7. Measure memory in DevTools when handling large files or many previews.

### Blob.slice() and chunked processing

A Blob can create smaller data slices:

    const firstChunk = largeBlob.slice(0, 1024 * 1024);

This helps when a parser or protocol needs only a byte range. However, creating a slice does not automatically turn an entire pipeline into streaming; check whether downstream APIs read the whole dataset.

### Use Blob.stream() when appropriate

    const reader = blob.stream().getReader();

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      processChunk(value);
    }

Reading a stream processes chunks without calling `arrayBuffer()` or `text()` on the entire Blob upfront. However, if the Blob was already constructed from an entire in-memory response, memory benefits may differ from reading `response.body` directly.

### For large files, consider streaming from the source

If the data source is a large HTTP response, consider reading the `response.body` stream or using native downloads/navigation so the browser manages the data. Avoid loading an entire file into JavaScript just to create a Blob URL unless content transformation is required.

## 14. Blob URLs in SPAs and component lifecycles

In SPAs, components mount and unmount repeatedly. Blob URLs must be cleaned up alongside the component owning them.

Framework-neutral example:

    let previewUrl = null;

    function setPreview(file, imageElement) {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
        previewUrl = null;
      }

      if (!file) {
        imageElement.removeAttribute("src");
        return;
      }

      previewUrl = URL.createObjectURL(file);
      imageElement.src = previewUrl;
    }

    function disposePreview(imageElement) {
      imageElement.removeAttribute("src");

      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
        previewUrl = null;
      }
    }

### React-style effect

    useEffect(() => {
      if (!file) return;

      const url = URL.createObjectURL(file);
      setPreviewUrl(url);

      return () => {
        URL.revokeObjectURL(url);
      };
    }, [file]);

This example illustrates a cleanup pattern. In real code, state updates can cause effects to rerun; dependencies must be stable and URLs must never be created inside render bodies.

### Races when users swap files rapidly

Asynchronous tasks like image decoding or metadata reading can complete after the user has already picked a newer file. Track a generation ID or compare against the active URL before updating UI:

    let generation = 0;

    async function loadPreview(file) {
      const currentGeneration = ++generation;
      const url = URL.createObjectURL(file);

      try {
        const image = new Image();
        image.src = url;
        await image.decode();

        if (currentGeneration !== generation) {
          URL.revokeObjectURL(url);
          return;
        }

        showImage(image);
      } catch (error) {
        URL.revokeObjectURL(url);
        throw error;
      }
    }

If an older URL was already attached to the UI, cleanup must detach the old reference at the right time and avoid revoking a URL still used by the active consumer.

## 15. Blob URLs, privacy, and logging

Blob URLs are not sent to the server simply by being created. However, they can still appear in:

- The address bar if a document navigates to a Blob URL.
- Browser history in certain navigation flows.
- Console, error reports, or debug logs.
- Analytics if code sends `location.href`.
- Screenshots or the clipboard.
- Messages between browsing contexts.

Do not send Blob URLs into telemetry unless necessary. Never treat the UUID inside a Blob URL as a secret replacing authorization.

### Blob URLs are not server URLs

When the browser reads a Blob URL, it consults an internal mapping. Web servers do not receive normal HTTP requests for the Blob URL itself. However, if the application sends the Blob to a server or sends the Blob URL string via an API, the server receives only what the client explicitly sends.

### Do not use Blob URLs long-term

Blob URLs are unsuitable for:

- Saving in a database for users to open days later.
- Sending via email or chat as public download links.
- Acting as canonical file URLs.
- Replacing object storage.
- Replacing signed URLs or authorized endpoints.

When files need sharing, upload them to storage/servers and issue URLs with appropriate authorization, TTL, and auditing.

## 16. Errors and scenarios to handle

| Scenario | Possible cause | Fix |
| --- | --- | --- |
| URL fails to load | URL already revoked or context lost access | Check lifecycle and storage partition |
| Image preview error | Blob is not a valid image or type/content mismatches | Validate file and handle `error` events |
| Worker fails to initialize | CSP `worker-src` blocks `blob:` or script error | Inspect Console, CSP, and Worker code |
| Download blocked | Missing user activation or browser throttled automatic download | Require an explicit click once file is ready |
| Memory climbs steadily | Object URLs created without revoking | Tie cleanup to lifecycle |
| HTML Blob executes scripts | Blob URL is not a sandbox | Avoid untrusted HTML; sanitize and isolate origin |
| Cross-origin Fetch fails | CORS blocks script from reading response | Configure server CORS for allowed origins |
| Blob URL unusable in another context | Different origin/storage key or URL revoked | Create URL in consuming context and pass data via proper APIs |
| Service Worker lacks `createObjectURL` | API unsupported inside Service Workers | Use `Response`/Blobs/streams appropriately |

## 17. Testing Blob URLs with Chrome DevTools

Perform in local/staging with test files. Never use malicious HTML content or sensitive data.

### Step 1 — Create and inspect a Blob URL

1. Open DevTools → Console.
2. Create a small text Blob.
3. Call `URL.createObjectURL()`.
4. Print the URL to Console.
5. Use the URL as `href` or `src` in a test page.
6. Confirm the browser reads data without sending a server request for the Blob URL.

### Step 2 — Test revocation

1. Create a Blob URL.
2. Read its content via a test consumer.
3. Call `URL.revokeObjectURL()`.
4. Try dereferencing the URL again.
5. Confirm new reads fail.
6. Verify consumers loaded beforehand behave specifically per resource type.

### Step 3 — Test preview lifecycle

1. Pick a test image.
2. Render the preview.
3. Pick another image.
4. Confirm the old URL is revoked.
5. Close the component/modal.
6. Confirm the current URL is revoked and references are cleared.

### Step 4 — Test CSP

1. Run an image preview when `img-src` disallows `blob:`.
2. Observe Console.
3. Add `blob:` only to `img-src`.
4. Test a Worker with `worker-src` blocking `blob:` and then permitting it in staging.
5. Confirm the policy does not open `blob:` in `script-src` unnecessarily.

### Step 5 — Test active content safely

In a separate lab origin:

1. Create an HTML Blob containing only harmless content.
2. Observe the origin when opening the Blob URL.
3. Confirm user data is never concatenated into HTML.
4. Test previewing inside a sandboxed iframe with minimal permissions.
5. Confirm the main application shares no session cookies with the preview origin.

Never test cookie-stealing or real data payloads. The goal is verifying origin and sandbox boundaries.

### Step 6 — Test memory and Workers

1. Create multiple small previews in tests.
2. Replace and delete previews.
3. Inspect Memory/Performance if needed.
4. Confirm URLs are revoked.
5. Create a Worker from a Blob URL and terminate the Worker.
6. Confirm URL cleanup follows lifecycle.
7. Verify Service Worker contexts do not rely on `createObjectURL()`.

### Test matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| Create Blob URL | Valid text Blob | URL with `blob:` scheme created |
| Create multiple URLs | Same Blob, called twice | Two URLs may differ; manage each URL |
| Read before revoke | URL still alive | Consumer reads data |
| Read after revoke | URL already revoked | New dereference fails |
| Image preview | Valid image file | Image displays |
| Spoofed MIME file | `type` is image while bytes are not image | Preview errors or rejected by validation |
| Replace preview | Pick new file | Old URL revoked once unused |
| Component unmount | View ends | Component-owned URLs cleaned up |
| Download | User clicks download button | Browser starts download per policy |
| Async download | Blob ready after `await` | If activation expired, UI asks user to click again |
| CSP `img-src` | Disallows `blob:` | Browser blocks image Blob URL |
| CSP `worker-src` | Disallows `blob:` | Browser blocks Worker Blob URL |
| HTML Blob | Open Blob document | Do not assume sandbox; evaluate origin |
| Cross-origin Fetch | Server lacks CORS | Script cannot read response to create Blob |
| Worker | Spawn Worker from Blob URL | Worker runs if policy/API allows |
| Service Worker | Call `createObjectURL` | API unavailable in Service Worker |
| Large Blob | Large file held entirely | Evaluate memory; consider streaming/native download |
| URL cleanup | Revoke all URLs on view close | No mappings owned by view remain |

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking Blob URLs are server URLs | Broken sharing or storage design | Use object storage or server endpoints for long-term sharing |
| Not revoking URLs | Mappings and resources retained long-term | Clean up per lifecycle |
| Revoking immediately after creation | Consumers fail to read data | Revoke after consumer has consumed it |
| Creating URLs on every render | Proliferating URLs and memory leaks | Create inside effects/events and track references |
| Thinking `Blob.type` verifies bytes | Spoofed-MIME files still carry desired type | Validate content separately |
| Thinking Blob URLs create a sandbox origin | HTML Blobs can execute on creator origin | Use sandboxing and isolated origins |
| Using Blob URLs to open untrusted HTML | DOM XSS or same-origin access | `textContent`, sanitizer, and sandbox |
| Adding `blob:` to all CSP directives | Unnecessarily widens resource sources | Add only to needed directives |
| Using Blob URLs to bypass CORS | Browser still blocks reading cross-origin responses | Configure server CORS properly |
| Using Blob for very large files | Consumes excessive memory/temp storage | Native downloads or streaming |
| Revoking download URLs immediately | Browser may not have consumed the URL yet | Delayed or lifecycle-based cleanup |
| Thinking downloads have a standard completion event | Revoking on a nonexistent event | Use bounded cleanup heuristics |
| Sharing Blob URLs over email | Non-durable URLs and other contexts may lack access | Upload file and issue authorized URLs |
| Using `createObjectURL` in Service Workers | API unsupported in this context | Use `Response`/streams |
| Trusting `accept` attribute on file inputs | Users can pick other files or spoof MIME | Validate on client and server |

## 19. Reinforcement questions

**Question 1.** How do `Blob` and Blob URL differ?

**Answer:** A `Blob` is an object holding bytes; a Blob URL is a temporary reference created by the browser so consumers can access the `Blob`.

**Question 2.** Which APIs create and revoke Blob URLs?

**Answer:** `URL.createObjectURL()` creates the URL; `URL.revokeObjectURL()` revokes the mapping.

**Question 3.** Is a Blob URL an HTTP URL on a server?

**Answer:** No. The browser resolves an internal mapping; creating the URL uploads zero bytes.

**Question 4.** Should a URL be revoked immediately after assigning `img.src`?

**Answer:** Do not revoke before the consumer has read the URL. Keep the URL while the preview is in use and clean up when swapping images or closing the view.

**Question 5.** Do Blob URLs automatically sandbox HTML?

**Answer:** No. HTML content can carry the creator's origin. Avoid untrusted HTML or use sanitizers, sandboxes, and isolated origins.

**Question 6.** Can Blob URLs be used to bypass CORS?

**Answer:** No. JavaScript must be permitted to read the cross-origin response under CORS before creating a Blob from that data.

**Question 7.** Why avoid Blob URLs for very large files?

**Answer:** Having to keep the entire dataset in a Blob can consume heavy memory/temporary storage. Native downloads or streaming may be more suitable.

**Question 8.** Do Blob URLs work inside Service Workers?

**Answer:** `URL.createObjectURL()` is unavailable in Service Workers due to resource-retention and leak risks.

**Question 9.** Which CSP directive is needed for image Blob URLs?

**Answer:** `img-src`. Add `blob:` only to required directives; never broaden `default-src` or `script-src` arbitrarily.

**Question 10.** Can Blob URLs be shared via email for recipients to download files?

**Answer:** They should not be. Blob URLs are tied to a browser context and lifecycle; upload files to a server/storage and issue appropriately authorized URLs.

## 20. Summary

A `Blob` is an object holding raw data; a Blob URL is a temporary reference created by the browser via `URL.createObjectURL()`. These URLs allow previewing, playing media, downloading files, or spawning Workers without uploading data to a server. They are bound to the origin and storage context of the creating environment, and are neither public URLs nor authorization mechanisms.

Applications must manage lifecycles with `URL.revokeObjectURL()` once consumers no longer need the URL. Do not revoke too early, yet do not hold URLs indefinitely. For large files, consider streaming or native downloads to avoid holding entire payloads in JavaScript memory.

Blob URLs do not sanitize HTML/SVG and do not create automatic sandboxes. HTML Blobs can run in the creator origin, so never concatenate untrusted data into HTML and open a Blob URL. Use `textContent`, sanitizers, sandboxed iframes, and isolated origins as needed. Configure CSP to permit `blob:` only in needed directives; CORS must still be satisfied before JavaScript can read cross-origin responses to construct Blobs.

## References

1. [File API — W3C](https://www.w3.org/TR/FileAPI/): `Blob`, `File`, object URLs, `createObjectURL`, and `revokeObjectURL`.
2. [MDN — URL.createObjectURL()](https://developer.mozilla.org/en-US/docs/Web/API/URL/createObjectURL_static): creating URLs for a `Blob` or `MediaSource`.
3. [MDN — URL.revokeObjectURL()](https://developer.mozilla.org/en-US/docs/Web/API/URL/revokeObjectURL_static): releasing object URLs.
4. [MDN — Blob](https://developer.mozilla.org/en-US/docs/Web/API/Blob): Blob data and reading methods.
5. [MDN — Using object URLs](https://developer.mozilla.org/en-US/docs/Web/API/File_API/Using_files_from_web_applications#using_object_urls): using object URLs in web applications.
6. [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): restricting resource and Worker sources.
7. [MDN — Web Workers API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Workers_API): Workers, scripts, and execution environments.
8. [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): handling untrusted data in the DOM.
