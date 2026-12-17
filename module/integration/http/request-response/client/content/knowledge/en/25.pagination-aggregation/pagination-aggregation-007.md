# Preventing the N+1 Pattern and Evaluating Batch APIs

## 1. The Problem: One Page of Data Triggers Dozens or Hundreds of HTTP Calls

In the **Pagination and Aggregation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, we design reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, and testing abnormal network conditions. When aggregating multiple services to return a single page of data, a common design flaw is the **N+1 request pattern**.

Suppose your application's endpoint returns a list of orders along with shipping statuses:

~~~http
GET /api/orders?pageSize=50&cursor=...
Authorization: Bearer <redacted>
~~~

The application calls the Order service to fetch 50 orders, then calls Shipping **individually for each order**:

~~~text
1 GET /orders?pageSize=50
+ 50 GET /shipping/status/{orderId}
= 51 outbound HTTP requests for one page of 50 orders.
~~~

When a user paginates through 20 pages, the application can generate over 1,000 HTTP calls just to display shipping statuses.

Worse still, if each order also calls Product and Customer per item, total request volume explodes across dependency layers. This is **HTTP N+1**—analogous to SQL N+1 queries, except happening over the network, incurring TCP/TLS overhead, connection pool pressure, DNS, response parsing, rate limits, and retries.

### 1.1. Lesson Objectives

After this lesson, learners can:

1. Identify N+1 patterns from code, traces, outbound call counts, and dependency graphs.
2. Estimate request/latency costs when aggregating a multi-element page.
3. Compare per-ID endpoints, batch endpoints, embedding/expansion, materialized read models, and caching.
4. Design batch contracts with ID limits, deduplication, ordering, per-item errors, and tenant isolation.
5. Combine **pagination** with **batching** without loading the entire dataset into memory.
6. Implement appropriately using JDK HttpClient, Spring RestClient, and WebClient.
7. Apply bounded concurrency, backpressure, connection-pool limits, retry budgets, and overall deadlines.
8. Distinguish reducing HTTP fan-out on the client from N+1 SQL still hiding inside the server.
9. Test partial failures, duplicate/missing IDs, page drift, 429/503, and abnormal network scenarios.
10. Observe fan-out, outbound requests per page, p95/p99, and aggregated data quality.

### 1.2. Terminology

- **Parent**: a record in the main list, such as an order.
- **Enrichment**: an additional field fetched from another service, such as shipping status.
- **Fan-out**: one upstream request spawning multiple downstream requests.
- **N+1**: one list call plus N supplementary calls corresponding to N elements.
- **Batch API**: an HTTP request accepting multiple IDs or operations.
- **Pagination**: reading a result set page by page, usually via cursor or offset.
- **Aggregation**: combining data from multiple upstreams into a single output contract.
- **Bulkhead**: bounding resources/concurrency for a dependency to avoid cascading system failure.

## 2. How HTTP N+1 Happens

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Order API / Aggregator
    participant O as Order Service
    participant S as Shipping Service
    U->>A: GET /orders?pageSize=5
    A->>O: GET /orders?pageSize=5
    O-->>A: [o1, o2, o3, o4, o5]
    loop Each order
        A->>S: GET /shipping/status/{orderId}
        S-->>A: Status for one order
    end
    A-->>U: 5 orders + 5 statuses
~~~

With 5 items, this may go unnoticed. With 200 items per page and hundreds of requests/second, the downstream easily overloads.

### 2.1. Java Anti-Pattern

~~~java
List<Order> orders = orderClient.fetchPage(pageSize, cursor);

List<OrderView> views = new ArrayList<>();
for (Order order : orders) {
    // One network round-trip PER order:
    Shipment shipment = shippingClient.getShipment(order.id());

    views.add(new OrderView(
            order.id(),
            order.customerName(),
            shipment.status()));
}
~~~

The issue is not the `for` loop itself. The issue is **performing I/O inside a per-record loop**, executing that network path on every page request.

### 2.2. N+1 Hidden Inside Mappers or Lazy Properties

~~~java
return orders.stream()
        .map(order -> new OrderView(
                order.id(),
                order.total(),
                shipmentResolver.resolve(order.id())))
        .toList();
~~~

If `shipmentResolver.resolve` performs an HTTP GET, that `map` call is also N+1. Abstractions such as GraphQL field resolvers, mappers, template helpers, gateway facades, or reactive `flatMap` can conceal network calls.

### 2.3. Operational Symptoms

- Outbound request count scales nearly linearly with returned item count.
- A 10-item page is fast, while a 100-item page is dramatically slower.
- Rate limits from downstream even when inbound traffic is modest.
- Connection pool pending/acquire waits rise per page.
- Traces contain dozens of child HTTP spans with the same host and URI template.
- A small aggregation operation generates many timeouts, retries, and log lines.
- Aggregate success rate drops as the number of subrequests grows.

**Do not label something "N+1" solely because it makes multiple HTTP calls.** Multiple parallel calls can be justified when the upstream lacks batching, per-item data differs, or some requests are cached. Measure actual costs, fan-out, and contracts.

## 3. Cost Model: Request Count, Latency, and Throughput

Let:

- N = number of records on a page.
- B = maximum batch size.
- L = average latency of one downstream request (illustrative only).
- C = maximum concurrent calls allowed on the client.
- P = number of pages read by a workflow.

Network call counts:

\[
R_{\mathrm{individual}}=1+N
\]

\[
R_{\mathrm{batch}}=1+\left\lceil\frac{N}{B}\right\rceil
\]

Across P pages of the same size:

\[
R_{\mathrm{individual,total}}=P(1+N)
\]

\[
R_{\mathrm{batch,total}}=P\left(1+\left\lceil\frac{N}{B}\right\rceil\right)
\]

These formulas assume one list request per page and no HTTP cache hits, retries, or extra token requests. In production, **actual attempts** can be higher.

### 3.1. Quantitative Example

A page has 100 orders, and the batch service accepts at most 25 IDs:

| Approach | List Calls | Enrichment Calls | Total Calls/Page |
| --- | ---: | ---: | ---: |
| Sequential per-item | 1 | 100 | 101 |
| Per-item up to 10 concurrent | 1 | 100 | 101 |
| Batch 25 IDs/call | 1 | 4 | 5 |
| Embed shipping status in list response | 1 | 0 | 1 |

**Concurrency does not reduce request count**; it only reduces page wait time by increasing concurrent pressure on downstream. Batching reduces round-trips, yet the upstream batch endpoint still performs the business work; it does not automatically reduce CPU or SQL queries if the server implementation is poor.

### 3.2. Estimating Duration and Tail Latency

With N sequential calls:

\[
T_{\mathrm{sequential}}\approx T_{\mathrm{list}}+\sum_{i=1}^{N}T_i
\]

With bounded parallelism C, a rough estimate assuming independent and fairly uniform calls:

\[
T_{\mathrm{parallel}}\gtrsim T_{\mathrm{list}}+
\left\lceil\frac{N}{C}\right\rceil L
\]

With K batch calls:

\[
T_{\mathrm{batch}}\approx T_{\mathrm{list}}+
\sum_{j=1}^{K}T_{\mathrm{batch},j}
\]

if sequential, or governed by the max/tail of K calls if run with bounded parallelism. Never substitute `L` unconditionally for `T_batch` because a batch can take longer CPU/DB time than a single-item request.

### 3.3. Error Amplification

If each independent subrequest succeeds with probability p, the probability that **all N** subrequests succeed is approximately:

\[
P(\mathrm{all\ succeed})=p^N
\]

For p = 0.999:

| Subrequests | Probability All Succeed (Independent Model) |
| ---: | ---: |
| 1 | 99.9% |
| 10 | ~99.0% |
| 100 | ~90.5% |
| 500 | ~60.6% |

This is an illustrative model and does not predict production accurately because failures may be correlated across upstream/network. Still, it shows why an **"if one subcall fails, the whole page fails"** strategy becomes fragile under large fan-out.

## 4. Ways to Mitigate N+1: You Do Not Always Need a New Batch Endpoint

| Approach | Principle | When Appropriate | Trade-Offs |
| --- | --- | --- | --- |
| Embed/expand | List endpoint includes related fields directly | Same domain/service owns the data | Larger payloads, tighter coupling |
| Batch API | Send multiple IDs in one request | Upstream supports bulk lookups | Complex contract, partial failures |
| Bounded fan-out | Keep calling per ID but cap concurrency | Upstream API cannot be changed | Request count stays the same |
| Read-through cache | Avoid re-fetching repeated IDs | Data sufficiently stable, clear scope | Freshness, invalidation |
| Materialized read model | Pre-assemble state on writes/events | Read-heavy dashboards, async updates acceptable | Eventual consistency, operational pipeline |
| Backend-for-Frontend aggregation | Response contract tailored to a screen | Multiple clients need a unified view | Load on aggregator |
| Change query shape | Fetch only truly needed fields | Original response is bloated | Must verify new contract |
| Smaller page size | Reduce N per request | UX and upstream pagination permit | More page requests |

An architectural solution often combines **pagination + batching + controlled caching + bounded concurrency**.

### 4.1. Do Not Invisibly Shift N+1 from HTTP to SQL

The server supports `POST /shipping/status:batchGet`, yet internally runs:

~~~java
for (String id : requestedIds) {
    database.findShipmentByOrderId(id);  // 1 query / ID
}
~~~

The client drops from 100 HTTP calls to 1, while the server still runs 100 DB queries, potentially holding connection pools/transactions longer. A proper batch API should be benchmarked and query-optimized (e.g., `WHERE order_id IN (...)`, repository bulk lookups, chunked DB parameters), while preserving per-item authorization.

## 5. Weighing Batch vs. Per-Item: Decision Table

| Question | Batch Helps When... | Be Cautious When... |
| --- | --- | --- |
| Is N large? | Dozens/hundreds of IDs per page | Only 1–3 IDs, high cache hit rate |
| Does upstream have an official batch API? | Defines max items, errors, and clear semantics | API lacks one, forcing custom gateway work |
| How big is each response? | Small/medium metadata per ID | Large binary payloads needing separate streaming |
| Concurrency/quotas? | One call carries many items within reasonable quota cost | Vendor meters quota per item or enforces tight payload caps |
| Partial failure? | Clear per-item results and error codes | Only returns 500 for the whole batch |
| Data freshness? | Snapshot/merged view is acceptable | Each ID needs distinct freshness/transactions |
| Duplicate IDs? | Dedup reduces queries | Each occurrence requires a separate side effect |
| Authentication? | All IDs share principal/scope | IDs span multiple tenants/scopes |
| Operation semantics? | Pure bulk **read** or idempotent contract | Bulk writes with hard-to-roll-back side effects |
| Caching? | Server supports batch cache lookups | Per-ID HTTP GET caching is more effective |

No HTTP standard automatically defines a "batch endpoint": paths like `/batch`, `:batchGet`, or GraphQL/DataLoader are **application conventions** that must be published in the API contract.

## 6. Two Batch API Styles

### 6.1. GET with Multiple IDs

~~~http
GET /v1/shipping/status?orderId=o-17&orderId=o-18&orderId=o-19 HTTP/1.1
Host: shipping.partner.example
Accept: application/json
~~~

Advantages: retrieval via GET, friendly to HTTP caching and observability when API and cache keys align. Drawbacks: long URLs, gateway/proxy query-parameter limits, logs may capture sensitive IDs, and ordering/duplicate params need a clear contract.

Never invent a GET body carrying a JSON list of IDs; RFC 9110 defines no general semantics for GET content, and many intermediaries reject it.

### 6.2. POST for Batch Lookup

~~~http
POST /v1/shipping/status:batchGet HTTP/1.1
Host: shipping.partner.example
Content-Type: application/json
Accept: application/json

{"orderIds":["o-17","o-18","o-19"]}
~~~

Advantages: clean JSON request, independent of URL length limits, easy to add selectors/filters. Drawbacks: even though this is a **business read-only** operation, POST **is not assumed idempotent or cacheable like GET** by HTTP transports and generic retry libraries. The contract must state it is a side-effect-free bulk read, define retry safety, size limits, timeouts, and separate caching policies.

### 6.3. A Useful Response Shape

~~~json
{
  "results": [
    {"orderId":"o-17","status":"OK","shipment":{"state":"IN_TRANSIT"}},
    {"orderId":"o-18","status":"NOT_FOUND","shipment":null},
    {"orderId":"o-19","status":"OK","shipment":{"state":"DELIVERED"}}
  ],
  "snapshotVersion":"shipments-2478"
}
~~~

The response contract must define:

- Which IDs were requested and which actually yielded results.
- Per-item statuses: OK, NOT_FOUND, FORBIDDEN (if safe to disclose), TEMPORARY_ERROR.
- Whether the `results` array order is guaranteed.
- How duplicate IDs in the input are handled.
- Whether a consistent snapshot/version/timestamp applies.
- Max IDs, max bytes, and deadline.
- Authentication/authorization **per ID**, not only for the endpoint.
- How HTTP-level 400/401/403/429/5xx differ from per-item errors.

**Do not default to HTTP 207 Multi-Status for every batch.** 207 originates from WebDAV; if your application chooses it, define the JSON body contract clearly. HTTP 200 with per-item statuses is also valid as long as transport and business failures are not masked.

## 7. A Small Batch Request Can Still Be Dangerous

A single request with 5,000 IDs can:

- Exceed payload or gateway limits.
- Consume excessive server memory, CPU, or connections.
- Trigger huge SQL `IN` clauses and long locks/transactions.
- Exceed time budgets and force the client to retry **the whole batch**.
- Produce huge responses where parsers retain large objects on the heap.
- Exhaust vendor quotas even though HTTP call count is just 1.
- Cause resource contention across tenants.

**Batch size is an operational and contractual boundary**, not "bigger is always better."

### 7.1. Choosing an Initial Batch Size

Suppose a page has 100 IDs and max batch B=25:

~~~text
Page 100 IDs
    ├─ Batch 1: IDs 1–25
    ├─ Batch 2: IDs 26–50
    ├─ Batch 3: IDs 51–75
    └─ Batch 4: IDs 76–100
~~~

Start from the vendor-specified max size and measure latency/p95, payload bytes, error/retry rates, and request counts. If the server caps at 100 IDs yet enforces a 64 KiB request body limit, **both item count and byte size** must be enforced.

### 7.2. Never Mix Security Contexts

Never combine tenant A's and tenant B's IDs into one batch carrying tenant A's token, even if doing so cuts HTTP calls. Batching must occur only within **the same authentication/audience/tenant/trust context**. If multiple users share an aggregator, caches and deduplication must also partition by permissions.

## 8. Chunking, Deduplicating, and Restoring Result Order

An input page may contain duplicate IDs:

~~~text
[o-17, o-18, o-17, o-19, o-18]
~~~

For **bulk reads** by ID, you can send only:

~~~text
[o-17, o-18, o-19]
~~~

and then map results back to **each occurrence** in the output. If the use case is a side-effecting bulk write, deduplication is not automatically valid because two occurrences may represent two distinct business operations.

### 8.1. Safe Chunking Function for Bounded Input

~~~java
import java.util.ArrayList;
import java.util.List;

public static <T> List<List<T>> partition(
        List<T> items, int batchSize) {

    if (batchSize < 1) {
        throw new IllegalArgumentException(
                "batchSize must be positive");
    }

    List<List<T>> batches = new ArrayList<>();

    for (int start = 0; start < items.size(); start += batchSize) {
        int end = Math.min(start + batchSize, items.size());
        batches.add(List.copyOf(items.subList(start, end)));
    }

    return List.copyOf(batches);
}
~~~

This function targets **a single size-bounded page**; never pass 10 million IDs and materialize all chunks in RAM. For massive datasets, use lazy batches, page-level streaming, and backpressure.

### 8.2. Map by ID Instead of Trusting Response Order

The client should not assume result at index i corresponds to requested ID at index i unless guaranteed by contract. Prefer:

~~~java
Map<String, ShipmentResult> byOrderId = new HashMap<>();
for (ShipmentResult result : response.results()) {
    String id = result.orderId();
    if (!requestedIds.contains(id)) {
        throw new IllegalStateException(
                "Unexpected ID in batch response");
    }
    if (byOrderId.putIfAbsent(id, result) != null) {
        throw new IllegalStateException(
                "Duplicate ID in batch response");
    }
}
~~~

Then iterate over the original order list to preserve ordering, populate duplicate occurrences, and flag missing results. `ShipmentResult` and `response.results()` are illustrative application-defined DTOs.

### 8.3. A Missing Result Is Not "Shipment DELIVERED by Default"

If order o-18 is absent from the response, distinguish:

- `NOT_FOUND` explicitly declared by upstream.
- Upstream dropped an ID outside contract.
- Partial error with an explicit reason.
- Request truncated/timed out making the batch response untrustworthy.
- ID unauthorized for the current principal.

Never convert these into `"OK"` or quantity `0`, as fabricated values lead to wrong business decisions.

## 9. Batching with Pagination: One Page Is a Practical Unit of Work

A workflow can:

1. Fetch one page of orders of size P.
2. Extract IDs needing enrichment.
3. Deduplicate; split into chunks of size B.
4. Call the batch API with bounded concurrency C.
5. Validate results and merge in original order.
6. Return one page response with `nextCursor` and metadata.
7. Fetch the next page only when the consumer requests it.

~~~mermaid
flowchart TD
    A["GET page Order Service"] --> B["Validate pageSize/cursor"]
    B --> C["Extract IDs from this page"]
    C --> D["Deduplicate IDs within auth scope"]
    D --> E["Chunk IDs with maxItems/maxBytes"]
    E --> F["Call Shipping batch API with bounded concurrency"]
    F --> G["Validate per-item status and returned IDs"]
    G --> H["Merge into original order and preserve pagination cursor"]
    H --> I["Return page + nextCursor + partial/error policy"]
    I --> J{"Caller requests next page?"}
    J -- "Yes" --> A
    J -- "No" --> K["Stop, release resources"]
~~~

### 9.1. Why Not Collect All Pages First and Batch Afterward?

If a report has 100,000 orders, loading every page into memory before batching breaks pagination, increases time-to-first-result, and complicates cancellation. Do not write:

~~~java
// Anti-pattern: load all pages into memory.
List<Order> everyOrder = new ArrayList<>();
while (cursor != null) {
    Page<Order> page = fetchPage(cursor);
    everyOrder.addAll(page.items());
    cursor = page.nextCursor();
}
// Only now call enrichment for 100,000 IDs.
~~~

Process page by page, or use a small sliding window of pages if throughput truly demands it and memory/consistency budgets are clear.

### 9.2. Cursor and Offset

| Mechanism | Advantages | Risks |
| --- | --- | --- |
| Offset + limit | Easy to debug and jump pages | When data is added/deleted, can skip/duplicate; high offsets are costly |
| Cursor/keyset | More stable with defined ordering | Cursor is opaque; must handle expiry/scope |
| Snapshot token | Can ensure multiple pages share data version if supported by upstream | Needs TTL, storage, and consistency contract |
| Page number + total count | Suits traditional UIs | Count can be stale or expensive |

Batching does not fix offset-induced page drift. Achieving consistent aggregation across pages and upstreams requires snapshot contracts or clearly documented eventual consistency.

### 9.3. Pagination Stop Traps

Do not infer `items.size() < pageSize` means end of pages if the API returns an explicit `nextCursor`. Do not assume `totalCount` is fixed if upstream continuously mutates. Enforce:

- Stop when `nextCursor == null` per contract.
- Cap `maxPages`, total items, and wall-clock deadline.
- Detect repeating/non-progressing cursors to prevent infinite loops.
- Never resend a cursor belonging to another tenant; cursors are opaque and can contain sensitive state.

## 10. Batch Contracts: HTTP Statuses vs. Per-Item Errors

A batch endpoint must distinguish **HTTP request status** from **individual ID outcomes**. Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {"orderId":"o-17","outcome":"OK","state":"IN_TRANSIT"},
    {"orderId":"o-18","outcome":"NOT_FOUND","state":null},
    {"orderId":"o-19","outcome":"TEMPORARY_ERROR","state":null}
  ]
}
~~~

HTTP 200 indicates **the batch request was processed per contract**, not that every item succeeded. Never check only `response.statusCode() == 200` and assign `state="DELIVERED"` across the board.

| Error Level | Example | Client Action |
| --- | --- | --- |
| Transport | DNS, TLS, timeout | May retry whole batch if read-safe and deadline remains |
| HTTP 400 | Bad JSON or invalid size | Do not retry blindly; fix request |
| HTTP 401/403 | Bad token/permissions | Never switch to another tenant's credentials |
| HTTP 429 | Rate limit | `Retry-After`, rate budget |
| HTTP 503 | Upstream overloaded | Backoff/jitter, max attempts |
| Item OK | Shipment found | Use value |
| Item NOT_FOUND | No shipment exists | Render explicit not-found state |
| Item TEMPORARY_ERROR | Single lookup transient failure | Selective retry if allowed by contract |
| Missing item | Result absent from response | Contract error or explicit partial per protocol |
| Duplicate/unrequested item | Wrong IDs in response | Do not merge blindly; reject/alert |

### 10.1. All-or-Nothing or Partial?

**Strict response:** fail the whole page when any required field is unavailable; suitable for finance or authorization.

**Best effort:** return available items with `partial=true` and per-item errors; suitable for auxiliary UIs. Never convert `NOT_FOUND` or `TEMPORARY_ERROR` into a default `"OK"` value.

**Cached fallback:** use only when cached entries are fresh enough and match the security scope. Stale cache entries must never bypass authorization.

**Deferred enrichment:** return the parent list first and load secondary statuses via another request or background job. Improves initial latency at the cost of UI/API complexity.

### 10.2. Is HTTP 207 Necessary?

`207 Multi-Status` comes from WebDAV (RFC 4918). A custom JSON batch API does not have to use 207; returning 200 with per-item statuses is a valid contract when documented. Pick a consistent status and body shape, and never assume HTTP clients automatically understand per-item errors.

## 11. Spring RestClient: Chunked Batch Calls and ID Merging

Assume Shipping Service exposes `POST /v1/shipments:batchGet` (read-only), capped at 25 IDs. Illustrative Java 17 DTOs:

~~~java
record Order(String id, String customerName) {}
record OrderPage(List<Order> items, String nextCursor) {}

record ShippingBatchRequest(List<String> orderIds) {}
record ShippingItem(
        String orderId, String outcome, String state) {}
record ShippingBatchResponse(List<ShippingItem> results) {}

record OrderView(
        String id, String customerName,
        String shippingOutcome, String shippingState) {}
record OrderViewPage(
        List<OrderView> items, String nextCursor) {}
~~~

Gateway code complete for the synchronous flow, while timeouts, retries, caching, and error mapping are configured at the client layer:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class OrderViewGateway {
    private final RestClient orderClient;
    private final RestClient shippingClient;

    public OrderViewGateway(
            RestClient orderClient,
            RestClient shippingClient) {
        this.orderClient = orderClient;
        this.shippingClient = shippingClient;
    }

    public OrderViewPage getPage(String cursor, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid limit");
        }

        OrderPage page = orderClient.get()
                .uri(builder -> builder.path("/v1/orders")
                        .queryParam("limit", limit)
                        .queryParamIfPresent(
                                "cursor", Optional.ofNullable(cursor))
                        .build())
                .retrieve()
                .body(OrderPage.class);

        if (page == null || page.items() == null ||
                page.items().size() > limit) {
            throw new IllegalStateException("Invalid Order page");
        }

        LinkedHashSet<String> unique = new LinkedHashSet<>();
        for (Order row : page.items()) {
            if (row == null || row.id() == null ||
                    !row.id().matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IllegalStateException("Invalid order ID");
            }
            unique.add(row.id());
        }

        List<String> ids = List.copyOf(unique);
        Map<String, ShippingItem> byId = new HashMap<>();

        for (List<String> chunk : partition(ids, 25)) {
            ShippingBatchResponse response =
                    shippingClient.post()
                            .uri("/v1/shipments:batchGet")
                            .contentType(
                                    MediaType.APPLICATION_JSON)
                            .body(new ShippingBatchRequest(chunk))
                            .retrieve()
                            .body(ShippingBatchResponse.class);

            if (response == null ||
                    response.results() == null) {
                throw new IllegalStateException(
                        "Missing Shipping batch response");
            }

            Set<String> requested = new HashSet<>(chunk);
            for (ShippingItem item : response.results()) {
                if (item == null || item.orderId() == null ||
                        !requested.contains(item.orderId())) {
                    throw new IllegalStateException(
                            "Unexpected returned ID");
                }
                if (item.outcome() == null ||
                        !Set.of("OK", "NOT_FOUND",
                                "TEMPORARY_ERROR")
                                .contains(item.outcome())) {
                    throw new IllegalStateException(
                            "Unknown item outcome");
                }
                if (byId.putIfAbsent(
                        item.orderId(), item) != null) {
                    throw new IllegalStateException(
                            "Duplicate returned ID");
                }
            }
        }

        if (byId.size() != ids.size()) {
            throw new IllegalStateException(
                    "Incomplete batch response");
        }

        List<OrderView> merged = new ArrayList<>();
        for (Order row : page.items()) {
            ShippingItem shipment = byId.get(row.id());
            merged.add(new OrderView(
                    row.id(), row.customerName(),
                    shipment.outcome(), shipment.state()));
        }

        return new OrderViewPage(
                List.copyOf(merged), page.nextCursor());
    }

    private static <T> List<List<T>> partition(
            List<T> values, int size) {
        List<List<T>> result = new ArrayList<>();
        for (int i = 0; i < values.size(); i += size) {
            result.add(List.copyOf(values.subList(
                    i, Math.min(i + size, values.size()))));
        }
        return result;
    }
}
~~~

### 11.1. Why Does This Eliminate HTTP-Layer N+1?

A 100-order page triggers at most four calls to Shipping (25 IDs/batch), instead of 100 calls. `LinkedHashSet` removes duplicate IDs while preserving first-seen order; when constructing views, iterating over **the original `page.items()`** preserves ordering and duplicate occurrences.

Results are joined by `orderId`, never relying on server return order. The client rejects duplicate, missing, or unrequested IDs before returning data.

### 11.2. Example Limitations

1. This is a **read-only batch**; POST is not inherently idempotent per RFC 9110, so retry only if the API contract confirms safety.
2. Clients must be configured with fixed base URLs, tenant-scoped auth, TLS, timeouts, redirect policies, and max response bytes.
3. This code calls chunks sequentially; often sufficient for four small batch calls. Parallelize only after benchmarking.
4. Selective retries for `TEMPORARY_ERROR` are not implemented yet; the domain layer selects strict vs partial policy.
5. Overall deadlines, circuit breakers, quotas, and caching are omitted here and needed in production.
6. Verify `NOT_FOUND` semantics rather than treating it as a successful shipment state.
7. If the server paginates batch results, read per that protocol rather than assuming one response holds all IDs.
8. Ensure upstream does not leak unauthorized records; an ID being in the requested set **is not sufficient** to replace per-ID authorization.

## 12. WebClient: Bounded Concurrency Across Multiple Batches

Spring WebClient + Reactor lets you run batch calls concurrently with explicit bounds. The example below uses the DTOs from Section 11 and an application-implemented validation helper `mergeById(...)`.

~~~java
import java.time.Duration;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Optional;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<OrderViewPage> getPageReactive(
        WebClient orders,
        WebClient shipping,
        String cursor,
        int limit) {

    if (limit < 1 || limit > 100) {
        return Mono.error(
                new IllegalArgumentException("Invalid limit"));
    }

    return orders.get()
            .uri(builder -> builder.path("/v1/orders")
                    .queryParam("limit", limit)
                    .queryParamIfPresent(
                            "cursor", Optional.ofNullable(cursor))
                    .build())
            .retrieve()
            .bodyToMono(OrderPage.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Missing page")))
            .flatMap(page -> {
                if (page.items() == null ||
                        page.items().size() > limit) {
                    return Mono.error(
                            new IllegalStateException(
                                    "Invalid page"));
                }

                LinkedHashSet<String> unique =
                        new LinkedHashSet<>();
                for (Order row : page.items()) {
                    if (row == null || row.id() == null ||
                            !row.id().matches(
                                    "[A-Za-z0-9_-]{1,64}")) {
                        return Mono.error(
                                new IllegalStateException(
                                        "Invalid ID"));
                    }
                    unique.add(row.id());
                }

                List<List<String>> chunks =
                        partition(List.copyOf(unique), 25);

                return Flux.fromIterable(chunks)
                        .flatMap(chunk -> shipping.post()
                                .uri("/v1/shipments:batchGet")
                                .contentType(
                                        MediaType.APPLICATION_JSON)
                                .bodyValue(
                                        new ShippingBatchRequest(chunk))
                                .retrieve()
                                .bodyToMono(
                                        ShippingBatchResponse.class),
                                4) // <= 4 active batches
                        .collectList()
                        .map(results -> mergeById(
                                page, unique, results));
            })
            .timeout(Duration.ofSeconds(5));
}
~~~

`partition` is from Section 8, and `mergeById` is a domain helper that must verify: every requested ID has a result, statuses are valid, unrequested IDs are rejected, invalid duplicates are rejected, and output preserves original page order. Never let a helper simply zip two lists by index.

### 12.1. Why Is `collectList` Here Not Unbounded Aggregation?

A page is capped at 100 items and batch size at 25, yielding at most four batch responses. `collectList()` here collects **a bounded number of responses** for one page, not all pages or all rows of a dataset. If page size grows or batches return large payloads, monitor codec memory and total response bytes.

### 12.2. `flatMap` Does Not Preserve Response Order

The fourth batch may finish before the first. Thus `mergeById` must map by key; never assume `results[0]` belongs to the first chunk. If emission ordering actually matters while keeping overlap, consider `flatMapSequential`; for strict sequential execution, use `concatMap`.

### 12.3. Bounded Concurrency Is Not Global Quota

The parameter `4` caps active batch publishers for **a single subscription**. With 200 concurrent inbound requests, theoretically 800 batches can run concurrently unless capped by other layers. You need a **dependency-wide shared bulkhead/rate limiter**, connection pool limits, and explicit queue capacities.

### 12.4. Cancellation, Timeouts, and Thread Affinity

`timeout(Duration.ofSeconds(5))` bounds this subscription operation; the connector must propagate cancellation and release responses/pooled buffers. Never execute blocking RestClient calls directly on Reactor Netty event-loop threads. If a blocking client is required, offload to a bounded worker pool with a bulkhead.

## 13. JDK HttpClient: One JSON Batch Request

JDK HttpClient supports POSTing JSON directly. This example uses Jackson for serialization/deserialization, with Java records for request and response:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

record BatchGetRequest(List<String> orderIds) {}
record BatchGetResponse(List<ShippingItem> results) {}

BatchGetResponse callBatch(
        HttpClient client,
        ObjectMapper mapper,
        List<String> ids) throws Exception {

    if (ids.isEmpty() || ids.size() > 25) {
        throw new IllegalArgumentException("Bad batch size");
    }

    for (String id : ids) {
        if (id == null ||
                !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Bad ID");
        }
    }

    byte[] json = mapper.writeValueAsBytes(
            new BatchGetRequest(List.copyOf(ids)));
    if (json.length > 16 * 1024) {
        throw new IllegalArgumentException(
                "Batch request too large");
    }

    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://shipping.partner.example"
                    + "/v1/shipments:batchGet"))
            .header("Accept", "application/json")
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .POST(HttpRequest.BodyPublishers.ofByteArray(json))
            .build();

    HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray());

    if (response.statusCode() != 200) {
        throw new IllegalStateException(
                "Shipping HTTP " + response.statusCode());
    }

    // Example suitable only for small JSON batches.
    // Production must bound ACTUAL response bytes.
    return mapper.readValue(
            response.body(), BatchGetResponse.class);
}
~~~

`BodyHandlers.ofByteArray()` buffers the entire response on the heap, so it is **unsafe** if upstream can return unbounded bodies. Production code should use `BodyHandlers.ofInputStream()` and read at most `MAX_RESPONSE_BYTES + 1`, closing the stream if exceeded, or use a bounded `BodySubscriber`. Never assume a response is small just because the input has 25 IDs.

### 13.1. Share the Transport

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

HTTP/2 multiplexing and connection pooling lower transport overhead, yet **they do not turn 100 per-item GETs into a batch**. Never construct a new `HttpClient` per batch; manage its lifecycle at the application level.

## 14. When Upstream Lacks a Batch Endpoint: Bounded Fan-Out

If Shipping only supports `GET /status/{id}`, the client still has to call N IDs. Mitigations:

1. Deduplicate within one principal/scope.
2. Cap active HTTP calls with a bulkhead, e.g., 8.
3. Reuse the HTTP client and connection pool.
4. Enforce per-call timeouts and an overall page deadline.
5. Apply rate limits, circuit breakers, and error-specific retries.
6. Cache IDs with appropriate freshness and authorization policies.
7. Collect fan-out call counts and tail latencies to justify adding a batch API.

With WebClient:

~~~java
Flux<Shipment> statuses = Flux.fromIterable(pageIds)
        .flatMap(id -> webClient.get()
                .uri("/v1/shipping/status/{id}", id)
                .retrieve()
                .bodyToMono(Shipment.class),
                8); // 8 active per subscription
~~~

This still issues N HTTP calls, only reducing wall-clock wait time if downstream handles the load. Never use `orders.parallelStream()` or `CompletableFuture.supplyAsync(...)` without a bounded executor/bulkhead and imagine N+1 is solved. Even a fixed-size executor with an unbounded queue can cause memory pressure.

## 15. Bulkhead, Rate Limit, and Deadline: No Single Limit Suffices

Reducing request counts helps, yet if every inbound request dispatches many batches simultaneously, upstream can still be overwhelmed.

| Limit | Purpose | Illustrative Value |
| --- | --- | --- |
| Max page size | Prevent unbounded parent record fetches | 100 |
| Max batch items | Bound query/payload cost | 25 |
| Max request/response bytes | Prevent oversized bodies | 16/256 KiB |
| Active batches per page | Bounded local fan-out | 4 |
| Global active batches | Stop whole app from flooding upstream | 24 |
| HTTP pool connections/streams | Bound transport resources | Per benchmark |
| Pool/bulkhead acquire wait | Prevent unbounded queuing | 200 ms |
| Rate limit | HTTP calls or IDs per second | Per vendor quota |
| Connect timeout | Appropriate DNS/TCP/TLS wait | Few seconds per SLO |
| Per-attempt deadline | Prevent one exchange hanging | Per upstream SLO |
| Overall page deadline | Covers list, batches, backoff, merge | 5 seconds |
| Max retries | Stop retry storms | 0–2 depending on error |

All values are illustrative; real systems must calibrate against p95/p99, response sizes, concurrent traffic, and vendor rate-limit policies.

### 15.1. Per-Page Bounded Concurrency Is Not Globally Bounded

`flatMap(..., 4)` caps active batches at four **within a single subscription**. If 100 inbound requests arrive concurrently, up to 400 batch operations could run. Add a dependency-wide bulkhead with a bounded queue and permit timeout, alongside connection-pool limits and a rate limiter.

### 15.2. Excessive Concurrency Hurts p99

Increasing concurrency can lower latency at low load, but once upstream or pools saturate, queue waits, timeouts, and retries push p99 upward. Tune based on benchmarks and upstream quotas, not "more threads means faster."

### 15.3. Overall Deadline for One Page

If the inbound SLO is 3 seconds and the Order list call takes 0.9 seconds, while Shipping runs two 2-second attempts plus 0.5-second backoff, total time exceeds 5 seconds if each call resets timeouts. Each step must consume **remaining budget**, preventing retries from stretching execution indefinitely.

### 15.4. Backpressure and Memory

Even `Flux` involves queues/prefetch, codecs, and unmerged batch results. Max page size, batch count, per-response body caps, concurrency, and concurrent subscriptions jointly determine memory usage. Never `collectList()` across all pages or build a list of millions of IDs before batching.

## 16. Retry the Whole Batch or Only Failed Items?

### 16.1. HTTP-Level Failures

HTTP 503/429 or timeouts can prevent any valid per-item results from arriving. You can retry the **whole batch** if the contract confirms it is a safe/retryable bulk read and deadline/rate budgets permit.

**POST is not inherently idempotent per RFC 9110**, even when the path ends with `:batchGet`. Never let a generic retry library retry POSTs based on endpoint naming. Require an explicit contract confirming retry semantics and body replayability.

### 16.2. Per-Item Failures

Out of 25 results, if 24 are OK and 1 is `TEMPORARY_ERROR`:

1. Keep the 24 validated OK results.
2. Retry only the eligible transient ID.
3. Cap retry attempts per ID and across the page.
4. Use backoff/jitter, honoring `Retry-After` if provided.
5. Never retry `NOT_FOUND`, `INVALID`, or `FORBIDDEN` as transient errors.
6. When budget runs out, return partial/fail per explicit contract.

Do not resend all 25 IDs when a small subset fails, unless upstream lacks partial semantics or a consistency requirement demands a full snapshot.

### 16.3. 429 and Retry-After

`Retry-After` may be delta seconds or an HTTP-date. If the wait exceeds remaining deadline, return a rate-limited outcome rather than holding tasks/threads indefinitely. Never rotate accounts or tokens to bypass vendor quotas.

### 16.4. Multi-Layer Retry Amplification

If the aggregator retries twice, an HTTP proxy retries twice, and transport retries again, one logical batch call can generate far more physical attempts than expected. Designate a single retry owner, measure actual network attempts, and enforce a centralized budget.

### 16.5. Bulk Writes Are Completely Different

A `POST /payments:batchCreate` causes side effects. A timeout does not prove the server failed to commit. Retries require **per-operation** idempotency keys, deduplication, transactions/reconciliation, and per-item outcome reporting. Never apply bulk-read retry rules to batch mutations.

## 17. Partial Failure and the Aggregator Response Contract

A page of 50 orders has 47 OK shipping statuses and 3 transient errors.

| Strategy | Behavior | Trade-Off |
| --- | --- | --- |
| Strict | Fail the whole page | Never serves incomplete data; lower availability |
| Best effort | Return page and flag 3 failed items | UI remains usable; requires explicit contract |
| Cached fallback | Use scoped, sufficiently fresh cache | Potentially stale |
| Deferred enrichment | Return order page first, load shipping later | Higher client coordination complexity |
| Criticality-based | Required fields fail; auxiliary fields carry error markers | Requires field classification |

Partial response example:

~~~json
{
  "items": [
    {"orderId":"o-17","shipping":{"outcome":"OK","state":"IN_TRANSIT"}},
    {"orderId":"o-18","shipping":{"outcome":"TEMPORARY_ERROR","state":null}}
  ],
  "partial": true,
  "errors": [
    {"dependency":"shipping","resourceId":"o-18","code":"UPSTREAM_UNAVAILABLE"}
  ],
  "nextCursor": "opaque-next-token"
}
~~~

Never mask permission failures, contract violations, or duplicate/unrequested IDs with best-effort output. Never expose internal IPs/hosts, raw tokens, or stack traces to callers.

## 18. Consistency: Batching Is Not a Distributed Transaction

~~~mermaid
sequenceDiagram
    participant A as Aggregator
    participant O as Order Service
    participant S as Shipping Service
    A->>O: GET page with cursor
    O-->>A: Orders at time t1
    Note over O,S: Shipping data changes
    A->>S: Batch statuses for IDs
    S-->>A: Statuses at time t2
    A-->>A: Merge data from t1 and t2
~~~

Batching reduces network calls but does not automatically place Order and Shipping data on the same snapshot. If business rules demand consistency, use service-supported snapshot/version tokens, materialized read models, or a documented "as-of" model.

### 18.1. Cursors, Offsets, and Page Drift

Offset pagination can skip or duplicate records when rows are inserted or deleted between pages. Cursor/keyset pagination is usually more stable under valid sorting/consistency contracts, though expiry, security scopes, and cursor cycles remain concerns. Bound `maxPages`/items, deadlines, and detect non-progressing cursors.

### 18.2. Transitional States

An order may exist before its shipment is created; `NOT_FOUND` can be a normal business state. Never default to `state=DELIVERED` or `quantity=0` just to fill nulls; return the explicit outcome per contract.

## 19. Security: IDs in a Batch Do Not Carry Authorization

Batch endpoints are vulnerable to **Broken Object Level Authorization (BOLA/IDOR)** if they verify only the request token and then query all supplied IDs.

~~~http
POST /v1/shipments:batchGet HTTP/1.1
Authorization: Bearer <tenant-A-token>
Content-Type: application/json

{"orderIds":["tenantA-o17","tenantB-o92"]}
~~~

Required defenses:

1. The aggregator extracts principal/tenant from the authentication context, never trusting caller-supplied tenant IDs.
2. Upstream **independently** authorizes every ID in the batch.
3. DB queries enforce tenant filters, parameter binding, and batch size caps.
4. Never include unrequested IDs in responses.
5. Never merge IDs outside the requested set or scope.
6. Never mix IDs from multiple tenants into a single batch carrying tenant A's token.
7. Caches/single-flight coalescing must be keyed by identity/scope.
8. Never let callers choose arbitrary upstream URLs (prevents SSRF and credential leaks).
9. Never reveal whether another tenant's ID exists via overly detailed errors or timing/latency leaks.
10. Keep raw tokens, PII, and unbounded labels out of logs and metrics.

### 19.1. Max Batch Size Is a Security Control

Sending hundreds of thousands of IDs in a batch can cause request-body exhaustion, oversized SQL `IN` clauses, CPU/memory pressure, and log flooding. Enforce limits **before** DB lookups or fan-out, capping both request body bytes and ID count.

## 20. Server-Side Batch Endpoints Must Avoid SQL N+1

If Shipping Service exposes a batch endpoint implemented as:

~~~java
// Anti-pattern: merely trades N HTTP calls for N DB queries.
for (String id : ids) {
    output.add(repository.findByOrderId(id));
}
~~~

the client saves round-trips while the server still runs N DB queries. Optimize with a repository bulk query:

~~~sql
SELECT order_id, state, updated_at
FROM shipments
WHERE tenant_id = :authenticatedTenant
  AND order_id IN (:authorizedOrderIds);
~~~

Use bound parameters, limit ID counts, respect DB driver parameter caps, and add matching indexes (e.g., `(tenant_id, order_id)`). Measure query plans, DB p95, CPU, and rows scanned—not just HTTP p95.

### 20.1. Server Pseudocode

~~~java
BatchResponse batchGet(
        AuthenticatedPrincipal principal,
        List<String> requestedIds) {

    validateCountAndBytes(requestedIds);
    List<String> unique = dedupeAndValidate(requestedIds);

    AuthorizationResult authorized =
            authorizer.checkPerId(principal, unique);

    Map<String, ShipmentRecord> records =
            repository.findByTenantAndIds(
                    principal.tenantId(),
                    authorized.permittedIds());

    return perIdResults(requestedIds, authorized, records);
}
~~~

This is domain pseudocode; all non-JDK classes/methods are application-defined. The server can apply a transactional snapshot for the bulk DB read, though calling further downstream services does not automatically preserve distributed snapshots.

## 21. Caching, Coalescing, and DataLoader

### 21.1. Per-ID Caching

If 50 orders reference only 12 product IDs and 8 already have valid scope-matched cache entries, only 4 IDs need an upstream call. Combine:

~~~text
Page rows → unique IDs → scope-aware cache lookup
          → batch only cache misses → validate → merge by ID
~~~

Cache keys require upstream identity, tenant/scope, product ID, locale/currency/region, and freshness/schema version. Caching alone does not solve cold-start N+1 when all keys miss; batching cuts calls even on an empty cache.

### 21.2. Single-Flight

If multiple concurrent inbound requests look up `product-17`, single-flight coalescing can share one in-flight fetch **within the same security context**. Enforce deadlines, max waiters, cancellation, and expiry; never coalesce private data solely because IDs match.

### 21.3. ETag/304

Per-ID GETs with ETags can send `If-None-Match` and receive 304 when unchanged: this saves bytes yet still incurs a network call. Batches may use collection-level or per-item validators only if defined in the API contract. Never use one item's ETag as a validator for an entire batch.

### 21.4. GraphQL DataLoader

A GraphQL field resolver `shipment` making a separate HTTP call per order also creates N+1. DataLoader batches IDs and memoizes within a request context, invoking a bulk loader. **Request-scoped** caches are usually required to avoid mixing identities/permissions across users; never use a singleton DataLoader with global ID-only memoization for private data.

### 21.5. Materialized Read Models

If dashboards read far more often than data changes, build projections updated by events/CDC:

~~~mermaid
flowchart LR
    A["Order events"] --> C["Read model updater"]
    B["Shipment events"] --> C
    C --> D["Order+shipping materialized view"]
    D --> E["GET page without runtime fan-out"]
~~~

Trade-offs: eventual consistency, event ordering, duplicates, rebuilds, schema migrations, and lag monitoring. Avoid building a complex read model if simple HTTP batching already meets SLOs.

## 22. Multi-Page Processing: Stream by Window, Never Hold the Whole Dataset

For a 100,000-order export, do not load every page into memory before enriching. Instead:

~~~text
Page 1 → dedup IDs → batches → validate → write output → release
Page 2 → dedup IDs → batches → validate → write output → release
...
Page k → EOF / cancel / deadline
~~~

### 22.1. Never `collectList` All Pages

~~~java
// Anti-pattern if fetchAllPages() has no upper bound:
Flux<Order> orders = fetchAllPages();
Mono<List<Order>> everything = orders.collectList();
~~~

A `collectList` holding **4 batch responses of one 100-record page** is bounded; a `collectList` of millions of records is O(total items) and risks OOM.

### 22.2. Cursors and Progress

- Stop when `nextCursor == null` per contract.
- Cap `maxPages`, total items, and overall deadline.
- Detect repeating/non-progressing cursors.
- Preserve filters, sort, principal, locale, and snapshot token across pages.
- Never share cursors across tenants or log raw cursors containing secrets.
- Let callers cancel pending HTTP calls and file writers; avoid orphaned background work.

### 22.3. Sliding Windows

You may prefetch one or two pages for throughput, provided max in-flight pages and bytes are capped; never fire 100 pages × 4 batches before the consumer finishes the first page. Measure tail latency, memory/connection pool pressure, and consistent-ordering needs before raising prefetch.

## 23. Observability: Measure Amplification, Not Only HTTP p95

Before optimization, a trace might show 1 Order GET + 100 Shipping GETs; after batching, it shows:

~~~text
GET Aggregator /api/orders
  ├─ GET Order /v1/orders?limit=100
  ├─ POST Shipping /v1/shipments:batchGet (25 IDs)
  ├─ POST Shipping /v1/shipments:batchGet (25 IDs)
  ├─ POST Shipping /v1/shipments:batchGet (25 IDs)
  └─ POST Shipping /v1/shipments:batchGet (25 IDs)
~~~

Yet **100 IDs are still processed** upstream. Measure both HTTP call counts and item counts.

| Metric | Meaning |
| --- | --- |
| `aggregation_inbound_operations_total` | Page requests |
| `aggregation_parent_items_total` | Parent rows |
| `aggregation_distinct_ids_total` | Unique IDs needing enrichment |
| `aggregation_http_calls_total` | Logical outbound calls |
| `aggregation_http_attempts_total` | Physical requests including retries |
| `aggregation_batch_size` histogram | IDs per batch |
| `aggregation_batch_latency_seconds` | Downstream p50/p95/p99 |
| `aggregation_page_latency_seconds` | End-to-end latency |
| `aggregation_partial_items_total` | Missing/unverified items |
| `aggregation_item_errors_total` | Per-ID errors by type |
| `aggregation_cache_hits_total` | IDs avoiding network calls |
| `aggregation_bulkhead_rejections_total` | Exhausted slots |
| `aggregation_pool_pending_acquires` | Connection acquire queue |
| `aggregation_rate_limit_total` | HTTP 429 or local rate rejects |

### 23.1. Fan-Out Ratio

\[
fanoutRatio =
\frac{\text{outbound physical HTTP attempts}}
     {\text{inbound aggregation operations}}
\]

Distinguish logical calls from physical attempts; retries can inflate the ratio even when logical batch counts stay flat.

### 23.2. Structured Logs

~~~json
{
  "event": "aggregation_page_finished",
  "operation": "ordersWithShipping",
  "dependency": "shipping",
  "parentItems": 100,
  "distinctIds": 97,
  "batchLimit": 25,
  "outboundBatchCalls": 4,
  "retriedAttempts": 1,
  "partial": false,
  "durationMillis": 412
}
~~~

Never log raw ID lists containing PII, Authorization/Cookie headers, full URI queries, or batch response bodies. Use route templates and correlation IDs rather than high-cardinality metric labels like `orderId` or `tenantId`.

### 23.3. HTTP 200 Does Not Mean 100% Item Success

A batch HTTP 200 with 20 OK items and 5 `TEMPORARY_ERROR` items yields `http_success_rate=100%` yet `item_success_rate=80%`. Dashboards must track both. When best-effort returns a partial page, emit `partial=true` explicitly.

## 24. Unit Tests: Chunk Boundaries, Deduplication, and Response Completeness

### 24.1. Batch Partitioning

Using `partition` from Section 8:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void partitionsAtExpectedBoundaries() {
    var ids = List.of("a", "b", "c", "d", "e");
    var chunks = partition(ids, 2);

    assertEquals(3, chunks.size());
    assertEquals(List.of("a", "b"), chunks.get(0));
    assertEquals(List.of("c", "d"), chunks.get(1));
    assertEquals(List.of("e"), chunks.get(2));
}

@Test
void emptyInputCreatesNoBatch() {
    assertTrue(partition(List.<String>of(), 25).isEmpty());
}

@Test
void invalidBatchSizeIsRejected() {
    assertThrows(IllegalArgumentException.class, () ->
            partition(List.of("a"), 0));
}
~~~

These are test methods inside a JUnit test class with imports. Keep these pure unit tests free of caches or lambdas hiding network calls.

### 24.2. Returned ID Validation Helper

~~~java
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

final class BatchResponseValidator {

    static Map<String, ShippingItem> index(
            Collection<String> requested,
            Collection<ShippingItem> returned) {

        if (requested == null || returned == null) {
            throw new IllegalArgumentException(
                    "Missing request or response");
        }

        Set<String> expected = new HashSet<>(requested);
        Map<String, ShippingItem> byId = new HashMap<>();

        for (ShippingItem item : returned) {
            if (item == null || item.orderId() == null ||
                    !expected.contains(item.orderId())) {
                throw new IllegalStateException(
                        "Unexpected result ID");
            }

            if (byId.putIfAbsent(
                    item.orderId(), item) != null) {
                throw new IllegalStateException(
                        "Duplicate result ID");
            }
        }

        if (!byId.keySet().equals(expected)) {
            throw new IllegalStateException(
                    "Missing result IDs");
        }

        return Map.copyOf(byId);
    }
}
~~~

This helper illustrates completeness and ID validation; production code must also check item statuses, data formats, tenant scope, and semantic consistency.

### 24.3. Key JUnit Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

@Test
void unorderedResultsAreMappedById() {
    var actual = BatchResponseValidator.index(
            List.of("o-1", "o-2"),
            List.of(
                new ShippingItem("o-2", "OK", "DELIVERED"),
                new ShippingItem("o-1", "OK", "IN_TRANSIT")));

    assertEquals("IN_TRANSIT", actual.get("o-1").state());
    assertEquals("DELIVERED", actual.get("o-2").state());
}

@Test
void missingIdIsRejected() {
    assertThrows(IllegalStateException.class, () ->
            BatchResponseValidator.index(
                List.of("o-1", "o-2"),
                List.of(new ShippingItem(
                        "o-1", "OK", "DELIVERED"))));
}

@Test
void foreignIdIsRejected() {
    assertThrows(IllegalStateException.class, () ->
            BatchResponseValidator.index(
                List.of("o-1"),
                List.of(new ShippingItem(
                        "tenantB-o-3", "OK", "DELIVERED"))));
}

@Test
void duplicateIdIsRejected() {
    assertThrows(IllegalStateException.class, () ->
            BatchResponseValidator.index(
                List.of("o-1"),
                List.of(
                    new ShippingItem("o-1", "OK", "A"),
                    new ShippingItem("o-1", "OK", "B"))));
}
~~~

### 24.4. Deduplicate Input While Preserving Output Rows

A page `[o-1,o-2,o-1]` only needs a batch for `[o-1,o-2]`, yet the aggregator returns **three** order views in the original order. Assert both the request body and output rows, not merely the Shipping call count.

## 25. Integration Tests: Prevent N+1 Regressions

Use MockWebServer, WireMock, or a local HTTP test server; never hit a production vendor to induce synthetic faults.

| Scenario | Expected Outcome |
| --- | --- |
| Page with 0 items | 1 Order GET, 0 Shipping calls |
| Page with 1 item | 1 Order GET + 1 batch |
| Page with 25 items | 1 Order GET + 1 batch |
| Page with 26 items | 1 Order GET + 2 batches |
| Page with 100 items | 1 Order GET + 4 batches |
| 100 rows with only 10 distinct IDs | 1 Order GET + 1 batch |
| Reversed batch results | Merged accurately by ID |
| Batch missing an ID | Contract failure or explicit partial |
| Batch with duplicate ID | Rejected, never silently overwritten |
| Batch returning unrequested ID | Rejected, no data leak |
| Batch 200 with `TEMPORARY_ERROR` | Selective retry/partial per policy |
| Whole batch 429 | `Retry-After` and overall budget |
| Whole batch 503 | Retried only if API is read-safe |
| Socket reset/timeout | Close response, release resources |
| Oversized JSON body | Bounded response decoder |
| Caller cancels | Pending calls stopped, no connection leak |
| Two tenants sharing IDs | Caches/auth remain isolated |
| Retry storm | Attempts bounded |
| Repeating page cursor | Stopped by `maxPages`/progress check |
| Concurrent requests | Global bulkhead/rate limit enforced |

### 25.1. Asserting Request Count Is Mandatory

If a test checks only the output JSON, a refactor reverting from batching back to GET-by-ID could still pass. Across page sizes 1, 25, 26, and 100, assert that Shipping call count equals `ceil(distinctIds/25)` (excluding controlled retries), not N.

### 25.2. Asserting Batch Request Bodies and Auth Context

Every request must contain only deduplicated IDs, never exceed 25 IDs, carry the tenant's token/scope, and never leak sensitive cursors/headers to another origin. With retries, distinguish logical batches from physical attempts.

### 25.3. Test Using the Real Connector

Mocking `shippingClient.batchGet()` does not verify TLS, redirects, connection pooling, body buffering, or default retry behavior. Run a local test server via a production-like request factory/connector for network scenarios.

## 26. Load Testing: Selecting Batch Size and Parallelism Using Data

Test under controlled conditions:

| Axis | Suggested Values |
| --- | --- |
| Page size | 10, 25, 50, 100 |
| Batch size | 1, 10, 25, 50 if allowed by vendor |
| Concurrent batches | 1, 2, 4, 8 |
| Inbound concurrency | 1, 10, 50, 100 |
| Downstream latency | 20, 100, 500 ms |
| Cache hit rate | 0%, 50%, 90% |
| Error pattern | 0%, 1%, burst 429/503 |
| Response payload | Small and medium |
| Retry attempts | 0, 1, 2 |

Observe end-to-end p50/p95/p99, HTTP calls, IDs/s, CPU, DB/query counts, pool acquisition delays, rate limits, retries, and memory. **A good batch size** improves SLOs and overall load without creating giant requests that monopolize resources.

### 26.1. Java Loop Microbenchmarks Are Not Enough

Benchmarking `partition(ids, 25)` ignores DNS/TCP/TLS, server DBs, queues, and retries. Use HTTP integration benchmarks with controlled latency/error injection or a staging upstream close to production.

### 26.2. Do Not Optimize for a Single Metric

Cutting HTTP calls by 95% while doubling Shipping DB p99 may be a bad trade-off. Evaluate throughput, reliability, per-item correctness, cost, and quotas together.

## 27. Abnormal Network Failures and Expected Behavior

- **DNS/connect/TLS failure:** never fabricate per-item OK; retry only within deadline.
- **Connection reset mid-response:** reject truncated batch bodies; never merge partial JSON without a contract.
- **HTTP 200 with corrupt JSON:** contract error; do not fall back to random cache data.
- **HTTP 200 with missing/duplicate/foreign IDs:** reject or report explicit partial per protocol.
- **429 with `Retry-After` exceeding remaining deadline:** return rate-limit outcome.
- **Continuous 503s:** circuit breaker/bulkhead stops amplifying requests.
- **Oversized response:** bounded codec/body cap and stream cleanup.
- **Pool exhausted:** bounded acquire wait; never queue unboundedly.
- **Caller cancels:** stop subrequests, close response bodies.
- **Redirect to foreign host:** never forward auth/tokens or follow arbitrary URLs.
- **Cross-tenant cache collision:** security failure, no silent fallback.
- **Repeating cursor:** stop and emit diagnostics without exposing the cursor.
- **Shutdown mid-export:** clean up resources/temp state; leave no orphaned jobs.

A good test verifies attempt counts, caller-visible errors, resource cleanup, and security scope—not merely that an exception was thrown.

## 28. Exercise: Orders API with Shipping Statuses

System requirements:

- `GET /api/orders?cursor=...&pageSize=...` returns up to 100 orders.
- Order Service returns `orderId`, `customerName`, `total`, and `nextCursor`.
- Shipping Service initially had only `GET /status/{id}` and now adds `POST /status:batchGet` up to 20 IDs.
- Shipping returns 200 with per-ID outcomes OK/NOT_FOUND/TEMPORARY_ERROR.
- Vendor rate-limits by **IDs/s**, not just HTTP calls.
- Two tenants may share an order ID format and must never see each other's data.
- Data mutates as users scroll through pages.
- Some requests hit 429/503 or timeouts.

### 28.1. Tasks

1. Locate N+1 in the existing code and record calls per page.
2. Measure end-to-end p95/p99 for pageSize 10/50/100.
3. Design the batch request/response contract and per-item outcomes.
4. Deduplicate order IDs and split into batches ≤20.
5. Never mix IDs from two tenants.
6. Validate IDs, result completeness, and status/shape.
7. Merge by ID preserving parent row order.
8. Preserve `nextCursor` and prevent cursor loops/`maxPages` overflows.
9. Choose strict or partial responses for `TEMPORARY_ERROR` and document it.
10. Bound global active batches, retries, and IDs/s rate quotas.
11. Configure deadlines, cancellation, and no-redirect-to-untrusted-origin.
12. Write tests for pageSize 0/1/20/21/100 and duplicate IDs.
13. Test two-tenant auth, foreign IDs in batch responses, and cache keys.
14. Test 429 `Retry-After`, 503, timeouts, and socket resets.
15. Benchmark batchSize 10 vs 20 and parallelism 1/2/4.
16. Verify whether server-side DB query counts drop or only HTTP calls drop.
17. Add metrics for `fanoutRatio`, item errors, and partial items.

**Acceptance criteria:** Shipping calls per page drop to roughly `ceil(distinctIds/20)` before retries, data stays accurate and properly authorized, tail latency and DB load stay within bounds, and all errors follow the contract.

## 29. Migration Roadmap from N+1 to Batching

| Phase | Action | Completion Evidence |
| --- | --- | --- |
| 1. Baseline measurement | Trace + count outbound calls by pageSize | Actual N+1 confirmed |
| 2. Risk reduction | Page cap, client reuse, bulkhead, timeouts | Upstream protected from collapse |
| 3. Contract standardization | Per-item outcomes, max IDs/bytes, auth | API docs + contract tests |
| 4. Batch client | Dedupe → chunk → merge-by-ID | Boundary and result tests pass |
| 5. Server optimization | Bulk DB query with tenant filter | Query count and p95 drop |
| 6. Partial/retry | Selective retries and error policy | Fault tests pass |
| 7. Observability | Fan-out/item/latency metrics | Before/after dashboards |
| 8. Rollout | Feature flag/canary, verify correctness | Zero cross-tenant/partial regressions |
| 9. Further optimization | Caching/read model if needed | Stable SLOs + cost |

Never enable batching for 100% of traffic after verifying only the happy path. Canary with both latency and correctness metrics (missing/duplicate/security mismatches), and prepare a rollback to bounded fan-out if the upstream batch contract breaks.

## 30. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| GET per ID inside a `for` loop | HTTP N+1 | Batch/expand/read model |
| Calling HTTP inside `parallelStream` | Still N calls, uncontrolled concurrency | Bounded async calls or batching |
| `CompletableFuture` on common pool | Pool/resource contention | Bounded executor and submission |
| New HTTP client per ID | Pool/TLS churn | Reuse client |
| Batching all 1 million IDs at once | Memory/timeout/quota/DoS | Chunk per page |
| Always setting `batchSize` to server max | DB p99 may degrade | Benchmark batch sizes |
| Unconditionally deduplicating bulk writes | Lost side effects | Deduplicate only when allowed by contract |
| Relying on response order | Mismatched shipping statuses | Merge by ID |
| `Map.put` without duplicate checks | Silent overwrite | Reject duplicate/extra IDs |
| Treating missing results as OK | Fabricated data | Explicit missing/error |
| Assuming HTTP 200 means all items OK | Ignores partial failures | Check per-item outcome |
| Retrying whole batch when 1 ID fails | Traffic amplification | Selective retry |
| Retrying POST without a contract | Duplicate side effects / unknown state | Define idempotency semantics |
| Per-page concurrency cap only | Total traffic still floods upstream | Global bulkhead/rate limit |
| Cache keyed only by ID | Cross-tenant leak | Identity/scope-aware keys |
| Forgetting server-side SQL N+1 | DB still overloaded | Bulk query/plan/index |
| Holding all pages in RAM | OOM / slow first byte | Stream by page/window |
| Never testing outbound call counts | N+1 silently regresses | Assert fan-out counts |
| Returning raw upstream errors | Leaks hosts/tokens/PII | Error mapping and redaction |

## 31. Pre-Production Checklist

1. Are there traces proving N+1 and showing subrequest counts per pageSize?
2. Have HTTP N+1, SQL N+1, and multi-page pagination been clearly distinguished?
3. Does the upstream provide an official batch API, or is expansion/a read model better?
4. Does the batch contract clearly define max IDs, max bytes, method semantics, and quotas?
5. If using POST bulk read, is its retry-safe/idempotent contract confirmed?
6. Are input `pageSize`/cursor and total pages/items bounded?
7. Are IDs deduplicated within **the same auth scope** and chunked within caps?
8. Do batch responses support per-item statuses, ID mapping, and completeness validation?
9. Does output preserve the order and duplicate occurrences of parent rows?
10. Are missing IDs, duplicate IDs, and foreign IDs detected?
11. Does the API define a partial-failure policy instead of returning fake values on upstream errors?
12. Are HTTP 401/403/404/429/503 classified separately from per-item errors?
13. Do retries enforce max attempts, jitter, `Retry-After`, and an overall deadline?
14. Are global bulkheads, rate limits, connection pools, and bounded acquire waits in place?
15. Were timeout/page/batch values calibrated against p95/p99 and real load?
16. Do auth tokens/cookies, URLs, redirects, and egress stay strictly within approved upstreams?
17. Is per-ID authorization enforced in both the aggregator and upstream?
18. Are caches and single-flight coalescing isolated by tenant/scope/locale?
19. Are offset/cursor and snapshot consistency explicitly designed?
20. Has the server batch optimized DB lookups, or are internal N+1 limits known?
21. Are body/codec memory caps and max response bytes enforced?
22. Do tests cover page sizes 0/1/B/B+1/max, partial errors, and concurrent tenants?
23. Do fault tests cover timeouts, 429/503, connection resets, cancellation, and cursor loops?
24. Do metrics distinguish HTTP attempts, distinct IDs, batch sizes, and item-level errors?
25. Are canary/rollback plans and runbooks ready if the vendor changes the batch contract?

## 32. Official References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST semantics, safe/idempotent methods, status codes.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests.
- [RFC 4918 — WebDAV](https://www.rfc-editor.org/rfc/rfc4918): origin of 207 Multi-Status.
- [Spring Framework — REST clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, request/response handling, and errors.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive request/response client.
- [Spring Framework — WebClient configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): codec `maxInMemorySize` and connectors.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): `Flux`, `flatMap` concurrency, cancellation, backpressure.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): client reuse, `send`/`sendAsync`, lifecycle.
- [Java 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): async composition and cancellation semantics.
- [OWASP — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): per-resource authorization.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): fixed origins, redirects, DNS/egress.
- [GraphQL DataLoader](https://github.com/graphql/dataloader): per-request batching/caching pattern.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client spans and attributes.

Batch API examples like `:batchGet`, DTOs, and error outcomes are **illustrative contracts**, not universal vendor endpoints. Verify JDK/Spring versions and provider documentation during implementation; deep academic QA belongs to the post-writing review stage.

## 33. Key Takeaways

1. **HTTP N+1 = one list request plus N per-item subrequests.** It often hides inside mappers, resolvers, and reactive `flatMap` calls.
2. **Concurrency does not cut HTTP call counts**; bounded concurrency only bounds wait time and pressure when no batch endpoint exists.
3. **Batching cuts round trips** but does not automatically cut CPU, SQL query counts, or guarantee snapshot consistency.
4. **Combine pagination + dedup + chunking** over a bounded single page rather than collecting the whole dataset.
5. **Batch sizes, bytes, concurrency, rates, and deadlines all need bounds**, tuned by benchmarks.
6. **Join results by ID**, never by response order; verify duplicate, missing, and extra IDs.
7. **HTTP 200 can contain per-item errors**; design strict or partial response contracts explicitly.
8. **Retry bulk-read POSTs only when allowed by contract**; bulk writes need dedicated idempotency and reconciliation.
9. **A global bulkhead matters more than per-page caps**, especially under high inbound concurrency.
10. **Batch within tenant/auth contexts**, enforce per-ID authorization, and prevent cross-tenant cache leaks.
11. **Server batches must avoid SQL N+1**, using tenant-filtered bulk lookups, indexes, and DB parameter caps.
12. **Cursors/snapshots need explicit contracts**; batching does not fix offset page drift.
13. **Track request counts alongside item counts and tail latencies**; never equate HTTP success with every item succeeding.
14. **Test N+1 by asserting outbound request counts**, along with fault injection and multi-tenant cases.
15. **Pick batching, caching, DataLoader, or read models based on SLOs and correctness**, not trends.

A reliable service-integration HTTP client must control not only the URI, response, and retries of individual calls, but also **the number of network calls generated when aggregating a page**. By spotting N+1, bounding pagination, batching per contract, validating every ID, and enforcing deadlines, quotas, and tenant isolation, an application can improve latency and resilience while preserving business data integrity.
