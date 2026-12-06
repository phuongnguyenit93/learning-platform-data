# Meaning of HTTP Status Code Classes: 1xx, 2xx, 3xx, 4xx, and 5xx

When a client sends an HTTP request, the server returns an HTTP response accompanied by a three-digit **status code**. This code indicates the result of processing the request at the **HTTP layer**: whether the server is reporting interim progress, has processed the request successfully, requires the client to take an additional step, encountered an issue with the request, or failed to complete processing on the server side. Understanding the five status code classes is the foundation for accurately interpreting the entire request–response journey, from URLs, methods, headers, and bodies to caching, redirects, and connection failures.

> **Core principle:** The first digit determines the status **class**; the **specific code** tells you the exact meaning and how the client should react. For example, `401` and `403` both belong to `4xx`, yet they are handled differently; `301` and `304` both belong to `3xx`, yet `304` does not tell the client to navigate to a different URL.

## 1. Reading Status Codes in an HTTP Response

In HTTP/1.1, the status code appears on the first line of the response (*status line*):

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":42,"name":"HTTP fundamentals"}
```

- `HTTP/1.1`: the protocol version in the status line.
- `200`: the status code, carrying the standard semantics.
- `OK`: the *reason phrase*, a human-readable string; you should not write program logic that relies on its text.
- The `Content-Type` and `Cache-Control` lines: response headers; everything after the blank line is the response body.

In **HTTP/2 and HTTP/3**, the status is represented by the `:status` pseudo-header (for example, `:status` with value `200`), rather than using a literal `HTTP/1.1 200 OK` status line. The semantics of the `1xx`–`5xx` codes remain essentially consistent across HTTP versions.

| Class | Code Range | General Meaning | Question the Client Needs to Answer |
|---|---|---|---|
| **1xx — Informational** | `100`–`199` | Interim notification during the exchange | Should I continue sending the request or wait for the final response? |
| **2xx — Successful** | `200`–`299` | Request received and processed successfully per the specific code's semantics | Is the result in the body, in headers, or processed with no body? |
| **3xx — Redirection** | `300`–`399` | Further action is needed to complete retrieval, or a valid cached copy may be used | Should I follow `Location` or reuse cached data? |
| **4xx — Client Error** | `400`–`499` | Request cannot be fulfilled due to syntax, authentication, permissions, resource state, or another rule | Should I fix the request, authenticate, wait, or stop retrying? |
| **5xx — Server Error** | `500`–`599` | The server or a server-side component could not complete the request | Is it safe to retry, or do server-side systems need investigation? |

Class names are protocol-level categories, not absolute verdicts about who is "at fault." For instance, `404` can be a valid response when a user requests a nonexistent resource; `503` is often a temporary condition rather than a programming bug.

## 2. Class 1xx — Interim Information

`1xx` communicates something **before the request reaches a final outcome**. In a normal exchange, the client will still receive a final response such as `200`, `4xx`, or `5xx`. Therefore, **do not treat `100` or `103` as meaning the request has succeeded**.

| Code | Common Name | When You See It and What to Understand |
|---|---|---|
| `100 Continue` | Continue | The server allows the client to proceed with sending the request body, typically after an `Expect: 100-continue` header. |
| `101 Switching Protocols` | Switching Protocols | In HTTP/1.1's protocol upgrade mechanism, the server agrees to switch to the negotiated protocol, such as WebSocket. |
| `102 Processing` | Processing | A WebDAV extension code indicating processing is still ongoing; not a final result. |
| `103 Early Hints` | Early Hints | The server sends hints such as preloading resources before the final response arrives, to reduce load times. |

For example, with a large upload request, the client can send the headers first:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 10485760
Expect: 100-continue

```

If the server permits sending the content, it can reply with:

```http
HTTP/1.1 100 Continue

```

The client then sends the 10 MiB of data and receives the **final** response, such as `201 Created` or an appropriate error code. The server can also return a final error code immediately, such as `413 Content Too Large`, instead of sending `100`.

A `103 Early Hints` response may contain `Link: </app.css>; rel=preload; as=style`, followed later by the final `200 OK` response. Not every client or proxy surfaces interim responses separately. `101` is a special case: after a successful protocol upgrade, the connection switches to the rules of the new protocol.

## 3. Class 2xx — Request Succeeded

`2xx` indicates that the server received and executed the request **successfully according to the specific code's meaning**. That does not mean every `2xx` response contains data, or that an asynchronous job has already finished.

| Code | Meaning | Typical Scenario |
|---|---|---|
| `200 OK` | Request succeeded | `GET` retrieves data; `PUT`/`POST` returns processing results. With `HEAD`, the response has no body even though the status is `200`. |
| `201 Created` | One or more new resources were created | `POST /orders` creates an order; may include `Location` pointing to the newly created primary resource. |
| `202 Accepted` | Request accepted for processing, but **completion is not yet guaranteed** | Queuing a report export job; the client tracks progress via a separate endpoint. |
| `204 No Content` | Processing succeeded and **there is no response body** | `DELETE` completes or `PUT` updates without needing to return data. |
| `205 Reset Content` | Succeeded; suggests the client reset the input UI | Submitting a form and clearing the input fields on the client side; the response carries no body. |
| `206 Partial Content` | Returns a partial slice of content per a range request | Downloading or streaming parts of a file using the `Range` request header; the response usually includes `Content-Range`. |

### Example: Creating a Resource (`201`) and Successful Deletion (`204`)

```http
POST /articles HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"title":"HTTP status codes"}
```

```http
HTTP/1.1 201 Created
Location: /articles/42
Content-Type: application/json

{"id":42,"title":"HTTP status codes"}
```

`201` describes the **creation** action, while `Location` points to the address of the new resource in this example. Conversely, if `DELETE /articles/42` is performed and no content needs to be returned, the server can respond with:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Do not insert JSON or plain text messages into the body of a `204`. If the client needs to receive result data, choose an appropriate status (usually `200`) and return a body.

### How Does `202` Differ from `200`?

When a client sends `POST /exports`, the server can return `202 Accepted` along with a job status URL. If the job later fails, the earlier `202` was still accurate: the server **accepted the request for processing**, without promising that exporting the report would succeed. The client should poll or track job status via a subsequent request rather than interpreting `202` as "the file is ready."

## 4. Class 3xx — Redirection and Cache Validation

`3xx` typically indicates that the client needs to perform an additional step to get the desired result. Two branches must be clearly distinguished: **going to another address** and **reusing a cached copy**.

| Code | Meaning | Impact on URL and Method |
|---|---|---|
| `300 Multiple Choices` | Multiple representations/targets are available to choose from | The client or user picks an appropriate option. |
| `301 Moved Permanently` | The resource has permanently moved to a new address | Uses `Location`; with some user agents, `POST` may be changed to `GET` when automatically redirecting. |
| `302 Found` | The resource is temporarily at another address | Uses `Location`; some user agents may also change `POST` to `GET`. |
| `303 See Other` | View the result at another URL | Common after `POST`; the client fetches the target URL using `GET` (or `HEAD` if the original request was `HEAD`). |
| `304 Not Modified` | The cached copy is still reusable after a conditional request | **Not a URL redirect**; a `304` response contains no resource body. |
| `307 Temporary Redirect` | Temporary redirect | The client must preserve the HTTP method and request body when automatically following the redirect. |
| `308 Permanent Redirect` | Permanent redirect | The client must preserve the HTTP method and request body when automatically following the redirect. |

### Example: How `302` and `307` Differ When Sending `POST`

Suppose a client sends `POST /checkout` with JSON and the server returns `Location: /checkout-v2`.

- With `302`, a user agent **may** automatically change `POST` to `GET` for historical compatibility. If the application needs to keep sending `POST` with the body, `302` can break semantics.
- With `307`, a client that automatically follows the redirect **must preserve** `POST` and the body. `308` carries this same guarantee, but indicates a **permanent** redirect.
- With `303`, the server intentionally tells the client to fetch another resource, usually via `GET`. This is the **Post/Redirect/Get** pattern to prevent browsers from resubmitting a form when reloading the result page.

HTTP/1.1 redirect example:

```http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders

```

`Location` may be a relative or absolute URI. Clients must limit the number of redirects they automatically follow to avoid loops; when redirecting to another origin, sending sensitive information such as authentication headers must be re-evaluated. You cannot deduce how to handle a request solely from the leading digit `3`: **`304` is a caching mechanism, not a new URL**.

### Example: Caching with `304 Not Modified`

The first time the client fetches the resource:

```http
HTTP/1.1 200 OK
Content-Type: text/css
ETag: "style-v7"
Cache-Control: max-age=60

body { margin: 0; }
```

When the cached copy needs revalidation, the client can send a conditional request:

```http
GET /app.css HTTP/1.1
Host: static.example.test
If-None-Match: "style-v7"

```

If the representation has not changed, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "style-v7"
Cache-Control: max-age=60

```

The client reuses the **stored `200` body** while updating cache metadata according to the `304` response. If the resource has changed, the server can return `200 OK` with the new body and validator. With `Last-Modified`, the client can also use `If-Modified-Since`; `ETag`/`If-None-Match` is usually the more accurate validation mechanism when both are supported.

Two common points of confusion:

1. If the cached copy is still **fresh** according to the storage policy, the client can use it immediately **without sending a validation request**; in that case, there is no new `304` response.
2. `304` serves conditional `GET` or `HEAD` requests; it has no response body. The `Vary` header (for example, `Vary: Accept-Language`) helps caches distinguish variants of the same URL.

Cacheability **is not determined solely by the status class**. For example, `301`, `308`, and even `404` under certain conditions can be cached; `302`/`307` require an appropriate caching policy to be stored. Always examine `Cache-Control`, `Expires`, validators, and HTTP caching rules as well.

## 5. Class 4xx — Request Cannot Be Fulfilled

`4xx` indicates that the server cannot or will not fulfill the request **as sent**. The name "Client Error" is a classification label and does not always mean the user made a mistake; the server must still choose the right code according to the cause.

| Code | Brief Interpretation | Appropriate Handling |
|---|---|---|
| `400 Bad Request` | Request has invalid syntax, structure, or cannot be parsed validly | Fix the request/headers/body; e.g., malformed JSON. |
| `401 Unauthorized` | Missing or invalid authentication credentials | Re-authenticate; a `401` response includes `WWW-Authenticate` specifying the applicable authentication scheme. |
| `403 Forbidden` | Server understood the request but refuses to authorize it | Check permissions/policies; simply logging in again will not necessarily resolve it. |
| `404 Not Found` | No current representation found for the resource, or the server does not wish to disclose its existence | Verify the URL/ID; do not assume the resource was permanently deleted. |
| `405 Method Not Allowed` | URL may exist, but does not support the method used | Choose an allowed method; the response must include the `Allow` header. |
| `406 Not Acceptable` | No representation satisfies the request's `Accept`/content negotiation constraints | Adjust content negotiation headers or configure representations. |
| `408 Request Timeout` | Server did not receive a complete request within the waiting time | Check network connectivity, consider resending if safe. |
| `409 Conflict` | Request conflicts with the current state of the resource | Re-read the resource state and resolve the conflict before resending. |
| `410 Gone` | Resource is no longer available and the server knows this condition is likely permanent | Stop relying on the old URL; check if a replacement exists. |
| `412 Precondition Failed` | A condition such as `If-Match` was not satisfied | Fetch the latest version and retry under conditional update rules. |
| `413 Content Too Large` | Request content size exceeds capacity/limits | Reduce payload size or use an appropriate upload mechanism. |
| `415 Unsupported Media Type` | Format of the sent content is not supported | Adjust `Content-Type` or encoding of the request. |
| `422 Unprocessable Content` | Syntax and media type are valid, but the content cannot be processed per its instructions | Fix business data, such as field values violating constraints. |
| `429 Too Many Requests` | Client sent too many requests under rate-limiting policy | Slow down request rate; if `Retry-After` is present, respect the requested time/duration. |
| `431 Request Header Fields Too Large` | Headers are too large | Reduce the size of cookies, tokens, or relevant headers. |
| `451 Unavailable For Legal Reasons` | Resource is restricted due to legal reasons | Inspect explanatory details/restriction scope if provided by the server. |

### Distinguishing Easily Confused Code Pairs

**`400` vs. `422`:** `400` is generally reserved for requests that are invalid at the syntax/protocol level; `422` describes cases where the content was understood, but the instructions inside cannot be processed. An API must clearly specify how validation errors are mapped, because real-world APIs may use `400` for many data errors.

**`401` vs. `403`:** `401` relates to *authentication* and the `WWW-Authenticate` challenge mechanism; `403` is a refusal of permission or policy (*authorization/forbidden*). `403` does not require that the client was previously logged in. In some cases, a server intentionally returns `404` instead of `403` to avoid disclosing the resource's existence.

**`404` vs. `410`:** `404` only indicates that no resource is currently found; `410` indicates the server knows the resource is no longer available and that this condition is likely permanent.

**`409` vs. `412`:** Both can occur when two people edit the same record. If the client sends `If-Match: "revision-7"` and the record has moved to a newer version, `412` accurately expresses that the **request precondition failed**. If the application detects a state conflict without relying on HTTP preconditions, `409` is usually appropriate.

**`406` vs. `415`:** `406` concerns the **response format the client wants to receive**, typically via `Accept`; `415` concerns the **request body format the client is sending**, typically via `Content-Type`.

### Example: Business Error with a Structured Body

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/version-conflict",
  "title": "Version conflict",
  "status": 409,
  "detail": "The record has changed. Please reload before saving."
}
```

This is an example using the **Problem Details** structure (`application/problem+json`, per RFC 9457) so clients and developers can understand the error. The body helps explain it, but the **HTTP status code must still be right**: do not return `200 OK` and put `"success": false` inside JSON for every error. Avoid exposing stack traces, tokens, or sensitive information in error responses.

## 6. Class 5xx — Server Failed to Complete the Request

`5xx` indicates that the server (or a gateway/proxy acting on the server's behalf) encountered a problem while processing a request that it could not complete. For the client, it is important to distinguish between **internal errors**, **temporary service unavailability**, and **failures contacting an upstream**.

| Code | Meaning | Example |
|---|---|---|
| `500 Internal Server Error` | Generic internal error when no more specific description fits | Application encounters an unexpected error while processing. |
| `501 Not Implemented` | Server does not support the functionality required to fulfill the request | Server does not recognize or support the requested method. |
| `502 Bad Gateway` | Gateway/proxy received an invalid response from upstream | Reverse proxy connects to the backend but receives an invalid response. |
| `503 Service Unavailable` | Service is temporarily unable to handle the request, typically due to overload or maintenance | Server is busy; may include `Retry-After` to guide retry timing. |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely response from upstream | Proxy timed out waiting for the backend or a dependent service. |
| `505 HTTP Version Not Supported` | Server does not support the HTTP version used in the request | The request's protocol version is unsupported by the server. |

Other `5xx` codes come from extensions, such as `507 Insufficient Storage` and `508 Loop Detected` in WebDAV, or `511 Network Authentication Required` for networks requiring captive-portal authentication. You do not need to memorize all of them right away; first make sure you distinguish the common ones accurately.

### Example: Gateway Timeout and Temporary Service Unavailability

```mermaid
flowchart LR
    A[Client] -->|HTTP request| B[Reverse proxy]
    B -->|Forward request| C[Backend]
    C -.->|Did not reply in time| B
    B -->|504 Gateway Timeout| A
```

In this scenario, the proxy can return `504` even though the client never connected directly to the backend. If the backend returns an **invalid** response, the proxy can use `502`. If the service itself is overloaded or under maintenance, `503` is more appropriate:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Type: application/problem+json

{"title":"Service temporarily unavailable","status":503}
```

`Retry-After: 120` suggests waiting **120 seconds** before retrying; this header can also contain a valid HTTP-date. The header is advisory and is not present on every `503` or `429` response.

## 7. Reading Status Codes Together with Method, Headers, and Body

Looking at the status code alone is sometimes not enough to understand what just happened:

| Scenario | Additional Request/Response Fields to Read | Interpretation |
|---|---|---|
| `GET /articles/42` → `200` | `Content-Type`, body | Server returned a representation of the resource, e.g., JSON. |
| `POST /articles` → `201` | `Location`, body (if any) | A new resource was created; its URL may be in `Location`. |
| `POST /exports` → `202` | Body describing progress or tracking URL | The job was accepted, though it may still fail later. |
| `DELETE /articles/42` → `204` | No body | Operation succeeded with no content returned. |
| `GET /old-url` → `301` | `Location`, `Cache-Control` | Permanent new destination exists; note caching and redirect rules. |
| `GET /app.css` with `If-None-Match` → `304` | `ETag`, stored cache metadata | Reuse cached body; do not look for a body in the `304` response. |
| `GET /files/video.mp4` with `Range` → `206` | `Content-Range`, body | Received a slice of the requested bytes. |
| `GET /private` → `401` | `WWW-Authenticate` | Appropriate authentication mechanism is required. |
| `PUT /profile` → `415` | Request `Content-Type` | Server does not accept the format of the data sent. |
| `POST /jobs` → `429` | `Retry-After` (if present) | Reduce request rate, wait, and retry in a controlled manner. |
| `GET /reports` → `504` | Timeouts and proxy/backend hops | Gateway timed out waiting for upstream; does not mean the client lost connectivity. |

### Distinguishing HTTP Errors from Transport Errors

An HTTP status code only appears when the client **receives a valid HTTP response**. Situations such as DNS errors, TLS handshake failures, TCP connection resets before a response arrives, or canceled HTTP/2 streams can produce **network/protocol errors with no HTTP status code**.

In a browser, JavaScript might fail to read a response due to CORS policy and see an error similar to a network error; do not assume the server definitely returned `500`. Some libraries surface `status = 0` when no HTTP response is available: **`0` is not part of the standard HTTP status code range**.

With the browser's `fetch` API, a `404` or `500` response typically **does not reject the Promise** if an HTTP response was received; inspect `response.status` or `response.ok` (`true` for `200`–`299`). The Promise usually rejects on network errors or issues that prevent a usable response:

```js
try {
  const response = await fetch('/api/articles/42');

  if (response.status === 404) {
    console.log('Article not found');
  } else if (response.status === 401) {
    console.log('Authentication required');
  } else if (!response.ok) {
    console.log('HTTP error:', response.status);
  } else {
    const data = await response.json();
    console.log(data);
  }
} catch (error) {
  console.error('Failed to receive a usable response:', error);
}
```

In addition, when using `HEAD`, there is no response body even when `200` is returned. With `1xx`, `204`, and `304` responses, no resource body should be expected. Therefore, client code should check **method + status + headers** before deciding how to read the body.

### Should You Automatically Retry?

Retrying depends on both the **cause of the error** and the **safety of the method/operation**. `GET` can usually be retried, whereas a `POST` that creates an order could cause duplicates if the previous request already executed and only the response was lost. *Idempotent* methods such as `PUT` and `DELETE` have semantics allowing repeated requests with the same intended effect, though the application still needs to consider side effects and actual retry policies.

- `400`, `401`, `403`, `404`, `409`, `412`, `415`, `422`: usually require **fixing the request, permissions, or data state** before retrying.
- `429`, `503`: may be retried after throttling down; prefer `Retry-After` if present, combined with a retry cap, *exponential backoff*, and *jitter*.
- `408`, `502`, `504`, and some network errors: may be transient, but **do not blindly retry** operations that can produce side effects. If supported by the API, mechanisms such as `Idempotency-Key` help prevent duplicate processing.
- `500`: inspect the root cause and operational safety; there is no rule saying "every `5xx` should be retried indefinitely."

## 8. How to Inspect in Practice

You can use `curl` to inspect status lines and headers (replace the illustrative URLs with your actual endpoints):

```bash
# Show response headers along with the body
curl -i https://api.example.test/articles/42

# Show full HTTP exchange details, which can reveal interim 1xx responses
curl -v https://api.example.test/articles/42

# Automatically follow redirects that include Location
curl -L -i https://api.example.test/old-url

# Send a conditional request using ETag
curl -i -H 'If-None-Match: "style-v7"' https://static.example.test/app.css
```

Note that `curl -I` sends a `HEAD` request, so no body appears; `curl -L` follows redirects automatically and may display multiple response chains. In the browser's **Network** tab, inspect *Status*, *Request Method*, *Request Headers*, *Response Headers*, *Response*, and *Timing* to distinguish redirects, caching, and timeouts. If you encounter a network error with no HTTP status, check DNS, TLS, proxies, or CORS rather than assuming `4xx`/`5xx`.

## 9. Quick Reference by Scenario

| When You See… | Understand First… |
|---|---|
| `100` / `103` | An early notification; you still need to track the final outcome. |
| `200` / `201` / `204` | Success, meaning respectively: returned result / created new resource / no body returned. |
| `202` | Accepted for processing, not guaranteed to be finished. |
| `301` / `302` / `307` / `308` | Check `Location` and the rules for preserving/changing the method. |
| `304` | Reuse the validated cached copy; not an error or a URL redirect. |
| `400` / `401` / `403` / `404` | Check respectively: request validity, authentication, permissions, and resource existence. |
| `409` / `412` / `422` | Check state conflict, HTTP preconditions, or payload content. |
| `429` | Rate limited; reduce request rate and read `Retry-After` if provided. |
| `500` / `502` / `503` / `504` | Distinguish generic server error, invalid upstream response, temporary unavailability, and upstream timeout. |

When designing or debugging APIs, follow the order **HTTP method → specific status code → relevant headers → body → network state**. Reading in this order helps handle every critical aspect of client–server communication correctly: response content, redirection, caching, authentication, rate limiting, and transport errors.

### Standard References

- [RFC 9110 — HTTP Semantics, Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): formal definitions of classes and common codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): caching conditions, freshness evaluation, and revalidation.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): error description format for HTTP APIs.
- [IANA HTTP Status Code Registry](https://www.iana.org/assignments/http-status-codes/http-status-codes.xhtml): list of registered and reserved status codes.
