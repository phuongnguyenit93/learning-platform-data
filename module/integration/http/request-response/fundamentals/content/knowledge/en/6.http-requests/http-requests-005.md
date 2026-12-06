# Choosing Data Placement by Semantics Instead of Mere Convenience

An API can accept `userId` in the path, query, header, or body; technically, many frameworks can read any of those. However, **being able to read data does not mean the placement is right**. Data placement tells clients, servers, proxies, and caches whether that data is being used to **identify a resource**, **refine a query**, **describe/control communication**, or **serve as the operation's payload**.

For example, both requests below can help an application find orders, yet their representations lead to different contracts:

```http
GET /v1/orders/o-149 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
POST /v1/orders/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"statuses":["paid","shipped"],"totalMin":500000}
```

The first request identifies **a single order** in the path. The second sends **complex search criteria** in the body to an endpoint dedicated to query processing; using `POST` here is an API design choice and does not mean every search operation must use `POST`. When criteria are short, suitable for sharing as a URL, and benefit from caching, `GET /v1/orders?status=paid` is usually a more natural choice.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, aimed at fully understanding the request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections. Choosing the right data placement helps design and debug content negotiation, caching, redirects, conditional requests, and transport errors in accordance with HTTP semantics.

## 1. Four data locations, four common roles

| Location | Semantic question | Example | Consequences to remember |
|---|---|---|---|
| **Path** | **Which target resource or collection is it?** | `/customers/c-12/orders/o-149` | Participates in resource identification and routing; appears in URLs and logs. |
| **Query** | **How should result selection be queried/adjusted?** | `?status=paid&page=2` | Part of the target URI; can affect cache keys, shared URLs, and logs. |
| **HTTP fields (headers)** | **What metadata, conditions, or communication options does the message need?** | `Accept`, `Authorization`, `If-Match` | Has field-specific semantics; carries size limits and security requirements. |
| **Content/body** | **What data or representation needs to be processed?** | Order JSON, image file, merge-patch document | Not part of the URI; server requires media type, schema, and content-processing rules. |

Two other key components:

- **Method** (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`...) states **what operation the client wants**, and affects *safe* and *idempotent* properties, cacheability, and retries.
- **Authority** (e.g., `api.example.test`) states **which logical server the request targets**. HTTP/1.1 typically expresses it via `Host`; HTTP/2 and HTTP/3 use the `:authority` pseudo-header for standard requests.

A request illustrating how these roles combine:

```http
PATCH /v1/customers/c-12/orders/o-149?notify=true HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
If-Match: "order-v7"
Content-Type: application/merge-patch+json
Accept: application/json

{"deliveryNote":"Giao buổi sáng"}
```

This is a **representation of the key parts** for learning how to read requests: to transmit validly over HTTP/1.1, the client must frame the body properly, such as providing an accurate `Content-Length` or an appropriate framing mechanism. In practice, let the HTTP library handle that.

Reading semantically:

1. `PATCH` requests a partial modification.
2. The path selects a single order within a customer's context.
3. The query `notify=true` requests side behavior per the application contract.
4. `Authorization` carries credentials; the server must still check permission for that order.
5. `If-Match` is an update precondition preventing overwriting a changed version.
6. `Content-Type` specifies how to interpret the body; `Accept` states the desired response format.
7. The body describes the change to the order.

No HTTP rule guarantees that `notify` or `deliveryNote` are valid for every API: **choosing sensible placement must still go hand in hand with a documented endpoint contract**.

## 2. Decision workflow: ask about meaning before choosing syntax

Instead of asking “where is it easiest for the framework to read this parameter?”, ask in order:

1. **Is this resource-identifying information?** If yes, usually consider the path. For example, `orderId` in `/orders/{orderId}`.
2. **Is this a criterion for selecting, searching, filtering, sorting, or paginating results?** If yes, query is usually appropriate, especially for read requests that need shareable or cacheable URLs.
3. **Is this a property of the message/communication or a built-in HTTP condition?** If yes, use standard HTTP fields such as `Accept`, `Content-Type`, `If-Match`, `Authorization`.
4. **Is this a representation or dataset to be created, modified, or processed?** If yes, a body with an explicit media type and schema is usually the right choice.
5. **Is the data sensitive, long, deeply structured, or something to keep out of URLs?** Re-evaluate the placement; body or headers may be operationally preferable, while still requiring TLS, authorization checks, and redaction.
6. **Does that placement alter method, caching, retry, redirect, or proxy semantics?** Ensure intermediaries and clients interpret the intent accurately.

```mermaid
flowchart TD
    A[Analyze data semantics] --> B{Resource identification?}
    B -- Yes --> P[Path]
    B -- No --> C{Filter, search, pagination criteria?}
    C -- Yes --> Q[Query, if concise and safe to represent in URI]
    C -- No --> D{Metadata or protocol precondition?}
    D -- Yes --> H[HTTP field with matching semantics]
    D -- No --> E{Business data or representation to process?}
    E -- Yes --> O[Body with media type and schema]
    E -- Unclear --> F[Redefine endpoint contract]
    P --> Z[Verify security, caching, method, and compatibility]
    Q --> Z
    H --> Z
    O --> Z
```

This is a **directional decision tree**: an API may occasionally distinguish resources identified via query or use a request body for complex searches. Those cases remain valid when the contract is explicit, intentional, and accounts for cache/client impacts.

## 3. Path is for identifying resources, not holding every parameter

Consider an order management API:

```text
GET /v1/orders/o-149
GET /v1/customers/c-12/orders
GET /v1/customers/c-12/orders/o-149
```

These paths reflect **the object** or **collection of objects** targeted by the request. Path segments can be stable IDs or application-defined values; HTTP does not inherently know that `o-149` is an order code.

### 3.1. Does every ID belong in the path?

Not necessarily. Choose based on role:

| Data | Put in path when... | Put in query when... |
|---|---|---|
| `orderId` | Reading/modifying a specific order: `/orders/o-149`. | Searching for an order by optional criteria, or the API defines a search endpoint: `/orders?orderId=o-149`. |
| `customerId` | Resource scope is a customer's orders: `/customers/c-12/orders`. | Acting as a filter across all system orders: `/orders?customerId=c-12`. |
| `locale` | Translations are genuinely distinct resources by design: `/vi/docs/start`. | Language is a display option: `/docs/start?lang=vi`; `Accept-Language` can also be used. |
| `version` | Public API version routing: `/v1/orders`. | Application defines the version of a specific data record via query; semantics must be documented. |

When putting IDs in the path, **enforce authorization on those IDs**. Users can change `/orders/o-149` to `/orders/o-150`, so the path is **not** a security mechanism. Likewise, putting an ID in the body does not make the ID any more trustworthy.

### 3.2. Path is part of the target URI

A path like `/files/annual%20report.pdf` can be logged, bookmarked in a URL, and used in cache keys. `/`, `?`, `#`, spaces, or Unicode characters must be encoded **per URI component** before sending; never simply concatenate unchecked strings.

For instance, if a filename `a/b.txt` is treated as **a single ID**, the slash inside the ID must follow the API's URL rules. Different proxies or routers may decode `%2F` differently; therefore, do not assume `%2F` is always preserved identically across every layer. Use URL-safe IDs or verified routing rules to reduce ambiguity.

## 4. Query for result selection and read options

Example order list:

```http
GET /v1/orders?status=paid&sort=-createdAt&page=2&pageSize=20 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Here:

- Path `/v1/orders` identifies the order collection.
- `status=paid` filters the result set.
- `sort=-createdAt` requests sorting per application convention.
- `page=2&pageSize=20` requests a subset of the results.

This is the right choice when you want **linkable search results**, URL sharing, bookmarks, and caches to distinguish different target URIs.

### 4.1. There is no “universal key-value syntax” for every query

`?tag=java&tag=http` might be interpreted by an API as “has both tags,” “has either tag,” “take the last value,” or rejected. HTTP treats the query simply as a component of the target URI; `&`, `=`, and repeated-key handling usually come from framework conventions and application contracts.

```http
GET /search?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: search.example.test

```

In this example, `%2B` is a literal plus sign, `%20` is a space, and `%26` is `&` within the search data. Never put `GET /search?q=C++ & Java HTTP/1.1` on the wire: raw spaces break the request-line and `&` can be parsed as a query separator.

For data sent via `application/x-www-form-urlencoded`, `+` commonly represents a space; that rule **does not mean `+` in every URI component is a space**.

### 4.2. When search criteria become too complex

Sometimes a filter involves many condition groups, date ranges, long ID lists, and AND/OR logic:

```json
{
  "filters": {
    "status": ["paid", "shipped"],
    "createdAt": {"from": "2026-01-01", "to": "2026-06-30"},
    "customerIds": ["c-12", "c-18", "c-25"]
  },
  "sort": [{"field": "total", "direction": "desc"}],
  "pageSize": 50
}
```

There are at least two options:

| Option | Advantages | Trade-offs |
|---|---|---|
| `GET /orders?status=paid&...` | Bookmarkable URLs, easy to inspect request target, compatible with GET caching. | Long URIs, complex encoding, exposes parameters in URLs/logs; servers may limit request-target length. |
| `POST /orders/search` with JSON body | Easy to express complex structures, avoids stuffing data into URLs; clear schema. | `POST` is not safe/idempotent by default per method definition and is not cached like `GET` by many caches; must document read-only nature, retry, and application caching. |

**Do not choose a `GET` body to bypass URI limits**: HTTP defines no shared semantics for content in `GET`, and many clients, proxies, or servers do not support it interoperably. If an API requires complex queries, a dedicated `POST` search endpoint can be a better fit, with clear documentation of its non-mutating behavior and retry/cache policies.

Key distinction: `POST /orders/search` can be designed to **not modify business data**, yet **the `POST` method does not become safe or idempotent under HTTP defaults**. Clients must not infer retry guarantees solely from the word `search` in the path.

## 5. HTTP fields for protocol semantics, not a “catch-all drawer”

HTTP fields are used when data represents **metadata, conditions, or communication mechanisms**. Prefer fields defined by HTTP or interoperable standards instead of inventing custom headers that duplicate existing functions.

| Need | Appropriate HTTP field | Why not stuff arbitrarily into query/body? |
|---|---|---|
| Send credentials | `Authorization` or agreed auth mechanism | URLs can leak via logs/history; standard auth mechanisms keep layers consistent. |
| Request JSON response | `Accept: application/json` | This is **response** negotiation, not a resource property in the URL. |
| Describe submitted JSON | `Content-Type: application/json` | Parser must know the media type of **request content**. |
| Request Vietnamese response | `Accept-Language: vi` | This is a **language negotiation preference**; if locale is part of resource identity, path/query can also make sense. |
| Update only if ETag matches | `If-Match: "order-v7"` | Standard HTTP precondition with clear `412` semantics. |
| Revalidate cached representation | `If-None-Match: "order-v7"` | Conditional request, eligible for `304` on GET/HEAD. |
| Instruct cache to revalidate | `Cache-Control: no-cache` | Caches understand standard directives; `no-cache` does not mean “do not store.” |
| Distributed tracing | `traceparent` if supported | Operational metadata; not a criterion for finding an order. |

### 5.1. Distinguishing `Content-Type` from `Accept`

```http
POST /v1/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/pdf

{"reportId":"r-42"}
```

**`Content-Type`** describes the media type of the submitted body (JSON), while **`Accept`** describes the representation type the client wants in the response (PDF). If the endpoint does not support the request's media type, it can return `415 Unsupported Media Type`. If the response cannot satisfy the `Accept` constraint, it can return `406 Not Acceptable` per the server's negotiation policy.

Avoid inventing a header like `X-Response-Format: pdf` to replace `Accept` without a clear reason. Custom headers may be necessary for bespoke contracts, but they require documentation, limits, and consistent handling across components.

### 5.2. Update conditions should be preconditions, not a “version” query

```http
PATCH /v1/orders/o-149 HTTP/1.1
Host: api.example.test
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"note":"Đã xác nhận"}
```

The server checks the resource validator. If it has changed to another ETag, `If-Match` is no longer satisfied and the server typically returns `412 Precondition Failed` without applying the edit. This is a classic example of keeping **HTTP conditions** in headers while **update data** stays in the body.

Using `?expectedVersion=7` can also build a similar application mechanism, but clients, proxies, and HTTP libraries **do not automatically recognize** it as a standard precondition. If using a custom approach, you must document and implement it separately rather than expecting `If-Match` behavior automatically.

### 5.3. Headers have limits and are not an absolute vault for secrets

- Oversized headers can be blocked by proxies/servers, e.g., `431 Request Header Fields Too Large`.
- Field values must obey field syntax and must never allow unvalidated CR/LF injection to forge another field (*header injection*).
- `Authorization` and `Cookie` can still end up in logs/traces if misconfigured; apply redaction and protect connections with HTTPS.
- Client-supplied fields, including `X-Tenant-Id`, **do not prove identity or access permissions**. If tenant is indicated via a header, the server must still bind that value to the authenticated user/token.
- Do not arbitrarily repeat or merge headers. Multi-value rules depend on each individual field's definition.

## 6. Body for representations, operation sets, and structured data

When data is not merely for locating or describing the request, but is **the content to create, replace, update, or process**, the body is usually the best fit.

### 6.1. Creating an order

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":"c-12","items":[{"sku":"sku-7","quantity":2}]}
```

The path `/v1/orders` is the **order collection**; the body is a **proposal to create an order** with structured data. The server decides whether to accept creation after checking schema, inventory, pricing, and permissions. On success, it may return `201 Created` and a `Location` pointing to the new resource URI, per API contract.

Avoid dumping the entire order payload into a query like `?sku=sku-7&quantity=2&...` just because reading query parameters feels easier. That inflates URL length, poorly expresses nested structures, exposes data, and mixes resource identity with payload.

### 6.2. PUT replaces, PATCH modifies partially

`PUT /v1/orders/o-149` typically requests replacing the target resource's state with the submitted representation per endpoint contract. `PATCH /v1/orders/o-149` requests applying a partial-modification document. The two methods have different semantics; **both passing JSON bodies does not make them equivalent**.

```http
PATCH /v1/orders/o-149 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"deliveryNote":"Để trước cửa"}
```

In JSON Merge Patch, the body describes changes according to the rules of media type `application/merge-patch+json`; do not assume every JSON body with `PATCH` is JSON Merge Patch. Some APIs use `application/json-patch+json` with a list of JSON Patch operations, which has a different structure and semantics.

**Idempotency** is a method semantic property: `PUT` is defined as idempotent with respect to its intended effect; `PATCH` is not idempotent by default (though a specific patch document can have an idempotent effect); `POST` is not idempotent by default. Retries must still consider network errors, prior request state, and application rules.

### 6.3. Forms and files

The body is also the right place to send:

| Data | Common media type | Usage example |
|---|---|---|
| Simple forms | `application/x-www-form-urlencoded` | `name=Minh&city=Da+Nang` in the body per form rules. |
| Forms with files | `multipart/form-data` | Part `file` holds file data, part `description` holds text description. |
| Structured JSON | `application/json` | Line item lists, configurations, business objects. |
| Single binary file | `application/octet-stream` or specialized media type | Uploading images, reports, or binary payloads. |

Example upload command in a test environment:

```bash
curl -i \
  -F 'description=Bao cao thang' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/documents'
```

When using `curl -F`, the tool generates a boundary and an appropriate `Content-Type: multipart/form-data; boundary=...`; do not manually set a multipart header without a boundary. The server must still enforce file size limits, inspect content, and store safely. `./report.pdf` is a **hypothetical path** on the practice machine.

### 6.4. Do not treat the body as a way to bypass HTTP rules

Bodies have size limits, media types, framing, and schemas. HTTP/1.1 specifies rules for determining length via `Content-Length` or `Transfer-Encoding: chunked` in applicable cases. Never send both `Content-Length` and `Transfer-Encoding` in the same HTTP/1.1 request; conflicting parsers can cause severe transport errors. HTTP/2/3 use DATA frames and do not use HTTP/1.1 chunked transfer coding.

The body **is not automatically safer than the URL**: proxies, servers, or observability tools may still log content if misconfigured. Ensure TLS, size checks, parsers, schemas, and authorization are enforced. `Content-Length` measures **transmitted content bytes**, not displayed character count.

## 7. Impact of data placement on caching, redirects, and retries

A seemingly small choice like “move query to header for tidiness” can change how caches identify requests. Switching “GET to POST to send a JSON body” alters default retry and caching behavior.

### 7.1. Caches inspect target URI and variant-selecting headers

These two requests usually have different cache keys because their queries differ:

```http
GET /v1/products?page=1 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products?page=2 HTTP/1.1
Host: api.example.test

```

In HTTP caching, the primary key is typically based on **method and target URI**, along with applicable caching rules. The target URI includes scheme, authority, path, and query. If a cache strips queries, it can mix page 1 and page 2 results.

When switching language selection from `?lang=vi` to `Accept-Language: vi`, the target URI may **stay the same**. If the server chooses representations based on a header, the response may need `Vary: Accept-Language` so caches distinguish the variants:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=300
Vary: Accept-Language

```

This example illustrates only response headers without showing the body. **`Vary` is a response field**, not a query parameter. Cases involving personal data or responses dependent on `Authorization`/cookies require careful private cache policies, typically `private` or `no-store` as needed; never let a shared cache accidentally serve one user's data to another.

**Having a query does not automatically make a request “uncacheable”**: caching depends on method, status, cache-control directives, and implementation rules. Conversely, moving to a `POST` body does not make every HTTP cache automatically include the body in its cache key; do not assume standard caches distinguish two POSTs with the same target URI but different bodies.

### 7.2. Redirects preserve processing intent

When a server returns `Location` in a redirect response, the client may issue a **new** request to a different target URI. For `303 See Other`, clients typically issue `GET` to the indicated resource to fetch the result; for `307` and `308`, redirect semantics require preserving the method, and resending a body requires that the content be replayable. Thus, **putting a payload in the body and choosing a method** affect the ability to follow redirects properly.

If a request puts tokens in the query, redirect paths, logs, or shared URLs can expose sensitive data. Put credentials in appropriate headers over HTTPS and carefully manage credential forwarding across origins.

### 7.3. Retries depend on more than where data sits

Suppose a client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"customerId":"c-12","items":[{"sku":"sku-7","quantity":2}]}
```

If the connection drops before the client sees a response, **it cannot conclude the server did not create the order**. Resending the same request can create duplicate orders. Some APIs support an idempotency key in an HTTP field to handle retries:

```text
Idempotency-Key: order-request-8e73f
```

This header works **only if the server has an explicit deduplication contract and implementation**, covering scope, retention duration, mismatched-body handling, and replay responses. The header does not turn `POST` into a standard HTTP-idempotent method. For `PUT`, idempotent semantics aid retry assessment, yet clients must still consider preconditions, side effects, and API rules.

## 8. Safety and interoperability rules

### 8.1. Do not put secrets in the URL just for convenience

Avoid URLs like:

```text
https://api.example.test/v1/profile?access_token=secret-123
https://api.example.test/reset-password?password=newSecret
```

Even over HTTPS, URLs can appear in browser history, access logs, monitoring systems, operational copies, and shared links. In browser contexts, referrer policy governs when a URL may be sent via `Referer`. Use proper authentication mechanisms like `Authorization: Bearer ...` over HTTPS, and always configure **redaction** for sensitive headers and bodies. Certain flows legitimately use one-time URL tokens (such as email verification or signed URLs): constrain their scope, expiration, usage count, and leakage impact rather than assuming they are safe.

### 8.2. Header data is also untrusted input

Do not trust `X-Role: admin` or `X-Tenant-Id: t-1` from a client to grant privileges. If a reverse proxy supplies authentication metadata via headers, the backend must know **which proxies are trusted**, ensure the proxy strips spoofed headers sent by clients, and protect internal communication.

By the same principle, `Host` and `:authority` select the target, not prove user identity. `Origin` describes the request's source context (often related to CORS) and **does not replace** `Authorization`.

### 8.3. Know limits before deciding

| Case | Possible symptom | Lesson on data placement |
|---|---|---|
| Stuffing large JSON into URL | `414 URI Too Long` | Body fits large/complex structured payloads. |
| Stuffing thousands of parameters into headers | `431 Request Header Fields Too Large` | Headers carry metadata, not long data lists. |
| Sending oversized content | `413 Content Too Large` | Body has limits; consider chunked/segmented upload per application contract. |
| Declaring JSON but sending form | `415 Unsupported Media Type` or `400` | `Content-Type` must reflect content and a supported parser. |
| Sending overly restrictive `Accept` | `406 Not Acceptable` | `Accept` controls response representation selection. |
| ETag changed before update | `412 Precondition Failed` | Use `If-Match` according to semantics. |
| Valid JSON input violating business rules | `422 Unprocessable Content` or matching error code | Body must still be validated. |
| Calling resource with wrong host/path | `404`, `421`, or other routing error | Check authority, target URI, and proxy routing. |

Status codes only narrow down the cause. If DNS, TLS handshake, or the connection fails before receiving a response, there may be **no HTTP status code at all**. Examine the URL, request fields, content, response, and connection context together.

## 9. Hands-on example in Java Spring Boot

Spring MVC clearly illustrates the four locations via distinct annotations. The example below **demonstrates HTTP contracts and input binding**; `OrderService`, `OrderView`, and `OrderPatch` are application types you define yourself, and authentication/authorization must still be configured separately:

```java
@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    // Path selects resource collection; query handles filtering and pagination.
    @GetMapping
    List<OrderView> list(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "20") int pageSize) {
        return service.list(status, pageSize);
    }

    // Path identifies the order; If-Match guards updates;
    // body is the change document of the declared media type.
    @PatchMapping(
        path = "/{orderId}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<OrderView> patch(
            @PathVariable String orderId,
            @RequestHeader("If-Match") String etag,
            @RequestBody OrderPatch change) {
        return service.patch(orderId, etag, change);
    }
}
```

Roles of the annotations:

| Annotation | Data source | Semantics |
|---|---|---|
| `@PathVariable` | Variable in path | Resource identifier, such as `orderId`. |
| `@RequestParam` | Query parameter (in the GET example shown) | Filtering/pagination, can be optional with defaults. |
| `@RequestHeader` | HTTP field | Metadata, conditions, or communication details like `If-Match`. |
| `@RequestBody` | Request content | Payload to parse and validate per media type. |

In some cases, Spring MVC also binds form parameters via `@RequestParam`; do not equate an annotation with full wire semantics. **API semantics must derive from the HTTP contract before selecting annotations**. In this example, `service.patch` must properly verify the ETag and execute atomically to avoid race conditions; `@RequestHeader` only reads the value and **does not automatically enforce HTTP preconditions**.

Note that `@RequestBody OrderPatch` does not automatically make the body standard JSON Merge Patch: data types and patch application must follow `application/merge-patch+json` rules. If the API does not implement Merge Patch semantics, declare a media type and body contract that reflect reality.

### 9.1. Testing the locations with `curl`

These commands are only runnable if you have a test API at `http://localhost:8080` implementing the corresponding endpoints.

**Reading a list with query parameters:**

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  'http://localhost:8080/v1/orders?status=paid&pageSize=20'
```

**Updating an order using path + header + body:**

```bash
curl --http1.1 -i \
  -X PATCH \
  -H 'If-Match: "order-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"deliveryNote":"Giao buổi sáng"}' \
  'http://localhost:8080/v1/orders/o-149'
```

**Sending a complex search via body if the API defines a search endpoint:**

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"statuses":["paid","shipped"],"pageSize":50}' \
  'http://localhost:8080/v1/orders/search'
```

The last command defaults to `POST` because `curl --data-binary` chooses `POST` when no method is specified; it requires the backend to implement a separate `/search` endpoint, which is not automatically provided by the illustrative controller.

Logs and traces should show method, target URI, status, payload size, and necessary headers, **never recording tokens, cookies, or personal data**. With HTTP/2/3, method/authority/path are carried as pseudo-headers and content as DATA frames instead of an HTTP/1.1 text request-line; **the semantic design decisions remain identical**.

## 10. Scenario exercises and answers

### Exercise 1 — Filtering a list by status

An application wants to display page two of paid orders. Choose among:

- A: `GET /v1/orders/paid/page/2`
- B: `GET /v1/orders?status=paid&page=2`
- C: `POST /v1/orders` with body `{"status":"paid","page":2}`

**Answer:** **B** is the most natural choice when `paid` and `page` are simply filter/pagination criteria on the **order collection**. A can still be valid if the API models each filter/page as a distinct path resource, though it makes paths rigid as filters evolve. C easily confuses order creation with searching; if a complex search body is needed, define a dedicated endpoint such as `POST /v1/orders/search`.

### Exercise 2 — Choosing access token placement

A client sends `GET /profile?token=abc123`. Should the token be moved into the path `/profile/abc123` to avoid the query?

**Answer:** **No.** Both path and query are parts of the URL and can be logged or shared. For common bearer token schemes, use `Authorization: Bearer ...` over HTTPS; redact sensitive headers in logs and enforce server-side authorization. Header placement satisfies authentication semantics, **not** an automatic security shield.

### Exercise 3 — Choosing language via query or header

A documentation site supports Vietnamese and English. Should you use `?lang=vi` or `Accept-Language: vi`?

**Answer:** Either can be valid **depending on the contract**. Use `?lang=vi` when you want URLs to point directly to an explicit language variant for easy bookmarking/sharing. Use `Accept-Language` when language is a negotiated preference chosen by the server; cached responses should include `Vary: Accept-Language` when that header affects representation selection. A query parameter can override the header under documented rules.

### Exercise 4 — Updating when a record can change concurrently

A client reads an order with ETag `"order-v7"` and wants to update the delivery note without overwriting someone else's changes. Where do the ID, validator, note, and media type go?

**Answer:** ID in the path `/orders/o-149`; validator in `If-Match: "order-v7"`; new note in the body; appropriate media type in `Content-Type`. If the ETag differs, the server should reject the edit and typically return `412 Precondition Failed`.

### Exercise 5 — Search filter with over a hundred conditions

An API has huge filters and a client proposes sending JSON in a `GET` body to leverage GET reads. How should you handle this?

**Answer:** Content in `GET` has no shared semantics and risks incompatibility with proxies/clients. Consider compacting query syntax if still reasonable, or design `POST /search` taking a JSON body with an explicit contract covering its read-only semantics, caching, and retry rules. Do not assume POST will be cached or safely retried automatically.

### Exercise 6 — An “admin privilege” header

A client adds `X-Role: admin` to ask the API to return all orders. Should that value be trusted?

**Answer:** No. Client-sent headers are untrusted input. The server must authenticate identity and check permissions via tokens/sessions and policy; only trust authorization metadata injected by a trusted proxy when the entire network path, header stripping rules, and backend checks are properly designed.

### Exercise 7 — Debugging a cache bug

Two requests `GET /products?category=books` and `GET /products?category=games` mistakenly return the same list from a CDN. What should you inspect?

**Answer:** Check whether the CDN/proxy includes **the query in the target URI** when forming the cache key, along with query normalization rules and response cache directives. If variant selection uses headers like `Accept-Language`, inspect response `Vary`. Do not rush to move `category` into the body: that could break GET/standard caching without fixing the underlying misconfiguration.

## 11. Request design checklist before publishing an API

| Checklist question | Sign of a clear design |
|---|---|
| Is the target resource clear? | Path and authority identify the target, and method expresses the operation. |
| Are filters and options well defined? | Query parameters have clear types, defaults, and constraints; repeated keys are documented. |
| Do metadata fields use the right HTTP headers? | `Accept`, `Content-Type`, `Authorization`, `If-Match` serve their standard roles. |
| Does the body have the right type and schema? | Media type, structure, and validation are agreed upon; large payloads are not forced into URLs/headers. |
| Are sensitive data risks addressed? | Secrets are kept out of URLs; TLS, authorization, and log redaction are enforced. |
| Do caches distinguish variants properly? | Target URI, `Vary`, and cache directives reflect data affecting responses. |
| Do retries/redirects preserve intent? | Method, idempotency/preconditions, and body replayability are accounted for. |
| Do proxies and HTTP/2/3 interpret consistently? | Authority, path/query, fields, and body retain exact semantics across hops. |

## Key Takeaways

**Choosing where data goes is a protocol design decision**, not just coding convenience: **path** identifies the target, **query** expresses criteria/options, **HTTP fields** carry metadata and communication preconditions, and **body** carries data to process. Method, authority, and authentication policies form the context in which the server interprets all these parts.

When multiple valid designs exist, carefully evaluate **URL sharing, caching, data exposure, size limits, client/proxy compatibility, retryability, and schema clarity**. A clean HTTP contract keeps the request–response system semantically sound across HTTP/1.1, HTTP/2, and HTTP/3.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: methods, fields, content, conditional requests, status codes); RFC 9111 (*HTTP Caching*); RFC 9112 (*HTTP/1.1*); RFC 3986 (*URI Generic Syntax*); RFC 7396 (*JSON Merge Patch*); RFC 6902 (*JSON Patch*); RFC 7578 (*multipart/form-data*); RFC 9113 (*HTTP/2*) and RFC 9114 (*HTTP/3*).
