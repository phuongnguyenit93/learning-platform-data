# Status Codes, Response Fields, and Returned Content

When a client sends an HTTP request, the server (or an intermediary such as a reverse proxy, gateway, or CDN) returns an **HTTP response** to report the processing outcome and, when appropriate, deliver data to the client. Reading a response accurately requires combining the **status code**, **header fields**, **response body/content**, and **request context** including the URL, method, headers, and HTTP version. A complete conclusion cannot be drawn solely from a `200` code or a JSON string.

For example, when an application calls `GET /v1/orders/42` with `Accept: application/json`, an HTTP/1.1 response can be represented as follows:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60
ETag: "order-42-v3"

{"id":42,"state":"paid"}
```

In this example, the line `HTTP/1.1 200 OK` begins the **response**, the subsequent lines before the blank line are **response headers**, and the JSON after the blank line is the **body**. The URL and `Accept` belong to the **request**, not the response. This is a human-readable textual representation, not how HTTP/2 or HTTP/3 encodes data on the wire.

## 1. Structure of an HTTP Response

In HTTP/1.1, a response message is typically structured as:

```text
HTTP-version SP status-code SP reason-phrase CRLF
Header-Name: value CRLF
Header-Name: value CRLF
...
CRLF
[response content, if permitted and present]
```

| Component | Role | Key points to remember |
|---|---|---|
| **Status code** | Indicates the outcome according to HTTP semantics, e.g., `200`, `404`, `503` | Must be interpreted alongside the request method and headers |
| **Reason phrase** | Explanatory phrase in an HTTP/1.x status line, e.g., `OK` | Intended for human readers; clients should decide based on the numeric code, not the wording |
| **Response headers** | Contain metadata and directives: content type, caching, redirects, authentication, cookies, etc. | Header names are case-insensitive; some headers can carry multiple values |
| **Blank line** | Terminates the header section in HTTP/1.x syntax | Not part of the body |
| **Content/body** | Returned data when the response has content, such as JSON, HTML, images, or byte streams | Not every status code permits a body |

In **HTTP/2 and HTTP/3**, there is no textual status line on the wire; the status is carried via the `:status` pseudo-header, and headers/content are encapsulated into frames. Developer tools may render this in a readable form such as "HTTP/2 200". **The semantics of status codes and most header fields remain consistent across versions.** Framing, stream management, and connection mechanisms differ, so "received the complete response" should not be equated with "the TCP connection closed."

A single connection may also carry multiple requests/responses over time; certain `1xx` responses are **interim (informational) responses** appearing before the final response. The client must wait for the final response, unless the protocol is switched according to the proper rules.

## 2. Understanding the Five Status Code Classes

An HTTP status code consists of three digits; the first digit classifies the outcome:

| Class | Meaning | How to interpret |
|---|---|---|
| `1xx` — Informational | Interim information | Not yet the final outcome of the request |
| `2xx` — Successful | The request was received/processed successfully according to the specific code's semantics | Does not imply the response always has JSON or a body |
| `3xx` — Redirection | A stored resource should be used or additional action is needed to complete the request | May be a redirect to another URL or cache revalidation |
| `4xx` — Client Error | The request has an issue on the client side or cannot be fulfilled in the current context | Not always caused by invalid request syntax |
| `5xx` — Server Error | The server or an intermediary failed to fulfill the request | Need to evaluate retryability, idempotency, and upstream failures |

### 2.1. Common 1xx and 2xx Codes

| Code | Semantics | Examples and notes |
|---|---|---|
| `100 Continue` | The server allows the client to proceed with sending the intended request content | Usually associated with `Expect: 100-continue`; a final response will follow |
| `101 Switching Protocols` | The server agrees to switch protocols via the appropriate mechanism | Seen in connection upgrade flows, such as WebSocket over HTTP/1.1 |
| `103 Early Hints` | Early header hints before the final response | Can help prepare resources, not a final success result |
| `200 OK` | Request succeeded | With `GET`, typically includes a representation; with other methods, body semantics may differ |
| `201 Created` | The request created one or more resources | Commonly used after `POST`; `Location` may point to the URI of the created resource |
| `202 Accepted` | The request has been accepted for processing | **Does not guarantee that the asynchronous task has finished or will succeed** |
| `204 No Content` | Request succeeded with no response content | Suits `DELETE` or updates that need not return data; do not parse JSON |
| `205 Reset Content` | The server asks the client to reset the corresponding input view | Has no response content |
| `206 Partial Content` | Sends only the portion of the representation requested via a range request | For a single byte range, typically includes `Content-Range`; used for partial downloads |

For example, a resource creation API may return:

```http
HTTP/1.1 201 Created
Location: /v1/orders/43
Content-Type: application/json

{"id":43,"state":"pending"}
```

Conversely, `DELETE /v1/orders/43` may return `204 No Content`; the client understands the operation succeeded even without JSON. If the server chooses `202 Accepted` for a background deletion, the client needs a mechanism to check progress/outcome rather than assuming the deletion is already complete.

### 2.2. Common 3xx Codes

| Code | Meaning | Impact on the next request |
|---|---|---|
| `301 Moved Permanently` | The resource has permanently moved to a new URI | Clients may remember the new URI; with some user agents, `POST` may be changed to `GET` when automatically following |
| `302 Found` | The resource temporarily resides at a different URI | In practice, some clients also change `POST` to `GET`; do not rely on `302` to preserve the method |
| `303 See Other` | Retrieve a different resource, typically the result after processing a `POST` | Usually follows `Location` with `GET` (or `HEAD` when appropriate) |
| `304 Not Modified` | The cached representation is still valid according to request conditions | **Has no body**; use the cached copy and update metadata per caching rules |
| `307 Temporary Redirect` | Temporary redirection | When automatically following, the client **must not change the method** |
| `308 Permanent Redirect` | Permanent redirection | When automatically following, the client **must not change the method** |

Most redirect responses use `Location` to indicate the target URI. For example:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.com/v2/orders/43
```

If the original request was `POST`, a client handling `307` must preserve the method when resending to the target and consider whether the body can be replayed. Cross-origin redirects must be controlled carefully to avoid inadvertently sending credentials or sensitive data. `304` **is not a redirect to another page**; it is a signal to reuse a cached representation.

### 2.3. Common 4xx Codes

| Code | Interpretation | What the client should check |
|---|---|---|
| `400 Bad Request` | The request cannot be processed due to a request-related error | Syntax, parameters, format, data |
| `401 Unauthorized` | The request lacks valid authentication credentials for the resource | Check `WWW-Authenticate`; may need to log in or refresh credentials |
| `403 Forbidden` | The server understood the request but refuses to fulfill it | Access permissions/policy; even authenticated requests can be denied |
| `404 Not Found` | No representation of the target resource was found, or the server does not wish to disclose it | URI, identifier, access scope |
| `405 Method Not Allowed` | The method used is not supported for this resource | The `Allow` header lists supported methods |
| `406 Not Acceptable` | No representation matches the requested content negotiation criteria | `Accept`, `Accept-Language`, or representation variants |
| `408 Request Timeout` | The server did not receive a complete request within the time it was prepared to wait | Network, upload, retry conditions |
| `409 Conflict` | The request conflicts with the current state of the resource | Version, state transition, concurrent updates |
| `412 Precondition Failed` | A request precondition (such as `If-Match`) evaluated to false | ETag/update precondition |
| `413 Content Too Large` | The request content exceeds what the server accepts | Upload limits; may include `Retry-After` |
| `415 Unsupported Media Type` | The server does not support the format of the request content | `Content-Type` or content coding of the **request** |
| `422 Unprocessable Content` | Content type/syntax is understood, but the contained instructions cannot be processed | Business constraints or invalid data |
| `429 Too Many Requests` | The client has sent too many requests in a given time window | Rate limit, `Retry-After` if provided by the server |

**Distinguishing `401` and `403`:** `401` relates to authentication requirements and the response must include a `WWW-Authenticate` challenge; `403` represents refusal to fulfill the request. **Distinguishing `406` and `415`:** `406` is about the **response** format the client wants to receive; `415` is about the **request** format the client sent.

### 2.4. Common 5xx Codes

| Code | Meaning | Diagnostic direction |
|---|---|---|
| `500 Internal Server Error` | Generic server error preventing completion of the request | Logs, exceptions, configuration, dependencies |
| `501 Not Implemented` | The server does not support the functionality required to fulfill the request | Method/feature support |
| `502 Bad Gateway` | The gateway/proxy received an invalid response from upstream | Target server, proxy, load balancer |
| `503 Service Unavailable` | The server is temporarily unable to handle requests, e.g., overload/maintenance | `Retry-After` if present, system health |
| `504 Gateway Timeout` | The gateway/proxy did not receive a timely response from upstream | Cross-tier timeouts, upstream latency |

Do not retry infinitely just because you encounter `5xx`. For `POST` or operations with side effects, replaying may create duplicate orders/payments if the first request was already processed before the response was lost. When retrying is necessary, consider operation **idempotency**, API-supported idempotency keys, retry limits, backoff, and `Retry-After`.

## 3. Response Headers: Reading Data and Processing Directives

Headers are **metadata fields**. They help the client decide how to read the body, how to redirect, whether caching is allowed, and how to handle errors. Headers do not alter the fundamental meaning of the status code.

| Header | Primary function | Example |
|---|---|---|
| `Content-Type` | Media type of the returned content/representation | `application/json`, `text/html; charset=utf-8` |
| `Content-Encoding` | Content coding applied before transmission | `gzip`, `br` |
| `Content-Length` | Number of content bytes as defined by the protocol, when this field is valid | `Content-Length: 1240` |
| `Transfer-Encoding` | Transfer framing mechanism in HTTP/1.1 | `chunked`; not used as framing in HTTP/2/3 |
| `Location` | URI of a newly created resource or redirect target | `/v1/orders/43` |
| `Cache-Control` | Rules for storing, reusing, and revalidating cache | `private, max-age=60`, `no-store` |
| `ETag` | Validator identifying a representation version | `"order-42-v3"` |
| `Last-Modified` | Modification timestamp of the representation, used when validation is needed | `Sun, 29 Nov 2026 09:00:00 GMT` |
| `Vary` | Request headers that affect representation selection for cache differentiation | `Accept-Encoding`, `Accept-Language` |
| `WWW-Authenticate` | Authentication scheme/challenge (especially with `401`) | `Bearer realm="orders"` |
| `Allow` | Methods supported by the resource, especially in `405` | `GET, HEAD, OPTIONS` |
| `Retry-After` | Suggested wait time before retrying | `120` (seconds) or an HTTP-date |
| `Set-Cookie` | Instructs the user agent to store a cookie per applicable rules | `session=...; HttpOnly; Secure` |

Some common points of confusion:

- `Accept: application/json` is a **request header**, expressing what the client prefers. `Content-Type: application/json` in the **response** describes what the server actually returned. A server is not required to return JSON on every error, so the client must inspect `Content-Type` before decoding.
- `Content-Encoding: gzip` means the content is gzip-encoded; the client usually decompresses it before parsing JSON or displaying text. `Content-Type` still describes the data type **after decoding**.
- `Content-Length` is not a character count and is not always present. In HTTP/1.1, a response may use `Transfer-Encoding: chunked`; HTTP/2/3 rely on framing. Do not assume "broken response" just because `Content-Length` is absent.
- Cache fields such as `Cache-Control`, `ETag`, and `Vary` work together with the **request method** and preconditions such as `If-None-Match`. `no-store` differs from `no-cache`: `no-cache` allows storage but requires revalidation before reuse in applicable cases; `no-store` prohibits storage.
- Cookie delivery, CORS, or authentication headers are also governed by browser rules, security, and API policies; seeing a response on the network does not mean browser JavaScript is always permitted to read it.

## 4. Response Body: When It Exists and How to Read It

The body can be a JSON object, HTML, plain text, an image, a binary file, or streamed bytes. The client must choose an interpretation matching `Content-Type` and content coding fields.

| Content-Type | Example content | How to handle |
|---|---|---|
| `application/json` | `{"id":42}` | Parse JSON, validate data structure |
| `application/problem+json` | Problem Details JSON describing an issue | Read structured error details, do not rely on free-form strings |
| `text/plain; charset=utf-8` | `Processing queued` | Decode text using the specified charset |
| `text/html; charset=utf-8` | `<html>...</html>` | Render the page or process HTML string |
| `application/octet-stream` | Binary bytes | Save/stream raw bytes; do not force JSON parsing |
| `image/png` | PNG image data | Decode with an image decoder |

**Not every response has content.** In the following cases, the client must not expect a response body:

- All `1xx` responses, `204 No Content`, `205 Reset Content`, and `304 Not Modified`.
- Responses to a **`HEAD`** request: metadata describes the corresponding `GET` result, but no content is transmitted.
- Successful `2xx` responses to **`CONNECT`** under tunnel semantics: after the headers, the connection becomes a tunnel rather than carrying ordinary HTTP content.

In `HEAD` and `304`, length-related headers may describe the corresponding `GET`/`200` response even though **no body is present in the current response**. Therefore, `Content-Length` alone cannot determine whether to read a body. JSON `null`, JSON `{}`, and a response **with no body** are three distinct cases.

### A Structured Error Body

A server can return errors using Problem Details, a standard JSON format for HTTP error information:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unprocessable Content",
  "status": 422,
  "detail": "quantity must be greater than 0"
}
```

Here, **the `422` code in the HTTP response** determines the outcome class; the `status` field in JSON is merely supplementary information. Avoid putting stack traces, tokens, or sensitive data into error bodies. Clients must also handle empty error bodies, HTML from proxies, or content that does not match the expected format.

## 5. Combining Status, Headers, and Body in Real Scenarios

### Scenario A — Cached GET Receiving 304

First, the client fetches the resource:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "item-7-v2"
Cache-Control: private, max-age=0

{"id":7,"name":"Notebook"}
```

The client stores the representation and the `ETag` validator. When it needs to validate the cached copy, the client sends a conditional request:

```http
GET /v1/items/7 HTTP/1.1
Host: api.example.com
If-None-Match: "item-7-v2"

HTTP/1.1 304 Not Modified
ETag: "item-7-v2"
Cache-Control: private, max-age=60
```

`304` indicates that the stored representation remains valid for reuse under caching rules. The server **does not resend the JSON**; the client uses the stored body and updates the relevant cache metadata. If the ETag has changed, the server typically returns `200 OK` with the new content. This workflow reduces transferred data and avoids unnecessary reloads.

### Scenario B — GET Fetching Only Part of a File

```http
GET /files/archive.bin HTTP/1.1
Host: api.example.com
Range: bytes=0-3

HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-3/100
Content-Length: 4

DATA
```

The response transfers the first four bytes of a 100-byte representation. `Content-Range` describes the delivered slice; `Content-Length: 4` is the byte count of this response's content. The client must not treat `206` as the complete file. If the range cannot be satisfied, the server may return `416 Range Not Satisfiable`.

### Scenario C — Content Negotiation and Format Errors

The client sends `Accept: application/json` to request a JSON representation. When the server can fulfill it, `200` with `Content-Type: application/json` is an appropriate outcome. If the server has no representation matching the negotiation criteria, it may return `406 Not Acceptable`.

If the client sends `POST` with `Content-Type: application/xml` while the endpoint only supports JSON, the server may return `415 Unsupported Media Type`. Conversely, when the client sends syntactically valid JSON but `quantity = -1` violates a business constraint, `422 Unprocessable Content` may be appropriate. These three outcomes address **three distinct classes of problems**.

### Scenario D — Server Requests Retrying Later

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: application/problem+json

{"type":"about:blank","title":"Service Unavailable","status":503}
```

`Retry-After: 120` indicates a suggestion to wait **120 seconds** before retrying. The client still needs to cap retry attempts and evaluate the safety of replaying the operation. `429` can also include `Retry-After` when rate-limited.

## 6. HTTP Errors vs. Connection, Timeout, and Transport Errors

A status of `404`, `408`, `500`, or `504` only exists when the client **actually receives an HTTP response** carrying that code. If DNS resolution, TLS setup, or connection establishment fails, or if the connection drops before a complete response is received, the client may only get a **network exception/transport error**, with **no status code** to inspect at all.

| Client observation | Typical meaning | Handling approach |
|---|---|---|
| Receives `404` with JSON body | The server sent a valid response reporting not found | Check URI, resource, permissions |
| Receives `504` from gateway | The gateway responded after waiting too long for upstream | Investigate upstream and retry strategy |
| Request timeout before receiving a response | The client does not know for sure whether the server processed it | Check timeout, connectivity, idempotency |
| TLS handshake fails | Secure channel setup did not complete | Check certificates, TLS configuration, connectivity |
| Connection drops while downloading body | Status/headers may have arrived, but content is incomplete | Identify missing data; do not treat partial content as complete |

In HTTP/1.1, receiving the full body relies on length-determination rules such as `Content-Length`, chunked encoding, or connection close in appropriate cases. HTTP/2/3 determine stream completion via their own framing. **Receiving status `200` is not enough to guarantee every byte of a file was downloaded successfully** if the stream fails afterward.

## 7. Reading and Inspecting Responses with Tools

Below are illustrative commands targeting a hypothetical API at `api.example.com` (do not assume a live endpoint exists):

```bash
# View both response headers and body.
curl -i -H "Accept: application/json" https://api.example.com/v1/orders/42

# Send HEAD, requesting only response metadata.
curl -I https://api.example.com/v1/orders/42

# View detailed exchange and redirect path.
curl -v -L https://api.example.com/v1/orders/42

# Automatically handle compressed content when supported by the server.
curl --compressed -i https://api.example.com/v1/orders/42
```

With `curl -i`, read the status first, then check `Content-Type`, `Location`, cache headers, and body. `-I` sends **HEAD**, so the response may differ from an actual GET request. `-L` tells curl to follow redirects automatically: omit `-L` if you need to inspect each 3xx step. `-v` displays request/response and connection details; avoid sharing logs containing tokens or cookies.

### Java 11+ Example: Handling Based on Status and Headers

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ReadHttpResponse {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/orders/42"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        String contentType = response.headers()
                .firstValue("Content-Type")
                .orElse("(none)");

        System.out.println("HTTP status: " + status);
        System.out.println("Content-Type: " + contentType);

        if (status == 204 || status == 304) {
            System.out.println("Do not read response content.");
        } else if (status >= 200 && status < 300) {
            System.out.println("Result: " + response.body());
        } else if (status >= 300 && status < 400) {
            System.out.println("Location: " + response.headers()
                    .firstValue("Location").orElse("(none)"));
        } else {
            System.out.println("HTTP error body: " + response.body());
        }
    }
}
```

This is an example for **observing responses**, not a production client. It disables auto-redirect so `3xx` statuses remain visible; interim `1xx` statuses are handled by the HTTP client according to the protocol. In real applications, add timeouts, `IOException`/`InterruptedException` handling, body size limits, `Content-Type` validation before parsing JSON, and appropriate retry/caching policies.

## 8. A Consistent Process for Reading Responses

When debugging client–server communication, follow this order:

1. **Determine whether an HTTP response arrived or only a transport error occurred.** Without a response, there is no status code to interpret.
2. **Cross-check the request.** Note the method, URL, `Accept`, `Content-Type`, and `If-*` preconditions; the same status code can mean different things under different methods.
3. **Read the exact status code.** Distinguish `201` from `202`, `204` from `200`, `304` from redirects, and `401` from `403`.
4. **Inspect control headers.** `Location` for redirects/created resources, `Retry-After` for retries, `ETag`/`Vary`/`Cache-Control` for caching, and `WWW-Authenticate` for authentication.
5. **Determine whether a body exists.** Respect the rules for `HEAD`, `1xx`, `204`, `205`, and `304`; do not attempt to parse an empty body as JSON.
6. **Decode and validate content.** Rely on `Content-Encoding`, `Content-Type`, and data integrity; do not assume error bodies share the same schema as success bodies.
7. **Choose the next action.** Display data, follow redirects under control, reuse cached data, fix the request, prompt for authentication, or retry within limits.

**Core principle:** the status code communicates **the outcome in HTTP semantics**; response headers specify **how to interpret and handle it**; the body carries **the content when present**. Only by reading all three within the request and connection context can a client handle caching, redirects, content negotiation, and transport errors correctly.
