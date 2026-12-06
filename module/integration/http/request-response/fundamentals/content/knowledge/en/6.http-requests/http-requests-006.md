# GET Request Content and Limits of Shared Semantics

When calling APIs, you often hear “**GET has no body**.” That saying helps avoid an incompatible design pattern, yet interpreting it as **the protocol strictly forbids content in a GET request** is inaccurate. HTTP separates **how a message is framed** from **the semantics of a method**: a GET message can syntactically carry content, yet **HTTP defines no shared semantics for GET content**. Consequently, clients, origin servers, proxies, gateways, and caches cannot be assumed to understand or process such content alike.

This lesson sits in the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Across the HTTP request–response journey—URLs, methods, status codes, headers, bodies, protocol versions, and connections—understanding GET's boundaries helps read messages accurately, design APIs, and analyze caching, redirects, content negotiation, and transport errors.

Objectives after this lesson:

- Distinguish a GET **request content/body** from the **response content/body** that GET routinely returns.
- Explain GET's **safe**, **idempotent**, and cacheability properties.
- Understand why HTTP assigns no shared semantics to a GET request body, even though framing can represent content.
- Assess risks when passing filters in a GET body across caches, proxies, gateways, or clients without a shared contract.
- Know when to use **path/query**, **HTTP fields**, or design a **POST** endpoint with a body for complex queries.

## 1. Two “body” concepts easily confused

Consider a request to read a product:

```http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Here **the request contains no content**. However, the response can contain JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 36
Cache-Control: max-age=60

{"id":"p-42","name":"HTTP Handbook"}
```

In this illustrative example:

| Component | Where is it? | Meaning |
|---|---|---|
| `GET` | Request-line | Client wants to retrieve a representation of the target resource. |
| `/v1/products/p-42` | Request target | The targeted resource. |
| `Accept: application/json` | Request header | Client prefers receiving a JSON representation in the response. |
| **Request content** | None | Standard GET does not need to send a body to read a resource. |
| `Content-Type: application/json` | Response header | The response body is JSON. |
| `{"id":"p-42",...}` | **Response body** | The resource representation returned by the server. |

**GET normally has a response body**—that is completely standard. This lesson focuses on **a body sent by the client in a GET request**, not the response body.

> HTTP blocks in this lesson are human-readable representations. In real HTTP/1.1 transmission, lines end with CRLF (`\r\n`) and a blank line separates headers from the body. Content length is measured in bytes, not displayed character count.

## 2. GET is defined to retrieve a resource representation

Per RFC 9110, GET requests transfer of a **current selected representation** of the target resource. The target URI is determined from scheme, authority, path, and query—not by reading an unstandardized GET body.

```http
GET /v1/products?category=books&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

The server understands the request via:

1. **Method `GET`**: client asks to read, not requesting a business state change.
2. **Authority `shop.example.test`**: logical server providing the resource.
3. **Path `/v1/products`**: product collection.
4. **Query `category=books&page=2`**: filter and pagination criteria defined by the API.
5. **`Accept`**: desired response representation format, if supported by the server.

The query here **is part of the target URI**. The API can use the query to define filters, though HTTP does not dictate what key-value meaning `category` and `page` have: that is the application contract.

### 2.1. GET is safe

**Safe** means the client **does not request** a state-changing action as the primary purpose of the request. The server may still perform unsolicited side effects such as writing access logs, recording metrics, incrementing view counts, or refreshing caches.

Design example **violating safe expectations**:

```http
GET /v1/orders/o-149/cancel HTTP/1.1
Host: api.example.test

```

If this request actually cancels an order, using GET is risky: browsers, crawlers, link previewers, or prefetchers can proactively issue GET requests. Choose a method and endpoint suited to the operation contract, such as `POST /v1/orders/o-149/cancel` when it is a business action that cannot be simply modeled as replacing or deleting a resource.

**Putting a mutation command inside a GET body does not make GET a valid data-writing method.** GET's safe semantics remain intact under the HTTP standard.

### 2.2. GET is idempotent

**Idempotent** means the intended effects on the server of executing the same request once or multiple times are equivalent. GET is idempotent under method semantics. However:

- Two consecutive GETs can still **return different content** if resource data changes in between.
- Two GETs can still write two log entries or metrics; those side effects do not make GET non-idempotent under HTTP's definition.
- **Semantically safe retries do not guarantee the network will always succeed**; clients still need retry limits, timeouts, backoff, and load awareness.

Key point: **safe** and **idempotent** describe the method's standard intent/effect, not a promise that responses are always identical.

### 2.3. GET is cacheable

GET is the most widely supported method in HTTP caches. Whether a response can be stored and reused still depends on status, headers like `Cache-Control`, validation conditions, and caching rules. Having a query **does not inherently prevent GET caching**; caches must properly handle the target URI and variant conditions such as `Vary`.

A CDN typically builds its cache key from method and target URI, and does not by default include a **GET request body** in the key. That is a major reason placing filters inside a GET body causes severe bugs.

## 3. Does HTTP allow a body in a GET request?

We must separate **three layers** of the question:

| Layer | What HTTP specifies | Practical conclusion |
|---|---|---|
| **Syntax and framing** | Message framing is not hardcoded per method; content can be framed inside a GET request. | Do not state “an HTTP parser must always reject GET with a body.” |
| **GET semantics** | Content received in a GET **has no generally defined semantics** and cannot alter the meaning or target of the request. | Do not design public APIs assuming every participant will read and understand a GET body. |
| **Operational interoperability** | Intermediaries or specific implementations may reject or close connections on GET content, partly due to request smuggling risks. | Prefer GET with target URI and standard HTTP fields; consider POST for complex filters. |

RFC 9110, Section **9.3.1 – GET**, draws an important boundary: a client **SHOULD NOT** generate content in a GET unless it is made directly to an origin server that has previously indicated (in or out of band) that GET content has a purpose and will be fully supported. Likewise, the origin server itself **SHOULD NOT** rely on such a private arrangement because intermediaries along the path are usually unaware of it.

**SHOULD NOT** is normative language: well-understood exceptions can exist, but by default you should not do it. It is **not equivalent** to **MUST NOT**, nor is it a guarantee that every server will accept GET content.

### 3.1. What does a GET with a body look like?

An intentional example illustrating **framing**, not an API design to adopt:

```http
GET /v1/products/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 12
Accept: application/json

{"q":"java"}
```

The ASCII body `{"q":"java"}` is **12 bytes**. HTTP/1.1 can frame this data with `Content-Length: 12`. However, **HTTP does not define this JSON body as meaning search parameter `q`**, and `Content-Type: application/json` only states the content's media type—it does not confer shared meaning onto a GET body.

The example above can encounter different behaviors across systems:

- A custom-coded origin server might read and use `{"q":"java"}` as a filter.
- Another server or framework might ignore the body and return results solely from the target URI.
- A proxy, WAF, or gateway might reject the request or close the connection.
- A cache might treat multiple requests with the same method and URI as identical if no cache-rule distinction applies.

Those behaviors **do not establish shared HTTP semantics**. Never assume a request goes straight to your application just because it worked locally on your machine.

### 3.2. A body cannot change GET's target URI

Consider two requests:

```http
GET /v1/products/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 12

{"q":"java"}
```

```http
GET /v1/products/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 14

{"q":"python"}
```

Both messages have **the same method and target URI**, with different bodies. A custom application might return two different lists, yet that distinction is a **private agreement**, not defined generally for GET. If a proxy/cache stores responses by URI without accounting for the body, the two requests risk sharing the same cached entry.

Instead of relying on a body:

```http
GET /v1/products/search?q=java HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products/search?q=python HTTP/1.1
Host: api.example.test

```

The new requests have **different target URIs**. That aligns with how requested resources are identified and with standard HTTP caching rules.

### 3.3. `Content-Length: 0` vs. no body

For standard GET requests, there is **no need** to send `Content-Type` or `Content-Length` when there is no content. A client might emit `Content-Length: 0` when framing an HTTP/1.1 request; that value merely indicates **zero bytes of content**. It creates no filter, does not alter the method, and does not change GET's semantics.

Nor is `Accept` a “way to send a GET body”: `Accept: application/json` only states accepted **response** representations. `Content-Type` describes **content actually being sent**, if any.

## 4. What happens when a GET body passes through proxies, CDNs, and caches?

In reality, a request does not involve only a client and an application. It can pass through edge CDNs, load balancers, gateways, service meshes, WAFs, and multiple inspection layers:

```mermaid
flowchart LR
    A[Client sends GET with body] --> B[CDN or HTTP cache]
    B --> C[Gateway/WAF]
    C --> D[Reverse proxy]
    D --> E[Origin server]
    B -. Cache key usually based on method + URI .-> F[Response cached]
    C -. May reject GET content .-> G[HTTP error / connection closed]
    E -. May read body by custom convention .-> H[Application result]
```

The diagram shows different **possibilities**, not that all of them happen on every infrastructure. Each product has its own configuration; the limitation of a GET body is **the absence of a shared contract across layers**.

### 4.1. Risk of cache-key collisions

Suppose an application computes search results strictly from the JSON body, while both requests are `GET /search`. The CDN keys only on method + target URI, as standard HTTP caches do:

1. Client A sends `GET /search` with body `{"q":"java"}`; the origin returns Java books and the response is cacheable.
2. The cache stores the response under the key corresponding to `GET https://api.example.test/search`.
3. Client B sends `GET /search` with body `{"q":"python"}`.
4. The cache may serve A's response because the URI is still `/search` and the body is not normally part of the key.

The outcome can be **wrong data**; if the body also carries user-scoping criteria and the cache is misconfigured regarding authorization, the impact can be far worse. Do not try to fix this by assuming `Vary` will automatically distinguish **bodies**: `Vary` directs caches to inspect listed **request header fields** when selecting representations, not to turn the body into a standard key component.

### 4.2. Gateways and request desynchronization

HTTP/1.1 components must agree on how message boundaries are determined on a connection. For example, if one layer assumes GET cannot have a body and parses differently from the next layer that honors `Content-Length`, bytes can be misinterpreted across request boundaries. This belongs to the class of issues behind **HTTP request smuggling**.

A GET with a body is not inherently an attack; the hazard is **inconsistent parsers and policies**. General safety rules:

- Never send a `Content-Length` that conflicts with `Transfer-Encoding` in HTTP/1.1.
- Proxies and backends must enforce consistent standard framing rules.
- Do not assume all network devices permit GET content or preserve its framing.
- Avoid designing API contracts that require reading a GET body, especially for public APIs or those traversing intermediaries.

### 4.3. Logs, tracing, and testing tools

Proxy logs usually capture method, path, query, status, and selected headers, but **do not log full request bodies**. If a system implicitly depends on a GET body, operations teams may see two “identical” requests in logs returning different responses without understanding why.

Conversely, do not move **access tokens or sensitive data** into the query to avoid a body: URLs can end up in logs, browser history, or shared links. Keep authentication data in an appropriate mechanism (usually `Authorization` over HTTPS), and apply redaction and authorization checks regardless of where data sits.

## 5. Where should GET search parameters be placed?

### 5.1. Path to identify a specific resource

```http
GET /v1/products/p-42 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

`p-42` is the product code, belonging in the path because the request targets **a single product**. The same path can return different responses over time or via content negotiation metadata, yet the resource identity is not inferred from an arbitrary GET body.

### 5.2. Query for filtering and pagination

```http
GET /v1/products?category=books&maxPrice=500000&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Query is suited for filters that are **concise, expressible in a URI, easy to share, bookmark, log, and distinguish in caches**. These parameters are part of the target URI, though specific meanings like `maxPrice` must be defined by the API contract.

When encoding queries, watch reserved characters. For example, searching for `C++ & Java`:

```http
GET /v1/products?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: shop.example.test

```

`%2B` represents a literal plus sign, `%20` is a space, and `%26` is `&` inside data rather than a query separator. Some URL-encoded form conventions use `+` for space, though not every URI component interprets it that way. Let a URI library encode **each component** properly.

**Limit to consider:** overly long URIs can be rejected by clients, reverse proxies, or servers with `414 URI Too Long`. There is no single universal URL length limit across all HTTP software; verify against your actual stack.

### 5.3. HTTP fields for preconditions and response negotiation

```http
GET /v1/products/p-42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "p-42-v7"
Cache-Control: no-cache

```

Here:

- `Accept: application/json` — client wants JSON.
- `Accept-Language: vi` — client prefers Vietnamese if an appropriate variant exists.
- `If-None-Match: "p-42-v7"` — conditional GET; if the validator matches and conditions hold, the response can be `304 Not Modified` with no response body.
- `Cache-Control: no-cache` — requires caches to successfully revalidate before serving a stored response; **does not strictly forbid storage**.

These fields **are not a GET body**. They are metadata/conditions understood by HTTP and applications. When selecting representations by request headers like `Accept-Language`, the response may need `Vary: Accept-Language` so caches distinguish variants.

### 5.4. Range to download part of a representation

```http
GET /files/manual.pdf HTTP/1.1
Host: docs.example.test
Range: bytes=0-1023

```

A range-capable server may return `206 Partial Content` with `Content-Range` and the first 1,024 bytes of the representation, or ignore `Range` and return the full representation with `200 OK` per standard semantics. `Range` is a standard-defined request header—**there is no need to put requested byte ranges inside a GET body**.

## 6. When filters are too complex: design a different request

A filter might contain hundreds of IDs, nested conditions, price ranges, and Boolean combinations:

```json
{
  "filters": {
    "categories": ["books", "software"],
    "price": {"min": 100000, "max": 1500000},
    "sellerIds": ["s-17", "s-24", "s-31"],
    "operator": "AND"
  },
  "sort": [{"field": "price", "direction": "asc"}],
  "pageSize": 100
}
```

Instead of putting a body in GET, you can design:

```http
POST /v1/products/search HTTP/1.1
Host: shop.example.test
Content-Type: application/json
Accept: application/json

{"filters":{"categories":["books","software"]},"pageSize":100}
```

This endpoint may be **search-only**, making no changes to business data. However, **POST is not defined as safe or idempotent by default**, even when the path contains the word `search`. API documentation must explicitly define retry rules, input limits, application-level caching, and how results can be saved or shared.

| Criterion | `GET /products?...` | `POST /products/search` with JSON body |
|---|---|---|
| Expressing criteria | Query in target URI | Body defined by API |
| Bookmarking/sharing | Convenient; URL carries criteria | Requires saving filters or a separate link-creation mechanism |
| Standard HTTP caching | GET is broadly supported, considering target URI and relevant headers | POST is cacheable only under narrow spec rules and **should not be assumed** supported by infrastructure |
| Data complexity | Fits concise criteria | Fits large/nested structures |
| Default method safe/idempotent | Safe, idempotent | Cannot be assumed as such |
| Sensitive data | URL easily enters logs and history | Body can also be logged; TLS and redaction are still needed |

A useful design variant for shareable results is **creating a query resource**: POST the filters to `/searches`, have the server store the configuration and return a URI like `/searches/s-42`, and then have the client GET that URI to read results. This pattern requires a clear contract for lifetime, access permissions, and lifecycle management of query resources.

### 6.1. Should you use a GET body if you control both client and server?

That remains an exception requiring serious evaluation:

1. Are you certain **clients send directly to the origin** and the origin explicitly advertises GET content support?
2. Could any proxy, service mesh, gateway, CDN, WAF, tracing agent, or HTTP library block, ignore, or alter the request?
3. How will caches behave if responses differ by body while the URI stays identical?
4. Will tests, retry mechanisms, observability, and logging interpret this case properly?
5. If infrastructure changes later, will that private contract still hold?

Even when local tests pass, **the RFC recommends origin servers not rely on private agreements** to accept GET content, because intermediaries may be unaware of the arrangement. Therefore, for new APIs, **designs using standard queries/headers or a dedicated POST are usually easier to maintain and more interoperable**.

## 7. Comparison with bodies in HEAD, DELETE, and other methods

Do not view this issue as an isolated quirk of GET. HTTP uses the same framing mechanisms across methods, while **content semantics** depend on the method:

| Method | Typical request content | Key semantics |
|---|---|---|
| `GET` | Usually sends no content | GET content **has no shared semantics**, cannot change meaning/target; clients are advised not to send it. |
| `HEAD` | Usually sends no content | Similarly, HEAD request content has no shared semantics; HEAD responses have no content. |
| `DELETE` | Usually sends no content | DELETE content has no shared semantics and can cause compatibility issues. |
| `POST` | Usually has a body when submitting data | Content is processed per target resource semantics; specific behavior is defined by the API. |
| `PUT` | Usually carries a resource representation | Client requests creating/replacing the target resource state per contract. |
| `PATCH` | Carries a partial modification document | The patch media type governs how changes are interpreted; not idempotent by default. |

**Do not deduce from the method alone that a request must always have or never have a body**. Separate **message framing** from **semantics**, and choose a design compatible with both the method and intermediate HTTP layers.

## 8. HTTP/1.1, HTTP/2, and HTTP/3: framing changes, semantics stay

### 8.1. HTTP/1.1

HTTP/1.1 represents the request-line and headers as text lines. A normal GET:

```http
GET /v1/products?q=java HTTP/1.1
Host: api.example.test
Accept: application/json

```

When content is present, framing determines content length, e.g., via `Content-Length` or `Transfer-Encoding: chunked` per HTTP/1.1 rules. That only tells the parser **where to read content bytes**; it does not give GET content shared semantics. Never send both `Content-Length` and `Transfer-Encoding` in the same HTTP/1.1 request.

### 8.2. HTTP/2 and HTTP/3

A standard GET over HTTP/2 or HTTP/3 can be logically shown as:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products?q=java
accept: application/json
```

This is a **logical representation**, not raw wire bytes. HTTP/2 uses HPACK header blocks and DATA frames; HTTP/3 uses QPACK and data over QUIC streams. Even if an implementation transmits DATA in a GET request, framing permits content, yet **it does not create universally supported GET body semantics**. HTTP/2/3 do not use HTTP/1.1's `Transfer-Encoding: chunked`.

| Aspect | HTTP/1.1 | HTTP/2/3 |
|---|---|---|
| Method | In request-line | `:method` |
| Target | Request-target and `Host` | `:scheme`, `:authority`, `:path` |
| Headers | `Name: Value` lines | Encoded header block |
| Body/content | HTTP/1.1 framing | DATA frames and stream end |
| GET content semantics | No shared semantics | **Still no shared semantics** |

When a gateway translates between versions, it must preserve method, target URI, relevant headers, and valid framing. Upgrading from HTTP/1.1 to HTTP/2 should not be treated as a “fix” for an API contract that depends on a GET body.

## 9. Hands-on with curl: observe instead of guessing

The commands below target a test server you control at `http://localhost:8080`. If no server is running or the endpoint is missing, commands will error; the purpose is to understand the generated request.

### 9.1. GET with query in its proper role

```bash
curl --http1.1 -i -v --get \
  --data-urlencode 'q=C++ & Java' \
  --data-urlencode 'page=2' \
  'http://localhost:8080/v1/products'
```

`--get` tells curl to place `--data-urlencode` data into the **URL query** instead of sending it as request content. In the verbose trace, check the request-target and verify the server receives the literal `+` and `&` in the search string.

### 9.2. Demonstrating GET with content in an isolated environment

The following command **intentionally constructs a pattern not recommended for regular APIs**:

```bash
curl --http1.1 -i -v \
  --request GET \
  -H 'Content-Type: application/json' \
  --data-binary '{"q":"java"}' \
  'http://localhost:8080/v1/products/search'
```

`curl --request GET` specifies the method, while `--data-binary` still tells curl to send content. If the server allows it and valid framing is used, the request may reach the origin. **Local success does not prove** CDNs, API gateways, browsers, or other client libraries will handle GET content the same way. Do not use this command against production systems without an explicit test agreement.

### 9.3. POST for structured filters

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"filters":{"categories":["books","software"]},"pageSize":100}' \
  'http://localhost:8080/v1/products/search'
```

`-X POST` is unnecessary: with `--data-binary`, curl defaults to POST when no method is specified. The server must implement the POST search endpoint and define its response; curl does not create search functionality on its own.

### 9.4. Observing conditional GET

```bash
curl --http1.1 -i -v \
  -H 'If-None-Match: "p-42-v7"' \
  'http://localhost:8080/v1/products/p-42'
```

The response can be `304 Not Modified` when the ETag matches, or `200 OK` with a new representation. In both cases, the condition sits in an **HTTP header**, not a GET body.

## 10. Diagnostic scenarios

| Symptom | Analysis to perform |
|---|---|
| GET with body works locally but fails through proxy | Check proxy/WAF policy, parser and framing, and whether intermediaries block or ignore GET content. |
| GET searching `java` gets cached `python` results | Check if both requests share the same URI with different bodies, cache key configuration, and `Vary`; do not assume caches inspect the body. |
| `400 Bad Request` or connection closed | Check request-line, `Host`, `Content-Length`, `Transfer-Encoding`, and how the gateway determines request boundaries. |
| `414 URI Too Long` | Query filter exceeds implementation limits; consider compacting the URI or using POST search with a body. |
| `431 Request Header Fields Too Large` | Do not try moving large JSON from a GET body into headers to bypass limits. |
| `406 Not Acceptable` | `Accept` does not match server-supported representations; not directly tied to GET having a body. |
| `304 Not Modified` | Conditional GET with matching validator; response has no body and the client can use a valid cached representation. |
| API returns different results when body is unchanged | Check data source, query, negotiation headers, user permissions, caching, and time state; GET does not guarantee immutable responses. |

When reading traces, distinguish **request content** from **response content**, then compare method, target URI, request headers, framing, response status, and routing through intermediaries. TLS/DNS/timeout errors can occur **before any HTTP response**, so do not blame a GET body solely because no status code arrived.

## 11. Spring Boot design example

A controller illustrating two search contracts, favoring GET with query for simple needs and POST with body when filters are complex:

```java
@RestController
@RequestMapping("/v1/products")
class ProductController {
    private final ProductService service;

    ProductController(ProductService service) {
        this.service = service;
    }

    // GET: concise criteria sit in the URI query.
    @GetMapping(produces = "application/json")
    List<ProductView> list(
            @RequestParam(required = false) String q,
            @RequestParam(defaultValue = "1") int page) {
        return service.list(q, page);
    }

    // POST: complex criteria sit in the JSON body under a dedicated contract.
    @PostMapping(
        path = "/search",
        consumes = "application/json",
        produces = "application/json"
    )
    List<ProductView> search(@RequestBody SearchRequest request) {
        return service.search(request);
    }
}
```

`ProductService`, `ProductView`, and `SearchRequest` are application types you define; the snippet focuses on HTTP binding. Just because a framework can bind a body for a method **does not give that method HTTP body semantics**. When writing public controllers, favor contracts understood consistently by browsers, proxies, caches, and common clients.

For the POST search endpoint, the API should document that the operation is **business-level read-only**, along with payload limits, schema, retry policy, and caching behavior if needed. Do not label it “HTTP-safe” merely because the current implementation does not write to the database.

## 12. Self-check and answers

### Exercise 1 — GET's request body or GET's response body?

A client sends `GET /v1/products/p-42` with no body, and the server returns `200 OK` with JSON. Is the claim “GET has a body so it violates the spec” true?

**Answer:** No. The JSON here is **response content**, completely normal when GET retrieves a representation. Always identify whether the body is on the **request** or **response** side.

### Exercise 2 — Does HTTP forbid every GET request body?

A client sends `GET /search` with `Content-Length: 12` and body `{"q":"java"}`. Based on HTTP, can we say this message is always syntactically invalid because the method is GET?

**Answer:** No. Framing and method are separate layers. GET request content **has no shared semantics**, and RFC 9110 advises clients **SHOULD NOT** generate content except in very narrow exceptions. Servers/intermediaries may ignore, reject, or handle it differently; being syntactically frameable does not make using a GET body an interoperable design.

### Exercise 3 — Why can the same URL cause wrong cache hits?

Both GETs target `https://api.example.test/search`, with bodies `{"q":"java"}` and `{"q":"python"}` respectively. The CDN keys only on method + target URI. What is the risk?

**Answer:** The cache can serve the Java search response for the Python search because **the URIs are identical** and caches do not include a GET body in the key by default. Use `/search?q=java`, `/search?q=python`, or an appropriate POST search contract.

### Exercise 4 — GET body and the safe property

An API exposes `GET /orders/o-149` where body `{"cancel":true}` makes the server cancel the order. Is this design compatible with GET semantics?

**Answer:** No. GET is safe under the standard; a body must not be used to alter the method's meaning or target. Canceling an order requests a state change, so it needs an endpoint and method with appropriate semantics (e.g., a contracted POST action).

### Exercise 5 — Searching with hundreds of conditions

A complex filter no longer fits cleanly in a short query and the server limits URI length. Should you immediately move the filter into a GET body?

**Answer:** No. Consider a `POST /search` endpoint taking a JSON body with documented retry, caching, and schema rules, or design a query resource with its own URI. A GET body lacks shared semantics and poses risks across intermediaries.

### Exercise 6 — `Accept` and `Content-Type`

A client wants a GET request to return JSON without sending any request content. Which header should it set?

**Answer:** Use `Accept: application/json`. `Content-Type: application/json` is unnecessary when the request has no content; `Content-Type` describes the body actually sent, not the desired response format.

### Exercise 7 — Can GET results change between two calls?

The first `GET /stock/p-42` returns quantity 10, and the next returns 9 because someone else bought an item. Does GET lose idempotency?

**Answer:** No. GET's idempotency refers to **the intended server-side effect of the same request**, not a guarantee that the representation read from the server is immutable. Data modified by other operations can yield different responses.

### Exercise 8 — Conditional GET

A client has cached a copy with ETag `"p-v3"`. To ask the server whether it has changed without downloading the whole payload again, where does the ETag go and what might the response be?

**Answer:** Send `If-None-Match: "p-v3"` in a **request header**. If the validator matches under applicable conditions, the server may return `304 Not Modified` with no response content; if the content changed, it usually returns `200 OK` with the new representation.

## 13. Checklist before using GET for an API

| Question | Sign of an on-track design |
|---|---|
| Does the client truly want to retrieve a resource representation? | GET expresses a read operation and does not request data mutation. |
| Does the target URI fully express the resource and selection criteria? | IDs are in the path, concise filters in the query per contract. |
| Is the response format clear? | `Accept` and content negotiation rules are properly understood. |
| Are preconditions/caching needed? | `If-None-Match`, `If-Modified-Since`, or `Cache-Control` are used with standard semantics. |
| Does it depend on a GET request body? | By default **no**; review design for compatibility across HTTP layers. |
| Is the query too long or too complex? | Consider POST search or a query resource with its own URI. |
| Are secrets present in the URL? | Use appropriate authentication, HTTPS, and log redaction. |
| Do caches properly distinguish representations? | Key on appropriate URI/method, response `Vary`, and proper privacy directives. |
| Does traffic cross multiple protocols or proxies? | Framing and headers remain consistent; do not assume GET bodies work everywhere. |

## Key Takeaways

**GET is a method for retrieving a resource representation, with safe and idempotent semantics.** GET routinely **receives a body in the response**; standard GET requests **do not need a request body**. HTTP can frame content inside a GET request, yet **there are no shared semantics for that content**; RFC 9110 advises clients against generating GET content in normal scenarios.

For simple queries, use **path and query** to identify the target, and **standard HTTP fields** for negotiation and preconditions. For complex searches needing JSON payloads, design a separate endpoint such as **POST /search** with clear schema, retry, and caching commitments. **Being able to execute a request does not mean all HTTP components share the same understanding of its semantics.**

**Authoritative references:** RFC 9110 (*HTTP Semantics*, Section 9.3.1 on GET, Section 9.2 on method properties, and Section 13 on conditional requests); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 3986 (*URI Generic Syntax*); RFC 9113 (*HTTP/2*) and RFC 9114 (*HTTP/3*).
