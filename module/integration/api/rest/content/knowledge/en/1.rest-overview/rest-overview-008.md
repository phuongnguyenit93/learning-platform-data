# Strengths, Costs, and Limits of REST

## Lesson Objectives

In the **Overview** chapter of the **INTEGRATION_API_REST** module, this lesson helps you evaluate REST as an architectural choice with specific applicability conditions, benefits, and costs.

After this lesson, you should be able to:

- Explain why resource-oriented interfaces and proper use of HTTP can make system integration easier.
- Identify the work that still must be designed manually: data contracts, pagination, caching, idempotency, security, error handling, and testing.
- Analyze costs in terms of request count, latency, data volume, and operations.
- Recognize problems requiring supplementary asynchronous mechanisms, real-time communication, or a different interface style.
- Propose an approach suited to the situation, rather than picking REST simply out of habit with controllers returning JSON.

Examples revolve around a sales system and can be implemented in Java/Spring or equivalent technology. Numbers in the lesson are assumptions for analysis, not benchmark results.

## 1. What must be evaluated when choosing REST?

A good API must serve client needs while remaining evolvable and operable over the long term. The question is not just "is REST easy to write?" but also:

1. Which resources do clients need to read or modify?
2. How many round trips does each screen or task require?
3. How stale can data be permitted to become?
4. Can requests be retried, and what consequences do retries cause?
5. Do multiple actors update the same resource concurrently?
6. Does the business flow complete immediately or span multiple systems?
7. Who uses the API, and who is permitted to view or edit each piece of data?
8. To what extent can client and server upgrade independently?

REST provides architectural constraints, including stateless, cache, and uniform interface. When implemented over HTTP, systems can utilize HTTP methods, status codes, headers, and intermediary mechanisms.

These elements provide a solid foundation. They do not automatically resolve every data, business, or distributed-systems decision.

| Characteristic | Potential benefit | Accompanying conditions and costs |
| --- | --- | --- |
| Clearly identified resources | Clients get stable, understandable access points | Must choose appropriate resource boundaries and contracts |
| Uniform HTTP interface | Reuses method, status, and header semantics | Must apply them consistently, avoiding conflicting custom conventions |
| Stateless interaction | Easier to distribute requests across instances | Each request needs sufficient context; shared data and state still must be managed |
| Cacheable responses | Reduces load and latency when data can be reused | Must define freshness, access rights, response variants, and invalidation/update handling |
| Representation exchange | Clients are less coupled to internal storage structures | Must design DTOs, schemas, and contract evolution |
| Multi-layer traversal | Favorable for proxies, gateways, and load balancers | Increases configuration, observability, and cross-layer error-handling requirements |

Not every API labeled REST achieves the benefits in this table. For example, an API that always returns `200` even for errors or uses `GET` to write data undermines the ability to leverage HTTP semantics.

## 2. Strength: an interface easily shared across diverse clients

### 2.1. Clients do not have to use the same language as the server

A Java/Spring application can expose an API to browsers, mobile apps, integration jobs, or a service written in another language.

For example, reading an order:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The client needs to understand the HTTP and data contract, not whether the server uses JPA, JDBC, or how data is persisted.

This decoupling supports internal change. The server can change storage mechanisms while preserving the behavior promised to clients.

The corresponding cost is that the public contract must be treated as a maintainable product. A small change in Java code can still be a breaking change for clients, such as renaming a JSON field or changing the meaning of an order status.

### 2.2. Uniform semantics help humans and tools understand the system

When `GET` is used for reading and `404` expresses resource not found per contract, clients can reuse familiar handling patterns.

Likewise, cache headers, error codes, URIs, and trace info help testing, monitoring, or proxy tools handle requests more consistently.

However, HTTP does not prescribe the entire application contract:

- Pagination parameter names and page-result structures still need to be defined.
- Error formats and business error codes still need agreement.
- The meanings of `PENDING`, `CONFIRMED`, or `CANCELLED` belong to the business domain.
- Each caller's permissions on each resource still must be checked.

Using the same HTTP protocol does not mean APIs automatically understand each other's data.

### 2.3. Ability to leverage intermediary components

A system can place gateways, reverse proxies, or load balancers in front of API processing instances. Using an HTTP interface with proper semantics enables these layers to operate without clients knowing all backend details.

In return, errors can originate in many places: client, gateway, application, or dependent services. Correlation IDs or proper tracing mechanisms are needed to follow a request across layers.

A gateway also does not replace full business authorization. After authenticating the caller, the application still needs to determine whether that user is allowed to view a specific order.

## 3. Conditional strength: statelessness supports scaling

With stateless interaction, each request carries enough information for the server to process it without having to remember an implicit client conversation from a prior request.

This reduces the need to pin a client to the same application instance:

~~~text
Client
   |
Load balancer
   |-------------------|
Instance A          Instance B
   |-------------------|
  Shared data and infrastructure
~~~

If A is unavailable, another request can route to B, provided B can access the shared data and enforce the same contract.

Yet stateless does not mean:

- No database is needed.
- Orders, carts, or drafts do not need management.
- Connection, CPU, or memory limits vanish.
- Concurrency errors do not happen.
- Adding application instances automatically increases throughput proportionally.

For instance, if both A and B wait on an overloaded database, adding instances may only increase connection counts and contention.

Validating tokens, access permissions, rate limits, or idempotency keys may also require shared data. That data does not automatically make interactions lose statelessness; evaluate whether the system depends on private conversational state to interpret requests.

When evaluating scalability, locate actual bottlenecks: queries, connections, locks, downstream dependencies, response sizes, or processing cost, rather than merely counting controllers.

## 4. Cost: designing and maintaining data contracts

### 4.1. A resource is not a copy of a database table

An order detail screen may need:

- Order ID and status.
- Total amount and currency.
- Customer display name.
- Shipping summary.

This information may come from multiple tables or services. An API is not required to split responses strictly along storage boundaries.

Returning persistence entities directly invites problems such as exposing internal fields, oversized payloads, lazy-loading relationship dependencies, or coupling clients to the database model.

Designing dedicated DTOs and representations controls the contract, though it adds mapping, access-check, and testing work.

### 4.2. Independent deployment must be protected by compatibility

A contract must clearly state:

- Which fields are required, and which can be absent or accept `null`.
- Types and value ranges of each field.
- How dates/times, currencies, and quantities are represented.
- Error structures and error code meanings.
- How pagination, filtering, and sorting work.
- Behavior when a resource does not exist or the caller lacks permission.
- Policy toward new values or fields.

Do not assume adding a field or an enum value is always safe. Clients with strict decoders, tight schema validation, or enum handlers lacking fallback branches can still break.

OpenAPI helps describe and share contracts, but does not guarantee implementation matches documentation or clients stay truly compatible. Combine it with change processes and suitable testing.

REST does not mandate a single versioning strategy. Placing versions in URIs, headers, or media types each carries distinct operational and compatibility costs. Before introducing a new version, determine which changes truly break the contract and how long old clients are supported.

## 5. Practical limits: request count, latency, and data volume

### 5.1. A clean interface can still generate many round trips

Suppose an order detail page needs three pieces of data:

1. `GET /orders/42` returns order details and related IDs.
2. `GET /customers/15` returns customer display name.
3. `GET /shipments/811` returns shipping details.

After the first request, the remaining two requests can be independent of each other.

Suppose each request has:

- Network round-trip time: 70 ms.
- Server processing time: 15 ms.
- Ignoring initial connection setup, body transfer, contention, and other costs.

Then:

| Execution strategy | Estimate under assumptions |
|---|---|
| Call all three requests sequentially | `3 × (70 + 15) = 255 ms` |
| Call the first request, then call the other two in parallel | `85 + max(85, 85) = 170 ms` |

This is only a cost model, not a performance guarantee. It shows the need to distinguish **request count** from **dependent sequential round trips**.

Sending multiple requests concurrently does not remove data dependencies. The client still must learn the customer ID and shipment ID before constructing the latter two requests.

### 5.2. Representations can be designed around usage needs

One option is to provide:

~~~http
GET /orders/42/summary HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

~~~json
{
  "id": 42,
  "status": "CONFIRMED",
  "totalAmount": 250000,
  "currency": "VND",
  "customerDisplayName": "Customer A",
  "shipmentStatus": "IN_TRANSIT"
}
~~~

Such a composite representation can still be designed around resources. REST does not require one table per endpoint, nor that a response contain data from only one source.

The benefit is clients receive needed data in fewer round trips. Costs shift to the server:

- Aggregating data from multiple sources.
- Defining policy when one source is unavailable.
- Avoiding proliferating representations that differ only slightly.
- Checking permissions for every piece of data merged into the response.
- Defining consistency expectations across data parts.

Moving aggregation into a gateway or a backend-for-frontend does not make internal requests disappear. Measure both end-to-end latency and load placed on downstream systems.

### 5.3. Over-fetching and under-fetching are common design trade-offs

**Over-fetching** occurs when a response carries more data than the client needs. For example, an orders list downloads detailed processing history for every order.

**Under-fetching** occurs when a response lacks needed data, forcing the client to issue extra requests.

These costs can be reduced by:

- Designing list responses differently from detail responses.
- Paginating with bounded page sizes.
- Allowing controlled field selection or related-data expansion under contract.
- Providing composite representations for common use cases.
- Using batch operations when the problem truly requires them and partial errors are clearly defined.

Each technique adds complexity. For example, free-form field selection increases response variants, affecting caching, queries, and authorization testing.

Pagination also does not automatically guarantee a consistent snapshot of changing data. If products are added or deleted between page fetches, sort order and pagination mechanics must handle potential duplicates or skipped items.

## 6. Caching: big benefits paired with freshness and authorization problems

A validly reused response can reduce application requests, cut queries, and shorten response times.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "order-42-v7"

{
  "id": 42,
  "status": "CONFIRMED"
}
~~~

In the example:

- `private` prevents shared caches from storing the response; private caches may store it under applicable conditions.
- `max-age=30` sets a 30-second freshness window under this policy.
- `ETag` is the representation validator, usable to revalidate instead of retransmitting the full body.

When revalidating:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
If-None-Match: "order-42-v7"
~~~

If the representation still matches the validator, the server can return `304 Not Modified` without a body, allowing the cache to reuse the stored representation under HTTP rules.

Revalidation reduces transferred bytes, though it still incurs network round trips and server validation checks. If the server must run an expensive query just to compute the validator, actual load savings must be evaluated carefully.

Questions to answer when designing caching:

1. How stale is data permitted to be?
2. Does the response depend on caller identity or permissions?
3. Does the response vary by language, media type, or other headers?
4. When data updates, how are related cached copies handled?
5. After a write, must users immediately see the new state?

If a response varies by a header like `Accept-Language`, cache policy must distinguish variants, e.g., via an appropriate `Vary` header. For personal data, keying a shared cache solely on URL can leak information.

Also distinguish:

- `no-cache`: the response may be stored, but must be successfully revalidated before reuse per applicable rules.
- `no-store`: directive prohibiting storing the corresponding request/response in caches within the directive's scope.

Not every endpoint suits caching, and REST does not demand every response be cached. The right policy may be disallowing storage for specific data.

## 7. Retries and concurrent updates: HTTP provides tools, applications must implement them

### 7.1. Idempotency does not appear automatically when using REST

Consider order creation:

~~~text
1. Client sends POST /orders.
2. Server saves the order successfully.
3. Connection drops before the client receives the response.
4. Client does not know the outcome and resends the request.
~~~

If the server processes the retry as a new request, two orders may be created. A client timeout only shows the client did not receive an outcome within the wait window; it does not prove the server did not execute the operation.

An API can define an idempotency key mechanism:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-attempt-7d4f

{
  "cartId": 91
}
~~~

The header here is part of a contract the API must define and implement; sending the header alone does not create duplicate prevention.

The server must also specify:

- Which caller and operation scope the key applies to.
- How long the key persists.
- How two concurrent requests using the same key are handled.
- How the same key with a different payload is rejected.
- Which result or error is stored for replay on subsequent retries.
- Whether recording the key and executing business effects are sufficiently atomic within the needed scope.

If the operation also calls an external payment system, a key at the order-creation API does not automatically prevent the payment side from charging twice. Design must span all boundaries with business side effects.

Methods with idempotent semantics like `PUT` and `DELETE` help reason about retries, yet the application must properly enforce those semantics and clients still need appropriate timeout, retry, and limit policies.

### 7.2. REST does not automatically prevent lost updates

Two staff members may both read version 7 of an order. The first updates first; the second submits stale data afterward and accidentally overwrites the newer change.

One control mechanism is conditional updates:

~~~http
PUT /orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "order-42-v7"

{
  "status": "CONFIRMED",
  "deliveryNote": "Deliver during business hours"
}
~~~

This example assumes the body matches a representation-replacement contract of a `PUT` endpoint; an API editing only partial data may need a suitable `PATCH` contract.

If the current representation no longer matches the validator, the server can return `412 Precondition Failed`.

To prevent lost updates, the version check and write step must be protected against concurrent races, such as via optimistic locking or appropriate atomic storage operations. Checking first and writing unprotected later still leaves a race window.

This is necessary implementation work; resource-oriented URIs alone do not solve the problem.

## 8. Limits: long-running flows and real-time communication

### 8.1. Long-running work does not have to hold a request open

Exporting a large report can take many minutes. Holding a connection open for the entire job risks timeouts and ties up resources.

The job can be represented as a resource:

~~~http
POST /export-jobs HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "reportType": "MONTHLY_ORDERS",
  "month": "2026-10"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /export-jobs/81
Content-Type: application/json

{
  "id": 81,
  "status": "QUEUED",
  "statusUrl": "/export-jobs/81"
}
~~~

In this illustrative contract, `Location` points to the job-tracking resource. The client can read that resource to check status.

`202 Accepted` indicates the request was accepted for processing, not asserting the job will ultimately succeed. The API must further define statuses, error reporting, result retention windows, and cancellation if supported.

New costs include managing queues, workers, status persistence, and result polling. If many clients poll at high frequency, status checks can become significant load.

Callbacks or event mechanisms can be added when appropriate, though they require solving duplicate delivery, sender authentication, retries, and ordering.

### 8.2. Continuous interaction has different needs from request-based resource reads

A screen viewing an order occasionally fits request/response well. An application needing continuous updates or low-latency bidirectional exchange adds requirements around connection lifecycles and data streams.

HTTP and related technologies can support streaming; do not conclude that a system using REST cannot have live updates.

However, a standard set of resource read/write endpoints alone does not fully solve:

- Pushing new information to clients when state changes.
- Maintaining or recovering connections.
- Resuming from the last received position.
- Throttling send and processing rates (backpressure).
- Fanning out events to many clients.

Depending on communication direction, consider SSE, WebSockets, or a supplementary messaging mechanism. The system can still use REST for resource management and another mechanism for distributing updates.

## 9. Limits: data consistency and distributed transactions

An ordering flow may involve:

~~~text
Create order → reserve stock → payment → delivery
~~~

Steps may be managed by multiple services and databases. Every service having a REST API does not turn the entire chain into an atomic transaction.

For instance, payment succeeds but updating the order fails. Decisions are required:

- Which steps will the system retry?
- What status does the user see while out of sync?
- When must refunds or inventory releases occur?
- How are duplicate events detected and handled?
- How is reconciliation performed when states diverge across systems?

This is a distributed transaction and business-process problem. Compensation mechanisms, durable messaging, reconciliation, or other coordination patterns may be needed depending on requirements.

Do not label eventual consistency as a mandatory property of REST. A REST API can still execute strongly consistent transactions within a single data store. Limits appear when consistency demands cross boundaries the system cannot enforce atomically.

## 10. Security, testing, and operational costs

REST does not automatically supply authentication or authorization policies. HTTPS protects data in transit via its mechanisms, yet does not replace application-level permission checks.

For example, a validly logged-in user calls:

~~~http
GET /orders/43 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

The server must still verify whether that user has permission to read order 43. You cannot simply check that the token is valid and return any order whose ID is passed in.

Beyond core functionality, a real API needs budget for:

| Area | Typical work |
| --- | --- |
| Authentication & authorization | Identity verification, resource permissions, and field-level permissions |
| Input controls | Body size limits, page size limits, type and domain validation |
| Error handling | Proper HTTP codes, stable error codes, avoiding stack trace and internal leaks |
| Contract testing | Verifying methods, URIs, statuses, headers, schemas, and compatibility |
| Behavioral testing | Verifying permissions, retries, update conflicts, and partial failures |
| Observability | Percentile latencies, error rates, throughput, tracing, and resource usage |
| Lifecycle management | Documentation, contract changes, deprecation, and client migration support |

When logging, do not log raw tokens or full personal data merely for debugging convenience. Observability must be designed alongside data protection.

These costs do not exist solely in REST. Switching to another API style usually shifts implementation details rather than eliminating security, compatibility, or operational needs.

## 11. Applying with Java/Spring: do not measure by controller line count

In Java/Spring, `@GetMapping` or returning JSON is often quite short. Quality is decided in the contract, business layer, and data access design.

An example composite representation can be declared as:

~~~java
public record OrderSummary(
    long id,
    String status,
    long totalAmount,
    String currency,
    String customerDisplayName,
    String shipmentStatus
) {
}
~~~

This is an illustrative DTO in Java supporting `record`. Under the example contract, `totalAmount` is an integer amount in VND and `currency` is `"VND"`; do not assume the same representation fits all currencies and calculations.

Behind this DTO, the development team still needs to decide:

- Whether queries fetch all required data without causing N+1 queries.
- Whether the customer's name may be exposed to the caller.
- If shipping info is temporarily unavailable, whether to return an error or a clearly defined missing-data state.
- Whether the whole summary can be cached and for how long.
- Whether changing the DTO affects legacy clients.

Two forms of N+1 must be distinguished:

1. The client makes one request for a list and then calls each resource individually for extra data.
2. The server handles one request yet runs an extra query per element due to relationship-loading behavior.

Reducing client requests does not guarantee reducing server queries. When optimizing, measure both sides and preserve authorization checks.

A small exercise can compare separate data fetches against a summary endpoint, measuring request counts, query counts, response sizes, and latency when one source slows down. Measurements provide the real basis for choosing an implementation for that scenario.

## 12. Choosing communication styles by need

| Situation | Appropriate role for REST over HTTP | Additional considerations |
| --- | --- | --- |
| Product and order management API for diverse clients | Stable resources and contracts are usually a good starting point | Pagination, permissions, compatibility, and errors |
| Read-heavy catalog data tolerating bounded staleness | Can leverage caching and validators | Freshness, updates, and variant separation |
| Screen needing multiple related pieces of data | Can use composite representations or controlled expansion | Round trips, query load, and contract complexity |
| Long-running report export job | REST manages job and result resources | Workers, status persistence, polling, or notifications |
| Continuous live updates | REST manages underlying data, optionally paired with an update channel | Connection lifecycle, stream resumption, and rate throttling |
| Clients needing flexible selection over varied related shapes | Weigh costs of dedicated endpoints and representation options | Can compare with GraphQL, while evaluating authorization and query complexity limits |
| Internal communication with specialized calls, types, or streaming | Can use REST if it meets measurable targets | Can compare with gRPC or messaging; include tooling and operational costs |

This table does not crown a single technology winner for every situation. A system can combine multiple communication styles as long as boundaries, responsibilities, and contracts are clear.

## 13. Self-check

### Questions

1. A stateless API has three application instances yet still slows down as load rises. Can we conclude REST cannot scale?
2. A page requires three requests. Is it always valid to calculate latency as three times a single request's latency?
3. A client times out after sending `POST /orders`. Why can immediately resending create a duplicate order?
4. Does `Cache-Control: no-cache` mean forbidding storing the response?
5. Two clients update the same order concurrently. Is using `PUT` alone enough to prevent lost updates?
6. A summary response merges data from three services. Can we guarantee the data was always read at the exact same point in time?
7. An API returns `202 Accepted` for a report export job. Does that guarantee the report will be created successfully?
8. Does providing JSON-returning endpoints and an OpenAPI file eliminate the need for compatibility and authorization tests?

### Suggested answers

1. Not yet. Measure bottlenecks such as database, connections, queries, or dependent services. Statelessness aids request distribution but does not erase shared limits.
2. No. Examine which requests depend on data from a prior request and which can run concurrently.
3. The server may have already created the order while the response was lost. An idempotency mechanism with well-defined scope and concurrency handling is required.
4. No. `no-cache` requires revalidation before reuse per applicable rules; `no-store` is the directive forbidding cache storage.
5. No. Idempotency differs from concurrency control. Mechanisms like version preconditions and atomic check-and-write are needed.
6. No. Aggregating into one response does not automatically create a consistent snapshot across multiple data sources.
7. No. It reports acceptance for processing; the final outcome must be tracked and can fail.
8. No. Documentation and data format do not prove the implementation follows the contract, enforces permissions, or avoids breaking clients.

When defending a decision to use REST, state the expected benefits, conditions required to achieve them, and costs to accept. For example: "Use order resources with a stable HTTP contract for multi-client integration; add a summary representation to reduce screen round trips; design idempotency for creation and versioning for updates; split long-running work into job resources." Such a concrete decision can be implemented, tested, and evaluated with metrics.
