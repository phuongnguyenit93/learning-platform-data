# Testing Editors, Previews, and Exports

## Objectives and Scope

Rich text editors allow users to create structured content such as paragraphs, headings, lists, links, images, and tables. Content typically passes through multiple stages: keyboard input, clipboard paste, file drag-and-drop, saving to the server, previewing, sharing, and exporting to HTML or PDF. Each stage may use a different parser, component, or renderer. Content handled safely in the editor can still become XSS in the preview, trigger unintended resource loads during export, or expose raw HTML via an API.

Security testing must follow the entire content lifecycle and verify each display surface. Do not test the sanitizer once and conclude the editor is safe. You must test how the editor receives data, how the server validates and sanitizes it, how previews isolate content, how exports generate files, and how clients download files.

This lesson belongs to the **HTML Uploads and Rich Content** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides designing controls for untrusted data entering and leaving the application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, and JSON contexts. For editors, previews, and exports, the goal is to keep rich text data within proper trust boundaries across every input, storage, rendering, and conversion step.

Core principles:

- Treat content entered, pasted, imported, or uploaded by users as untrusted, even when filtered client-side by the editor.
- The server is the authoritative enforcer of the sanitizer policy; do not trust sanitization results produced solely in the browser.
- Previews must use processed content and be isolated from the main application's origin, cookies, and storage.
- Each export target needs dedicated controls: HTML, PDF, email, or document formats each have distinct parsers.
- Test content, metadata, URLs, filenames, download headers, caches, and resources loaded during rendering.
- Use harmless test canaries, browser automation, and isolated environments; never test destructive payloads in production.

## 1. Mapping the Editor -> Preview -> Export Flow

Before writing tests, map every point where content can be parsed or rendered. A typical flow:

```text
User types / pastes / drags & drops / imports
                 |
                 v
        Editor UI and clipboard handlers
                 |
                 v
      Request validation + upload limits
                 |
                 v
        Server-side parser / sanitizer
                 |
                 v
      Store source revision + derivative
                 |
          ┌──────┴────────┐
          v               v
      Preview API      Export worker
          |               |
          v               v
  Isolated preview    HTML/PDF/document
          |               |
          v               v
    Browser render    Download response
```

At each arrow, identify:

- What form is the data in: raw HTML, editor document model, sanitized HTML, URL, file bytes, or export artifact?
- Which parser or renderer will process the data?
- Which sanitizer policy/version is applied?
- Can the data make network calls, read files, or access the DOM, cookies, or storage?
- Who is authorized to read the source content, preview, and exported file?
- Are there any caches or derived copies still holding stale content?

Do not assume content sanitized at one step remains safe across every subsequent step. When content moves from HTML to PDF or email, the target renderer has its own grammar and resource-access capabilities.

## 2. Testing Input Inside the Editor

Editors receive content through multiple channels. Testing only keyboard typing in the editing pane misses paste, drag-and-drop, import, embeds, and direct API calls.

### 2.1. Keyboard Input and Editing

Verify:

- Text containing `<`, `>`, `&`, quotes, and Unicode renders literally as text when markup is not requested.
- Content containing strings resembling HTML or template syntax is not automatically interpreted as unintended structure.
- The toolbar only generates nodes/marks permitted by policy.
- Users cannot inject event handlers, scripts, forms, iframes, or arbitrary attributes through dialogs/toolbars.
- Editing a sanitized segment does not accidentally turn the remainder into raw HTML or bypass the sanitizer.
- Undo/redo and autosave do not submit or restore an unchecked version as published content.

The editor model should use a typed data structure (document tree/AST) if supported by the framework. If the editor manipulates HTML directly, every HTML input entry point must be inspected and processed by a suitable parser/sanitizer; do not use regex to filter markup.

### 2.2. Clipboard Paste

The clipboard can carry HTML from websites, email clients, office suites, or formatted documents. Pasted HTML can include styles, links, metadata, embedded objects, or attributes that the editor cannot create via its toolbar.

Test these scenarios:

- Paste plain text: preserves content without generating unintended markup.
- Paste rich HTML: keeps only elements/attributes in the editor's allowlist.
- Paste content with event attributes, script-like elements, iframes, forms, SVG, or foreign namespaces: strips or converts to text per policy.
- Paste links with disallowed schemes: strips the link or preserves the label as text.
- Paste valid tables, lists, headings, and inline formatting: preserves supported structure cleanly.
- Paste malformed HTML or deeply nested markup: parser handles it reliably without freezing the UI or creating a DOM that diverges from the server.
- Paste oversized content: enforces byte, node count, depth, and processing-time limits.

Do not inspect only the HTML source displayed by the editor. Inspect the final DOM and the payload sent to the server; some editors retain hidden markup inside internal models or metadata.

### 2.3. Drag-and-Drop and Image Uploads

Drag-and-drop can deliver files, HTML fragments, or URLs from another browser window. Verify:

- Only file types and sizes permitted by the endpoint are accepted.
- Client-supplied filename, extension, MIME type, or dimensions are not trusted.
- Object names and storage keys are server-generated; filenames remain validated metadata only.
- Files are placed in quarantine prior to scanning/parsing and publishing.
- Images are decoded with a safe library enforcing pixel, frame, and memory limits.
- External image URLs are not automatically fetched by the server; if URL import is supported, a dedicated SSRF policy is enforced.
- The editor does not insert uploaded SVGs or HTML directly into the DOM as trusted markup.

Test both pasting images from the clipboard and dragging files from the filesystem. The two paths may invoke different handlers.

### 2.4. Importing Existing Content

If the editor supports importing HTML, Markdown, DOCX, or other formats, each importer is a parser boundary. Test:

- Validly formatted files, invalid files, and files with spoofed extensions.
- Documents containing embedded objects, macros, external links, images, and metadata.
- The importer does not execute macros, scripts, or external resources.
- Page count, node count, image count, archive size, and parse time are bounded.
- Import output is converted into the document model or policy-sanitized content; raw markup is never kept for direct rendering.

Do not reuse import output as trusted content merely because the library parsed it without error.

## 3. Testing the Server-Side Sanitizer

Client-side filtering improves editor UX but is not a security boundary. Users can call the API directly or tamper with requests. The server must re-sanitize and validate before publishing.

### 3.1. Allowlist Verification

Build a test matrix for elements, attributes, and URLs:

| Group | Test Coverage | Expectation |
| --- | --- | --- |
| Basic elements | `p`, `strong`, `em`, `ul`, `li`, `blockquote` | Retained if in policy. |
| Dangerous elements | `script`, `object`, `embed`, `iframe`, `form` | Stripped or handled under a very narrow policy. |
| Event attributes | `onclick`, `onerror`, `onload` | Absent from sanitized output. |
| URL schemes | `https`, `http`, `mailto`, `javascript`, `data` | Retain only policy-approved schemes per attribute. |
| Styles | `style`, CSS URLs, out-of-allowlist properties | Stripped or sanitized by a dedicated CSS parser. |
| Namespaces/embeds | SVG, MathML, custom elements | Rejected or handled by the corresponding policy/parser. |
| Unknown attributes | Attributes unused by the product | Stripped. |

The actual policy depends on product features. Do not copy an example allowlist without evaluating all supported browsers and renderers.

### 3.2. Client and Server Consistency

The editor may pre-sanitize to avoid displaying dangerous content while authoring, yet the server must still enforce the authoritative policy. Test:

- Bypass the client sanitizer and send requests directly to the API.
- Submit the same document via the editor UI and via the API; the server produces output under the same policy.
- Confirm the client cannot set `isSanitized`, `trustedHtml`, or policy version flags to bypass server processing.
- Confirm the server does not trust browser-submitted pre-sanitized HTML.
- Verify consistency between draft preview and published content; drafts are also untrusted data.

Never use client sanitizer output as justification to skip server validation.

### 3.3. Parser Differentials and Idempotence

Browsers, editors, server sanitizers, and export renderers may parse malformed HTML differently. Test unusual nesting structures, entities, comments, duplicate attributes, and namespaces to confirm sanitized output still satisfies the policy when re-parsed by a browser.

Do not blindly require sanitizers to be idempotent. Some sanitizers alter output on a second run; what must be verified is:

- Re-parsed output does not produce dangerous out-of-policy structures.
- No regex post-processing step invalidates sanitizer guarantees.
- If the pipeline runs the sanitizer multiple times, results remain consistent with the tested contract.
- Raw source, sanitized derivative, and policy/library versions are clearly distinguished.

## 4. Testing Previews

Previews typically display unpublished content for author review. This is a sensitive surface because content may not have undergone final moderation and is often opened inside an authenticated, privileged session.

### 4.1. Previews Must Use the Same Server Policy

Previews should target an explicit revision and retrieve the server-generated sanitized derivative. Do not render raw drafts directly simply because the viewer is the author.

Verify:

- Draft previews and published views enforce corresponding policies with explicit versions.
- When the sanitizer errors, times out, or encounters an unsupported structure, preview fails closed or shows safe plain text; never fall back to raw HTML.
- Preview does not accept client parameters to disable the sanitizer or enable raw mode.
- Users can preview only content they are authorized to access.
- Preview shows the exact revision being edited; do not mix raw content from a new revision with an old derivative.
- Preview caches are partitioned by user/tenant/revision and never share private drafts.

### 4.2. Isolate Previews from the Main Application

If previews must render HTML, prefer serving from a separate origin without the main application's cookies or storage. Use a minimal-privilege `sandbox` iframe without granting script execution or same-origin access unless required. The exact configuration must be tested in target browsers.

Controls:

- Use a dedicated preview origin that does not share session cookies with the main application.
- Set `sandbox` on the iframe; grant only each genuinely needed capability.
- Do not routinely add `allow-scripts` or `allow-same-origin`; evaluate combined permissions carefully as they can weaken isolation.
- Apply a strict CSP to previews, such as blocking scripts, objects, and external connections as needed.
- Prevent previews from accessing the parent DOM, `localStorage`, `IndexedDB`, or application APIs.
- Use `postMessage` with origin/source validation and an explicit data schema if communication is needed.
- Keep tokens or secrets out of preview URL query strings.

Do not treat iframe sandboxing as a replacement for a sanitizer. Content must still be sanitized; sandboxing is an additional isolation layer.

### 4.3. External Resources and URLs

Previews may load images, fonts, videos, or iframes from URLs inside content. This can expose viewer IPs, target-domain cookies, referrers, or access metadata. If the server fetches URLs to build previews/thumbnails, SSRF can occur.

Test:

- URL schemes and hosts are validated per policy.
- Previews do not auto-fetch external resources if unnecessary for the product.
- If external images are allowed, use a controlled proxy/cache and never send user credentials.
- Server-side fetches block loopback, private, link-local, and metadata destinations; handle DNS/rebinding, redirects, and IP resolution under an SSRF policy.
- `referrerpolicy`, CSP `img-src`, and appropriate headers minimize leakage when browsers load resources.
- Draft content cannot trigger requests to internal endpoints through the renderer.

### 4.4. Preview Caching and Permissions

Draft previews are usually private. Verify:

- Responses include appropriate `Cache-Control`, typically `private` or `no-store` for sensitive drafts.
- Cache keys include tenant, owner, revision, and policy version if caching is used.
- CDNs/proxies cannot serve one user's preview to another user.
- Unguessable preview URLs are not used in place of authorization.
- When a draft is deleted or permissions are revoked, previews and associated caches are invalidated.

## 5. Testing HTML Exports

HTML exports may be downloaded, emailed, or re-hosted on another origin. Do not assume output is safe merely because the preview page rendered cleanly.

Verify:

- Export uses the sanitized derivative or runs the authoritative sanitizer pipeline before generating the file.
- Titles, headings, alt text, link labels, filenames, and metadata are encoded for the proper HTML context.
- Raw content is never concatenated into HTML templates.
- Link and image URLs are parsed/allowlisted per policy; dangerous schemes or internal URLs are absent.
- No out-of-policy scripts, event handlers, forms, `object`, or `embed` elements are exported.
- CSS is constrained; user-controlled style sources are not placed into export templates.
- External resources are not auto-fetched during export unless required.
- Exports specify UTF-8 charset and the accurate media type.
- Files carry appropriate CSP or hosting/download policies if served directly in a browser.

Test exports by opening the file in a clean test browser profile and checking the DOM, network requests, console, and navigation. Do not merely grep for `<script>` in source, as XSS can arise through many constructs or URL contexts.

### 5.1. Standalone HTML Exports

If HTML files are downloaded and opened by users, consider:

- Serving from a separate origin or forcing download rather than inline view if in-app viewing is unnecessary.
- Using `Content-Disposition: attachment` when the intent is download.
- Using `X-Content-Type-Options: nosniff` and `Content-Type: text/html; charset=utf-8` if served as HTML.
- Avoiding embedding session tokens, API keys, internal data, or unnecessary information.
- Excluding raw sources or debug metadata from comments or hidden fields.

HTML files opened from local disk have different origin and browser behavior than pages inside the application; still inspect content, external resources, and scripts.

## 6. Testing PDF and Document Exports

PDF/document exports typically use a server-side renderer. Depending on the engine, the renderer can parse HTML/CSS, load images/fonts, read files, or run scripts. This is a distinct trust boundary.

### 6.1. PDF Renderers

Verify:

- The renderer receives sanitized HTML or a validated document model, never arbitrary raw HTML.
- JavaScript is disabled in the renderer unless required.
- External URL/resource loading is disabled or allowlisted.
- `file://` and filesystem access outside designated asset directories are blocked.
- The renderer cannot access internal networks or metadata services.
- CPU, memory, wall-clock time, page count, image pixels, and output bytes are bounded.
- Execution runs inside an isolated process/container with minimal OS privileges.
- Temporary files and browser profiles are purged when jobs succeed or fail.

PDF engines may rely on headless browsers or specialized libraries. Test the actual deployed configuration; do not assume safety merely because JavaScript is turned off.

### 6.2. DOCX and Other Document Formats

Importers/exporters for DOCX, ODT, or Office formats may process ZIP containers, XML, embedded objects, external relationships, hyperlinks, and macros. Test:

- Macros and embedded objects are not executed.
- External relationships are not arbitrarily fetched.
- ZIP entry counts, expanded bytes, XML depth, and media sizes are bounded.
- Exports do not inject raw HTML/scripts into inappropriate fields or relationships.
- Filenames, metadata, and document properties do not leak internal information.
- Generated files pass structural validation and open cleanly in target viewers.

### 6.3. Filenames and Response Headers

Export filenames can originate from user-entered titles. Never interpolate them directly into the `Content-Disposition` header.

- Strip CR/LF and control characters per policy.
- Use framework/standard APIs to construct `Content-Disposition` and encode filenames properly, including Unicode.
- Build safe filenames, cap length, and provide an ASCII fallback if needed.
- Never place filesystem paths or object storage keys in headers.
- Verify appropriate `Content-Type`, `Content-Length` or streaming behavior, and `X-Content-Type-Options`.
- Re-check file download authorization at download time; temporary URLs require appropriate expiry and scope.

## 7. Testing Consistency Across Editor, Preview, and Export

A single revision must behave consistently under policy even though each output target has its own encoding.

| Item | Editor | Preview | Export |
| --- | --- | --- | --- |
| Content source | Untrusted input/draft model | Server-sanitized revision | Sanitized derivative or validated export pipeline |
| Sanitizer | Client filtering for UX only; server authoritative | Uses versioned server policy | Uses policy suited to export target |
| Rendering | Safe DOM binding in editor | Isolated origin/iframe | Sandboxed renderer or file download |
| URLs | Parse/validate on link creation | No out-of-policy external resource loads | Validate scheme/host and external resources |
| Permissions | Edit only permitted content | Preview only authorized content | Enforce export/download authorization |
| Cache | Scoped local draft | Partitioned by user/tenant/revision | Artifact bound to owner, revision, and expiry |

HTML previews and PDF exports do not need identical byte outputs. Ensure they represent the same permitted content and introduce no additional dangerous capabilities.

### 7.1. Policy Versions and Stale Outputs

Sanitized derivatives and export artifacts should record:

- Content ID and source revision.
- Sanitizer policy version.
- Sanitizer library/version.
- Export renderer/version and relevant configuration.
- Creation timestamp and artifact status.

When policies or libraries change, mark outdated derivatives/exports stale according to the threat model. Stop serving artifacts known to carry risk. Regenerate from retained raw sources where allowed, or require users to re-export.

### 7.2. Do Not Use a Single Safe Flag for All Outputs

Avoid generic metadata such as `isSafe=true` or `trustedContent=true` that lets every renderer skip checks. Use specific semantic states such as `sanitizedHtmlPolicyV4`, `exportHtmlV2`, or dedicated types/DTOs. Sanitized HTML is not automatically safe for scripts, CSS, URLs, SQL, or logs.

## 8. Testing Authorization and Privacy

Editors, previews, and exports frequently contain unpublished data. Test permissions at every operation:

- User A cannot retrieve User B's raw content, preview, or export.
- Tenant A cannot use Tenant B's artifact IDs or URLs.
- Permission to view sanitized content does not automatically grant permission to view raw source or edit.
- Draft preview permissions are checked on the server rather than relying on unguessable URLs.
- Export jobs run under a verified identity/tenant; never accept owner from arbitrary input.
- Background workers verify the artifact belongs to the right content revision and owner before publishing.
- Temporary download URLs enforce expiry, scope, and cannot have object keys arbitrarily swapped.
- When user permissions are revoked or content is deleted, related caches, previews, and artifacts are invalidated per policy.

Do not test only the preview/export creation endpoint. Also test status, retry, download, thumbnail, attachment, and artifact-retrieval APIs.

## 9. Canary Test Suite for Editor, Preview, and Export

Use harmless canary strings to confirm data is not interpreted as code. Executing actual actions is unnecessary.

| Canary | Editor | Preview | HTML/PDF Export |
| --- | --- | --- | --- |
| `Plain text & < > " '` | Displays literally as text | Creates no elements | Encoded properly for target |
| `{{ 3 * 7 }}` | Displays literally if plain text | No template evaluation | No template evaluation |
| `</script>` | Preserved as data | Does not terminate script context | Does not break export markup |
| `<b>sample</b>` | Creates bold only on intentional rich text action | Per policy; plain text does not become HTML | Per export policy |
| Link with disallowed scheme | UI does not create an active link | Stripped or neutralized | Does not become an active hyperlink |
| URL with `&`, `%`, `#`, and Unicode | Preserves exact value | Link/query round-trips accurately | URL serialized per component |
| Filename with quotes, CR/LF, and Unicode | Displays metadata as text | Creates no headers | Valid download filename, no header injection |

Verify both post-parse values in the browser and final artifacts. Strings in HTML source may be properly encoded while a renderer still issues unintended network requests.

## 10. Browser Automation and Integration Testing

Browser tests should run in a clean test profile with synthetic data and an isolated staging origin. Suggested steps:

1. Open the editor and create a document with valid text, headings, links, lists, and images.
2. Paste HTML from fixtures containing disallowed elements/attributes.
3. Save the document; verify the server returns the revision and policy version.
4. Open the preview in an isolated context; inspect DOM, console, network, and storage boundaries.
5. Open the same revision in published view; verify policy consistency.
6. Export HTML/PDF; check headers, filename, output size, and download permissions.
7. Open the artifact in a clean viewer/browser; inspect external requests and content behavior.
8. Bump the policy version in the test environment; verify stale derivatives/artifacts are regenerated or no longer served.
9. Attempt to access the same preview/export as a different user or tenant; verify 403/404 per policy.

Tests should assert concrete invariants: no event handlers in the DOM, no script execution, no out-of-allowlist external network requests, no access to main application storage/cookies, and no raw source/secrets in responses.

### 10.1. Testing Errors and Resource Limits

- Content exceeding size, node count, or nesting depth is rejected cleanly.
- Sanitizer/parser timeouts prevent jobs from running indefinitely.
- PDF renders exceeding page/time/output limits are terminated and temp files cleaned up.
- Worker crashes do not publish partial artifacts.
- Retrying the same export job does not duplicate artifacts or quota charges unexpectedly.
- Full queues return appropriate status codes without hanging editor requests indefinitely.
- Cache misses or stale policies never fall back to raw output.

## 11. Failure-Mode Test Matrix

| Test Category | Editor | Preview | Export |
| --- | --- | --- | --- |
| XSS/HTML injection | Paste, toolbar, DOM model | DOM parse and iframe isolation | HTML renderer/browser open |
| URL policy | Link dialog, pasted URLs | Navigation and resource loads | Hyperlinks/resources in artifact |
| File upload | Type/size/signature/quarantine | Image preview decoder | Embedded media/PDF renderer |
| Access control | Edit ownership | Draft visibility | Export/download authorization |
| Data leakage | API payloads/autosave | Cache, URLs, console, storage | Metadata, filenames, document properties |
| Resource exhaustion | Large paste/document | Parser/render limits | Page/pixel/expanded-size/CPU limits |
| Versioning | Draft revisions | Sanitizer policy version | Renderer/policy artifact version |
| Error handling | Validation messages | Sanitizer/preview failure | Export job failure/download retry |

## 12. Common Implementation Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Sanitizing only on the client | Direct API calls can submit unprocessed HTML. | Authoritative server-side sanitization before publishing. |
| Preview rendering raw drafts | XSS runs inside an authenticated user's session. | Preview uses sanitized revisions and isolation. |
| Preview sharing origin and cookies with the app | Content can access session resources or the app DOM. | Separate origin, iframe `sandbox`, and CSP. |
| Preview auto-fetching external URLs | Leaks IP/referrer or causes SSRF if fetched by server. | URL policy, network blocking, and controlled resource proxy. |
| Export using raw HTML | Downloaded artifacts can contain dangerous markup. | Sanitize/validate via the export pipeline. |
| PDF renderer having broad network/filesystem access | Can read internal resources or server files. | Isolated worker, resolver allowlists, and egress restrictions. |
| Using one policy/flag across all sinks | HTML-safe content mistaken for JS/URL/PDF-safe. | Target-specific policies and serializers. |
| Unchecked filenames/headers | CR/LF or metadata causes response header injection/leakage. | Standard filename builders and header APIs. |
| Unpartitioned preview/export caches | Leaks drafts or artifacts across users/tenants. | Cache keys scoped by owner/tenant/revision and policy. |
| Ignoring policy versions | Outdated artifacts continue being served after tightening policies. | Versioned derivatives and stale detection. |
| Testing only the toolbar, skipping paste/import | Misses rich HTML entry paths. | Test all input channels. |
| Scanning only strings in HTML source | Misses parser behavior and network side effects. | Browser integration tests with DOM/network assertions. |

## 13. Review Checklist

- [ ] Mapped all input channels: typing, paste, drop, upload, import, API, and autosave.
- [ ] Client filtering supports UX only; the server performs authoritative sanitization and validation.
- [ ] Editor model and toolbar emit only permitted structures; paste/import have dedicated tests.
- [ ] Image/file uploads enforce size/type/parser limits, quarantine, and policy scanning.
- [ ] Raw drafts are never rendered directly; sanitizer failures do not fall back to raw.
- [ ] Previews use the right revision/policy and are isolated via origin/iframe `sandbox` and strict CSP.
- [ ] Previews cannot access cookies, storage, or the main application DOM.
- [ ] External resources and server-side fetches enforce allowlists/SSRF controls; arbitrary URLs are not auto-loaded.
- [ ] Preview caches are partitioned by user/tenant/revision with proper invalidation.
- [ ] HTML exports use sanitized content, context-appropriate serializers, UTF-8, and accurate media types.
- [ ] PDF/document renderers run isolated, lack broad filesystem/network access, and enforce resource limits.
- [ ] Filenames, `Content-Disposition`, metadata, and download URLs are generated safely.
- [ ] Export/download authorization is re-checked; artifacts do not leak raw sources or secrets.
- [ ] Sanitizer policy/library and renderer versions are recorded on derivatives/artifacts.
- [ ] Stale detection, re-sanitization/re-export, and cache invalidation exist for policy changes.
- [ ] Browser automation covers DOM, console, network, storage, navigation, and opening artifacts in clean profiles.
- [ ] Tests cover cross-user/tenant access, sanitizer/renderer failures, resource limits, retries, and cleanup.

## Conclusion

Testing editors, previews, and exports must span the entire rich-content lifecycle—from typing, pasting, uploading, and importing through storage, rendering, and artifact download. Client-side filtering does not replace server-side sanitization; previews must use processed revisions and be isolated from the main application; exports need dedicated pipelines for HTML, PDF, or document formats because each renderer has its own parser and resource-access privileges. Inspect DOMs, networks, caches, authorization, filenames/headers, resource limits, and policy versions rather than merely searching for dangerous strings in HTML source. An end-to-end test suite on staging with clean browser profiles and harmless canaries catches bugs at the seams between editor, preview, worker, and export.
