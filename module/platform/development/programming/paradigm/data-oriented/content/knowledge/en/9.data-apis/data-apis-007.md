# Pagination, Chunked Processing, and Batch Operation Contracts

> **Chapter:** Data APIs  
> **Module:** DATA_ORIENTED_PROGRAMMING — model data with explicit contracts, constrain mutable state, and separate transformations from representations. When scaling performance, evaluate lifecycles, memory layout, locality, ECS, batching, and SIMD using data and real measurements.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **pagination**, **chunked/streaming processing**, and **batch operations**; never confuse "splitting reads" with "accepting partial success".
2. Design API contracts with page limits, stable ordering, continuation cursors, metadata, and explicit termination states.
3. Choose offset pagination or keyset/cursor pagination based on access patterns, data churn, and consistency needs.
4. Explain the impact of insertions, deletions, and updates while traversing multiple pages; state the limits of snapshot retention techniques.
5. Build chunked processing pipelines with memory bounds, cancellation, backpressure, and error policies.
6. Publish batch contracts covering **atomicity**, **partial acceptance**, **per-item identifiers**, **retries**, **idempotency**, and **reconcilable outcomes**.
7. Distinguish synchronous results, asynchronous jobs, and "accepted" states where work has not finished yet.
8. Connect these contracts to typed data models, pure transformations, indexes, SoA, ECS, batch/SIMD, and end-to-end performance metrics.

## 2. One Problem, Three Different Tools

Suppose a service holds 12 million transaction records and must support three operations:

- **Admin screen:** fetch 50 transactions per request with ability to load more.
- **Analytics job:** read millions of records while holding at most 2,000 records in RAM per step.
- **Ingestion API:** receive 200 update requests and report accurately which items succeeded and which failed.

All three look like "splitting into groups", yet their contracts differ fundamentally:

| Concept | Primary Goal | Boundary | What must be clarified |
| --- | --- | --- | --- |
| **Pagination** | Return a slice of a query result set | Record set and read position | Ordering, next page, consistency, completion |
| **Chunking / processing in parts** | Cap peak memory, pace work | A data slice or byte block | Chunk size, order, checkpoints, backpressure |
| **Batch API** | Execute multiple commands/requests in one communication round | Group of business operations | Atomic vs. partial, per-item errors, idempotency, retries |

**Pagination does not create atomicity.** A 100-record page is merely a delivery unit; it does not mean those 100 records were created or updated in one transaction.

**Chunked processing does not automatically permit skipping failed records.** A worker processing chunks sequentially still needs a rule on whether to continue after a chunk fails.

**A batch is not necessarily processed in parallel.** An API can accept 500 commands in one request and execute them sequentially to preserve order.

### 2.1. Overview Diagram

```mermaid
flowchart TD
    A["Client / job / consumer"] --> B{"Goal?"}
    B -->|Read result set| C["Pagination"]
    B -->|Bound resources| D["Chunk / Stream"]
    B -->|Multiple business ops| E["Batch API"]
    C --> F["Cursor, limit, order, snapshot"]
    D --> G["Buffers, checkpoints, backpressure"]
    E --> H["Atomic/partial, item status, idempotency"]
    F --> I["Data contracts and observability"]
    G --> I
    H --> I
```

## 3. Start from Workload and Data Contracts

Do not pick "100 per page" or "batch of 1,000" just because those numbers are popular. Document:

1. **Shape:** which fields records contain, and their average and maximum sizes?
2. **Volume:** total records, growth rate, and typical counts a user inspects?
3. **Access pattern:** sequential browsing, random page jumps, ID lookup, or full-set scan?
4. **Churn:** during traversal, can records be inserted, deleted, or have sort keys modified?
5. **Consistency level:** must readers see a single snapshot or accept evolving data?
6. **Resource limits:** RAM, CPU, network bandwidth, DB connections, and request timeouts?
7. **Error semantics:** must one failing item abort the entire job?
8. **Identifiers:** are there immutable keys for reconciliation and safe retries?

Example illustrative transaction record:

```ts
type Transaction = Readonly<{
  id: number;
  customerId: string;
  createdAt: string; // ISO 8601 UTC per API contract
  amountVnd: number;  // validated integer VND
  status: "posted" | "voided";
}>;
```

In this example, `id` is a unique ascending integer assigned on creation that never changes afterward. **This is an assumption of the example**, not a property of every database. In systems with UUIDs or distributed writers, choose suitable keys and ordering.

### 3.1. Validate Before Paginating or Batching

APIs receive `limit`, `cursor`, or operation lists from outside. They are **untrusted input**:

- `limit` could be negative, an unexpected string, or huge.
- `cursor` could be tampered with, expired, or from a different query.
- A batch could contain duplicate IDs, wrong types, out-of-range numbers, or a command the caller lacks permission to run.
- Syntactically valid JSON is not automatically valid for business rules.

Use the pipeline:

```text
Bytes/HTTP → size limits → parse
           → validate contract → controlled normalization
           → business logic / query
           → serialize result
```

Never use a TypeScript cast like `input as PageRequest` as a substitute for runtime checks.

## 4. Pagination: Contracts Must Be More Stable Than a "Load More" Button

A list endpoint can look like this:

```http
GET /v1/transactions?limit=50
Accept: application/json
```

Response:

```json
{
  "items": [
    {
      "id": 101,
      "customerId": "C-01",
      "createdAt": "2026-12-01T08:00:00Z",
      "amountVnd": 120000,
      "status": "posted"
    },
    {
      "id": 102,
      "customerId": "C-02",
      "createdAt": "2026-12-01T08:00:01Z",
      "amountVnd": 25000,
      "status": "posted"
    }
  ],
  "page": {
    "limit": 50,
    "nextCursor": "opaque-token-from-server",
    "hasMore": true
  }
}
```

Key fields:

| Field | Meaning | Contract to publish |
| --- | --- | --- |
| `items` | List of records in one page | Types, units, null/optional states |
| `limit` | Max elements returned | Default, minimum, maximum; whether clamped |
| `nextCursor` | Continuation marker | Opaque string; `null` or omitted when done per contract |
| `hasMore` | Are more results present in the current query context? | Does not guarantee total dataset won't change |
| `totalCount` (if present) | Total matching records | Whether exact, expensive to count, or estimated |
| `snapshotId` (if present) | Data version identifier for a traversal session | Snapshot mechanism and expiration |

In the example, `"opaque-token-from-server"` is an **illustrative placeholder**, not a real token. Clients must pass back the exact token issued by the server without fabricating or altering its contents.

### 4.1. Minimum Questions for a Pagination API

- Are empty pages permitted? When is an empty list returned?
- What is the default ordering? Is there a unique tie-breaker?
- When filters or sort change, is an old cursor still valid?
- How are `limit=0`, `limit=-1`, and `limit=1000000` handled?
- Which error code is returned when a cursor is malformed, expired, or tampered with?
- Do newly inserted records between calls affect subsequent results?
- Can clients jump to arbitrary pages or only advance sequentially?
- Is a total count provided, and if so, what does it guarantee?

A well-contracted API never forces clients to guess these answers from accidental behavior.

## 5. Offset Pagination: Simple Yet Limited

Offset pagination uses a starting position and element count:

```http
GET /v1/transactions?offset=100&limit=50
```

Conceptual query:

```sql
SELECT id, customer_id, created_at, amount_vnd, status
FROM transactions
ORDER BY created_at ASC, id ASC
LIMIT :limit OFFSET :offset;
```

Indexes and ordering can help, yet large `OFFSET` values can still force the database to scan or skip many rows before reaching the target page. Actual cost depends on the DBMS and query plan.

### 5.1. Advantages

- Intuitive: page 3 at size 50 corresponds to `offset=100`.
- Suits relatively small datasets, admin tables, or arbitrary page-number jumps.
- Easy to combine with filters and sorting when a total ordering exists.

### 5.2. Drawbacks with Mutating Data

Suppose data is ordered by ascending ID:

```text
Initial: [10, 20, 30, 40, 50, 60]
Page 1 (offset=0, limit=3): [10, 20, 30]

If 20 is deleted before the next read:
After delete: [10, 30, 40, 50, 60]
Page 2 (offset=3, limit=3): [50, 60]
→ 40 is skipped.
```

Conversely, if a new record is inserted before the pagination position, the client may see an already-read record reappear on the next page.

This is **positional drift**. Offset does not identify a stable record; it only says "skip this many rows in the current result set".

### 5.3. When Offset Remains Reasonable

Offset can be a solid choice when:

- The dataset is small/medium with relatively low query volume.
- Jumping by page number matters more than deep sequential scanning.
- Results come from a fixed snapshot.
- Data rarely changes during a session, or minor drift is acceptable.
- Benchmarks on the target database show acceptable cost.

Never claim "offset is always wrong"; suitability depends on **consistency contracts and workload**.

## 6. Keyset and Cursor Pagination

**Keyset pagination** relies on the sort key of the last returned item rather than counting skipped rows.

For example, given unique, ascending, immutable integer IDs:

```sql
SELECT id, customer_id, created_at, amount_vnd, status
FROM transactions
WHERE id > :last_seen_id
ORDER BY id ASC
LIMIT :limit_plus_one;
```

Approach:

1. Return at most the first `limit` items.
2. Query one extra row `limit + 1` to detect whether another page exists.
3. If so, use the key of the last **returned** item as the continuation marker.
4. The client sends that marker on the next request.

Cursor pagination typically **packs the continuation marker and query context into one token**. Keyset is the selection method; cursor is the protocol interface carrying the marker between client and server. The two terms often appear together but are not strict synonyms.

### 6.1. Benefits of Keyset

- Avoids scanning past millions of rows via growing offsets.
- With a matching sort index, the DB can seek close to the resume point.
- Continuation stays more stable when earlier rows are deleted.
- Suits "Load more", infinite scroll, and sequential scan jobs.

### 6.2. Not Every Sort Field Is Unique

If sorting by `createdAt` where multiple rows share timestamps, `created_at > :last_timestamp` alone can **skip** rows with identical timestamps.

The fix is a composite sort with a unique tie-breaker:

```sql
SELECT id, created_at, amount_vnd
FROM transactions
WHERE
  created_at > :last_created_at
  OR (
    created_at = :last_created_at
    AND id > :last_id
  )
ORDER BY created_at ASC, id ASC
LIMIT :limit_plus_one;
```

In databases supporting tuple comparisons with matching sort semantics, you can write `(created_at, id) > (:last_created_at, :last_id)`. Pay close attention to `NULL` values, collations, and normalized timestamps when present in sort keys.

### 6.3. Keyset Still Has Limits

- Hard to jump directly to "page 800" without auxiliary structures.
- Requires stable sort keys and matching indexes.
- If a record is updated in a way that alters its sort key, it may reappear or be skipped.
- If filters change between calls, the old cursor may become invalid.
- If items are deleted, a subsequent page may return fewer elements or turn empty.
- Across multiple shards with distributed ordering, cursors may need multiple markers or a deterministic merge rule.

**Keyset reduces offset-drift risks; it does not automatically create an immutable snapshot.**

## 7. Designing Cursors as an API Contract

In practice, clients should not need to know internal fields like `lastId`, `snapshotMaxId`, index names, or database layout. The server can issue an **opaque cursor** meant purely to be echoed back.

An internal cursor payload might conceptually contain:

```json
{
  "version": 1,
  "lastId": 102,
  "snapshotMaxId": 9000000,
  "sort": "id_asc",
  "filterFingerprint": "hash-of-canonical-filters",
  "issuedAt": 1796090000,
  "expiresAt": 1796093600
}
```

This is an **illustrative structure**, not a real token and not a secure signing scheme.

Fields the server may need to manage:

- **Cursor format version:** allows changing encoding/decoding later.
- **Last marker:** ID or key tuple of the last returned record.
- **Snapshot/cutoff:** bounds dataset scope if applicable.
- **Filter/sort fingerprint:** prevents applying query A's cursor to query B.
- **User/tenant scope:** stops one principal's token from reading another's data.
- **Expiration:** avoids retaining snapshots or server state indefinitely.

If a cursor carries sensitive info, do not merely base64-encode it and treat it as "secret". Use server-side stateful opaque tokens or tokens **integrity-protected** with appropriate signing/MACs; encrypt when confidentiality is needed. Even with signed tokens, the API must still verify record access permissions on every request. A valid signature does not replace authorization.

### 7.1. Validating Cursors and Returning Errors

When receiving a cursor:

1. Check token length before decoding.
2. Verify format, version, and signature/MAC if used.
3. Check expiration.
4. Check matching filter, sort, tenant, and access rights.
5. Validate marker types, bounds, and snapshot scope.
6. Only then construct the query.

Distinguish at least:

| Case | Suggested behavior |
| --- | --- |
| Unparseable or tampered cursor | Return input error; do not run query |
| Expired cursor | Return clear error so client restarts traversal |
| Cursor from different filter/sort | Reject; do not "try to make it work" |
| Cursor from another tenant | Reject; do not leak data |
| End of results | `items=[]` and `nextCursor=null` per contract |
| No cursor supplied | Start a new traversal |

Specific HTTP codes can be `400` for malformed tokens and a dedicated application error code like `CURSOR_EXPIRED`; choosing `410` or another code must be documented consistently rather than assumed to be universally mandated.

## 8. Cross-Page Consistency: Snapshots, Cutoffs, and Live Data

A multi-page read session can span seconds or hours. Meanwhile, data can change.

### 8.1. Three Common Contract Levels

| Level | Meaning | Trade-off |
| --- | --- | --- |
| **Live view** | Each page reflects latest data at query time | Low snapshot cost, yet can shift between pages |
| **Bounded scan / high-water mark** | Caps max key or cutoff timestamp from the first page | Prevents new inserts from appearing, yet does not freeze edits/deletes on older rows |
| **Consistent snapshot** | All pages read the same logical version of the result set | More accurate for exports/reconciliation, yet requires DB/storage mechanisms and snapshot lifecycles |

For example, with monotonically increasing IDs, strictly **append-only** data, and immutable older rows, a `snapshotMaxId` captured on the first page can bound the scan:

```sql
SELECT id, amount_vnd, status
FROM transactions
WHERE id > :last_id
  AND id <= :snapshot_max_id
ORDER BY id ASC
LIMIT :limit_plus_one;
```

This creates a stable scan range **assuming new IDs always exceed old IDs, old records never change, and none are deleted**. If older records are deleted or mutate status, a high-water mark does not produce a historical snapshot.

### 8.2. True Snapshots Need Storage Support

If the requirement is "export the exact set of transactions as of 08:00", you need the ability to reproduce state as of that instant: lifecycle-managed MVCC/transaction snapshots, materialized snapshots, versioned event logs, or equivalent.

Do not assume holding a database connection/transaction open across thousands of HTTP requests is viable; doing so ties up resources, increases version-retention pressure, and risks timeouts. Design bounded snapshot lifecycles, or run exports as asynchronous jobs producing a result file under a consistent context.

### 8.3. Never Promise "No Duplicates / No Gaps" Without Proof

Merely adding `nextCursor` does not prevent duplicates and gaps under arbitrary mutations. To make strong guarantees, verify:

- Is the sort key immutable or mutable?
- Do filters use mutable state?
- Can records be deleted?
- Can data arrive late or out of timestamp order?
- Is there a fixed snapshot?
- Are there multiple data sources/shards?
- When retrying the same cursor, must results be identical?

If the client requires **exactly-once processing per item**, you may also need ID-based deduplication, durable checkpoints, and reconciliation; pagination alone does not provide exactly-once processing for side effects.

## 9. TypeScript Example: Keyset Pagination Over Append-Only Data

To separate the algorithm concept from token signing, the example below uses two server-side values directly: `afterId` and `snapshotMaxId`. This is an **internal model of the algorithm**, not a recommendation to let clients send unverified raw markers over the network.

### 9.1. Data Types

```ts
type FeedRow = Readonly<{
  id: number;
  title: string;
}>;

type PageRequest = Readonly<{
  limit: number;
  afterId?: number;
  snapshotMaxId?: number;
}>;

type PageResult = Readonly<{
  items: ReadonlyArray<FeedRow>;
  limit: number;
  snapshotMaxId: number;
  nextAfterId: number | null;
  hasMore: boolean;
}>;
```

Assumptions:

- `id` is a positive safe integer, unique and immutable.
- New IDs are always greater than older IDs.
- Already-returned records are not edited or deleted during this exercise's traversal.
- The client keeps the same `snapshotMaxId` for a session; in a real API, the server encodes and authenticates this inside an opaque cursor.

### 9.2. Illustrative Function

```ts
function pageAppendOnly(
  rows: readonly FeedRow[],
  request: PageRequest
): PageResult {
  const { limit, afterId } = request;

  if (!Number.isSafeInteger(limit) ||
      limit < 1 || limit > 200) {
    throw new RangeError("limit must be in 1..200");
  }

  if (
    afterId !== undefined &&
    (!Number.isSafeInteger(afterId) || afterId < 0)
  ) {
    throw new RangeError("Invalid afterId");
  }

  const currentMaxId = rows.reduce(
    (max, item) => Math.max(max, item.id),
    0
  );
  const snapshotMaxId =
    request.snapshotMaxId ?? currentMaxId;

  if (!Number.isSafeInteger(snapshotMaxId) ||
      snapshotMaxId < 0 ||
      (afterId !== undefined && afterId > snapshotMaxId)) {
    throw new RangeError("Invalid snapshot");
  }

  // For learning only: full-array filter + sort.
  // For large datasets, use an indexed query as in Section 8.3.
  const candidates = rows
    .filter((item) =>
      item.id > (afterId ?? 0) &&
      item.id <= snapshotMaxId
    )
    .sort((a, b) => a.id - b.id)
    .slice(0, limit + 1);

  const hasMore = candidates.length > limit;
  const items = candidates.slice(0, limit);
  const nextAfterId =
    hasMore ? items[items.length - 1].id : null;

  return {
    items,
    limit,
    snapshotMaxId,
    nextAfterId,
    hasMore
  };
}
```

### 9.3. Usage

```ts
const rows: FeedRow[] = [
  { id: 1, title: "A" },
  { id: 2, title: "B" },
  { id: 3, title: "C" },
  { id: 4, title: "D" },
  { id: 5, title: "E" }
];

const first = pageAppendOnly(rows, { limit: 2 });
// first.items: [1, 2]
// first.nextAfterId: 2
// first.snapshotMaxId: 5

const second = pageAppendOnly(rows, {
  limit: 2,
  afterId: first.nextAfterId ?? undefined,
  snapshotMaxId: first.snapshotMaxId
});
// second.items: [3, 4]

const third = pageAppendOnly(rows, {
  limit: 2,
  afterId: second.nextAfterId ?? undefined,
  snapshotMaxId: first.snapshotMaxId
});
// third.items: [5]
// third.hasMore: false
```

This function is intentionally simple to read, yet **not optimal**: full-array `filter` and `sort` can cost `O(N log N)` per call on unsorted input; in a real database, use indexes and keyset queries to avoid repeated work. It also omits cursor signing, authorization, duplicate-ID checks, and transaction snapshots—all belonging to the API/storage layer.

### 9.4. SQL with Appropriate Indexes

For ascending-ID reads:

```sql
CREATE INDEX idx_transactions_id
  ON transactions (id);

SELECT id, customer_id, created_at, amount_vnd, status
FROM transactions
WHERE id > :after_id
  AND id <= :snapshot_max_id
ORDER BY id ASC
LIMIT :limit_plus_one;
```

If `id` is already an appropriately indexed primary key, a redundant index is unnecessary; `CREATE INDEX` illustrates intent rather than mandating an extra index on every database.

If the API also filters by `customerId`, consider a composite index like `(customer_id, id)` and inspect the actual query plan. Never deduce performance from an index name alone.

## 10. Complete Pagination Contracts: Filters, Sorting, Counts, and Versions

A common request might look like:

```http
GET /v1/transactions?customerId=C-01&status=posted&limit=100
```

Response:

```json
{
  "items": [
    {
      "id": 103,
      "customerId": "C-01",
      "createdAt": "2026-12-01T09:00:00Z",
      "amountVnd": 50000,
      "status": "posted"
    }
  ],
  "page": {
    "limit": 100,
    "nextCursor": null,
    "hasMore": false
  }
}
```

### 10.1. Constraints to Document as an API Contract

| Property | Contract guidance |
| --- | --- |
| Default `limit` | e.g., 50 if omitted by client |
| Max `limit` | e.g., 200; reject or clamp per published policy |
| Ordering | e.g., `id ASC`, unique and stable |
| Filtering | Allowlisted fields, types, and valid domains |
| Cursor | Opaque, versioned, bound to filter/sort/tenant |
| End of list | `nextCursor=null` and `hasMore=false` |
| Empty page | Valid; return `items=[]` per contract |
| Total count | Omit if counting is too costly; if returned, specify semantics |
| Cursor TTL | May expire, with a clear error code |
| Consistency level | Live, bounded, or consistent snapshot |
| API version | Semantic changes documented and tested |

### 10.2. Should You Always Return `totalCount`?

Counting total matching records can be expensive when:

- Queries fan out across shards.
- Filters are complex or near real-time.
- Row counts grow continuously.
- Large portions of an index must be scanned.

Not every "professional" API needs `totalCount`. You can:

- Return only `hasMore` and `nextCursor` for "Load more" UIs.
- Provide an exact count on a separate endpoint accepting the counting cost.
- Return an estimate paired with a field stating **it is an estimate**.
- Return the count pinned to a defined snapshot when consistency is required.

Never present an estimated count as an exact number.

### 10.3. ETags and Caching

HTTP caching/ETags can avoid resending identical representations when data has not changed, yet **do not replace** cursors or snapshots. An ETag applies to a resource representation under a given request context; a cursor used later still needs its query contract preserved.

When responses depend on tenant/permissions, cache configuration must prevent one user from receiving another user's content.

## 11. Chunked Processing: Lowering Peak Memory Without Losing Data

**Chunking** splits work into segments processed sequentially or with bounded concurrency. It can occur:

- In-app when iterating large arrays.
- When reading files or network streams in byte blocks.
- When fetching multiple API pages and processing them one by one.
- When partitioning input data into batches for workers.
- When writing data in batches to reduce overhead.

A chunk is a **resource and orchestration boundary**, not automatically a business boundary.

Example: a job needs to sum quantities across 5 million transaction lines. Holding all of them in RAM can consume significant memory. Reading 2,000 lines at a time and accumulating keeps only one slice plus a tiny accumulator in memory.

### 11.1. Approximate Memory Formula

Suppose each element in RAM occupies `B` bytes on average (including appropriate overhead), chunk size is `K` elements, and `C` chunks are in flight concurrently. Active data memory is roughly:

\[
M_{\mathrm{active}} \approx K \times B \times C
\]

This is only an estimate. Also account for:

- Source data if still resident in RAM.
- Result arrays, intermediate objects, indexes, and network buffers.
- JSON parsers/serializers.
- GC, runtime metadata, and snapshots.
- Queued items received but not yet processed.
- Memory held by requests/workers waiting on I/O.

Without backpressure, queues can still grow unboundedly even if each chunk holds only 100 items.

### 11.2. Splitting an Existing Array into Chunks

```ts
function* chunksOf<T>(
  items: readonly T[],
  size: number
): IterableIterator<readonly T[]> {
  if (!Number.isSafeInteger(size) || size < 1) {
    throw new RangeError("size must be a positive integer");
  }

  for (let start = 0; start < items.length; start += size) {
    yield items.slice(start, start + size);
  }
}

for (const chunk of chunksOf([1, 2, 3, 4, 5], 2)) {
  console.log(chunk); // [1,2], [3,4], [5]
}
```

This creates a new array per chunk via `slice`. It **does not free the source array** while `items` stays in RAM. For huge datasets, read page by page or stream from storage rather than loading everything into memory first and splitting afterward.

### 11.3. Processing Each Chunk with Pure Transformations

```ts
type Line = Readonly<{
  quantity: number;
  unitPriceVnd: number;
}>;

function subtotalVnd(lines: readonly Line[]): number {
  let total = 0;

  for (const line of lines) {
    const next = total + line.quantity * line.unitPriceVnd;

    if (!Number.isSafeInteger(next)) {
      throw new RangeError("Subtotal exceeds safe integer range");
    }
    total = next;
  }

  return total;
}

function totalByChunks(
  source: readonly Line[],
  chunkSize: number
): number {
  let total = 0;

  for (const chunk of chunksOf(source, chunkSize)) {
    total += subtotalVnd(chunk);

    if (!Number.isSafeInteger(total)) {
      throw new RangeError("Running total exceeds limit");
    }
  }

  return total;
}
```

`subtotalVnd` is decoupled from chunking mechanics. Given the same valid dataset, the total stays identical regardless of `chunkSize` (within safe integer bounds and for order-independent operations).

## 12. Streaming: Incremental Data Without a Guaranteed Early End

With large files or HTTP streams, data can arrive incrementally. Streaming pipelines typically need to:

1. **Read a block** of data.
2. **Decode and validate contracts** for complete records.
3. **Transform** per business rules.
4. **Write or consume results**.
5. Read further only when downstream can keep up, or throttle via backpressure.

### 12.1. Byte Chunks Are Not Record Chunks

A 64 KiB HTTP chunk can split **mid-JSON object, mid-UTF-8 character, or mid-line**. Thus you cannot take arbitrary byte blocks and call `JSON.parse` assuming each block is a complete record.

Strategies:

- Use **NDJSON / JSON Lines**: each line is an independent JSON value, while still buffering partial lines across byte-chunk boundaries.
- Use a streaming JSON parser that understands JSON structure.
- Use explicit framing such as length-prefix or protobuf when supported.
- Use application-level API pagination rather than transferring one massive JSON array.

Every approach must cap the maximum size of **a single record**, not just the byte-chunk size.

### 12.2. Example Processing a Stream of Decoded Records

```ts
type Event = Readonly<{
  eventId: string;
  value: number;
}>;

async function aggregateStream(
  source: AsyncIterable<Event>
): Promise<number> {
  let total = 0;

  for await (const event of source) {
    if (!Number.isFinite(event.value)) {
      throw new Error("Invalid event value");
    }

    total += event.value;
    if (!Number.isFinite(total)) {
      throw new RangeError("Non-finite result");
    }
  }

  return total;
}
```

In this example, `AsyncIterable<Event>` abstracts **framed and type-checked records**. When the actual source is raw bytes or strings, you still need a reader + decoder validating untrusted input. The function also assumes the stream can be read to completion; an unbounded stream will never return a final total on its own. For unbounded streams, use time windows or periodic emission mechanisms.

### 12.3. Cancellation and Timeouts

Long streaming jobs need clean shutdown paths:

- Client closes the connection.
- User cancels the export.
- Server exceeds time or resource quotas.
- Downstream fails unrecoverably.

Use platform cancellation/abort mechanisms and release connections, file handles, and workers. If side effects have occurred, cancellation **does not imply rollback**; checkpoints and retry/reconciliation rules are required.

## 13. Backpressure: Preventing Producers from Outrunning Consumers

If a source produces 10,000 records/second while the consumer processes 4,000 records/second, the backlog grows by roughly 6,000 records per second unless throttled or bounded.

\[
\Delta Q \approx (\lambda_{\mathrm{in}} -
\lambda_{\mathrm{out}})\,\Delta t
\]

where `λ_in` is the arrival rate and `λ_out` is the processing rate over an interval with roughly steady rates.

After 60 seconds, the queue can grow by roughly:

\[
(10.000 - 4.000) \times 60 = 360.000
\ \text{records}
\]

excluding per-record size and overhead.

**Backpressure** slows the producer or orchestrator when the consumer falls behind, or applies an explicit policy to reject or spool to durable storage.

Options to consider:

- Bounded queues with item/byte limits.
- Producer waits for consumer to finish a chunk before sending the next.
- Cap concurrent requests, workers, or in-flight chunks.
- Rate limit or return `429 Too Many Requests` / `503` as appropriate.
- Persist messages to a durable message queue if latency permits.
- Use checkpoints to resume without rescanning from scratch.

Never use an unbounded queue just because each item is small; memory and latency will eventually grow out of control.

## 14. Batch API: One Request, Multiple Business Operations

Example API ingesting multiple inventory adjustments:

```http
POST /v1/inventory/adjustments:batch
Content-Type: application/json
Idempotency-Key: batch-req-87
```

Payload:

```json
{
  "mode": "partial",
  "items": [
    {
      "clientItemId": "line-1",
      "sku": "SP-01",
      "delta": 5
    },
    {
      "clientItemId": "line-2",
      "sku": "SP-02",
      "delta": -2
    },
    {
      "clientItemId": "line-3",
      "sku": "UNKNOWN",
      "delta": 3
    }
  ]
}
```

The contract must decide:

- Are operations independent of one another?
- Are negative stock levels permitted?
- If one SKU does not exist, does the whole batch fail or only that item?
- Can multiple items share the same SKU, and in what order are they applied?
- If the client retries, will an already-succeeded item be applied a second time?
- Which field do clients use to reconcile per-item results?
- How many items/bytes and what max duration apply to the whole batch?

**Batch size does not dictate the error policy.** A 3-item batch can be atomic or partial. Document semantics before implementation.

### 14.1. Batch Is Not a Dedicated Standard HTTP Method

The `:batch` path above is merely an **illustrative API convention**. HTTP neither mandates `:batch` endpoints nor prescribes a single response shape. Systems must design methods, status codes, requests/responses, and compatibility explicitly.

## 15. Atomic Batch vs. Partial Batch: Two Distinct Contracts

### 15.1. Atomic: All or Nothing

An **atomic batch** applies all operations if every one is valid; if any operation fails, no batch changes are published.

```text
Validate all → check business rules
            → begin transaction
            → apply all operations
            → commit if all succeed
            → rollback if any operation fails
```

Characteristics:

- Easy to preserve invariants across related items.
- Requires a transactional boundary supported by the data source.
- Can increase lock duration, contention, and rollback cost on large batches.
- Pre-transaction validation does not eliminate races; checks depending on shared state must run inside the transaction or under equivalent concurrency control.

For example, if a batch pairs "subtract 5 from warehouse A" and "add 5 to warehouse B" as a stock transfer, partial acceptance would break conservation. Atomicity is then a business requirement.

### 15.2. Partial: Process Independently and Report Fully

A **partial batch** lets some items succeed while others fail:

```json
{
  "batchId": "B-0087",
  "mode": "partial",
  "status": "completed",
  "summary": {
    "received": 3,
    "succeeded": 2,
    "failed": 1
  },
  "results": [
    {
      "clientItemId": "line-1",
      "status": "succeeded",
      "adjustmentId": "ADJ-1001"
    },
    {
      "clientItemId": "line-2",
      "status": "succeeded",
      "adjustmentId": "ADJ-1002"
    },
    {
      "clientItemId": "line-3",
      "status": "failed",
      "error": {
        "code": "SKU_NOT_FOUND",
        "message": "Product not found",
        "retryable": false
      }
    }
  ]
}
```

This is a **contract JSON example**: IDs and outcomes are illustrative, not an executed response. With partial mode, clients must inspect `results` rather than relying only on the overall HTTP status code.

Partial mode fits when items are independent, each item has an idempotency key, and item A's side effects do not depend on item B. If items update the same target record, specify execution order or conflict rules.

### 15.3. Comparison Table

| Criterion | Atomic | Partial |
| --- | --- | --- |
| Single item failure | Entire batch does not commit | Item fails; other items may commit |
| Cross-item consistency | Easily expressed via transaction | Must prove items are independent |
| Per-item results | Useful to identify what triggered rejection | Mandatory for reconciliation |
| Retry | Can retry entire batch if contract is idempotent | Should retry failed items or full batch with dedupe |
| Long transactions | Can increase locks/rollbacks | Typically uses smaller per-item transactions |
| When suitable | Internal money transfers, balanced stock moves | Independent metadata imports, independent tagging |
| Primary risk | Large batches lock resources | Callers overlook failed items, leaving half-completed state |

**Do not let clients freely pick `mode=partial` for every operation if business rules disallow it.** The server must restrict valid modes by endpoint and permissions.

## 16. Request/Response Contracts for Batches

A batch API should publish:

| Element | What the contract must specify |
| --- | --- |
| Batch identifier | Server-issued or client-issued `batchId`? Required on retry? |
| Per-item identifier | `clientItemId` unique within the batch or a defined scope |
| Limits | Min/max items, bytes, nesting depth, field lengths |
| Operation types | Supported command variants and versions |
| Validation | Types, ranges, required fields, cross-item rules |
| Ordering | Executed in submitted order? Does order affect business logic? |
| Atomicity | Whole batch vs. per-item |
| Idempotency | Key scope, retention, conflict on same key with different payload |
| Timeout | Could a timed-out request still have committed? |
| Results | Overall batch, per-item, error codes, `retryable`, result IDs |
| Async processing | Processing states, polling, callbacks/webhooks if supported |
| Consistency | When results become visible through other APIs |
| Authorization | Permissions for each item and the entire batch |

### 16.1. Do Not Use Array Index as a Long-Term Identifier

If you return only:

```json
{
  "results": [
    {"index": 0, "status": "succeeded"},
    {"index": 1, "status": "failed"}
  ]
}
```

Clients can match by position while request/response preserve order. Yet when batches are split, run asynchronously, reordered, or retried selectively, array indexes lose meaning.

Using a stable `clientItemId` or suitable business ID makes reconciliation reliable. You can include `index` for display convenience, but never use it as an idempotency key if an item might be resent in a later batch.

### 16.2. Batch-Level Errors vs. Item-Level Errors

Examples:

- **Malformed JSON, byte limit exceeded, invalid mode:** reject the whole request up front.
- **One item has an invalid SKU in partial mode:** report error on that item while processing others per policy.
- **Unauthorized for the endpoint:** reject the batch before execution.
- **Unauthorized for one item:** item error in partial mode; full rejection in atomic mode.
- **Timeout before knowing outcome:** **unknown** state must be queried by idempotency key/`batchId` rather than assuming everything failed.

Business error codes should be stable and separate from display messages so clients can branch on `code`.

## 17. TypeScript Example: Decoding a Batch and Planning Execution

The example below focuses on **data contracts** and item classification. It does not simulate database transactions or inventory commits. An output of `"valid"` means only that validation passed, with **no business side effects yet**.

### 17.1. Explicit Types

```ts
type Adjustment = Readonly<{
  clientItemId: string;
  sku: string;
  delta: number;
}>;

type Issue = Readonly<{
  path: string;
  code: "TYPE" | "REQUIRED" | "RANGE" | "FORMAT";
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

type ItemPlan =
  | Readonly<{
      index: number;
      status: "valid";
      value: Adjustment;
    }>
  | Readonly<{
      index: number;
      status: "invalid";
      issues: readonly Issue[];
    }>;
```

### 17.2. Decoder for a Single Item

```ts
function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}

function decodeAdjustment(
  input: unknown,
  path: string
): Result<Adjustment> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{
        path, code: "TYPE", message: "Object required"
      }]
    };
  }

  const issues: Issue[] = [];
  const rawId = input.clientItemId;
  const rawSku = input.sku;
  const rawDelta = input.delta;

  const clientItemId =
    typeof rawId === "string" ? rawId.trim() : "";
  const sku =
    typeof rawSku === "string" ? rawSku.trim() : "";

  const idValid =
    clientItemId.length >= 1 && clientItemId.length <= 64;
  const skuValid =
    /^[A-Z0-9-]{1,32}$/.test(sku);
  const deltaValid =
    typeof rawDelta === "number" &&
    Number.isSafeInteger(rawDelta) &&
    rawDelta !== 0 &&
    Math.abs(rawDelta) <= 1000;

  if (!idValid) {
    issues.push({
      path: path + ".clientItemId",
      code: typeof rawId === "string" ? "RANGE" : "TYPE",
      message: "String ID of length 1..64 required"
    });
  }
  if (!skuValid) {
    issues.push({
      path: path + ".sku",
      code: typeof rawSku === "string" ? "FORMAT" : "TYPE",
      message: "Invalid SKU format"
    });
  }
  if (!deltaValid) {
    issues.push({
      path: path + ".delta",
      code: typeof rawDelta === "number" ? "RANGE" : "TYPE",
      message: "delta must be a non-zero integer in -1000..1000"
    });
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  // Cast only after runtime checks pass.
  return {
    ok: true,
    value: {
      clientItemId,
      sku,
      delta: rawDelta as number
    }
  };
}
```

`delta` uses a signed integer: positive increases stock, negative decreases it. This validation **has not yet checked actual inventory**, user permissions, or whether the SKU exists. Those checks belong in business execution and may need to run inside a transaction.

### 17.3. Decoding the List While Preserving Error Positions

```ts
function planPartialBatch(input: unknown): Result<ItemPlan[]> {
  if (!Array.isArray(input)) {
    return {
      ok: false,
      issues: [{
        path: "$.items",
        code: "TYPE",
        message: "items must be an array"
      }]
    };
  }

  if (input.length < 1 || input.length > 500) {
    return {
      ok: false,
      issues: [{
        path: "$.items",
        code: "RANGE",
        message: "A batch must have 1..500 items"
      }]
    };
  }

  const seen = new Set<string>();
  const plan: ItemPlan[] = [];

  for (let index = 0; index < input.length; index++) {
    const path = "$.items[" + index + "]";

    if (!(index in input)) {
      plan.push({
        index,
        status: "invalid",
        issues: [{
          path,
          code: "REQUIRED",
          message: "Missing item at this position"
        }]
      });
      continue;
    }

    const decoded = decodeAdjustment(input[index], path);

    if (!decoded.ok) {
      plan.push({
        index,
        status: "invalid",
        issues: decoded.issues
      });
      continue;
    }

    // Illustrative policy: clientItemId is unique within the batch.
    if (seen.has(decoded.value.clientItemId)) {
      plan.push({
        index,
        status: "invalid",
        issues: [{
          path: path + ".clientItemId",
          code: "FORMAT",
          message: "Duplicate clientItemId in batch"
        }]
      });
      continue;
    }

    seen.add(decoded.value.clientItemId);
    plan.push({
      index,
      status: "valid",
      value: decoded.value
    });
  }

  return { ok: true, value: plan };
}
```

### 17.4. Usage

```ts
const payload: unknown = [
  { clientItemId: "line-1", sku: "SP-01", delta: 5 },
  { clientItemId: "line-2", sku: "SP-02", delta: -2 },
  { clientItemId: "line-3", sku: "bad sku", delta: 3 }
];

const prepared = planPartialBatch(payload);

if (!prepared.ok) {
  // Batch-level error: wrong array type or item count out of bounds.
  console.log(prepared.issues);
} else {
  for (const item of prepared.value) {
    if (item.status === "invalid") {
      console.log(item.index, item.issues);
    } else {
      // Only a validated plan.
      // Execution layer must check permissions/business rules
      // and commit safely before reporting "succeeded".
      console.log(item.index, item.value);
    }
  }
}
```

In this example, the third item fails SKU format, so the plan marks it `invalid`. **Never report `succeeded` just because `decodeAdjustment` passed**; only an operation committed under the contract can be reported as a business success.

### 17.5. Atomic Mode Must Validate Before Executing

If the API chooses `mode="atomic"`:

1. Parse and check envelope/batch size.
2. Decode all items and check for duplicate IDs.
3. If any data error occurs, reject the whole batch **before writing**.
4. Open a transaction or storage-level atomic mechanism.
5. Check business conditions depending on current state under an appropriate consistency scope.
6. Apply all changes; commit if all conditions hold.
7. On failure, roll back; report status accurately and handle unknown commit outcomes caused by dropped connections.

Never simulate a transaction with a `for` loop firing independent updates and hoping to "undo" everything cleanly at the end. For operations with external side effects, rollback may be complex or impossible.

## 18. Idempotency and Retries: Avoiding Duplicate Side Effects

A request may succeed on the server while the response is lost on the network. The client sees a timeout and cannot tell whether the operation committed.

If the client retries `delta=+5` and the server executes it a second time, inventory rises by 10 instead of 5. That is why batch APIs with side effects need **idempotency**.

### 18.1. Meaning of Idempotency

An idempotent operation allows reapplying the same request without **producing additional business side effects** beyond the first execution within the contract scope.

Not every HTTP POST is inherently idempotent. A system can build idempotency via:

- Client-supplied `Idempotency-Key` on the request.
- Command ID or `clientItemId` unique within a defined scope.
- A table recording outcomes of processed commands.
- Unique constraints/transactions preventing duplicate execution.
- Retention windows and expiration policies for deduplication records.

### 18.2. What Must Be Published for Idempotency Keys

| Topic | Question |
| --- | --- |
| Key scope | Per tenant, account, endpoint, or system-wide? |
| Retention window | How long does the server retain results for retries? |
| Same key, same payload | Return prior result, attach to existing job, or something else? |
| Same key, different payload | Usually must report conflict; never run new command under old key |
| Partial batch | Is a request key enough, or is item-level deduplication required? |
| In-flight command | What status does a retry receive? |
| After expiration | Could the client trigger new side effects? |
| Durability | Is the idempotency record committed alongside business data? |

### 18.3. Two Levels of Idempotency

**Request-level:** client retries the **entire batch** with the same `Idempotency-Key`; the server recognizes it and returns the stored outcome or in-progress job status.

**Item-level:** client retries only failed items inside a new batch. Each item then needs a stable identifier within the business scope; the initial batch's `Idempotency-Key` alone cannot prevent re-applying an already-succeeded item if resent in another batch.

If a partial batch has three items and only the third fails, the client may resend just the third item. Retrying an already-succeeded business item without deduplication duplicates side effects.

### 18.4. Handle "Exactly Once" Carefully

Networks can redeliver messages, consumers can restart, and responses can drop. Saying "the message was sent once" rarely guarantees **side effects happen only once**.

A practical approach is *at-least-once delivery* paired with **idempotent effects** and storing processing state within an appropriate transaction. Guarantees must be defined at the **side-effect boundary**, not merely by callback invocation count.

## 19. HTTP Statuses, Errors, and What "Success" Actually Means

No single status code fits every batch API. Choose by contract and document clearly.

| Situation | Commonly used HTTP code | What to publish |
| --- | --- | --- |
| Successful GET page | `200 OK` | Body with `items`, next page info |
| Synchronous resource creation | `201 Created` when appropriate | Resource/`Location` per contract |
| Partial batch completed | `200 OK` with per-item statuses is a simple choice | HTTP 200 does not imply every item succeeded |
| Job accepted, not finished | `202 Accepted` | Return job/batch ID and status endpoint |
| Invalid JSON or params | `400 Bad Request` | Field error codes and paths |
| Unauthenticated | `401 Unauthorized` | Appropriate auth challenge |
| Insufficient permissions | `403 Forbidden` | Do not leak sensitive data |
| ID/idempotency conflict | `409 Conflict` in many designs | Key scope and resolution rules |
| Payload too large | `413 Content Too Large` | Byte/item limits |
| Semantic validation failed | `422 Unprocessable Content` if chosen by API | Distinguish from syntax errors |
| Rate limited | `429 Too Many Requests` | Retry guidance and `Retry-After` if present |
| Service temporarily unavailable | `503 Service Unavailable` | Bounded retry policy |

`207 Multi-Status` exists in WebDAV and can be used in some designs, yet it is **neither mandatory nor a universal standard for every mixed-result REST batch API**. A `200` with a list of per-item results is often straightforward when documented. Never rely solely on HTTP status to infer per-item success.

### 19.1. Safe Retries

Clients should retry only when:

- The failure is transient or marked `retryable=true` by the contract.
- Idempotency protects against duplicate side effects.
- Retry counts are capped with exponential backoff and jitter where appropriate.
- `Retry-After` is respected when provided with a valid value.
- Timeouts and unknown states are tracked and checked via `batchId` if available.

Never retry schema errors, authorization errors, or unsupported command variants indefinitely.

### 19.2. Request Timeout Does Not Prove Rollback

If the server committed before the client lost connection, retrying without deduplication can repeat side effects. Contracts should allow clients to **query outcomes by ID or idempotency key** within a published retention window.

## 20. Asynchronous Batches: Accept First, Process Later

For huge batches or multi-minute processing, keeping an HTTP connection open until all items finish is unreliable. An API can accept jobs asynchronously:

```http
POST /v1/batches
Content-Type: application/json
Idempotency-Key: import-2026-12-a
```

Example response:

```http
HTTP/1.1 202 Accepted
Location: /v1/batches/B-0901
Content-Type: application/json
```

```json
{
  "batchId": "B-0901",
  "status": "queued",
  "statusUrl": "/v1/batches/B-0901"
}
```

Later:

```http
GET /v1/batches/B-0901
```

```json
{
  "batchId": "B-0901",
  "status": "running",
  "summary": {
    "received": 10000,
    "processed": 6000,
    "succeeded": 5900,
    "failed": 100
  }
}
```

### 20.1. Job States Must Have Clear Semantics

One possible model:

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    queued --> cancelled
    running --> completed
    running --> completed_with_errors
    running --> failed
    running --> cancelling
    cancelling --> cancelled
    cancelling --> completed_with_errors
    completed --> [*]
    completed_with_errors --> [*]
    failed --> [*]
    cancelled --> [*]
```

This is an **illustrative state machine**. Another system may use different state names, yet must publish:

- Which states are terminal?
- Does `completed` mean every item succeeded, or merely every item was processed?
- Does `completed_with_errors` count as finished so clients do not retry the whole batch?
- Does `cancelled` mean already-committed items were rolled back? Usually **not by default**.
- How are detailed results retrieved across tens of thousands of items?
- How long are results retained, and what does the API return once expired?
- If a worker restarts, does the job resume and how is progress reconciled?

### 20.2. Returning Detailed Results Also Needs Pagination

A 200,000-item batch can yield 200,000 results. Do not force clients to download one giant JSON payload just to inspect a few failures.

You can design:

```http
GET /v1/batches/B-0901/results?limit=100&cursor=...
```

Results are paginated with `clientItemId`, `status`, and `error.code`. This combines **batch operations** with **pagination** without blurring meanings: batch is the execution unit; pagination is how result logs are read.

### 20.3. Progress Must Be Measured, Not Guessed

If 10,000 items are received and 6,000 processed, you can report:

\[
\text{progress} = \frac{6.000}{10.000} \times 100\% = 60\%
\]

Yet **processed** must be defined: validated, attempted, or committed/terminal error? If an item retries several times, do not increment `processed` on every attempt for a single business item.

A sound rule: `processed = succeeded + failed_final` for per-item terminal outcomes; retrying items stay pending/running. If skipped/cancelled states exist, adjust the sum so items are never double-counted.

## 21. Layered Correctness: A Combined Example

A service ingests bulk data from CSV files and lets admins inspect error lists.

Suggested workflow:

```mermaid
flowchart TD
    A["Upload file / create batch"] --> B["Enforce byte and item limits"]
    B --> C["Chunk / parse"]
    C --> D["Validate each item"]
    D --> E{"Atomic policy?"}
    E -->|Yes| F["Check full batch + transaction"]
    E -->|No| G["Process independently with idempotency"]
    F --> H["Batch outcome"]
    G --> H
    H --> I["Store results with clientItemId"]
    I --> J["GET paginated results"]
    J --> K["UI displays pages and errors"]
```

Principles:

1. **Untrusted data** stops at the parse/validate boundary.
2. **Chunking** controls memory and concurrency; it does not decide atomicity.
3. **Batch contracts** decide what commits when one item fails.
4. **Idempotency** prevents retries from duplicating side effects.
5. **Pagination** loads portions of recorded outcomes.
6. **Observability** shows whether processing finished, which errors need fixing, and how fresh reads are.

This illustrates how concepts cooperate inside a data API, not a single toggleable feature that solves all requirements.

## 22. Data Oriented Programming: Separating Representation from Execution

Pagination and batch contracts align with data-oriented thinking:

- Data has published shapes and invariants.
- Processing steps accept valid values and produce new values or explicit error results.
- Mutable state is confined where needed: server cursors, transactions, queues, indexes, snapshots, buffers.
- Business transformations do not care whether data arrived via HTTP page, NDJSON, or a worker chunk.
- Infrastructure layers manage I/O, retries, and transactions rather than letting mapping callbacks sneak in side effects.

### 22.1. A Pure Transformation Function Needs No Knowledge of Batch Size

```ts
type RawLine = Readonly<{
  quantity: number;
  unitPriceVnd: number;
}>;

type LineTotal = Readonly<{
  amountVnd: number;
}>;

function toLineTotal(line: RawLine): LineTotal {
  const amountVnd = line.quantity * line.unitPriceVnd;

  if (!Number.isSafeInteger(amountVnd) ||
      amountVnd < 0) {
    throw new RangeError("Invalid line total");
  }

  return { amountVnd };
}

function transformChunk(
  lines: readonly RawLine[]
): LineTotal[] {
  return lines.map(toLineTotal);
}
```

`toLineTotal` does not know which page the client fetched, how many items are in the batch, or whether results go to a DB. That makes unit testing with small datasets easy and allows reuse across streams and batches.

### 22.2. Do Not Confuse Purity with Statelessness

Pagination cursors, queues, job outcomes, and indexes all hold state. The aim is **placing state at boundaries with clear ownership and lifecycles**, not pretending distributed systems are stateless.

For example, a job needs to store:

- Batch ID and idempotency key.
- Overall and per-item status.
- Source read checkpoint.
- Retry counts.
- Cursor markers and snapshot references if any.
- Retention deadline and reconciliation trail.

These states support reliability; pure transforms are one component inside the broader pipeline.

## 23. Memory Layout, Locality, SoA, ECS, and SIMD

A data-oriented API may both move data over the network and crunch large volumes. Choose data layouts for **hot paths**:

| Workload | Reasonable representation to test | Trade-off |
| --- | --- | --- |
| Returning a 50-record JSON page of full objects | Array of objects/DTOs | Easy to serialize; not necessarily optimal for numeric scans |
| Summing 10 million numeric values | Typed array or SoA after validation | Initial conversion, precision, and memory |
| Looking up one transaction by ID | ID index | Memory and maintenance cost |
| Processing many entities sharing components | ECS/archetypes if workload fits | Component add/remove management |
| Ingesting many items via API | Chunks + batches with error contracts | Backpressure, idempotency, transactions |
| Vectorizing uniform numeric math | Contiguous layout and matching algorithms | Must verify actual SIMD usage and precision |

### 23.1. Pages and Chunks Need Not Have the Same Size

An API page is a client communication unit. Processing chunks can be larger or smaller:

```text
HTTP page = 100 records
   ↓
Validate / normalize
   ↓
Compute buffer = 1,000 records (accumulates 10 pages)
   ↓
SoA scan
   ↓
Results written in 200-record batches
```

Sizes 100, 1,000, and 200 are **illustrative examples**. Measure overhead, latency, RAM, record size, and concurrency to pick appropriate sizes.

### 23.2. SoA and SIMD Do Not Replace API Contracts

A `Uint32Array` can scan very fast, yet:

- You must verify every number fits in `Uint32` before converting.
- You must keep an index-to-business-ID mapping when reporting per-item errors.
- You must handle remainder elements when length is not a multiple of processing width.
- You must not conclude SIMD is active merely because typed arrays exist.
- You must include conversion cost from JSON into numeric arrays and back.

If a batch fails at item 137, a buffer lacking a position → `clientItemId` mapping makes reconciliation painful. Speed is never worth losing track of which item failed.

### 23.3. ECS and Data Pages

In ECS, systems may process entity components in internal pages/chunks, which is not the same as HTTP API pagination. Entities can migrate archetypes when components are added or removed, shifting physical positions. If an API returns entities by physical slot without stable IDs/ordering, clients can see duplicates or omissions on updates.

Separate **external pagination keys and semantics** from **internal physical layout**.

## 24. Measuring Performance of Pagination, Chunking, and Batches

Never conclude "larger batches are always faster" or "cursors always beat offsets" without measuring your actual workload.

### 24.1. Benchmark Dataset Profiles

Include profiles for:

- Small, medium, and very large datasets.
- Small and large record sizes.
- Relatively static data vs. continuous updates.
- Highly selective filters vs. filters matching most of the table.
- Sort keys with duplicate values.
- Monotonically increasing IDs vs. multi-shard/multi-tenant data.
- 100%-valid batches, few errors, and high error rates.
- Batches with shared keys, duplicates, and unauthorized items.
- Steady arrivals vs. bursty traffic.

### 24.2. Metrics to Measure

| Scope | Metric | Meaning |
| --- | --- | --- |
| Pagination | p50/p95/p99 latency by page depth | Does deep offset slow down; are cursors steady? |
| Pagination | Rows scanned / query plan | How many rows does the DB read to return `limit` rows? |
| Pagination | Duplicates/omissions under updates | Correctness of consistency contract |
| Chunk | Peak heap/RSS | Does peak memory actually drop? |
| Chunk | Queue depth / lag | Does the consumer keep up with the producer? |
| Chunk | Time to first result | Do large chunks delay initial output? |
| Batch | Items/second, batches/second | Distinguish throughput units |
| Batch | Item error rate by code | Data quality and error behavior |
| Batch | Commit/rollback latency | Cost of atomicity |
| Batch | Retry/dedupe hit rate | Idempotency and reliability |
| Batch | Time to terminal state | How long async jobs take to finish |
| Overall | End-to-end latency and peak memory | Cost of parse, validate, I/O, conversion |

### 24.3. Avoiding Flawed Benchmarks

- Do not measure cursors only on page 1 and extrapolate to all depths.
- Do not compare offset and keyset on two different datasets.
- Do not benchmark only 100%-success batches if production sees frequent errors.
- Do not ignore cursor signing/decoding or index maintenance costs.
- Do not look only at throughput while ignoring p99, RAM, and timeouts.
- Do not run once and report the fastest timing.
- Do not assume streaming cuts RAM if results are still accumulated into an array.
- Do not overlook retry/reconciliation overhead when evaluating partial success.

## 25. Contract Testing and Edge Cases

### 25.1. Pagination Test Matrix

| Case | Input/Scenario | What to verify |
| --- | --- | --- |
| Normal first page | `limit=2` on 5 records | Returns 2 items, valid cursor |
| Last page | Only 1 item remains | `hasMore=false`, `nextCursor=null` |
| Empty set | No matches | `items=[]`, no next page |
| Zero limit | `limit=0` | Reject or handle per published policy |
| Huge limit | `limit=100000` | Does not allocate/load unboundedly |
| Tampered cursor | Invalid signature/format | Rejected without running query |
| Expired cursor | Old token | Clear error code and restart guidance |
| Changed filter | Old cursor with new filter | Rejected or restarted per contract |
| Sort ties | Multiple records share `createdAt` | None skipped thanks to tie-breaker |
| Delete mid-traversal | Delete an earlier record | Behavior matches published consistency level |
| Insert mid-traversal | Insert a new record | Behavior matches live/bounded/snapshot |
| Retry same cursor | Resend request | Stable per contract without guessing |
| Multi-tenant | Tenant A cursor on tenant B | No data leakage |

### 25.2. Batch Test Matrix

| Case | Scenario | What to verify |
| --- | --- | --- |
| All valid | 3 independent items | Complete per-item outcomes |
| One invalid item | Partial mode | Valid items can commit; invalid item reports error |
| One invalid item | Atomic mode | Zero items commit |
| Duplicate item ID | Two items share `clientItemId` | Duplicate rule enforced |
| Timeout after commit | Lost response | Retry does not duplicate side effects |
| Retry same key/same payload | Resend request | Returns prior result or existing job |
| Retry same key/different payload | Changed delta | Conflict; not applied |
| Insufficient permissions | One item belongs to another tenant | No leak, no unauthorized commit |
| Oversized batch | 501 items when limit is 500 | Rejected before processing |
| Bad numeric data | `delta="5"` or `NaN` | Never treated as valid integer |
| Multiple items same SKU | Alternating +/- deltas | Order/transaction follows contract |
| Cancelled job | Some items already committed | Never claim rolled back if untrue |
| Worker crash and resume | Restart mid-batch | Checkpoints/dedupe prevent duplicates |
| Huge results | 100,000 results | Paginated results endpoint |
| Retrying non-retryable error | Schema-invalid SKU | Not retried forever |

### 25.3. Property-Based Checks

For an immutable dataset with unique IDs and proper keyset pagination:

- Concatenating pages from first to last yields the ordered ID list.
- No duplicate IDs appear when snapshot/append-only assumptions hold.
- Items per page never exceed `limit`.
- The final cursor represents the terminal state.
- Changing page size (within allowed bounds) does not alter the **result set** of the same snapshot.

For partial batches with independent items:

- Every `clientItemId` reaches a terminal outcome per contract.
- `succeeded + failed_final + skipped/cancelled = received` once terminal states are defined.
- No item reports succeeded before commit confirmation.
- Retrying with the same key within retention never repeats side effects.
- No contract-invalid record enters computation/writes as valid.

## 26. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using offset on mutating data while promising no duplicates/gaps | Page drift, bad reads | Keyset/snapshot and explicit consistency contract |
| Sorting by timestamp without tie-breaker | Skips rows sharing timestamp | Add unique tie-breaker key |
| Cursor is bare base64 without validation | Query context tampering, possible leaks | Opaque token protecting integrity and authorization |
| Changing filters while keeping old cursor | Traverses wrong dataset | Bind token to filter/sort |
| Treating high-water mark as an absolute snapshot | Misses edits/deletes on old rows | Use real snapshots when needed |
| Returning exact `totalCount` on every request | Wasteful counting cost | Return only when needed; distinguish estimates |
| Loading all data before chunking | Does not reduce source memory | Paginate/stream from storage |
| Assuming one byte chunk is one JSON object | Parse failures mid-token | Framing / streaming parser |
| Unbounded queues | RAM and latency spike when downstream slows | Backpressure, bounded queues |
| Using batches without specifying atomic vs. partial | Clients cannot tell post-error state | Explicit mode contract |
| Treating HTTP 200 as all items succeeded | Overlooks item-level errors | Per-item outcomes |
| Reporting `succeeded` after validation | False impression of commit | Separate validation from transactions |
| Retrying POST after timeout without idempotency | Applies increments/decrements twice | Request/item deduplication |
| Using batch index as a permanent ID | Breaks on retry/reorder | Stable `clientItemId` |
| Firing unlimited concurrent async callbacks | Overloads DB/API, spikes RAM | Bound concurrency and chunks |
| Optimizing scan loops while ignoring parse/validate | Benchmarks misrepresent end-to-end | Measure full pipeline |
| Converting to typed arrays before validating | Truncation or overflow | Validate before new layout |
| Confusing ECS chunks with HTTP pages | Couples API to unstable physical layout | Use API-contract IDs and cursors |

## 27. Practice Exercises

### Exercise 1 — Choosing Offset or Keyset

An admin table lets users jump to page 20 in a relatively small table. Another app uses infinite scroll over 30 million continuously growing events. Propose a pagination approach for each system and state the consistency requirements to document.

### Exercise 2 — Finding a Timestamp Pagination Bug

Given records:

```text
(id=1, createdAt=10:00)
(id=2, createdAt=10:00)
(id=3, createdAt=10:00)
(id=4, createdAt=10:01)
```

Page 1 returns IDs 1 and 2. The client uses `createdAt > 10:00` for page 2. What happens? Write the correct keyset condition using `(createdAt, id)`.

### Exercise 3 — Distinguishing Cutoff from Snapshot

A service uses `snapshotMaxId=1000` and scans `id <= 1000`. During traversal, record ID 500 is deleted and ID 600 changes status. Is this still a snapshot of the initial read? What is needed to export the exact initial state?

### Exercise 4 — Calculating Queue Growth

A producer generates 8,000 records/second and a consumer processes 5,500 records/second for 2 minutes. Without backpressure and ignoring overhead, by how many records does the queue grow? Name at least three ways to prevent unbounded growth.

### Exercise 5 — Atomic or Partial?

One batch contains two adjustments moving 10 units from warehouse A to warehouse B. Another batch updates 100 unrelated metadata labels. Choose atomic or partial for each case and explain why.

### Exercise 6 — Safe Retries

A client submits an inventory-increase batch; the server commits, but the response drops. The client resends the same payload. How do you design request-level and item-level idempotency? What must happen if the same key is sent with a different payload?

### Exercise 7 — Classifying Job Results

A job receives 1,000 items: 790 succeeded, 160 permanently failed, and 50 are still retrying. Can it report `completed`? Propose an appropriate `summary` and terminal condition.

### Exercise 8 — Testing Paginated Result APIs

An async batch produces 400,000 outcomes. Design an endpoint to read outcomes using `limit` and `cursor`. State which fields belong in the response and why `clientItemId` matters more than array index during retries.

### Exercise 9 — Designing Large File Processing

A 20 GB NDJSON file must be processed. Design the pipeline for reading, byte limits, line splitting, validation, chunking, processing, and writing results. Explain how to handle lines split across byte chunks, retries, and checkpoints.

### Exercise 10 — DOP and Performance Trade-Offs

An API returns pages of 100 JSON DTOs, while the backend uses SoA to scan 2 million records. Where should the conversion boundary sit, and which costs should be measured? Does adding ECS/SIMD automatically guarantee higher API throughput?

<details>
<summary>Answer Hints</summary>

**Exercise 1.** Small tables needing random page jumps can use offset if data is relatively stable or cross-page drift is acceptable. Infinite scroll over massive datasets suits keyset/cursor with unique ordering, indexes, and explicit live/bounded/snapshot contracts.

**Exercise 2.** ID 3 with `createdAt=10:00` will be skipped. Use `createdAt > 10:00 OR (createdAt = 10:00 AND id > 2)`, ordered by `ORDER BY createdAt ASC, id ASC`.

**Exercise 3.** No. A high-water mark only blocks new IDs above 1000 under suitable assumptions; edits/deletes to older records still affect results. You need a real snapshot, versioned storage, or an export job built from a pinned point-in-time state.

**Exercise 4.** Grows by `(8,000 − 5,500) × 120 = 300,000` records. Use bounded queues, producer throttling, consumer scaling, partitioning, durable queues, or controlled rejection policies.

**Exercise 5.** Stock transfers carry conservation invariants, so atomic. Independent metadata edits can be partial if each item reports an ID/outcome and no cross-item invariants are broken.

**Exercise 6.** Server persists `Idempotency-Key`, payload fingerprint, and status/outcome scoped by tenant/endpoint; same key + payload returns stored outcome. Items carry stable `clientItemId`/commandIds to prevent duplicates on partial retries. Same key + different payload must reject with a conflict.

**Exercise 7.** Not finished while 50 items are still retrying. Report `status=running`, `received=1000`, `processedTerminal=950`, `succeeded=790`, `failedFinal=160`, `pendingOrRetrying=50`. Transition to terminal only once all items settle per policy, including skipped/cancelled if applicable.

**Exercise 8.** Use `GET /v1/batches/{batchId}/results?limit=100&cursor=...` returning `items` with `clientItemId`, `status`, `error.code` (on failure), plus `nextCursor` and `hasMore`. IDs preserve correlation even across reordering or retry sub-batches.

**Exercise 9.** Read bytes with buffer limits, stream-decode UTF-8, assemble up to newlines, cap max line length, parse/validate each JSON value, map to domain model, process chunks with backpressure, persist results/idempotency, commit checkpoints post-write. On restart, avoid duplicating side effects via item keys and committed checkpoints.

**Exercise 10.** Keep external DTO schemas independent of internal layouts; convert JSON/DTO ↔ compute layouts at owned boundaries. Measure parse, validate, conversion, scan, serialize, peak memory, GC, p95/p99 latency, throughput, and update overhead. ECS/SIMD help only if workload and runtime fit, verified by benchmarks.

</details>

## 28. Pre-Release Design Checklist

### Pagination

- [ ] Published ordering with a unique tie-breaker.
- [ ] `limit` bounds (default, min/max) enforced at runtime.
- [ ] Continuation tokens validated and bound to filter/sort/tenant.
- [ ] Empty pages and terminal states defined.
- [ ] Consistency contract defined: live, bounded, or snapshot.
- [ ] Behavior under mid-traversal inserts/updates/deletes verified.
- [ ] `totalCount` semantics exact or explicitly marked estimated.
- [ ] Tests cover tampered, expired, and mismatched-context cursors.

### Chunked Processing

- [ ] Chunk size limits by items/bytes and bounded concurrency.
- [ ] Backpressure, cancellation, and timeouts implemented.
- [ ] Proper framing when input arrives as a byte stream.
- [ ] Avoids accidentally holding entire inputs/outputs in RAM.
- [ ] Checkpoints and retry rules defined for long jobs.
- [ ] Tests cover mid-chunk errors, mid-record errors, and slow consumers.

### Batch API

- [ ] Explicit atomic or partial contract per operation.
- [ ] Every item carries a reconcilable identifier.
- [ ] Item count and payload size limits enforced.
- [ ] Authentication and authorization checked before side effects.
- [ ] Never reports item succeeded prior to commit confirmation.
- [ ] Idempotency mechanism and retention policy published.
- [ ] Unknown/running/terminal states defined for async processing.
- [ ] Per-item errors include `code`, `message`, and `retryable` where suitable.
- [ ] Bounded retries with backoff and load-shedding awareness.
- [ ] Large batch results readable via pagination.
- [ ] Monitoring tracks error counts, duplicates, queue lag, and final outcomes.

## 29. Glossary and Conclusion

- **Pagination:** returning a slice of a query result set under positional and ordering contracts.
- **Offset:** number of elements skipped before fetching a page.
- **Keyset pagination:** selecting the next page based on the sort key of the last read item.
- **Cursor:** continuation marker sent back by the client, usually opaque and context-bound.
- **Stable order / tie-breaker:** deterministic ordering unambiguous enough not to drop items sharing sort values.
- **Snapshot:** data state at a logical version readable consistently.
- **High-water mark:** upper-bound data marker; not automatically equivalent to a snapshot.
- **Chunk:** a slice of data used to bound resources or orchestrate work.
- **Streaming:** processing incrementally arriving data without holding everything in RAM.
- **Backpressure:** throttling producers when consumers cannot keep up.
- **Batch operation:** a single request or job carrying multiple business operations.
- **Atomic batch:** either all operations commit or none commit.
- **Partial success:** some items succeed while others fail under contract.
- **Idempotency:** repeating the same command causes no extra side effects beyond the published outcome.
- **Retry:** reattempting after failure or unconfirmed outcome.
- **Checkpoint:** saved progress state enabling resumption after interruption.
- **Dead-letter/quarantine:** holding area for messages that cannot be processed safely.
- **AoS/SoA:** data layout organized as record structs vs. per-field arrays.
- **ECS:** Entity–Component–System organization separating component sets from processing systems.
- **SIMD:** single-instruction multiple-data execution; must be verified in runtime.

**Conclusion:** Pagination, chunking, and batch APIs all coordinate data flow, yet solve different problems. Pagination needs ordering and continuation contracts; chunking needs resource bounds and backpressure; batch operations need atomicity, per-item outcomes, and idempotency. In Data Oriented Programming, keep those contracts separate from transformation logic, preserve clear invariants and ownership, and optimize memory or batching using real workloads and measurements — never trading correctness for speed.
