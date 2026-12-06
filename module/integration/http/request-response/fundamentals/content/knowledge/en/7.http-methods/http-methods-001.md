# GET: retrieving a resource representation with read semantics

In HTTP, `GET` is the method used to **request that the server transfer a current representation of the resource identified by the target URI**. It is the foundational method for browsers loading pages, applications reading API data, search engines retrieving results, or clients downloading images and documents. The most important meaning of GET is **reading**: the client is not asking the server to perform an action that changes business state.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. To understand GET accurately, it must be placed within the full HTTP request-response journey: the URL points to the resource, the method expresses intent, request headers state the client's capabilities/requirements, the server selects a representation, and then returns a status code, response headers, and a body over an HTTP connection. Caching, redirects, content negotiation, and transport errors can all affect what the client observes.

After this lesson, you will be able to:

- Explain the difference between a **resource**, a **representation**, and the **body content** of a GET response.
- Distinguish **safe**, **idempotent**, and **cacheable** properties from actual system behavior.
- Read GET requests/responses, and analyze `200`, `206`, `304`, redirects, and common errors.
- Use `Accept`, `ETag`, `If-None-Match`, `Cache-Control`, `Vary`, and `Range` for their intended purposes.
- Inspect a GET request using `curl` or Java `HttpClient`, including scenarios where no HTTP response is received.

## 1. What does GET actually request?

Consider the resource identified by the URL:

```text
https://api.example.com/products/42
```

Here:

| Component | Value | Role |
|---|---|---|
| Scheme | `https` | Specifies secure access over HTTPS |
| Host | `api.example.com` | Identifies the target server |
| Path | `/products/42` | Identifies the resource within the server's scope |
| Method | `GET` | Requests a representation of the resource |
| `Accept` header | `application/json` | Indicates that the client prefers receiving JSON |
| Response `Content-Type` | `application/json` | Indicates the actual data type returned |
| Response body | `{"id":42,...}` | Contains the transferred representation content |

**A resource is not identical to a JSON document.** A resource is the concept identified by the URI: product number 42, a news page, or an image. A *representation* is the data the server chooses to describe the state of the resource at the time it responds to the request. Depending on the design, the same URI can return JSON for an application and HTML for a browser; the language and compression may also differ.

Simple read flow diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: GET /products/42 + Accept: application/json
    Note over S: Identify resource, check permissions, select representation
    S-->>C: 200 OK + headers + JSON body
```

GET describes the **intent of the request**, not a guarantee of immutable data. For example, a product's price can change between two GET requests; that does not strip the GET method of its read semantics.

## 2. Reading a GET message from start to finish

An illustrative example using HTTP/1.1 syntax:

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi

```

Server response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: private, max-age=60
ETag: "p42-v3"
Vary: Accept, Accept-Language

{"id":42,"name":"Bàn phím","price":850000}
```

Details to read accurately:

1. **`GET`** is the method; **`/products/42`** is the request target in path form, not a method name or body. In HTTP/1.1, `Host` combines with the target to identify the requested address.
2. **`Accept`** expresses the client's preference. **`Content-Type`** describes the type of content the server actually sent. The two fields have different roles.
3. **`200 OK`** indicates that the request was processed successfully; for a typical GET, the body contains the selected representation.
4. **`Cache-Control: private, max-age=60`** allows a suitable cache to store the response and treat it as fresh for 60 seconds; `private` prevents shared caches from storing the response.
5. **`ETag`** is a representation version identifier provided by the server to support cache validation. It is not necessarily a business version or a hash of the product entity.
6. **`Vary`** notifies caches that representation selection depends on the listed request headers. Caches must take them into account when selecting a stored response.

The blank line separates the **headers** from the **body**. The response body in the example is JSON; the GET request above has no body. Headers such as `Content-Length` may appear depending on how data is transferred; do not assume every response contains it.

### HTTP/1.1 syntax vs. HTTP/2 and HTTP/3

The `GET /products/42 HTTP/1.1` syntax makes the message easy to inspect, whereas HTTP/2 and HTTP/3 encode messages as frames and use pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` instead of a text-based request line. For instance, `:method = GET` and `:path = /products/42` still carry the exact same meaning.

HTTP/1.1 typically reuses TCP connections; HTTP/2 multiplexes multiple streams over a single connection; HTTP/3 uses QUIC. When calling HTTPS, security and transport handshakes also occur before the application receives a response. **Changing the protocol version or connection mechanism does not change the meaning of GET.**

## 3. Three commonly confused properties: safe, idempotent, cacheable

| Property | Meaning under HTTP semantics | Correct understanding when using GET |
|---|---|---|
| **Safe** | The client neither requests nor expects an action that changes the resource's business state | Reading product details is valid; placing an order or deleting a product via GET is bad design |
| **Idempotent** | Multiple identical requests have the same **intended effect** on the server as a single request | Resending GET does not accumulate business changes caused by the request |
| **Cacheable** | The response can be reused if caching conditions are met | Does not mean every GET is cached or always returns identical data |

**Safe does not mean the server changes absolutely nothing.** The server can write access logs, increment statistical counters, or update operational metrics. Those are side effects outside the intent requested by the client. However, using `GET /orders/123/confirm` to confirm an order or `GET /users/42/delete` to delete a user is a serious mistake: link previews, web crawlers, browser prefetching, or user page refreshes can accidentally trigger the operation.

**Idempotent does not mean identical responses.** For example:

```text
10:00  GET /stock/42  → 200 {"available":12}
10:05  GET /stock/42  → 200 {"available":10}
```

Inventory may change due to someone else's transaction; GET remains idempotent as long as the read operation itself does not request deducting stock. On network failure, a client can consider retrying GET, though it still needs retry limits to avoid overloading the server, and must respect `429`/`503` and request deadlines.

**Cacheable does not mean unconditionally stored.** Headers, cache policies, `Authorization`, response status, and freshness determine whether a response may be stored or reused. Sensitive data requires an appropriate caching policy.

## 4. URL, path, and query when reading resources

GET frequently carries read parameters in the query portion of the URI:

```http
GET /products?category=keyboard&sort=price&page=2 HTTP/1.1
Host: api.example.com
Accept: application/json

```

Here, the path `/products` designates the resource collection; the query expresses filtering, sorting, and pagination criteria. The server defines the meaning of each parameter according to the API contract. URI variants such as `?page=1` and `?page=2` are typically distinct request targets, and caches must treat them as different URIs.

When constructing a URL:

- Properly encode query components; for example, spaces should be represented with standard URL encoding rather than arbitrary string concatenation.
- Avoid placing passwords, access tokens, secret identifiers, or sensitive personal data in the query whenever possible. URLs can appear in browser history, logs, monitoring tools, or referrer data.
- Use the query solely for read behavior. Naming a parameter `action=delete` or `confirm=true` does not turn a side-effecting operation into a valid GET.

A GET request sometimes triggers expensive computation to generate a report or result list. The core point is that **the client is requesting to read a result**, not requesting to initiate a state-changing business transaction. If you need to start a job, process a payment, or record a command, use an appropriate method such as `POST` per the API design.

### Does a GET request have a body?

An HTTP message can carry content in a GET request at the framing level, but **HTTP defines no general semantics for that content**. A GET body must not be used to alter the meaning or target of the request; some clients, proxies, caches, and servers may reject it or handle it inconsistently. Per HTTP Semantics guidelines, clients should not generate content for GET unless explicitly agreed upon with an origin server that supports it.

In standard APIs, place read parameters in the URI, or use another method when a body with contract-defined semantics is genuinely needed. Do not design business flows assuming every system accepts GET with a JSON body.

## 5. Content negotiation: one resource, multiple representations

A client can declare its capabilities and preferences using request headers:

| Request header | Example | What it requests |
|---|---|---|
| `Accept` | `application/json` | Prefers the JSON media type |
| `Accept-Language` | `vi, en;q=0.8` | Prefers Vietnamese, then English |
| `Accept-Encoding` | `gzip, br` | Accepts the listed data encodings/compressions |

The server describes the selected result via response headers, for example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

...gzip-compressed body...
```

Key distinctions:

- `Accept` is a preference; `Content-Type` is the fact about the representation type sent. A server may return `406 Not Acceptable` if it cannot provide an acceptable representation, though not every server chooses to do so.
- `Content-Encoding: gzip` indicates that the body has been encoded/compressed; it must be decoded before reading the actual content. It is not a media type, and is not synonymous with HTTP/1.1 `Transfer-Encoding`.
- `Content-Language` describes the language of the sent representation.
- `Vary` prevents caches from mistakenly reusing an English version for a Vietnamese request or an HTML page for a client requesting JSON.

An API can also choose to always return a fixed JSON format. In that case, do not mechanically list every header in `Vary`: list only the headers that actually influence how the server selects a representation.

## 6. Reading GET status codes by scenario

| Status | How to interpret in a GET flow | Appropriate action |
|---|---|---|
| `200 OK` | Read succeeded, usually with a representation in the body | Check `Content-Type` then read the body |
| `206 Partial Content` | Server returns one or more parts per a `Range` request | Read `Content-Range` or multipart structure if present |
| `301` / `308` | Resource has permanently moved to a new address | Check `Location`, redirect policy, and caching |
| `302` / `307` | Temporary redirect | Follow the new address if client and business logic allow |
| `303 See Other` | Result is referenced by another URI, typically retrieved with GET | Follow `Location` to read the target resource |
| `304 Not Modified` | Cache conditions in GET/HEAD indicate the stored copy can be used | Use body from cache; `304` itself carries no body |
| `400 Bad Request` | Request is invalid in syntax or input handling | Check path, query, and headers |
| `401 Unauthorized` | Valid authentication required; status name means missing/invalid credentials | Check credential delivery and `WWW-Authenticate` |
| `403 Forbidden` | Server understood the request but refuses it | Check authorization or access policy |
| `404 Not Found` | No representation found at target, or server chooses not to disclose existence | Check URI and access permissions |
| `405 Method Not Allowed` | Target exists but does not support GET | Inspect the `Allow` header |
| `406 Not Acceptable` | Server could not select a representation matching content negotiation requirements | Check `Accept` and `Accept-Language` |
| `410 Gone` | Resource is reported as no longer available and the condition is likely permanent | Stop relying on the old URI |
| `416 Range Not Satisfiable` | Requested byte range cannot be satisfied | Check `Range` and resource size |
| `429 Too Many Requests` | Client exceeded rate limit | Slow down; check `Retry-After` if present |
| `500` / `502` / `503` / `504` | Internal error, gateway error, or unavailable service/upstream | Inspect server, proxy, and retry policy |

**An HTTP status only exists once an HTTP response has been received.** DNS resolution failures, TLS handshake errors, closed connections, or timeouts before a response are not "HTTP 500". When diagnosing, distinguish transport-layer failures from error responses sent by the server.

### Redirects and GET

Example:

```http
GET /docs/latest HTTP/1.1
Host: example.com

HTTP/1.1 302 Found
Location: /docs/v2
```

The client can follow up with `GET /docs/v2` to fetch the content. Redirects add one or more request-response round trips, so the final status may be `200` even though the initial request received `302`. To debug, examine the entire redirect chain, destination addresses, and whether cookies/credentials are sent under the client's policy.

Codes `307` and `308` require preserving the method when redirecting; for GET, the method remains GET. `303` directs the client to retrieve another URI. Do not allow uncontrolled redirects that cause loops or leak authentication data.

## 7. Conditional GET and caching: why receive 304 without JSON?

Caching avoids re-downloading a representation when a stored copy is still usable. A common cycle:

**Step 1 — initial fetch.**

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "p42-v3"

{"id":42,"name":"Bàn phím","price":850000}
```

The client/cache may store the response depending on policy. While still fresh, an eligible cache can reuse the representation without sending a request to the origin server.

**Step 2 — revalidate the stored copy when needed.**

```http
GET /products/42 HTTP/1.1
Host: api.example.com
If-None-Match: "p42-v3"

HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Cache-Control: private, max-age=60

```

If the condition matches and the representation has not changed, `304` confirms the stored representation can be used. **`304` contains no body**; the cache updates metadata per HTTP rules and serves the existing content. If the representation has changed, the server typically returns `200 OK` with a new body and `ETag`.

For modification timestamps, the server can send `Last-Modified` and the client sends `If-Modified-Since`. `ETag` is generally more accurate and flexible than modification timestamps. When a request includes both `If-None-Match` and `If-Modified-Since`, the server must prioritize evaluating `If-None-Match` per conditional request rules.

Common cache directives:

| Header/directive | Practical meaning |
|---|---|
| `Cache-Control: max-age=60` | Response is considered fresh for up to 60 seconds per the cache's age calculation |
| `Cache-Control: no-cache` | May be stored, but must be revalidated before reuse |
| `Cache-Control: no-store` | Caches must not store the request/response per the `no-store` policy |
| `Cache-Control: private` | Shared caches must not store; private caches may store if conditions are met |
| `Cache-Control: public` | Allows shared caches to store the response even in some normally restricted cases, if other conditions are met |
| `Vary: Accept-Language` | Cache must consider the `Accept-Language` value when matching a stored entry |
| `ETag: "p42-v3"` | Validator for sending `If-None-Match` in conditional GET |

`no-cache` does **not** mean "do not cache"; `no-store` is what expresses the directive not to store. Exercise special caution with private data, authenticated responses, and shared caches. Responses to requests containing `Authorization` are strictly restricted from reuse in shared caches unless explicitly permitted by standard directives; never assume that simply using GET makes a response safe for a public CDN.

Do not confuse `If-None-Match` on GET for cache validation with `If-Match`, which is typically used to protect conditional updates on write methods.

## 8. Partial GET with Range

When downloading large documents, a client can request a byte slice instead of the entire representation:

```http
GET /assets/manual.pdf HTTP/1.1
Host: static.example.com
Range: bytes=0-1023

HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Accept-Ranges: bytes
Content-Range: bytes 0-1023/4096
Content-Length: 1024

...first 1024 bytes...
```

`Range: bytes=0-1023` requests the first 1,024 bytes (both endpoints inclusive). `Content-Range` indicates the range actually returned and the total representation size. The server **may ignore `Range`** and send `200 OK` with the full data. If no requested range is satisfiable, the server may return `416 Range Not Satisfiable`, often with `Content-Range: bytes */4096` to advertise the current length.

`If-Range` ensures a partial response is sent only if the representation still matches the validator; if it has changed, the server sends the entire content rather than mixing slices from different versions. For compressed content, byte ranges apply to the bytes of the selected encoded representation; do not assume they correspond to offsets in the uncompressed text.

Common Range use cases: resuming interrupted downloads, streaming video, and reading a portion of a large object. `206` is a valid successful GET outcome, not an error.

## 9. Hands-on examples with curl and Java

The `example.com` hostnames below are for syntax illustration only and are not live APIs.

### Inspecting requests and responses with curl

```bash
# Show both response headers and body
curl -i -H 'Accept: application/json' \
  'https://api.example.com/products/42'

# Send a conditional GET; see whether the server returns 304 or 200
curl -i -H 'If-None-Match: "p42-v3"' \
  'https://api.example.com/products/42'

# View redirect chain, TLS, and HTTP exchange (can be very verbose)
curl -v -L 'https://example.com/docs/latest'

# Request the first 1,024 bytes of a document
curl -i -H 'Range: bytes=0-1023' \
  'https://static.example.com/assets/manual.pdf'
```

Line continuation syntax varies by shell; each command can be written on a single line. In Windows PowerShell 5.1, use `curl.exe` to invoke real cURL instead of PowerShell's `curl` alias. The `curl -I` flag sends **HEAD**, not GET; to view only headers while still performing a GET, use `curl -sS -D - -o /dev/null URL` (adjusting the null output path for your OS).

When testing, inspect request headers, status, `Location`, `Content-Type`, `Cache-Control`, `ETag`, and the connection. `curl -L` follows redirects automatically, so inspect each hop when investigating errors.

### GET with Java HttpClient

Java 11+ provides `java.net.http.HttpClient` to execute GET requests:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class GetExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/products/42"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
                response.headers().firstValue("Content-Type").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println(response.body());
        } else {
            System.out.println("Need to handle status " + response.statusCode());
        }
    }
}
```

In this example, `GET()` specifies the method, `uri(...)` selects the resource, `header("Accept", ...)` requests the media type, `statusCode()` retrieves the HTTP code, `headers()` reads metadata, and `body()` reads the content. `Redirect.NORMAL` can cause the client to follow redirects before returning a response to your program; to observe the initial `301`/`302` directly, use the default redirect policy or `Redirect.NEVER`.

In real systems, configure timeouts, handle `IOException` / `InterruptedException` properly, check `Content-Type` before parsing JSON, and enforce response size limits as needed. If a connection or TLS failure occurs before a response is received, `send(...)` may throw an exception; at that point **there is no status code to read**.

## 10. Diagnostic workflow when GET returns unexpected results

When a GET API fails or "returns wrong data," check in order:

1. **URI and method:** Are the scheme, host, port, path, and query correct? Did the client accidentally send `HEAD`, `POST`, or attach an out-of-contract body to GET?
2. **Connection layer:** Did DNS, TCP/QUIC, proxy, and TLS succeed? If no HTTP response was received, do not attribute it to an HTTP status code.
3. **Status and redirects:** Is the response `200`, `206`, `304`, `3xx`, `4xx`, or `5xx`? Is there a `Location` header and multiple redirect hops?
4. **Authentication and authorization:** Did the request provide valid credentials? `401` differs from `403`; GET must not bypass access control merely because it is a read method.
5. **Representation:** Do `Accept`, `Content-Type`, `Content-Language`, and `Content-Encoding` match? Are you mistakenly parsing compressed data or HTML as JSON?
6. **Cache and conditions:** What `ETag`/`Last-Modified`, `Cache-Control`, and `Vary` headers does the response have? Did the client send `If-None-Match` and receive `304`, resulting in an empty body? Are stored entries differentiated by language/format?
7. **Data transfer:** Did the response return the whole resource or `206`? Did the request include `Range`? Was there a timeout, incomplete body, or decoding error?

In browsers, CORS errors can prevent JavaScript from reading a response even though the server received the request and returned an HTTP status. Inspect the browser console message and CORS headers instead of concluding that GET was never sent. Do not disable security controls to "fix" integration issues; configure CORS properly on the server/API gateway.

Design pitfalls to avoid:

| Symptom | Root mistake | Fix |
|---|---|---|
| Merely opening a link cancels an order | Using GET for a state-changing operation | Switch to an appropriate write method, authenticate, and authorize |
| Two GET calls return different stock levels, leading to the claim that GET is not idempotent | Confusing varying responses with the request's business effect | Evaluate the state change **caused by GET**, not byte-for-byte response equality |
| Receiving `304` and trying to parse JSON from an empty body | Treating `304` like `200` | Use the cached body and update metadata |
| User A receives User B's data from cache | Private data stored in a shared cache or wrong cache key | Check cache policy, permissions, variants, and cache key |
| Client requests JSON but fails parsing an HTML page | Not checking `Content-Type` or redirect chain | Verify content negotiation and actual response |
| Assembled range download is corrupted | Combining byte ranges from different versions | Use validators/`If-Range` and handle `200` fallback |

## 11. Self-check scenarios

**Scenario 1:** An endpoint `GET /payments/123/charge` deducts money from an account when a user opens the URL. Is the endpoint semantically valid for GET because the server returns `200`?

*Answer:* No. `200` only states that the request was processed successfully; the endpoint design is flawed because the client uses GET to request a business state change. Charging money requires an appropriate write operation with authentication, deduplication, and business rules.

**Scenario 2:** Two calls to `GET /products/42` return different prices. Has GET lost its idempotency?

*Answer:* Not necessarily. The price could have changed due to other actors. Idempotency refers to the intended effect of multiple identical GET requests, not a requirement that two representations always be identical.

**Scenario 3:** A browser has old JSON with an `ETag`, sends GET with `If-None-Match`, and receives `304` with no body. Is this a server bug that "forgot to return JSON"?

*Answer:* No. `304` indicates that the stored representation can be reused if the cache and validator are valid. The cache serves the existing body to the client.

**Scenario 4:** A client sends `Range: bytes=0-1023` but receives `200` with the entire file. Is the server required to return `206`?

*Answer:* No. The server may ignore the Range header and return `200` with the full representation. The client needs to handle both cases.

**Scenario 5:** A service receives `Accept-Language: vi`, yet the CDN always serves cached English content from an earlier request. What needs to be checked?

*Answer:* Check the origin's language-selection logic, the `Vary: Accept-Language` header, and the CDN's cache key configuration. If representations depend on language and the cache does not differentiate them, clients can receive the wrong version.

## 12. Key takeaways

**GET = retrieve a resource representation with read semantics.** The method, URI, and request headers together determine what the server should process and select; the status code reports the outcome; response headers describe how to interpret, cache, and validate; and the body typically carries the representation on `200` while being absent in responses like `304`. GET is safe, idempotent, and cacheable per HTTP rules, though it neither guarantees immutable content nor guarantees that every request yields a successful response.

When designing or integrating APIs, verify read semantics first, then confirm caching, negotiation, redirects, Range handling, access control, and connection errors. That is the foundation for semantically sound client–server communication rather than merely checking whether "calling the URL returns data."

### Standards for further reference

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): definitions of GET, safe/idempotent, negotiation, conditional requests, Range, and status codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): caching mechanics, freshness, validation, and `Cache-Control`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): how the same HTTP semantics are carried across protocol versions.
