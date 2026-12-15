# Content-Type Handling: Controlling How Browsers Interpret Content

When an application returns data to a browser, the response typically includes a `Content-Type` header declaring the content type—such as HTML, JSON, CSS, JavaScript, an image, or a downloadable file. The browser uses this content type alongside request context, other headers, and platform rules to decide how to process received bytes. If the server declares the wrong content type, omits charset, permits browser sniffing, or serves user-uploaded files under the same origin as the application, data may be interpreted in unintended ways.

**Content-Type handling** involves selecting, emitting, and validating media types and related metadata for requests and responses. Within the browser attack surface, the focus is ensuring browsers interpret content according to intent: text must be displayed as text, JSON must be processed as data, scripts/styles must have valid types and sources, and untrusted files must be distributed with appropriate boundaries. An accurate header does not sanitize content itself; it helps browsers and intermediaries apply the right processing behavior.

Within the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, inventory HTML, JSON, JavaScript, CSS, SVG, uploaded files, exported files, and CDN-distributed content. For each content-delivery path, identify the data source, actual media type, effective headers, browser handling behavior, and serving origin. The objective is to reduce MIME confusion, unintended content sniffing, and execution of untrusted content in privileged contexts.

## 1. What Are Content-Type and Media Types?

The HTTP `Content-Type` header describes the media type of the message body. Values typically comprise a media type optionally accompanied by parameters such as `charset` or `boundary`.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff

<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <title>Account page</title>
  <body>Hello</body>
</html>
```

Common media types:

| Media type | Common purpose | How browsers/applications handle it |
|---|---|---|
| `text/html` | HTML document | Parses markup and may load/execute resources per policy |
| `text/plain` | Plain text | Displays content as text per browser handling |
| `application/json` | JSON data | Client/API parser reads data; should not be served as HTML |
| `application/javascript` | JavaScript | Can be loaded and executed in permitted script contexts |
| `text/css` | Stylesheet | Browser parses CSS rules |
| `image/png`, `image/jpeg`, `image/webp` | Raster images | Browser decodes and renders image |
| `image/svg+xml` | SVG vector graphics | SVG can contain active structures and features; requires controlling source and embedding |
| `application/pdf` | PDF document | Browser or PDF viewer can render content |
| `application/octet-stream` | Unspecified binary data | Typically used for downloads combined with appropriate `Content-Disposition` |

Media types must be chosen based on actual content and distribution intent. Do not declare `text/html` for JSON merely because a client wants to view responses in a browser; likewise, do not declare `application/json` for HTML content hoping the browser will ignore markup. Use serializers and headers matching the API contract.

### 1.1. Request and Response Content-Type

`Content-Type` can appear in either requests or responses, tied to the body of that message:

- **Request Content-Type:** tells the server the body format sent by the client, such as `application/json` or `multipart/form-data; boundary=...`.
- **Response Content-Type:** tells the client/browser the body format returned by the server, such as `text/html; charset=utf-8` or `application/json`.

Both sides must be checked independently. An API may accept JSON yet return HTML, or accept form data and return JSON. Never infer response type from request type. Client-sent headers also do not prove the body actually matches that format; the server must still parse and validate.

## 2. Why Does Declaring the Wrong Media Type Create Risk?

Browsers do not merely save received bytes. They parse content as a specific document or resource type. If the server misdeclares it, browsers or intermediary components may interpret data differently from the application's intent.

Common scenarios:

- An API returns JSON yet declares `text/html`; the response can be processed as an HTML document in certain navigation or embedding flows.
- User-uploaded content is served as `text/html` or `image/svg+xml` on the main origin, causing browsers to process active content in the application's context.
- JavaScript or CSS is served with an inappropriate media type, causing compatibility bugs or enabling unexpected MIME handling.
- A file carries a `.txt` extension while its body contains HTML; if the server relies on extensions or sniffing rather than explicit policy, behavior may diverge from expectations.
- Error pages or proxy responses reflect content without consistent `Content-Type` or charset.
- A CDN caches a response with wrong headers or serves stale metadata after content changes.

MIME confusion can combine with reflected/stored XSS, unsafe uploads, cache poisoning, or cross-application trust boundaries. Evaluate actual content, access paths, and origin privileges; inspecting filenames or headers in isolation is insufficient.

## 3. Content Sniffing and MIME Confusion

Content sniffing is the process where a browser or intermediary guesses content type from bytes rather than relying solely on `Content-Type`. Sniffing can support compatibility with legacy servers omitting or misdeclaring types. However, if an application relies on sniffing when serving untrusted content, identical bytes can be interpreted differently depending on context or browser.

For instance, a user-uploaded file saved as `notes.txt` might have HTML markup in its body. The extension does not prove the content is plain text. If the response is returned with an improper type or missing headers, how the browser processes it may depend on context and sniffing policy.

### 3.1. X-Content-Type-Options: nosniff

Header:

```http
X-Content-Type-Options: nosniff
```

`nosniff` instructs the browser not to MIME-sniff in cases governed by standards and browser support, particularly resource type verification when loading scripts and stylesheets. If the media type does not match, the browser can block the resource rather than trying to interpret it as another type.

This is a useful defense layer, though `nosniff` should not be described as a universal filter blocking all sniffing for all response types in every context. Exact behavior depends on request type, destination, standards, and browser implementation. Therefore:

- Declare accurate `Content-Type` for every response with a body.
- Enable `X-Content-Type-Options: nosniff` on appropriate web responses.
- Do not rely on `nosniff` to make untrusted HTML/SVG content safe.
- Test behavior across supported browsers and actual navigation, embedding, and script/style loading paths.

### 3.2. Do Not Rely on File Extensions

An extension is merely filename metadata. Users can alter it, it may mismatch content, or it can be stripped across storage/CDNs. Do not determine media type solely from `.jpg`, `.png`, `.txt`, `.html`, or `.json`.

For uploads, combine:

- Allowlisting file types genuinely needed by the feature.
- Checking format signatures/magic bytes and parsing with appropriate libraries where possible.
- Enforcing size, quantity, and structure limits.
- Renaming files using server-generated identifiers; never use caller-controlled names/paths directly as storage paths.
- Storing untrusted files in dedicated areas and serving them via a separate domain/origin where appropriate.
- Setting response `Content-Type` per verified type and `Content-Disposition` per display or download intent.

Magic bytes are not absolute proof either: formats can hold multiple structures, polyglots, or extended payloads. For complex file types, use dedicated, up-to-date parsers and sandboxed processing.

## 4. Charset and Text Decoding

Charset determines how bytes translate into characters. If server and browser disagree on charset, content can display incorrectly or be interpreted by parsers unexpectedly. Modern web applications should use UTF-8 consistently for HTML, JSON, and exchanged text.

Example:

```http
Content-Type: text/html; charset=utf-8
```

For HTML, charset can also be declared inside the document:

```html
<meta charset="utf-8">
```

The HTTP header is response metadata; the HTML declaration makes the document self-describing when saved or processed in certain contexts. Both declarations should align. Place the charset declaration early at the top of the document and avoid emitting responses with invalid byte sequences.

For JSON exchanged over the network, UTF-8 is the encoding preferred under current standards. Do not add arbitrary charsets if contracts and client libraries do not require them; what matters is that bytes are genuinely UTF-8 and parsers handle them properly.

### 4.1. Normalize and Decode Exactly Once

Do not decode URLs or HTML entities repeatedly across different layers. A value might be decoded at the proxy, framework, and application; if layers disagree, the same string can be interpreted differently. Document decoding/normalization steps explicitly and apply them at one accountable boundary.

Do not rely on charset sniffing or arbitrary fallbacks for sensitive data when the system can enforce explicit encodings. On invalid data, reject or handle per defined policy rather than silently converting in ways that alter content.

## 5. Returning HTML, JSON, and Plain Text Properly

### 5.1. HTML Responses

Web pages should return `Content-Type: text/html; charset=utf-8`. Dynamic data must still be encoded per context; the right media type does not stop XSS if templates insert untrusted strings into unsafe HTML/JavaScript.

Do not serve user-uploaded content as an HTML page on the same origin as the application simply because the application can display it. If a feature must display user-created HTML, sanitize with a dedicated library and consider a separate origin, CSP sandboxing, and appropriate cookie policies.

### 5.2. JSON Responses

APIs returning JSON should use:

```http
Content-Type: application/json
X-Content-Type-Options: nosniff
```

Responses must be generated using a standard JSON serializer, never manual string concatenation. Never return sensitive JSON as `text/html` or `application/javascript`. Clients should parse using JSON APIs and render values into safe sinks such as `textContent` or framework components with default escaping.

A valid JSON response can still hold sensitive data or malicious strings. `Content-Type` does not replace access control, output encoding, or safe client-side handling.

### 5.3. Plain Text

If the intent is displaying plain text, use `text/plain; charset=utf-8`. For untrusted data, pair with `nosniff` and an explicit distribution policy. If text is meant to be downloaded, consider `Content-Disposition: attachment` to prevent browsers from navigating and handling inline in unintended contexts.

Do not assume every browser and every embedding path handles `text/plain` identically if responses lack headers or are modified by proxies. Inspect final headers received by the browser.

## 6. Content-Disposition: Inline Display vs. Download

The `Content-Disposition` header indicates whether content should be displayed inline or provided as a downloadable file.

Download example:

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''bao-cao.pdf
X-Content-Type-Options: nosniff
```

Inline example:

```http
Content-Type: application/pdf
Content-Disposition: inline; filename="report.pdf"
X-Content-Type-Options: nosniff
```

`attachment` instructs the browser to download rather than display inline in the usual manner; final behavior still depends on browser, user settings, and file type. It is a useful risk-reduction layer for files not requiring direct viewing, not an absolute sandbox. Viewers, extensions, or external software can still open files after download.

When constructing filenames:

- Never put raw user-provided filenames into headers without validation.
- Strip CR/LF and control characters to prevent header injection.
- Disallow path separators or directory paths in filenames.
- Use standard encoding mechanisms such as `filename*` for Unicode names.
- Generate server-side storage names independent of display filenames.
- Never use filenames to make authorization decisions or determine storage locations.

For sensitive data, consider `Cache-Control: private, no-store` or an appropriate cache policy to prevent unexpected caching at proxies/CDNs. Set caching headers only after assessing requirements and distribution architecture.

## 7. Untrusted Uploads and Active Content

Different formats carry different degrees of activity when opened by browsers. HTML and SVG can contain markup, links, and interactive features; PDFs can have active behaviors depending on the viewer; ordinary raster images typically have fewer execution capabilities yet still require safe parser and metadata handling.

### 7.1. HTML Uploads

If users can upload HTML, it should not be served on the same origin as the logged-in application. A same-origin HTML page can interact with resources and cookies permitted by the browser within that origin, depending on policy. Merely setting `Content-Type: text/html` or `attachment` does not resolve all risks if another inline, preview, or cache path exists.

Options:

- Do not support HTML if there is no business need.
- If previewing is required, sanitize content with a dedicated library and display in an appropriate sandbox.
- Serve files from a separate domain/origin that does not share authentication cookies with the main application.
- Apply a restrictive CSP to preview pages, denying access to the primary application.
- Use `Content-Disposition: attachment` where download-only behavior suffices.

### 7.2. SVG

SVG is an XML-based vector format and can contain active content such as links, resource references, or interactive features depending on context. Do not treat every `.svg` file as a passive raster image. If accepting SVGs from users, sanitize using an SVG/XML-aware library with a tight allowlist, or convert to raster formats via an isolated processor if business needs allow.

When serving untrusted SVGs, consider a separate origin, `Content-Disposition: attachment` if inline rendering is unneeded, and an appropriate CSP. Do not rely on renaming `.svg` to `.png` to secure content.

### 7.3. PDF and Document Formats

PDFs can be opened by built-in browser viewers or external software. Keep PDF generation/reading libraries updated, limit file sizes, and process files in isolated environments when converting or extracting content. For user-uploaded files, define explicitly whether inline preview is permitted and apply appropriate origin, caching, access control, and download policies.

### 7.4. Polyglots and Spoofed Format Files

A file can be simultaneously accepted by multiple parsers or contain meaningful data in multiple formats. Matching magic bytes for one type does not guarantee the entire file contains only that type. For sensitive uploads, parse using dedicated libraries, restrict features, strip unnecessary metadata, or re-encode to a standard output format inside a sandbox.

## 8. Origin Isolation for User-Controlled Content

An origin is defined by scheme, host, and port. Two different hostnames typically create distinct origins, enabling browsers to isolate DOM and data under the same-origin policy. If untrusted content is served from a dedicated subdomain while still sharing an overly broad Domain cookie, the boundary weakens.

Architectural example:

```mermaid
flowchart LR
    User["User"] --> App["app.example.test\nPrimary application"]
    App --> Storage["Private object storage"]
    Storage --> Delivery["files-user-content.example-cdn.test\nDedicated delivery origin"]
    Delivery --> Browser["Browser opens content"]
    App -. "Does not share session cookies" .- Delivery
```

Domains in the diagram are illustrative. The dedicated domain should be chosen so it falls outside broadly shared cookies of the primary application. Prefer a different registrable domain if risk requires a stronger boundary; a dedicated subdomain can still help, but cookies, CORS, postMessage, CSP, and cross-origin integrations must be audited.

Principles:

- Do not set primary application authentication cookies across the entire parent domain unless required.
- Do not grant user-controlled content access to credentials or internal APIs via overly broad CORS.
- Do not let preview origins send trusted messages unless `origin` and message schema are verified.
- Use CSP sandbox or iframe `sandbox` with minimal privileges when embedding content.
- Never grant `allow-same-origin` or `allow-scripts` casually; evaluate permission combinations per requirements.
- Control `frame-ancestors` and framing headers.

Origin isolation reduces the ability of untrusted content to interact with the primary application, yet does not replace backend access controls or distribution policies.

## 9. Caching, CDNs, and Content-Type Consistency

CDNs, reverse proxies, and object storage can store metadata alongside content. If the origin returns an incorrect `Content-Type`, the CDN may cache and distribute that header to many users. If responses vary by `Accept` or `Accept-Encoding`, cache keys must reflect supported variants by design.

During review:

- Compare headers at the origin with final headers received by the browser.
- Check whether the CDN overrides or strips `Content-Type`, charset, `nosniff`, or `Content-Disposition`.
- Ensure object storage metadata matches content after uploads or conversions.
- Define cache keys and `Vary` for content negotiation.
- Avoid shared caching of personalized responses or content with differing access permissions.
- Purge/invalidate caches when fixing metadata or revoking improperly served content.
- Check whether legacy URLs, aliases, and custom domains still point to old objects.

Do not assume fixing headers at the origin immediately updates all caches. Verify responses across distribution points and handle existing caches.

## 10. Content Negotiation and the Accept Header

Clients can send `Accept` to list media types they can handle, such as `application/json` or `text/html`. Servers may choose an appropriate representation. If an endpoint returns multiple formats, define supported types explicitly and do not allow arbitrary parameters to cause servers to return dangerous content under another type.

Principles:

- Support only media types defined in the contract.
- Return `406 Not Acceptable` or an appropriate response when no acceptable representation exists, if the API uses content negotiation.
- Set `Vary: Accept` when responses genuinely vary by the `Accept` header and caches must separate variants.
- Never trust `Accept` to decide whether content is safe; it is merely a format hint from the client.
- Do not return HTML for a JSON API simply because the client sent `Accept: text/html` if the endpoint contract does not support HTML.
- Audit middleware, frameworks, and gateways for automatic media type conversions or fallbacks.

Content negotiation must remain consistent across origin, proxy, and cache. If layers choose different formats, cache confusion or client misprocessing can occur.

## 11. Content-Type in Loading Scripts, Stylesheets, and Embedded Resources

Browsers enforce specific rules for resources loaded via `<script>`, `<link rel="stylesheet">`, `<img>`, `<iframe>`, `<object>`, and similar mechanisms. For scripts and stylesheets, mismatched media types can cause browsers to block them when `nosniff` is enabled. This helps prevent certain cases of misclassified content executing unexpectedly.

Points to check:

- JavaScript is served with an appropriate JavaScript media type and never cached under another content type.
- CSS is served with `text/css` and never returns HTML error pages with misleading statuses/metadata.
- JSON is never loaded as script or HTML simply to reuse endpoints.
- SVG content and embedded documents follow dedicated distribution policies.
- 404/500 error responses do not return HTML where clients expect JavaScript/CSS/JSON without explicit error handling.
- `nosniff` is verified on the final response, including CDN and proxies.

For scripts, an accurate Content-Type does not prove the script is safe. Control loading sources via CSP, integrity for appropriate third-party assets, and dependency management workflows.

## 12. Supporting Headers and Policies

| Header/policy | Purpose | Limitations to remember |
|---|---|---|
| `Content-Type` | Declares media type and charset | Must match actual content; does not sanitize content |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing in supported contexts, especially script/style | Not a universal filter for every response type |
| `Content-Disposition` | Selects inline/attachment handling and filename | Not an absolute sandbox; filename requires validation |
| `Content-Security-Policy` | Restricts resource sources and execution behaviors | Does not replace accurate MIME or output encoding |
| `X-Frame-Options` / CSP `frame-ancestors` | Controls framing of the page | CSP `frame-ancestors` is more flexible; check compatibility |
| `Referrer-Policy` | Limits URL info sent via `Referer` | Does not replace keeping secrets out of URLs |
| `Cache-Control` | Controls cache storage | Must match actual data, proxies, and CDNs |

Do not copy a single fixed header set for every response. HTML pages, JSON APIs, downloads, images, and user content have distinct requirements. Define policies per endpoint and verify final headers along the delivery path.

## 13. Content-Type Handling Review Process

A controlled review can follow these steps:

1. **Define scope:** hostnames, routes, APIs, buckets, CDNs, upload types, and authorized environments.
2. **Inventory responses:** HTML, JSON, text, JavaScript, CSS, images, SVG, PDF, archives, and exported files.
3. **Collect actual headers:** retrieve `Content-Type`, charset, `nosniff`, `Content-Disposition`, CSP, cache, and `Vary` from the final response.
4. **Cross-check content:** verify the actual body matches the media type; do not rely solely on extensions or upload metadata.
5. **Test uploads:** test spoofed-format files, unusual filenames, and active content categories using harmless test data.
6. **Check origins:** identify whether user-controlled content is served from the same origin as authenticated applications.
7. **Check cache/CDN:** compare origin and edge headers, check stale caches, and inspect content negotiation variants.
8. **Check browsers:** observe how responses are opened, embedded, downloaded, and loaded as scripts/styles on target browsers.
9. **Assess impact:** determine affected users, origin privileges, cookies, and data.
10. **Remediate and verify:** fix media types, charsets, distribution policies, and caching; re-test all access paths.

Test only assets owned by the organization or covered by authorization. Use test files free of malware, personal data, or executable content; never upload active payloads to test production systems.

### 13.1. Evidence to Retain

- Endpoint/asset ID, environment, and test timestamp.
- Collected response headers, including CDN/edge headers.
- Expected file type, actual media type, and parse/validation results.
- Browser behavior: inline, download, blocked, or rendered.
- Upload, storage metadata, CDN, and origin configurations.
- Test account, synthetic data type, and results.
- Owner, risk, handling decision, and re-verification date.

Do not store sensitive files, tokens, cookies, or real user data in evidence unnecessarily. Use harmless sample files and redaction.

## 14. Example: Serving User-Uploaded Images and Documents

An application allows users to upload avatars and PDF documents. Initially, the application stores all files in a bucket shared with the website and serves URLs under `app.example.test/uploads/...`. `Content-Type` metadata is taken directly from the client's upload header.

Review discovers clients can declare arbitrary content types and files are served on the same origin as the application. This creates MIME confusion and active content risks if users upload a format differing from the displayed extension.

Improved design:

- Permit only file types required by business logic.
- Check format signatures and parse with appropriate libraries; never trust the upload request's `Content-Type`.
- Generate server-assigned object names, store verified metadata, and enforce size limits.
- Re-encode images to standard raster formats inside isolated workers where appropriate.
- Serve user content from a dedicated origin that does not share login cookies.
- Set `Content-Type` from verification results, `X-Content-Type-Options: nosniff`, and `Content-Disposition` per intent.
- Use attachment for documents not needing preview; where previewed, apply sandboxing and appropriate CSP.
- Configure CDN caching per access rights and purge objects when metadata changes.

Thus, the application controls content, metadata, delivery, and origin boundaries together. Renaming files or adding `nosniff` alone would not suffice if active files could still be opened on the same origin.

## 15. Inventorying the Content-Type Surface

The inventory should link endpoints to actual content and browser behavior:

| Field | Information to record |
|---|---|
| Surface ID | Route, API, bucket/object, or CDN behavior identifier |
| Application/owner | Application and owning team |
| Content source | Static content, dynamic data, uploads, exports, or upstream |
| Endpoint/origin | Hostname, path, bucket, CDN, and origin |
| Expected media type | Media type expected per contract |
| Actual Content-Type | Actual header including charset/parameters |
| Sniffing policy | `nosniff` status and related behavior |
| Disposition | Inline/attachment and filename rules |
| Active content | HTML, SVG, PDF, scripts, or formats with active features |
| Origin isolation | Same origin or dedicated origin; related cookie/CORS/frame policies |
| Cache behavior | Cache-Control, Vary, CDN metadata, and invalidation |
| Validation | Upload allowlist, magic bytes, parsers, and conversions |
| Evidence | Headers, harmless file samples, browser result, and verification date |
| Remediation | Owner, action, status, and review schedule |

Do not store secrets or real user data in the inventory. For uploads, record object IDs and verified content types instead of retaining unnecessary file copies.

## 16. Handling Misconfigured Content-Type or MIME Confusion

When a response is found with an improper declaration or untrusted content served unexpectedly:

- Identify affected endpoints, assets, origins, CDNs, and user groups with access.
- Verify the actual body, media type, charset, and browser handling behavior.
- Correct `Content-Type` to match verified content; never alter headers solely to disguise an active format.
- Add `X-Content-Type-Options: nosniff` on appropriate responses and verify final headers.
- Use `Content-Disposition: attachment` when inline display is unnecessary.
- Move user-controlled content to a separate origin and review cookie/CORS/frame policies.
- Sanitize or convert formats when business logic requires previews; use isolated parsers and workers.
- Update CDN/storage metadata, purge stale caches, and verify remaining aliases/URLs.
- Inspect access logs and anomalous activity if content may have been opened under the application origin.
- Update the inventory and add regression tests for upload/delivery paths.

If there are signs active content executed under the application's origin, handle via XSS or browser incident response workflows: assess potentially impacted sessions/accounts, check anomalous actions, and revoke at-risk credentials per policy.

## 17. Common Pitfalls

- **Relying solely on extensions:** filenames like `.jpg` or `.txt` do not prove the body matches that format.
- **Trusting client upload Content-Type:** callers can declare anything; the server must verify content.
- **Assuming `nosniff` blocks all sniffing:** effectiveness depends on resource type and browser.
- **Using `application/octet-stream` as a sandbox:** download headers do not replace origin isolation or safe file processing.
- **Serving untrusted HTML/SVG on the same origin:** can introduce active content into the application's trust zone.
- **Only renaming files:** changing extensions does not alter bytes or parser behavior.
- **Treating magic bytes as absolute proof:** polyglots and complex formats still require proper parsers.
- **Ignoring charset:** inconsistent bytes and decoding can create mismatches across layers.
- **Checking only the origin:** CDNs or proxies can overwrite headers and cache stale metadata.
- **Relying on attachment as the sole control:** users can still open files in external viewers or software.
- **Returning JSON with `text/html`:** creates MIME confusion and causes clients to misprocess responses.
- **Skipping error responses:** HTML error pages may be returned for endpoints where clients expect JSON/JavaScript.
- **Ignoring `Vary` and cache keys:** CDNs may serve the wrong representation or metadata across requests.

## 18. Self-Check

1. How do request and response `Content-Type` differ? Why must they be checked independently?
2. How can content sniffing cause MIME confusion in file upload scenarios?
3. What does `X-Content-Type-Options: nosniff` help protect, and what are its limitations?
4. Why cannot file type be determined solely from the extension or client-supplied `Content-Type`?
5. When should `Content-Disposition: attachment` be used, and why is it not an absolute sandbox?
6. Why should user-uploaded HTML/SVG be served from a dedicated origin whenever possible?
7. How can a CDN cause a wrong `Content-Type` header to persist after the origin has been fixed?
8. What fields should a Content-Type inventory record to connect file source, media type, origin, and browser behavior?

When you can answer these questions, you can inventory browser content delivery paths, specify accurate media types and charsets, reduce unintended MIME sniffing, distribute untrusted files with appropriate boundaries, and verify consistency across CDNs/proxies. Effective Content-Type handling must pair with content verification, output encoding, upload controls, origin isolation, and change monitoring to shrink the browser attack surface.
