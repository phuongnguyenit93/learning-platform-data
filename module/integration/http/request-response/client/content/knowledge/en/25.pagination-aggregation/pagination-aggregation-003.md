# Data Changes Between Pages and Duplicate Record Handling

## 1. The Problem: Multiple HTTP Responses Do Not Automatically Form a Consistent Dataset

This lesson belongs to the **Pagination and Aggregation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients: URI construction, headers, methods, and responses; authentication; timeouts and retries; connection management; observability; and testing abnormal network scenarios.

A client often has to make multiple requests to retrieve all orders, transactions, events, or records from a Partner API. However, while the client moves from page 1 to page 2, server data **may still be inserted, updated, deleted, or reordered**. When that happens:

- A record may appear on two pages.
- A record may be skipped completely.
- A record with the same ID may appear in different versions.
- Totals such as `totalElements`/`totalPages` may change between responses.
- Retrying a page may return different content even with the exact same request URI.
- Aggregation, statistics, or sync results may be wrong even though every HTTP request returned 200.

**Key takeaway:** Pagination is a way to transfer data in chunks, **not a guarantee of a consistent snapshot**. To process data accurately, you must read the API contract carefully, maintain stable ordering, choose appropriate checkpoints, and deduplicate by business identity.

After this lesson, you will be able to:

1. Explain why offset/limit shifts pages when records are inserted or deleted.
2. Compare offset, keyset, opaque cursor, snapshot, and high-water mark.
3. Design ordering with tie-breakers and consistent next-cursor rules.
4. Deduplicate by ID/scope, distinguishing duplicates from newer versions of the same entity.
5. Determine when "each record once" can be guaranteed and when only eventual convergence can be achieved.
6. Handle retries, timeouts, cursor expiry, memory limits, checkpoints, and cancellation.
7. Implement a consumer with Spring RestClient or WebClient and test data changes between pages.

**Example scope:** Java 17+, Spring Framework 6.x / Spring Boot 3.x, HTTP JSON APIs. Field names such as `nextCursor`, `snapshotId`, `version`, and `updatedAt` represent an illustrative contract; not every real-world API returns these exact fields. Always apply the actual semantics of your upstream and project library versions.

## 2. Offset Pagination Can Duplicate or Skip Records

Suppose the Partner Orders API sorts by `created_at DESC` and splits each page into 3 records:

```http
GET /orders?limit=3&offset=0 HTTP/1.1
Host: partner.example.com
Authorization: Bearer <access-token>
```

Initially:

| Position | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| ID | 10 | 9 | 8 | 7 | 6 | 5 |

The client receives page 1: **[10, 9, 8]**.

### 2.1. Inserts at the Head of the List Create Duplicates

Before the client requests `offset=3`, a new order with ID 11 arrives. The list becomes:

| Position | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| ID | 11 | 10 | 9 | 8 | 7 | 6 | 5 |

Page 2 with `offset=3` returns **[8, 7, 6]**. ID 8 was already on page 1, so the client receives a duplicate. If the client sums revenue across every item without deduplicating, the result is double-counted.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Partner API
    participant D as Database
    C->>P: GET offset=0 limit=3
    P-->>C: [10, 9, 8]
    D->>D: Insert 11 at head of ordering
    C->>P: GET offset=3 limit=3
    P-->>C: [8, 7, 6]
    Note over C: 8 appears twice
```

### 2.2. Deletes Before the Boundary Cause Skipped Records

If instead of an insert, ID 10 is deleted after the client receives page 1, the list becomes:

| Position | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| ID | 9 | 8 | 7 | 6 | 5 |

Page 2 with `offset=3` returns **[6, 5]**. ID 7 never appeared on page 1, yet it shifted to position 2 and was skipped.

**Deduplication only fixes duplicates; it cannot recover skipped records.** A `Set` of IDs filters out the duplicate 8, but it cannot deduce that it needs to look for 7. To meet completeness requirements, the client needs a mechanism to stabilize the dataset or synchronize incremental changes.

### 2.3. Ordering Updates Also Cause Page Drift

Suppose results are sorted by `updated_at DESC`. When ID 5 is updated, it jumps from the end to the front. With offset paging, a record may disappear from remaining pages or reappear in already-read pages. Using `updated_at` as a sort key requires a strategy to handle moving records and versions, not just adding `ORDER BY`.

### 2.4. Total Count Is Not a Snapshot

An API may return:

```json
{
  "items": [{"id": "10"}, {"id": "9"}, {"id": "8"}],
  "page": 0,
  "size": 3,
  "totalElements": 6,
  "totalPages": 2
}
```

If the data changes, `totalElements` on the next page could be 7 or 5. Do not treat `totalPages=2` from the first response as a guarantee that it covers the exact 6 initial records. Even if the count value stays unchanged, the underlying set of IDs can change due to one insert and one delete.

## 3. What Must Be Defined Before Choosing a Pagination Technique

The phrase "fetch all data" has multiple meanings. You must align on the business goal.

| Goal | What Is Needed? | Acceptable Limitations |
|---|---|---|
| Display a list to users | Reasonable ordering, no UI duplicates, fast load | Acceptable for new items to appear on refresh |
| Exact export at time T | Consistent snapshot or export job producing immutable data | May consume storage/processing; snapshot tokens expire |
| Continuous data sync | Cursor/change feed, watermark, version, tombstone | Must handle late events and replay |
| Scan full catalog to build cache | Keyset + high-water + upsert/dedup | No snapshot guarantee if records are modified/deleted during scan |
| Calculate total amount/financial report | Snapshot/report endpoint or server-side aggregation | Client summing "live" pages is error-prone |
| Process events from paginated API | Event ID + durable checkpoint + idempotent side effect | At-least-once delivery; must prevent duplicate processing |

You must answer these questions:

- Does the API return **current records** or **historical events**?
- Do you need all records **at a single point in time**, or just gradual convergence toward the latest state?
- Do items have a globally unique stable ID, or only unique within a tenant/account?
- Is there a version/sequence/ETag or change token?
- Is the sort key immutable? Can records be deleted?
- Is the cursor bound to filters, sort, user/tenant, and a time-to-live?
- Does retrying a cursor replay the same page or just a traversal position?
- Is there a full snapshot/change feed/delete tombstone endpoint?

**You cannot promise exactly-once or snapshot consistency if the upstream only provides offset pages over a mutating dataset.** The client must choose a realistic consistency model and document it clearly in the contract.

## 4. Comparing Pagination Strategies

| Mechanism | Next Request | Strengths | Risks/Conditions |
|---|---|---|---|
| Offset/limit | `offset += limit` | Easy to understand, can jump to page N | Inserts/deletes before offset cause duplicates/skips; large offsets can strain DB |
| Page number | `page += 1` | Fits numbered UI pages | Essentially similar to offset; not inherently consistent |
| Keyset/seek | Condition after last key `(createdAt, id)` | More stable on head inserts; efficient with indexes | Sort key must have total order; updates/deletes/late inserts still need handling |
| Opaque cursor | Send server-returned `nextCursor` | Server can encapsulate position, filters, snapshot | Semantics unknown unless documented in contract; token may expire |
| Snapshot token | `snapshotId` + cursor | Pages see a fixed dataset if actually enforced by server | Snapshot has TTL/quota; requires server support |
| Change feed / CDC | `sinceSequence`/`nextChangeToken` | Suits continuous sync, handles updates/deletes | Has separate replay, retention, ordering, and backfill semantics |
| Export job | `POST /exports`, receive operation ID and static file | Large data, fixed output upon job completion | Async workflow, polling, download/cleanup, access control |

**Do not equate "has cursor" with "has snapshot."** A cursor may simply encode the last position in a live dataset; achieving a snapshot requires the server to commit to the same data version across the entire traversal.

## 5. Keyset Pagination with Total Ordering

Suppose the server uses an immutable `created_at` field and a tenant-unique ID key. Ordering:

```sql
SELECT id, created_at, status, amount_minor
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

After the first page, the last record has `(created_at, id) = (T8, 8)`. The next page must fetch only records **smaller than this pair** according to the sort order:

```sql
SELECT id, created_at, status, amount_minor
FROM orders
WHERE tenant_id = :tenantId
  AND (
      created_at < :lastCreatedAt
      OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

With PostgreSQL or a DB supporting corresponding row-value comparison, you can write `(created_at, id) < (:lastCreatedAt, :lastId)` if data-type comparison semantics match. On other DBs, use the explicit logical condition.

### 5.1. Why Is ID Needed as a Tie-Breaker?

If you only sort by `created_at DESC`, multiple orders created in the same millisecond share the same timestamp. The database is not required to return rows with equal sort keys in a stable order. A page may end in the middle of that timestamp group; the next page using `created_at < lastTimestamp` will skip records with that same timestamp.

Using **(created_at, id)** guarantees a total order if `id` is unique and both fields have well-defined ordering. If ID is a string UUID, you must verify the database comparison order against the cursor encoding order; do not assume lexicographic and binary comparisons are equivalent under all configurations/collations.

### 5.2. Keyset Reduces Drift but Does Not Eliminate All Mutations

When a new item has a sort key **greater than the cursor already passed**, keyset does not shift offsets and therefore does not duplicate boundary items solely due to earlier inserts. However:

- If a new record is inserted with a timestamp older than the cursor (backdated), it may land on unread pages.
- If a record on an unread page is deleted, it will not be returned.
- If the sort key `updated_at` changes after a record has been read, it can move and be seen again or never seen at all.
- If the filter `status=ACTIVE` changes, records can enter or leave the result set mid-traversal.
- If the consumer needs a point-in-time snapshot at time T, live keyset is **not enough**.

For reliable keyset pagination, choose keys that are **immutable or have clear versioning rules**, plus watermarks/snapshots or change feeds according to consistency requirements.

### 5.3. An Upper Watermark Locks the Initial Range, Not a Snapshot

The client can take `max(created_at, id)` at the start as an **upper bound** and traverse:

```sql
WHERE tenant_id = :tenantId
  AND (created_at, id) <= (:upperCreatedAt, :upperId)
  AND (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

This excludes new inserts **whose keys exceed the upper bound**. However, it does not prevent deleted records, updates changing filter eligibility, or late inserts with older timestamps. An upper watermark only bounds the key range; **it does not guarantee a snapshot**.

## 6. Server-Issued Cursors: Do Not Interpret the Token Yourself

Many APIs return a response like:

```json
{
  "items": [
    {
      "id": "ord-140",
      "version": 4,
      "updatedAt": "2026-12-10T10:11:12Z"
    },
    {
      "id": "ord-139",
      "version": 1,
      "updatedAt": "2026-12-10T10:10:45Z"
    }
  ],
  "nextCursor": "opaque-page-token-xyz",
  "snapshotId": "snapshot-20261210-1"
}
```

The client must treat `nextCursor` as **opaque**:

1. Pass the exact value back via query parameter or header per the contract.
2. Do not Base64-decode it to edit offsets or timestamps.
3. Do not derive the next cursor from the last item's ID if the server issues its own token.
4. Do not reuse the token across different filters, sorts, or tenants.
5. Do not log tokens containing sensitive information in URL logs or public traces.
6. Handle expired/invalid tokens using a restart or reconciliation policy, rather than skipping the failed page.

### 6.1. Illustrative Request and Response Structure

```http
GET /orders?limit=100&status=ACTIVE HTTP/1.1
Host: partner.example.com
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"ord-140","version":4}],"nextCursor":"C-2","snapshotId":"S-1"}
```

```http
GET /orders?limit=100&status=ACTIVE&cursor=C-2&snapshotId=S-1 HTTP/1.1
Host: partner.example.com
Authorization: Bearer <access-token>
```

The server side needs to define:

- Does `nextCursor == null` or an absent field mean traversal is complete?
- Can `items=[]` be returned while `nextCursor` is still present?
- Is the cursor bound to a token/session/tenant?
- How long does the snapshot live, and when is it invalidated?
- Does retrying the same cursor return the exact same page or merely an equivalent page?
- What is the maximum page size and ordering stability?
- Can `limit` change between pages?

**Do not stop solely because `items` is empty if the contract says `nextCursor` remains valid.** Conversely, enforce guards against infinite cursor loops, excessive page counts, and malformed data.

### 6.2. A Cursor Is Not Authorization

An opaque token is not a credential by itself. The backend must authenticate and authorize every request and verify the corresponding tenant/scope/filter. If the cursor contains internal positions, the server needs signatures/integrity checks or server-side state so a caller cannot escalate privileges by modifying the token. The client must never send tenant A's cursor in a request for tenant B.

### 6.3. An Expired Cursor Is a Meaningful Error

APIs may use `400 Bad Request`, `404`, `409`, or `410 Gone` to report an invalid or expired cursor depending on the contract. Distinguish **permanent cursor errors** from transient HTTP 429/503 or timeouts:

- Do not retry an expired cursor indefinitely.
- If a snapshot API exists, request a new traversal.
- If a durable checkpoint/change feed exists, resume via the server-supported mechanism.
- If partial results were already written, perform dedup/upsert/reconciliation before redoing work.
- If generating an export requiring an exact snapshot, **fail the export and restart from scratch**; do not silently stitch data from two different snapshots.

## 7. Deduplication: Define What "Same Record" Means

A result set can contain duplicates at multiple levels:

| Duplicate Type | Example | Appropriate Key |
|---|---|---|
| Same entity repeated across pages | Order `ord-42` appears on pages 1 and 2 | `(tenantId, orderId)` |
| Same entity with a newer version | `ord-42` version 3 then version 4 | Entity key + version comparison |
| Same event replayed | Event `evt-99` delivered again | `eventId` within producer scope |
| Two different events on the same entity | CREATED then UPDATED for `ord-42` | Must not filter by order ID if all events must be kept |
| Two tenants with the same local ID | A/42 and B/42 | Must include tenant/account scope |
| Same business intent across retries | Payment request with same idempotency key | Idempotency key per tenant/operation, enforced by server |

**Do not use JSON equality or body hashes as the primary identity.** Two distinct entities can have identical bodies; one entity can change its body or field order; timestamps may be rounded. Use the ID committed in the API contract and version when needed.

### 7.1. Distinguish Distinct Entities from Latest-State Merge

For the goal "list of unique orders," you can use a `Set<OrderKey>` to drop already-seen IDs. However, if a record reappears with a newer version, dropping it immediately could keep stale data.

For the goal "current state of every order," use a `Map<OrderKey, Order>` and replace the value only when the incoming version is newer.

Example:

```text
page 1: ord-42 version=3 amount=100
page 2: ord-42 version=4 amount=120

Seen-ID dedup: keeps version 3.
Version-aware upsert: keeps version 4.
```

Even version-aware upserts do not produce a consistent snapshot: different entities may be read at different points in time. It only converges toward the latest state within the observed data scope.

### 7.2. The Deduplication Unit Must Match the Operation

If a consumer needs to sum all payment events, `eventId` is the deduplication unit, **not paymentId**: one payment can have multiple valid events such as AUTHORIZED, CAPTURED, and REFUNDED. If the consumer only needs the current set of payments, `paymentId` combined with tenant and status/version may be more appropriate.

For webhooks or change feeds, producing side effects requires a **durable processed-event table** or idempotency key at the destination system. An in-memory Set does not protect across process restarts.

## 8. Java: Controlled Deduplication by Tenant and Version

This example retains the highest observed version for each `(tenant, orderId)`. `version` must be defined by the upstream as **monotonically increasing for the same entity**; do not arbitrarily use an unreliable timestamp as a version unless the upstream commits to it.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public final class OrderAccumulator {

    public record OrderKey(String tenantId, String orderId) {}

    public record Order(
            String tenantId,
            String id,
            long version,
            String status,
            long amountMinor
    ) {}

    private final Map<OrderKey, Order> byKey = new LinkedHashMap<>();

    public void accept(String requestedTenant, Order incoming) {
        Objects.requireNonNull(incoming, "incoming");
        if (!requestedTenant.equals(incoming.tenantId())) {
            throw new SecurityException("Cross-tenant order in API response");
        }
        if (incoming.id() == null || incoming.id().isBlank()) {
            throw new IllegalArgumentException("Missing stable order ID");
        }

        OrderKey key = new OrderKey(incoming.tenantId(), incoming.id());

        byKey.merge(key, incoming, (previous, next) -> {
            if (next.version() > previous.version()) {
                return next;
            }
            if (next.version() < previous.version()) {
                return previous;
            }
            // Equal-version payload conflict must not be silently accepted.
            if (!previous.equals(next)) {
                throw new IllegalStateException(
                        "Conflicting order payload at same version");
            }
            return previous;
        });
    }

    public Map<OrderKey, Order> snapshot() {
        return Map.copyOf(byKey);
    }
}
```

This code deliberately **does not use the JSON body as a key**, does not discard newer versions just because the ID was already seen, and checks the tenant on every row. If versions can reset, use a composite sequence/version defined by the provider or reconcile when conflicts are detected. If display ordering by sort key must be preserved, `LinkedHashMap` only keeps insertion order of the first key and does not re-sort when a new version arrives; sort the output after merging according to UI requirements.

### 8.1. Memory Footprint of Deduplication

Keeping all IDs in a `HashSet` or all objects in a `Map` has **O(number of unique IDs)** memory complexity. For tens of thousands of records, this may be a simple choice; for tens of millions of records, in-memory storage is no longer viable.

Alternatives:

- **Database unique constraint** `(tenant_id, order_id)` and version-aware upsert.
- Disk-backed key-value store or embedded database for long batch exports.
- Partition by tenant/range and process in multiple runs with checkpoints.
- Stream into an idempotent sink instead of holding the entire dataset in the heap.
- Use a Bloom filter only to reduce expensive lookups **when false positives are handled by actual verification**; never use a Bloom filter alone to drop items when zero-loss is required.

A Bloom filter can have false positives that mark an unseen record as "already seen"; if you drop it directly, you create **missing records**. Therefore, never use it as the sole source of truth when strict completeness is required.

### 8.2. Deduplicating at the Sink Is Better Than In-Memory for Resumable Jobs

PostgreSQL example with increasing version:

```sql
CREATE TABLE synced_orders (
    tenant_id      TEXT NOT NULL,
    order_id       TEXT NOT NULL,
    version        BIGINT NOT NULL,
    status         TEXT NOT NULL,
    amount_minor   BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

INSERT INTO synced_orders (
    tenant_id, order_id, version, status, amount_minor
) VALUES (
    :tenantId, :orderId, :version, :status, :amountMinor
)
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    status = EXCLUDED.status,
    amount_minor = EXCLUDED.amount_minor
WHERE synced_orders.version < EXCLUDED.version;
```

If the same version arrives with a different payload, this SQL does not detect the conflict: you need validation/audit logic or a hash/version constraint if required by the contract. For lower versions or replays, do not overwrite newer state with older state. This table is illustrative; a real schema needs tenant authorization, indexes, transactions, and delete rules.

**Important:** Idempotent upsert solves duplicates **that were received**, not items skipped due to offset drift. It must be combined with snapshots/keysets/change feeds.

## 9. Spring RestClient: Sequential Cursor Traversal and Version-Aware Upsert

With an API issuing opaque cursors, the client should take **`nextCursor` from the response**. Never compute offsets or synthesize cursors from deduplicated elements. Even if duplicates were removed from the business list, pagination position must advance using the original cursor returned by the server.

The sync client example below enforces a page limit, guards against repeating cursors, requires the same `snapshotId` when present, and collects the highest version of each entity. Its purpose is to illustrate the algorithm; for very large exports, write incrementally to a database rather than keeping everything in memory.

```java
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import org.springframework.web.client.RestClient;

public final class CursorOrderClient {

    public record OrderPage(
            List<OrderAccumulator.Order> items,
            String nextCursor,
            String snapshotId
    ) {}

    public interface TokenProvider {
        String accessTokenForTenant(String tenantId, String audience);
    }

    private final RestClient restClient;
    private final TokenProvider tokens;

    public CursorOrderClient(RestClient restClient, TokenProvider tokens) {
        this.restClient = restClient;
        this.tokens = tokens;
    }

    private OrderPage fetchPage(
            String tenantId, String cursor, String snapshotId) {

        return restClient.get()
                .uri(builder -> {
                    var uri = builder.path("/orders")
                            .queryParam("tenantId", tenantId)
                            .queryParam("limit", 100)
                            .queryParam("sort", "createdAt_desc_id_desc");

                    if (cursor != null) {
                        uri.queryParam("cursor", cursor);
                    }
                    if (snapshotId != null) {
                        uri.queryParam("snapshotId", snapshotId);
                    }
                    return uri.build();
                })
                .headers(headers -> headers.setBearerAuth(
                        tokens.accessTokenForTenant(
                                tenantId, "partner-orders")))
                .retrieve()
                .body(OrderPage.class);
    }

    public Map<OrderAccumulator.OrderKey, OrderAccumulator.Order> loadAll(
            String verifiedTenantId, int maxPages) {

        if (maxPages < 1) {
            throw new IllegalArgumentException("maxPages must be positive");
        }

        OrderAccumulator accumulator = new OrderAccumulator();
        Set<String> usedCursors = new HashSet<>();
        String cursor = null;
        String snapshotId = null;

        for (int pageNumber = 1; pageNumber <= maxPages; pageNumber++) {
            OrderPage page = Objects.requireNonNull(
                    fetchPage(verifiedTenantId, cursor, snapshotId),
                    "Null page response");

            if (page.items() == null) {
                throw new IllegalStateException("Missing items in page");
            }

            if (pageNumber == 1) {
                snapshotId = page.snapshotId();
            } else if (!Objects.equals(
                    snapshotId, page.snapshotId())) {
                throw new IllegalStateException(
                        "Snapshot changed during pagination");
            }

            for (OrderAccumulator.Order item : page.items()) {
                accumulator.accept(verifiedTenantId, item);
            }

            String next = page.nextCursor();
            if (next == null) {
                return accumulator.snapshot();
            }
            if (next.isBlank() || !usedCursors.add(next)) {
                throw new IllegalStateException(
                        "Empty or repeating pagination cursor");
            }

            cursor = next;
        }

        // Do not return incomplete data pretending the scan finished.
        throw new IllegalStateException(
                "Exceeded maximum pages without completion");
    }
}
```

**Important preconditions:**

- `verifiedTenantId` must come from ingress authentication/authorization; never trust raw query/header values supplied by the caller.
- `RestClient` must be configured with a trusted base URL, TLS, timeouts, connection pool, response byte limits, and logging that does not leak tokens.
- The server side must verify the tenant, audience, and access permissions; the `tenantId` parameter is only a filter, not proof of authorization.
- The illustrative API sends the same snapshot ID on each page and returns that ID in every response. If the upstream does not issue a snapshot, `snapshotId` will always be null; this traversal remains **best-effort over live data**.
- Having the same `snapshotId` does not prove the server has a real snapshot: consistency depends on the upstream implementation commitment.
- The `maxPages` cap prevents infinite traversal. Production needs `maxRows`, max bytes, and an overall deadline; large datasets require a durable sink.
- If the API can validly return the same token for a pending state, follow its specific semantics and cap the number of waits; the example above rejects repeating cursors.
- The `Set` storing cursors for cycle detection also consumes memory proportional to the number of pages. For very long traversals, limit TTL/pages and use checkpoints to avoid keeping an unbounded history.
- Do not read all pages in parallel because the next page's cursor depends on the previous page's response. Some snapshot APIs support parallel partitioning, but that requires an explicit partition contract.

### 9.1. RestClient Error Handling by Failure Category

`retrieve()` typically throws exceptions for HTTP 4xx/5xx per Spring's status handlers; DNS, TCP, TLS, or timeout failures usually surface via `ResourceAccessException` or the corresponding cause chain. Policies should classify them as:

| Case | Action |
|---|---|
| HTTP 200 and valid page | Validate, then commit rows and next cursor |
| HTTP 401 Bearer invalid_token | Refresh/re-authorize per OAuth flow and safely replay the request once |
| HTTP 403 | Stop, check permissions; do not switch tenants to "look for data" |
| HTTP 429/503 | Backoff + jitter, honor Retry-After if applicable and within deadline |
| Timeout/reset before full body received | Discard incomplete page; retry **the same cursor** within retry budget |
| HTTP 400/410 cursor invalid/expired | Stop traversal; initialize a new snapshot or reconcile per contract |
| Page returns JSON missing item ID or invalid cursor | Report protocol error, do not checkpoint |
| Snapshot ID differs across pages | Do not stitch two snapshots into a single exact export |

For a properly designed list GET, retrying the same cursor is generally allowed at the HTTP method level, but the response may differ on a live dataset. **Side-effect-safe retries do not mean replaying identical results.**

### 9.2. Limitations of Client-Side Record Aggregation

Returning a map in `loadAll` is suitable when results are small and needed for immediate inspection. If 20 million orders are loaded, keeping the map and cursor set in the heap can cause OOM. For large jobs, stream each page to a database, use unique constraints/version-aware upserts, and checkpoint. The next section describes how to avoid duplicate processing after a crash.

## 10. WebClient: Dependent Cursor Chains and Backpressure

With WebClient, fetch the next page **after** the previous page returns its cursor. Do not run an unbounded `flatMap` over all page numbers because data may shift and cursors have sequential dependencies.

A Reactor skeleton for cursor-based traversal:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<Void> synchronizeReactive(
        VerifiedScope scope,
        WebClient webClient,
        OrderSink orderSink) {

    Mono<OrderPage> first = fetchPage(webClient, scope, null, null);

    Flux<OrderPage> pages = first.expand(page -> {
        String next = page.nextCursor();
        if (next == null) {
            return Mono.empty();
        }
        return fetchPage(
                webClient, scope, next, page.snapshotId());
    });

    return pages
            .concatMapIterable(OrderPage::items)
            .concatMap(item ->
                    Mono.fromRunnable(() ->
                            orderSink.upsertIfNewer(scope, item))
                            .subscribeOn(Schedulers.boundedElastic()))
            .then();
}
```

`fetchPage`, `VerifiedScope`, `OrderPage`, and `OrderSink` here are application abstractions, not built-in Spring APIs. `fetchPage` must add query parameters safely, attach a Bearer token with the right scope/audience, apply timeouts, and enforce bounded decoding. `OrderSink.upsertIfNewer` must be idempotent and enforce unique ID/version at storage.

**Notes:**

- `expand` generating at most one next page per page creates a cursor-dependent chain; it **does not automatically guarantee a snapshot** or non-repeating cursors. You still need guards for max pages, seen/looping cursors, snapshot consistency, and deadlines inside the workflow.
- `concatMapIterable` emits items from each page; `concatMap` preserves upsert order and applies backpressure to the source per operator configuration.
- If the sink is a blocking database, offload work to a bounded scheduler/worker and cap concurrency; never block the Netty event loop.
- If the sink has a reactive API, use it instead of `Mono.fromRunnable` wrapping a blocking call.
- Do not apply `retryWhen` indiscriminately to the whole chain if it restarts traversal from the beginning after partial writes; it is safer to retry **each individual page fetch** with the same cursor and an idempotent sink.
- `take(n)` or cancelling mid-traversal must not be interpreted as "fetched all data"; record a `CANCELLED/PARTIAL` status and clean up properly.
- The pipeline above does not checkpoint the cursor after committing each page; for durable resume, combine page processing and checkpointing into a single transaction before fetching the next page.

### 10.1. Do Not Equate Backpressure with a Snapshot

Reactive backpressure limits how much data **the consumer requests at one time**; it does not freeze the upstream database. A pipeline slowly traversing live pages can still skip records if sort/filter values change. Only a properly defined snapshot or change feed solves consistency as required.

## 11. Durable Checkpoints: Preventing Data Loss or Duplicate Processing After Crashes

A 10,000-page sync job cannot restart from page 1 every time the process restarts. However, saving the cursor in the wrong order can lose data.

**Wrong:**

```text
1. Fetch page N
2. Save nextCursor of page N
3. Write rows to database
4. Crash at step 3
=> Resume from N+1, page N data may be lost
```

**Safer:**

```text
1. Fetch page N using currentCursor
2. Validate entire page and scope/snapshot/version
3. Inside ONE database transaction:
   - Upsert or record idempotent effects for each row
   - Save nextCursor, snapshotId, query fingerprint, version
4. Commit transaction
5. Fetch page N+1
```

If a crash occurs before commit, the same page is fetched again; idempotent upserts prevent duplicate side effects. If the commit succeeds, the checkpoint advances alongside the data. If the sink is an external system outside the DB transaction, use an outbox/idempotency key or at-least-once delivery with downstream deduplication; **never claim atomicity across two systems that do not share a transaction**.

### 11.1. Illustrative Checkpoint Schema

```sql
CREATE TABLE pagination_checkpoints (
    job_id          UUID PRIMARY KEY,
    tenant_id       TEXT NOT NULL,
    query_hash      TEXT NOT NULL,
    snapshot_id     TEXT,
    next_cursor     TEXT,
    pages_committed BIGINT NOT NULL DEFAULT 0,
    state           TEXT NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

`query_hash` should stably represent the filter, sort, page size, API resource, schema version, and tenant; it does not have to be a hash of the encoded URL because query parameter order may differ while semantics are identical. `next_cursor` may be an opaque secret-like value, so encrypt it at rest, do not log it verbatim, and restrict read access.

Transaction pseudocode example:

```sql
BEGIN;

-- One version-checked upsert per row of page N.
INSERT INTO synced_orders (
    tenant_id, order_id, version, status, amount_minor
) VALUES (
    :tenantId, :orderId, :version, :status, :amountMinor
)
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    status = EXCLUDED.status,
    amount_minor = EXCLUDED.amount_minor
WHERE synced_orders.version < EXCLUDED.version;

UPDATE pagination_checkpoints
SET next_cursor = :nextCursor,
    snapshot_id = :snapshotId,
    pages_committed = pages_committed + 1,
    state = :state,
    updated_at = NOW()
WHERE job_id = :jobId
  AND tenant_id = :tenantId
  AND query_hash = :queryHash
  AND next_cursor IS NOT DISTINCT FROM :currentCursor;

-- Commit only if checkpoint update affected exactly 1 row;
-- if 0 rows, another worker changed it or the lease is invalid.

COMMIT;
```

Real code must execute all upserts in a single transaction and lock/claim the job or use CAS/fencing tokens to prevent **two workers from processing the same job and writing checkpoints concurrently**. The pseudocode is illustrative only. When `nextCursor == null`, mark status completed after committing the last page; do not leave the job in `RUNNING` indefinitely.

### 11.2. Resume and Cursor Expiry

When the process restarts:

1. Load the checkpoint by `jobId + tenant + query fingerprint`, and verify authorization.
2. Check state and snapshot/cursor TTL against the contract.
3. Create the client with the same resource, filter, sort, and page size.
4. Fetch from `nextCursor`; if a page is replayed, the sink is idempotent.
5. If the cursor expired, **do not jump to a guessed offset**. Initialize a new traversal or switch to a change-feed/reconciliation flow.
6. For exports requiring an exact snapshot, restart the export **from the beginning with a single new snapshot**, creating a new output; do not stitch multiple snapshots.

If only offset paging is available on live data, an offset checkpoint cannot prove traversal has no gaps after inserts/deletes. If the upstream has a delta API, you can run a full scan and then apply changes from a watermark to converge to the latest state, using rules that include all boundary changes.

## 12. Handling Updates, Deletes, and Late-Arriving Data

Duplicates are one problem; **disappearing or mutating records** are usually harder.

### 12.1. Updates: Which Version Is "Correct"?

If the client observes:

```text
ord-42 version 4 -> status PENDING
ord-42 version 5 -> status PAID
ord-42 version 4 -> status PENDING  (stale page retry)
```

A conditional upsert `incoming.version > stored.version` keeps the final state at PAID, preventing stale replays from reverting it to PENDING. This only holds when `version` increases monotonically per entity and the provider does not reset counters.

If the upstream **does not provide a version**, you can use `updatedAt`, provided you understand clock skew, precision, same-timestamp updates, and mutations that do not bump the timestamp. For critical workflows, use ETags/resource versions, sequences, or reconciliation.

### 12.2. Deletes: A Missing Item Does Not Mean It Was Deleted

If an order was synced last week but **does not appear** in today's live scan, there are several possible reasons:

- The order was deleted.
- The order's filter attributes changed and it no longer matches `status=ACTIVE`.
- The client skipped it due to pagination drift.
- The job did not scan enough pages or timed out.
- The API applied new authorization filters that hide the resource.
- The snapshot/cursor expired and the client inadvertently stitched separate scans.

Therefore, **do not bulk-delete "unseen" rows solely after an inconsistent live scan**. Only delete if you have a reliable completed full snapshot, a versioned delete/tombstone event, or an endpoint confirming the resource was deleted.

### 12.3. Change Feeds and Tombstones

A change feed may return:

```json
{
  "changes": [
    {"eventId":"ev-100","entityId":"ord-42","version":5,"type":"UPDATED"},
    {"eventId":"ev-101","entityId":"ord-43","version":7,"type":"DELETED"}
  ],
  "nextChangeToken": "change-token-234"
}
```

Deduplicate by `eventId` to avoid processing the same event twice, while applying `entityId + version` so stale updates cannot overwrite newer state. For deletes, store a tombstone/version or conditionally delete only when the incoming version is newer than the stored one.

**Do not use `entityId` to deduplicate distinct events**: CREATE, UPDATE, and DELETE can all be valid events for the same entity.

### 12.4. Backfill + Delta to Avoid Losing Changes

A common strategy when supported by the upstream:

1. Obtain a change token/watermark `W0` at the start of the backfill, per provider semantics.
2. Scan the full dataset (preferring a snapshot) and perform version-aware upserts.
3. After backfill, replay all changes from `W0` to the present, including updates and tombstones.
4. Use event IDs and version-aware upserts to eliminate duplicates and avoid writing stale data.
5. Checkpoint the change token after committing all events of a page/batch.

Crucial precondition: the change feed must retain all events since `W0` within the retention window; ordering/watermarks must not create gaps due to late commits. If the provider only filters `updatedAt >= time` at second precision and late writes exist, use an overlap window + dedup rather than strict greater-than, which could drop same-timestamp events. Accuracy depends on the provider contract.

## 13. Data Aggregation: Count Distinct Before Computing Results

A client might use pagination to compute total revenue:

```text
Page 1: order A amount=100, order B amount=200
Page 2: order B amount=200, order C amount=300
Naive sum = 800
Distinct sum = 600
```

If order B gets a newer version with amount=220:

```text
Page 1: order B version=1 amount=200
Page 2: order B version=2 amount=220
```

Summing every item is wrong; simply dropping duplicates by ID is not necessarily right either. For current-state totals, merge by version and sum over unique entities—or better yet, use **server-side aggregation over a consistent snapshot**.

### 13.1. Count Different Quantities Separately

| Metric | Meaning |
|---|---|
| `http_pages_fetched` | Number of HTTP page responses received completely |
| `raw_rows_received` | Total items before dedup; may include duplicates |
| `distinct_entity_ids` | Number of unique IDs within the proper tenant/scope |
| `versions_seen` | Number of distinct entity versions observed |
| `duplicates_ignored` | Number of identical ID + version replays discarded |
| `stale_versions_ignored` | Number of updates older than stored state |
| `final_business_total` | Total over final entities per business rules |

`raw_rows_received - distinct_entity_ids` does not always equal the number of duplicates in an event sense: one entity may appear in multiple valid versions. Define metrics according to the data model.

### 13.2. When Exact Point-in-Time Totals Are Required

When the business requires "revenue as of 23:59:59 on day D" or an export suitable for reconciliation, consider:

- A server-side report/aggregation endpoint running on a transaction snapshot.
- An export job producing an immutable file with snapshot ID/checksum and metadata.
- A database snapshot/consistent read provided by the upstream for the whole traversal.
- CDC/change feed with watermarks and reconciliation.
- Computing separately on a local synchronized store whose consistency is verified.

**Do not fetch live pages over 20 minutes and label the result "snapshot at 10:00"** unless the server guarantees it.

## 14. Timeouts, Retries, Rate Limits, and Security in Traversal

A long traversal is a chain of many HTTP calls. If each page has a 5-second timeout, 1,000 pages can take a very long time; you need an overall job deadline and per-attempt budgets.

### 14.1. Deadline Allocation

```text
Job deadline
  -> page fetch deadline
      -> connection acquire / connect / response timeout
      -> retry backoff
  -> decode + validate page
  -> upsert + checkpoint transaction
```

Do not start the next page if too little time remains to fetch and commit meaningfully. When the caller cancels:

- Stop fetching new pages.
- Cancel the HTTP exchange and close the response body per client API.
- If currently committing a page, ensure the transaction completes or rolls back cleanly.
- Do not checkpoint `nextCursor` if the page was not fully written.
- Record `CANCELLED/PARTIAL` status; do not report `COMPLETED`.

### 14.2. Retry at the Right Unit

For GET pages:

- Transport error after half the response body arrived: discard the incomplete page, retry **the same cursor**.
- HTTP 429/503: backoff with jitter, honoring `Retry-After` and the deadline.
- HTTP 401 invalid_token: refresh via OAuth flow, replay the page GET once per policy.
- Cursor invalid/expired: do not retry the same cursor indefinitely.
- Response decoded but DB commit failed: roll back and retry idempotent upsert before advancing the cursor.
- If live responses differ between two attempts, version-aware merging reduces harm but does not restore a snapshot.

Avoid having every layer (application, SDK, proxy) retry independently, causing request amplification. Measure actual total attempts. For endpoints with side effects (e.g., creating an export job via POST), use a dedicated idempotency key/operation ID.

### 14.3. Protecting Tenants and Cursors

- Use Bearer tokens with the proper audience/scope; do not send resource A's token to host B via redirects.
- Cursors must belong to the right tenant, filter, and authorization; never reuse them across users/tenants.
- Do not build URLs by manually concatenating unencoded cursors into query strings; use `UriBuilder`/URI templates.
- Restrict hosts/redirects and prevent SSRF when APIs return absolute next URLs.
- Never log raw cursors, Authorization headers, cookies, or PII from responses.
- Verify item schema/tenant ID even on HTTP 200: server bugs or out-of-scope data must **fail closed**, never leak into the local store.

### 14.4. Do Not Let a Single Page Response Exhaust the Heap

If page size = 10,000 and each item contains a large blob, `body(Page.class)` can allocate a huge object graph. Choose page size based on SLO, memory, and API quota. Cap response size, items per page, and total bytes. For NDJSON streams or export file downloads, use a streaming parser/BodyHandler, close the body, and checkpoint in batches; do not assume JSON array pagination is inherently memory-safe.

## 15. Observability and Operations

Track both progress and correctness:

| Metric/Field | Purpose |
|---|---|
| `page_requests_total` and `page_retries_total` | Number of requests and retries, by upstream/status category |
| `cursor_advance_total` | Pages committed and cursors actually advanced |
| `cursor_repeat_or_cycle_total` | Detect API bugs/infinite loops |
| `cursor_expired_total` | Retention/snapshot expired mid-traversal |
| `raw_items_total` | Total items received |
| `duplicate_ids_total` | Entities duplicated across pages |
| `stale_versions_total` | Versions older than local state |
| `same_version_conflicts_total` | Payload conflicts at the same version |
| `snapshot_mismatch_total` | Server returned inconsistent snapshot ID |
| `items_persisted_total` | Entities actually upserted |
| `checkpoint_age_seconds` | Time since last cursor commit |
| `traversal_duration_seconds` | Job completion time |
| `reconciliation_lag_seconds` | Delay in applying changes relative to source |
| `http_pool_pending` / `active` | Detect connection pool contention slowing pages |

Log the operation ID, controlled tenant reference, page number, resource, retry reason, snapshot hash/opaque cursor fingerprint instead of raw tokens, outcome, and item count after deduplication. Metric tags should have low cardinality; never put raw order IDs, cursors, tokens, or unbounded tenant IDs in labels.

### 15.1. Anomalies That Should Trigger Alerts

- Sudden spike in duplicate rate after an API deployment.
- Consecutive non-advancing cursors or empty pages with repeating next cursors.
- Job hitting its deadline even though upstream has few records.
- Total business count diverging from authoritative server-side reports.
- Snapshot tokens expiring mid-run too frequently.
- Checkpoint stalled while HTTP page retries climb.
- Non-zero rate of version conflicts or cross-tenant responses.
- Local data showing zero delete tombstones for days despite upstream deletes.

Never measure success solely by HTTP 200 rate. A job can receive all 200s and still **skip records or double-count totals**.

## 16. Testing When Server Data Mutates Between Pages

### 16.1. Offset Drift Test: Duplicates

Initialize server-side data:

```text
[10, 9, 8, 7, 6, 5]  (DESC, size=3)
page 1 offset=0 -> [10, 9, 8]
INSERT 11
page 2 offset=3 -> [8, 7, 6]
```

Assert that the client detects or filters duplicate 8. **Do not claim the entire scan is complete** after filtering duplicates: new ID 11 may not have been seen in the running traversal.

### 16.2. Offset Drift Test: Missing Records

```text
[10, 9, 8, 7, 6, 5]
page 1 -> [10, 9, 8]
DELETE 10
page 2 offset=3 -> [6, 5]
```

Assert that ID 7 is missing in the offset-based result, proving that a deduplication Set does not solve consistency. If the API supports snapshot mode, repeat the test with the same snapshot ID and assert every record in the snapshot appears once.

### 16.3. Keyset and Tie-Breaker Tests

- Create 100 items with the same `createdAt` and different IDs.
- Traverse with page size = 7 using sort `createdAt DESC, id DESC`.
- Assert every ID in the snapshot dataset appears, and the cursor decreases monotonically by key.
- Insert an item with a key greater than the cursor mid-traversal: already-passed boundaries do not shift.
- Insert a backdated item or mutate a sort key: document the limitations of live keyset.
- Verify the server enforces tenant/filter rules and does not use `>=`, which causes infinite boundary loops.

### 16.4. Duplicate and Version Conflict Tests

```text
page 1: A version 1, B version 2
page 2: B version 2, C version 1
page 3: A version 3, B version 1
```

Upsert result:

- A retains version 3.
- B retains version 2; version 1 is treated as stale.
- C retains version 1.
- Each `(tenant, id)` key has at most one row in the final state.

If A version 3 reappears with a different payload, the test must detect the conflict rather than arbitrarily picking the last record.

### 16.5. Retry and Crash Recovery Tests

1. Server returns full page 1; client commits rows + nextCursor.
2. Page 2 cuts off mid-body: do not checkpoint page 2.
3. Retry the same cursor for page 2; server returns full page.
4. Crash after upsert but before commit: transaction rolls back or upsert is idempotent.
5. Restart worker, read checkpoint, and resume without skipping a page.
6. When the cursor expires, the job restarts/reconciles per contract rather than pretending page 3 completed.
7. Verify final distinct IDs and versions; **count actual side effects**, not just call counts.

### 16.6. Comprehensive Test Matrix

| Scenario | Expected Behavior |
|---|---|
| Insert at head between pages 1 and 2 | Offset may duplicate; keyset does not shift due to head inserts |
| Delete before offset | Offset may skip; dedup does not recover missing items |
| Sort key updated | Record may move across pages; snapshot/change feed needed for consistency |
| Items with equal sort timestamps | ID tie-breaker prevents non-deterministic ordering |
| Same entity appears in multiple versions | Version-aware upsert; do not keep stale state |
| Same event ID replayed | Side effect is not executed twice |
| Same entity has multiple event IDs | Valid events are not dropped just because entity ID matches |
| Tenant A and B share order ID | Dedup/cache keys are tenant-isolated |
| Snapshot ID differs across pages | Fail; do not stitch exports |
| Empty page while next cursor present | Per contract: continue with guards |
| Cursor repeats multiple times | Fail with error; no infinite loop |
| Cursor expired/invalid | Restart/reconcile; do not retry indefinitely |
| GET page times out mid-body | Discard incomplete page; retry same cursor |
| HTTP 429 + Retry-After | Respect backoff and deadline |
| Crash before committing checkpoint | Do not skip uncommitted page |
| Crash after commit | Resume from saved cursor; sink does not duplicate |
| Late-arriving delete tombstone | Compare version before deleting |
| Page size/response size exceeds limit | Stop safely; no OOM |
| Caller cancels | Do not fetch new pages; do not checkpoint uncommitted work |
| User permissions/tenant change mid-traversal | Fail closed or reauthorize per contract |

## 17. Lab Exercise: Syncing a Continuously Written Orders API

**Context:** The Partner Orders API has 300,000 orders per tenant. Hundreds of orders are created, updated, or deleted every second. The client runs Java 17 and Spring RestClient/WebClient. The API currently supports offset pagination, while a newer version offers an opaque cursor with an optional snapshot token and a change feed with 7-day retention. The local system must sync data without double-counting revenue and must resume cleanly after pod restarts.

**Implementation requirements:**

1. Simulate offset drift with ID list `[10,9,8,7,6,5]`, inserting and deleting between two HTTP calls; explain why a Set cannot fix missing records.
2. Choose the goal: live UI list, exact snapshot export, or local eventual sync. Document guarantees and trade-offs.
3. Define the API contract: sort with ID tie-breaker, limit, nextCursor, snapshotId, cursor TTL, error statuses, and filter/tenant binding.
4. Build `CursorOrderClient` with maxPages, deadline, body-size limit, and cursor guards; do not modify opaque tokens.
5. Use `(tenant_id, order_id)` as the business key, upserting by version; detect same-version payload conflicts.
6. Write rows + next cursor + snapshot ID in a single database transaction; restart the worker from the durable checkpoint.
7. If a cursor expires, do not stitch data from a different snapshot; start a new traversal or use the change feed per contract.
8. Handle deletes via tombstones/versions or full snapshot reconciliation; never delete based on an incomplete offset scan.
9. When sync finishes, calculate total revenue from unique latest-state orders or a snapshot aggregation endpoint, not by summing raw page rows.
10. Apply rate limits, retry backoff/jitter, tenant-scoped OAuth tokens, timeouts, and connection pooling; never mix filters or tokens across pages.
11. Write integration tests with a fake server mutating data after page 1, truncating bodies, testing retries, cursor expiry, backdated inserts, equal timestamps, and concurrent workers.
12. Monitor duplicate rates, snapshot mismatches, cursor age, checkpoint lag, stale versions, and duration.

**Acceptance criteria:** The client never duplicates side effects on replay; never double-counts entities; never overwrites a newer version with an older one; explicitly recognizes when live paging **cannot guarantee completeness**; marks the job successful only when traversal and commits satisfy the contract; and never skips uncommitted pages on restart.

## 18. Common Mistakes and Summary

- **"HTTP 200 on every page means the sync is complete."** False: data may mutate between calls.
- **"Incrementing offset by a fixed amount never skips records."** False: inserts/deletes before the offset shift pages.
- **"Filtering duplicates with a Set solves everything."** False: a Set cannot recover skipped items.
- **"Having a cursor means having a snapshot."** False: many cursors only describe a position on live data.
- **"ORDER BY created_at is stable."** False if multiple records share a timestamp; an ID tie-breaker is needed.
- **"Keyset is always snapshot-consistent."** False: deletes, mutable sort keys, and late inserts still affect it.
- **"An upper watermark prevents all mutations."** False: it only bounds the key range, not backdated writes or deletes.
- **"Same ID with a higher version is a useless duplicate."** False: it may be newer data that must be upserted.
- **"Only one event should be processed per entity ID."** False: one entity can have many valid events.
- **"JSON hash is a stable ID."** False: body/serialization changes or distinct entities can share payloads.
- **"A Bloom filter is enough to guarantee no records are lost."** False: false positives can drop unseen items.
- **"Save nextCursor before processing the page."** False: a crash can skip an entire page.
- **"Retrying the entire reactive pipeline is always safe."** False: traversal may restart from scratch after side effects already occurred.
- **"If a cursor expires, just increment the offset to continue."** False: switching semantics can skip or duplicate data.
- **"A record not seen in a live scan must have been deleted."** False: it may have been skipped, filtered out, or missed before job completion.
- **"Summing all raw items gives accurate revenue."** False: duplicates, versions, and read timing skew totals.
- **"Use multiple threads to fetch dependent cursors."** False: the next cursor is unknown until the prior response arrives.
- **"Checkpoints and sinks in two separate systems are automatically atomic."** False: you need a shared transaction or idempotency/outbox/reconciliation.

**Remember:** Paginating over HTTP on a mutating dataset is a **consistency** problem, not just splitting item counts. Offsets drift; keysets reduce drift from head inserts but do not create snapshots; cursors only provide the guarantees declared by the server. Define entity/event identity, tenant scope, and versioning; deduplicate and merge with the right semantics; use snapshots/change feeds when strict completeness is required; checkpoint alongside durable writes; and proactively test inserts, deletes, and reordering between pages.

**Self-check:**

1. After receiving page 1 `[10,9,8]`, why can inserting 11 cause page 2 offset 3 to return 8? Why does deleting 10 cause ID 7 to be skipped?
2. Why can keyset pagination on `created_at` alone skip records with the same timestamp? What is the query predicate for `(created_at,id) DESC`?
3. If an API returns `nextCursor` and `snapshotId`, what must be confirmed in the contract before calling it a true snapshot?
4. If order version 2 appears then version 4, why might `Set<orderId>` keep the wrong data?
5. With a change feed, when do you use event ID and when do you use entity ID + version?
6. Why must the `nextCursor` checkpoint be committed together with page data? If a crash occurs between commit and retry, what protects side effects?
7. When an API returns HTTP 410 for an expired cursor, why must you not guess an equivalent offset?
8. Why does an entity failing to appear in a live scan not prove it was deleted?
9. When exact total revenue at time T is needed, why is summing live pages insufficient?
10. Beyond HTTP status codes, what must a test assert to prove traversal neither processes duplicates nor silently skips records?
