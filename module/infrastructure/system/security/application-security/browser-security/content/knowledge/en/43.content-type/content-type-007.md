# Upload responses: declaring a safe Content-Type after receiving files

## 1. Why must upload endpoint responses be controlled?

When a browser uploads a file, the request typically uses `multipart/form-data` or another body format. The server receives the bytes, validates the file, stores it, and returns a response reporting the outcome. This response can be JSON containing the file ID, scan status, size, and verified media type.

The upload request's `Content-Type` describes the data sent by the browser. The response's `Content-Type` describes the representation returned by the server. The two headers serve opposite directions. The server must never copy the client-declared MIME type into the response, nor echo the uploaded file's bytes in an HTML response merely to display the result.

A common vulnerability occurs when an upload endpoint accepts a user-controlled HTML/SVG file and immediately returns that content with `Content-Type: text/html`, or returns the file with a `Content-Type` based on the unverified filename. The browser can interpret the response as active content in the application's origin. If that page shares an origin with a logged-in application, the impact can extend well beyond a simple file download.

This lesson focuses on **post-upload responses**: choosing accurate status codes and media types, designing response bodies that contain only necessary metadata, handling errors safely, and separating preview/download endpoints from the file-ingestion endpoint.

After this lesson, you can:

- Distinguish the upload request's `Content-Type` from the response's `Content-Type`.
- Choose `application/json` or `application/problem+json` for upload APIs.
- Use appropriate status codes for synchronous uploads and asynchronous processing.
- Return verified metadata instead of reflecting file contents.
- Prevent stored XSS via upload responses and result pages.
- Design separate endpoints to preview or download inspected files.
- Apply appropriate `nosniff`, `Content-Disposition`, cache policies, and CORS.
- Handle `413`, `415`, `422`, and `5xx` errors without leaking internal details.
- Test upload responses using DevTools and canary content.

## 2. Two directions of Content-Type in an upload flow

An upload flow has separate requests and responses:

```mermaid
sequenceDiagram
    participant B as Browser
    participant API as Upload API
    participant V as Validation/Scanner
    participant S as Private Storage
    B->>API: POST multipart/form-data
    Note over B,API: Request Content-Type describes uploaded body
    API->>V: Check bytes, parser, policy
    V-->>API: Verified metadata / reject
    API->>S: Store accepted file
    S-->>API: Internal storage key
    API-->>B: 201 application/json
    Note over API,B: Response Content-Type describes JSON metadata
```

Example request:

```http
POST /api/uploads HTTP/1.1
Content-Type: multipart/form-data; boundary=----browser-boundary
Accept: application/json

------browser-boundary
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

...file bytes...
------browser-boundary--
```

The `Content-Type: image/png` header inside the part is client-supplied metadata. The server must treat it as untrusted input.

A successful response may look like:

```http
HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store
Location: /api/uploads/upl_8f31c2

{
  "id": "upl_8f31c2",
  "status": "ready",
  "mediaType": "image/png",
  "size": 48231
}
```

`Content-Type: application/json` describes the JSON response. `mediaType` inside the JSON is the server-verified file metadata, not a response header, and must never be treated as proof of safety if simply copied from the request.

### 2.1 Request Content-Type does not dictate response Content-Type

Do not do this:

```javascript
// Wrong: reflects the client-declared MIME type.
res.setHeader("Content-Type", req.file.mimetype);
res.send(req.file.buffer);
```

That code mixes two roles: the uploaded file's MIME type and the response's media type. If a client declares `text/html` and uploads HTML, the server would return HTML directly from the upload route.

An upload API should return a fixed representation per contract, usually JSON or problem details. Dedicated download/preview endpoints then determine the media type based on verified metadata and display policies.

### 2.2 Accept and Content-Type cannot substitute for each other

| Header | Direction | Meaning |
| --- | --- | --- |
| Request `Content-Type` | Browser → server | Media type in which the request body is encoded. |
| Request `Accept` | Browser → server | Response media types the client can handle. |
| Response `Content-Type` | Server → browser | Actual media type of the response body. |

The browser sending `Accept: application/json` does not make the server return JSON automatically. The server must perform content negotiation or define the upload endpoint to always return JSON. If the server supports multiple response formats based on `Accept`, return the accurate `Content-Type` and `Vary: Accept` whenever representations vary by that header.

## 3. Choosing media types for upload responses

For upload APIs serving web UIs, `application/json` is typically the right choice for successful responses:

```http
Content-Type: application/json; charset=utf-8
```

JSON provides clients with a consistent data structure containing the file ID, processing status, and publicly permitted metadata.

Error responses can use `application/problem+json` per Problem Details:

```http
Content-Type: application/problem+json
```

Do not return the uploaded file under its original media type directly from the ingestion endpoint. Separating the upload result from file contents ensures the browser always interprets responses according to a clear API contract.

### 3.1 When to use application/json?

Use `application/json` for:

- Successful upload results.
- File processing statuses.
- File identifiers and internal resource URLs.
- Verified and display-permitted metadata.
- Structured validation results.

Example:

```json
{
  "id": "upl_8f31c2",
  "status": "scanning",
  "displayName": "avatar.png",
  "mediaType": "image/png",
  "size": 48231
}
```

`displayName` must be sanitized before storing/returning. JSON serialization protects JSON structure, yet the frontend must still encode the value when rendering inside HTML/DOM.

### 3.2 When to use application/problem+json?

Use Problem Details for API errors that clients can handle:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
X-Content-Type-Options: nosniff

{
  "type": "https://api.example.test/problems/unsupported-upload-type",
  "title": "Unsupported upload type",
  "status": 415,
  "detail": "The uploaded file format is not accepted.",
  "instance": "/api/uploads"
}
```

The response should provide only enough information for users to understand and correct the request. Never return stack traces, filesystem paths, bucket names, scanner internals, or file bytes.

### 3.3 Do not return text/html for API results

JSON-returning upload endpoints should not use `text/html` merely to embed a success message. If a browser navigates directly to the endpoint and receives HTML containing the filename or uploaded content, that data can become an injection point.

Do not use template strings to concatenate user input into HTML responses. If a result page is needed, render it through an auto-escaping template engine, encode for the exact context, and keep separate response policies.

## 4. Choosing HTTP status codes for uploads

Status codes describe the processing outcome; `Content-Type` describes the response body. Choose both independently and consistently.

| Status | When to use | Typical response |
| --- | --- | --- |
| `201 Created` | File verified and resource created. | JSON metadata, optionally with `Location`. |
| `202 Accepted` | Request accepted, pending scanning/processing. | JSON job/resource status. |
| `200 OK` | Upload endpoint completed an operation without creating a new resource per API semantics. | JSON result. |
| `204 No Content` | Succeeded with no body needed. | No response body; no `Content-Type` needed. |
| `400 Bad Request` | Malformed multipart/body or invalid request. | `application/problem+json`. |
| `401 Unauthorized` | Missing or invalid authentication. | Problem details or auth response per contract. |
| `403 Forbidden` | Authenticated but lacking upload permission. | `application/problem+json`. |
| `413 Content Too Large` | Request/file exceeds limits. | Problem details if server/proxy can return a body. |
| `415 Unsupported Media Type` | Request representation or file type not accepted by endpoint. | `application/problem+json`. |
| `422 Unprocessable Content` | Body parsed, yet file content fails policy/validation. | `application/problem+json`. |
| `429 Too Many Requests` | Rate limit/quota exceeded. | Problem details, optionally with `Retry-After`. |
| `5xx` | Internal or dependency failure. | Generic error, leaking no internal details. |

### 4.1 201 Created for synchronous uploads

If the server has stored the resource and it can be queried immediately, `201 Created` is natural. `Location` can point to the metadata API:

```http
HTTP/1.1 201 Created
Location: /api/uploads/upl_8f31c2
Content-Type: application/json; charset=utf-8
```

`Location` should not contain tokens, long-lived signed URLs, or filesystem paths. Clients should call the resource API using their current authorization.

### 4.2 202 Accepted for asynchronous scanning

If the upload was received while malware scanning, transcoding, or CDR is still pending, do not report `ready` prematurely. Return `202 Accepted` with the job/resource ID:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json; charset=utf-8
Location: /api/uploads/upl_8f31c2
Retry-After: 3

{
  "id": "upl_8f31c2",
  "status": "scanning",
  "statusUrl": "/api/uploads/upl_8f31c2"
}
```

Clients poll the status URL using normal session/authentication. Never put capability secrets in the URL merely so users can poll.

### 4.3 204 No Content has no body

If an API contract only needs to confirm deletion or replacement of an upload resource, `204` may fit. Do not send a JSON body with `204`; clients should not expect a representation to parse.

## 5. Designing response bodies with metadata only

Upload responses should tell the client what is needed to continue the UI flow. They should not return raw file bytes, filesystem paths, or all internal metadata.

Minimal response example:

```json
{
  "id": "upl_8f31c2",
  "status": "scanning",
  "displayName": "avatar.png",
  "mediaType": "image/png",
  "size": 48231,
  "createdAt": "2026-11-22T09:10:00Z"
}
```

Fields to consider:

| Field | Purpose | Rules |
| --- | --- | --- |
| `id` | Resource identifier for status polling. | Use internal/opaque ID; still verify authorization on every access. |
| `status` | Indicates `scanning`, `ready`, `rejected`, or other states. | Report `ready` only once the pipeline finishes. |
| `displayName` | Displays the filename in the UI. | Strip control characters, enforce length limits, and remove confusing characters. |
| `mediaType` | Tells the UI the verified file type. | Taken from server-side verification, never copied from multipart headers. |
| `size` | Displays file size. | Actual bytes received/stored by the server. |
| `createdAt` | Receipt timestamp. | Use server-generated timestamp. |

Do not return:

- Raw file bytes inside JSON or HTML.
- Filesystem paths, private buckets, or internally meaningful storage keys.
- Session IDs, access tokens, long-lived signed URLs, or scanner secrets.
- Stack traces, internal exception messages, or infrastructure configuration.
- Unsanitized original filenames if they may contain sensitive data or control characters.

### 5.1 File IDs are not authorization

Unpredictable IDs reduce enumeration risk, but do not replace permission checks. `GET /api/uploads/{id}` must authenticate the user and verify whether that user is permitted to read the specific resource. Returning a random ID in a response does not make the file public.

### 5.2 Do not return storage URLs by default

Avoid returning bucket URLs or long-lived signed URLs in upload responses when the client only needs to show status. If downloading is required, use an authorized download API or narrowly scoped, short-lived signed URLs that are never logged or sent to analytics.

### 5.3 Metadata must reflect actual processing state

If scanning is not finished, `mediaType` can be `pending`/absent or only the provisional expected format. Never label data as `verified` based solely on its extension. Responses should distinguish:

- `declaredMediaType`: client-declared, stored only for investigation if genuinely needed.
- `verifiedMediaType`: server-verified result.
- `status`: overall pipeline state.

Typically the API does not need to return `declaredMediaType` to the frontend; if stored for auditing, mark it explicitly as untrusted metadata.

## 6. Do not reflect upload contents in responses

Never return raw uploaded bytes directly from the file-ingestion endpoint. An HTML/SVG file can be rendered by the browser if the response declares a matching media type or the browser processes it by context. Echoing content can turn the upload API into an endpoint serving attacker-controlled content.

Unsafe example:

```javascript
app.post("/upload", upload.single("file"), (req, res) => {
  res.type(req.file.mimetype);
  res.send(req.file.buffer);
});
```

A client can send `mimetype` as `text/html` along with HTML bytes. The response becomes attacker-controlled HTML on the upload API origin.

### 6.1 Return JSON metadata instead of file bytes

Safer pattern:

```javascript
app.post("/api/uploads", upload.single("file"), async (req, res, next) => {
  try {
    const result = await validateAndStore(req.file, req.user);

    res
      .status(201)
      .type("application/json")
      .set("X-Content-Type-Options", "nosniff")
      .set("Cache-Control", "no-store")
      .json({
        id: result.id,
        status: result.status,
        displayName: result.safeDisplayName,
        mediaType: result.verifiedMediaType,
        size: result.size
      });
  } catch (error) {
    next(error);
  }
});
```

`validateAndStore` performs server-side processing: checking permissions, sizes, bytes, parsers, scanners, and storage. It must never trust `req.file.mimetype` as verification.

### 6.2 JSON serialization does not replace frontend output encoding

JSON responses keep data as JSON strings, yet when the frontend renders `displayName`, never insert it directly into `innerHTML`:

```javascript
const result = await response.json();
nameElement.textContent = result.displayName;
```

`textContent` displays data as text. If rich HTML is required, use an appropriate template/sanitizer and never inject untrusted filenames or metadata straight into HTML contexts.

### 6.3 Do not build HTML responses with string concatenation

Avoid:

```javascript
// Unsafe: displayName can be controlled by the uploader.
res.send("<h1>Uploaded " + req.file.originalname + "</h1>");
```

If the API needs to redirect to a result page, redirect to a fixed application route and store the result in server/session state. The result page fetches metadata via the API and renders it with output encoding.

## 7. Error responses must not disclose internals

Uploads can fail due to malformed multipart data, rejected MIME types, corrupted files, malware, quotas, or dependency errors. Responses should provide stable error codes and actionable messages.

Validation error example:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Content-Type-Options: nosniff
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/file-validation-failed",
  "title": "File validation failed",
  "status": 422,
  "detail": "The uploaded file could not be accepted.",
  "instance": "/api/uploads",
  "code": "UPLOAD_VALIDATION_FAILED"
}
```

Never include details such as scanner signatures, parser stack traces, absolute paths, temporary filenames, or bucket names in public responses.

### 7.1 Distinguishing 415 and 422

- `415 Unsupported Media Type`: the server does not support the media type of the request representation or the file type per endpoint policy.
- `422 Unprocessable Content`: the request body is parseable, yet the file content fails validation or policy.

The API contract must apply these two statuses consistently. Never return `200 OK` for a rejected file and force the frontend to infer failure from an error string.

### 7.2 413 may come from a proxy

A reverse proxy or CDN may reject a request before it reaches the application. In that case, the error body and `Content-Type` may be generated by the proxy. For consistent responses, configure error pages/API behavior at the edge; never assume the application always controls `413` responses.

### 7.3 Error details must not reflect input

Never return raw filenames, multipart headers, queries, or file-induced parser errors. If the filename must be mentioned in the UI, return a sanitized display name and encode it. For generic errors, use error codes so the frontend translates messages.

## 8. Protective headers for upload responses

An upload JSON response can use:

```http
HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store
```

### 8.1 X-Content-Type-Options: nosniff

`nosniff` is an additional safeguard telling browsers to apply strict MIME checking in contexts such as scripts and stylesheets. It does not turn a dangerous HTML response into JSON, verify uploaded files, or replace `Content-Disposition` on download endpoints.

The upload API must still declare an accurate `Content-Type: application/json` or `application/problem+json`. Never rely on `nosniff` to fix a response returning the wrong media type.

### 8.2 Cache-Control: no-store

Upload responses can contain file IDs, display names, or business statuses. For responses tied to a user/session, `Cache-Control: no-store` helps avoid storing representations in browser caches or shared caches under HTTP caching rules.

Never send `public` or `s-maxage` on private responses merely for performance. If metadata endpoints are allowed to cache, design cache keys, authorization, and `private`/`no-store` per threat model.

### 8.3 Content-Security-Policy is not a replacement for Content-Type

CSP can protect a result or preview HTML page by restricting scripts/resources. Yet CSP does not make JSON into JSON and does not validate uploaded bytes. Use CSP for HTML pages; use accurate media types for API responses.

### 8.4 Context-appropriate Referrer-Policy and Permissions Policy

JSON upload APIs typically do not need a document-style policy like HTML pages. For sensitive upload or preview pages, consider `Referrer-Policy: no-referrer`, CSP, and an appropriate Permissions Policy. Only add headers the endpoint genuinely needs; do not treat them as defenses against upload MIME confusion.

## 9. Upload response example with Spring Boot

In Java/Spring applications, declare request and response media types explicitly:

```java
@RestController
@RequestMapping("/api/uploads")
class UploadController {

    private final UploadService uploadService;

    UploadController(UploadService uploadService) {
        this.uploadService = uploadService;
    }

    @PostMapping(
        consumes = MediaType.MULTIPART_FORM_DATA_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<UploadResponse> upload(
            @RequestPart("file") MultipartFile file,
            Principal principal) {

        VerifiedUpload saved = uploadService.validateAndStore(file, principal);

        UploadResponse body = new UploadResponse(
            saved.id(),
            saved.status(),
            saved.safeDisplayName(),
            saved.verifiedMediaType(),
            saved.size()
        );

        return ResponseEntity
            .created(URI.create("/api/uploads/" + saved.id()))
            .contentType(MediaType.APPLICATION_JSON)
            .header("X-Content-Type-Options", "nosniff")
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .body(body);
    }
}
```

Response DTO:

```java
public record UploadResponse(
    String id,
    String status,
    String displayName,
    String mediaType,
    long size
) {}
```

`UploadService.validateAndStore` must verify bytes, parsers, sizes, quotas, malware scans, and access rights. Never take `MultipartFile.getContentType()` as `verifiedMediaType`; that value comes from the request part and is client-controlled.

### 9.1 Declaring consumes and produces

- `consumes = MULTIPART_FORM_DATA_VALUE` restricts the request body types the endpoint accepts.
- `produces = APPLICATION_JSON_VALUE` describes the response representation the endpoint provides.

`consumes` does not verify file bytes. Nor does `produces` guarantee a safe body if the controller returns untrusted data or builds raw HTML.

### 9.2 Returning ProblemDetail for errors

Spring supports `ProblemDetail` to represent errors:

```java
@ExceptionHandler(UploadValidationException.class)
ResponseEntity<ProblemDetail> handleUploadValidation(
        UploadValidationException exception) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.UNPROCESSABLE_ENTITY,
        "The uploaded file could not be accepted."
    );
    problem.setType(URI.create(
        "https://api.example.test/problems/file-validation-failed"
    ));
    problem.setTitle("File validation failed");
    problem.setProperty("code", "UPLOAD_VALIDATION_FAILED");

    return ResponseEntity
        .status(HttpStatus.UNPROCESSABLE_ENTITY)
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .header("X-Content-Type-Options", "nosniff")
        .header(HttpHeaders.CACHE_CONTROL, "no-store")
        .body(problem);
}
```

Never place `exception.getMessage()` inside `detail` if the message may contain paths, parser internals, or attacker-crafted data. Write internal details to controlled logs correlated by request ID.

## 10. Browser sending FormData and reading responses properly

When using `FormData`, let the browser generate `Content-Type` along with the boundary:

```javascript
const formData = new FormData();
formData.append("file", fileInput.files[0]);

const response = await fetch("/api/uploads", {
  method: "POST",
  body: formData,
  headers: {
    Accept: "application/json, application/problem+json"
  },
  credentials: "same-origin"
});
```

Do not manually set `Content-Type: multipart/form-data` when the body is `FormData`. The browser must append the actual boundary to the header; setting the header manually without the boundary can prevent the server from parsing the multipart body.

### 10.1 Check response media type

The client should verify that the server returned a contracted representation before parsing:

```javascript
function mediaTypeOf(response) {
  return (response.headers.get("content-type") || "")
    .split(";", 1)[0]
    .trim()
    .toLowerCase();
}

async function readUploadResponse(response) {
  const mediaType = mediaTypeOf(response);

  if (response.status === 204) {
    return null;
  }

  if (
    mediaType !== "application/json" &&
    mediaType !== "application/problem+json"
  ) {
    throw new Error("Unexpected upload response media type");
  }

  const body = await response.json();

  if (!response.ok) {
    throw new Error(body.detail || "Upload failed");
  }

  return body;
}
```

Never display raw response bodies when a server/proxy returns an HTML error page. Use only error fields defined in the schema and render them as text. For `204` responses, do not call `response.json()` because there is no body.

### 10.2 Do not turn error responses into HTML

If a proxy returns a `413` or `502` HTML page, the frontend should show a generic error and record the request ID if available. Never insert the HTML response into `innerHTML` or open it inside an iframe just to show an error message.

### 10.3 Check status and schema

Beyond media type, check required fields:

- `id` is a string matching the API contract format.
- `status` belongs to the defined enum.
- `size` is a non-negative number within application limits.
- `mediaType` belongs to the server-verified set.

Client validation helps handle protocol errors gracefully; authorization and metadata accuracy remain the server's responsibility.

## 11. Asynchronous uploads and status responses

Many systems require time for scanning, image/video conversion, decompression, or CDR. Upload APIs should reflect the processing lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Quarantined
    Quarantined --> Scanning
    Scanning --> Ready: pass
    Scanning --> Rejected: fail
    Scanning --> Failed: scanner error
    Ready --> Deleted
    Rejected --> Deleted
    Failed --> Retryable
```

A `202 Accepted` response only confirms that the server received the processing request. It does not confirm that the file is safe or downloadable.

### 11.1 Status endpoint

Example:

```http
GET /api/uploads/upl_8f31c2 HTTP/1.1
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff

{
  "id": "upl_8f31c2",
  "status": "scanning",
  "canDownload": false
}
```

Only when the status is `ready` and policy permits should the API return `canDownload: true` or expose download routes. The `canDownload` value only assists the UI; the download endpoint must still enforce authorization and check file status.

### 11.2 Do not let clients decide a file is safe

Never let the frontend switch status from `scanning` to `ready` merely because enough time has elapsed. The server is the source of truth for scanner results, moderation, and policies. Every download/preview endpoint must check status on the server.

### 11.3 Handling scanner failures

Distinguish `rejected` from `failed`:

- `rejected`: content violates policy or was flagged as unacceptable by the scanner.
- `failed`: pipeline could not conclude due to a dependency failure or timeout.

Never expose scanner signatures or internal rules. Return generic codes such as `UPLOAD_REJECTED` or `UPLOAD_PROCESSING_FAILED`, accompanied by a request ID for investigation.

## 12. Preview and download must be separate endpoints

Upload responses return metadata. If the product needs to open files, create separate endpoints with explicit authorization and response policies.

| Endpoint | Response | Purpose |
| --- | --- | --- |
| `POST /api/uploads` | `application/json` | Receive file and return metadata. |
| `GET /api/uploads/{id}` | `application/json` | Return status/metadata. |
| `GET /api/uploads/{id}/download` | Verified media type + attachment | Download file. |
| `GET /api/uploads/{id}/preview` | Verified media type or preview rendition | Display permitted content. |

### 12.1 Safe downloads

A download handler must:

- Authenticate the user and check permissions for the file ID.
- Verify the file status is `ready`.
- Use the server-verified media type.
- Use `Content-Disposition: attachment` for untrusted content.
- Add `X-Content-Type-Options: nosniff`.
- Use `Cache-Control: private, no-store` if the file is sensitive.
- Never construct filesystem paths from user IDs or filenames.

### 12.2 Safe previews

Previews should support only strictly necessary file types. For HTML/SVG or formats with active content, prefer sanitizing/rasterizing or using a separate origin without application cookies. Use sandboxed iframes and appropriate CSP; never rely on the upload JSON response to protect the preview page.

### 12.3 Never serve raw uploads unconditionally from the same origin

A public static route such as `/uploads/{filename}` can bypass authorization, scan status, and download handler header policies. User-controlled files should live outside the web root, accessed through a controller or storage gateway that verifies permissions and sets response headers.

## 13. CORS and cross-origin upload responses

If the frontend and upload API live on different origins, browsers apply CORS to decide whether JavaScript can read the response. CORS does not verify files and does not replace authorization.

Example response for an allowlisted frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST, GET, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-CSRF-Token
Vary: Origin
```

If using cookie credentials:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use `Access-Control-Allow-Origin: *` with credentialed CORS. The server must match `Origin` against an exact allowlist before reflecting the origin in the response.

### 13.1 CORS does not prevent servers from receiving cross-site uploads

An HTML form can send requests to another website without JavaScript needing to read the response. The browser may block the attacker from reading the response due to CORS while the server still processes the request. Therefore, CORS is not CSRF protection.

If the upload endpoint uses cookie sessions:

- Use CSRF tokens for state-changing requests.
- Validate `Origin` against an allowlist where appropriate.
- Use Fetch Metadata as an additional defense layer.
- Set `SameSite` cookies matching the application flow.
- Never let an upload endpoint mutate resources solely because the browser sent cookies.

### 13.2 CORS responses and Content-Type responses are separate policies

`Access-Control-Allow-Origin` determines which origins can read the response. `Content-Type` describes the response body. A response with `application/json` is not automatically permitted cross-origin; a response with CORS allowed does not become safe if its body contains HTML or sensitive data.

### 13.3 Never reflect Origin arbitrarily

Avoid:

```javascript
// Wrong: every Origin is granted permission to read responses.
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
```

Check `Origin` against a configured allowlist; do not use substring checks such as `endsWith("example.com")` if spoofed hostnames could match. When responses vary by `Origin`, include `Vary: Origin`.

## 14. Redirects after upload

Some traditional upload forms use Post/Redirect/Get:

1. Browser POSTs multipart to the upload endpoint.
2. Server processes and stores the result.
3. Server returns `303 See Other` to a fixed result page.
4. Browser GETs the result page via a clean URL.

Redirects can fit HTML form navigations, whereas APIs called via `fetch` should generally return JSON directly.

### 14.1 Never redirect to client-controlled URLs

Never accept `returnUrl` or `next` from a form and redirect arbitrarily after an upload. This can become an open redirect. Use a fixed route or validate redirect targets against an allowlist.

### 14.2 Never carry secrets in redirect URLs

Never place session IDs, reset tokens, storage keys, or private data in the query string of a result page. If passing an upload ID is required, use an authorization-checked resource ID and avoid treating IDs as credentials. For form navigations, store flash state in the server-side session and redirect to a clean URL.

### 14.3 HTML result pages must encode output

If the server returns an HTML page after redirecting, use an auto-escaping template. Never concatenate `originalFilename` or parser errors directly into HTML. The HTML page needs CSP and security headers per application policy.

## 15. Content negotiation and consistent responses

Upload APIs should have an explicit response contract. If only JSON is supported, declare `produces: application/json` or return JSON consistently for all body-bearing outcomes.

If the server supports multiple representations by `Accept`:

- Select a genuinely supported media type.
- Return `406 Not Acceptable` if no matching representation exists per contract.
- Send `Vary: Accept` when caches/proxies must distinguish responses by `Accept`.
- Avoid returning HTML error pages to an API client requesting JSON without a clear convention.
- Keep schemas stable across API versions.

### 15.1 Never use request Content-Type to pick response format

Request `Content-Type` indicates how the upload body is encoded; it is not a request for the response format. For example, a `multipart/form-data` request can still receive an `application/json` response.

### 15.2 Do not return unexpected mixed formats

Avoid returning HTML on success while returning JSON on error if the client is built to parse only JSON. If an upload endpoint serves both form navigations and APIs, split routes or define explicit negotiation via `Accept`.

## 16. Testing upload responses

Test responses across varied inputs and processing outcomes. Use harmless canary files, never production credentials or files.

### 16.1 Response matrix

| Case | Request/file | Outcome | Expected response Content-Type |
| --- | --- | --- | --- |
| U1 | Valid multipart, scan complete | `201 Created` | `application/json` |
| U2 | Valid multipart, scan running | `202 Accepted` | `application/json` |
| U3 | Malformed multipart | `400 Bad Request` | `application/problem+json` |
| U4 | Unsupported request media type | `415 Unsupported Media Type` | `application/problem+json` if body returned |
| U5 | File parseable, yet rejected by policy | `422 Unprocessable Content` | `application/problem+json` |
| U6 | File exceeds limit | `413 Content Too Large` | Problem details if edge supports |
| U7 | Lacking upload permission | `401` or `403` | Error response per API contract |
| U8 | Upload succeeded, no body needed | `204 No Content` | No body/`Content-Type` |
| U9 | Scanner dependency failure | `5xx` or job status `failed` | Consistent error schema |

### 16.2 Inspecting headers and body

In DevTools → Network:

1. Select the upload `POST` request.
2. Check Request Headers and confirm the browser automatically added the multipart boundary.
3. Check Response Headers: status, `Content-Type`, `nosniff`, `Cache-Control`, `Location`, and CORS headers if cross-origin.
4. Check Response body and confirm only permitted metadata is present.
5. Verify no raw file bytes, storage paths, long-lived signed URLs, or stack traces appear.
6. Test with an HTML/SVG canary and verify the upload response remains JSON metadata.
7. Open the separate download/preview endpoints and verify headers match those endpoints' policies.

### 16.3 Testing responses through proxy/CDN

Do not test only against the local upstream app. Send uploads through a production-like staging path and verify the proxy/CDN does not:

- Change JSON `Content-Type` to `text/html`.
- Inject default HTML bodies into API errors.
- Cache private responses.
- Strip `nosniff` or required CORS headers.
- Overwrite status codes while breaking the error contract.

### 16.4 Verify body is not reflected

Place a canary string like `UPLOAD_CANARY_7f31` inside both the filename and the text file contents. Verify:

- The JSON response contains only the sanitized display name if required by schema.
- The response contains no file bytes or uploaded HTML.
- The frontend displays the filename via a text node.
- Logs/telemetry do not automatically record sensitive bodies.

## 17. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using multipart MIME type as response `Content-Type` | Uploaded HTML can be returned as HTML on the app origin. | Upload API returns JSON metadata; verify MIME separately. |
| Echoing file bytes in upload response | Creates an endpoint reflecting attacker-controlled content. | Separate upload, preview, and download. |
| Returning unsanitized filename in HTML | Stored/reflected XSS or UI spoofing. | Return JSON and render via `textContent`/auto-escaping. |
| Returning `200` for rejected files | Clients struggle to distinguish errors from success. | Use consistent status codes and error schemas. |
| Returning `202` while reporting file `ready` | Users can download files before scanning completes. | Return `scanning` status; download endpoint checks status. |
| Returning stack traces in Problem Details | Leaks paths, dependencies, and internals. | Use generic error codes and request IDs. |
| Letting clients choose storage `Content-Type` metadata | Files get distributed with wrong MIME types. | Server verifies and sets metadata. |
| Treating CORS as CSRF protection | Cross-site forms can still submit upload requests. | CSRF tokens, Origin/Fetch Metadata, and `SameSite`. |
| Caching private upload responses | Metadata can leak through caches. | `Cache-Control: no-store`. |
| Redirecting to arbitrary URLs | Open redirect after upload. | Fixed route or allowlist. |
| Testing only upstream app | Proxies/CDNs can alter headers/bodies. | Inspect final responses through the edge. |

## 18. Upload response review checklist

- [ ] Request `Content-Type` and response `Content-Type` are handled separately.
- [ ] Upload API declares response media type explicitly, usually `application/json`.
- [ ] API errors use `application/problem+json` or a defined error schema.
- [ ] Status codes accurately reflect created, accepted, rejected, and failed states.
- [ ] Response body contains only publicly permitted metadata.
- [ ] Returned MIME type is the server-side verification result, never copied from the client.
- [ ] Never echo file bytes or render uploaded content in responses.
- [ ] Filenames are sanitized and rendered by the frontend with output encoding.
- [ ] Private responses have an appropriate cache policy, usually `no-store`.
- [ ] `X-Content-Type-Options: nosniff` is present per policy.
- [ ] Downloads/previews have separate endpoints, authorization, and scan status checks.
- [ ] Active files like HTML/SVG are not served inline from the application origin by default.
- [ ] CORS uses an exact allowlist; cookie uploads enforce CSRF protection.
- [ ] Post-upload redirects never use arbitrary URLs or carry secrets.
- [ ] Error responses leak no stack traces, filesystem paths, or scanner internals.
- [ ] Tested through CDN/proxy and in DevTools with canary content.

## 19. Self-check questions

1. How does request `Content-Type` differ from response `Content-Type` in an upload flow?
2. Why do upload APIs typically return `application/json` rather than the file's MIME type?
3. How does `Accept` differ from `Content-Type`?
4. When should you return `201 Created` versus `202 Accepted`?
5. Why does `202` not mean a file is safe to download?
6. Why should response bodies contain metadata rather than raw file bytes?
7. Does JSON serialization prevent stored XSS if the frontend uses `innerHTML`?
8. How does `application/problem+json` help clients handle errors?
9. Distinguish `415` and `422` in an upload API.
10. Why might a `413` be generated by a reverse proxy instead of the application?
11. Why does CORS not replace CSRF protection for cookie-based uploads?
12. Why do preview and download require separate endpoints and policies?
13. Why does the frontend need to verify `Content-Type` before parsing JSON?
14. What should be inspected on the final response behind a CDN/proxy?

## 20. Summary

Upload requests and upload responses are two independent messages. A `multipart/form-data` request describes the bytes and metadata sent by the browser; an `application/json` response describes the outcome returned by the server. Never copy the client-declared MIME type into the response or echo file bytes from the upload endpoint. Return minimal verified metadata, use accurate status codes, and use `application/problem+json` for structured errors.

With asynchronous scanning, `202 Accepted` only confirms that the job was received; files may be downloaded or previewed only once the server marks them `ready` and checks permissions. Separate the upload API from status, download, and preview endpoints. Download handlers use verified media types, appropriate `Content-Disposition`, `nosniff`, cache policies, and authorization; active content like HTML/SVG must be isolated or processed through a safe pipeline.

The frontend should let the browser generate multipart boundaries, verify response media type/status/schema, and render filenames using text nodes or output encoding. CORS only governs whether cross-origin JavaScript can read responses; cookie-authenticated uploads still require CSRF protection. Finally, inspect responses behind CDNs/proxies with canary content to confirm headers, bodies, and statuses received by the browser match the API's security contract.
