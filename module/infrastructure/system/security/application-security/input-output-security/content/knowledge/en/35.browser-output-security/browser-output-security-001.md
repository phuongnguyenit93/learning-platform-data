# MIME sniffing and nosniff

## Objectives

Browsers do not always rely solely on a file extension or resource name to decide how to handle a response. When receiving HTTP content, a browser inspects `Content-Type` and may apply MIME sniffing rules based on the request type, the received byte content, and the usage context. This mechanism emerged for compatibility with legacy websites that declared inaccurate `Content-Type` values, but a discrepancy between the content type declared by the server and the type guessed by the browser can create vulnerabilities.

For example, an application intends to serve an uploaded file as plain text, yet the browser interprets the content as HTML; or an endpoint intended to return text data is used in a script position. If user-controlled data is processed by the browser as HTML, JavaScript, or another active content type, the consequences can include XSS, data theft within the origin, performing actions using the user's session, or mishandling the file.

The `X-Content-Type-Options: nosniff` header instructs the browser not to guess the MIME type in several critical contexts, especially when loading scripts and stylesheets. However, `nosniff` is not a content filter, does not automatically fix an incorrect `Content-Type`, and does not disable all sniffing rules for every type of navigation or resource. It must be combined with accurate MIME types, file classification, content inspection, `Content-Disposition`, origin isolation, CSP, and testing in real browsers.

After this lesson, learners will be able to:

1. Explain MIME types, `Content-Type`, and MIME sniffing during browser response processing.
2. Identify risks when the MIME type declared by the server does not match the actual content.
3. Understand the scope and limitations of `X-Content-Type-Options: nosniff`.
4. Choose appropriate `Content-Type` values for HTML, JavaScript, CSS, JSON, images, PDFs, and binary files.
5. Serve uploaded files according to trust level, including attachment disposition and separate origins.
6. Handle SVG, XML, HTML, and polyglot files under dedicated policies.
7. Combine `nosniff` with CSP, `Content-Disposition`, and storage controls.
8. Test MIME mismatches, script/style blocking, downloads, and browser behavior per context.

## 1. MIME types and how browsers interpret responses

### 1.1. A MIME type describes the content type

A MIME type, also known as a media type, describes the format and interpretation of content. A media type typically consists of a type and a subtype, optionally accompanied by parameters.

Examples:

~~~text
text/html; charset=utf-8
application/json
image/png
text/css
text/javascript
application/pdf
application/octet-stream
~~~

In an HTTP response, `Content-Type` indicates what kind of content the sent representation belongs to. Browsers and intermediaries may rely on this header to choose the appropriate parser, renderer, decoder, or handling behavior.

Key components:

- Type: a general category such as `text`, `image`, `audio`, `video`, or `application`.
- Subtype: a specific format such as `html`, `css`, `json`, `png`, or `pdf`.
- Parameters: additional information such as `charset`.

For example, `text/html; charset=utf-8` indicates HTML content encoded in UTF-8. For binary data such as PNG, do not automatically append `charset` because it is not text in that character encoding.

### 1.2. File extensions are not MIME types

A filename such as `report.pdf`, `avatar.png`, or `page.html` does not by itself prove that the inner content matches that format. An extension is a useful signal for the UI or upload workflow, but it can be set arbitrarily by the client.

Similarly, `Content-Type` in a multipart upload is usually sent by the client and is not reliable proof. A request can declare `image/png` while the actual bytes are not a PNG.

The server must determine the content type based on purpose, file signature, and an appropriate parser. For complex files, checking magic bytes alone is not enough; the content should be decoded or parsed using a maintained library, with resource limits and corresponding handling policies.

### 1.3. Browsers use Content-Type in specific contexts

The same byte sequence can be processed differently depending on where it is used:

- The response is loaded into a `script` element.
- The response is loaded as a stylesheet.
- The URL is opened directly in a tab.
- The response is loaded into `img`, `video`, or `audio`.
- The file is downloaded via a link.
- The content is embedded in an `iframe` or `object`.
- The response is read by JavaScript via Fetch.

Browsers have different rules and validation modes for each destination. Therefore, you cannot conclude a response is safe merely because it is opened in an `img` or because `Content-Type` looks reasonable. You must evaluate the destination, browser behavior, and whether the content can be opened directly.

## 2. What is MIME sniffing?

### 2.1. Content-type guessing mechanism

MIME sniffing is the process by which a browser analyzes part or all of the response data together with metadata to guess the content type when needed. The browser may inspect:

- The `Content-Type` declared by the server.
- Byte signatures or patterns at the beginning of the content.
- The request type and destination.
- Standardized MIME sniffing rules.
- Certain characteristics of the response and browser context.

This mechanism helps maintain compatibility with legacy servers that declare incorrect or missing MIME types. However, if an application intends a response to be pure data while the browser interprets it as active content, the boundary between data and executable code can be broken.

### 2.2. MIME mismatch creates risk

Suppose an application stores a user-uploaded file and intends to display it as `text/plain`. If the response declares an incorrect or missing `Content-Type`, the browser may apply sniffing depending on the context. If the content is interpreted as HTML and opened in an origin that has cookies or application privileges, untrusted data can become executable content.

Common dangerous scenarios include:

- Uploaded files served from the same origin as an application with an active login session.
- Endpoints returning user-controlled content while declaring a generic or incorrect `Content-Type`.
- JSON or text placed into a script position due to misconfiguration.
- HTML/SVG/XML files opened inline without isolation.
- A proxy or CDN altering `Content-Type` compared to what the application sent.
- Error responses returning HTML on an endpoint where the client expects JSON.

A MIME mismatch does not automatically equal XSS in every case. Impact depends on the browser, destination, origin, content, and other protective layers. Still, applications should never rely on the browser guessing correctly or accidentally blocking the content.

### 2.3. Polyglot content

A polyglot file is crafted so that the same set of bytes can be interpreted under multiple formats or parser contexts. For example, a file may have an image-like structure while also containing data meaningful to another parser.

Do not assume magic bytes at the start of a file are enough to verify the entire content. For uploads:

- Choose the output formats supported by the application.
- Decode using an appropriate parser.
- Re-encode into a new representation whenever possible.
- Reject invalid or unnecessary structures.
- Serve with the verified MIME type.
- Isolate origins and restrict inline rendering for active content.

Re-encoding raster images can strip appended data and unnecessary structures, but it does not replace keeping decoder libraries updated, enforcing resource limits, or testing.

## 3. X-Content-Type-Options: nosniff

### 3.1. What does the header mean?

The server can send:

~~~http
X-Content-Type-Options: nosniff
~~~

This header instructs the browser to honor the declared MIME type in contexts where `nosniff` is defined. A common and important application is scripts and stylesheets: if the response does not have a MIME type matching the destination, the browser can block loading or applying the resource instead of trying to guess the content type.

For example, a script URL returning `Content-Type: text/plain` should not be treated by the browser as JavaScript merely because the content bytes look like script when `nosniff` is applied to the script request.

Likewise, a stylesheet requires an appropriate CSS media type. If the server returns CSS as `text/plain` or an invalid type for a stylesheet, the browser can refuse to apply the stylesheet.

### 3.2. The scope of nosniff is limited

Do not interpret `nosniff` as a command that disables all MIME sniffing across every browser context. The most standardized and widely supported behavior is blocking MIME mismatches for `script` and `stylesheet` destinations. Navigation, downloads, images, or documents have their own rules and may still be subject to other MIME handling algorithms.

Therefore:

- You must still return the correct `Content-Type`.
- You must still handle untrusted uploaded files separately.
- You still need appropriate `Content-Disposition`.
- You still need origin isolation for potentially active content.
- You still need CSP and other browser controls.
- You must still test supported browsers and versions.

`nosniff` is defense in depth, not a sanitizer, antivirus, file validator, or authorization mechanism.

### 3.3. The header must be sent on responses that need protection

Include `nosniff` on responses serving web content, static assets, APIs, and file downloads according to the application's policy. Verify that the header is actually delivered through reverse proxies, CDNs, and object storage; configuring it at the application layer only to have a gateway strip it provides no protection in the browser.

You can set the header globally in the web server or middleware, while checking responses for special routes, redirects, error pages, and file streaming. Do not allow user-controlled endpoints to decide to omit the header.

### 3.4. Response examples

JavaScript:

~~~http
HTTP/1.1 200 OK
Content-Type: text/javascript; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: public, max-age=31536000, immutable

export function start() {
  return true;
}
~~~

CSS:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css; charset=utf-8
X-Content-Type-Options: nosniff

body { margin: 0; }
~~~

JSON API:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store

{"status":"ok"}
~~~

The JSON serializer must produce a valid response. `nosniff` does not fix malformed JSON and does not replace output encoding when data is rendered in HTML.

## 4. Choosing the accurate Content-Type for the content

### 4.1. HTML

Only return `Content-Type: text/html` for HTML documents actively generated by the application with an appropriate rendering policy. HTML content must be produced from templates or sanitizers appropriate for the context; do not serve raw user input as HTML merely because the extension is `.html`.

Example:

~~~http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
~~~

`nosniff` does not make HTML safe. If HTML contains user content, allowlist-based HTML sanitization and context-appropriate output encoding are required. For uploaded HTML files, default to downloading or serving them from a separate origin with minimal cookies and privileges; do not place them in an application origin that holds privileged sessions.

### 4.2. JavaScript

Use a JavaScript media type supported by browsers and aligned with current standards, typically `text/javascript`. Avoid returning JavaScript as `text/plain`, `text/html`, or `application/octet-stream` and expecting the browser to sniff it correctly.

For script resources:

- Use fixed asset URLs or build artifacts controlled by the application.
- Do not use an endpoint that reflects input as a script.
- Return the accurate JavaScript `Content-Type`.
- Send `X-Content-Type-Options: nosniff`.
- Combine with appropriate CSP `script-src` and integrity controls.
- Do not insert JSON data or user input into script sources via string concatenation.

If scripts are loaded from a CDN, verify that the CDN preserves the correct `Content-Type` and security headers.

### 4.3. CSS

Stylesheets should be served with `Content-Type: text/css`. With `nosniff`, browsers can block stylesheets that have an unsuitable MIME type.

Do not return user content directly as CSS. CSS can contain resource URLs and features that affect rendering or trigger network requests. If the product lets users customize themes, use a schema or a dedicated CSS sanitizer with a clear policy; do not allow arbitrary raw stylesheets to run on a privileged origin.

### 4.4. JSON

JSON APIs should return `Content-Type: application/json; charset=utf-8` if the framework and contract use the `charset` parameter. Do not return JSON as `text/html`. Do not use JSONP or callback scripts unless the product has a clear need and threat model.

Use a JSON serializer instead of string concatenation. When JSON data is placed into HTML, scripts, or attributes, it must be encoded for the target context; `application/json` only describes the response representation and does not make a JSON string safe inside HTML.

For JSON endpoints containing sensitive data, set appropriate cache policies as well as authentication and authorization. `nosniff` helps the browser handle the media type properly in supported contexts, but it does not protect against leaks via CORS or caching.

### 4.5. Raster images

For verified PNG, JPEG, WebP, or GIF files, `Content-Type` must reflect the actual format, such as `image/png` or `image/jpeg`. Do not reuse the MIME type submitted by the client during upload.

Images served inline should be representations that have been verified and processed according to the upload policy. For untrusted images, enforce size/pixel limits, decode/re-encode, strip unnecessary metadata, and store in non-executable storage.

Do not treat all `image/*` types as equally safe. SVG is an XML-based vector document and requires its own policy.

### 4.6. SVG

SVG is typically served with `image/svg+xml`, but SVG has a document structure and greater complexity than raster images. Browser handling can differ when an SVG is used in `img`, opened directly, or embedded in an `iframe` or `object`.

If SVG uploads are not needed, reject or rasterize them. If needed:

- Use a maintained SVG-aware sanitizer.
- Allowlist only required elements, attributes, and references.
- Strip scripts, event handlers, `foreignObject`, and unnecessary active content.
- Control external resources and CSS.
- Do not embed raw SVG inline into privileged pages.
- Consider a separate origin and `Content-Disposition: attachment` when inline rendering is not required.
- Test both image contexts and top-level navigation.

`nosniff` does not strip scripts or event handlers from SVG.

### 4.7. XML

XML should carry the media type specified by the contract, typically `application/xml` or `text/xml` depending on purpose and compatibility. A correct MIME type does not resolve XML parser risks such as external entities, entity expansion, or resource exhaustion.

If the application parses XML, configure the parser securely: disable external entities and DTDs when not needed, and enforce size, depth, and time limits. If XML files are served solely for download, consider attachment disposition and an appropriate origin.

### 4.8. PDFs and documents

PDFs normally use `application/pdf`. Browsers can open them with a built-in viewer when the response is served inline. For user-uploaded documents, decide explicitly whether preview is allowed or only download.

- Inspect the file with an appropriate parser or scanner.
- Enforce size and processing-time limits.
- Do not trust the client's extension or MIME type.
- Use `Content-Disposition: attachment` if preview is not needed.
- If previewing, use a managed viewer and consider a separate origin.
- Do not let the PDF viewer access cookies or privileged APIs beyond what is required.

For Office documents or complex formats, prefer download or conversion via an isolated worker if the product requires preview.

### 4.9. Unknown binary files

If the file type cannot be determined or the product does not need the browser to render it, use `application/octet-stream` and `Content-Disposition: attachment`. Do not declare `text/html` or an active media type just to force the browser to display it.

Nevertheless, `application/octet-stream` does not guarantee a file cannot cause harm when a user downloads and opens it in another application. Upload validation, malware scanning where appropriate, storage isolation, safe filenames, and file-type warnings are still required.

## 5. Content-Disposition: inline and attachment

### 5.1. Inline

`Content-Disposition: inline` suggests that the browser display the content inside the browser if that type is supported. Only use `inline` when the application has verified the content type and accepts how the browser handles it.

Example with a re-encoded raster image:

~~~http
Content-Type: image/png
Content-Disposition: inline
X-Content-Type-Options: nosniff
~~~

Inline does not mean the content is safe. SVG, HTML, PDF, or formats with complex parsers require separate evaluation.

### 5.2. Attachment

`Content-Disposition: attachment` suggests that the browser download the content rather than display it inline:

~~~http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
~~~

The filename in the header must be generated safely. If Unicode support is needed, use the `filename*` mechanism per HTTP standards and an appropriate header serializer library. Do not concatenate raw filenames from the client into the header because this can cause header injection or misleading filenames.

`attachment` reduces the risk of the browser rendering directly inside the current page, but it does not protect users when they open the file with another application. File types, scanners, warnings, and download policies must still be considered.

### 5.3. Do not use Content-Disposition instead of MIME validation

A file declaring `Content-Disposition: attachment` can still be downloaded with malicious content. Conversely, an inline file still needs an accurate `Content-Type` and corresponding protective layers.

`Content-Type` describes the representation; `Content-Disposition` suggests how to present or download it. The two headers complement each other and do not replace one another.

## 6. Protecting file uploads and static content

### 6.1. Verify content on the server

A secure upload pipeline typically includes:

1. Authenticating the user and authorizing upload access to the resource/tenant.
2. Enforcing request size and file size limits at ingress.
3. Generating a server-side object key.
4. Checking the extension as a secondary signal, never as proof.
5. Checking the file signature.
6. Parsing or decoding with an appropriate library inside a resource-limited worker.
7. Checking dimensions, pixel/frame counts, structure, and resource limits.
8. Re-encoding formats that can be normalized.
9. Scanning for malware or quarantining according to the threat model.
10. Assigning the MIME type determined by the server.
11. Publishing the asset only after it passes policy checks.

Do not place uploaded files directly into an executable webroot or on the same privileged origin if unnecessary.

### 6.2. Separate storage and separate origin

Store user content in object storage or a non-executable location. For HTML, SVG, or files that browsers might interpret as documents, consider serving from a separate origin that does not share authentication cookies with the main application.

Considerations:

- Cookie `Domain` does not extend to the origin hosting uploads.
- CORS is enabled only when needed with an explicit allowlist.
- CSP on the file origin is configured appropriately.
- Private assets require authorization or short-lived signed URLs.
- Public assets have clear cache policies and lifecycles.
- Revoked files cannot continue to be accessed via old URLs.
- CDNs do not override `Content-Type` or security headers.

A separate subdomain does not automatically isolate if cookie `Domain` is set too broadly or other trust relationships exist. Evaluate cookies, CORS, storage, and network permissions together.

### 6.3. Do not use the client MIME type as final metadata

The multipart `Content-Type` or file extension from the client may be stored as reference metadata, but the response `Content-Type` must be decided by the server based on verification results and the output pipeline.

If a file is converted to WebP, the response must use `image/webp`. If the parser cannot identify the format, do not guess from the extension; reject it or treat it as an unknown download per policy.

### 6.4. Do not serve user HTML on a privileged origin

If users can upload HTML, the browser can execute scripts when the file is opened in an applicable origin. `X-Content-Type-Options: nosniff` is not a complete solution for top-level HTML navigation.

Options:

- Disallow HTML uploads if there is no business need.
- Serve as `text/plain` or `application/octet-stream` with `attachment` if the goal is downloading text/files.
- Serve previews on a separate origin without application session cookies.
- Use a sandboxed viewer or convert to a safe format per policy.
- Do not insert raw content into the main page.

Do not return user-submitted HTML as `text/html` in an application origin that has access to user data.

## 7. Combining nosniff with CSP and other headers

### 7.1. CSP

Content Security Policy restricts which sources of scripts, styles, frames, objects, and other resources a document is allowed to load or execute. CSP can reduce the impact of untrusted content, but it does not replace accurate MIME types or `nosniff`.

Example baseline policy:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
~~~

The actual policy must fit the application's resources. If a page needs iframes or scripts from a CDN, allowlist the exact required origins. Do not add `unsafe-inline` or `unsafe-eval` merely as a temporary workaround without evaluation.

### 7.2. Content-Security-Policy sandbox

CSP `sandbox` can apply sandbox-like restrictions to a document. It is useful for certain preview pages or untrusted content, though it must be configured according to the use case and browser support. Do not assume it replaces a separate origin or upload validation controls.

### 7.3. X-Frame-Options and frame-ancestors

`X-Frame-Options` or CSP `frame-ancestors` controls whether other websites may embed the current page. They do not determine whether the browser sniffs MIME types for scripts or file downloads. This is a separate defensive layer to mitigate clickjacking.

### 7.4. Referrer-Policy and Permissions Policy

`Referrer-Policy` limits URL information sent in `Referer`. `Permissions-Policy` restricts certain document and iframe capabilities. They may be needed for preview pages or embedded content, but they do not replace `Content-Type`, `nosniff`, or file validation.

### 7.5. Summary headers by response type

| Response | Content-Type | Additional headers typically needed |
|---|---|---|
| Application-generated HTML | `text/html; charset=utf-8` | `nosniff`, CSP |
| JavaScript | `text/javascript; charset=utf-8` | `nosniff`, CSP on the calling document |
| CSS | `text/css; charset=utf-8` | `nosniff` |
| JSON API | `application/json; charset=utf-8` | `nosniff`, appropriate cache policy |
| Verified raster image | `image/png`, `image/jpeg`, `image/webp` | `nosniff`, cache policy |
| Untrusted SVG | `image/svg+xml` if actually served | origin isolation, CSP/attachment per use case |
| PDF preview | `application/pdf` | attachment or dedicated viewer per policy |
| Unknown file | `application/octet-stream` | attachment, safe filename, `nosniff` |

The additional headers in the table are suggestions by use case, not a single configuration for every route. Verify real browser behavior and framework details.

## 8. API responses and MIME confusion

### 8.1. JSON APIs must return JSON

API endpoints returning JSON require `Content-Type: application/json`. Do not let error middleware return an HTML page for an API route that clients or proxies might still handle as JSON.

If an error occurs before the application generates a response, a reverse proxy may return a default HTML page. Clients need to handle actual media types and servers need to configure consistent error responses.

Do not wrap JSON data in `text/html` just to make it easier to view in a browser. If debugging is needed, use an API tool or an appropriate viewer.

### 8.2. Do not use MIME type instead of authorization

`Content-Type` only describes the representation type. It does not prove the caller has permission to read the data. An `application/json` response can still leak data if authorization is broken. An `image/png` response can still be a private asset.

Check authorization by user, tenant, resource, and action before serving. Caching of private responses must be configured properly.

### 8.3. JSON hijacking and modern understanding

Certain historical issues involving browsers treating JSON responses as scripts led to workarounds such as prefixes or specialized endpoint designs. Do not copy legacy workarounds without understanding modern browsers and the API contract.

Use `Content-Type: application/json`, `nosniff`, authentication/authorization, proper CORS policies, and a JSON serializer. Do not return JSONP or JavaScript wrappers for sensitive data without a clear justification.

### 8.4. Do not return sensitive data in HTML error pages

APIs may have their responses replaced with an error document by a reverse proxy or framework. Ensure error pages do not contain request bodies, headers, cookies, tokens, or stack traces. If the client expects JSON, the error handler should return a JSON error schema with the accurate `Content-Type` once the request reaches that layer.

## 9. Cache, CDN, and reverse proxy

### 9.1. Headers at the origin can be altered

An application may send accurate `Content-Type` and `nosniff`, yet a CDN or reverse proxy might:

- Override `Content-Type` based on extension.
- Strip `X-Content-Type-Options`.
- Serve stale object storage metadata.
- Return an old cached response after a file has been converted.
- Serve the same object across multiple routes with differing policies.

Test responses at the public edge, not only from localhost or the application server.

### 9.2. Cache keys and representations

If the same URL returns different representations depending on `Accept` or content negotiation, appropriate `Vary` headers and accurate cache keys are required. Do not let the cache pair one `Content-Type` with the body of a different representation.

When replacing a file or changing MIME metadata, invalidate the cache and version URLs according to policy. Do not allow the CDN to keep serving new bytes with old headers or vice versa.

### 9.3. Caching private data

For personal files, tokens, or session-specific responses, set an appropriate `Cache-Control`. `Vary` does not replace authorization and does not guarantee a shared cache will not store data. `private` or `no-store` may be needed depending on the data and architecture.

Signed URLs must restrict the object, method, duration, and permissions. Do not issue download URLs with overly broad permissions or longer lifetimes than needed.

## 10. Testing real browsers and responses

### 10.1. Testing Content-Type

For each endpoint, verify:

- Status code and response body.
- `Content-Type` matching the actual format.
- `charset` matching the text content.
- Presence of `X-Content-Type-Options: nosniff`.
- Proper `inline`/`attachment` in `Content-Disposition`.
- Appropriate CSP and additional headers.
- Headers are not overridden by proxy/CDN.
- No duplicate or conflicting `Content-Type` headers.

Inspect response headers from a production-like environment over the actual public route.

### 10.2. Testing script and stylesheet mismatches

Create test resources in a test environment:

- Script URL returning `text/plain`.
- Script URL returning `text/html`.
- Stylesheet returning `text/plain`.
- Stylesheet returning `text/css`.
- Response without `Content-Type`.
- Response with a `Content-Type` that mismatches its content.
- `nosniff` enabled and disabled in separate tests.

Verify that the browser blocks resources with mismatched MIME types when `nosniff` applies. Do not merely check that the server returns the header; observe console/network logs and page behavior.

### 10.3. Testing uploads and navigation

- Valid image files and files with spoofed extensions.
- SVG opened in `img`, top-level navigation, and `iframe`.
- HTML uploads downloaded or served on a separate origin.
- PDF inline and attachment per policy.
- Polyglot files or files with conflicting signatures.
- Spoofed client `Content-Type`.
- Redirects to files or other origins.
- Downloaded files whose filenames contain CR/LF or special characters.
- Cache/CDN behavior after MIME metadata changes.

Do not use real malicious files in production environments. Use safe fixtures that simulate MIME mismatches and non-executable payloads.

### 10.4. Test matrix

| Resource type | Content-Type | nosniff | Expected result to verify |
|---|---|---|---|
| Valid JavaScript | `text/javascript` | Yes | Browser loads script per MIME policy |
| JavaScript returning `text/plain` | `text/plain` | Yes | Browser blocks script due to MIME mismatch |
| Valid CSS | `text/css` | Yes | Browser applies stylesheet |
| CSS returning `text/html` | `text/html` | Yes | Browser blocks stylesheet |
| JSON API | `application/json` | Yes | Client parses JSON; browser cannot rely on sniffing to switch context |
| Verified PNG | `image/png` | Yes | Browser renders image in proper context |
| SVG upload | `image/svg+xml` | Yes | Check dedicated SVG policy; `nosniff` does not sanitize SVG |
| HTML upload | `text/html` | Yes | Not served in privileged origin; use attachment or isolated origin |
| Unknown binary | `application/octet-stream` | Yes | Downloaded per policy, not forced inline |
| Response via CDN | Same as origin | Yes | Headers preserved and cache does not serve stale metadata |

### 10.5. Acceptance criteria

Ready for release when:

- Every endpoint and asset type has a clearly defined `Content-Type`.
- Response MIME types are based on verified content or server-generated representations.
- `X-Content-Type-Options: nosniff` is sent for responses needing protection.
- Scripts and stylesheets use appropriate media types and are verified in browsers.
- Untrusted files are not served as HTML in privileged origins.
- `Content-Disposition` is chosen based on inline/download requirements and filenames are safely constructed.
- SVG/XML/HTML/PDF have dedicated policies.
- Upload validation, parser limits, and storage isolation are enforced.
- CSP and origin isolation complement `nosniff`.
- Reverse proxies/CDNs do not override or strip security headers.
- Browser integration tests cover MIME mismatches and each critical destination.

## 11. Common mistakes

- **Relying solely on file extensions:** extensions do not prove content.
- **Trusting the Content-Type from client uploads:** clients can declare fake MIME types.
- **Using `application/octet-stream` for every response:** not a substitute for accurately determining MIME types.
- **Assuming `nosniff` disables all sniffing:** the header's scope depends on the destination and browser behavior.
- **Assuming `nosniff` automatically fixes `Content-Type`:** the header only restricts certain ways browsers handle MIME mismatches.
- **Treating `nosniff` as a sanitizer:** it does not strip scripts, event handlers, or active content.
- **Serving uploaded HTML on the application's origin:** can enable XSS or active content within a privileged security context.
- **Treating SVG like PNG:** SVG has a document structure and distinct capabilities.
- **Using `attachment` as an antivirus:** downloaded files can still be dangerous when opened.
- **Omitting `charset` for text:** can cause inconsistent character interpretation.
- **Returning JSON as `text/html`:** causes MIME confusion and breaks client behavior.
- **Not inspecting error responses:** proxies may return HTML for API endpoints.
- **Testing headers only at the application layer:** CDNs or proxies may modify responses.
- **Allowing all files inline:** browsers may invoke complex renderers or parsers.
- **Using CSP instead of `Content-Type`:** CSP and MIME policies address different problems.
- **Neglecting cache invalidation:** body and MIME metadata can fall out of sync.
- **Not testing in real browsers:** unit tests do not prove browser enforcement.

## 12. Review checklist

Before serving responses or uploaded files to browsers, verify:

- [ ] `Content-Type` accurately reflects the actual representation.
- [ ] Extension or client-sent MIME type is not used as the sole source of truth.
- [ ] Uploaded files undergo signature checks and are parsed/decoded with appropriate libraries.
- [ ] Complex file formats are subject to resource limits and processed in appropriate workers.
- [ ] `X-Content-Type-Options: nosniff` is sent on responses requiring protection.
- [ ] It is understood that `nosniff` is not a file filter and does not disable all MIME sniffing.
- [ ] JavaScript uses an appropriate JavaScript media type.
- [ ] CSS uses `text/css`.
- [ ] JSON APIs use `application/json` and a JSON serializer.
- [ ] HTML is only served inline when content is generated or sanitized according to policy.
- [ ] SVG has a dedicated policy; it is not treated as a raster image.
- [ ] XML parsers are securely configured if the application parses XML.
- [ ] PDF and complex formats have preview/download policies.
- [ ] Unknown files use `application/octet-stream` and `attachment` per policy.
- [ ] `Content-Disposition` filenames are constructed safely without concatenating raw client values.
- [ ] Untrusted user content is stored outside executable webroots.
- [ ] Uploaded HTML/SVG files are origin-isolated or downloaded instead of opened on a privileged origin.
- [ ] CSP, cookie scope, and CORS are evaluated for the origin hosting files.
- [ ] CDNs, reverse proxies, and object storage preserve `Content-Type` and security headers.
- [ ] Cache policies and invalidation match asset versions and access permissions.
- [ ] Browser integration tests cover script/style MIME mismatches, uploads, navigation, and downloads.

MIME sniffing is a browser compatibility mechanism, but it can cause data to be interpreted differently than the server intended. Declare `Content-Type` accurately based on the representation, send `X-Content-Type-Options: nosniff` to block critical MIME mismatch cases such as scripts and stylesheets, and do not treat this header as a substitute for validation or isolation. For user files, verify content, enforce parser limits, choose `inline` or `attachment` per policy, use separate origins for active content, and test through real browsers and CDNs.
