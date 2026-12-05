# Tuning Fetch Size, Result Limits, and Controlled Pagination

An endpoint listing transaction history may display only 20 rows on screen, yet if the storage layer reads hundreds of thousands of records before slicing the list in Java, the application still pays massive network, CPU, memory, and latency costs. With **Spring Data Cassandra**, the problem is even sharper because data lives across multiple replicas and is partitioned by partition key: an improper read can pile load onto oversized partitions or trigger numerous round-trips to Cassandra.

In the **Performance** chapter, this lesson focuses on three distinct control knobs:

1. **Fetch size / page size:** the maximum number of rows transferred from Cassandra per fetch, subject to actual driver/server limits.
2. **Result limits:** the maximum number of rows a single query and a single HTTP request are allowed to read and return.
3. **Controlled pagination:** fetching the next page only when genuinely needed, preserving paging state, partition context, and query predicates while preventing unbounded read loops.

The goal is not simply to pick the smallest possible fetch size. You must balance response time, network round-trips, memory, row size, concurrency level, and Apache Cassandra's distributed behavior.

## 1. Start from the Query and Partition Key

Suppose an application stores account activity by month. The API needs to fetch the newest events for **one account in a given month**, with a "Load more" action.

A table designed for this query:

```sql
CREATE TABLE events_by_account_month (
    tenant_id text,
    account_id uuid,
    month_bucket text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    summary text,
    PRIMARY KEY (
        (tenant_id, account_id, month_bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Meaning of this schema:

- `(tenant_id, account_id, month_bucket)` is the **composite partition key**. Queries must supply all three values.
- `occurred_at` and `event_id` are **clustering columns**, sorting rows by descending timestamp and then by ID to break ties between events with identical timestamps.
- `month_bucket`, such as `2026-11`, prevents an account from growing into an unbounded partition. A month can still grow too large if an account has exceptionally high traffic; monitor partition size to consider narrower buckets.
- `summary` is the returned data; avoid `SELECT *` if the API needs only a few columns.

Query reading by exact key:

```sql
SELECT occurred_at, event_id, event_type, summary
FROM events_by_account_month
WHERE tenant_id = ?
  AND account_id = ?
  AND month_bucket = ?
LIMIT 120;
```

Default ordering within a partition follows the declared clustering order. This example requires neither a full table scan nor `ALLOW FILTERING`.

**Distinguish clearly:** fetching the first page of *one partition* is completely different from "fetching the 20 newest events across the entire system." The latter is a different access pattern, typically requiring a separate read table or aggregation layer. Changing fetch size cannot fix an inappropriate partition key model.

## 2. Distinguish Four Types of Limits

| Mechanism | Scope of Effect | Purpose | What It Does Not Guarantee |
| --- | --- | --- | --- |
| CQL `LIMIT 120` | Total rows the query is allowed to return | Prevents one query from returning excessive rows across pages | Does not cap all Cassandra server resources spent finding matching rows |
| Driver `setPageSize(20)` | Requested page size | Tunes data volume per fetch and number of round-trips | Does not guarantee every page has exactly 20 rows; the server may return fewer |
| HTTP `size=20`, server-side cap | Items exposed per API call | Enforces response contract and load budget | Does not automatically shrink database reads if code still iterates through the whole `ResultSet` |
| End-to-end process budget | Pages, rows, bytes, duration, and query count | Blocks jobs/consumers from unbounded reads or infinite retries | Does not substitute for proper partition and query design |

For example: `LIMIT 120` combined with `setPageSize(20)` allows **at most 120 rows across the entire query**, fetched page by page. For 55 matching rows, the page count is roughly three, though page splits can depend on byte-size thresholds and server serving behavior. `LIMIT` is **not** "120 rows per page."

Conversely, setting `setPageSize(20)` alone **does not mean** the overall query is capped at 20 rows. If the application keeps requesting subsequent pages, it can still traverse the entire partition.

### Questions to Answer Before Picking Values

1. Does the endpoint need to render **one page**, or must it actually process **every** result?
2. What are the average and `p95` row sizes in bytes? Do rows contain collections or large text?
3. Does the query always stay inside an appropriately bucketed partition?
4. What is the network latency between the application and Cassandra; how often do users click "Load more"?
5. How many concurrent requests fetch pages simultaneously? Are parallel workers bounded?

Optimizing a single query by raising fetch size while letting 500 concurrent requests drain every page automatically can sharply increase cluster pressure.

## 3. Paging Lifecycle in Cassandra

Cassandra paging works through a **paging state** exchanged between server and driver. The application uses that state to resume the same query, rather than sending a page number and asking the database to skip `offset` rows.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API / Use case
    participant D as Cassandra Driver
    participant C as Cassandra
    U->>A: GET events?size=20
    A->>D: CQL + partition + pageSize=20
    D->>C: Fetch first page
    C-->>D: Rows + paging state
    D-->>A: Current page
    A-->>U: items + nextCursor
    Note over U,A: Only when the user needs the next page
    U->>A: GET events?cursor=...
    A->>A: Validate cursor and tenant authorization
    A->>D: Same query + paging state
    D->>C: Fetch next page
    C-->>D: Rows + next paging state
    A-->>U: items + nextCursor (if more remain)
```

Two driver usage patterns must be clearly understood:

- **Synchronous (`ResultSet`):** the Java Driver can automatically request subsequent pages as the application continues iterating over rows. Calling `resultSet.all()` or looping `for (Row row : resultSet)` to the end pulls all available results across multiple fetches. Setting a page size does not prevent this behavior.
- **Asynchronous (`AsyncResultSet`):** `currentPage()` exposes only the rows in the current page. Call `fetchNextPage()` only when the application genuinely wants to advance, or extract the current page's paging state to serve a later request.

Here is a common performance bug:

```java
// PRONE TO HEAVY LOAD: page size is 20,
// yet .all() can still fetch all remaining pages automatically.
// Variables tenantId, accountId, monthBucket are supplied by the use case.
ResultSet resultSet = session.execute(
        SimpleStatement.builder("""
                SELECT occurred_at, event_id, event_type, summary
                FROM events_by_account_month
                WHERE tenant_id = ? AND account_id = ? AND month_bucket = ?
                LIMIT 120
                """)
                .addPositionalValues(tenantId, accountId, monthBucket)
                .setPageSize(20)
                .build());
List<Row> everything = resultSet.all();
List<Row> first20 = everything.subList(0, Math.min(20, everything.size()));
```

The bug lies in **consuming everything first and then slicing**, not in the number `20`. For an endpoint needing only one page, use the driver or framework's paging API and return strictly the current page.

## 4. Java Driver 4.x Example: Reading Strictly One Page

This core example fits inside a persistence adapter beneath a Spring Data Cassandra application. It uses `CqlSession` asynchronously to avoid automatically draining multiple pages. Wrapping the token for external HTTP clients is covered in the next section.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.PagingState;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletionStage;

record EventView(
        UUID eventId,
        Instant occurredAt,
        String eventType,
        String summary
) {}

record EventPage(List<EventView> items, PagingState nextState) {}

final class CassandraEventReader {
    private static final int PAGE_SIZE = 20;
    private static final String CQL = """
            SELECT occurred_at, event_id, event_type, summary
            FROM events_by_account_month
            WHERE tenant_id = ?
              AND account_id = ?
              AND month_bucket = ?
            LIMIT 120
            """;

    private final CqlSession session;

    CassandraEventReader(CqlSession session) {
        this.session = session;
    }

    CompletionStage<EventPage> readOnePage(
            String tenantId,
            UUID accountId,
            String monthBucket,
            PagingState state
    ) {
        SimpleStatement statement = SimpleStatement.builder(CQL)
                .addPositionalValues(tenantId, accountId, monthBucket)
                .setPageSize(PAGE_SIZE)
                .build();

        if (state != null) {
            statement = statement.setPagingState(state);
        }

        // Do not call fetchNextPage() within this request.
        return session.executeAsync(statement).thenApply(result -> {
            List<EventView> items = new ArrayList<>();
            for (Row row : result.currentPage()) {
                items.add(new EventView(
                        row.getUuid("event_id"),
                        row.getInstant("occurred_at"),
                        row.getString("event_type"),
                        row.getString("summary")));
            }

            PagingState next = result.hasMorePages()
                    ? result.getExecutionInfo().getPagingState()
                    : null;
            return new EventPage(List.copyOf(items), next);
        });
    }
}
```

The code converts only rows from the **current page** into DTOs. `EventPage.nextState()` is an **internal** driver state; endpoints should never expose this value directly without wrapping and protecting it. Externally, the API should return only the required fields, such as:

```json
{
  "items": [
    {
      "eventId": "a76d40dc-b4da-4b1d-b05c-b478a7438d4e",
      "occurredAt": "2026-11-25T03:10:00Z",
      "eventType": "LOGIN",
      "summary": "Login succeeded"
    }
  ],
  "nextCursor": "<opaque-signed-token-or-null>"
}
```

This is an **illustrative response**, so the item count is just an example. When `nextState == null`, return `nextCursor: null` and stop. If the client never requests the next page, no threads are held open and no extra fetches occur.

**Note:** `pageSize` is a request hint to the driver/server, not a hard guarantee of received row count. Conditions such as per-page byte limits, oversized rows, or tombstones can affect actual page size. The API must handle a page returning fewer than 20 rows while **still having a paging state**; never infer "end of data" simply because `items.size() < 20`.

## 5. Cursors Must Be Bound to Query and Access Scope

Paging state is an **opaque** token: the application must neither parse its internals nor forge new tokens. A continuation token must match the exact CQL statement and bind parameters. If `tenant_id`, `account_id`, `month_bucket`, limits, filters, or sort order change, the old token is no longer a valid cursor for the new query.

For a stateless HTTP API, a cursor can include:

| Application-Layer Cursor Attribute | Purpose |
| --- | --- |
| Cursor format version | Allows evolving encoding without misreading legacy tokens |
| Tenant ID and authenticated identity/principal | Binds the cursor to the authorized scope |
| Hash of query and filter parameters | Prevents reusing a cursor on a different query |
| Page size and limit budget | Prevents clients from altering size and inflating query cost |
| Expiration timestamp | Bounds token lifetime and reliance on stale state |
| Driver-generated paging state | Resumes the exact read position |

Package and **sign for integrity using HMAC or an equivalent signing mechanism**; if the token contains sensitive data, encrypt it or store state server-side and return a lookup ID. Signature verification does not replace per-request authorization checks. Never log raw tokens into observability systems without clear need and controls.

A clean processing flow:

1. Authenticate the caller and verify account/tenant read permissions **before querying Cassandra**.
2. For the first page, build the query with filter parameters and a server-enforced page size.
3. For subsequent pages, verify signature, expiration, identity, query hash, and allowed limits; extract the paging state.
4. Resend the **exact same** CQL query, parameters, and limit; swap only the paging state.
5. Return the current page and a new cursor if the driver indicates more data remains.

Endpoints like `GET /events?page=5000` are unsuitable if the API must read and discard 4,999 pages to serve the last one. Prefer `GET /events?cursor=...` and "Load more." If jumping to a specific timestamp is required, design an endpoint taking a timestamp as a **keyset query**, such as `occurred_at < ?` within a partition alongside tie-breaker keys for duplicate timestamps. Keyset pagination and paging state are separate mechanisms and must be tested independently.

## 6. Limits at Three Checkpoints: Query, Request, and Multi-Page Loops

The API should enforce limits via server configuration rather than trusting client-supplied values directly:

```java
static int normalizePageSize(int requested) {
    if (requested < 1) {
        throw new IllegalArgumentException("page size must be positive");
    }
    return Math.min(requested, 100);
}
```

This example caps **maximum page size at 100**, though the concrete threshold must come from measurements. In production, you might default to 20 and cap at 50 if rows are large, or use higher values when rows are tiny and network latency is high.

For export or batch jobs that genuinely must traverse many pages, enforce alongside the total row cap:

- **Maximum page count** per job or run; stop immediately once the budget is exhausted.
- **Overall deadline** across all pages, not just per-CQL-statement timeouts.
- **Byte and memory caps:** process each batch and flush downstream instead of accumulating everything into a `List`.
- **Concurrent Cassandra request limits** and backpressure when downstream consumers slow down.
- **Checkpoints** saved at reliable boundaries if the job supports restarts; accept that paging state is lifecycle- and query-dependent, never treating it as permanent durable storage keys.

Pseudocode for a controlled multi-page consumer:

```text
remainingRows = 2000
remainingPages = 50
cursor = null
deadline = now + processingBudget

while remainingRows > 0 and remainingPages > 0 and now < deadline:
    page = readOnePage(cursor)          # Query only one page
    processAndPersist(page.items)       # Complete downstream processing before reading further
    remainingRows -= page.items.size
    remainingPages -= 1
    if page.nextState is null:
        break
    cursor = page.nextState

if cursor is not null and budgetExhausted:
    return PARTIAL_WITH_RESUME_POLICY
return COMPLETE
```

If business rules require **exactly-once** processing, persist the cursor only after downstream processing and writes for that page succeed. Still, a process can crash between downstream persistence and checkpointing: ensure **idempotency/deduplication** by `event_id` or design safe retries. A paging token by itself does not create a distributed transaction between Cassandra and the downstream sink.

## 7. Spring Data Cassandra: Repositories, `Slice`, and `CassandraTemplate`

In Spring Data Cassandra, you can use `CassandraRepository` or `CassandraTemplate` to work with entities and queries modeled around the partition key. When returning multi-page lists, prefer **next-page navigation via paging state** rather than simulating offset-based pagination.

For repository queries supporting paging in your Spring Data version, the conceptual flow is:

```text
firstPageable = CassandraPageRequest.first(20)
slice = repository.findByPartitionKey(..., firstPageable)

return slice.getContent(), slice.hasNext()
    ? slice.nextPageable()
    : noNextPage
```

This is **illustrative pseudocode**, not a verbatim method signature to copy: repository method names depend on your entity, annotations, and Spring Data Cassandra version. `CassandraPageRequest` and `Slice.nextPageable()` advance across an existing cursor; consult documentation for your project's exact version before deciding how to serialize tokens for the API.

Distinguish return types:

- **`List<T>`:** suitable when results are clearly bounded by the query and small in scale; carries no built-in continuation cursor.
- **`Slice<T>`:** well suited for "Load more" UIs, since it primarily indicates whether another page exists without forcing a total record count.
- **`Page<T>`:** usually tied to total element/page counts; in Cassandra, computing totals can be expensive or unsuitable for distributed data. Never run `COUNT(*)` over large partitions just to render "page 1/5000."
- **`Stream` / reactive `Flux`:** helpful for per-element processing, yet `collectList()` or draining to completion can still buffer the whole dataset. Backpressure and fetch size must be verified against real API behavior.

With `CassandraTemplate`, `Query`/`Slice` APIs and paging options vary across Spring Data releases. When the framework does not expose the exact page contract needed, isolate a narrow `CqlSession`-backed adapter for that query while keeping the domain layer behind the same reader interface.

**A common design mistake** is returning `Page<T>` solely to obtain total-page metadata, even though Cassandra has no constant-cost equivalent to relational `OFFSET/LIMIT`. Prefer returning `items + nextCursor`.

## 8. Choosing Fetch Size from Measurements, Not Intuition

For the same 200-row dataset:

| Page size | Theoretical Fetch Count | Pros | Potential Cost |
| --- | ---: | --- | --- |
| 10 | ~20 | Small memory per page, fast first response for short screens | Many round-trips if reading all rows |
| 25 | ~8 | Balanced for common list screens | Still needs extra fetches when users keep scrolling |
| 100 | ~2 | Fewer round-trips in batch processing | Higher per-fetch payload spikes, potentially slower first page |
| 200 | ~1 | Useful for certain batch jobs and tiny rows | Can pressure memory/network under high concurrency |

The fetch counts in the table are **estimates** assuming every page reaches the requested size. Do not write tests asserting "must take exactly 8 round-trips" because the server may split pages by byte size or actual row distribution.

For example, with 100 concurrent requests each receiving 50 rows averaging 4 KiB: raw page data alone in memory can reach roughly `100 × 50 × 4 KiB = 20,000 KiB` (nearly 19.5 MiB), **excluding** Java objects, deserialization, driver buffers, and downstream copies. Quadrupling page size without lowering concurrency can push peak memory pressure substantially higher.

A practical benchmark method:

1. Build representative data matching real row-size, partition-size, and traffic distributions.
2. Hold query, consistency level, concurrency, and environment constant; test several page sizes, such as 20/50/100.
3. Measure **time to first page**, `p95/p99` latency, round-trips per query, bytes transferred, CPU/heap, GC, timeouts, and retry rates.
4. Separate "users usually view only page one" from "batch jobs draining everything," because the two paths often need different fetch sizes.
5. Pick the value yielding acceptable total cost, then re-verify under high concurrency and `p95/p99` targets.

There is no universally optimal `fetch size = 100` for every table and query. Driver defaults are merely starting points.

## 9. Factors That Keep Paging Slow Even with Limits

### 9.1 Large Partitions and Key Mismatches

A partition with millions of rows can turn into a hotspot and drag out queries, especially under concurrent reads. Changing `pageSize` does not fix a flawed partitioning model. Use bounded time/source buckets; inspect partition size distributions rather than relying on averages alone.

### 9.2 Tombstones and TTL

Heavy deletes or short TTLs generate tombstones, increasing read cost even when few rows are *returned*. `LIMIT 20` does not guarantee Cassandra examines only 20 physical rows. Monitor tombstone warnings and align TTL/deletion policies with query patterns.

### 9.3 Oversized Rows or Collections

20 rows containing a multi-megabyte `summary` column behave completely differently from 20 rows holding short status codes. Row limits should go hand-in-hand with column projection, payload sizing, and guarding against abnormal records.

### 9.4 Multi-Partition Fan-Out

An endpoint merging 12 months may issue 12 independent queries. Fetch size applies **per query**, not automatically to aggregate concurrency or aggregate bytes. Enforce bounded fan-out, deterministic merge ordering, and an overall read budget—or design a dedicated cross-month table/application-level materialized view if volume justifies it.

### 9.5 Hidden Extra Reads in Code

Calls like `ResultSet.all()`, terminal stream operations, `Flux.collectList()`, or loops invoking `fetchNextPage()` erase the benefit of returning small pages. Inspect the **actual data consumption path**, not just fetch-size settings in connection config.

### 9.6 Concurrent Reads and Writes

Paging state does not create an isolated snapshot of the entire result set across multiple requests. Inserts, updates, or deletes occurring while a user pages forward can shift the visible list; if reports or audits need an immutable snapshot, design fixed checkpoints or business snapshots. Never promise "no duplicates, no gaps" in all scenarios based on paging state alone.

## 10. Testing Pagination and Load Limits

### Integration Tests with Real Cassandra

Use Testcontainers Cassandra (or a multi-node test cluster if consistency semantics demand it) with the application's real schema. Valuable test scenarios:

| Scenario | What to Assert |
| --- | --- |
| Empty partition | Returns empty list and no next cursor |
| Fewer rows than page size | Returns exact data without fabricating extra pages |
| Rows exceeding page size | Traverses pages until state is exhausted with no missing/duplicate rows **on a static dataset** |
| Two partitions for different tenants/accounts | Cursor cannot access data outside authorized scope |
| Query parameter tampering with cursor | API rejects tokens whose constraints do not match |
| Oversized or negative client page size | Normalized or rejected before issuing any query |
| Timeout on a page | Does not keep looping unboundedly; follows explicit retry and error rules |
| Large rows / TTL / tombstones | Measures latency and read cost, not just returned row count |

Driver-level test logic for 53 events inserted into one partition (pseudocode checking **invariants**, without hardcoding exact page counts):

```text
seenEventIds = empty set
state = null
pages = 0

do:
    page = readOnePage(tenant, account, bucket, state)
    assert page.items.size <= configuredPageSize
    for event in page.items:
        assert event.eventId is not in seenEventIds
        seenEventIds.add(event.eventId)
    pages += 1
    assert pages <= testSafetyBound
    state = page.nextState
while state != null

assert seenEventIds.size == 53
```

If requested page size is 20, do **not** assert that every page except the last always contains exactly 20 rows. Also, this test assumes no concurrent writes/deletes, identical query parameters, and a `LIMIT` high enough to traverse all 53 rows.

### Unit Tests for API Policy

You do not need Cassandra to test `normalizePageSize`, cursor expiration, max page caps, rejecting cross-tenant tokens, or stopping fetches after deadline expiry. Only integration tests prove that the driver's cursor works with real CQL.

### Baseline Performance Tests

Measure "time to first page" and "time to consume all pages" separately across fetch sizes; record `p95`, `p99`, bytes received, CQL request counts, and memory. A single-node Cassandra container verifies paging correctness, but does **not** represent network and load behavior on a multi-replica production cluster.

## 11. Pre-Production Checklist for Paginated APIs

1. Queries supply the proper partition key and deterministic ordering via clustering columns; no reliance on `ALLOW FILTERING` or full-table scans.
2. Schema bounds data with buckets, and large/hot partitions are monitored.
3. The API caps page size, total results, and query counts; client inputs can never allocate unbounded resources.
4. CQL `LIMIT`, driver page size, and total request/job budgets are clearly separated.
5. Each "Load more" request fetches only the needed page—never calling `all()`/`collectList()` to drain everything and slice afterward.
6. Cursors expire, are integrity-protected, and bind tenant, authorization scope, query parameters, and page size.
7. Explicit stop conditions exist for null paging state, page caps, row caps, or deadlines; retries are bounded and timeouts handled cleanly.
8. Integration tests cover static datasets, out-of-scope cursors, short pages, and performance benchmarks using realistic row sizes.
9. Policy accounts for data mutating between pages; pagination is never assumed to provide a snapshot.
10. Latency, pages fetched, bytes returned, CQL errors, retries, and memory are tracked for every critical query.

**Core principle:** in Spring Data Cassandra, `fetch size` controls how much data moves **per round-trip**, `LIMIT` and API caps control how much data **may be returned**, and `paging state` lets callers **resume at the right position** on demand. Only by combining all three with a sound partition key, bounded concurrency, and real benchmarks can pagination remain stable on a distributed store.
