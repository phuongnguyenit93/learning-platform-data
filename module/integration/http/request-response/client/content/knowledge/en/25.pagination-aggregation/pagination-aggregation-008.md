# Checkpointing to Resume Long-Running Tasks After Failures

## 1. Scenario: Syncing 10 Million Records When the Process Dies at Page 4,807

An integration service pulls transactions from a partner over a paginated HTTP API, transforms the data, and stores it in an internal database. Each page contains 500 transactions; the entire job can run for hours. After finishing page 4,807, the container is killed by a deployment or node out-of-memory. Upon restart, what should the application do?

- **Restart from page 1:** wastes time, burns quota, and increases duplicate-data risk.
- **Resume from page 4,808 using an in-memory counter:** impossible because RAM was wiped; also risks skipping data if page 4,807 had not actually committed.
- **Load a durably persisted checkpoint:** resume from the last safe position, accept small replays when necessary, and enforce idempotency at the write target.

A **checkpoint** is **durably** stored progress state sufficient to restart a long-running task after timeouts, exceptions, process restarts, machine loss, or pod failovers while preserving consistency contracts and losing zero data.

This lesson belongs to the **Pagination and Aggregation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module scope covers designing reliable HTTP clients: URIs, headers, methods, responses, authentication, timeouts, retries, connections, observability, and testing abnormal networks. The focus here is not building pagination UIs, but **designing checkpoints to resume multi-page HTTP syncs/aggregations after failures**, including differences across cursor/offset/keyset, commit ordering, idempotency, resume mechanics, network limits, and fault testing.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **next request position**, **in-flight page**, **watermark**, **snapshot**, and **committed checkpoint**.
2. Choose appropriate checkpoints for **offset/page**, **opaque cursor/continuation token**, **keyset**, and **incremental time windows**.
3. Explain why saving a checkpoint **before** data loses records, while saving **after** data can produce replays requiring an idempotent sink.
4. Design transactions that persist data and advance checkpoints **atomically** when sharing one database.
5. Handle external sinks using idempotency keys, transactional outboxes, reconciliation, or per-item ledgers.
6. Manage expired tokens, dataset mutations mid-scan, snapshot consistency, pagination loops, and job finalization.
7. Implement HTTP paging loops in Java 17 and Spring RestClient/WebClient with timeouts, retries, cancellation, and observability.
8. Organize leases and fencing tokens to prevent two workers from overwriting the same checkpoint concurrently.
9. Design kill/restart tests at exact points to verify **zero data loss**, bounded duplicates, and final outputs.
10. Distinguish application checkpoints from `ExecutionContext`/`JobRepository` in Spring Batch.

**Version scope:** Java 17, Spring Framework 6.x/Boot 3.x, Spring Batch 5.x/6.x depending on project, PostgreSQL for SQL examples, Project Reactor 3.x. Illustrative code references application-defined DTOs, repositories, and adapters; treat it as production-ready only after integrating schemas, timeouts, dependencies, and integration tests. `example.invalid` hosts are illustrative addresses.

## 2. How Checkpoints Differ from Progress Logs and HTTP Cursors

Several values are loosely called "checkpoints" despite having very different meanings:

| Term | Meaning | Durable by Default? |
|---|---|---|
| **Current page request** | Call currently being processed, e.g., `cursor=abc` | No |
| **Response next cursor** | Value to fetch the page *after* the one just received | No, usually resides only in response |
| **Last processed item** | Last item iterated in RAM | Not guaranteed committed |
| **Committed checkpoint** | Resume position confirmed by a durable store | **Yes**, by design |
| **Watermark** | Data boundary already synced, e.g., `updatedAt + id` | Only once committed |
| **Snapshot identifier** | Identifier for upstream's fixed dataset / consistent view | Depends on API |
| **Lease/fencing token** | Ownership right for a checkpoint run | Must live in coordination store |
| **Progress metric** | "76% downloaded" or "4,807/20,000 pages" | Not a resume source of truth |
| **Job status** | NEW/RUNNING/FAILED/DONE/CANCELLED | Must be persisted if it affects resume |

**Rule:** a log line `processed page=4807` does not prove that page was durably saved. On restart, rely exclusively on the **committed checkpoint**, never on logs, metrics, or an in-memory Java variable `lastCursor`.

### 2.1. A Checkpoint Is More Than a Page Number

A safe resume point may include:

```json
{
  "jobId": "sync-2026-12-11-001",
  "tenant": "tenant-A",
  "source": "partner-orders",
  "queryFingerprint": "sha256:...",
  "pagingMode": "CURSOR",
  "nextCursor": "opaque-next-token",
  "snapshotId": "snapshot-7",
  "pageSize": 500,
  "committedPages": 4807,
  "committedItems": 2403500,
  "checkpointVersion": 4807,
  "status": "RUNNING"
}
```

This is an **illustrative layout**, not a mandatory schema. `nextCursor` can be sensitive or time-limited; avoid writing it to logs or URLs unnecessarily. `queryFingerprint` prevents resuming with **different filters, sorts, page sizes, or API versions**. `snapshotId` is meaningful only when the upstream API actually issues snapshots.

### 2.2. A Checkpoint Is a Commitment About Completed Work

The meaning of checkpoint `C_n` should be defined explicitly:

> "All data in the traversed scope prior to `C_n` has been processed and durably stored per policy, or recorded in a durable outbox/ledger capable of completing after restart."

Never define `C_n` as "the last network request that returned 200," because HTTP 200 does not prove the downstream database or external sink committed.

## 3. Two Fundamental Invariants: Zero Data Loss and Replay Safety

### Invariant A — Never Advance Ahead of Data

If the checkpoint points to the next page, all mandatory side effects from the preceding page must already be **durable** or recorded in a durable processing system per contract.

### Invariant B — Replayed Pages Must Be Safe

If the process crashes after side effects commit yet before the checkpoint saves, the just-processed page may be fetched and written again. The destination must support **idempotent upserts, unique keys, dedup ledgers, idempotency keys, or reconciliation** per business semantics.

```mermaid
sequenceDiagram
    participant W as Worker
    participant API as Partner HTTP API
    participant DB as Data + checkpoint DB
    W->>DB: Load committed checkpoint C0
    DB-->>W: Next cursor = C0
    W->>API: GET page(cursor=C0)
    API-->>W: Items P1 + next C1
    W->>DB: BEGIN; upsert P1; save C1; COMMIT
    DB-->>W: Committed P1 + C1
    Note over W: Process dies after COMMIT
    W->>DB: Restart, load checkpoint
    DB-->>W: Next cursor = C1
    W->>API: GET page(cursor=C1)
```

A single transaction holding **both data and checkpoint** is strong when both reside in the same database. If the sink lives in an external system, a single `@Transactional` annotation cannot magically create atomicity across an HTTP side effect and a DB checkpoint.

### 3.1. The Target Is "Effectively Once," Not Exactly-Once HTTP Requests

A paginated GET can be executed multiple times due to timeouts or restarts. The usual target is:

- **At-least-once page fetch/processing:** replays may happen.
- **Exactly-once *durable effects*** when the sink is a DB with appropriate atomic transactions and unique constraints.
- **Effectively-once business outcomes** when an external sink supports idempotency or reconciliation.

Never promise "exactly one network request" in a world of timeouts and dropped responses. An upstream API GET 200 may finish on the server while the client misses the bytes; retrying sends a new GET.

## 4. Why Checkpoint Ordering Determines Data Loss vs. Duplicates

Suppose the old checkpoint is `C0`, and page P1 returns `next=C1`.

| Order | Crash Point | What Happens After Restart |
|---|---|---|
| **Checkpoint C1 first, then write P1** | Crash after C1, before writing P1 | **LOST P1**: restarts at C1, skipping P1 |
| **Write P1 first, then checkpoint C1** | Crash after P1, before C1 | **REPLAY P1**: safe if sink is idempotent |
| **Write P1 + C1 in one DB transaction** | Crash before COMMIT | Both P1 and C1 roll back → re-fetch P1 |
| **Write P1 + C1 in one DB transaction** | Crash after COMMIT | Both P1 and C1 are durable → resume at C1 |
| **Write P1 to external API, checkpoint C1 in DB** | Crash between the two commits | Uncertain outcome → needs external idempotency/ledger |
| **Checkpoint C1 then fire async futures for P1** | Worker dies before futures complete | **LOST ITEMS** even if logs say page completed |

### 4.1. Crash Between "DB Commit Succeeded" and "Receiving COMMIT ACK"

The DB may commit the transaction while the JDBC client/worker loses the connection before receiving the acknowledgment. The caller sees an exception and **does not know whether the transaction committed**. Upon restart, read the durable checkpoint and unique sink entries from the DB rather than forcing a "FAILED" status based on an exception or assuming an implicit rollback.

### 4.2. Batch Checkpoints Can Also Be Non-Atomic with Business Sinks

If a framework writes `ExecutionContext` to a different `DataSource` than business data, or transaction propagation is incompatible, there is no atomicity guarantee even though both are SQL. Analyze the transaction manager and **actual commit points** rather than assuming from annotations.

## 5. Checkpoint Lifecycle and State Machine

A viable state machine:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> RUNNING: acquire lease
    RUNNING --> PAUSING: graceful shutdown / deadline
    PAUSING --> PAUSED: finish current transaction
    RUNNING --> RETRY_WAIT: transient HTTP error
    RETRY_WAIT --> RUNNING: backoff + lease valid
    RUNNING --> FAILED: permanent error / retry exhausted
    RUNNING --> DONE: final page data + checkpoint commit
    RUNNING --> CANCELLED: operator cancels
    PAUSED --> RUNNING: resume after acquire
    FAILED --> RUNNING: operator resume / recoverable
    CANCELLED --> [*]
    DONE --> [*]
```

**Status and checkpoint must remain consistent.** For example, mark `DONE` only after **the entire final page** commits and any required post-aggregation/finalization completes per contract. If post-processing follows the last page, use `FETCH_DONE` → `FINALIZING` → `DONE`, each phase with its own checkpoint.

### 5.1. `RUNNING` Does Not Prove a Worker Is Alive

A pod can lose power leaving the row in `RUNNING`. Thus the state machine needs:

- `lease_owner`, `lease_expires_at`, `fence_token`.
- Bounded heartbeats/renewals.
- Recovery after lease expiration.
- Conditional updates preventing an old worker from committing after a new worker claims ownership.

Never treat `RUNNING` as a permanent lock blocking resume forever; nor let two workers write concurrently once a lease expires.

### 5.2. Graceful Pause vs. Hard Crash

Graceful shutdown can stop **after a page**, commit the checkpoint, and release the lease. Hard crashes skip cleanup callbacks; safety must come from **durable state and transactions**, not just `finally` or `@PreDestroy`.

## 6. Choosing Checkpoints by Pagination Style

| API Style | Request Example | Appropriate Checkpoint | Main Risk |
|---|---|---|---|
| Page number | `?page=481&pageSize=500` | **Next uncommitted** page | Inserts/deletes shift pages |
| Offset/limit | `?offset=2403500&limit=500` | Next offset | Drift; page count does not equal record count |
| Cursor/continuation token | `?cursor=eyJ...` | **Opaque next token** after page commit | Token expiry / query or snapshot change |
| Keyset/seek | `?afterId=order-4807` | Last committed **sort key + tie-breaker** | Mutable sort keys, ordering/incomplete composite keys |
| Updated-at incremental | `?updatedAfter=...` | Timestamp watermark + ID + overlap/snapshot upper bound | Same-timestamp ties, late updates, deletes |
| Server snapshot/export | `?snapshotId=...&cursor=...` | Snapshot ID + cursor + TTL | Snapshot expiry, resource retention |
| Hypermedia next link | `Link: <...>; rel="next"` | Validated next URI / opaque token | Redirects/SSRF, signed link expiry |
| Streaming events | SSE/Kafka-like sequence | Event ID/offset after durable sink ack | Retention/gaps; not always HTTP pages |

**Never convert** an opaque `nextCursor` into a page number or decode it to guess offsets. It is an **API-issued value** that may depend on filters, sort, tenant, snapshot, and session.

### 6.1. "Next Page" vs. "Just-Processed Page"

If an API starts at `page=0` and you just committed page 9, the checkpoint is **request `page=10`**, not 9. Define the convention upfront—e.g., `nextPageIndex` is the index to fetch on the next run—to prevent off-by-one bugs on restart.

### 6.2. `snapshotId` Is Part of the Resume Point

A cursor valid only **within snapshot A** cannot be passed to snapshot B. On restart, preserve the matching `snapshotId` and honor its TTL; if the snapshot no longer exists, start a new run from the last durable business record rather than "pushing" an old cursor onto a new snapshot.

## 7. Offset/Page Checkpoints: Simple Yet Error-Prone Under Mutating Data

Suppose the API sorts by `createdAt DESC` with page size 2.

```text
Run 1, before insert:
  Page 1: [D, C]
  Page 2: [B, A]

After processing Page 1, a new item E arrives:
  Page 1: [E, D]
  Page 2: [C, B]
```

When the worker resumes at `page=2`, it sees `C` (duplicate) and `B`; item `A` may be pushed to page 3, or a deletion can cause a record to be skipped. The same page index **does not denote an immutable set of items** on a changing dataset.

### 7.1. When Is an Offset Checkpoint Acceptable?

- The dataset is **frozen** during the scan.
- The upstream API guarantees **snapshot consistency** for the query/filter/sort.
- A batch export was materialized beforehand and paged over a fixed dataset.
- Duplicates/omissions are explicitly accepted in the contract and paired with a reconciliation pass; usually unsuitable for accounting data.

Using `page++` alone over live data with non-deterministic sorting is an anti-pattern when "zero omissions" is required.

### 7.2. Never Derive Offsets from Item Counts

An API can return fewer items than `pageSize` while data remains, apply server-side filtering, or return partial pages. If the contract uses next links/`hasMore`, trust the **pagination contract** rather than treating `items.size() < pageSize` as the last page. If the offset contract dictates `offset += limit`, follow the spec; if offset counts returned items, follow that API's specific semantics.

### 7.3. Long Offset Runs Still Face Performance Limits

Many SQL backends must scan/skip `OFFSET n` records before returning the next page, increasing latency with n. Cursors/keysets are usually better for long scans, provided the upstream API offers a suitable ordering and consistency contract.

## 8. Cursor/Continuation Tokens: Store Verbatim and Bind to Query Context

An illustrative cursor API:

```http
GET /v1/orders?limit=500&status=SETTLED HTTP/1.1
Host: api.partner.example.invalid
Authorization: Bearer [redacted]
```

Response:

```json
{
  "items": [
    {"id":"o-101","updatedAt":"2026-12-10T12:00:00Z"},
    {"id":"o-102","updatedAt":"2026-12-10T12:00:01Z"}
  ],
  "hasMore": true,
  "nextCursor": "opaque-token-p2",
  "snapshotId": "export-2026-12-10"
}
```

After **all page items are durable**, save:

```json
{
  "nextCursor":"opaque-token-p2",
  "snapshotId":"export-2026-12-10",
  "hasMore":true,
  "status":"RUNNING"
}
```

On restart, reuse the token as an **opaque value** with the exact original query parameters, snapshot, and identity. Never modify the token, Base64-decode it to tweak record IDs, or arbitrarily change `pageSize`.

### 8.1. An Empty Page Is Not Necessarily the End

Some APIs return:

```json
{"items":[],"hasMore":true,"nextCursor":"opaque-token-p3"}
```

This can be a valid empty page caused by filters or storage scans. If allowed by contract, **still commit advancing to the new token** after accepting the empty page; never stop merely because `items.isEmpty()`. However, if the token fails to advance with no items, detect pagination loops, cap total pages, and fail rather than spinning forever.

### 8.2. Stop Conditions Belong to the API Contract

Some APIs use `nextCursor == null` to signal the end; others use `hasMore=false`; some use `nextLink` or response headers. Match the official signal. For example, if `hasMore=true` yet the required token is missing, **fail closed** instead of guessing the next page.

Set `DONE` inside **the same transaction** that commits the final page; avoid letting a "no next token" state look like "not yet started" on resume. Use distinct `status`/`finished` fields rather than overloading `null` with two meanings.

### 8.3. AWS S3 ListObjectsV2 as a Real-World Token Example

AWS `ListObjectsV2` returns `IsTruncated` and `NextContinuationToken`. This token is an obfuscated value, **not an S3 object key**, passed back via `ContinuationToken` on the next request. General-purpose buckets return keys in lexicographical order, whereas directory buckets do not guarantee that order; `StartAfter` is unsupported on directory buckets.

Do not apply general-purpose S3 bucket keyset/ordering assumptions to every bucket type. Source: AWS API ListObjectsV2, https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html.

## 9. Keyset/Seek Checkpoints: Sort Key Plus Tie-Breaker

When an API supports sorting by `(updatedAt ASC, id ASC)` with a keyset cursor, a request might look like:

```http
GET /v1/orders?updatedAfter=2026-12-10T12:00:00Z&afterId=o-102&limit=500
```

Conceptual predicate:

```sql
WHERE
    updated_at > :last_updated_at
    OR (updated_at = :last_updated_at AND id > :last_id)
ORDER BY updated_at ASC, id ASC
LIMIT :limit
```

The checkpoint is **the pair** `(last_updated_at, last_id)` after committed data, not just the timestamp:

```json
{
  "lastUpdatedAt":"2026-12-10T12:00:00Z",
  "lastId":"o-102"
}
```

Storing only the timestamp risks skipping records sharing `updatedAt` under `>`. Storing only the ID when the API sorts by timestamp fails because ID does not capture ordering.

### 9.1. Conditions for Safe Keyset Pagination

- A **total order**, including a stable unique tie-breaker.
- **Immutable** sort keys within the scan scope, or explicit snapshot/change-log semantics.
- Identical filters, visibility, locale, and tenant across the entire run.
- API server applying matching lexicographical comparison on the key tuple.
- Consistent time precision/timezone; never truncate milliseconds to seconds and drop records.
- Never query `updatedAt DESC` and resume with an `ASC` `>` condition.

### 9.2. Mutable `updatedAt`: Records Can Jump Back or Forward

If an older record updates mid-scan, its `updatedAt` changes. It may reappear past the watermark or fall behind into already-scanned territory; a single scan on a mutable timestamp **does not guarantee a snapshot** without protocol support. Use change feeds/CDC, snapshot upper bounds, overlap+dedup passes, or reconciliation when completeness is required.

## 10. Incremental Sync: Watermarks Are Not Simply Max Timestamp

A job fetching "everything changed since last time" must address **time boundaries** and **late-arriving data**.

Suppose the committed checkpoint is:

```text
watermark = 2026-12-10T12:00:00.000Z
id = o-102
```

If the next run queries `updatedAt > watermark`, changes with **the same timestamp and a larger ID** can be missed. If the source has indexing lag, a record with a timestamp **older than the watermark** that just became visible in the API can also be dropped.

### 10.1. Two Strategies

**Timestamp + ID keyset** when the API guarantees total ordering and clean source visibility:

```text
(updatedAt > lastTs)
OR (updatedAt = lastTs AND id > lastId)
```

**Overlapping window + dedup** when the source is eventually consistent:

```text
next scan start = committedWatermark - safetyOverlap
end = fixed upper bound recorded at run start
dedup = (sourceId, version/eventId) in durable sink
```

Overlap length must be grounded in **measured max ingestion lag/contract**, not an arbitrary 1 minute. If upstream lag exceeds the overlap, records can still be missed; add monitoring, periodic full reconciliation, or a dedicated change feed.

### 10.2. Using an Upper Watermark to Frame the Run

At run start, choose `upperBound=T1` per approved API/clock semantics. Scan `[T0, T1)` rather than querying "up to now" on every page, keeping the target dataset steadier as new records arrive. Still, without strict upstream snapshots and ordering, a fixed time window **does not guarantee** all late-arriving records are visible yet.

Store `windowStart`, `windowEnd`, timezone, inclusivity, precision, and query fingerprint in the checkpoint. When advancing to a new run, move the global watermark forward only once **all required partitions/windows** are durable.

### 10.3. Deletes Require Their Own Strategy

A list API returning currently existing records does not tell you which records were deleted. Completing all pages and checkpoints **does not ensure local storage has no stale deleted records**. Use tombstones/change feeds, versioned snapshots, or reconciliation joins to handle deletions.

## 11. Snapshots, Consistency, and Limits of the "Zero Omissions" Promise

Consistency guarantees vary:

| Upstream Property | What Checkpointing Actually Guarantees |
|---|---|
| Frozen export/snapshot + stable cursor | Can resume cleanly within the same fixed dataset |
| Cursor with server snapshot and limited TTL | Safe within TTL; needs an expiration plan |
| Keyset immutable sort + fixed upper bound | Reduces drift; scans without skips within bounded range |
| Live cursor without snapshot | May observe duplicates/mutations mid-scan |
| Offset on live list | Risks skips/duplicates under inserts/deletes |
| Event stream with monotonic sequence and retention | Can resume by event ID while within retention |
| API promising neither ordering nor snapshot | Checkpointing alone cannot guarantee completeness |

**Checkpoints cannot manufacture consistency the upstream does not provide.** A solid resume algorithm cannot turn an unstable live-offset API into a snapshot merely by counting pages. Accounting-grade requirements need partner-supplied snapshot exports, cursor consistency contracts, sequence/change feeds, or reconciliation.

### 11.1. Expired Tokens and Deleted Snapshots

If `GET ?cursor=old` returns an error like `410 Gone` or an API "cursor expired" error (not a universal standard), never:

- Guess the next cursor.
- Mark `DONE` to "skip it."
- Resume from the current page using a counter without checking source data.
- Reset to page 1 and replay non-idempotent external side effects.

Recovery follows the contract: recreate the snapshot/run and **reconcile from the committed business watermark**, use overlap/dedup, or **mark `NEEDS_RESTART/FAILED`** for operator decision. Token expiration does not mean "no more data."

### 11.2. Retries Can Expose Snapshot Inconsistency

A page request timing out and retrying with the same cursor/snapshot can return different page data if the backend reads live listings. If the sink already wrote part of an earlier attempt, per-record idempotency is required. If the upstream provides an ETag/`snapshotId`, verify consistency before committing; **a single page response's ETag** does not snapshot the whole dataset.

## 12. Choosing the Checkpoint Unit: Page, Item, Window, or Partition?

| Unit | When Appropriate | Overhead | Risk |
|---|---|---|---|
| **Per page** | 100–1,000 items/page, batch DB writes | Low checkpoint writes | Replays at most one page on crash |
| **Per item** | Expensive/hard-to-make-idempotent side effects, record-level resume source | Heavy checkpoint writes | Unusable if tokens advance only per page |
| **Per chunk within page** | Huge pages, chunked processing | Medium | Must store current page + item position/IDs |
| **Per time window** | Incremental sync by events/updates | One checkpoint/window | Late data/tombstones |
| **Per partition/shard** | Multiple independent ordered shards | N states | Coordinator must aggregate completion accurately |

### 12.1. Page Checkpoints Are Usually the First Choice

With 500 items per page, batch DB upserts, and potential crashes anywhere, checkpointing **after each durable page batch** usually balances transaction overhead and replay size.

If each page has 100,000 items weighing 2 GiB, do not buffer the whole page in RAM or one giant transaction. Lower the upstream page size if allowed; otherwise maintain a **subpage manifest/ledger** and advance `nextCursor` only once the entire page commits.

### 12.2. Subpage Resume Requires Precise Addressing

A `nextCursor` returned on page N usually points to page N+1; it **cannot** start at item 421 of page N. To resume mid-page, the checkpoint must record:

- Cursor/identifier used to **fetch the current page**.
- Item/chunk IDs already durable, or current item index bound to a stable snapshot.
- Query fingerprint / snapshot ID.
- Checksum/page signature if upstream guarantees stable pages.
- How to re-fetch the current page and skip **only** items confirmed processed.

If page contents can mutate, "skip 420 items by position" is unsafe; use item IDs+versions for idempotent deduplication instead of positional indexes alone.

## 13. What Fields Should a Durable Checkpoint Store?

For a restartable HTTP crawler/synchronizer, group fields into four categories:

| Group | Typical Fields | Purpose |
|---|---|---|
| **Task identity** | `jobId, tenantId, partnerId, jobType` | Keep state separate across runs/users |
| **Query identity** | `queryFingerprint, pageSize, sort, filter, API version` | Resume the exact same dataset |
| **Progress** | `nextCursor / nextOffset / lastKey, snapshotId, upperBound, committedPages, status` | Know the safe next request |
| **Coordination and audit** | `version, leaseOwner, leaseUntil, fencingToken, updatedAt, lastErrorClass` | Block concurrent writers, aid incident analysis |

### 13.1. Data Type Decisions

- **Cursor:** store **exact bytes/strings as opaque values** per contract; never trim or parse JSON arbitrarily.
- **Timestamp:** use UTC `Instant`/`timestamptz` with explicit precision and inclusive/exclusive bounds.
- **Keyset:** store **all composite sort keys** and comparison types; never just `lastId`.
- **Progress counts:** for metrics/audit, never as page addresses when the API uses tokens.
- **Status:** distinguish initial `null` cursor from finished; keep explicit `has_more`/`status` flags.
- **Version:** use optimistic locking/CAS.
- **Lease + fence:** protect recovery across a cluster.
- **Query fingerprint:** prevent accidental resume under changed filters.

### 13.2. Why Does Query Fingerprint Matter?

Suppose day 1 filters `status=SETTLED` and sorts `updatedAt ASC, id ASC`. After a deploy, code adds `country=VN` or shrinks page size from 500 to 200 while loading the old cursor. The API might return:

- 400 invalid cursor;
- skewed or missing results under the new filter;
- a token from an old snapshot whose semantics changed;
- or silently return data the job no longer interprets properly.

Compute the fingerprint from a **server-managed canonical query specification**: partner endpoint, method, filters, sort, page size, tenant/auth scope (excluding raw secrets), API/schema version, snapshot contract, and transform version if it affects durable effects. **Never** hash an arbitrary URL string with unstable query order and allow bad resumes; never use a hash in place of authorization.

### 13.3. Cursor Values Can Be Sensitive

A continuation token may contain signatures, tenant bindings, or internal state. Never log raw tokens or put raw tokens in metric tags. If required by persistence policy, encrypt the token column at rest (KMS/envelope encryption) and restrict DB and backup access/retention. When tokens are revoked or expire, enter recovery mode rather than "decoding to fix."

## 14. Reference PostgreSQL Schema

This is a **simplified model for learning transactions and checkpoints**, not a complete production migration. Real systems need migration tools, API-specific constraints, partitioning, encryption, and retention.

```sql
CREATE TABLE sync_jobs (
    job_id             uuid PRIMARY KEY,
    tenant_id          text NOT NULL,
    partner_id         text NOT NULL,
    query_fingerprint  char(64) NOT NULL,
    paging_mode        text NOT NULL,
    page_size          integer NOT NULL CHECK (page_size > 0),

    next_cursor        text,
    snapshot_id        text,
    has_more           boolean NOT NULL DEFAULT true,
    status             text NOT NULL DEFAULT 'NEW',

    committed_pages    bigint NOT NULL DEFAULT 0,
    committed_items    bigint NOT NULL DEFAULT 0,
    version            bigint NOT NULL DEFAULT 0,

    lease_owner        text,
    lease_until        timestamptz,
    fencing_token      bigint NOT NULL DEFAULT 0,

    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT sync_status_chk CHECK (
        status IN (
            'NEW', 'RUNNING', 'RETRY_WAIT', 'PAUSED',
            'FAILED', 'DONE', 'CANCELLED'))
);

CREATE INDEX sync_jobs_claim_idx
    ON sync_jobs (status, lease_until);

CREATE TABLE sync_items (
    tenant_id        text NOT NULL,
    partner_id       text NOT NULL,
    remote_id        text NOT NULL,
    remote_version   bigint NOT NULL,
    updated_at       timestamptz NOT NULL,
    payload          jsonb NOT NULL,
    ingested_at      timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (tenant_id, partner_id, remote_id)
);
```

`sync_items` models **current state** by remote record ID, assuming `remote_version` is a **monotonically increasing number guaranteed by upstream**. If the upstream lacks a numeric monotonic version, never coerce an opaque ETag into `bigint`; define idempotency/ordering per contract, or use an event ledger keyed by `(tenant, partner, event_id)` to store immutable events.

### 14.1. Never Keep Checkpoints and Data Under Two Separate Transaction Managers

If `sync_jobs` lives in database X while `sync_items` lives in database Y, a regular JDBC `@Transactional` **does not** make both commits atomic. Across multiple resources, use outboxes, compensating actions, idempotency, and reconciliation; use distributed XA/2PC only with clear justification and prerequisites.

### 14.2. Prefer Durable Databases Over Local Files in Clusters

A local file may suffice for a single-machine CLI with stable storage, whereas Kubernetes pod restarts/node migrations can wipe writable container layers. Durable PostgreSQL/Redis (with suitable persistence and consistency), transactional message stores, or object storage with conditional writes make better checkpoint stores for failover.

**Choose a database when data + checkpoint atomicity is needed.** Redis does not automatically participate in PostgreSQL SQL transactions; if the sink is in Postgres and checkpoints are in Redis, crashing between them leaves a non-atomic window.

## 15. Atomic Commit in One Database: Upsert Records and Advance Cursor

Fetch page P1 over HTTP **outside any transaction**. After parsing and validating, run one database transaction:

```text
BEGIN TRANSACTION

  1. Verify expected job version/fence/lease.
  2. Upsert P1 items (with unique key and version guard).
  3. Advance checkpoint from C0 to C1 via compare-and-swap.
  4. Update committed counters/status if last page.

COMMIT
```

On crash:
- Before COMMIT: transaction changes roll back → replay page with cursor C0.
- After COMMIT: durable items + C1 both exist → resume at C1.
- During uncertain COMMIT ACK: restart reads DB state → determines outcome.

### 15.1. Idempotent Upserts Must Never Overwrite Newer Versions with Older Data

Example when upstream guarantees monotonically increasing `remote_version`:

```sql
INSERT INTO sync_items (
    tenant_id, partner_id, remote_id, remote_version,
    updated_at, payload)
VALUES (
    :tenant, :partner, :remote_id, :remote_version,
    :updated_at, CAST(:payload_json AS jsonb))
ON CONFLICT (tenant_id, partner_id, remote_id)
DO UPDATE SET
    remote_version = EXCLUDED.remote_version,
    updated_at = EXCLUDED.updated_at,
    payload = EXCLUDED.payload,
    ingested_at = now()
WHERE sync_items.remote_version < EXCLUDED.remote_version;
```

Replaying the **same `remote_version`** creates no extra durable side effect; older versions never overwrite newer ones. If equal versions arrive with different payloads, that is an **upstream contract violation** or conflict requiring audit—never silently overwrite. If the version field is a timestamp with coarse precision, policy must incorporate tie-breakers or ETags.

### 15.2. Checkpoint CAS Using Version and Fencing Token

```sql
UPDATE sync_jobs
SET next_cursor     = :next_cursor,
    has_more        = :has_more,
    status          = CASE
                        WHEN :has_more THEN 'RUNNING'
                        ELSE 'DONE'
                      END,
    committed_pages = committed_pages + 1,
    committed_items = committed_items + :item_count,
    version         = version + 1,
    updated_at      = clock_timestamp()
WHERE job_id = :job_id
  AND tenant_id = :tenant_id
  AND status = 'RUNNING'
  AND version = :expected_version
  AND fencing_token = :fence_token
  AND lease_owner = :lease_owner
  AND lease_until > clock_timestamp()
  AND next_cursor IS NOT DISTINCT FROM :request_cursor;
```

This uses PostgreSQL SQL; `IS NOT DISTINCT FROM` safely compares nullable cursors. If the update affects **0 rows**, **throw an exception to roll back the entire transaction**; never continue "best effort," because another worker may have advanced or the lease was revoked.

**Note:** `status='DONE'` here is valid only when **both the final page and all mandatory post-processing** are durable. If aggregation or finalization runs separately, use `FETCH_DONE` instead of `DONE` and give finalization its own checkpoint.

### 15.3. Never Wrap HTTP GET Inside `@Transactional`

Do not do:

```java
@Transactional
void fetchPageAndCommit() {
    Page p = webClient...block(); // Waits on HTTP while holding DB tx.
    database.write(p);
    checkpoint.advance();
}
```

When the network stalls, the transaction holds connections, locks, and snapshots open, causing pool starvation and deadlocks. Separate into:
1. Load checkpoint + lease.
2. Fetch page over HTTP **outside DB transaction**.
3. Validate page.
4. Open a **short transaction** to write items + advance checkpoint.
5. Repeat within deadline.

If locks/fences must be checked inside a transaction, do so in step 4 rather than holding row locks across HTTP calls.

## 16. Spring JDBC: Example Writing Page and Checkpoint in One Transaction

Application-defined records/DTOs:

```java
record RemoteOrder(
    String id,
    long version,
    Instant updatedAt,
    String payloadJson) {}

record PartnerPage(
    List<RemoteOrder> items,
    String nextCursor,
    boolean hasMore,
    String snapshotId) {}

record Checkpoint(
    UUID jobId,
    String tenantId,
    String partnerId,
    String requestCursor,
    String snapshotId,
    String queryFingerprint,
    long version,
    long fenceToken,
    String leaseOwner,
    boolean hasMore,
    String status) {}
```

A dedicated Spring `@Service`, invoked **through a Spring proxy**, executing the transaction on **the same `DataSource`**:

```java
@Service
public class PageCommitService {
    private final JdbcTemplate jdbc;

    public PageCommitService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void commit(
            Checkpoint before, PartnerPage page) {

        // Schema example assumes monotonically increasing versions.
        for (RemoteOrder item : page.items()) {
            jdbc.update("""
                INSERT INTO sync_items (
                  tenant_id, partner_id, remote_id, remote_version,
                  updated_at, payload)
                VALUES (?, ?, ?, ?, ?, CAST(? AS jsonb))
                ON CONFLICT (tenant_id, partner_id, remote_id)
                DO UPDATE SET
                  remote_version = EXCLUDED.remote_version,
                  updated_at = EXCLUDED.updated_at,
                  payload = EXCLUDED.payload,
                  ingested_at = now()
                WHERE sync_items.remote_version
                      < EXCLUDED.remote_version
                """,
                before.tenantId(),
                before.partnerId(),
                item.id(),
                item.version(),
                Timestamp.from(item.updatedAt()),
                item.payloadJson());
        }

        int advanced = jdbc.update("""
            UPDATE sync_jobs SET
                next_cursor=?,
                snapshot_id=COALESCE(snapshot_id, ?),
                has_more=?,
                status=?,
                committed_pages=committed_pages+1,
                committed_items=committed_items+?,
                version=version+1,
                updated_at=clock_timestamp()
            WHERE job_id=?
              AND tenant_id=?
              AND status='RUNNING'
              AND version=?
              AND fencing_token=?
              AND lease_owner=?
              AND lease_until>clock_timestamp()
              AND next_cursor IS NOT DISTINCT FROM ?
              AND (snapshot_id IS NULL
                   OR snapshot_id IS NOT DISTINCT FROM ?)
            """,
            page.hasMore() ? page.nextCursor() : null,
            page.snapshotId(),
            page.hasMore(),
            page.hasMore() ? "RUNNING" : "DONE",
            page.items().size(),
            before.jobId(),
            before.tenantId(),
            before.version(),
            before.fenceToken(),
            before.leaseOwner(),
            before.requestCursor(),
            page.snapshotId());

        if (advanced != 1) {
            throw new IllegalStateException(
                "Checkpoint CAS or lease validation failed");
        }
    }
}
```

This is an **illustrative example with transactions and CAS**, not yet a production-ready service. Add:

- Non-null checks on `page.items()` and item count/size bounds.
- Contract validation on `page.snapshotId()`; handle initial snapshot assignment explicitly when missing (never let null from a subsequent page silently overwrite).
- When `hasMore=true`, verify `nextCursor` is valid and progressing.
- Verify query fingerprint/partner/tenant before and inside the transaction (when needed).
- Validate `item.id`/version/updatedAt/payload JSON schema and tenant mapping.
- `@Transactional` must genuinely go through a proxy, with the transaction manager pointing to **the same JDBC `DataSource`**.
- For CGLIB class-based Spring AOP proxies, **never declare `PageCommitService` or `commit` as `final`**; final classes/methods cannot be intercepted by class-based proxies. For interface-based proxies, callers must invoke via the proxied interface.
- If committed items count means "new unique rows," `page.items().size()` counts **processed items**, not unique persisted records; name the metric accurately.
- Postgres `version=bigint` has a theoretical overflow; set sensible retention.
- `COMMIT` can still fail after the method body finishes; callers must reload checkpoints after errors or unknown ACKs.
- Snapshot-ID contracts must define behavior clearly when a source has no snapshot; `COALESCE` is illustrative only.

**Ordering note:** the code inserts items first and advances the cursor within the same transaction. If CAS fails, the exception rolls back all inserts (assuming no external side effects or non-transactional triggers). If external sinks are triggered via DB triggers or elsewhere, atomicity no longer holds automatically.

### 16.1. Preventing Stale Workers from Overwriting Data Using Fences

If an old worker keeps running after its lease expired, data upserts can run **inside the transaction**, yet the CAS fence fails → rolling back the data. The new worker holds a higher fence token and wins the commit. This is why fences and checkpoints must be checked inside the **same transaction** as the sink.

### 16.2. Never Catch Exceptions and Commit Halfway

Wrong:

```java
@Transactional
void commitPage() {
    try {
        upsertItems();
        advanceCheckpoint();
    } catch (Exception e) {
        log.warn("Ignoring", e);
    }
}
```

A swallowed exception can leave a transaction partially committed unexpectedly, or mark it rollback-only and throw later. Instead, let exceptions propagate and roll back; classify transient vs permanent errors **in the coordinator** after the transaction ends.

## 17. Leases, Heartbeats, and Fencing When Multiple Pods Run a Job

In a scheduler or cluster, two instances can run the same job if one pod stalls, a network partitions, or the scheduler fires duplicate executions. Checkpoints must withstand contention.

```text
Worker A acquires lease, fence=41
  -> sends slow HTTP GET

A heartbeat delayed, lease expires
Worker B acquires lease, fence=42
  -> fetches same page and commits P1 + C1

A finally receives old HTTP response
  -> attempts DB transaction with fence=41
  -> CAS rejects, DB rollback
```

Relying only on `lease_until` without fence/version CAS allows worker A to commit after B took over, rewinding checkpoints or overwriting data.

### 17.1. Claiming a Job Using the DB Clock

PostgreSQL conditional acquisition example:

```sql
UPDATE sync_jobs
SET lease_owner = :worker_id,
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    fencing_token = fencing_token + 1,
    status = 'RUNNING',
    updated_at = clock_timestamp()
WHERE job_id = :job_id
  AND status IN ('NEW', 'RUNNING', 'RETRY_WAIT', 'PAUSED')
  AND (lease_until IS NULL
       OR lease_until < clock_timestamp())
RETURNING fencing_token, version, next_cursor, snapshot_id;
```

- Returns 1 row: job claimed. Returns 0 rows: held by someone else or ineligible.
- Never claim `DONE`. `FAILED` resumes only after an operator/policy sets an eligible status.
- Every valid claim increments **`fencing_token`**.
- Workers must renew leases before expiry, preserving owner + fence.
- Use DB clocks to minimize skew across pods.
- Lease duration should exceed typical DB pauses, while network stalls rely on independent heartbeats.

### 17.2. Heartbeat Renewal Without Changing the Checkpoint

```sql
UPDATE sync_jobs
SET lease_until=clock_timestamp() + INTERVAL '60 seconds',
    updated_at=clock_timestamp()
WHERE job_id=:job_id
  AND lease_owner=:worker_id
  AND fencing_token=:fence_token
  AND lease_until>clock_timestamp()
  AND status='RUNNING';
```

If 0 rows are affected, the worker lost its lease and must stop further commits. Never keep running and merely "hope the page doesn't collide."

### 17.3. `FOR UPDATE SKIP LOCKED` for Multiple Jobs Is Not a Silver Bullet

When a worker pool claims **multiple job rows**, `SELECT ... FOR UPDATE SKIP LOCKED` inside a short transaction reduces contention. PostgreSQL warns that `SKIP LOCKED` produces an inconsistent view, suiting **queue-like tables** rather than general business analytics queries. Never hold transactions or row locks across network HTTP fetches.

### 17.4. Leases Solve Checkpoint Concurrency, Not External Sinks

Postgres fencing only prevents stale workers from **committing to Postgres** when checked. If worker A already called an external payment/API before losing its lease, the database fence **cannot cancel** the side effect at the external service. External sinks require idempotency/fencing support at the sink, or reconciliation/outboxes.

## 18. External Sinks: Why Checkpoints Cannot Be Atomic with Another API

A job reads from partner A and calls partner B to create 10,000 invoices. Each item triggers a side-effecting `POST /invoices`. The checkpoint DB sits in your application.

```mermaid
sequenceDiagram
    participant W as Worker
    participant S as External sink API
    participant D as Checkpoint DB
    W->>S: POST invoice item-42
    S-->>W: 201 Created
    Note over W: Crash before checkpoint persisted
    W->>D: (no checkpoint commit)
    Note over W: Restart
    W->>S: POST invoice item-42 again
    Note over S: Duplicate unless idempotency
```

Even if you persist the checkpoint *immediately after the 201 response*, a crash can happen **before** the DB commit. Saving the checkpoint before the POST risks **losing the invoice** on crash. No ordering of two independent requests creates an exactly-once business effect by itself.

### 18.1. Three Approaches

**1. Upstream/sink idempotency key:**

```http
POST /invoices HTTP/1.1
Idempotency-Key: sync-job-abc:item-42:v3
Content-Type: application/json

{"externalId":"item-42","version":3}
```

The key stays stable across all retries and restarts for **the same logical item/version**. The sink must **actually** implement idempotency per contract; adding headers to an API that ignores them does nothing.

**2. Durable outbox:**

- A local DB transaction writes `sync_items` + `outbox_event(itemId, operationId, payload)` + checkpoint.
- A separate worker reads the outbox, calls the external sink, and updates delivery status.
- Outbox delivery may be at-least-once; the external sink still needs idempotency/reconciliation.
- The reader checkpoint only guarantees **the event reached the durable outbox**, not that partner B finished processing it.

**3. Reconciliation / lookup-by-business-key:**

When the outcome is UNKNOWN, query the sink by `externalId`/`operationId`; if present, mark delivered; if absent, retry per contract. If the sink supports neither lookups nor idempotency, require operator workflows/compensation instead of claiming exactly-once.

### 18.2. An Idempotency Key Must Not Be a Fresh UUID per Attempt

Calling `UUID.randomUUID()` inside a retry loop turns the same operation into distinct requests. Derive the key from the **durable job/item business identity**. If an item's revision/version changes, the key must include version so valid updates are not blocked.

### 18.3. Persisting Auditable Side-Effect Outcomes

A ledger can track `(jobId, itemId, remoteVersion, idempotencyKey, deliveryStatus, sinkResponseId, attempts, lastErrorAt)` with a unique constraint. States `PENDING`/`IN_FLIGHT`/`UNKNOWN`/`DELIVERED` must have clear semantics; after a restart, never assume `IN_FLIGHT` means the request never reached the partner.

## 19. Checksums and Versions Prevent Wrong Replays

Replayed pages do not always carry identical content when the upstream is live:

- First time P1 had record `id=A version=5`.
- After crash/restart, P1 returns record `A version=6`.
- The data sink needs a policy: store **latest known version** or store immutable change events, without mixing the two models.
- If an exact-once snapshot is required, preserve `snapshotId` and reject pages belonging to a newer snapshot.

### 19.1. Never Use Whole-Page Hashes as the Sole Key to Deduplicate Business Records

Two pages can contain the same records in different order or JSON formatting, yielding different page hashes despite identical business effects. Use stable **remote record ID + version** or event IDs for idempotency. Page checksums can detect **snapshot drift**, not replace per-record deduplication.

### 19.2. Deterministic Transforms Matter

If an item transform uses `now()`, random UUIDs, or updated external feature flags on each retry, the same input can yield different output:

- For derived fields, store the transform version and immutable source metadata.
- For fields needing timestamps or new UUIDs, generate them once at run/item creation and persist them in a ledger if exactly-once effects are needed.
- Do not let WebClient/RestClient retries produce semantically different payloads when the server deduplicates by content hash.

## 20. Spring RestClient: Fetching One Page by Cursor

An adapter using `RestClient` should keep trusted base URLs/filters fixed in code/config. Never take a `nextLink` from upstream and call `.uri(rawLink)` against arbitrary hosts without validation (SSRF).

```java
public final class PartnerOrdersClient {
    private final RestClient client;

    public PartnerOrdersClient(RestClient client) {
        this.client = client;
    }

    public PartnerPage fetchPage(
            String requestCursor, String snapshotId) {

        PartnerPage page = client.get()
            .uri(builder -> {
                var b = builder.path("/v1/orders")
                    .queryParam("status", "SETTLED")
                    .queryParam("limit", 500);

                if (requestCursor != null) {
                    b.queryParam("cursor", requestCursor);
                }
                if (snapshotId != null) {
                    b.queryParam("snapshotId", snapshotId);
                }
                return b.build();
            })
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(PartnerPage.class);

        if (page == null || page.items() == null) {
            throw new IllegalStateException(
                "Empty or malformed page envelope");
        }

        if (page.hasMore()
                && (page.nextCursor() == null
                    || page.nextCursor().isBlank())) {
            throw new IllegalStateException(
                "Missing continuation token");
        }

        return page;
    }
}
```

**Assumption:** DTO `PartnerPage` from Section 16 matches the response JSON; configure Jackson/DTO serializers appropriately. The Spring RestClient request factory is configured with dedicated connect/response timeouts, pooling, TLS, OAuth, and proxies.

### 20.1. URI Encoding of Opaque Tokens

Never concatenate `"?cursor=" + requestCursor`. Tokens can contain `+`, `/`, `=`, `%`, or reserved characters. `UriBuilder.queryParam` encodes according to Spring's contract; however, if the upstream supplies an **already URL-encoded** token or full signed link, clarify single vs double encoding. Test round-trips with tokens holding reserved characters and never log raw tokens.

### 20.2. Paging Responses Have Many Failure Modes Beyond HTTP Status

- HTTP 200 with truncated JSON causing DTO decode failures.
- `hasMore=true` missing cursor.
- API returning the exact same cursor repeatedly, creating an infinite loop.
- `snapshotId` changing unexpectedly.
- Same record appearing across multiple pages.
- Response returning `429 Retry-After` or `503`.
- Page `ETag` header conflicting with snapshot consistency contract.
- Timeouts while reading streaming response bodies.
- Proxy redirecting to another endpoint or demanding auth.
- Expired cursor returning HTTP 200 with an error body (bad API contract).

Classify validation failures separately from transient network errors; never endlessly retry the same malformed page.

## 21. Coordinating RestClient: Network Outside Transactions, Page Commits via a Separate Bean

Logical flow:

```java
public final class SyncCoordinator {
    private final PartnerOrdersClient partner;
    private final CheckpointRepository checkpoints;
    private final PageCommitService commits;

    public void run(UUID jobId, Lease lease) {
        while (true) {
            Checkpoint cp = checkpoints.load(jobId);
            checkpoints.assertLease(cp, lease);

            if ("DONE".equals(cp.status())
                    || !cp.hasMore()) {
                return;
            }

            // HTTP I/O outside database transaction.
            PartnerPage page = partner.fetchPage(
                cp.requestCursor(), cp.snapshotId());

            validatePageAgainstCheckpoint(page, cp);

            // commit() is on a separate Spring bean so
            // @Transactional can be applied via proxy.
            commits.commit(cp, page);

            // Loop: reload durable checkpoint. Never
            // rely on an uncommitted in-memory cursor variable.
        }
    }
}
```

`Lease`, `CheckpointRepository`, `validatePageAgainstCheckpoint`, and injected dependencies are **application-implemented** interfaces/helpers. This is an architecturally sound skeleton, not a standalone compilable Java file. Add retries/backoff, deadlines, stop signals, lease renewal, pagination-loop detection, and explicit terminal/finalization semantics.

### 21.1. Why Reload the Checkpoint Every Iteration?

If the DB transaction fails after upsert/CAS advance or the ACK drops, an in-memory `nextCursor` variable might diverge from durable state. Reloading after every commit (or returning a result **guaranteed to return only on successful COMMIT**) prevents the coordinator from running ahead of durable state.

### 21.2. Avoiding Transaction Self-Invocation

If `run()` and `commit()` live in **the same Spring bean**, calling `this.commit(...)` bypasses Spring's `@Transactional` proxy. Sink writes and checkpoint updates could then run in separate implicit auto-commit transactions, breaking atomicity. Separate `PageCommitService` into its own bean/proxy call and add kill/rollback integration tests.

### 21.3. Never Mix Fetch Concurrency with Commit Ordering

For a cursor chain where page N+1 depends on page N's token, fetch **one page at a time** per contract. Trying to prefetch page N+2 before reading response N is typically impossible without independent links. Even if items within one page are processed concurrently, **advance the checkpoint only once all** items are durable or recorded in an outbox.

## 22. Java 17 JDK HttpClient: A Single Page GET Does Not Provide Checkpointing

JDK `java.net.http.HttpClient` does not include an application checkpoint manager. It provides HTTP requests, responses, and timeouts, while loops and durable state belong to the application.

```java
record PageDto(
    List<OrderDto> items,
    String nextCursor,
    boolean hasMore) {}

PageDto fetchJdkPage(
        HttpClient http,
        ObjectMapper mapper,
        URI pageUri)
        throws IOException, InterruptedException {

    HttpRequest request = HttpRequest.newBuilder(pageUri)
        .header("Accept", "application/json")
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();

    HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());

    if (response.statusCode() != 200) {
        throw new IOException(
            "Page HTTP status " + response.statusCode());
    }

    PageDto page =
        mapper.readValue(response.body(), PageDto.class);

    if (page == null || page.items() == null) {
        throw new IOException("Invalid page response");
    }

    return page;
}
```

`OrderDto` is an application-defined DTO. `pageUri` must be built from a fixed approved origin/query spec; never pass arbitrary `nextLink` values without checking host/scheme/port/IP. `HttpRequest.timeout` bounds one request; multi-page jobs need separate overall deadlines and retry budgets.

### 22.1. Never Write Checkpoints Before HTTP Response Validation

Advance state only after decoding the body, validating schema, verifying `snapshotId`, and persisting durably to the sink. HTTP `200` can still carry an empty body, malformed JSON, or an unexpected next link; never checkpoint solely on a 2xx status.

### 22.2. `HttpClient.sendAsync` and Async Side Effects

`sendAsync` returns a `CompletableFuture`; launching page-processing futures and checkpointing as soon as the HTTP fetch future finishes can commit progress before **all item writes** finish. Use `allOf`/structured coordination before committing the transaction, and never ignore future errors or cancellations. Java 17 `CompletableFuture` does not propagate DB transactions automatically; transactions apply only on the thread/proxy context actually executing database writes.

## 23. Reactive WebClient: Sequential Page Reads and Commits

`WebClient` executes requests via `Mono`/`Flux`. Yet asynchronicity **does not** eliminate checkpointing rules: start the next page strictly from the **committed cursor**, not an in-memory token.

### 23.1. HTTP Fetch Adapter

```java
public final class ReactiveOrdersClient {
    private final WebClient webClient;

    public ReactiveOrdersClient(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<PartnerPage> fetch(
            String cursor, String snapshotId) {

        return webClient.get()
            .uri(b -> {
                var u = b.path("/v1/orders")
                    .queryParam("status", "SETTLED")
                    .queryParam("limit", 500);
                if (cursor != null) {
                    u.queryParam("cursor", cursor);
                }
                if (snapshotId != null) {
                    u.queryParam("snapshotId", snapshotId);
                }
                return u.build();
            })
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(PartnerPage.class)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Missing page body")));
    }
}
```

`PartnerPage` is the DTO from Section 16. `retrieve` by default maps HTTP 4xx/5xx to error signals. When inspecting 409/410/429 and `Retry-After`, use `onStatus` or `exchangeToMono`, classifying statuses and consuming/releasing bodies per Spring's contract.

### 23.2. One Page In-Flight, JDBC Commit on `boundedElastic`

This is an **architectural skeleton**; services/repositories must be implemented by the application along with retries, deadlines, and stop signals:

```java
Mono<Void> processNext(UUID jobId, Lease lease) {
    return Mono.defer(() ->
        Mono.fromCallable(() -> checkpoints.load(jobId))
            .subscribeOn(Schedulers.boundedElastic())
            .flatMap(cp -> {
                if ("DONE".equals(cp.status())) {
                    return Mono.empty();
                }

                if (!lease.matches(cp)) {
                    return Mono.error(
                        new IllegalStateException("Lease lost"));
                }

                return reactiveOrdersClient.fetch(
                        cp.requestCursor(), cp.snapshotId())
                    .flatMap(page -> {
                        validatePage(page, cp);

                        // Separate bean; @Transactional invoked via proxy.
                        return Mono.fromRunnable(() ->
                                pageCommitService.commit(cp, page))
                            .subscribeOn(
                                Schedulers.boundedElastic())
                            .then(Mono.defer(() ->
                                processNext(jobId, lease)));
                    });
            })
    );
}
```

Never block JDBC/RestClient on the Reactor Netty event loop. `pageCommitService.commit`'s `@Transactional` runs on the thread executing `fromRunnable`, using a transaction manager bound to **the same `DataSource`**. With R2DBC, use reactive repositories and `TransactionalOperator` to maintain a single DB transaction; never mix JDBC and R2DBC expecting them to share a transaction automatically.

For very long jobs, test memory, subscription, and cancellation behavior of recursive publishers or use a controlled stateful reactive coordinator. Never scatter `subscribe()` inside helpers and persist checkpoints before the pipeline actually finishes.

### 23.3. Why `flatMap` Easily Lets Checkpoints Race Ahead

```java
// Anti-pattern for an ordered page sequence:
pages.flatMap(page -> writePage(page), 16)
     .then(markJobDone());
```

Page 12 can commit before page 11, especially if page 11 has a slow item. For cursor chains, use a **sequential barrier**: fetch page N, complete all writes for N, commit N, then read the committed next cursor to fetch N+1. `concatMap` can preserve *write* order, yet if upstream prefetched/fetched pages before commit or stored cursors outside the transaction, it still breaks.

`Flux.expand` helps walk next links, yet does not automatically wait for **durable sink commits**. Put the commit barrier inside the decision to fetch next, or use a coordinator as shown above.

### 23.4. Cancellation and Thread Safety

When the subscriber cancels:
- The HTTP request may be cancelled, though the server may already have processed it.
- A JDBC transaction already started on `boundedElastic` follows its own commit/rollback lifecycle; never assume cancellation rolls it back automatically.
- Never advance the page cursor without a durable commit.
- Ensure response bodies/`DataBuffer`s are consumed or released.
- Lease/heartbeat management belongs to the job owner rather than relying solely on `doFinally` signals.

## 24. Spring Batch: `ExecutionContext` and `ItemStream`

Spring Batch models restartable batch jobs via:

- **JobInstance**: identical job name and identifying `JobParameters`.
- **JobExecution**: one execution attempt; a `JobInstance` can have multiple `JobExecutions` across restarts.
- **StepExecution**: state of a single step.
- **ExecutionContext**: key/value store persisted by `JobRepository` per job/step.
- **ItemStream**: interface to open, update, and close a stateful reader/writer.

```java
public interface ItemStream {
    void open(ExecutionContext executionContext)
        throws ItemStreamException;

    void update(ExecutionContext executionContext)
        throws ItemStreamException;

    void close() throws ItemStreamException;
}
```

`ItemStream.update` places reader/writer state into `ExecutionContext` for checkpointing at commit points. However, HTTP APIs do not populate cursors into the context automatically: a custom `ItemStreamReader<RemoteOrder>` must still implement page reading, next tokens, item indexes, and snapshots.

### 24.1. State of an HTTP `ItemStreamReader`

```text
stepExecutionContext:
  currentPageRequestCursor
  nextCursorFromCurrentPage
  currentPageItemIndex
  snapshotId
  queryFingerprint
  finished
```

If chunk size=100 while API page size=500, a chunk can commit mid-page. The reader must know how to re-fetch the current page and skip **already-committed** items. If the API returns unstable live pages, item index 100 in the current page may point to a different record on restart; use snapshots or per-item ID/version deduplication.

### 24.2. `JobParameters` and Restarts

If every retry/restart supplies a fresh identifying parameter `runTimestamp=Instant.now()`, Spring Batch creates a **new `JobInstance`** instead of restarting the failed `JobInstance`. Define identifying parameters by partner/tenant/dataset/snapshot/logical job so restarts resume the right instance.

### 24.3. Transaction Boundaries Remain a Design Responsibility

Spring Batch persists `ExecutionContext` along its chunk/step lifecycle, yet you must verify:
- What actual transaction coupling exists between the business sink and `JobRepository`.
- That reader/writer `saveState` was not accidentally disabled.
- That async/multithreaded chunk execution never advances context ahead of durable writes.
- External sink idempotency, retries, and restartability.
- Crash/rollback tests on your specific Spring Batch version.

**Never** assume "using Spring Batch equals exactly-once." Across separate `DataSource`s or external APIs, checkpoint metadata may sit in a different transaction than the business sink.

Sources: https://docs.spring.io/spring-batch/reference/domain.html and https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html.

## 25. HTTP 429, 5xx, Retries, and Resuming

A page GET is typically safe/idempotent under HTTP semantics, yet **retry only within budget** and never advance checkpoints on failed attempts.

| Status / Error | Checkpoint | Handling |
|---|---|---|
| 200 + valid body | Advance after durable sink | Validate items/`hasMore`/token/snapshot |
| 200 + malformed/truncated JSON | Unchanged | Parse error; bounded retry if transient |
| 204/206 | Never default to DONE | Follow API contract, validate page completeness |
| 301/302/307/308 | Never follow unknown URLs | Redirect/SSRF/TLS/credential policy |
| 400 invalid cursor | Unchanged | Inspect fingerprint/query/token |
| 401/403 | Unchanged | Bounded auth refresh / operator check |
| 404/410 | Unchanged | Snapshot/endpoint/token expiry policy |
| 409/412 | Unchanged | Conflict/snapshot precondition |
| 429 | Unchanged | `Retry-After` + backoff/jitter |
| 500/502/503/504 | Unchanged | Bounded retry / circuit breaker |
| TCP reset / read timeout | Unchanged | GET retry within budget |
| DB deadlock / write failure | Unchanged if tx rolls back | Retry DB tx with same page if eligible |
| Lease/fence CAS failed | Must not advance | Stale worker must stop |
| Cancellation / shutdown | Keep only committed checkpoint | Graceful pause/recovery |

### 25.1. `Retry-After` Can Be an HTTP-Date

`Retry-After` can be **delay-seconds** or an **HTTP-date**. When parsing, cap waits against the remaining deadline, stay within partner quotas, add controlled jitter, and avoid multi-layer retries multiplying attempts.

```text
perPageAttempts <= 3
pageAttemptTimeout = 10s
totalJobExecutionSlice = 30min
backoff = exponential with jitter, max 10s
429 = honor Retry-After where feasible
checkpoint = unchanged on every failed attempt
```

This is an **example policy**, not Spring or Resilience4j defaults. If `Retry-After` exceeds cursor TTL or the execution slice, move the job to `RETRY_WAIT`/`PAUSED` with a token-revalidation plan instead of sleeping past TTL and blindly resuming.

### 25.2. Errors at Different HTTP Phases

- DNS/connect/TLS: attempt received no response; may retry if transient.
- Response headers succeeded yet body read broke halfway: **incomplete page**, never commit cursor.
- 200 with changed DTO schema: contract failure, do not retry forever.
- Retrying an HTTP GET can hit a newer snapshot if the API lacks consistent snapshots; sinks must still be idempotent.
- Retrying an external POST **is not** like retrying GET; require idempotency keys and reconciliation.

### 25.3. Bulkheads and Circuit Breakers Do Not Complete Jobs

When a `CircuitBreaker` is OPEN or a `Bulkhead` is full, **keep the checkpoint unchanged** and wait per policy. Never mark `DONE` due to "no response," and avoid spinning on `CallNotPermittedException` burning CPU.

## 26. Deadlines, Leases, and Shutdown Handling

Multiple independent clocks exist:

| Clock | Scope |
|---|---|
| DNS / pool acquire / connect / TLS / read timeout | One network phase |
| Page attempt deadline | HTTP response body + decoding |
| Logical job slice deadline | One execution slice |
| Lease TTL / heartbeat | Exclusive worker ownership |
| Upstream cursor / snapshot TTL | Token validity |
| Retry budget / retention | Automated recovery window without operator |

A JDK `HttpRequest.timeout(10s)` does not bound a 5-hour job. Similarly, a 60s lease does not mean an HTTP page request can take 60s; heartbeats must run even when networking stalls, or the worker must re-verify its lease inside the DB transaction before committing.

### 26.1. Graceful Shutdown

1. Stop accepting new pages and signal shutdown.
2. Allow any in-flight page transaction to commit or roll back within a finite grace period.
3. Save `PAUSED` / release lease only while ownership still holds.
4. Never flush an "in-memory next cursor" for an uncommitted page.
5. If killed before callbacks run, recovery relies on the last committed checkpoint.

### 26.2. Connection Pools Are Not Checkpoints

In-memory HTTP keep-alive connections, TLS sessions, and caches vanish on pod restarts. Checkpoints store **logical page position**, not serialized TCP sockets or `WebClient` instances. On restart, rebuild transport from config/TLS/proxy/secret stores, verify query fingerprints, and resume from the committed cursor.

### 26.3. Token Expiry Before Retry

If an upstream cursor is valid for 15 minutes while a job backs off or suspends for 30 minutes, apply a policy to restart snapshots/rescans from committed business watermarks or involve an operator. Never "edit" tokens or skip failed pages.

## 27. Link Pagination, Redirects, and SSRF

An API may return an HTTP Link header:

```http
Link: <https://api.partner.example.invalid/v1/orders?cursor=abc>; rel="next"
```

RFC 8288 `Link` **differs** from `HTTP 3xx Location`. If checkpoints persist full next URLs, you must:

- Parse Link headers properly; never split strings with arbitrary regexes.
- Validate `https`, exact approved host/port, path, query parameters, and tenant.
- Enforce IP/DNS policies at the connect boundary, not just one-time hostname validation.
- Never forward `Authorization`/Cookie to different origins.
- Cap redirect hops and block HTTPS→HTTP downgrades.
- For signed expiring URLs, treat embedded query tokens as bearer capabilities; never log them.
- Preserve query fingerprints/snapshots and validate expiration on resume.

When possible, storing **opaque cursors** and constructing URLs against a fixed base URL is easier to secure than storing response-supplied URLs. A partner API's `nextLink` is not unconditionally trustworthy if the partner is compromised or responses are tampered with.

## 28. Partial Failure: Should One Corrupt Record Fail the Entire Page?

Suppose a page has 500 records: 499 valid and 1 unparseable. Three policies exist:

1. **All-or-nothing:** roll back the page, keep cursor unchanged; fix the bug then reprocess.
2. **Durable quarantine:** write the bad record into a quarantine/dead-letter table **inside the same transaction** as valid items and the checkpoint; reprocess separately with proper permissions and workflows.
3. **Partial commit with item ledger:** commit by chunks/items, tracking durable IDs/versions and advancing `nextCursor` only once the entire page is resolved.

Which policy fits depends on the data contract. **Silently running `catch (Exception e) { continue; }` and advancing the cursor** causes silent, hard-to-detect data loss.

### 28.1. Quarantining Must Be a Durable Commitment

```sql
CREATE TABLE sync_quarantine (
    job_id          uuid NOT NULL,
    tenant_id       text NOT NULL,
    remote_id       text NOT NULL,
    remote_version  text NOT NULL,
    error_code      text NOT NULL,
    quarantined_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, remote_id, remote_version)
);
```

Quarantine entries need status, owner, and retry policies so they do **not** become a data graveyard. For PII or sensitive payloads, store only redacted metadata or encrypted payload references; never dump raw records to logs.

### 28.2. Pre-Commit Data Validation

- Reject `items=null` or items lacking stable IDs.
- Validate `remoteVersion` and tenant/partner binding.
- Validate timestamp precision and ordering/tie-breakers when using keysets.
- Validate `snapshotId` and pagination metadata consistency.
- Validate byte counts, record counts, and JSON depth per contract.
- Validate monetary values, decimal precision, and schemas.
- Check duplicate IDs within the same page: use deterministic version ordering or fail.
- Never infer `DONE` from an empty page when `hasMore=true`.

**HTTP 200 does not mean a page is safe to commit**; parse, validate, durably process, and advance inside transactions.

## 29. Data Aggregation: Replaying Pages Can Double-Count

A job may sum revenue rather than storing every individual order:

```java
// Anti-pattern if pages can be replayed:
long count = countSoFar + page.items().size();
BigDecimal total = totalSoFar.add(
    page.items().stream()
        .map(Order::amount)
        .reduce(BigDecimal.ZERO, BigDecimal::add));
```

If the total was persisted before the cursor committed, restarting adds the same page twice. The result **looks plausible** yet is wrong.

### 29.1. Option A — Persist Idempotent Source Rows First, Then Aggregate

```sql
SELECT
    tenant_id,
    COUNT(*) AS order_count,
    SUM((payload->>'amount')::numeric)
        AS total_amount
FROM sync_items
WHERE partner_id = :partner_id
GROUP BY tenant_id;
```

This assumes JSON `amount` is a valid number and `sync_items` models **current state**. If business counts historical changes, use immutable events/ledgers instead of keeping only one row per ID.

### 29.2. Option B — Durable Contribution Ledger

```sql
INSERT INTO sync_contributions (
    job_id, event_id, amount)
VALUES (:job_id, :event_id, :amount)
ON CONFLICT (job_id, event_id)
DO NOTHING
RETURNING amount;
```

Add only the `amount` returned by `RETURNING` to the aggregate **within the same transaction** as the ledger and checkpoint. On replay, duplicate events return zero rows → never counted twice.

If items can be corrected or cancelled, use reversal entries or delta updates checking old/new versions. Never delete and re-add contributions outside a transaction when multiple workers run.

### 29.3. `MAX` Timestamp Does Not Guarantee Completeness

`MAX(updatedAt)` looks idempotent, yet if a 15:00 item commits before 14:59 items finish, publishing `MAX` as a global watermark can skip 14:59 on restart. Publish a watermark only once **all data up to that watermark** is durable; across partitions, compute the safe boundary across every partition.

### 29.4. Final Aggregation Is a Phase Needing Its Own Checkpoint

A typical pipeline:

```text
FETCH_AND_STAGE (per-page checkpoint)
   -> RECONCILE (dedup + completeness)
   -> AGGREGATE (deterministic from durable staging)
   -> PUBLISH_RESULT (idempotent artifact)
   -> DONE
```

If completion requires uploading a report to object storage or a partner API, `FETCH_DONE` does not mean the job finished. Persist dedicated state/fencing/idempotency for finalization and publication so late crashes do not emit duplicate reports.

## 30. Multi-Partition Jobs: Checkpoint per Shard, Never Share One Token

A partner supports partitioning by `region=VN/TH/SG` or tenant IDs. Each partition tracks its own cursor and status:

```text
Job sync-orders-2026-12-11:
  VN -> cursor=vn-57, RUNNING
  TH -> cursor=th-63, DONE
  SG -> cursor=sg-41, PAUSED

Global: not DONE
```

### 30.1. Reference Schema

```sql
CREATE TABLE sync_partition_checkpoints (
    job_id        uuid NOT NULL,
    partition_id  text NOT NULL,
    next_cursor   text,
    has_more      boolean NOT NULL DEFAULT true,
    status        text NOT NULL,
    version       bigint NOT NULL DEFAULT 0,
    fence_token   bigint NOT NULL DEFAULT 0,
    lease_owner   text,
    lease_until   timestamptz,
    PRIMARY KEY (job_id, partition_id)
);
```

When restarting SG, there is no need to re-fetch TH if TH is already `DONE` and permitted by the snapshot/run contract. If the source requires global snapshot consistency, every partition must share the same `snapshotId`/upper bound, and snapshot expiration may require restarting/reconciling the entire run.

### 30.2. Never Compute Global Progress from Max Cursor

Cursors are usually opaque and incomparable. Measure progress from committed counts/statuses and estimates if the API provides totals; label progress `estimated` rather than "exact 80%" when totals fluctuate.

For time-window watermarks, the global safe watermark is typically bounded by the **slowest partition** plus visibility/lag policies, not `MAX(local timestamps)`. Never publish a complete global result while any partition remains `FAILED` or `PAUSED`.

### 30.3. Parallelize Only Across Independent Boundaries

Requests inside **one cursor chain** have sequential dependencies. Parallelism is valid when:
- The API provides independent partition keys/tokens.
- Partitioned data is non-overlapping, or the sink deduplicates overlaps.
- Each partition owns its own lease/fence/checkpoint and bounded concurrency.
- Aggregation and finalization enforce a barrier across all partitions.

Never let multiple threads concurrently overwrite `sync_jobs.next_cursor` just because you have a "large worker pool" without partitioning semantics.

## 31. File/Object Storage Checkpoints: Transactions No Longer Span One DB

A job may export 40,000 pages to CSV/Parquet/object storage:

```text
Fetch page N
  -> Write N.tmp
  -> Verify row count/checksum
  -> Flush/sync if required by storage semantics
  -> Publish N.complete / object version
  -> Record manifest/checkpoint
```

### 31.1. Crash After Publish Yet Before DB Checkpoint

File N already exists while the checkpoint still points to N-1. Restarting may rewrite N. Use **deterministic file/object keys** from `(jobId, snapshotId, pageId)`, verify checksums/sizes, and use conditional creates or versioned writes when supported by the backend. Never generate a fresh random UUID per retry and leave duplicate files behind.

### 31.2. Crash Before Publish

Temp files may be truncated; treat files/objects as durable only once an explicit completion marker or valid manifest entry exists. Enforce temp cleanup lifecycles, quotas, and checksums. On filesystems, even an atomic rename on the same filesystem **does not prove bytes were fsynced to disk**, so check OS durability semantics; object stores define their own contracts.

### 31.3. DB Checkpoints and Object Stores Do Not Share a Transaction

If the DB checkpoint advances before publishing the object, crashes create **missing files**. If the object publishes first, crashes can trigger replays. Design idempotent object publishing, durable manifests/outboxes, and reconciliation by object key/checksum. For final reports, publish **one final manifest** only after all partitions/pages complete and verify.

### 31.4. CSV Appending Is a Crash Trap

Saving only `lastLineNumber` when an append flushed a partial line or un-synced bytes corrupts the CSV on restart. Write immutable per-page fragments and concatenate/finalize afterward, or track byte offsets/checksums with durable fsync semantics. Never rely on stdout logs like "appended 500 records" as checkpoints.

## 32. Securing Checkpoints and Continuation URLs

Checkpoints hold more than a page number:

- Cursors can be signed bearer capabilities or tenant-bound.
- Next links can carry query tokens and expirations.
- Query fingerprints/filters can contain user data.
- Outboxes/quarantines/aggregates can contain PII.
- Resumes must re-verify permissions, partner scopes, and secret versions.

**Controls:**

1. Authorize `jobId`/tenant on every resume or operator action.
2. Restrict workers to updating jobs belonging to approved partners/partitions.
3. Encrypt cursors/payloads at rest when required by policy; restrict DB/backup access.
4. Never log raw cursors, signed next URLs, or API tokens into logs or metric labels.
5. Validate query fingerprints, schema/API versions, and snapshots before every resume.
6. Never persist raw `Authorization` or Cookie values; fetch fresh credentials from a secret manager.
7. When next links are URLs, validate exact HTTPS host/port/path/query, DNS/IP at the connect boundary, redirects, and SSRF.
8. Never turn remote server responses into unchecked local filesystem paths.
9. Require auditing/approval for manual checkpoint resets/rewinds since they can trigger duplicate external effects.
10. Secret rotation/re-auth must never alter the tenant or query scope of an old cursor.
11. Enforce data retention, erasure requests, and backup consistency policies.

**Note:** TLS/mTLS authenticates the peer, not whether the response body/page matches the right tenant or schema; always validate payloads. A token valid for tenant A does not authorize tenant B.

## 33. Observability: Actual Progress vs. Estimated Progress

Separate three metric groups:

| Group | Suggested Metric | Meaning |
|---|---|---|
| Job | `sync.jobs.total{state}` | RUNNING/PAUSED/DONE/FAILED |
| Progress | `sync.pages.committed` | Durably committed pages |
| Progress | `sync.items.processed` | Items scanned, may include replays |
| Progress | `sync.items.unique_persisted` | Effective unique records after dedup |
| Progress | `sync.checkpoint.age_seconds` | Time since last successful checkpoint |
| Network | `sync.http.requests.total{status}` | Actual HTTP attempts, distinct from logical pages |
| Network | `sync.http.retry.total{reason}` | Retries caused by 429/5xx/network |
| Network | `sync.http.page.duration` | Fetch/deserialize duration per page |
| DB | `sync.db.page_commit.duration` | Transaction duration |
| DB | `sync.checkpoint.cas_failed.total` | Stale version/fence/lease conflicts |
| Worker | `sync.lease.renew_failures` | Lost leases |
| Recovery | `sync.resume.total{cause}` | Resumes after restart/crash/manual |
| Recovery | `sync.replayed.pages.total` | Re-processed pages |
| Recovery | `sync.duplicate.items.total` | Item conflicts/dedup counts |
| Quality | `sync.quarantined.items.total` | Quarantined items |
| Quality | `sync.snapshot_mismatch.total` | Snapshot drift |
| Quality | `sync.cursor_expired.total` | Expired continuation tokens |
| Consistency | `sync.watermark.lag_seconds` | Lag behind safe window |
| Aggregation | `sync.finalization.pending` | Fetching done, publication pending |

These are **illustrative metric names**, not automatic Spring/Resilience4j built-ins. Use bounded labels: `partner=orders`, `status_class=5xx`, `reason=cursor_expired`, `worker_pool=a`. **Never** use raw cursors, tenant IDs, signed URLs, or per-item IDs as high-cardinality labels.

### 33.1. 99% Progress Does Not Justify Marking DONE

Upstream `totalCount` can drift, APIs may offer only a snapshot approximation, or finalization may take minutes. Report separately:

```text
committedPages: 4807
committedItems: 2_403_500
estimatedTotalPages: 5000
snapshotStatus: VALID
jobState: RUNNING
finalization: NOT_STARTED
```

`estimatedTotalPages` is not a resume truth source. `DONE` is valid only once the last page plus all required side effects and finalization are durable.

### 33.2. Correlation for Incident Investigation

Sanitized logs can emit internal `jobId`, page ordinal, cursor hash/fingerprint (never the full token), non-sensitive `snapshotId`, partner HTTP request ID, checkpoint version, and fence token. Use trace IDs to link page fetches with DB commits. Never log raw bodies, PII, or Authorization headers.

## 34. Designing Tests Around Crash Points, Not Only HTTP 200

A strong test uses a **real HTTP stub + durable checkpoint store + sink**. Mocking `fetchPage` to return a list and asserting `processed=100` tests only the business loop, missing network decoding, restarts, transactions, and connection failures.

### 34.1. Intentional Fault-Injection Points

```mermaid
flowchart TD
    A["Load C0"] --> B["HTTP GET P1"]
    B --> C["Decode + validate P1"]
    C --> D["Begin DB transaction"]
    D --> E["Upsert page items"]
    E --> F["Advance C0 -> C1"]
    F --> G["COMMIT"]
    G --> H["ACK to coordinator"]
    H --> I["GET P2"]
    B -. "Kill/reset" .-> X["Restart from durable state"]
    C -. "Kill/reset" .-> X
    E -. "Kill/rollback" .-> X
    F -. "Kill/rollback" .-> X
    G -. "Crash before ACK" .-> X
```

Minimum tests:

1. Crash before HTTP response completes → no checkpoint advance.
2. Crash after HTTP parse, before DB transaction → reload C0.
3. Throw after n-1 item upserts before checkpoint → DB rolls back entire page.
4. Throw after checkpoint UPDATE before COMMIT → rolls back both data and cursor.
5. Crash after COMMIT before coordinator receives ACK → reload C1.
6. Two workers restart concurrently → only the valid fence commits.
7. Client refreshes/retries same page → unique keys/version guard blocks duplicates.
8. Expired cursor → `FAILED/RECOVERY`, never skipped.
9. Quarantine one item → audit/ledger commits alongside cursor if allowed by policy.
10. Crash on final page before publishing report → resume finalization / idempotent output.

### 34.2. Count Network Attempts Rather Than Trusting Logs

MockWebServer/WireMock can record exact HTTP requests:

```text
Response page 1: 200 + items [A,B] + next=C1
Response page 2: 200 + items [C,D] + next=C2
Response page 3: 200 + items [E]   + hasMore=false

Crash injection after P2 commit:
  expected durable cursor = C2
  restart first request uses cursor C2
  expected final unique items = A,B,C,D,E
```

An API without snapshots may return altered responses on replay; to test checkpoint mechanics cleanly, start with **immutable fixtures**, then add dedicated source-drift tests.

### 34.3. Test Concurrency with Latches and Fencing

Never use arbitrary `Thread.sleep` calls hoping to trigger races. Use barriers/latches:

- A claims fence 41 and pauses before commit.
- Expire lease via fake DB clock or test-controlled state.
- B claims fence 42 and commits the page.
- Release A and assert CAS affected rows = 0 and full transaction rollback.
- Assert cursor never regresses and zero duplicate durable records exist.
- B loses heartbeat → cannot commit the next page once the fence changes.

Logic using DB `clock_timestamp()` cannot easily inject fake clocks. In real integration tests, configure a short test lease TTL or update lease expiry directly in an isolated test DB, while using latches/transaction barriers to eliminate flakiness.

### 34.4. Define Expected Outcomes Precisely

`ProcessedCount=6` on a job with 5 unique items can be completely valid due to replays. Assert **uniqueness/integrity** and checkpoint accuracy rather than forcing HTTP fetch counts to equal page counts on every failure run. Distinguish `attemptedItems`, `durablyAppliedItems`, and `businessCommittedOutcomes`.

## 35. Runbook: How to Resume a Dead Job

Suppose alerting reports:

```text
job_id: 6bd4-... (example)
tenant: tenant-A
partner: orders-api
state: RUNNING
lease_until: 2026-12-11T09:00:00Z (already expired)
last_committed_cursor: cursor-4807
pages_committed: 4807
last_success_at: 2026-12-11T08:58:12Z
last_error: pod_terminated
```

**Never** manually update `next_cursor = cursor-4808` just because logs say page 4808 was fetched. Follow:

### Step 1 — Assess Impact

- Which tenant/source/snapshot does the job belong to?
- Did the destination receive data via DB transactions or external APIs?
- Are there external side effects needing reconciliation?
- Does the SLA allow automatic replay or require operator intervention?
- Has a newer job already superseded this job?

### Step 2 — Inspect Durable Checkpoint and Ownership

- Read `status, query_fingerprint, snapshot_id, next_cursor`.
- Read `lease_owner, lease_until, fencing_token, version`.
- Confirm **job is not `DONE`** and not admin-`CANCELLED`.
- If the lease is unexpired, never steal ownership without a safe failover decision.
- If the lease expired, claim via conditional update and increment the fence.

### Step 3 — Verify Source and Destination Readiness

- Are partner credentials still valid and authorized?
- Are cursor/snapshot still valid per the API?
- Does the query config still produce the same fingerprint?
- Have API schemas or transform versions changed?
- Do target tables have intact unique constraints, permissions, and storage capacity?
- Is there an upstream incident requiring `Retry-After` or pause first?

### Step 4 — Resolve Any UNKNOWN Side Effects

If the job already POSTed to an external sink, query external operation IDs/ledgers; mark delivered if confirmed, or retry with the exact same idempotency key per contract. Never re-invoke side effects using a new UUID.

### Step 5 — Resume from the Committed Cursor

Take `next_cursor` directly from the committed row. Fetch one page and validate items/metadata. Never alter `pageSize`, filters, or sort. If the snapshot expired, switch to the API's recovery/overlap or restart plan instead of guessing tokens.

### Step 6 — Monitor Transactions and Fences

Every page commit must assert CAS affected rows = 1. If 0 rows, the worker is stale or state changed: **roll back** and stop the instance. Never let a worker "keep trying" after losing ownership.

### Step 7 — Verify Completeness

- Verify committed items/pages against current/upstream counts only within meaningful snapshot bounds.
- Inspect duplicates in ledgers, missing-item alerts, and quarantine queues.
- Cross-check checksums/record versions, window boundaries, and tombstones when available.
- Never claim complete data if an upstream live-offset API lacked snapshot guarantees.

### Step 8 — Finalize Exactly Once per Semantics

After the last page, finish aggregation/reconciliation, publish results idempotently, and mark `DONE` once all required effects are durable. If finalization fails, resume the **finalization phase** rather than resetting pagination to the start.

### Step 9 — Audit and Preserve Evidence

Record state transitions, checkpoint versions/fences, sanitized HTTP error classes, partner request IDs, and timestamps. Keep raw cursors, Authorization headers, and PII out of logs. Any manual rewind needs an explicit reason, scope, and approval.

### Step 10 — Post-Incident Improvements

If replay volume is too large, shrink page/chunk sizes or increase checkpoint frequency. If cursors expire frequently, negotiate longer snapshot TTLs or move to incremental keysets/change feeds. If pods fight over leases, review scheduler ownership and heartbeats. If backlogs grow, adjust quotas/bulkheads instead of simply cranking up retries.

## 36. Recovery Drill: Three Pages, Three Crash Points

Assume a fixed source snapshot:

```text
P0(cursor=null):    [A:v1, B:v1] -> next=t1
P1(cursor=t1):      [C:v2, D:v1] -> next=t2
P2(cursor=t2):      [E:v1]       -> hasMore=false
```

Using PostgreSQL `sync_items` with unique `(tenant, partner, remote_id)` and `sync_jobs` checkpoints. Worker holds fence 77.

### Drill A — Crash After Writing Items Yet Before COMMIT

```text
BEGIN
  upsert A:v1, B:v1
  UPDATE checkpoint t1
  crash (transaction not committed)

Restart:
  checkpoint still null
  A/B not visible from rolled-back transaction
  fetch P0 again
  commit A/B + t1 atomically
```

**Expected:** at job end, A, B, C, D, and E each have one durable effect; P0 may have been fetched twice. If A/B existed before restart while `t1` remained uncommitted, transaction coupling is broken (or an external side effect occurred).

### Drill B — Crash After COMMIT Before Receiving ACK

```text
BEGIN
  upsert A:v1, B:v1
  UPDATE checkpoint t1
COMMIT succeeds
network between DB/worker breaks before ACK

Restart:
  load checkpoint = t1
  first next request fetches P1
  A/B already durable
```

**Expected:** zero duplicates. Even though the caller saw an exception before restart, **never assume** the DB commit rolled back; read the DB to determine actual outcome.

### Drill C — External Sink Commits Yet DB Checkpoint Does Not Advance

```text
Worker -> external POST A with stable key job-42:A:v1
Sink commits A and response is lost
Worker crash before local checkpoint
Restart fetches P0 again
Worker sends POST A with SAME key
Sink returns prior result / deduplicates
Worker advances checkpoint after all effects durable
```

**Expected:** the external sink executes exactly one business effect for A. If the sink lacks idempotency, reconcile by business ID or provide a manual workflow; the test must never falsely claim exactly-once.

### 36.1. What an Integration Test Can Assert

```java
// Test sketch: harness owns a Postgres test DB and HTTP stub.
// Not a standalone runnable test without fixture classes.

@Test
void restartAfterCommittedPageResumesAtNextCursor() {
    harness.start("job-42");
    harness.failAfterDbCommitOnPage(1);

    assertThrows(
        SimulatedCrash.class,
        () -> harness.runUntilFailure("job-42"));

    assertEquals(
        "t1", harness.loadCommittedCursor("job-42"));

    harness.restart("job-42");
    harness.runToCompletion("job-42");

    assertEquals(
        Set.of("A", "B", "C", "D", "E"),
        harness.loadDurableRemoteIds("job-42"));

    assertEquals(
        "DONE", harness.loadJobStatus("job-42"));

    assertEquals(
        "t1", harness.firstCursorAfterRestart());
}
```

`harness` and `SimulatedCrash` are **hypothetical test fixtures** illustrating assertions. Real tests must exercise the actual production code paths (RestClient/WebClient/HttpClient, `PageCommitService`, database transactions/leases). Count upstream requests separately; never assert `requests == pages` on crash-injection tests.

## 37. Misconceptions and Failures to Avoid

1. **"HTTP 200 means the page finished processing."** False: decoding, validation, and sink commits still remain.
2. **"Finished reading the last item in RAM means we can save the checkpoint."** False: effects must be durable.
3. **"Checkpointing first avoids re-reading pages."** It can **lose data** if crashing before the sink write.
4. **"Writing data before checkpointing is enough for exactly-once."** False: crashes between the two writes cause replays; sinks must be idempotent.
5. **"`@Transactional` covers both PostgreSQL and external POSTs."** Not an automatic distributed transaction.
6. **"Keeping the DB transaction open across HTTP GET is safer."** False: extends locks/connections and cannot make remote HTTP atomic.
7. **"Page index is a durable identity for a live dataset."** False when inserts/deletes shift offsets.
8. **"`offset += pageSize` is always right."** Only if specified by the API contract.
9. **"Fewer items than limit means end of pages."** Not for all cursor APIs.
10. **"An empty page with `hasMore=true` means DONE."** False: follow the next token and contract.
11. **"Cursors are IDs you can decode yourself."** False: opaque continuation tokens.
12. **"Cursors work across any filter/pageSize/tenant."** Usually false; store query fingerprints.
13. **"An expired token means the last page."** False: requires recovery.
14. **"`snapshotId` is just for metrics."** It can be a mandatory part of the resume point.
15. **"A page ETag snapshots the whole dataset."** False unless the API defines that contract.
16. **"Storing `updatedAt` alone is enough."** False with timestamp ties and late data.
17. **"Keyset never duplicates or skips."** False if sort keys mutate or ordering is unstable.
18. **"`Max(updatedAt)` durable means every older record is durable."** False.
19. **"Every deletion appears in the list of current records."** False: needs tombstones or reconciliation.
20. **"A repeated page is an HTTP error."** It may be a normal replay; sinks need idempotency.
21. **"A unique `remote_id` suffices for historical event counts."** False: needs event IDs/versions per model.
22. **"`Counter += pageSize` is replay-safe."** False: totals double-count.
23. **"Job is DONE as soon as `nextCursor` is absent."** Validation, finalization, and side effects may still remain.
24. **"Two pods sharing a cursor is harmless if upserts are idempotent."** Causes checkpoint races, wasted cost, bad aggregations, and duplicate external effects.
25. **"Once a lease expires, the stale worker surely stopped."** False: fencing is needed.
26. **"CAS affecting 0 rows is minor and can be ignored."** False: must roll back.
27. **"`SKIP LOCKED` solves consistency for every query."** False: fits queue-like row claims.
28. **"Spring Batch `ExecutionContext` automatically understands REST cursors."** False: the reader must implement state.
29. **"Adding a fresh `runTimestamp` restarts the same `JobInstance`."** It can create a separate `JobInstance`.
30. **"Reactive `flatMap` preserves commit order."** False under concurrency.
31. **"`Mono` completion always means a durable DB commit."** Only when the publisher accurately drives the transaction lifecycle.
32. **"JDK `sendAsync` is completely done when the HTTP future finishes."** Other async side effects may still be running.
33. **"Timeout-cancelling a request guarantees external side effects roll back."** False.
34. **"The connection pool holds checkpoints."** False: connections are transient resources.
35. **"One global cursor for three independent partitions."** False: per-partition checkpoints.
36. **"`Global watermark = max(partition watermarks)`."** Can skip data in slower partitions.
37. **"File rename + Postgres update form one atomic transaction."** False.
38. **"Logging `processed page=4812` suffices for restarts."** False: durable checkpoints are required.
39. **"Retry every 401/403/429 immediately."** False: classify and respect quotas/backoff.
40. **"Raw `nextLink` from a partner is always trustworthy."** False: validate SSRF/TLS/allowlists.
41. **"Having checkpoints means deduplication is unnecessary."** False: crashes and replays still happen.
42. **"Zero replayed HTTP requests is the right metric."** The goal is **zero lost data and zero duplicate business effects** within contract bounds.

## 38. Production Implementation Checklist

- [ ] Choose an immutable logical job ID and `tenant/partner/dataset` scope.
- [ ] Confirm whether the API uses page/offset/cursor/keyset/time-window/snapshot or Link.
- [ ] Define checkpoint as **next page to fetch after durable work**, not last page seen.
- [ ] Include a `queryFingerprint` covering filters/sort/page size/API/transform versions and identity scope where needed.
- [ ] Never decode or alter opaque cursors.
- [ ] For keysets, enforce total ordering with a unique tie-breaker.
- [ ] For watermarks, handle timestamp ties, late data, overlaps, and tombstones.
- [ ] For offsets over live datasets, prepare a snapshot or reconciliation plan.
- [ ] Track `snapshotId`, `upperBound`, TTLs, and recovery for expired snapshots/tokens.
- [ ] Never infer `DONE` solely from empty items or estimated page counts.
- [ ] Set terminal status only after final page, side effects, and aggregation per contract.
- [ ] Keep checkpoints in a durable store supporting failover to another node.
- [ ] Include status, version, lease owner, lease deadline, and fence token in the schema.
- [ ] Validate ownership/fences on every claim, heartbeat, and commit.
- [ ] Combine DB items + checkpoint in one transaction when sharing a `DataSource`.
- [ ] Never hold DB transactions or row locks across HTTP network waits.
- [ ] Throw and roll back when CAS update affects 0 rows.
- [ ] Protect upserts/ledgers with stable business keys and versions against replays.
- [ ] Never overwrite newer records with older replays when versions exist.
- [ ] Use idempotency keys/outboxes/reconciliation for external sinks.
- [ ] Persist quarantined bad items durably or roll back the entire page.
- [ ] Ensure counters/aggregates do not double-count on replays.
- [ ] Give final aggregations their own finalization checkpoint and idempotent publication.
- [ ] Ensure all mandatory pages/partitions reach `DONE` before global `DONE`.
- [ ] Give multi-partition jobs per-partition checkpoints/leases and a safe global watermark.
- [ ] Configure TLS/SSRF/credentials/timeouts/pools properly in HttpClient/RestClient/WebClient.
- [ ] Never follow `nextLink` or redirects outside approved hosts/ports/IPs.
- [ ] Honor quotas/backoff/`Retry-After` and bounded attempts on 429/5xx retries.
- [ ] Never endlessly retry permanent invalid cursor or schema errors.
- [ ] Enforce overall job deadlines and graceful stops after durable page boundaries.
- [ ] Protect cursors and next links as sensitive tokens when applicable.
- [ ] Never log raw Authorization, signed URLs, cursors, or PII.
- [ ] Instrument metrics separating network attempts, committed pages, and unique persisted items.
- [ ] Alert on stale checkpoints, lease failures, expired cursors, and snapshot mismatches.
- [ ] Test crashes before/after DB COMMIT and before ACK.
- [ ] Test transaction rollbacks across both data and cursor when one item fails.
- [ ] Test dual workers/fencing, lease expiry, and CAS conflicts.
- [ ] Test cursor/offset/empty pages, identical tokens, and expired tokens.
- [ ] Test source inserts/deletes/updates between pages and snapshot contracts.
- [ ] Test rate limits, `Retry-After`, timeouts, truncated bodies, and cancellation.
- [ ] Test external sink UNKNOWN outcomes and repeated idempotency keys.
- [ ] Test output files, object manifests/checksums, and finalization replays.
- [ ] Test resuming with mismatched `queryFingerprint` → fail closed.
- [ ] Maintain an operator runbook for pausing, resuming, resetting, and auditing reconciliations.

## 39. Self-Check Questions and Exercises

1. How does a checkpoint differ from `lastCursor` held in a Java variable?
2. Why is "received HTTP 200" insufficient to advance a checkpoint?
3. Which crash scenario causes checkpointing **before** sink writes to lose data?
4. Why can writing data **before** checkpointing produce duplicates?
5. What crash window does an atomic transaction close when data and checkpoints share a DB?
6. Why does losing a database COMMIT ACK leave the client unsure of the outcome?
7. Distinguish at-least-once HTTP fetching from effectively-once durable effects.
8. Should an opaque cursor be decoded to infer a record offset?
9. Should you save the next cursor or the cursor used for the just-processed page? What about subpage resume?
10. If a page is empty yet `hasMore=true`, what should the application do?
11. Why must `nextCursor=null` be distinguished between initial start and `DONE`?
12. How are offsets affected by inserts and deletes between pages?
13. What stable total ordering and tie-breaker does keyset pagination need?
14. Why does checkpointing only `updatedAt` miss records sharing the same timestamp?
15. What does overlap window + dedup protect against, and what limits remain?
16. How do `snapshotId` and TTL relate to cursor checkpoints?
17. When a cursor expires, why can't you simply mark `DONE`?
18. What components should a `queryFingerprint` include?
19. If a page has 500 records and the DB commits only 499, may the checkpoint advance?
20. When should a bad item be quarantined rather than rolling back the page?
21. Why can an `ON CONFLICT DO UPDATE` without a version check overwrite newer data?
22. How must a checkpoint CAS affecting 0 rows be handled?
23. What separate protections do leases and fencing tokens provide?
24. When worker A's lease expires and it resumes after B claims the job, what does the fence block?
25. Does `FOR UPDATE SKIP LOCKED` suit queue claims or analytical queries? Why?
26. Why doesn't `@Transactional` cover an external POST?
27. Does an outbox achieve external exactly-once without idempotency?
28. Should an idempotency key be generated per HTTP attempt or per logical item?
29. What ledger/derivation does an aggregate `totalAmount += x` need to remain replay-safe?
30. How is a global watermark computed when partitions progress at different speeds?
31. What is Spring Batch `ItemStream.update` used for, and does it understand cursors automatically?
32. Why can faulty `JobParameters` create a new `JobInstance` instead of restarting?
33. In WebClient, why is concurrent `flatMap` dangerous for checkpointing?
34. When calling `JdbcTemplate` inside a `Mono`, why is `boundedElastic` or a different architecture needed?
35. In how many formats can `Retry-After` be represented?
36. When an HTTP read times out mid-body, may the checkpoint advance?
37. If a stage file published yet the DB cursor has not advanced, what should recovery do?
38. What security checks does a full next URL inside a Link header require?
39. Propose a crash test after DB COMMIT yet before ACK, stating the expected cursor.
40. Propose a test running two workers on the same job using fences 41 and 42.
41. Design a workflow with a 30-minute snapshot cursor TTL for a 4-hour job; what API support is needed?
42. Design a 10M-row backfill across 3 regions with per-partition checkpoints and finalization.
43. Distinguish "processed 1,000 items" from "1,000 unique durable items" in metrics.
44. Write transaction pseudocode combining upserts, quarantine, and CAS checkpointing in one DB.
45. Write a runbook for `HTTP 410 cursor expired` after committing 4,807 pages.
46. When should you pick Spring Batch over a custom checkpoint table?
47. Why doesn't a cursor with a `snapshotId` automatically make external sink transactions atomic?
48. Explain the limits of "exactly-once" given network timeouts and non-idempotent external APIs.
49. Propose a solution when a source offers only live offset pagination yet business requires zero missed records.
50. Build a test plan verifying a job ends with 5 unique IDs even when P1/P2 replay on crashes.

## 40. Official References

- **Spring Batch — Domain Language:** `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`. https://docs.spring.io/spring-batch/reference/domain.html
- **Spring Batch — ItemStream:** `open/update/close`, updating `ExecutionContext` at commit points. https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html
- **Spring Batch — Configuring a Job:** restartability, `JobParameters`, and `JobInstance` semantics. https://docs.spring.io/spring-batch/reference/job/configuring-job.html
- **Spring Framework — Rest Clients:** RestClient `retrieve`, error handling, request factories, HTTP interfaces. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient, Exchange:** `exchangeToMono`/`exchangeToFlux` and response body lifecycles. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — Transaction Management:** `@Transactional` and transaction manager boundaries. https://docs.spring.io/spring-framework/reference/data-access/transaction.html
- **Spring Framework — Proxying Mechanisms:** `final` classes/methods and proxy self-invocation limitations. https://docs.spring.io/spring-framework/reference/core/aop/proxying.html
- **Java SE 17 — HttpClient:** Java HTTP requests/responses, synchronous/asynchronous send. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — HttpRequest.Builder:** per-request timeouts, URIs, headers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Project Reactor — Flux API:** `concatMap`, `flatMap`, `expand`, and ordering/concurrency semantics. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html
- **Project Reactor — Mono API:** deferred publishers, cancellation/completion, and reactive orchestration. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **PostgreSQL — INSERT / ON CONFLICT:** idempotent UPSERT and conflict handling. https://www.postgresql.org/docs/current/sql-insert.html
- **PostgreSQL — UPDATE / RETURNING:** conditional checkpoint CAS. https://www.postgresql.org/docs/current/sql-update.html
- **PostgreSQL — SELECT locking:** `FOR UPDATE` and `SKIP LOCKED` queue-like use cases. https://www.postgresql.org/docs/current/sql-select.html
- **PostgreSQL — Explicit Locking:** row locks and transaction lifetimes. https://www.postgresql.org/docs/current/explicit-locking.html
- **PostgreSQL — Transaction Isolation:** isolation levels and retry/serialization semantics. https://www.postgresql.org/docs/current/transaction-iso.html
- **AWS S3 — ListObjectsV2:** `ContinuationToken`, `NextContinuationToken`, `IsTruncated`, directory bucket ordering differences. https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html
- **RFC 8288 — Web Linking:** `Link` relations, e.g., `rel=next`. https://www.rfc-editor.org/rfc/rfc8288
- **RFC 9110 — HTTP Semantics:** GET, HTTP status codes, `Retry-After`, conditional requests. https://www.rfc-editor.org/rfc/rfc9110
- **Resilience4j — Retry:** bounded retry policies and exception classification in HTTP clients. https://resilience4j.readme.io/docs/retry
- **OWASP — SSRF Prevention Cheat Sheet:** outbound URL validation when APIs return next links/redirects. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

**Remember:** A checkpoint must mean **"all data before this position is durable per contract,"** not "the last HTTP GET succeeded." With cursor paging, save the **opaque next token together with query fingerprint and snapshot**, advancing only after **page processing commits**. When data and checkpoints share a database, place **idempotent upserts + CAS/fenced checkpoint updates inside one short transaction**; for external sinks, use **idempotency/outboxes/reconciliation** because atomicity is not automatic. Design to **survive replays rather than skipping**, check for snapshot drift and token expiry, enforce leases/fencing, and inject crashes at every point. The goal is resuming after failures **without losing data or duplicating business effects**, not preventing every HTTP request from ever replaying.
