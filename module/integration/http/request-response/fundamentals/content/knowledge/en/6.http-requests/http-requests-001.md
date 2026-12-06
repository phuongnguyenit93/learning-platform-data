# Methods, Request Targets, and Control Information

In the **HTTP request–response** journey, a request must answer three questions: **what the client wants to do**, **which resource it wants to act on**, and **under what conditions the server should process the request**. The three corresponding groups of information are the **method**, the **request target**, and **request control information**. Understanding them properly enables clients and servers to communicate according to HTTP semantics, even when requests pass through proxies, caches, or use HTTP/2 or HTTP/3.

This is the foundation of the **HTTP Requests** topic in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module: reading messages, analyzing URLs, methods, status codes, headers, bodies, caches, redirects, and transport errors. This lesson focuses on how to **describe and interpret a request**; deeper techniques for individual methods, caching, or content negotiation can be studied subsequently.

## 1. Viewing a request as a communication contract

Suppose a client wants to update the quantity of an item in a shopping cart. An illustrative message over HTTP/1.1:

```http
PATCH /api/v1/carts/123/items/sku-17 HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "item-v7"
Content-Length: 14

{"quantity":2}
```

| Component | Value in example | Meaning |
|---|---|---|
| Method | `PATCH` | Requests a partial modification of the resource state |
| Request target | `/api/v1/carts/123/items/sku-17` | Identifies the target resource on the server |
| Message version | `HTTP/1.1` | Indicates how the request is represented over an HTTP/1.1 connection |
| `Host` | `api.example.test` | Identifies the target host/virtual host |
| `Accept` | `application/json` | The client wants to receive a response with a JSON representation |
| `Content-Type` | `application/merge-patch+json` | The submitted body is a JSON Merge Patch document |
| `If-Match` | `"item-v7"` | Apply the change only if the current version of the resource matches this ETag |
| `Content-Length` | `14` | The body contains exactly 14 bytes in this example |
| Body | `{"quantity":2}` | Data used to perform the requested operation |

A quick way to read this: **“Please PATCH this resource, according to this body format, on condition that the ETag is still `item-v7`; I want a JSON response.”** The server checks syntax, routing, access permissions, update preconditions, and processes the body before deciding whether to return `200`, `204`, `412`, `415`, or another appropriate code. Status codes belong to the **response**, not the request.

> The lines shown here are human-readable representations. Over HTTP/1.1, the start-line and headers are separated by CRLF (`\r\n`), and a blank line ends the header section; body length is measured in **bytes**, not displayed character count. The domain `example.test` is an example, not a live API.

## 2. Method: what operation is the client requesting?

The method is the token at the beginning of the HTTP/1.1 request-line, such as `GET` or `POST`. It describes the **intended semantics** of the operation, not merely a function name chosen by a developer. Clients and servers must agree on how methods are used so that caches, proxies, browsers, test suites, and retry mechanisms can behave properly.

| Method | Typical purpose | Safe? | Idempotent? | Example |
|---|---|---|---|---|
| `GET` | Retrieve the current representation of a resource | Yes | Yes | `GET /products/42` |
| `HEAD` | Retrieve metadata like `GET`, but the response has no body | Yes | Yes | `HEAD /manual.pdf` |
| `POST` | Submit data for the target resource to process according to its own rules | Not by default | Not by default | `POST /orders` |
| `PUT` | Create/replace the target resource state with the submitted representation | No | Yes | `PUT /profiles/42` |
| `PATCH` | Apply partial changes to the target resource | No | Not by default | `PATCH /profiles/42` |
| `DELETE` | Request deletion of the target resource's association/state | No | Yes | `DELETE /cart/items/42` |
| `OPTIONS` | Query the server about communication options for the target | Yes | Yes | `OPTIONS /orders` |
| `TRACE` | Perform diagnostics via HTTP loop-back mechanism | Yes | Yes | `TRACE /` |
| `CONNECT` | Request an intermediary to establish a tunnel to a target address | No | No | `CONNECT example.test:443` |

**Safe** means the client does not *request* a state change as the primary purpose. The server may still write logs, collect statistics, or measure traffic when handling `GET`; that does not turn `GET` into a data-modifying method. **Idempotent** means executing the exact same request multiple times has the **same intended effect on server state** as executing it once. It does not require the responses to have identical statuses or bodies: the first `DELETE` may return `204` and a subsequent one `404`, while the final state remains “the resource no longer exists.”

Three easily confused distinctions:

- Sending `POST /orders` twice with the same body **can create two orders**. If an API supports `Idempotency-Key`, that is an additional contract at the application layer; `POST` itself does not inherently become idempotent.
- `PUT /profiles/42` means replacing the resource state according to the server's contract; `PATCH /profiles/42` describes a partial modification. A specific `PATCH` request *can* be designed to be idempotent, but not every `PATCH` should be assumed to be so.
- `GET /orders/42` should be used for reading. Using `GET /orders/42/cancel` to cancel an order violates expectations for a safe method, allowing crawlers, prefetchers, or caches to trigger unintended operations.

Method names are **case-sensitive** in HTTP: `GET` is the standard method; `get` or `Get` are different tokens and cannot be assumed equivalent. If the server understands the method but the target resource does not allow it, the response is typically **`405 Method Not Allowed`** accompanied by `Allow` indicating the supported methods. If the server does not recognize or support the method's functionality, **`501 Not Implemented`** may be more appropriate. Permission to perform the operation is a separate check: a valid method does not mean the client is authorized.

## 3. Request target: where is the request directed?

Users usually start with a full URL, for example:

```text
https://api.example.test:443/products/42?currency=VND#reviews
|https| |api.example.test:443| |/products/42| |currency=VND| |reviews|
 scheme       authority          path        query       fragment
```

The `scheme` indicates the access protocol (`http`/`https`); `authority` contains the host and possibly a port; `path` locates the route path; `query` carries parameters; `fragment` is a client-side navigation anchor. **The fragment (`#reviews`) is not sent in the HTTP request target**. For a direct request over HTTP/1.1, the client typically sends:

```http
GET /products/42?currency=VND HTTP/1.1
Host: api.example.test

```

The request target is not necessarily the entire URL. HTTP/1.1 has four important forms of **request-target**:

| Form | Example request-line | When used |
|---|---|---|
| **Origin-form** | `GET /products/42?currency=VND HTTP/1.1` | Typical request sent to an origin server or via a reverse proxy |
| **Absolute-form** | `GET http://shop.example.test/products HTTP/1.1` | Request sent to an HTTP forward proxy in the traditional way |
| **Authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Requests a proxy to create a tunnel to `host:port` |
| **Asterisk-form** | `OPTIONS * HTTP/1.1` | Queries options for the server in general, rather than a specific resource path |

In **origin-form**, the request target begins with `/`; when a URL has no path, the client uses `/` as the path when sending the request. The query begins after `?` and is part of the request target; the server may use it for filtering, searching, or pagination, though the semantics of each parameter are defined by the application. `%2F`, `%20`, and other percent-encoded sequences must be handled carefully: do not arbitrarily decode, concatenate, or normalize paths in a way that alters the target resource. The `+` sign only means a space in certain form/query encoding conventions, **not as a general rule for all URI components**.

In **absolute-form**, the proxy receives the full URI so it knows which origin to forward to. With **authority-form**, `CONNECT` uses host and port rather than a path as in a typical resource-reading request. With **asterisk-form**, `OPTIONS *` targets the server as a whole, whereas `OPTIONS /orders` queries the `/orders` resource.

### Role of `Host` and `:authority`

In HTTP/1.1, the `Host` header is mandatory for standard requests; it helps the server select the right website when multiple virtual hosts share an IP and port. `Host` in the example does not need `:443` when that is the default HTTPS port, but must include the port if a non-default port is part of the authority. Servers must handle invalid `Host` headers or conflicts with the request target carefully, especially behind proxies.

HTTP/2 and HTTP/3 **preserve the semantics of method, target, and headers**, but do not send a `GET /... HTTP/1.1` request-line as a text string. Control information is represented through **pseudo-header fields** in the header block, for example:

```http
:method: GET
:scheme: https
:authority: api.example.test
:path: /products/42?currency=VND
accept: application/json
```

This is a **logical illustration** of a header block, not raw text data on the wire: HTTP/2 uses HPACK header compression and HTTP/3 uses QPACK. Pseudo-headers must appear before regular headers. `:path` contains both path and query, without the fragment. Standard `CONNECT` is a special case regarding pseudo-headers; one should not assume every HTTP/2 request has all four fields above. Regular header names must be lowercase in HTTP/2/3.

### Request target is not identical to application routing

The client sends `GET /products/42?currency=VND`, yet the server still needs to determine the virtual host, route, resource, access permissions, and how to construct the representation. The same path can behave differently by method: `GET /products/42` reads the product, while `DELETE /products/42` requests deletion. A reverse proxy might map an external URL to a different internal path; that is **system implementation behavior** and does not alter the concepts of method and request target in the client's message.

## 4. Control information: conditions the server must consider

In HTTP, not all headers “control” things in the same way: some headers handle routing, describe the body, negotiate representations, enforce conditional access, authenticate, or manage connections. What matters is understanding **what the header asks the server to do** rather than merely memorizing header names.

| Category | Typical request headers | Question the header resolves |
|---|---|---|
| Target server / origin context | `Host`, `Origin` | Which host is the request for? Which origin initiated the request? |
| Response negotiation | `Accept`, `Accept-Language`, `Accept-Encoding` | Which content type, language, and representation encoding does the client accept? |
| Request body description | `Content-Type`, `Content-Encoding`, `Content-Length` | What data type is the body, how is it encoded, and how many bytes is it? |
| Conditional requests | `If-Match`, `If-None-Match`, `If-Modified-Since`, `If-Unmodified-Since` | Process only if the resource version/state satisfies which condition? |
| Partial resource retrieval | `Range`, `If-Range` | Which byte range of the representation does the client want? |
| Caching | `Cache-Control` | Must caches revalidate, or are there storage/usage restrictions? |
| Identity / permissions | `Authorization`, `Cookie` | What authentication credentials or session state is the client presenting? |
| Server interaction | `Expect`, `Prefer` | Does the client want to wait for a signal before sending the body, or suggest processing preferences? |

### 4.1. `Accept` is different from `Content-Type`

This confusion frequently causes `406` and `415`:

```http
POST /reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/pdf
Content-Length: 16

{"reportId":123}
```

- **`Content-Type: application/json`** describes the body the client **is sending**.
- **`Accept: application/pdf`** asks the server to consider returning a **PDF** representation.
- If the server does not support a JSON body for that operation, `415 Unsupported Media Type` may be appropriate. If the server cannot produce an acceptable representation matching `Accept`, `406 Not Acceptable` may be appropriate (the server may also choose a response according to its own policy).

`Accept-Encoding: gzip, br` refers to the **content coding** of the received representation, unlike `Transfer-Encoding` which is used for HTTP/1.1 message framing/transfer. `Accept-Language: vi` is a language preference; it does not force the server to return Vietnamese if no translation exists.

### 4.2. Conditional headers enable cache reads and safe updates

Suppose a client has stored a resource with ETag `"product-42-v3"` and wants to ask whether the data has changed:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v3"

```

If the current representation still matches the known ETag, the server may respond:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v3"
Cache-Control: max-age=60

```

`304` has no response body; the client reuses the previously cached representation according to caching rules. If the resource has changed, the server typically returns `200 OK` with the new representation. This is the **conditional GET** mechanism, distinct from data-modification operations.

Conversely, when a client **updates** a resource, `If-Match: "item-v7"` requires the condition on the current version to hold. If someone else modified the resource and changed the ETag to `"item-v8"`, the server can return **`412 Precondition Failed`** to avoid overwriting changes. `If-Match` uses strong ETag comparison; `If-None-Match` uses weak comparison per HTTP semantics. For methods other than `GET`/`HEAD`, an unsatisfied `If-None-Match` typically results in `412` rather than `304`. Time-based headers like `If-Modified-Since` depend on timestamp granularity, so ETags are usually the better choice for version control.

**`Range: bytes=0-1023`** requests the first 1,024 bytes of a representation. If the server supports and can satisfy it, the response may be `206 Partial Content` with `Content-Range`; if it does not process ranges, the server may return `200 OK` with the full representation. If the range cannot be satisfied, `416 Range Not Satisfiable` may occur. `If-Range` allows retrieving a partial range only if the resource version still matches, otherwise retrieving the whole representation.

### 4.3. Caching, access control, and transport control

- **`Cache-Control: no-cache`** in a request asks caches to successfully revalidate before using a stored response; the name does not strictly mean “forbid caching.” **`no-store`** directs caches not to store the request or response according to caching rules. Caching behavior also depends on the response, request type, and intermediaries.
- **`Authorization: Bearer ...`** sends authentication credentials according to the mechanism supported by the application; cookies can hold user sessions. The server must still independently check permissions on *each resource and operation*. **`Origin`** relates to browser security context / CORS, not proof of identity or access rights.
- **`Expect: 100-continue`** in HTTP/1.1 lets the client wait for an interim `100 Continue` response before sending a large body (or receive an early error response). Clients/servers must follow specific timeouts and handling rules; this does not guarantee the server will accept the body.
- **`Content-Length`** is the number of **octets/bytes** in the body. HTTP/1.1 also has `Transfer-Encoding: chunked` to frame a body whose length is not known upfront; `Content-Length` must not be sent alongside `Transfer-Encoding` in the same message. HTTP/2/3 use protocol framing and do not use `Transfer-Encoding: chunked`.
- **`Connection`** in HTTP/1.1 expresses options for the current connection and is a **hop-by-hop** header. Connection-specific headers like `Connection` are not used in the same way in HTTP/2/3. Meanwhile, `Content-Encoding: gzip` describes **representation content coding**, not connection encryption or TLS.

Only add a header when you understand its effect. For example, sending `Content-Type: application/json` when the actual body is an arbitrary plain string, or sending a `Content-Length` that does not match the byte count, can cause the server to reject the request or intermediaries to interpret it inconsistently.

## 5. Putting the three groups together into a processing flow

```mermaid
flowchart TD
    A[Client selects URL, method, headers, and body] --> B[Represent request over HTTP/1.1 or HTTP/2/3]
    B --> C[Server/proxy determines authority and request target]
    C --> D[Route by path and method]
    D --> E[Check authentication, authorization, and preconditions]
    E --> F[Read body and execute method semantics]
    F --> G[Select appropriate response representation]
    G --> H[Return status, response headers, and body if any]
```

This is a **conceptual** diagram, not a mandatory check order for every server: a system may authenticate early, return an error before reading the body, or check `Accept` before executing business logic. What must always be maintained is the distinction between **intent** (`method`), **target** (`target`), and **constraints** (`headers/conditions`). The body carries the operation payload, while the returned status and body belong to the response.

Consider the cart update scenario from the start of the lesson:

1. Client `PATCH /api/v1/carts/123/items/sku-17`: requests modifying item `sku-17`, not creating a new order.
2. `Host: api.example.test` selects the target service; path selects the resource, while method helps the router choose a supported action.
3. `If-Match: "item-v7"` allows updating only if the stored version still matches; if different, return `412` without applying the requested change.
4. `Content-Type: application/merge-patch+json` tells the parser how to interpret `{"quantity":2}` per the endpoint contract. If the body type is unsupported, `415` may be returned.
5. If the change succeeds, the server may return `200 OK` with the new representation or `204 No Content` if no body is sent. The response should include the new ETag when the application uses a corresponding versioning mechanism.

## 6. Inspecting requests with `curl` and logs

You can replace `api.example.test` with your own test API. The following example illustrates how to explicitly specify target, method, and headers:

```bash
# -i displays response headers; -v shows additional request/response details
curl -i -v \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "product-42-v3"' \
  'https://api.example.test/products/42?currency=VND'
```

When reading traces or logs, look sequentially for **method**, **scheme/authority**, **path + query**, **conditional/negotiation headers**, and then compare against **status and response headers**. `curl -v` over HTTP/2 may display information in a readable format; that does not mean HTTP/2 actually transmits an HTTP/1.1-style request-line. To test sending a body, you can use:

```bash
curl -i \
  -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'Accept: application/json' \
  -H 'If-Match: "item-v7"' \
  --data-binary '{"quantity":2}' \
  'https://api.example.test/api/v1/carts/123/items/sku-17'
```

`curl` will automatically generate the required transport headers, such as `Content-Length`; there is no need to specify it manually when the tool already computes it accurately. Only run commands against APIs you are authorized to test, because a `PATCH` request can modify real data.

### Common debugging scenarios

| Symptom | Check method/target/headers first |
|---|---|
| `400 Bad Request` | Target syntax, `Host`, malformed headers, body length, or inconsistent framing |
| `404 Not Found` | Host, path, route case-sensitivity, proxy path rewriting; could also be due to resource-hiding policy |
| `405 Method Not Allowed` | Resource exists, but method is not permitted; check response `Allow` header |
| `406 Not Acceptable` | `Accept` is too restrictive compared to the representations the endpoint can return |
| `415 Unsupported Media Type` | Body `Content-Type` or content coding is not accepted by the endpoint |
| `304 Not Modified` | Conditional `GET`/`HEAD`, unchanged ETag or modification timestamp; use valid cache |
| `412 Precondition Failed` | `If-Match`, `If-None-Match`, or another precondition no longer holds for the current resource |
| `206 Partial Content` / `416 Range Not Satisfiable` | `Range` header, valid byte range, and `If-Range` condition |
| `421 Misdirected Request` | Authority/host sent to an inappropriate connection or server |

Do not infer a cause solely from a single status code: `404` can stem from a wrong path or a security policy, while timeouts, dropped connections, and TLS errors **may produce no HTTP response at all**. When handling retries, idempotent methods help assess the risk of repeating an operation, but you must still consider API policy, the body, and how far the server processed the previous request.

## 7. Design mistakes and how to avoid them

1. **Hiding state-modifying actions inside `GET`.** Use a method that expresses the true intent, such as `POST` for creating an order or `DELETE` for requesting deletion.
2. **Treating path and query as an arbitrary string.** Build URLs using a URI library and encode each component in the right place; do not manually decode `%2F` or strip queries during caching/routing if the application distinguishes them.
3. **Confusing `Accept` with `Content-Type`.** One header describes the response the client wants to receive; the other describes the request body being sent.
4. **Assuming every retry is harmless.** Check safe/idempotent semantics, application-layer deduplication tokens, and previously processed outcomes before automatically resending `POST`/`PATCH`.
5. **Checking only the URL while ignoring `Host`/`:authority`.** Configure reverse proxies, virtual hosts, and authority validation consistently; do not unconditionally trust `Host` or `X-Forwarded-*` headers arbitrarily set by clients.
6. **Using `If-Match` as an authorization mechanism.** ETags prevent update conflicts; authorization must still be checked independently.
7. **Carrying HTTP/1.1 rules verbatim into HTTP/2/3.** Newer protocols preserve request semantics but change framing, pseudo-headers, and connection-specific header handling.

## 8. Self-check on reading requests

**Scenario A**

```http
GET /search?q=http%20cache&page=2 HTTP/1.1
Host: docs.example.test
Accept-Language: vi
If-None-Match: "results-v5"

```

Identify the method, request target, authority, query, meaning of the two headers, and the two possible responses when the ETag matches/does not match.

**Answer:** The method is `GET` (safe, idempotent); the origin-form target is `/search?q=http%20cache&page=2`; the authority is determined from `Host: docs.example.test`. The query contains `q=http%20cache` and `page=2`; `Accept-Language: vi` expresses a language preference; `If-None-Match` checks a previously stored representation. When the ETag matches, the server may return `304 Not Modified`; when the data differs, the server typically returns `200 OK` with the new results, depending on remaining conditions.

**Scenario B**

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v3"
Content-Length: 15

{"name":"Minh"}
```

Suppose the current ETag is `"profile-v4"`. Should the server replace the profile immediately? If this request is retried, does `PUT` always return the same status?

**Answer:** No. Because `If-Match` is not satisfied, the server must prioritize conditional semantics and typically return `412 Precondition Failed` without applying the requested replacement. `PUT` is idempotent regarding its **intended effect**, but it does not guarantee every call returns the same status or response body. In this example, `Content-Length: 15` matches the ASCII JSON string shown; for Unicode content, it must be recalculated according to actual encoded bytes.

## Key Takeaways

**Method** answers *“what to do?”*; **request target + authority** answer *“to which resource, on which server?”*; **control headers** answer *“with what format, conditions, permissions, and exchange rules?”*. Reading those three groups together with the body reveals the true meaning of an HTTP request. Even when moving from HTTP/1.1 to HTTP/2 or HTTP/3, request semantics are preserved; only the packaging on the wire changes.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: methods, request target, header fields, conditional requests); RFC 9112 (*HTTP/1.1*: request-line and framing); RFC 9113 (*HTTP/2*) and RFC 9114 (*HTTP/3*); RFC 5789 (`PATCH`) and RFC 7396 (JSON Merge Patch).
