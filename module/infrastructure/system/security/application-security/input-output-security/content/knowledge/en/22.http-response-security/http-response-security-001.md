# Accurate Content-Type and X-Content-Type-Options

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` scope, within the **HTTP response security** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls help prevent injection and XSS, handle dangerous files safely, and limit data leakage through logs, APIs, and shells.

Every HTTP response carries a representation: HTML, JSON, JavaScript, CSS, an image, a downloadable document, or another format. The `Content-Type` header declares the media type of that representation. If declared incorrectly or omitted, browsers and intermediary components may have to guess how to handle the content. A discrepancy between the content type the server intends to send and how the client interprets it can lead to MIME confusion, unintended content execution, or incorrect data processing.

Two controls must work together:

- **Accurate Content-Type:** declare the exact media type and charset for the bytes actually returned.
- **X-Content-Type-Options: nosniff:** instruct the browser not to perform certain MIME sniffing behaviors; in particular, browsers apply strict MIME checking for responses used as scripts or stylesheets.

`nosniff` is an additional defense layer. It does not fix an incorrect `Content-Type`, does not validate file contents, and is not a mechanism that blocks every way a browser can interpret content. The application must still choose the right media type, control uploaded files, and isolate untrusted content.

## 1. Content-Type describes the response representation

The `Content-Type` header has the general form:

~~~http
Content-Type: type/subtype
~~~

Some common media types:

| Actual content returned | Appropriate Content-Type |
|---|---|
| HTML | `text/html; charset=utf-8` |
| Plain text | `text/plain; charset=utf-8` |
| JSON API | `application/json` |
| JavaScript | `text/javascript; charset=utf-8` |
| CSS | `text/css; charset=utf-8` |
| XML | `application/xml; charset=utf-8` |
| PNG | `image/png` |
| JPEG | `image/jpeg` |
| WebP | `image/webp` |
| PDF | `application/pdf` |
| Binary content without a specialized format | `application/octet-stream` |

The media type must reflect the actual content after the application generates or transforms the representation. For example, if an endpoint serializes an object to JSON, the response must be JSON; if it returns an HTML error page, it must declare HTML. Do not use a single generic Content-Type for all routes simply because they are served by the same controller or framework.

For text-based formats, declare the charset consistently, usually UTF-8. JSON is standardized for interchange in UTF-8; applications should emit UTF-8 JSON and declare `application/json`. Avoid generating UTF-16 or another encoding and expecting the client to guess correctly.

Do not confuse the response `Content-Type` with the request `Content-Type`. The request header describes the representation the client sends; the response header describes the representation the server returns. Do not copy a client-supplied MIME type from an upload directly into the response Content-Type.

## 2. MIME sniffing and MIME confusion

MIME sniffing is when a browser or component identifies content based on bytes or signatures in the body when the media type is missing, ambiguous, or inappropriate. Specific behavior depends on the resource type, usage context, browser, and related headers.

Risk arises when a server intends to serve data as text or a downloadable file, but the client interprets it as an active content type. For example, a user-uploaded file whose name looks like an image actually contains HTML or SVG; if served on the application's origin with an improper content type, the browser may process it in an unintended way.

Common causes include:

- Not setting `Content-Type` or letting the framework infer it from an untrusted extension.
- Using `text/plain` or another MIME type for a body that is actually HTML/JavaScript.
- Trusting a user-supplied file extension.
- Using the MIME type from the upload request to decide the response type.
- Serving user-generated content inline on an origin that carries application cookies and privileges.
- Proxies, CDNs, or middleware altering or stripping headers while forwarding the response.

MIME sniffing does not occur uniformly in every situation. Never rely on the assumption that browsers will always sniff or always honor an incorrect MIME type. Always declare accurately, use `nosniff`, and design file delivery according to trust level.

## 3. What does X-Content-Type-Options: nosniff do?

Response header:

~~~http
X-Content-Type-Options: nosniff
~~~

The value used is `nosniff`. This header instructs the browser not to perform MIME sniffing in defined contexts for loading scripts and stylesheets. When a response is used as a script or stylesheet but has an unsuitable media type, the browser can block the resource rather than guessing and executing/applying it.

Examples:

- A script is requested as a script, but the server returns `text/plain`; with `nosniff`, the browser enforces strict MIME checking and blocks using that response as JavaScript.
- A stylesheet is requested as a stylesheet, but the server returns a media type other than `text/css`; the browser can block the stylesheet.
- If the response properly declares `text/javascript` or `text/css` matching its content, the resource can be processed normally.

`nosniff` does not mean:

- The browser will reject every response with a wrong MIME type across all navigation or download types.
- A malicious HTML file becomes harmless just because the header was added.
- JSON content is properly serialized or contains no sensitive data.
- Client-declared MIME types are validated.
- SVG, HTML, or uploaded file contents are sanitized.

Therefore, enabling `nosniff` for appropriate responses across the application is a good baseline, but you must still set an accurate Content-Type and handle untrusted files under a separate policy.

## 4. Setting the header at the server or middleware

`X-Content-Type-Options: nosniff` should be configured in a shared response layer to reduce the risk of missing new routes. At the same time, each endpoint must still declare the Content-Type matching its body.

Node.js/Express example:

~~~js
app.use((req, res, next) => {
  res.setHeader("X-Content-Type-Options", "nosniff");
  next();
});

app.get("/api/profile", (req, res) => {
  res
    .status(200)
    .type("application/json")
    .send(JSON.stringify({
      displayName: "Example User"
    }));
});

app.get("/help", (req, res) => {
  res
    .status(200)
    .type("text/html")
    .send("<!doctype html><html><body><h1>Help</h1></body></html>");
});
~~~

This example illustrates setting the global header and per-response media type. In production applications, prefer the framework's JSON response helper over manual serialization; use a template engine for HTML and keep auto-escaping enabled. If middleware runs after a route or another middleware overwrites headers, the policy might not apply as intended.

For ASP.NET Core, the header can be set in middleware:

~~~csharp
app.Use(async (context, next) =>
{
    context.Response.Headers["X-Content-Type-Options"] = "nosniff";
    await next();
});
~~~

Middleware ordering and responses generated before/after it must be verified against the actual pipeline. With a reverse proxy, API gateway, or CDN, verify the final headers received by the browser, not just the application configuration.

## 5. Content-Type must match the body and endpoint purpose

Each endpoint should have a clear response contract:

| Endpoint / purpose | Body | Content-Type |
|---|---|---|
| UI page | HTML rendered from a template | `text/html; charset=utf-8` |
| API success | JSON serialized from a DTO | `application/json` |
| API error | JSON error object if the API contract uses JSON | `application/json` |
| Error page for browser navigation | HTML error page | `text/html; charset=utf-8` |
| Untrusted file download | File bytes | Usually `application/octet-stream` with a download policy |
| Verified/transformed image download | Properly formatted image bytes | Corresponding image media type |
| Application CSS asset | CSS | `text/css; charset=utf-8` |
| Application JavaScript asset | JavaScript | `text/javascript; charset=utf-8` |

Do not return an HTML error page with `Content-Type: application/json`, or a JSON body under `text/html`, just because of a shared middleware. For APIs, both success and error responses must adhere to the same format contract. For request content negotiation, the server chooses a representation based on the content types the endpoint actually supports; if multiple representations exist, manage caching and `Vary: Accept` appropriately.

Responses with no body such as `204 No Content` do not need a Content-Type describing an empty representation. For redirects, check the status and Location; do not turn user-controlled content into an unexpected HTML page.

## 6. Charset and encoding of text content

Media type and charset must agree with the transmitted bytes. For HTML, declare UTF-8 in the header and in the document according to application standards:

~~~http
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
~~~

For JSON:

~~~http
Content-Type: application/json
X-Content-Type-Options: nosniff
~~~

The application should serialize JSON as UTF-8. There is no need to rely on client charset guessing or inject inconsistent BOMs. If the server converts content to another charset, the header must accurately describe the output bytes and the entire pipeline must handle it consistently.

Do not use a charset to fix a response whose body has the wrong format. For example, attaching `charset=utf-8` to HTML does not make a JSON body safe HTML. Content-Type identifies the representation type; charset only describes the character encoding of a text representation.

## 7. Handling uploaded and downloaded files

User-uploaded files are an untrusted data source. Extensions, filenames, and client-declared MIME types can all be wrong or intentionally crafted to deceive the system. Actual content must be identified using a format-appropriate verification workflow, not just a single header.

When receiving an upload:

1. Limit size, count, duration, and quota.
2. Check the file extension against a business allowlist.
3. Verify the actual signature/format with a suitable parser or decoder; do not treat magic bytes as sufficient proof.
4. Decode and re-encode images if the feature only needs raster images.
5. For SVG, HTML, XML, or documents capable of active content, use a dedicated sanitizer or reject if support is unnecessary.
6. Store files outside the web root or in separate object storage using server-generated storage names.
7. Record verified metadata and do not trust the request MIME type as a security decision.

When serving untrusted files:

- If users only need to download them, prefer `Content-Disposition: attachment` and `Content-Type: application/octet-stream`.
- Add `X-Content-Type-Options: nosniff` to the response.
- Do not serve untrusted HTML or SVG inline on the application's primary origin.
- If a preview is needed, consider converting to a safer format or using a separate origin without application cookies/privileges.
- Construct the `Content-Disposition` filename safely; remove CR/LF and control characters, and use a framework API to encode the header properly.

`Content-Disposition: attachment` is a download hint, not a content filter. If the application must display images inline, do so only after verifying and/or decoding and converting the content to an allowed raster format. For active content like SVG or HTML, consider origin isolation and sandbox policies.

## 8. SVG and formats that may contain active content

SVG is an XML-based vector format and can contain structures, links, or features that behave actively depending on the environment. Do not treat every `.svg` file as a harmless static image. If SVG is not needed, reject the upload. If needed, use a dedicated parser/sanitizer, restrict elements/attributes/protocols, strip disallowed behaviors, and test in browsers.

HTML, XML, PDF, and certain document formats may also contain external references or active behaviors depending on the viewer. Choose Content-Type according to actual bytes, but evaluate the format's active capabilities separately. For user-generated content, prefer downloading or serving from an isolated origin rather than inline on the application origin.

Do not use `text/plain` as the sole way to "neutralize" arbitrary content. Headers can influence how browsers handle content, but they do not replace download policies, origin isolation, or content inspection.

## 9. Do not take response Content-Type directly from client data

The following sources are not trustworthy enough to determine the response Content-Type:

- Upload request `Content-Type`.
- User-supplied filename extensions.
- A `mimeType` field in JSON or client-sent metadata.
- Filenames retrieved from the database that have not been verified.
- Partial content sniffing without using a proper parser/decoder.

Instead, the application should map verified formats to fixed media types. For example, only after a decoder confirms the content is PNG and the application has regenerated the PNG image can the response declare `image/png`. If a safe format cannot be determined, use `application/octet-stream` for download or reject it.

Do not reflect an arbitrary MIME value into response headers. Headers are part of the HTTP protocol; uncontrolled data can cause malformed headers or header injection if the framework does not handle it properly. Use the framework's header API, validate values against an allowlist, and do not concatenate header strings manually.

## 10. Related headers and their scope

`X-Content-Type-Options: nosniff` should be combined with other controls:

| Header / mechanism | Role | Limitations |
|---|---|---|
| `Content-Type` | Describes the media type and charset of the response | Only accurate when matching the actual representation |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing in specified browser contexts, especially scripts/styles | Does not sanitize content or block all navigations |
| `Content-Disposition: attachment` | Suggests the browser download the file instead of rendering inline | Does not verify content and does not replace origin isolation |
| Content Security Policy | Restricts sources and how scripts/styles may be loaded or executed | Does not fix a wrong Content-Type and does not replace output encoding |
| `frame-ancestors` in CSP | Controls which origins may embed the page | Does not replace message validation or content inspection |

Choose headers based on the response's function. Do not add headers arbitrarily and assume the system is secure. Check compatibility across CSP, download flows, iframes, and APIs according to product requirements.

## 11. Testing headers on actual responses

Tests must observe the final response after middleware, reverse proxies, gateways, and CDNs. Check status codes, headers, and bytes/bodies—not just source code configuration.

Test matrix:

| Case | Expected outcome |
|---|---|
| HTML page | `Content-Type: text/html; charset=utf-8`; `nosniff` present |
| JSON API success | `Content-Type: application/json`; body parses cleanly |
| JSON API error | Still returns JSON per contract; does not mistakenly return an HTML error page |
| CSS asset | `Content-Type: text/css`; browser loads stylesheet normally with `nosniff` |
| JavaScript asset | Correct JavaScript media type; browser does not need to guess MIME |
| Script response with wrong MIME | Browser blocks via strict MIME checking when `nosniff` applies |
| Stylesheet response with wrong MIME | Browser blocks stylesheet via strict MIME checking |
| Upload with spoofed extension and MIME | Does not trust client metadata; inspects actual format |
| Untrusted file download | Attachment policy and `application/octet-stream` applied as appropriate |
| User-generated SVG/HTML | Not served inline on the main origin unless processed and permitted |
| Error/redirect/edge response | Headers and Content-Type not dropped or overwritten incorrectly by middleware/proxy |
| Charset | UTF-8 bytes match declaration and content renders properly |

Browser DevTools Network or HTTP integration tests can verify response headers. With browser tests, confirm that script/style resources with wrong MIME types are blocked while valid resources continue working. For uploads, use safe fixtures with spoofed metadata to prove the application does not trust request headers or extensions. Do not use real malicious files in testing.

## 12. Common mistakes

| Mistake | Why it is insufficient | Remediation |
|---|---|---|
| Adding `nosniff` while Content-Type remains wrong | The header does not fix the representation or media type | Set accurate Content-Type matching the body |
| Assuming `nosniff` blocks all MIME sniffing across every navigation type | Strict checking scope depends on browser context | Combine download policies, origin isolation, and content inspection |
| Taking MIME type from upload requests | Clients control headers and can lie | Verify content and map media types server-side |
| Relying on filename extensions | Filenames do not prove format | Use a parser/decoder and allowlist |
| Serving uploaded SVG/HTML inline on the same origin | Active content can execute in the application origin | Use attachment, rasterization, or a separate origin |
| Using one Content-Type for both APIs and HTML pages | Clients misinterpret responses and may open up MIME confusion | Maintain per-endpoint response contracts |
| Configuring only in the app without checking proxy/CDN | Headers can be stripped or overwritten | Test final responses from edge to browser |
| Treating `Content-Disposition: attachment` as a sanitizer | The header does not clean file bytes | Inspect, convert, and isolate content |

## 13. Review checklist

- [ ] Every endpoint declares a Content-Type matching the actual representation.
- [ ] Charset for text content matches transmitted bytes; UTF-8 is preferred.
- [ ] JSON API successes and errors follow the same response contract.
- [ ] JavaScript and CSS assets have appropriate media types so strict MIME checking works.
- [ ] `X-Content-Type-Options: nosniff` is applied consistently to appropriate responses.
- [ ] Client-supplied MIME types, filename extensions, or metadata are not used for security decisions.
- [ ] Uploads are bounded and verified using an appropriate parser/decoder.
- [ ] Untrusted files are downloaded or served from an isolated origin per policy.
- [ ] SVG/HTML/XML and formats with active content are evaluated separately.
- [ ] Content-Disposition filenames are generated safely via framework APIs.
- [ ] Reverse proxies, gateways, and CDNs preserve required headers.
- [ ] Integration/browser tests cover headers, MIME mismatches, uploads, and error responses.

## Conclusion

`Content-Type` must accurately describe the representation the server actually returns; `X-Content-Type-Options: nosniff` helps browsers enforce strict MIME checking in critical contexts such as scripts and stylesheets. Together these controls reduce MIME confusion risks, but they do not replace validation, output encoding, sanitization, or file delivery policies. Declare media types based on verified content, use UTF-8 consistently, never trust client MIME metadata, serve untrusted files with a download policy or isolated origin, and test the final response after all middleware and proxies.
