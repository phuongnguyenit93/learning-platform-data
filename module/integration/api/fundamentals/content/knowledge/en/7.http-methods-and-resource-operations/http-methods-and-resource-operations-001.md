# GET and Read Requests That Cause No Business State Change

## 1. GET in the Communication Contract Between Systems

When a sales application needs to display product names and prices from a catalog management system, or a shipping application needs to check an order's status from an order management system, both sides must agree on **how to request data** and **what will happen when the request is sent**. HTTP provides the **GET** method for the purpose of retrieving a representation of a resource.

For example, an integrated system can call:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The API responds with the current product data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-p_204-v7"

{
  "id": "p_204",
  "name": "Insulated Bottle 500 ml",
  "price": 249000,
  "currency": "VND",
  "available": true
}
```

Here, the contract does not only specify the path and JSON structure; it also implicitly commits that viewing a product **does not place an order, charge money, change inventory, or edit product information**. This behavioral commitment is the foundation enabling integrated systems to retry requests when network failures occur, cache responses when appropriate, and display links to resources without causing unintended business effects.

After this lesson, learners can:

- Explain the meaning of GET, **safety** (*safe*), and **idempotency** (*idempotent*) in HTTP.
- Design paths, query parameters, responses, and status codes for resource-reading APIs.
- Distinguish reading from actions that alter business state, even when both look like "just opening a URL."
- Evaluate when to use caching, conditional requests, pagination, and access control.
- Detect unsafe GET implementations in an integrated system.

## 2. Core Semantics: Requesting to Read, Not Requesting to Modify

According to HTTP semantics, GET requests that the server transfer the current representation of the target resource. A resource can be a product, an order, a list of products, an existing report, or a data view computed by the server. A resource does not necessarily correspond to a single row in a database.

The most important property of GET is **safe**: the client does not request and does not expect the operation to change the business state of the system. "Safe" is a commitment about the **intent and semantics of the operation**, not an assertion that the server writes absolutely zero bytes.

Examples of side effects that are usually acceptable when handling GET:

- Writing access logs, *traces*, and response-time metrics.
- Incrementing technical counters for traffic observation or cache warming.
- Executing read queries, computing aggregated data, and checking view permissions.

Those effects are not the business goal the client is requesting. Conversely, if GET reduces inventory, creates an order, marks an invoice as paid, sends a confirmation email, or updates a state with business value, the endpoint has violated GET's safety semantics. Caution is needed with "view counts": if view counts are purely telemetry, it may be appropriate; if each view determines billing, benefit limits, or a state used by the business, GET can cause a business effect and needs to be redesigned.

### How is safe different from idempotent?

A method is **idempotent** when multiple identical requests have the same intended effect on server state as a single request. Because reading has no requested business-modifying effect, **GET is both safe and idempotent**.

| Property | Question to Answer | Meaning for GET |
|---|---|---|
| Safe | Does the client request a change to business state? | No. GET is used to read a resource. |
| Idempotent | Does sending the same request once or multiple times change the resulting effect on state? | No business-modifying effect is requested, regardless of how many times it is called. |
| Cacheable | Can the response be stored and reused according to HTTP rules? | GET is suitable for caching, but **not every GET response is cached**. |

Do not misunderstand idempotent as "every call always returns the exact same JSON." If the warehouse updates the price from 249,000 VND to 259,000 VND via another activity, two GET calls to the same URL may receive two different prices. GET is still idempotent because **the two reads themselves do not request a price change**.

Among familiar methods, GET and HEAD are safe; PUT and DELETE are defined as idempotent but not safe because they request modifying a resource; POST and PATCH are not guaranteed idempotent by default in HTTP. Choosing a method must be based on the **requested behavior**, not on whether the operation is easy to program as a URL.

## 3. Identifying Resources and Designing Read URLs

The URL identifies a resource or collection of resources; GET indicates that the operation to perform on that target is reading. Design usually uses nouns for resources, path parameters for identifiers, and query strings for selecting the representation or result set.

| Business Requirement | Proposed GET | Content Read |
|---|---|---|
| View a product | `GET /v1/products/p_204` | Representation of product `p_204` |
| List products | `GET /v1/products` | A set of products |
| Filter by category | `GET /v1/products?category=bottles` | Products belonging to the specified category |
| View an order | `GET /v1/orders/o_1045` | The order that the caller is authorized to view |
| View order line items | `GET /v1/orders/o_1045/items` | Set of items in the order |
| Read delivery status | `GET /v1/shipments/s_901/status` | Current status representation |

URL naming choices should be **stable, clear, and free of embedded modification commands**. Paths such as `/v1/orders/o_1045/cancel`, `/v1/payments/pay_42/capture`, or `/v1/users/u_12/activate` express actions. They should not run over GET if the call changes state.

### Query parameters for filtering, searching, sorting, and pagination

A collection endpoint often needs mechanisms to narrow down the returned data:

```http
GET /v1/products?category=bottles&available=true&sort=price:asc&limit=20&cursor=eyJpZCI6InBfMTk5In0 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The example above only illustrates a cursor-based pagination contract; the `cursor` string is issued by the API and the client must treat it as an opaque value, not construct it or interpret internal data from it. A response might be:

```json
{
  "items": [
    { "id": "p_204", "name": "Insulated Bottle 500 ml", "price": 249000 },
    { "id": "p_207", "name": "Insulated Bottle 750 ml", "price": 319000 }
  ],
  "page": {
    "limit": 20,
    "nextCursor": "eyJpZCI6InBfMjA3In0",
    "hasMore": true
  }
}
```

For two systems to integrate accurately, the contract must specify:

1. **Names, types, and defaults** of filters (`available=true`, `limit=20`), valid value ranges, and how unsupported parameters are handled.
2. **Sorting rules**, especially a stable tie-breaker key such as `id` when multiple products share the same price, to avoid skipping or duplicating items across pages.
3. **Pagination style** (`offset`/`limit` or `cursor`/`limit`), page size limits, and the meaning of `nextCursor`.
4. **Meaning of empty values, no results, and missing fields**. A valid empty list usually returns `200 OK` with `items: []`, rather than defaulting to a `404` error.
5. **URL encoding conventions**: special characters, spaces, and `&` inside values must be properly percent-encoded; avoid manually concatenating URL strings from user data.

Cursor pagination helps read large datasets, but does not by itself guarantee a consistent snapshot if data changes while browsing. If the business requires a point-in-time data snapshot, the API needs to publish a dedicated snapshot mechanism or version marker.

### Should you send a JSON body in GET?

In HTTP, the body content of a GET request **has no generally defined semantics**, and some intermediaries or libraries may reject or handle it differently. Therefore, pass ordinary filters in the URL and avoid relying on GET with a request body as a general integration contract. When a query is too complex or long, you can design a dedicated search endpoint using POST with a request body, while clearly publishing the semantics, retry behavior, and caching of that endpoint. Do not assume POST is guaranteed safe or idempotent by HTTP just because the current logic mainly reads data.

## 4. Structure of GET Requests and Responses

A read request typically consists of a URL, headers describing the desired data format, and authentication credentials if the resource is protected:

```http
GET /v1/orders/o_1045 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

The server authenticates and checks **permission on order `o_1045` itself**, and only then provides the representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store

{
  "id": "o_1045",
  "status": "PROCESSING",
  "totalAmount": 568000,
  "currency": "VND",
  "updatedAt": "2026-11-20T08:30:00Z"
}
```

The fields `status`, `totalAmount`, and `updatedAt` are **returned data**; GET here does not transition the order status to `PROCESSING`. The response only reflects the information the system manages at the time the request is served. `Cache-Control: private, no-store` is a conservative choice for an example of sensitive order data; actual caching policies must be based on sensitivity and API performance needs.

Some headers to distinguish:

| Component | Role | Integration Notes |
|---|---|---|
| `Accept` (request) | Representation type the client accepts | For example `application/json`; the server may return `406` when content negotiation cannot be satisfied. |
| `Authorization` (request) | Authentication credentials | Do not place access tokens in the URL or query string. |
| `Content-Type` (response) | Actual media type sent | Client checks before parsing JSON. |
| `Cache-Control` (response) | Directives for caches | Can use `no-store`, `private`, `max-age` depending on data characteristics. |
| `ETag` / `Last-Modified` (response) | Information for checking changes | Used in conditional read requests. |
| `Vary` (response) | Request headers that affect representation selection | Important when a cache serves multiple representations/languages. |

### What does the HTTP status reflect?

Status codes are part of the contract; clients should not merely check "whether there is a JSON body."

| Status | Typical GET Scenario | Client Handling |
|---|---|---|
| `200 OK` | Read succeeded, resource representation or list present | Parse according to the agreed schema. |
| `206 Partial Content` | Server fulfills a partial content request using `Range` | Used when range requests are supported by contract; normal JSON pagination is not automatically `206`. |
| `304 Not Modified` | Conditional request and representation has not changed | Reuse the cached copy; a `304` response carries no representation response body. |
| `400 Bad Request` | Parameter has wrong type, limit, or syntax | Fix the request; avoid retrying verbatim. |
| `401 Unauthorized` | Missing or invalid authentication credentials | Perform appropriate authentication/refresh flow. |
| `403 Forbidden` | Identity is known but lacks access permission | Do not automatically retry by default. |
| `404 Not Found` | Resource does not exist or API intentionally hides its existence | Do not assume for certain that the resource was deleted. |
| `406 Not Acceptable` | Cannot provide a representation matching `Accept` | Check request format. |
| `429 Too Many Requests` | Rate limit exceeded | Respect `Retry-After` if present; reduce request frequency. |
| `500` / `503` | Server error or service unavailable | Retry with limits and backoff when appropriate. |

For consistent error handling, the API should standardize on a schema, for example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-query",
  "title": "Invalid query parameter",
  "status": 400,
  "detail": "limit must be between 1 and 100",
  "instance": "/v1/products"
}
```

The example uses the **Problem Details** (`application/problem+json`) structure; this is a standardized option for error information, and not every API is required to use this exact schema. Avoid returning raw stack traces, SQL, or sensitive data in public error messages.

## 5. Design Consequences of GET's Safety

GET can appear in many flows outside the "View" button a developer originally imagines. Browsers, crawlers, link checkers, proxy caches, and prefetch mechanisms can access the URL; integrated clients can resend GET on timeout. Therefore, **any GET URL must be safe even when accessed automatically multiple times**.

Consider a flawed design:

```http
GET /v1/orders/o_1045/cancel HTTP/1.1
Host: api.example.test
```

Suppose this request transitions the order status to `CANCELLED`. A URL scanner or an accidental retry could cancel the order. A more appropriate design is to send an operation request with state-changing semantics, such as:

```http
POST /v1/orders/o_1045/cancellation-requests HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "reason": "CUSTOMER_REQUEST"
}
```

This POST endpoint represents a request to create a cancellation request; the API needs to define states and a duplicate-prevention mechanism if the client might retry after a timeout, such as an idempotency key for the appropriate business operation.

Similar cases:

| Scenario | More Appropriate Representation | Why |
|---|---|---|
| `GET /v1/invoices/inv_5/pay` charges money | `POST /v1/payments` | Charging money is a state-changing action. |
| `GET /v1/alerts/a_9/mark-read` updates read status | `PATCH /v1/alerts/a_9` | Marking as read can affect user business state. |
| `GET /v1/users/u_7/send-welcome-email` sends email | `POST /v1/users/u_7/welcome-messages` | Sending a notification creates an external side effect. |
| `GET /v1/reports/r_3` reads an already available report | Keep GET | Reading or downloading an existing report is the proper purpose. |
| `GET /v1/reports/generate` creates a new data export job | `POST /v1/report-jobs` then `GET /v1/report-jobs/{id}` to view results | Creating a job changes operational state and incurs processing cost. |

Note that having a verb in the path name is not enough by itself to conclude wrong behavior; what decides is the **actual side-effect contract**. Similarly, GET does not "become valid" just because the secondary result is an HTML page or a `302` code: if the server recorded a payment command before redirecting, the violation still exists.

## 6. Caching and Conditional GET

For frequently read data, caching helps reduce latency, reduce load on the origin system, and increase resilience for integrated clients. However, the fact that GET can be cached at the protocol level **does not mean** every response should be stored or reused by clients. HTTP status, cache headers, and data sensitivity must be coordinated.

### Example: checking product version with ETag

First, the client receives:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-p_204-v7"

{"id":"p_204","name":"Insulated Bottle 500 ml","price":249000}
```

When needing to check again later, the client sends a **conditional GET**:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "product-p_204-v7"
```

If the selected representation still matches the ETag above, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

The client keeps its cached representation of that resource and updates cache metadata according to HTTP rules. If the product has changed, the server returns `200 OK` with the new JSON and new ETag. Conditional requests can save bandwidth; they do not always mean avoiding server-side processing.

`Last-Modified` combined with `If-Modified-Since` is a way to check by modification time; `ETag` is often useful when a more exact representation version identifier is needed. The system needs to implement validators consistently with the returned data.

### Cache policies depend on data and caller

- **Public catalog** that changes infrequently: can choose `Cache-Control: public, max-age=60` or a duration matching data freshness requirements.
- **Orders containing personal data**: can choose `Cache-Control: private, no-store` so caches do not store it; do not apply a public cache policy by default.
- **Representations depending on language or other headers**: provide appropriate `Vary`, such as `Vary: Accept-Language`, so caches do not mix variants.
- **Identity-dependent content**: separate access permissions and cached copies according to the authentication contract; be especially careful with shared caches and the `Authorization` header.

Caching always poses a trade-off between **freshness** and **performance**. In systems with rapidly changing prices/inventory, a temporarily cached product page may be appropriate for display, but the order confirmation step must still re-verify price and inventory at the system responsible for recording the transaction. Do not treat GET data just read as an immutable transactional guarantee.

## 7. Security and Reliability of GET in Integration

### Reading does not mean public

GET still requires authentication and authorization like any data-access operation. For example, customer `customer_a` calls `GET /v1/orders/o_1045`: the API must check whether that customer has permission for this specific order, not just check that the access token is valid. This is **resource object-level** access control.

Practical principles:

1. Use HTTPS to protect data and credentials in transit.
2. Send tokens in appropriate headers; do not put tokens, passwords, or secrets in the query string: URLs can be recorded in logs, history, tracking tools, or caches.
3. Limit data in the response according to permissions and contract needs; avoid returning internal fields and expecting the frontend to hide them.
4. Validate parameter types, values, lengths, and maximum `limit` to avoid expensive queries or uncontrolled filtering.
5. Enforce rate limits and monitor `429` errors, especially when multiple clients read a hot resource simultaneously.

### Retries and timeouts

Because GET is safe/idempotent by contract, clients can **consider retrying** after transient network errors. However, infinite retries can amplify incidents; set timeouts, maximum attempts, exponential backoff, and jitter, while respecting `Retry-After` when provided by the API. Do not automatically retry authentication errors or parameter errors the same way as infrastructure errors.

Another issue is **data consistency**. If the API reads from an unsynchronized replica, GET may return stale state for some time even though each call is HTTP-compliant. The integration contract should clearly state freshness requirements: whether eventual consistency is acceptable, the maximum lag if any, and when clients need to read from a source with stronger guarantees. GET semantics do not by themselves guarantee linearizability or instantaneous data.

### Schema and compatibility

For an API used by multiple systems, representation structure must be published and kept stable: field types, currency units, timestamps (for example ISO 8601), status names, nullability, and required fields. When evolving an API, adding optional fields is usually more compatible than renaming or changing the type of fields in use; clients should avoid depending on the order of JSON properties. URL versioning such as `/v1/...` can help manage major changes, but does not replace maintaining a clear contract and deprecation policy.

## 8. Process for Choosing GET in an API Design

```mermaid
flowchart TD
    A[Client needs to perform an operation] --> B{Is the goal to read a resource representation?}
    B -- No --> C[Design a write operation using an appropriate method]
    B -- Yes --> D{Does the request cause a business state change?}
    D -- Yes --> C
    D -- No --> E[Design GET and resource URI]
    E --> F[Specify schema, query, access permissions, and status codes]
    F --> G[Specify cache, freshness, pagination, and retry]
    G --> H[Verify with repeated-call tests and automated access]
```

In an API contract review session, the implementation team can use the following questions:

- After GET succeeds, is any business record, balance, inventory, processing state, or notification changed due to this request itself?
- If a proxy, crawler, or client calls the same URL multiple times, will any unintended business action occur?
- Does the same URL have a clear meaning as a resource/collection, and are query parameters fully defined?
- What status codes can callers receive, is the error body consistent, and how does the API handle an empty list?
- Can the data be cached, cached under whose permissions, and how fresh must the data be?
- When results are too large or the system temporarily fails, do clients have pagination, timeouts, and bounded retries?

## 9. Applied Exercise: Order Management System

An online store connects its customer care application with the order service. The development team proposes four endpoints:

```text
A. GET  /v1/orders/o_1045
B. GET  /v1/orders?status=PROCESSING&limit=50
C. GET  /v1/orders/o_1045/mark-delivered
D. GET  /v1/orders/o_1045/events
```

**Evaluate:** which requests are suitable for GET, and which need redesign? What clauses must be added so the customer care application uses them safely?

**Suggested answers:**

- **A** is suitable if it only returns the order representation; must enforce per-order view permission, define returned fields, `401`/`403`/`404` errors, and required freshness.
- **B** is suitable if it only filters and reads a list; must define `status` values, `limit` cap, ordering, pagination, and empty-set handling.
- **C** is unsuitable if calling it sets the shipping status to `DELIVERED`. A dedicated update operation can be used, such as `PATCH /v1/orders/o_1045` with state-change content and business-rule checks; if this is a confirmation with its own history, `POST /v1/orders/o_1045/delivery-confirmations` can be considered.
- **D** is suitable if reading existing event history. If the name "events" is used to emit a new event, the design must be changed to match write behavior.

When testing, do not only check the returned data: record the order state before and after one or more GET requests. Observed business data must remain unchanged when no other actor intervenes. Also test access control between two customers, responses when `status` is invalid, the last page, transient errors, and cache headers to ensure the contract is fully upheld.

## 10. Key Takeaways

**GET expresses the intent to read a resource's representation, without requesting changes to business state.** Safety makes GET suitable for links, automated access, and prefetching; idempotency provides the basis for controlled retries; caching and conditional GET can help save resources when policy permits. A good GET contract also needs to define URIs, queries, schemas, error codes, authorization, data freshness, and compatibility. Any action such as paying, cancelling an order, sending a notification, or creating a job must be designed with appropriate state-changing semantics.

**Technical references:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (GET method, safe, idempotent, conditional requests, and status codes); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caching mechanisms and policies); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (error structure).
