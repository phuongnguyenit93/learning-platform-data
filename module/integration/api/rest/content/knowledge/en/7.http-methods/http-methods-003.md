# HEAD and its metadata relationship with GET

> Chapter: HTTP Methods · Module: INTEGRATION_API_REST

In a REST API, the URI identifies the resource, while the HTTP method expresses how to interact with it. `GET /documents/d-42/content` downloads a representation of the document; `HEAD` on the same URI lets the client inspect that representation via status and headers without downloading the body.

This lesson uses a document-download scenario to connect HEAD with resource design, HTTP contracts, caching, authentication, authorization, and implementation in Java/Spring.

## 1. Objectives

After this lesson, you can:

- Explain how HEAD relates to GET for the same resource and same data variant.
- Correctly read `Content-Type`, `Content-Length`, `ETag`, `Last-Modified`, and cache headers.
- Distinguish HEAD, conditional GET, and `304 Not Modified` responses.
- Design HEAD with the same access rules as GET while avoiding unnecessary content generation work.
- Document a HEAD contract and build appropriate test scenarios.

## 2. Core semantics

HEAD has semantics corresponding to GET, except the server must not send a response body. Headers should correspond to GET; the server may omit fields that can only be determined while generating content. HEAD belongs to the safe and idempotent group. Do not design a request body for HEAD in standard API contracts. These rules are described in [RFC 9110, Sections 9.2 and 9.3.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2).

This leads to three design principles:

1. Use the same resource URI for GET and HEAD. There is no need to create `/documents/d-42/head` or `/check-document` just to change the method.
2. Keep the same business decisions regarding resource existence, access permissions, and selected representation.
3. End the HEAD response after the header section, even when the result is an error.

Safe means the client does not request a business state change. A HEAD call must not mark a document as read, increment billed download counts, or trigger report generation. Access logs and operational metrics may still be recorded.

Idempotent does not mean every call receives the same status or headers. If a document is deleted between two calls, the first may return `200` and the next `404`; HEAD still does not request changing the document.

### 2.1. HEAD does not mean `204`

When a document can be downloaded normally, HEAD typically returns `200 OK` with no body. Do not change it to `204 No Content` simply because this method sends no body.

Conversely, a GET can lack a body because of its own status, such as `304`. Therefore, observing an empty body alone is not enough to determine a response's meaning.

### 2.2. Representation metadata, not just record metadata

A resource can be represented as PDF or JSON, in different languages, or with different content encodings. When comparing GET and HEAD, keep the same URI, query, credentials, and representation-selecting headers.

For example, HEAD with `Accept: application/json` is not a size measurement for a GET with `Accept: application/pdf`. Likewise, metadata for a gzip-compressed copy cannot arbitrarily be used for the identity representation.

## 3. A concrete GET and HEAD pair

Suppose `/documents/d-42/content` serves a PDF file of 1,048,576 bytes. JSON document metadata, if any, belongs to a separate contract, such as `GET /documents/d-42`.

### 3.1. GET downloads the content

```http
GET /documents/d-42/content HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Encoding: identity
Authorization: Bearer <access-token>
```

Header section of the response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 1048576
ETag: "d42-pdf-v7"
Last-Modified: Tue, 17 Nov 2026 02:00:00 GMT
Cache-Control: private, max-age=60

```

After the blank line, GET sends the actual PDF content. Binary data is omitted in the example.

### 3.2. HEAD retrieves response information only

```http
HEAD /documents/d-42/content HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Encoding: identity
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 1048576
ETag: "d42-pdf-v7"
Last-Modified: Tue, 17 Nov 2026 02:00:00 GMT
Cache-Control: private, max-age=60

```

The HEAD response ends here. The client does not wait to read 1,048,576 more bytes. The `Content-Length` value describes the content of the corresponding GET, not the number of body bytes received in HEAD.

From this result, the application can display the file type and expected size before the user decides to download. If the application definitely needs the file immediately, calling GET directly may make more sense than adding an extra HEAD round-trip.

## 4. Reading headers accurately

| Header | Usage in document download scenario | What to avoid |
| --- | --- | --- |
| `Content-Type` | Choose how to handle the representation, e.g., `application/pdf`. | Assuming HEAD must return `application/json` because the API usually uses JSON. |
| `Content-Length` | Content size that the corresponding GET will send, if known and provided by the server. | Setting `0` just because HEAD has no body. |
| `Content-Encoding` | Identify whether GET content is encoded, such as gzip. | Using the uncompressed length as the compressed length. |
| `ETag` | Store validator to resend in conditional requests. | Interpreting ETag as a checksum or fixed-format version number. |
| `Last-Modified` | Store modification time published by the server. | Treating a one-second-resolution timestamp as a detector for every rapid consecutive change. |
| `Cache-Control` | Specifies how to store and reuse the response. | Allowing public caching just because HEAD contains no body. |
| `Vary` | Distinguishes variants that depend on request headers. | Merging metadata of different variants based solely on URI. |
| `Location` | Follow redirect target when status requires it. | Treating a redirect response as the resource having been downloaded successfully. |

### 4.1. `Content-Length` may be absent

HEAD is permitted to omit `Content-Length`; if present, its value must equal the byte length of the corresponding GET content. Length rules are in [RFC 9110, Section 8.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6).

In a file download UI, unknown size should be displayed with a status like "unknown." Do not silently convert an absent header into size 0.

For dynamic JSON, Java character count is not UTF-8 byte count. With Vietnamese text, calling `json.length()` to produce `Content-Length` easily yields a wrong value. If advertising length, you must know the exact bytes of the transmitted representation, including any subsequent content transformations.

Avoid generating an entire large report just to count bytes for HEAD. For resources whose content is not yet materialized, the contract may avoid committing to supply size.

### 4.2. ETag is not an internal format contract

Applications should preserve the received ETag verbatim, including quotation marks and the `W/` prefix if present, for use in conditional requests.

In the example, `"d42-pdf-v7"` is an illustrative server-issued value. Clients should not parse out `v7` and construct `v8`. Servers should also not use a record version as a strong ETag if PDF content can change without that version changing.

Two files with different content can have the same size. Comparing `Content-Length` alone does not verify that a local copy is still current.

### 4.3. Do not compare every header rigidly

Even when a resource has not changed, `Date`, request trace IDs, or cache `Age` can differ between two calls. Checking GET against HEAD should focus on status and contractually meaningful metadata.

For some dynamic content, fields determinable only during content generation might not appear on HEAD. Do not build an assertion requiring every header of the two responses to match byte-for-byte.

## 5. Statuses, errors, and access rights

| Scenario | Possible HEAD result | Meaning to client |
| --- | --- | --- |
| File exists, caller authorized to read | `200 OK` | Can read available metadata; content not downloaded. |
| Resource moved to another URI | `301`, `302`, `307`, or `308`, per contract | Inspect `Location` and client redirect-following policy. |
| Validator in request confirms stored copy is usable | `304 Not Modified` | Result of conditional request, not HEAD's default. |
| Missing or invalid credentials | `401 Unauthorized` | Run authentication flow; inspect challenge header when applicable. |
| Authenticated but forbidden to read | `403 Forbidden` or `404` per resource-hiding policy | Do not infer read permission from the GET endpoint existing. |
| Resource not found | `404 Not Found` | No representation available to download for current request. |
| Server knows HEAD but resource does not support it | `405 Method Not Allowed` | Check `Allow` and API contract. |
| Server or dependent service fails | `5xx` | Handle per error and retry policy. |

All HEAD responses have no body, including `404` and `500`. If GET returns errors as `application/problem+json`, HEAD must not send that error object in the body. Clients use status and appropriate headers, such as a request trace ID, for diagnosis.

A secure design must apply the same authentication and object-level authorization to GET and HEAD. For instance, protecting only a `GET /documents/**` matcher in a security filter can leave HEAD exposed if other methods are allowed by default.

Even metadata can be sensitive: a record's existence, modification time, or file size all reveal information. For private documents, the choice between returning `403` and hiding via `404` must be consistent between both methods.

HEAD does not replace `OPTIONS` or CORS preflight requests. When cross-origin JavaScript needs to read a header not exposed by default by the browser, CORS configuration must expose that header, such as ETag, per the application's needs.

## 6. HEAD and conditional requests

HEAD controls omitting the body via the **method**. `If-None-Match` lets the server evaluate the client's stored version.

Suppose the client stored ETag `"d42-pdf-v7"`. It can send:

```http
HEAD /documents/d-42/content HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Encoding: identity
If-None-Match: "d42-pdf-v7"
Authorization: Bearer <access-token>
```

If the validator still matches the selected representation, the response may be:

```http
HTTP/1.1 304 Not Modified
ETag: "d42-pdf-v7"
Cache-Control: private, max-age=60

```

If the document changed to a new version, HEAD may return `200 OK` with the new ETag, while still sending no PDF. This is an easy point of confusion: HEAD `200` and HEAD `304` both lack a body, yet they convey different version information.

### 6.1. Choosing HEAD or conditional GET

| Need | Appropriate choice |
| --- | --- |
| Only inspect file type or known size | HEAD. |
| Check metadata without wanting the file even if it changed | HEAD, optionally with a validator. |
| Already have local copy and want the new version if data changed | GET with `If-None-Match`. |
| Definitely need to download content immediately | Direct GET. |

For example, using conditional GET for a screen that needs content yields two useful branches in one round-trip: `304` if the stored copy is still valid, or `200` with the new copy. Using HEAD first and then GET upon detecting changes costs an extra round-trip.

`If-Modified-Since` can be used when the contract provides `Last-Modified`. When both `If-None-Match` and `If-Modified-Since` are sent, evaluation should prioritize the ETag validator per HTTP semantics; do not invent an arbitrary AND combination.

### 6.2. HEAD does not lock the outcome for a subsequent GET

Between two requests, the document can change or access permissions can be revoked:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as REST API
    C->>A: HEAD /documents/d-42/content
    A-->>C: 200, ETag version 7, no body
    Note over A: Document moves to version 8
    C->>A: GET /documents/d-42/content
    A-->>C: 200, ETag version 8, new content
```

Therefore, size obtained from HEAD is only accurate as of response time. If business logic requires downloading one exact version, design immutable versioned URIs or use conditions like `If-Match` with a strong ETag and handle `412 Precondition Failed` when the version no longer matches.

## 7. Relationship with caching

HEAD can be cached under HTTP rules, though it lacks a body to satisfy a GET that needs content directly. A cache already holding a GET response can use its metadata for HEAD when applicable.

Upon receiving HEAD `200`, a cache may update the metadata of a stored GET entry if the variant matches, received validators match, and `Content-Length`, if provided, also matches. When conditions are not met, the cache should mark the stored GET entry as stale. This mechanism is described in [RFC 9111, Section 4.3.5](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.3.5).

In a document download application, this has two implications:

- Never overwrite a stored PDF body with an empty byte array just because HEAD was received.
- Do not treat status `200` from HEAD as sufficient to keep using an old PDF while ignoring validators and variants.

`Cache-Control: private, max-age=60` in the example permits private caches to use the response within the specified freshness window; it does not grant permission to store in shared caches. If policy requires storing neither document nor metadata, choose `no-store` for the relevant contract.

Do not hand-roll a full HTTP cache using only a `URI -> ETag` map. Caches must also consider method, variants, response age, cache directives, and authentication conditions.

## 8. Implementation with Java/Spring MVC

### 8.1. Starting from Spring's GET support for HEAD

In Spring MVC, `@GetMapping` automatically supports HEAD mapping. The HTTP handling layer strips content from HEAD responses, so a standard GET controller can serve HEAD without a separate handler. See [Spring Framework: HTTP HEAD, OPTIONS](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html#page-title).

Example declaring a handler to read document metadata:

```java
@GetMapping("/documents/{id}")
public DocumentView getDocument(@PathVariable("id") String id) {
    return documentService.findReadableDocument(id);
}
```

`DocumentView` and `documentService` are the application's DTO and service in the example. HEAD `/documents/d-42` can go through this handler; it describes the JSON representation of document metadata, not the PDF at `/documents/d-42/content`.

What must be measured is server-side work: omitting the network body does not necessarily avoid queries, DTO construction, or serialization. For large content, fetch metadata from a reliable store rather than generating and discarding the entire payload.

### 8.2. Separating metadata reading from opening content

The controller below illustrates a PDF resource stored as immutable versions. The example uses Java records and Spring MVC with `jakarta.servlet`; the service is injected by the application.

```java
import jakarta.servlet.http.HttpServletRequest;
import java.time.Duration;
import java.time.Instant;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/documents")
public class DocumentContentController {
    private final DocumentContentService service;

    public DocumentContentController(DocumentContentService service) {
        this.service = service;
    }

    @RequestMapping(
        path = "/{id}/content",
        method = {RequestMethod.GET, RequestMethod.HEAD},
        produces = MediaType.APPLICATION_PDF_VALUE
    )
    public ResponseEntity<Resource> content(
            @PathVariable("id") String id,
            HttpServletRequest request) {
        DocumentSnapshot snapshot = service.findReadableSnapshot(id);

        ResponseEntity.BodyBuilder response = ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_PDF)
            .contentLength(snapshot.length())
            .eTag(snapshot.etag())
            .lastModified(snapshot.modifiedAt().toEpochMilli())
            .cacheControl(CacheControl
                .maxAge(Duration.ofSeconds(60))
                .cachePrivate());

        if ("HEAD".equals(request.getMethod())) {
            return response.build();
        }

        return response.body(service.contentResource(snapshot));
    }

    public record DocumentSnapshot(
        String storageVersion,
        long length,
        String etag,
        Instant modifiedAt
    ) {}

    public interface DocumentContentService {
        DocumentSnapshot findReadableSnapshot(String documentId);
        Resource contentResource(DocumentSnapshot snapshot);
    }
}
```

Service contract in the example:

- `findReadableSnapshot` checks the caller's read permission and returns metadata for the exact PDF version; not-found or forbidden errors go through the common error mechanism.
- `length` is the exact byte length of the PDF to be sent, not the size of a Java object.
- `etag` is a valid validator for the representation, e.g., `"d42-pdf-v7"`, and changes whenever the representation needs a new validator.
- `contentResource` returns a resource reading the exact `storageVersion`, without silently switching to the latest version.
- Creating the `Resource` does not yet open a stream or load the entire file; content is read only when actually writing the response.

In the HEAD branch, the controller does not call `contentResource`. As a result, the system can read metadata from the database or object storage without downloading the PDF.

For a `ResponseEntity` with ETag or Last-Modified, Spring MVC has mechanisms to evaluate conditional GET/HEAD and convert the result to `304` when conditions match. See [Spring Framework: HTTP Caching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html#page-title). To skip even building the resource on an unchanged GET, conditions can be checked early in the controller via `WebRequest` APIs after permission checks.

The example assumes middleware does not alter the PDF representation's encoding or bytes after metadata is computed. If dynamic compression is enabled, ensure `Content-Length`, ETag, and variant configuration continue to describe the final transmitted representation accurately. This is why stored file length should not be blindly copied onto every response.

### 8.3. Parts that must stay aligned in other layers

The handler is only part of the request path. Gateways, security filters, exception handlers, and caching mechanisms must all handle HEAD properly.

In particular, do not let an error handler write JSON directly to the socket for HEAD. Also do not bypass permission checks for the HEAD branch just because it does not open the file. Verify behavior both in the application and along the actual path through the gateway.

## 9. Describing the contract in OpenAPI

Do not rely entirely on framework auto-support for HEAD to assume the API documentation describes HEAD. For clients needing this capability, declare the operation and response headers explicitly.

Here is an illustrative `paths` snippet for HEAD; security uses the OpenAPI document's global configuration or is added per the actual contract:

```yaml
paths:
  /documents/{id}/content:
    head:
      operationId: headDocumentContent
      summary: Read metadata of the downloadable PDF representation
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
        - name: If-None-Match
          in: header
          required: false
          schema:
            type: string
      responses:
        '200':
          description: Current metadata; response has no body
          headers:
            Content-Length:
              description: Byte count of corresponding GET, if determinable
              schema:
                type: integer
                format: int64
                minimum: 0
            ETag:
              description: Validator of selected representation
              schema:
                type: string
            Last-Modified:
              description: HTTP-date of published modification time
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
        '304':
          description: Validator matches; no body
        '401':
          description: Unauthenticated; no body
        '403':
          description: Not authorized to read; no body
        '404':
          description: Document not found; no body
```

Do not add PDF or JSON schemas to `responses.*.content` of a HEAD operation. `Last-Modified` uses HTTP-date format, not an ISO 8601 `date-time` string schema.

`Content-Type` in the actual response can still describe PDF as in the HTTP example. OpenAPI does not use a response header named `Content-Type` to replace its media-type rules; clarify this meaning in the operation description when needed while keeping HEAD without response content.

## 10. Observing behavior and designing tests

The following commands are for a local environment running a matching API. On PowerShell, invoke `curl.exe` to use the actual curl executable; add appropriate credentials if the endpoint is protected.

Inspect HEAD status and headers:

```powershell
curl.exe -sS -I -H "Accept: application/pdf" -H "Accept-Encoding: identity" http://localhost:8080/documents/d-42/content
```

Compare with GET headers; GET content is still transmitted, though discarded on the client side:

```powershell
curl.exe -sS -D - -o NUL -H "Accept: application/pdf" -H "Accept-Encoding: identity" http://localhost:8080/documents/d-42/content
```

`-I` requests HEAD. `-i` only prepends headers to a normal request's output and does not turn GET into HEAD. Calling GET and discarding output with `-o NUL` also does not yield HEAD's bandwidth savings.

### 10.1. Meaningful test scenarios

| Scenario | Outcome to verify |
| --- | --- |
| Stable resource, same caller, same representation selection | GET and HEAD have matching statuses; metadata of the same version is consistent. |
| Successful HEAD | Received body is 0 bytes; do not force `Content-Length` to be 0. |
| HEAD for nonexistent resource | Error status matches contract, no JSON error body. |
| HEAD missing token or unauthorized | Access decision is consistent with GET. |
| HEAD with matching `If-None-Match` | `304`, no body, appropriate validator/cache headers. |
| HEAD with stale `If-None-Match` | `200`, new metadata, no body. |
| Two files with different content but identical length | Validator changes accordingly; same length is not treated as same version. |
| Dynamic content without advertised length | Client still handles HEAD without `Content-Length`. |
| HEAD passing through gateway and compression | No body; metadata is not erroneously altered by intermediate layers. |
| HEAD branch optimized with metadata | Does not call content-open/read operations; still runs permission checks. |

Use a client capable of observing response bytes or run HTTP tests against a real server to verify no body is sent. A mock asserting only that the controller returns `null` does not prove the container, filters, and gateway behaved properly.

When the framework suppresses the body at the servlet layer, mock-based controller tests do not necessarily simulate that entire path. Choose the test layer based on what you need to verify: business decisions in the service, content-opening optimization in the controller/service, and wire semantics in integration tests.

### 10.2. Practical exercise

For your own document resource:

1. Define the content download URI and specify the representation GET provides.
2. Choose a reliable metadata source for file type, length, version, and modification time.
3. Support HEAD under the same document read policy.
4. Observe plain HEAD, HEAD with matching validator, and unauthorized HEAD.
5. Replace content with a different version of the same byte length and verify the validator.
6. Measure bytes transferred, queries executed, and stream opens separately to see where real optimization occurs.

The principle to uphold throughout the contract is: HEAD metadata must describe the corresponding GET representation; clients receive no body from HEAD and must not infer that data was downloaded or that the version is locked for the next call.
