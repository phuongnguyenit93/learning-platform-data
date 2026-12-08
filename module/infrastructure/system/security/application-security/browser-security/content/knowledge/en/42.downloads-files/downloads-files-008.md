# File sandboxing — isolating and previewing untrusted files

> **Chapter:** Downloads and files  
> **Objectives:** Understand sandbox layers related to files in the browser; distinguish iframe sandbox, CSP sandbox, file origin, and browser process sandbox; know the limits of sandboxes when opening downloaded files; design preview flows for untrusted files; control scripts, forms, navigation, downloads, and origin access; test using DevTools.

## 1. What is file sandboxing?

When a browser displays or processes a file, that content can contain HTML, JavaScript, SVG, PDF, media, or structured data. Some formats can trigger active content, load external resources, navigate pages, or interact with users.

**File sandboxing** is the practice of isolating file content inside a restricted-privilege environment to reduce the impact if the file is malicious or behaves unexpectedly.

On the web platform, there is no single mechanism named "file sandbox" that applies automatically to every file. Distinguish:

- **Iframe sandbox:** Restricts the capabilities of an embedded browsing context using the `sandbox` attribute.
- **CSP sandbox:** Enforces sandbox restrictions on a document via an HTTP response header.
- **Opaque origin:** Isolates a document from ordinary origins in certain sandbox contexts.
- **Browser process sandbox:** Process/renderer isolation implemented by browsers and operating systems.
- **OS file protection:** Quarantine, warnings, or file checks after downloading, depending on the operating system.

These layers complement one another but have different scopes. Never assume a downloaded file is automatically protected by an iframe sandbox, or that a browser process sandbox replaces secure web design.

## 2. Why isolate untrusted files?

Files arriving from users, emails, other websites, or storage systems can contain content crafted to exploit how browsers render or process them.

Examples:

- Downloaded HTML containing JavaScript and UI spoofing a login page.
- SVG containing scripts or referencing external resources.
- HTML files opened from local disk attempting to load additional content.
- Preview files embedded into an application page holding a login session.
- File content containing links redirecting users to phishing pages.
- A parser or viewer processing malformed data and hitting a bug.

If an application directly opens untrusted content on the same origin as the main application, that content may gain broader privileges than intended. Risk is especially high when the origin holds cookies, APIs, or user data.

The goal of sandboxing is to reduce preview content privileges: restricting scripts, forms, popups, navigation, storage, and origin access to the bare minimum needed.

## 3. Three boundaries to distinguish

| Boundary | Mechanism | Question to answer |
| --- | --- | --- |
| Document/browsing context | iframe sandbox or CSP sandbox | Is the document allowed to run scripts, submit forms, open popups, or navigate? |
| Origin | SOP and opaque origin | Is the document same-origin with the app and able to access DOM/storage/APIs? |
| Process/OS | Browser renderer sandbox, OS quarantine | To what extent are renderer flaws or downloaded files contained? |

For example, an iframe can be sandboxed and receive an opaque origin, yet that does not mean a file saved to disk is sandboxed by the OS when opened in another application.

Conversely, a browser can run a renderer inside a process sandbox, while the document may still be allowed to submit forms or navigate under HTML/CSP policies. Process isolation does not replace document policy.

## 4. What does iframe sandbox restrict by default?

The `sandbox` attribute on an iframe enables a set of restrictions. Without exception tokens, the inner document is typically:

- Assigned a unique opaque origin rather than keeping a normal origin.
- Blocked from running scripts.
- Blocked from form submission.
- Blocked from opening popups.
- Restricted from top-level navigation.
- Restricted from certain APIs and permission-gated interactions.
- Blocked from initiating downloads from within the frame.

Example:

```html
<iframe
  src="https://files-preview.example.net/document/123"
  sandbox
  title="File preview">
</iframe>
```

No tokens are granted, so content runs only within a very narrow scope. This is a safer starting point for previewing untrusted HTML content; add only genuinely required capabilities afterward.

Exact behavior depends on content type, browser, and granted tokens. Test on target browsers rather than inferring from UI behavior.

## 5. Common sandbox tokens

Tokens in the `sandbox` attribute are exceptions re-enabling specific capabilities:

| Token | Allowed capability |
| --- | --- |
| `allow-scripts` | Allows scripts inside the frame to run |
| `allow-same-origin` | Retains the document's real origin instead of forcing an opaque origin |
| `allow-forms` | Allows form submission |
| `allow-downloads` | Allows content inside the frame to initiate downloads per browser policy |
| `allow-popups` | Allows opening popups or new browsing contexts |
| `allow-popups-to-escape-sandbox` | Opened popups do not inherit the frame's sandbox restrictions |
| `allow-top-navigation` | Allows navigating the top-level context |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation with user activation |
| `allow-modals` | Allows certain modal APIs such as `alert`/`confirm`/`prompt` |
| `allow-pointer-lock` | Allows pointer lock |
| `allow-presentation` | Allows presentation sessions where supported |
| `allow-storage-access-by-user-activation` | Allows calling Storage Access API conditioned on user activation |

Do not grant all tokens just to "make the page run normally." Identify what preview features are needed, grant only those tokens, and evaluate the impact of each privilege.

A token does not make content trustworthy. For example, `allow-scripts` only lets scripts run; it does not prove scripts are safe.

## 6. allow-scripts and allow-same-origin

These two tokens deserve special care:

- `allow-scripts` allows scripts to run.
- `allow-same-origin` keeps the document's real origin instead of the sandbox-created opaque origin.

If content inside an iframe is same-origin with the parent page and granted both tokens simultaneously, iframe scripts can access the same-origin DOM, reach the parent's `iframe` element, remove the `sandbox` attribute, and reload to escape restrictions. This is why this combination must not be used for untrusted same-origin content.

Unsafe example for user-uploaded content:

```html
<iframe
  src="/uploads/user-content.html"
  sandbox="allow-scripts allow-same-origin">
</iframe>
```

If previews must run scripts, place content on a separate origin and avoid sharing cookies/APIs with the main application. Grant script privileges only with clear justification; never grant `allow-same-origin` mechanically.

## 7. Opaque origins in sandboxes

An iframe with `sandbox` lacking `allow-same-origin` is normally assigned an opaque origin. An opaque origin does not equal the source URL's origin and is not defined solely by scheme/host/port like an ordinary origin tuple.

Consequences:

- The document is not considered same-origin with the parent page just because URLs share a host.
- Cross-context DOM access remains blocked by SOP.
- Storage and certain APIs requiring a standard origin may be restricted.
- Requests from opaque contexts may carry `Origin` serialized as `null`.

Never use `Origin: null` as a trusted identity. Many kinds of contexts have opaque origins, not just sandboxed iframes; the server cannot deduce "this is a valid file" solely from `null`.

Opaque origins help isolate documents, but do not replace server authentication or authorization. Network requests can still be sent where permitted by the browser.

## 8. File origins and file://

HTML files opened directly typically have `file://` URLs. Origin rules for file URLs have special quirks and historical differences across browsers. In many modern implementations, file documents are handled as opaque origins or under browser-specific policies.

Do not rely on assumptions that:

- Two files in the same directory are always same-origin.
- Local files can read other files on the machine.
- Local files cannot send network requests.
- A file opened from disk is sandboxed like an iframe.
- An origin serializing to `null` proves content is safe.

Browsers generally restrict local file reads via fetch/XHR and apply dedicated policies to file URLs. However, exact behavior varies; never use file origins as a security boundary for sensitive data.

If untrusted HTML/SVG previews are needed, serve the content over an isolated origin and apply appropriate sandboxing/CSP. Never ask users to download files and open them locally as an isolation mechanism.

## 9. CSP sandbox

Content Security Policy provides the `sandbox` directive to enforce sandbox restrictions on the returned document. Unlike iframe sandbox, CSP `sandbox` is sent by the server in an HTTP response header.

Example:

```http
Content-Security-Policy: sandbox; default-src 'none'; base-uri 'none'; form-action 'none'
```

The `sandbox` directive has no exception tokens in this example, so it applies sandbox restrictions to the document. Remaining CSP directives continue restricting resources, base URLs, and form destinations.

Key points:

- CSP `sandbox` is configured in response headers.
- Do not use `<meta>` CSP tags to replace the `sandbox` directive.
- CSP `sandbox` can be combined with iframe `sandbox` for defense in depth.
- Permitted tokens must be scoped to functionality.
- Inspect actual response headers, especially when content traverses CDNs/proxies.

CSP `sandbox` fits when the server wants the document to carry its own isolation policy, even when opened directly. However, test navigation flows and viewers to ensure the policy is not lost on another response.

## 10. How iframe sandbox and CSP sandbox differ

| Characteristic | Iframe sandbox | CSP sandbox |
| --- | --- | --- |
| Where configured | Attribute on the `iframe` element | HTTP response header |
| Who applies it | Parent page applying to child browsing context | Server applying policy to the document |
| Scope | Context embedded inside the iframe | Document receiving the response policy |
| Exception tokens | Specified in the attribute | Specified in the directive |
| Goal | Restrict embedded content | Restrict document via response policy |

Both can be used together. When combined, content must satisfy active restrictions from both; adding a token at one layer should not be assumed to automatically lift restrictions at the other.

## 11. Sandboxing is not Content-Disposition attachment

`Content-Disposition: attachment` asks the browser to treat the response as a download rather than displaying inline in many scenarios.

Example:

```http
Content-Disposition: attachment; filename="report.html"
Content-Type: text/html
X-Content-Type-Options: nosniff
```

The `attachment` header is not a sandbox. Once a user saves the file and opens it with a browser or another application, handling depends on URL/file origin, browser, and OS.

Conversely, iframe `sandbox` restricts the embedded document; it does not alter how the OS handles downloaded copies.

For active file types like untrusted HTML/SVG, consider `attachment` to prevent inline rendering on the application origin. If the product needs previews, use a separate origin and sandboxing rather than relying on `attachment` as the sole defense.

## 12. Downloaded files are not automatically sandboxed when opened

Downloading transfers data to the device. Once saved, the browser no longer controls everything about how the file is opened:

- Users can open it with browsers, PDF readers, editors, or other apps.
- The OS may show warnings, attach download-source metadata, or scan the file.
- Quarantine/Mark-of-the-Web mechanisms depend on OS, filesystem, and browser.
- Some formats can contain macros, scripts, or active content.

Never claim "a file downloaded from the browser is safe" or "already inside a sandbox." Treat files from untrusted sources as untrusted data until processed by an appropriate policy.

Browser process sandboxing reduces the impact if a renderer is exploited. It is not a guarantee that every file opened by every application runs inside an identical OS sandbox.

## 13. Secure file preview architecture

A service allowing users to upload and preview files should separate untrusted content zones from the main application.

Reference architecture:

```mermaid
flowchart TD
  U["User uploads file"] --> V["Validate type, size and policy"]
  V --> S["Quarantine / object storage"]
  S --> P["Preview service on isolated origin"]
  P --> I["Sandboxed iframe"]
  I --> A["Main application origin"]
  S --> D["Download as attachment"]
```

Principles:

- Store untrusted files in dedicated storage.
- Serve previews from a separate origin lacking main application session cookies.
- Do not share a broad cookie `Domain` between the app and preview host.
- Use sandboxed iframes with minimal permissions.
- Apply CSP `sandbox` and appropriate resource policies on preview responses.
- Use `attachment` for active formats if preview is unnecessary.
- Never allow previews to call internal APIs merely because the browser loaded the content.

For instance, an app at `app.example.com` can use a dedicated preview origin like `usercontent-preview.example.net`. Separating registrable domains reduces the risk of broad cookie `Domain` settings or subdomain misconfigurations placing preview content same-site with the app.

## 14. Why using only a subdomain may not be enough

Placing previews at `preview.example.com` creates a different origin from `app.example.com`, yet both hosts may remain same-site. If the application sets cookies with `Domain=example.com`, those cookies can be sent to matching subdomains.

This elevates risk if the preview host is misconfigured or compromised:

- Broad-`Domain` cookies can be sent to the preview host.
- A weak subdomain can weaken the entire site's trust boundary.
- `SameSite` does not isolate two same-site subdomains.
- Broad CORS or `postMessage` configs can leak data.

Prefer a preview origin on a separate site, free of login cookies and internal API access. If forced to use a same-site subdomain, use host-only cookies, never set a broad `Domain`, and audit every credential flow.

## 15. Minimal-privilege iframe preview example

Example of an application page embedding preview content:

```html
<iframe
  id="file-preview"
  src="https://usercontent-preview.example.net/files/preview-123"
  sandbox
  referrerpolicy="no-referrer"
  loading="lazy"
  title="Uploaded file preview">
</iframe>
```

This example grants no scripts, same-origin, forms, popups, or downloads. If the preview needs a specific feature, evaluate the corresponding token and add one permission at a time.

The parent page should also restrict frame sources with CSP:

```http
Content-Security-Policy: default-src 'self'; frame-src https://usercontent-preview.example.net
```

The preview response can restrict allowed embedding ancestors:

```http
Content-Security-Policy: sandbox; default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; frame-ancestors https://app.example.com
```

Replace the origins in the example with the application's actual origins. Inspect CSP headers behind CDNs/proxies and confirm the browser does not load preview content from hosts outside the allowlist.

## 16. When do previews need scripts?

Ideally, preview static content without JavaScript. If a format or viewer requires scripts:

- Run the viewer on a separate origin lacking app session cookies.
- Grant `allow-scripts` individually when needed.
- Do not grant `allow-same-origin` unless access to the preview origin's storage/APIs is necessary.
- Keep the CSP resource allowlist small.
- Never pass application tokens or credentials to preview scripts.
- Do not allow previews to perform top-level navigation or open popups unnecessarily.
- Validate `postMessage` communication by origin and schema.

Example granting only scripts:

```html
<iframe
  src="https://usercontent-preview.example.net/viewer/123"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  title="File viewer">
</iframe>
```

The iframe remains sandboxed and drops its real origin without `allow-same-origin`. Still, scripts can perform whatever network actions the browser allows; sandboxing does not replace CSP, server authorization, or egress controls.

## 17. Using CSP to restrict preview resources

A static HTML preview response needing no scripts can use a tight policy:

```http
Content-Security-Policy: sandbox; default-src 'none'; img-src data: blob: https://usercontent-preview.example.net; style-src https://usercontent-preview.example.net; font-src https://usercontent-preview.example.net; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors https://app.example.com
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
```

This policy is an example requiring tuning per viewer:

- `default-src 'none'` blocks non-allowlisted resources.
- `img-src` allows only chosen image sources.
- `connect-src 'none'` blocks fetch/XHR/WebSockets from the preview.
- `object-src 'none'` blocks plugin/object embedding.
- `base-uri 'none'` prevents altering the base URL.
- `form-action 'none'` blocks form submissions.
- `frame-ancestors` restricts sites permitted to embed the preview.
- `nosniff` lowers MIME sniffing risk in applicable contexts.

If the viewer needs to load images or call APIs, open only the exact origins/endpoints needed. Never replace the policy with `default-src *` or `unsafe-inline` just to fix preview errors.

If the viewer truly requires scripts, `allow-scripts` must be permitted in both the iframe attribute and the CSP `sandbox` response; adding it to only one layer leaves the other blocking scripts. Keep `allow-same-origin` disabled unless the preview's own origin/storage is required. The iframe example in the previous section runs scripts only when the response policy also permits scripts.

## 18. Handling untrusted HTML and SVG

HTML and SVG can contain active content or resource references. Never render them directly via `innerHTML` in the application origin.

Safer options:

1. Serve as `attachment` if preview is unneeded.
2. Convert server-side to a controlled static/inert format.
3. Render on a separate origin with CSP `sandbox`.
4. Embed using a sandboxed iframe with minimal permissions.
5. Use text rendering if the goal is merely viewing source.

SVG may be loaded as an image in some contexts with different limits than document navigation; behavior depends on usage. Never rely on `<img>` embedding to render every SVG harmless. For safe previews, rasterize or serve in an isolated context.

When displaying source text:

```js
const preview = document.querySelector("#source-preview");
preview.textContent = untrustedFileText;
```

`textContent` renders content as text instead of parsing it as HTML. This is the right choice when markup execution is unneeded.

## 19. PDF and formats with dedicated viewers

Modern browsers commonly include built-in PDF viewers, though implementation and isolation levels depend on the browser. Never assume every PDF viewer, plugin, or external desktop app shares the same sandbox.

For untrusted PDFs:

- Verify content type on the server.
- Consider `attachment` if inline viewing is unneeded.
- If previewing inline, use updated viewers and isolated origins.
- Never grant the viewer access to app sessions.
- Do not let the viewer arbitrarily exfiltrate data or load external resources if unneeded.
- Check printing, downloading, link opening, and navigation capabilities against product requirements.

If converting PDFs into images for preview, secure the conversion pipeline, bound page counts/sizes, and keep file-processing libraries updated. Rasterization can also face parser vulnerabilities or resource exhaustion.

## 20. Blob URLs are not sandboxes

`URL.createObjectURL()` creates a URL referencing a `Blob` or `MediaSource` in the browser:

```js
const blob = new Blob([untrustedText], {
  type: "text/plain",
});
const objectUrl = URL.createObjectURL(blob);
previewLink.href = objectUrl;
```

Blob URLs do not make content safe. For a Blob URL, the origin is tied to the creating environment under blob URL rules; creating a URL from the application page does not move the content into an isolated origin.

Never create Blobs containing untrusted HTML from the main origin and open them as a sandboxing technique. If HTML preview is needed, use a separate origin and CSP/iframe sandboxing. Revoke URLs when no longer needed:

```js
URL.revokeObjectURL(objectUrl);
```

Revoking object URLs frees resources and limits further URL usage; it does not replace content control.

## 21. Downloads from sandboxed iframes

Sandboxed iframes block downloads initiated by frame content by default. The `allow-downloads` token can permit download behavior:

```html
<iframe
  src="https://usercontent-preview.example.net/report"
  sandbox="allow-downloads"
  title="Document preview">
</iframe>
```

Grant this token only when the product genuinely requires downloading from inside the frame. Browsers may still enforce user activation, download policies, Safe Browsing, or other restrictions.

`allow-downloads` does not make downloaded files safe and does not verify file content. The server must still enforce appropriate `Content-Type`, `Content-Disposition`, filename handling, and malware scanning.

Avoid granting `allow-popups-to-escape-sandbox` or top-level navigation permissions just to open files in a new window; those tokens can let content escape intended restrictions.

## 22. postMessage between app and preview

If the app and preview need to exchange state, `postMessage` can be used. However, messages must be validated:

```js
const frame = document.querySelector("#file-preview");

window.addEventListener("message", (event) => {
  if (event.source !== frame.contentWindow) return;
  if (event.origin !== "null") return;

  const data = event.data;
  if (
    !data ||
    typeof data !== "object" ||
    data.type !== "preview-ready"
  ) {
    return;
  }

  markPreviewReady();
});
```

This example assumes scripts are permitted in both the iframe sandbox and the CSP `sandbox` response to report state, without `allow-same-origin`; the document's origin is opaque and `event.origin` serializes to the string `"null"`. The `null` value does not authenticate preview identity; checking `event.source` only binds the message to that frame's browsing context. Use such messages solely as unprivileged status signals, validate schema/size, and never trigger sensitive actions based on them. Nonces can correlate messages with a specific load, but do not turn untrusted content into a trusted source.

When sending messages from parent to an opaque iframe, browsers require a target origin matching the opaque origin; in practice `*` may be needed. Send only non-sensitive initialization data—never send tokens, personal data, or capabilities. Validate schemas and limit message size.

## 23. Origin: null and CORS

Some requests originating from opaque-origin contexts serialize as:

```http
Origin: null
```

Sources can include sandboxed iframes lacking `allow-same-origin`, certain `file` URLs, or `data` URL contexts, depending on browser and request type.

Never configure:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

as a way to allow a "valid file preview." Attackers can create their own opaque contexts and send requests from them. The `null` value identifies neither a specific identity nor a trusted source.

If data sharing with previews is necessary, use a specific separate origin, authenticate sessions/capabilities on the server, restrict endpoints, and validate the message protocol. CORS only governs JavaScript response reading; it does not replace authentication, CSRF defense, or authorization.

## 24. Content-Type and MIME sniffing

The server must return a `Content-Type` matching the representation:

```http
Content-Type: text/plain; charset=utf-8
X-Content-Type-Options: nosniff
```

Do not trust extensions or `Content-Type` declared on client upload. Users can rename files or alter multipart headers; the server must inspect content against allowlists and application policy.

`X-Content-Type-Options: nosniff` instructs browsers not to sniff MIME types in standard-governed contexts, especially scripts/styles. It does not turn HTML or SVG into harmless text and does not replace `Content-Disposition`, CSP, or origin isolation.

For untrusted content:

- Return accurate MIME types.
- Use `attachment` if inline rendering is unneeded.
- Use `text/plain` when displaying source text.
- Never serve uploaded HTML/SVG directly from an origin holding sessions.
- Never rely on filenames or extensions as the sole security check.

## 25. Content-Disposition and filenames

When downloading untrusted files, the server can return:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Filenames must be normalized and encoded according to HTTP header rules. Never put raw user-supplied filenames into headers; prevent CR/LF injection, path separators, special device names, and misleading extensions.

`attachment` reduces the chance of the browser rendering responses directly in a tab, though it does not stop users from opening files after saving. OS warnings/quarantine are a separate layer and not a browser guarantee.

## 26. Controlling preview data and APIs

Previews should never receive main application session cookies or bearer tokens. If a preview must fetch metadata, issue a short-lived capability with a narrow scope:

- Allow reading only one specific file.
- Enforce short expiry and revocation support.
- Disallow listing files or browsing directories.
- Do not let that token call other account APIs.
- Avoid placing tokens in URLs where possible; URLs frequently appear in logs/referrers/telemetry.
- Never send capabilities via `postMessage` to unverified contexts.

The server must still check permissions on every request. A sandboxed iframe cannot replace endpoint authorization.

If private files require preview, you can use expiring signed URLs, host-only cookies on the preview origin, or an authenticated proxy mechanism. Evaluate token leakage risks and cache policies before choosing.

## 27. Resource limits during parsing/preview

Browser privilege sandboxes do not prevent all resource exhaustion. A file can be massive, heavily compressed, or force parsers to consume CPU/memory.

Set limits on:

- Maximum upload size.
- Decompressed size and compression ratio.
- Number of pages/images/entries to render.
- Processing time and preview duration.
- Concurrent conversion workers/processes.
- Pixel dimensions, frame count, and media duration.
- Number of subresource requests a viewer is permitted to make.

For instance, a tiny archive can decompress into huge data; an image with extreme dimensions can cause browsers or converters to exhaust memory. Check limits both before and during parsing.

## 28. Quarantine and server-side file handling

An upload pipeline may include:

1. Receiving files into a quarantine zone.
2. Generating internal storage names instead of using client names directly.
3. Checking size, extension, MIME, and signatures/magic bytes.
4. Scanning for malware or invoking format-specific processors.
5. Bounding extraction and conversion inside isolated workers.
6. Publishing preview output only after policy permits.
7. Serving previews from an isolated origin.

MIME sniffing, signature checks, and malware scanning all have limits. No single step proves a file is completely safe. Converters also handle untrusted inputs, so isolate converter processes, patch dependencies, and enforce separate quotas and timeouts.

## 29. Browser process sandbox

Browsers normally isolate renderer processes and apply OS-level restrictions to reduce the chance that a renderer flaw compromises the entire machine. Exact designs vary by browser, OS, version, and content type.

This is defense-in-depth:

- Reduces renderer access to filesystems/processes.
- Restricts communication between renderer and browser processes via checked IPC.
- May isolate sites/processes depending on browser architecture.
- Combines OS and browser exploit mitigations.

Web developers cannot replace or fully configure process sandboxes with HTML attributes. Nor should process sandboxing serve as an excuse to let file previews run same-origin scripts or receive application tokens.

## 30. When to use iframes, attachment, or static conversion?

| Need | Typically appropriate approach |
| --- | --- |
| Download original file to device | `Content-Disposition: attachment`, accurate MIME, and safe filename |
| View HTML/XML source | Return `text/plain` and render with `textContent` |
| Preview untrusted HTML | Separate origin, sandboxed iframe, strict CSP |
| Preview untrusted SVG | Rasterize or separate origin with sandbox/CSP |
| Preview PDF | Updated viewer on isolated origin or `attachment` |
| Preview raster images | Limit dimensions/size and serve with accurate MIME |
| Document conversion | Isolated worker/process, quotas, and timeouts |

No single approach fits every format. Choose based on active content, interactivity needs, and file source trust.

## 31. Testing file sandboxes with DevTools

Practice in staging/labs with mock files. Never open real malicious files or test payloads on production accounts.

### Step 1 — Inspect preview responses

Open DevTools → Network and select the preview file request. Inspect:

- `Content-Type`.
- `Content-Disposition`.
- `X-Content-Type-Options`.
- `Content-Security-Policy`.
- `Referrer-Policy`.
- `Cache-Control`.

Verify the response comes from the separate preview origin and carries no app session cookies.

### Step 2 — Inspect iframe sandbox

In Elements, inspect the `sandbox` attribute and granted tokens. Test a lab page with scripts/forms/popups/downloads to confirm those capabilities are blocked.

### Step 3 — Inspect origin

Inside the preview context, observe `location.origin` and request `Origin`. If the iframe is opaque, requests may send `Origin: null`. Verify the server does not permit `null` as a trusted origin.

### Step 4 — Inspect CSP

Open Console to check for resources/scripts/forms blocked by CSP. Verify response headers rather than relying only on `<meta>` tags.

### Step 5 — Test navigation and popups

Test `target="_top"` links, `window.open`, and form submissions in a lab file. Verify sandbox tokens do not open privileges beyond requirements.

### Step 6 — Test downloads

Attempt a download from an iframe lacking `allow-downloads` and then in a lab frame with the token. Observe browser policy/user activation; confirm file responses still carry proper `Content-Disposition` and MIME.

### Step 7 — Test postMessage

Send valid messages, wrong origin, wrong source, and invalid schemas. Verify the parent ignores invalid messages; never use wildcard target origins for sensitive data.

### Step 8 — Inspect cookie boundaries

Compare request cookies on the app origin and preview origin. Verify host-only app session cookies are not sent to the preview host.

## 32. Troubleshooting common issues

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Preview scripts do not run | Iframe/CSP sandbox blocking scripts | Grant `allow-scripts` only if truly needed after risk review |
| Preview cannot read storage | Opaque origin from sandbox | Design preview without relying on app storage; use restricted APIs |
| Request carries `Origin: null` | Opaque origin or `file`/`data` context | Never allow `null` as a trusted identity |
| Same-site preview sends app cookies | Broad cookie `Domain` or preview uses same-site subdomain | Use host-only cookies and a separate site |
| Download from iframe blocked | Missing `allow-downloads` or browser policy | Grant token only when needed and check user activation |
| Opened popup remains restricted | Popups inherit sandbox | Never grant `allow-popups-to-escape-sandbox` without a threat review |
| CSP blocks images/fonts | Missing from resource allowlist | Add only exact required sources |
| HTML preview runs in app origin | File served inline on app host | Use `attachment` or an isolated preview origin |
| HTML Blob retains app privileges | Blob URL bound to creator origin | Never treat Blob URLs as sandboxes; use a separate origin |
| PDF preview fails | Viewer/browser policy or file parser | Use updated viewer, `attachment`, or isolated conversion |
| Large file hangs tab | Missing size/parse-time limits | Quotas, timeouts, worker/process isolation |
| `postMessage` ignored | Opaque origin or mismatched source/origin check | Design strict handshakes and never send secrets to opaque contexts |

## 33. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Once downloaded, the file is inside the browser sandbox." | The file is saved to disk; how it opens later depends on browsers, the OS, and other apps. |
| "`Content-Disposition: attachment` is a sandbox." | `attachment` requests downloading; it does not sandbox the file when opened. |
| "Iframe sandbox eliminates all network requests." | Sandboxes restrict many document capabilities but do not replace firewalls, CSP, or server authorization. |
| "`Origin: null` means a safe file." | `null` can represent many opaque contexts; it is not a trusted identity. |
| "`allow-scripts` only lets scripts run without other security effects." | Scripts can manipulate DOM, send requests, and exploit remaining context privileges. |
| "`allow-same-origin` is always harmless." | Combined with `allow-scripts` on same-origin content, it can neutralize the sandbox. |
| "Blob URLs create a new origin." | Blob URLs attach to the creator origin under blob URL rules; they do not isolate content. |
| "`nosniff` makes uploaded HTML unexecutable." | `nosniff` has specific scope; it does not replace `attachment`/origin isolation/CSP. |
| "PDF viewers are always completely safe." | Viewers have their own implementations and sandboxes; updates, limits, and isolation are still needed. |
| "Malware scanning proves a file is clean." | Scanners reduce risk but cannot guarantee catching every payload or parser bug. |

## 34. File sandbox design checklist

- Treat every user/external file as untrusted data.
- Distinguish iframe sandbox, CSP sandbox, opaque origin, process sandbox, and OS quarantine.
- Never preview untrusted HTML/SVG directly on an origin holding sessions.
- Prefer a separate preview origin/site without login cookies.
- Start with tokenless iframe `sandbox`; add only necessary permissions.
- Avoid `allow-scripts` combined with `allow-same-origin` for untrusted same-origin content.
- Apply CSP `sandbox` and resource allowlists on preview responses.
- Use `frame-src` on the app and `frame-ancestors` on previews to restrict embedding.
- Use `attachment` for active formats when inline preview is unnecessary.
- Return accurate `Content-Type` and `X-Content-Type-Options: nosniff`; do not rely on `nosniff` as the sole layer.
- Never allow CORS `Origin: null` as a trusted source.
- Never treat Blob URLs or `file://` as sandboxes.
- Validate file signatures, sizes, decompression ratios, and parser limits.
- Run converters/scanners in isolated workers/processes with quotas and timeouts.
- Never pass app sessions/tokens into previews; use narrow, short-lived capabilities when needed.
- Validate source, origin, schema, and size of `postMessage`.
- Permit downloads from iframes only when required by the use case.
- Audit cookie `Domain` and separate previews from app credentials.
- Test navigation, popups, forms, scripts, downloads, and storage on target browsers.

## 35. Self-check questions

1. Why is "file sandbox" not a single mechanism applying to all files?
2. Which capabilities does iframe `sandbox` restrict by default?
3. What do `allow-scripts` and `allow-same-origin` mean?
4. Why is combining those two tokens dangerous for same-origin iframes?
5. How do opaque origins affect SOP and the `Origin` header?
6. Why must CORS `Origin: null` not be allowed as a trusted identity?
7. How does CSP `sandbox` differ from iframe `sandbox` in configuration location?
8. How does `Content-Disposition: attachment` differ from sandboxing?
9. Why is a downloaded file not automatically sandboxed when opened?
10. Why are Blob URLs not an origin isolation mechanism?
11. When should `textContent` be used instead of rendering an HTML preview?
12. Why must a separate preview origin avoid broad cookie `Domain` settings?
13. Does `allow-downloads` guarantee downloaded files are safe?
14. What resource limits should apply to file parsers?
15. What should be inspected in DevTools to verify sandbox policy?

**Key takeaway:** Untrusted files must be isolated at the right layer: iframe `sandbox` and CSP `sandbox` restrict the document; opaque origins reduce origin privileges; browser process sandboxes and OS quarantine are separate enforcement layers. `attachment` only controls how the browser handles download responses, not sandboxing files when opened. Preview HTML/SVG on a separate origin, grant minimal sandbox tokens, control MIME/CSP/cookies/`postMessage`, and enforce parser resource limits. Never trust `Origin: null`, Blob URLs, or malware scan results as proof a file is safe.
