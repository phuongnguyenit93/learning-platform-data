# Returning the Wrong Content-Type Causes Browsers to Sniff Content

In the SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY module, response headers are part of the output boundary. Browsers rely on `Content-Type` to know whether a response is HTML, CSS, JavaScript, JSON, an image, a font, or binary data. If the server declares a wrong `Content-Type` or omits it, certain browsers and response types may guess the content type from the bytes (MIME sniffing). When the browser interprets data as a different type than the application intended, user-controlled content can become HTML or script inside a trusted origin, leading to XSS, unintended content execution, or data misprocessing.

The anti-pattern is returning one type of content while declaring a different `Content-Type`, using one generic header across all routes, trusting filenames or client-sent MIME types, or hoping the browser "guesses right". Dangerous examples include serving uploaded files as `text/html`, returning JSON with `text/html`, serving arbitrary content under `application/javascript`, or returning unrecognized bytes without a download policy.

Proper design requires identifying the actual representation returned, setting the matching `Content-Type`, declaring charset when needed, controlling `Content-Disposition`, and adding `X-Content-Type-Options: nosniff` for appropriate responses. For user-supplied content, inspect files server-side, isolate origins when required, and test behavior on real browsers/proxies. Accurate headers are necessary, though they do not replace validation, authorization, output encoding, or content isolation.

## 1. Content-Type Governs How Clients Interpret Bytes

An HTTP body is a sequence of bytes. `Content-Type` describes the representation's media type so the client selects the right parser and rendering behavior. Examples:

| Actual content | Commonly used Content-Type |
|---|---|
| HTML page | `text/html; charset=utf-8` |
| CSS | `text/css; charset=utf-8` |
| JavaScript | `text/javascript; charset=utf-8` |
| JSON | `application/json` |
| JSON Problem Details | `application/problem+json` |
| XML | `application/xml` or specific XML media type |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| PDF | `application/pdf` |
| ZIP | `application/zip` |
| Unidentified binary content | `application/octet-stream` |

`Content-Type` must describe the representation being sent. It must never be chosen solely from a URL extension, filename, request `Accept` header, or an unverified client-declared header. An endpoint may return multiple representations via content negotiation; each response then needs headers matching its actual representation.

Never treat `Content-Type` as an arbitrary label to "force" the browser to render a certain way. Browsers apply rules based on request destination (navigation, script, stylesheet, image, fetch), media type, security headers, and implementation. Misdeclaring types makes behavior unpredictable and can invoke a different parser than the server expected.

## 2. What Is MIME Sniffing?

MIME sniffing is the process where a client infers a media type from byte content or context when the header is missing, ambiguous, or governed by rules allowing sniffing. Browsers can inspect file signatures or leading patterns to decide whether content looks like HTML, an image, audio, video, or another format.

For instance, a server returns a user-uploaded file with `Content-Type: text/plain`, yet the content begins with HTML. Depending on the browser, destination, and other headers, the content may be interpreted or rendered differently from the application's expectations. If the file is served from an origin holding application session cookies and privileges, interpreting it as active content can cause XSS.

Not every browser sniffs identically, and sniffing behavior differs across destinations. A navigation to a URL, a script fetch, a stylesheet fetch, and an image load each follow distinct rules. Therefore, never rely on a single test or assume "the browser always trusts `Content-Type`".

## 3. Why Wrong Content-Type Is a Security Problem

An incorrect response type can alter both the parser used and the execution privileges of data.

Common scenarios:

- User-controlled file uploads returned with a `Content-Type` allowing browsers to parse HTML.
- JSON APIs returning `text/html`, allowing browsers to process responses as HTML documents in certain flows.
- User-entered text content packaged as a file while the server declares JavaScript or HTML.
- Static servers using inaccurate extension mappings or unsafe default types.
- Proxies/CDNs overwriting or stripping `Content-Type`.
- A route returning HTML on success but JSON on error without updating the header to match the representation.
- A server trusting `Content-Type` from a multipart request and replaying that exact value in responses.

When untrusted data is served from the same origin as the application, the browser can grant that data the origin's privileges. XSS in the main origin can access resources the signed-in user is permitted to access, depending on cookie flags, CSP, and the application. Consequently, response types and file-serving origins are architectural decisions, not mere display details.

## 4. Content-Type Must Match Bytes and Endpoint Contracts

The server should know what representation each endpoint returns. For application-generated content, media types are normally determined by contract and serializer. For uploaded or stored files, verify formats via a reliable pipeline and store server-determined metadata.

Examples:

- API returning a JSON object: JSON serializer and `Content-Type: application/json`.
- HTML error page: HTML template and `Content-Type: text/html; charset=utf-8`.
- Verified PDF file: `application/pdf`.
- Unsupported preview file: `application/octet-stream`, typically paired with `Content-Disposition: attachment`.
- Image decoded/re-encoded by the server: media type matching the new output format.
- Unverified original file: never infer media type solely from extension or client header.

File signatures (magic bytes) are useful signals but not complete proof. Some formats have complex containers, polyglot structures, or divergent parser behavior; signatures can be spoofed. For risky file types, parse with an appropriate library, enforce resource limits, scan for malware, and consider transcoding to a safe representation.

## 5. Do Not Trust Client-Sent Content-Type

Multipart uploads often include a part header such as `Content-Type: image/png`. This value is client-supplied and can be spoofed. Filename extensions are also client-controlled. Never use those two values as the sole basis to store, preview, or serve files.

An upload pipeline should:

1. Limit request size, part count, and individual file size.
2. Read the file into quarantine/private storage.
3. Verify file type using a parser/signature appropriate for policy.
4. Inspect structure and enforce resource limits while decoding.
5. Scan for malware where warranted by content type and threat model.
6. Reject or transcode files that fail policy.
7. Generate a server-side storage key separate from the client-submitted filename.
8. Store the server-determined media type along with provenance and inspection results.
9. Publish only after inspection status passes policy.

Never echo the raw `Content-Type` from the upload header in responses. If the server converts a JPEG image to WebP, the response `Content-Type` must be `image/webp`. If the type cannot be determined or preview is undesired, serve `application/octet-stream` as a download.

## 6. X-Content-Type-Options: nosniff

The `X-Content-Type-Options: nosniff` header instructs browsers not to guess certain response types in standardized contexts. In modern browsers, `nosniff` is particularly critical for `script` and `stylesheet` request destinations: responses with mismatched MIME types can be blocked instead of interpreted by guesswork.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store

{"status":"ok"}
```

For an HTML page:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'
```

Understand the limits accurately: `nosniff` is not a content filter and does not turn a wrong `Content-Type` into a right one. It does not replace choosing the accurate media type, does not sanitize HTML, does not validate files, and does not protect all navigation/sniffing scenarios identically. Browser behavior depends on destination and implementation. Use `nosniff` as a defense-in-depth layer alongside accurate headers and origin isolation.

Never add `nosniff` and continue returning everything as `text/plain` or `application/octet-stream` while expecting browsers to run all features normally. Scripts/styles can be blocked on MIME mismatch; that is safer behavior, yet it can break the application. Fix `Content-Type` to match the contract.

## 7. HTML, JSON, and JavaScript Must Have Distinct Media Types

Do not reuse one `Content-Type` across multiple representation types simply because they share a controller or domain object.

| Endpoint/representation | Content-Type | Notes |
|---|---|---|
| HTML page | `text/html; charset=utf-8` | HTML template rendering |
| JSON API | `application/json` | JSON serializer |
| Problem Details | `application/problem+json` | Contract-compliant error response |
| JavaScript module | `text/javascript` | Application-issued script content |
| CSS | `text/css` | Stylesheet |
| Plain text | `text/plain; charset=utf-8` | Only when the contract is plain text |

Specifically, never serve user content or text files under `application/javascript`. Never return JSON under `text/html` expecting the frontend to parse it as JSON. While the Fetch API can parse JSON via `response.json()`, `Content-Type` must remain accurate so clients, proxies, caches, security controls, and tooling understand the representation properly.

Never use `application/json` as the `Content-Type` for an HTML error page just because the route lives under an API path. If an API endpoint errors, return the JSON error contract. If browser navigation lands on an HTML page, return HTML per its separate contract. Selecting representations should rely on route and `Accept` rules explicitly.

## 8. Charset and Unicode

For text media types, declare the charset explicitly when required by contract. Modern applications should standardize text responses to UTF-8 and declare it accurately, such as `text/html; charset=utf-8` or `text/plain; charset=utf-8`.

Common mistakes:

- Body is UTF-8 encoded while the header declares a different charset.
- Header states UTF-8 while the body is written in another encoding.
- Middleware writes `Content-Type` a second time with a mismatched charset.
- Proxies transform or compress responses without preserving accurate metadata.
- A JSON serializer emits UTF-8 while custom code adds a conflicting charset/`Content-Type`.

Never guess charset from user-supplied data. Decode input using the contract-defined encoding, reject invalid byte sequences per policy, and encode output as UTF-8. Unicode canonicalization is a separate concern; a valid charset does not mean the string has been canonicalized or validated.

## 9. File Uploads: Preview and Download Are Distinct Use Cases

In-browser preview and file download carry different threat models.

**Preview** lets the browser parse the representation directly. Enable it only for verified file types with safe rendering strategies. For HTML, SVG, XML, or PDFs with active features, evaluate parser behavior, script support, external references, and origin. Never preview raw user HTML from the main application origin.

**Download** should generally use `Content-Disposition: attachment` to request downloading instead of inline preview. This header guides browser behavior, though it is not an absolute guarantee across all clients and does not replace accurate `Content-Type`, `nosniff`, origin isolation, or file validation.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="document.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Filenames in `Content-Disposition` must be generated using framework/library APIs that handle Unicode, quotes, CR/LF, and separators per standards. Never concatenate raw filenames into headers. If retaining original names is necessary, sanitize for display/download metadata while still using a separate server-generated storage key.

## 10. Serve User-Generated Content from a Separate Origin

A strong defense is storing and serving user-generated content from a separate origin that shares no cookies or main-application privileges. For instance, the main app runs on `app.example.test`, while user-uploaded files are served from `user-content.example-cdn.test` with isolated cookie scope.

Goals:

- Prevent user active content from executing inside the origin holding application sessions.
- Never send application session cookies to the content origin.
- Apply restrictive CSP if content can be rendered.
- Separate CORS permissions and do not enable credential sharing casually.
- Avoid sharing service worker scopes or storage origins.
- Use a distinct domain without a broad `Domain` cookie spanning both hosts.
- Consider sandboxed iframes for previews depending on product needs.

Using a different subdomain while sharing a `Domain=.example.test` cookie can weaken isolation. Audit cookie `Domain`, `SameSite`, CORS, `postMessage`, redirects, and CSP. A separate origin alone does not make malicious files benign; it reduces impact if the browser parses malicious content.

## 11. SVG, HTML, XML, and Active-Content Formats

Not all "document" files are passive data.

- HTML can contain scripts, event handlers, forms, navigation, and resource loading.
- SVG can contain scripts/event handlers, external references, and complex markup.
- XML can contain entities/external references depending on parser and configuration.
- PDF can contain links, forms, or viewer-dependent active features.
- Office documents can contain macros, external links, or embedded objects.
- Media containers can declare complex codecs/parsers.

If the product only needs images, consider decoding images with an up-to-date library and re-encoding to a supported raster format, stripping unneeded metadata and storing the new output. SVG uploads should be sanitized with a dedicated SVG policy or rasterized if vector graphics are unnecessary. Never apply a generic HTML sanitizer to all XML/SVG formats.

For XML parsers, disable external entities and DTDs when unnecessary; bound entity expansion, nesting depth, and size. `Content-Type: application/xml` does not protect parsers from XXE or resource exhaustion.

## 12. Content-Disposition and Inline Rendering

`Content-Disposition` can be `inline` or `attachment`. `inline` lets the browser attempt rendering per media type; `attachment` encourages downloading. Choose based on use case and content type.

- Use `inline` for server-generated, verified representations such as re-encoded avatar images.
- Use `attachment` for files not needing preview or lacking parser-safe previews.
- Never let an arbitrary query parameter toggle `inline` for every file type.
- Never trust filename extensions to decide media types.
- Set safe, properly encoded filenames.
- Avoid inline user HTML/SVG on the main origin.

`Content-Disposition` is not a standalone XSS defense. Some browsers, extensions, or download workflows handle files differently; users may open files with external applications. Still validate files, determine accurate media types, and isolate content.

## 13. Content Negotiation and Vary

An endpoint may return HTML or JSON depending on the `Accept` header. In that case, the server must select the representation explicitly and return the matching `Content-Type`. If responses are cached and representations vary by `Accept`, include `Vary: Accept` so caches do not serve HTML to a JSON client or vice versa.

Example:

```http
Vary: Accept
Content-Type: application/problem+json
```

Never reflect a raw `Accept` header as `Content-Type`. Parse `Accept` via framework negotiation, pick only media types supported by the endpoint, and return `406 Not Acceptable` when no matching representation exists per contract.

Do not allow default middleware to alter `Content-Type` after the controller runs. Tests must confirm the final headers after all filters, compression, reverse proxies, and CDNs.

## 14. Static File Servers and Reverse Proxies

Static servers, object storage gateways, CDNs, and reverse proxies can assign `Content-Type` automatically from extensions or object metadata. If metadata was wrong at upload time, edge servers can emit wrong headers even when application code is correct.

Inspect:

- Extension-to-MIME mappings on static servers.
- Default type for unknown extensions.
- `Content-Type` metadata set during object storage upload.
- Header overrides at the CDN/edge.
- Response transformations, compression, and caching.
- Proxy-generated error pages.
- Redirects between content origins and application origins.
- Range requests and partial responses preserving accurate media types.
- Duplicate headers or middleware overwrites.

Never configure a dangerous default `Content-Type` across all files. For unknown files, `application/octet-stream` is a common choice for binary downloads; still enforce disposition, caching, authorization, and origin policies. Never rely on a CDN to guess and fix metadata on behalf of the origin.

## 15. Application Configuration Examples

Spring MVC returning JSON:

```java
@GetMapping(
    path = "/api/profile",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<ProfileResponse> getProfile() {
    ProfileResponse body = profileService.getCurrentProfile();

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_JSON)
        .header("X-Content-Type-Options", "nosniff")
        .body(body);
}
```

Spring MVC returning a validated file download:

```java
@GetMapping("/files/{id}/download")
public ResponseEntity<Resource> download(@PathVariable UUID id) {
    AuthorizedFile file = fileService.loadAuthorizedDownload(id);

    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .header("X-Content-Type-Options", "nosniff")
        .header(
            HttpHeaders.CONTENT_DISPOSITION,
            ContentDisposition.attachment()
                .filename(file.safeDownloadName(), StandardCharsets.UTF_8)
                .build()
                .toString()
        )
        .cacheControl(CacheControl.noStore())
        .body(file.resource());
}
```

Illustrative example; `ContentDisposition` APIs and `Resource` construction depend on Spring version. Filenames must be controlled before passing to the builder; the file service must check authorization, quarantine status, and download policy. For verified previewable files, use the specific server-determined media type rather than defaulting everything to `octet-stream`.

In Node/Express, use `response.type` or matching helpers to set MIME types per route; never take types directly from requests. Static middleware configuration must be checked for mappings and fallbacks. Even when frameworks provide helpers, verify the final headers on the wire.

## 16. Error Responses Must Also Declare Accurate Content-Type

An API endpoint may return JSON on success while its exception handler returns an HTML debug page or `text/plain`. Clients calling `response.json()` will fail, and browser navigations may render unexpected content.

Define an error contract for each endpoint type:

- JSON API: `application/json` or `application/problem+json`.
- HTML page: `text/html; charset=utf-8`, template auto-escaping, and CSP.
- Plain-text endpoint: `text/plain; charset=utf-8`.
- File endpoint: representation's media type or `application/octet-stream` for downloads.

Never return stack traces in production HTML error pages. Never return raw exception messages in JSON. Never allow default proxy error pages to expose banners or upstream hostnames. `X-Content-Type-Options: nosniff` should be applied consistently across both success and error paths per gateway/application policy.

## 17. Content-Type Is Not Output Encoding

`Content-Type` informs the browser of the representation type. Output encoding protects data placed into a context's syntax. Both controls solve different problems.

Examples:

- Returning accurate `text/html` does not auto-escape user values interpolated into HTML.
- Returning accurate `application/json` does not make the frontend safe if a field is assigned to `innerHTML`.
- Returning `text/plain` does not guarantee every browser/destination will always display bytes as text in every situation.
- Adding `nosniff` does not sanitize files.
- Using `application/octet-stream` does not replace authorization or malware scanning.

For HTML, use template auto-escaping and avoid careless raw API calls. For JSON, serialize with standard libraries and render client data as text. For URLs, parse/validate schemes and encode components. For JavaScript/CSS, avoid concatenating source from input. For files, verify representations and pick appropriate origins/dispositions.

## 18. Caching and Security Headers on File Responses

File responses may be cached in browsers, proxies, or CDNs. Set policies according to sensitivity:

- Private files: authorize before serving and set `Cache-Control: private` or `no-store` as required.
- Published public files: caching may be enabled with immutable/versioned URLs if permitted by policy.
- Quarantined/unverified files: never publish or cache publicly.
- Error responses containing personal data: `no-store`.
- `Content-Type` and `Content-Disposition` must remain consistent through caches.
- `Vary` must reflect headers that alter the representation.
- Never let a cache share responses across users with differing authorization.

Security headers should be added at a layer with full coverage without duplication or incorrect overrides. Verify final headers after proxies/CDNs, including `304`/`206` responses if supported. For file downloads, ensure authorization runs before the CDN serves objects or use signed URLs with short TTLs and tight scope.

## 19. Testing Content-Type and MIME Sniffing

Tests must verify actual response headers, body representations, and browser behavior. Controller unit tests alone are insufficient when proxies/CDNs or middleware can modify headers.

### Contract Tests

- HTML responses have `text/html` and the right charset.
- JSON responses have `application/json` or `problem+json` per contract.
- CSS/JavaScript have accurate media types.
- Verified PDF/image files have media types matching output bytes.
- Unknown binary downloads use `octet-stream` per policy.
- Error handlers maintain accurate representations.
- `Accept` negotiation returns accurate `Content-Type` and `Vary`.

### Security Tests

- Appropriate responses include `X-Content-Type-Options: nosniff`.
- User uploads cannot choose arbitrary response `Content-Type` values.
- HTML/SVG/XML uploads cannot be previewed from the application origin without an explicit policy.
- File downloads use `attachment` and filenames cannot inject CR/LF.
- Text/JSON responses are not interpreted as HTML/script unexpectedly.
- CSP, CORS, cookie domains, and content origins are verified.
- Caches never serve private files to different callers.

### Browser/Proxy Tests

- Test navigation, script, stylesheet, image, and fetch destinations in supported browsers.
- Test responses with missing or wrong `Content-Type` in an isolated test environment.
- Verify `nosniff` blocks scripts/styles with mismatched MIME types per browser support.
- Verify static servers, object storage, reverse proxies, and CDNs do not overwrite headers.
- Test compression, range requests, redirects, and error pages.
- Use browser automation to verify the DOM creates no active elements from user files.

Never test malicious files in user or production environments. Use safe fixtures in an isolated test environment and inspect parser behavior per policy.

## 20. Common Design Mistakes

- Omitting `Content-Type` or returning one generic type across all routes.
- Returning JSON under `text/html` or HTML under `application/json`.
- Trusting extensions or client-sent multipart `Content-Type`.
- Replaying upload `Content-Type` headers in download responses.
- Using `application/javascript` for user-controlled content.
- Allowing browsers to preview raw HTML/SVG from the application's origin.
- Adding `nosniff` while continuing to declare wrong media types.
- Assuming `nosniff` stops all MIME sniffing across every browser context.
- Relying on `Content-Disposition: attachment` as the sole protection.
- Failing to audit CDN, object storage, and static server metadata.
- Letting error handlers return debug HTML on JSON APIs.
- Declaring charsets inconsistent with emitted bytes.
- Concatenating raw filenames into `Content-Disposition`.
- Caching private file responses without accounting for authorization.
- Failing to test final headers on real browsers/proxies.

## 21. Implementation Checklist

- [ ] Every endpoint defines its representation and media type per contract.
- [ ] `Content-Type` reflects actual bytes/serializer output, never taken from the client.
- [ ] JSON, HTML, CSS, JavaScript, XML, and file downloads use distinct media types.
- [ ] Text responses use UTF-8 and declared charsets match bytes per contract.
- [ ] `X-Content-Type-Options: nosniff` is applied consistently per policy.
- [ ] `nosniff` is never treated as a substitute for accurate `Content-Type`, validation, or sanitization.
- [ ] Uploads are quarantined, verified with appropriate parsers/signatures, and resource-bounded.
- [ ] Filename extensions and multipart `Content-Type` are never trusted.
- [ ] User-generated content is served from a separate origin when required by threat model.
- [ ] Previews and downloads follow separate policies; downloads use `attachment` where appropriate.
- [ ] `Content-Disposition` filenames are built via safe APIs and reject CR/LF.
- [ ] HTML, SVG, XML, and PDF files are evaluated for active content/parser behavior.
- [ ] `Accept` negotiation and `Vary` are properly configured.
- [ ] Static servers, object storage, proxies, and CDNs preserve accurate `Content-Type`.
- [ ] Error responses use representations matching the API/page contract.
- [ ] Cache policies, authorization, CSP, CORS, and cookie scope align with file origins.
- [ ] Integration/browser tests verify headers, bodies, `nosniff`, and destination behaviors.
- [ ] Regression tests run whenever changing frameworks, proxies, CDNs, or file-processing libraries.

Returning the wrong `Content-Type` causes browsers to sniff content, which is an anti-pattern because it hands parser selection over to client heuristics and context. Define representations per endpoint, match media types to bytes, use UTF-8 consistently, and add `X-Content-Type-Options: nosniff` as an additional layer. For user-created files, verify formats, separate previews from downloads, and consider serving from an isolated origin. Inspect final responses behind middleware/proxies/CDNs and verify behavior in browsers; accurate headers must work alongside validation, authorization, output encoding, and content isolation.
