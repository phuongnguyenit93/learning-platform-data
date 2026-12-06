# Testing Empty Content, HEAD, 204, and 304

In an HTTP request–response exchange, **having no data in the response body** does not always carry the same meaning. A client might receive a genuinely empty representation, a metadata-only response, a successful operation that does not need to return content, or a notification that a cached representation is still usable. If a test only checks `response.body.length == 0`, it can miss errors related to methods, status codes, headers, caching, and message boundaries.

This lesson belongs to the **Communication Testing** chapter within the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module: fully understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; and practicing reading messages, analyzing caching, redirects, content negotiation, and transport errors so that clients and servers communicate with accurate semantics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **0-byte body** from a **response that is forbidden from carrying a body**.
2. Design tests for `HEAD`, `204 No Content`, and `304 Not Modified` in accordance with HTTP semantics.
3. Verify `Content-Length`, `ETag`, `Last-Modified`, `Cache-Control`, `Vary`, and related headers without drawing false conclusions from the absence of a body.
4. Execute GET → HEAD, GET → conditional GET, and 204-returning operation flows using `curl` or Java `HttpClient`.
5. Identify message framing bugs that can misalign response boundaries on reused HTTP/1.1 connections.

## 2. First: "Empty" Has at Least Four Distinct Cases

| Scenario | Example | Response body | What to verify |
| --- | --- | --- | --- |
| Valid empty representation | `GET /reports/empty` → `200 OK`, `Content-Length: 0` | May have a **0-byte** body | Status, expected content, and representation length |
| Metadata-only request | `HEAD /documents/42` → `200 OK` | **No** body due to the HEAD method | Headers accurately describe the representation a corresponding GET would return |
| Successful operation, no content returned | `POST /documents/42/ack` → `204 No Content` | **Must not have** a body | Status 204; no body, trailers, or `Content-Length` |
| Cached representation unchanged | Conditional `GET /documents/42` → `304 Not Modified` | **Must not have** a body | Request condition, validator, cache metadata; reuse stored copy |

The most important distinction:

- `200 OK` with `Content-Length: 0` states that the response *can carry a representation*, and this time that representation is 0 bytes long.
- `HEAD` is a **request method**: regardless of whether the response status is 200, 404, or a redirect, the server does not send response content for a HEAD request.
- `204` and `304` are **status codes** specifying that the response must not contain content. They can still carry meaningful headers.
- `304` does not mean the resource is empty. The body to display or use is typically already in the cache from a prior `200` response.

Therefore, an assertion that only checks body length is insufficient to verify that any of the scenarios above is correct.

## 3. HEAD: Retrieving Metadata Like GET Without Downloading the Representation

### 3.1. Semantics of HEAD

`HEAD` is identical to `GET` with respect to the target resource and most of the processing, except that the server **must not send response content**. It is useful when a client wants to inspect metadata (for example, `Content-Type`, `Content-Length`, `ETag`, `Last-Modified`, `Cache-Control`) before deciding to issue a GET, or wants to check a resource's existence, accessibility, and changes.

With the same URL, the same content negotiation headers, and the same resource state, HEAD usually receives a status with the same meaning as GET. HEAD **is not guaranteed to always return 200**: a nonexistent resource can still return 404; a resource requiring redirection can return 301/302/307/308 with `Location`; cache conditions can lead to 304.

The server **should** send the same headers as the corresponding GET response, though it may omit certain headers that can only be computed when generating the content. Thus, you should not compare the two header sets for strict equality: `Date` may differ, and HEAD is allowed to omit `Content-Length`.

### 3.2. `Content-Length` on HEAD Does Not Measure the HEAD Body

Example with a JSON representation consisting of exactly **20 ASCII bytes**:

~~~http
GET /documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 20
ETag: "doc-v3"
Cache-Control: private, max-age=60
Vary: Accept

{"id":42,"name":"A"}
~~~

The corresponding HEAD request may return:

~~~http
HEAD /documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 20
ETag: "doc-v3"
Cache-Control: private, max-age=60
Vary: Accept

~~~

The empty space after the blank line terminating the headers in the HEAD example is the **end of the response**, not the start of a 20-byte body. `Content-Length: 20` is valid because it indicates the length of the content **that would be sent if the corresponding request were GET**. If the server sends `Content-Length` in HEAD, the value must match the number of content bytes of the corresponding GET response; if it is not known accurately, that header should be omitted.

When testing HEAD:

1. Send GET to a stable fixture, recording status, media type, ETag, and the actual number of representation bytes.
2. Send HEAD with the **same URL and representation-selecting headers** (such as `Accept`, `Accept-Language`, `Accept-Encoding` if used).
3. Verify that the status and metadata specified by the API contract are consistent; the HEAD body is 0 bytes.
4. If HEAD includes `Content-Length`, compare it against the content length **of the corresponding GET**, not against the HEAD body length.
5. Repeat for 404, redirects, and cache conditions if the endpoint supports them.

Note: If GET returns compressed content or varies by `Accept`, `Accept-Encoding`, language, authentication, or `Vary`, you must compare **the same variant**. Do not use the uncompressed JSON length to check the `Content-Length` of a compressed variant.

## 4. 204 No Content: Operation Succeeded, No Content Returned

`204 No Content` belongs to the 2xx class: the server has successfully fulfilled the request and **does not need to send any additional response content**. Practical examples include updating a status, marking something as read, or DELETE when the API chooses not to return a representation.

~~~http
POST /documents/42/ack HTTP/1.1
Host: api.example.test
Content-Length: 0

HTTP/1.1 204 No Content
ETag: "doc-v4"
Cache-Control: no-store

~~~

This is a valid 204 response according to body rules: the blank line terminates the message. `ETag` can inform the client of the new version after the operation. Do not assume that *every* DELETE/POST endpoint must return 204: an API can specify 200, 201, or another status.

For a **204 response**:

- There is no response content and no trailers; the message ends immediately after the header section.
- **`Content-Length` must not be sent, including `Content-Length: 0`.**
- In HTTP/1.1, `Transfer-Encoding` must not be sent for a 204 response.
- Do not return JSON `{}`, `null`, an empty string serialized as a literal, an HTML success message, or newline bytes as a body.
- Meaningful headers such as `ETag` or `Cache-Control` may still appear; merely seeing a header does not mean there is a body.

If the application wants to return a JSON result object, the appropriate status is usually `200 OK` (or another status per the contract), along with a body and appropriate `Content-Type`. Avoid implementing "204 + body" hoping the client will silently ignore it: some clients may swallow non-compliant data, masking server-side bugs.

## 5. 304 Not Modified: Response to a Cache Condition

### 5.1. Cache Validation Flow with ETag

Suppose a client has already issued a GET and stored the body along with `ETag: "doc-v3"`. When it needs to revalidate the version, it sends an `If-None-Match` condition:

~~~http
GET /documents/42 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "doc-v3"

HTTP/1.1 304 Not Modified
ETag: "doc-v3"
Cache-Control: private, max-age=60
Vary: Accept
Content-Length: 20

~~~

`304` means: a **conditional GET or HEAD request** would have been fulfilled with `200 OK` were it not for the cache validation condition showing that the representation has not changed. The server does not resend the body; the client/cache continues using the old representation and updates appropriate cache metadata from the 304 response.

In the example above, `Content-Length: 20` on a **304 for a conditional GET** is valid **only because** the corresponding 200 body would be 20 bytes long. It does **not** indicate that the 304 response has a 20-byte body. The server may omit `Content-Length` on 304. Conversely, sending `Content-Length: 0` when the corresponding 200 representation is 20 bytes long is wrong.

If the content has changed (for example, the current ETag is `"doc-v4"`), a request with `If-None-Match: "doc-v3"` must normally receive `200 OK` with the new representation and new validator, instead of 304.

### 5.2. `If-Modified-Since` and Precedence Order

When a resource has `Last-Modified`, the client can send:

~~~http
GET /documents/42 HTTP/1.1
Host: api.example.test
If-Modified-Since: Sun, 29 Nov 2026 10:00:00 GMT
~~~

If the representation has not been modified since that timestamp and the condition applies, the server may return 304. Modification timestamps typically have one-second resolution; `ETag` is usually a better choice for exact version identification.

If a request contains **both** `If-None-Match` and `If-Modified-Since`, `If-None-Match` takes precedence; do not evaluate them as two independent conditions that must both be satisfied. For state-changing methods (other than GET/HEAD), an unmet `If-None-Match` can lead to `412 Precondition Failed`, **not** 304 by default.

### 5.3. Conditions for a Meaningful 304 Test

Prepare at least one stored GET 200 copy, along with its validator and content variant. Then verify:

- **Unchanged:** conditional GET with current ETag → 304, no body, consistent ETag/cache metadata.
- **Changed:** update the fixture to a new version, send the old validator → 200 and new version body.
- **Different variant:** change `Accept` or `Accept-Language` according to `Vary` → the cache must not mistakenly serve a body belonging to a different variant; the validator must be interpreted within the scope of the appropriate representation.
- **No cached copy:** 304 itself does not supply a body to construct the resource; a stored copy is needed, or an unconditional GET must be retried.
- **No condition sent:** a regular GET must not use 304 to stand in for "success with no data".

Metadata on 304 can serve to update the cache, such as `Cache-Control`, `Date`, `ETag`, `Expires`, `Vary`, and `Content-Location`. If one of these headers would have been sent in the corresponding 200, HTTP rules also require the server to maintain the appropriate headers on 304. You do not need to and should not test 304 as a "200 with an empty body".

## 6. Headers and Message Boundaries: Common Pitfalls

| Response | `Content-Length` | Body / content | Key test checks |
| --- | --- | --- | --- |
| GET → `200`, 0-byte representation | May be `0` | Allowed to have a 0-byte representation | Status is right; actual bytes received equal 0 |
| HEAD → `200` | **May be present**, equal to the corresponding GET content length if sent | **None** | Do not keep reading a body just because the header states a positive length |
| Any method → `204` | **Forbidden**, including `0` | **Forbidden**, including trailers | End the response immediately after headers |
| Conditional GET → `304` | **May be present** if equal to the content length of the corresponding `200` | **Forbidden**, including trailers | Validator is right; do not read a body; maintain cache properly |

The 204 rule still applies if the request is HEAD: do **not** add a forbidden header on status 204 just because HEAD allows `Content-Length` describing GET.

In **HTTP/1.1**, a response to HEAD or with status 204/304 ends immediately after the blank line terminating the headers, *regardless* of whether a length header is permitted on HEAD/304. If a server accidentally writes extra body bytes, the client may interpret them as the first bytes of the next response on the same keep-alive connection, leading to status line parsing errors, response mix-ups, hanging connections, or closed connections. `Transfer-Encoding` is forbidden on 204 responses; you should not infer that merely seeing `Transfer-Encoding` on HEAD/304 means the response has a body to read.

In **HTTP/2 and HTTP/3**, framing uses frames/streams instead of HTTP/1.1 blank lines; the **no response content** semantics of HEAD, 204, and 304 remain intact. HTTP/1.1-style `Transfer-Encoding` is not the framing mechanism in HTTP/2/3. Tests should evaluate response semantics and proper stream termination rather than applying a raw HTTP/1.1 parser to HTTP/2/3 traffic.

A useful check is to immediately send a valid GET after HEAD/204/304 on a reused HTTP/1.1 connection and confirm that the subsequent GET response can still be read completely with the right status and body. This can catch stray bytes on the wire that an HTTP library's body assertion might silently discard and miss.

## 7. Designing the Test Suite

Suppose a test API has:

- `GET /documents/42`: stable document, JSON body with content and an `ETag` validator.
- `HEAD /documents/42`: same document; supports HEAD.
- `POST /documents/42/ack`: acknowledgment operation, contract specifies `204` on success.
- `GET /documents/empty`: document with a valid empty representation and contract returning `200`.

The endpoints above are illustrative fixtures only; when testing a real project, base tests on the project's API contract.

| ID | Request / condition | Expected result | Target bug |
| --- | --- | --- | --- |
| T01 | GET document with content | 200, valid body, consistent validator | Wrong baseline data rendering HEAD/304 comparisons meaningless |
| T02 | GET document with empty representation | 200, 0-byte body; `Content-Length: 0` if present | Confusing empty 200 with 204 |
| T03 | HEAD document with content | 200, 0-byte body; metadata matches GET | Returning JSON body for HEAD |
| T04 | HEAD with `Content-Length` | Equals the corresponding GET representation length | Setting `Content-Length: 0` based on the HEAD body |
| T05 | HEAD to missing URL / redirect | 404 or 3xx per fixture; body still empty, valid `Location` if redirected | Forcing HEAD to always return 200 or an error body |
| T06 | Successful POST ack | 204, no body, no trailers, no `Content-Length` | Returning `{}` / `null` or `Content-Length: 0` |
| T07 | Successful POST ack with ETag | 204 can still have a valid ETag | Confusing "no body" with "no headers" |
| T08 | GET with current `If-None-Match` | 304, 0-byte body, appropriate cache metadata | Unnecessarily returning 200 or returning 304 with a body |
| T09 | GET with stale `If-None-Match` | 200, new version body and ETag | Returning 304 even though content changed |
| T10 | GET with valid `If-Modified-Since` | 304 when unchanged; 200 when changed | Incorrect timestamp comparison |
| T11 | GET with both validators | `If-None-Match` takes precedence | Wrong condition evaluation order |
| T12 | Conditional HEAD | May return 304 if cache logic matches; body still empty | Ignoring conditions just because the method is HEAD |
| T13 | GET different variant per `Vary` | Do not mistakenly reuse cache/ETag from another variant | Returning wrong language/media type data |
| T14 | HEAD/204/304 followed by GET on same HTTP/1.1 connection | Next GET still parses properly | Extra body bytes misaligning message boundaries |

You should test at **two layers**: the client/API layer to verify exposed status, headers, and body; and the actual HTTP protocol layer (server integration or raw traffic capture) to catch framing errors, forbidden headers, and stray bytes. A client library might automatically discard non-compliant content in 204/304, so `body.length == 0` on the client side is a necessary but insufficient condition for server quality.

## 8. Quick Practice with curl

Assume the fixture server is running at `http://localhost:8080`. The commands below use POSIX shell syntax; if using PowerShell, adjust the `BASE` variable declaration and `/dev/null` destination to match your environment.

~~~bash
BASE=http://localhost:8080

# 1. Standard GET: inspect headers, count response body bytes.
curl -sS -D - -o /dev/null \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42"

# 2. Proper HEAD: -I/--head (do not use -X HEAD to simulate).
curl -sS -I \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42"

# 3. Conditional GET: ETag must be taken from an earlier actual GET.
curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "doc-v3"' \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42"

# 4. Call endpoint whose contract specifies 204.
curl -sS -D - -o /dev/null \
  -X POST \
  -w '\nstatus=%{http_code} bytes=%{size_download}\n' \
  "$BASE/documents/42/ack"

# 5. Inspect header exchange over HTTP/1.1 to study framing.
curl --http1.1 -v -I "$BASE/documents/42"
~~~

Read the output in order:

1. Does the status line match the scenario (200, 204, or 304)?
2. Does `bytes=%{size_download}` equal 0 for HEAD/204/304? This byte count reflects the data the client received as body, which **does not yet prove** the server did not write extra bytes on the wire.
3. Does HEAD have metadata matching GET? If `Content-Length` is present, its value must be the GET representation size, which may be greater than 0.
4. Does 204 violate rules by sending `Content-Length` or `Transfer-Encoding`?
5. Does 304 include the validator and appropriate cache headers? If `Content-Length` is present, does it equal the number of bytes that would be sent by a 200 GET of the same variant?

Note: `curl -X HEAD` only changes the method string of the request; it does not enable full HEAD handling mode like `-I` and can cause confusing behavior if the server sends a positive `Content-Length`. To test HEAD, use `-I`/`--head`.

## 9. Java Integration Test Example with HttpClient and JUnit 5

The snippet below tests an HTTP fixture having the exact three endpoints described in Section 7. Run on JDK 17+ with JUnit Jupiter 5. Use `BodyHandlers.ofByteArray()` to prevent string comparisons from distorting byte sizes. Requests use the same client, same URI, and same variant.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BodylessHttpResponseTest {
    private final HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .build();
    private final URI document = URI.create("http://localhost:8080/documents/42");

    private HttpResponse<byte[]> send(HttpRequest request) throws Exception {
        return client.send(request, HttpResponse.BodyHandlers.ofByteArray());
    }

    @Test
    void headReportsMetadataButHasNoBody() throws Exception {
        var get = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json").GET().build());
        assertEquals(200, get.statusCode());
        assertTrue(get.body().length > 0);

        var head = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json")
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build());
        assertEquals(200, head.statusCode());
        assertEquals(0, head.body().length);
        assertEquals(get.headers().firstValue("Content-Type"),
                head.headers().firstValue("Content-Type"));
        head.headers().firstValue("Content-Length").ifPresent(length ->
                assertEquals(get.body().length, Long.parseLong(length)));
    }

    @Test
    void conditionalGetReturns304ForUnchangedRepresentation() throws Exception {
        var first = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json").GET().build());
        assertEquals(200, first.statusCode());
        String etag = first.headers().firstValue("ETag").orElseThrow();

        var again = send(HttpRequest.newBuilder(document)
                .header("Accept", "application/json")
                .header("If-None-Match", etag)
                .GET().build());
        assertEquals(304, again.statusCode());
        assertEquals(0, again.body().length);
        again.headers().firstValue("Content-Length").ifPresent(length ->
                assertEquals(first.body().length, Long.parseLong(length)));
    }

    @Test
    void noContentHasNeitherBodyNorContentLength() throws Exception {
        URI ack = URI.create("http://localhost:8080/documents/42/ack");
        var response = send(HttpRequest.newBuilder(ack)
                .POST(HttpRequest.BodyPublishers.noBody()).build());

        assertEquals(204, response.statusCode());
        assertEquals(0, response.body().length);
        assertTrue(response.headers().firstValue("Content-Length").isEmpty());
    }
}
~~~

These assertions verify **behavior observed from the Java client**. To test full server compliance, add protocol-layer tests for cases where 204/304/HEAD has stray bytes, trailers, or invalid framing; a client often strips or hides disallowed bytes before returning `HttpResponse`.

For dynamic fixtures, pin the data version for the duration of the test or isolate data per test. If another process modifies the document between GET and HEAD/conditional GET, checks comparing ETag, length, and 304 may fail because the input state changed, not because the HTTP implementation is wrong.

## 10. Common Mistakes and How to Diagnose Them

| Symptom | Common cause | How to fix / verify |
| --- | --- | --- |
| HEAD has an empty body but `Content-Length: 20` and the test fails | Test confuses `Content-Length` with the actual HEAD body received | Compare the 20 bytes with a GET of the same variant; the HEAD body must still be 0 bytes |
| 204 has `Content-Length: 0` | Framework/middleware automatically adds a length header | Remove `Content-Length` from 204 responses, even with value 0 |
| 204 returns string `null` or `{}` | Serializer still writes a body after status is set to 204 | Do not serialize content for 204; if JSON must be returned, use an appropriate status |
| Conditional GET returns 304 but the UI is blank | Client uses the 304 body instead of the cached copy | Reuse the cached representation and apply metadata updates from 304 |
| 304 includes `Content-Length: 0` while GET 200 has data | Server sets length based on the 304 body rather than the corresponding 200 representation | Omit `Content-Length` or set it to the exact length of the corresponding GET |
| Changing `Accept-Language` still returns the old body | Cache ignores `Vary` / variants | Check cache keys, `Vary` header, and per-representation validators |
| First HEAD/204/304 is fine, next request on keep-alive fails | Extra body bytes or incorrect HTTP/1.1 framing | Inspect raw traffic and parser; confirm boundary after blank line |
| Only regular GET sent, yet server returns 304 | Broken condition/cache logic, or a proxy sent an unexpected conditional request | Inspect all request headers and traces from proxy/cache |
| GET returns 200 empty body, yet test demands 204 | Using status as a length indicator rather than operation semantics | Keep 200 if the contract permits an empty representation; use 204 when no content is sent after an operation |

Do not check for stray bytes solely by forcing a JSON library to deserialize: HEAD/204/304 do not have a valid body to deserialize in the first place. A parsing error when trying to parse 304 does not prove the server is wrong; the client itself may be mishandling the response.

## 11. Pre-Acceptance Checklist for an Implementation

- [ ] Each endpoint has a clear contract: GET 200 (even empty), HEAD, 204 after an operation, or 304 to revalidate cache.
- [ ] HEAD sends no content, even when GET would return a body or the status is an error/redirect; headers and `Content-Length` (if present) accurately describe the corresponding GET.
- [ ] 204 sends no content, trailers, `Content-Length`, or HTTP/1.1 `Transfer-Encoding`.
- [ ] 304 appears only on appropriate conditional GET/HEAD; sends no content/trailers; `Content-Length` (if present in conditional GET) equals the content size of the corresponding GET 200.
- [ ] `ETag`, `Last-Modified`, `If-None-Match`, `If-Modified-Since`, `Cache-Control`, and `Vary` are tested with both unchanged and updated resources.
- [ ] GET/HEAD/304 tests compare the same URL, same authentication conditions, and same content variant.
- [ ] HTTP/1.1 connections continue receiving subsequent request–response exchanges without framing misalignment after HEAD/204/304.
- [ ] Both HTTP client-layer tests and protocol-layer checks exist for forbidden headers or stray bytes if the system directly manages an HTTP server/proxy.

## 12. Self-Check Questions

1. HEAD returns `Content-Length: 4096` with a 0-byte body. Is this an error? **No**, if the corresponding GET would send 4096 bytes and HEAD sends no body.
2. Is a `204` response with `Content-Length: 0` valid? **No**. This header is forbidden on 204.
3. Is a `304` response with `Content-Length: 4096` and no body valid? **Possibly**, if it is a response to a conditional GET whose corresponding GET 200 would send exactly 4096 bytes.
4. When receiving 304, should the client overwrite its cache with the empty body just received? **No**. The client uses the cached copy if still appropriate and updates necessary metadata.
5. GET returns 200 with an empty body and HEAD returns 200 with an empty body. How do you know they differ? **Look at the method, status, headers, and semantics**: GET has a 0-byte representation; HEAD is forbidden from sending response content regardless of how long the GET representation is.

**Standards references:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (HEAD, `Content-Length`, 204, 304); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) (caching and revalidation); [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html) (message framing and body boundaries).
