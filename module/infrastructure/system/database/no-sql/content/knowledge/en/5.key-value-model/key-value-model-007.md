# Finding or Iterating Multiple Keys and Keyspace Scan Costs

## 1. When the Exact Key to Read Is Unknown

In the **key–value** data model, the most fundamental operation is retrieving a value when its identifier is already known:

```text
GET("user:42:profile") -> {"name":"An","city":"Hanoi"}
```

Because the application knows `user:42:profile`, the store can locate the target data item directly. Real-world requirements, however, are often more complex:

- List all keys starting with `user:`.
- Find every login session belonging to a user to revoke them.
- Fetch a customer's 20 most recent orders.
- Delete all keys belonging to a tenant.
- Count stored keys or find keys nearing expiration.
- Export the entire dataset for backup, reconciliation, or migration.

All of these require **finding or iterating over multiple keys**. They are no longer single-identifier point lookups, and their cost can differ drastically from `GET(key)`.

This lesson aims to clarify **when scanning becomes necessary**, what work a scan actually performs, which costs and risks must be accounted for, and how to design data so keyspace scans stay off hot request paths.

### 1.1. Four Access Types That Must Be Kept Distinct

| Access Type | Example | Characteristics |
|---|---|---|
| **Point lookup** | `GET("user:42")` | One exact key is known |
| **Batch lookup** | Fetch `user:42`, `user:43`, `user:44` | A known set of keys; requests can be batched if supported by the product |
| **Range/prefix lookup** | All keys matching `order:customer42:*` | Only a partial key or key interval is known; efficiency depends on index layout and storage order |
| **Full keyspace scan** | Traverse all keys to inspect each key/value | Must inspect the entire scanned scope; cost typically scales with total dataset size |

**A batch of 1,000 known keys is fundamentally different from scanning to discover 1,000 keys.** A batch still executes many lookups, yet it does not force the store to inspect the entire keyspace.

### 1.2. "Prefixed Key Names" Do Not Mean the Database Automatically Indexes by Prefix

Suppose an application names keys:

```text
order:tenant17:O-1001
order:tenant17:O-1002
order:tenant21:O-1003
cart:tenant17:U-42
```

Visually, keys matching `order:tenant17:*` form a group. However, a **naming convention** does not automatically create efficient group-querying capabilities. If a store hashes keys for distribution, keys sharing a prefix may live in completely different locations.

One product may offer pattern-filtered scanning, another only point lookups, and another true **range scans** enabled by sorted key storage. Always verify the exact API and storage/partitioning model before claiming "prefix queries are fast."

## 2. Where Do Scan Costs Come From?

### 2.1. Basic Cost Model

Suppose a store holds:

- \(N\): total number of keys within the scope that must be traversed.
- \(M\): number of keys matching the search predicate; typically \(M \leq N\).
- \(P\): maximum number of keys inspected or returned per call, depending on the API.
- \(V\): volume of value payloads that must be read after matching keys are found.

If the system must inspect every key to find matches, algorithmically the full-scope traversal work is:

\[
T_{\text{scan}} = O(N)
\]

If value payloads must also be read and filtered by content after locating keys, additional cost depends on read count, value sizes, and server-side filtering capabilities:

\[
\text{Work} \approx \text{keys examined} + \text{values read} + \text{network transfer}
\]

These expressions are a **mental model of work volume**, not exact formulas for latency or billing cost. For example, a scan in product A may walk metadata in RAM, whereas a scan in service B may read disk items and consume read capacity units.

Nor does `O(N)` imply a single request blocks the server for the entire scan. That depends on API pagination and how the scheduler executes work.

### 2.2. Few Results Does Not Mean Little Scanning

Suppose a store holds 10 million keys, and only 50 keys match `invoice:tenant17:*`.

Without a true prefix index, the system may still have to inspect most or all of the 10 million keys to locate those 50 matches.

| Scenario | Total Keys Examined | Matching Keys | Conclusion |
|---|---:|---:|---|
| Full scan where everything matches | 1,000,000 | 1,000,000 | High traversal cost and large returned payload |
| Full scan with very few matches | 1,000,000 | 20 | Small result payload, yet key-examination work can remain huge |
| Lookup of 20 known keys | 20 logical accesses | 20 | No need to scan 1,000,000 keys to discover identifiers |
| Query via predicate-aligned index | Depends on index structure | 20 | Narrows read scope at the cost of index maintenance |

Therefore, **a filter that shrinks returned results does not necessarily shrink read work**. This is where `MATCH`, `FILTER`, and `LIMIT` are easily confused with an index capable of narrowing the scanned data range.

### 2.3. Practical Cost Components

A single scan can generate multiple concurrent costs:

1. **CPU:** traversing key-management structures and evaluating patterns or filter expressions.
2. **Server memory and resources:** allocating results, managing cursors, holding metadata, and contending with live online requests.
3. **Disk or memory I/O:** reading pages, SSTables, items, or metadata depending on product architecture.
4. **Network:** transferring thousands of key names, followed by thousands of value-read requests.
5. **Round trips:** overly small pages cause excessive round trips; overly large pages spike per-call latency and response sizes.
6. **Service limits / monetary cost:** in services billed per operation or bytes read, scans consume read capacity and inflate bills.
7. **User-facing impact:** scans compete with normal requests, driving up p95/p99 latency and timeout rates.
8. **Business cost:** if data mutates mid-scan, results can miss records, duplicate entries, or fail to reflect a consistent point in time.

Evaluating a scan requires examining **total runtime, system load impact, and result-set correctness**.

## 3. Pagination and Cursors: Traversing Incrementally

### 3.1. Why Not Return All Keys in One Response?

Returning millions of keys in a single response forces client and server to buffer massive payloads, stretches latency, and invites timeouts. Most products expose **batch/page** traversal APIs using cursors or continuation tokens.

Conceptual pattern:

```text
cursor = START

repeat:
    page, nextCursor = SCAN(cursor, batchHint=200)
    PROCESS(page)
    cursor = nextCursor
until cursor == END
```

This is **pseudocode**. Depending on the product, a cursor may be an integer, an opaque string, a continuation token, or a "last evaluated key." Always pass tokens back verbatim per API contract; never increment numbers or guess the next page.

### 3.2. Small Pages Spread Load; They Do Not Make Scans Cheap

If a scan must examine \(N\) items and each call examines roughly \(P\) items, the number of calls is roughly \(N/P\). Actual counts depend on returned items, match ratios, data churn, partitioning, and batch hints.

For example, with 1,000,000 keys and batches averaging ~500 keys, full traversal takes thousands of calls. Increasing batch size cuts round trips at the expense of higher per-call latency, bandwidth, and load spikes.

Pagination **slices total work into smaller increments**, without eliminating the underlying work across the whole dataset.

### 3.3. Do Not Confuse "Empty Page" with "End of Scan"

An API applying filters can return **a page with zero matching keys** while the cursor still has unvisited data ahead.

Example:

```text
Page 1: keys = [],          nextCursor = "c2"
Page 2: keys = ["user:42"], nextCursor = "c3"
Page 3: keys = [],          nextCursor = END
```

A client stopping on page 1 because `keys` is empty will miss `user:42`. Termination must follow **the API's completion signal**, never the count of items returned in a page.

### 3.4. Cursors Do Not Automatically Guarantee Snapshot Consistency

If the keyspace mutates during traversal:

- Newly added keys may or may not appear.
- Deleted keys may vanish before later pages reach them.
- Some APIs may emit the same key multiple times.
- Key ordering is usually not guaranteed.
- Aggregate results may not match any single point-in-time state.

Exact guarantees depend on the database and scan mechanism. If you need an **exact export of keys at one point in time**, verify snapshot, backup, or transaction support—or use a documented alternative.

## 4. Concrete Example: Redis `KEYS` and `SCAN`

Redis provides two command families commonly mentioned for finding multiple keys. These reflect **Redis-specific syntax and semantics**, not a universal standard across NoSQL systems.

### 4.1. `KEYS pattern`: Matching in One Call

Example:

```redis
KEYS user:*
```

This command asks for all keys matching the pattern. `KEYS` scales linearly with the number of keys in the scanned database and can tie up the server during one call. On large datasets, that risks stalling concurrent requests.

**Never put `KEYS user:*` inside recurring business endpoints in large production environments.** Redis documentation notes `KEYS` is intended for controlled debugging or special diagnostics. Also remember pattern matching here is not equivalent to a prefix-query secondary index.

### 4.2. `SCAN`: Cursor-Based Incremental Traversal

A Redis scan can start with:

```redis
SCAN 0 MATCH user:* COUNT 100
```

Redis returns two items: a **new cursor** and the **list of keys found in that iteration**. The client keeps calling `SCAN <cursor> ...` with the returned cursor and stops **when the returned cursor is `0`**.

Logical illustration with hypothetical cursors and keys:

```text
> SCAN 0 MATCH user:* COUNT 100
cursor: "4128"
keys:   ["user:42", "user:81"]

> SCAN 4128 MATCH user:* COUNT 100
cursor: "680"
keys:   []

> SCAN 680 MATCH user:* COUNT 100
cursor: "0"
keys:   ["user:93"]
```

**Understand these three parameters/values accurately:**

- `cursor` tracks traversal state; it is not a monotonically increasing index offset.
- `MATCH user:*` filters key names by pattern; it **does not give Redis an automatic prefix index**.
- `COUNT 100` hints at the work/elements per iteration; it **does not guarantee** 100 matching keys per call.

Redis `SCAN` breaks traversal into smaller calls. Total work for a full scan remains proportional to the scanned keyspace, so a full `SCAN` over large datasets still carries meaningful cost.

### 4.3. Handle `SCAN` Results Carefully When Data Changes

Redis documentation highlights key properties of a full scan:

- An element present continuously from start to finish of a full iteration will be returned at least once.
- An element absent throughout the entire iteration will not be returned as a continuously present item.
- Elements added or deleted mid-scan **may or may not appear**.
- A key may be returned **multiple times**.
- A `SCAN` call can return an empty array before the cursor finishes.

Translated into client logic:

```python
# Python pseudocode: redis_scan returns (cursor, keys).
cursor = 0

while True:
    cursor, keys = redis_scan(
        cursor=cursor,
        match="user:*",
        count=200
    )

    for key in keys:
        process_idempotently(key)

    if cursor == 0:
        break
```

`process_idempotently` must tolerate reprocessing the same key safely. If idempotency is infeasible, maintain a processed-marker store, deduplicate by key, or use a snapshot/manifest design.

**Never exit early on an empty page. Never assume returned keys follow a stable order.**

### 4.4. `SCAN` Returns Keys; Reading Values Is a Separate Step

Suppose a job searches for users with `status = "INACTIVE"`, where status sits inside a JSON value:

```text
1) SCAN user:* keys
2) GET value for each key
3) Parse JSON
4) Filter value.status == "INACTIVE"
5) Output or process matches
```

Reading values can dominate total cost, especially with large values and high key counts. Batching/pipelining cuts round trips without eliminating the item reads themselves. Throttle read rates and connection counts to protect primary workloads.

If filtering by `status` happens frequently, consider a secondary lookup structure or an index/query engine instead of scanning every value.

### 4.5. `SCAN` Differs from `HSCAN`, `SSCAN`, and `ZSCAN`

In Redis, these commands iterate over **different element scopes**:

| Command | Scope |
|---|---|
| `SCAN` | Iterates key names in the database/connection keyspace |
| `HSCAN` | Iterates fields and values inside one hash |
| `SSCAN` | Iterates members inside one set |
| `ZSCAN` | Iterates members and scores inside one sorted set |

For example, `HSCAN users:42 0` does not scan server-wide keys; it walks entries inside the single hash key `users:42`. When designing algorithms, distinguish **scanning the keyspace** from **scanning elements inside one key's structure**.

In Redis Cluster deployments, scanning all cluster data must also account for key distribution across nodes/slots. Never assume one `SCAN` on an arbitrary connection covers every node's keys; consult guidelines for your cluster topology and client library.

## 5. Another Example: DynamoDB `Scan` and `Query`

Amazon DynamoDB clearly illustrates the difference between **scanning a dataset** and **querying by key conditions**. The syntax below illustrates DynamoDB specifically and does not apply directly to Redis.

### 5.1. `Scan`: Traversing a Table or Index

A `Scan` reads items in the target table or secondary index. On large datasets, one call returns a single page; clients must continue with pagination tokens per DynamoDB's contract to traverse the rest.

Conceptual JSON request example:

```json
{
  "TableName": "Orders",
  "Limit": 100,
  "FilterExpression": "#st = :paid",
  "ExpressionAttributeNames": {
    "#st": "status"
  },
  "ExpressionAttributeValues": {
    ":paid": { "S": "PAID" }
  }
}
```

Key behaviors to understand:

- `FilterExpression` drops non-matching items **after reading/evaluating them**; it does not skip reading unrelated items.
- `Limit` in `Scan` caps the number of items **evaluated** in that call prior to filtering; it does not guarantee returning 100 matching records.
- A single `Scan` call is bounded by the service's page data limit (DynamoDB documentation specifies up to 1 MB of data read per request before returning).
- When `LastEvaluatedKey` is present, pass it as `ExclusiveStartKey` on the next call; pagination ends only per response contract, not when "100 matches are collected" or "a page is empty."
- Read cost and read capacity consumption depend on data evaluated/read per DynamoDB rules, not solely on items surviving the filter.

A long `Scan` can consume read capacity meant for live application traffic. DynamoDB supports parallel scans when appropriate, yet splitting work across multiple workers can **increase peak total pressure** rather than making the scan inherently cheaper.

### 5.2. `Query`: Leveraging Key Design

Suppose a table is keyed for per-customer order access:

```text
Partition key: customerId
Sort key:      createdAt#orderId
```

To fetch orders for `customerId = "C-42"` over a time window, a `Query` with matching key conditions offers a far more focused access path than a full-table `Scan`. DynamoDB `Query` requires an equality predicate on the partition key and optionally conditions on the sort key; exact limits and behavior are governed by DynamoDB documentation.

Model-level takeaway:

> Whenever a query runs frequently, build **an access path aligned with the query's input keys**, rather than scanning all records and filtering afterward.

Do not assume every key–value store supports DynamoDB-style `Query`; that capability belongs to a specific product's key and index model.

### 5.3. `Scan` Does Not Automatically Produce a Table-Wide Snapshot

Paginating across multiple calls while data mutates can yield results that match no single instant in time. Even when strong/consistent reads are selected where supported in DynamoDB, a `Scan` does not provide snapshot isolation across the entire traversal.

When strict reconciliation is required, evaluate dedicated export, backup, snapshot, or consistency-aligned mechanisms. Turning on consistent reads does not turn a multi-page scan into a transaction.

## 6. Common Traps When Designing Multi-Key Jobs

### 6.1. Scanning to Find Objects by an Attribute Inside the Value

Example:

```text
Key:   session:<sessionId>
Value: {"userId":"U-42","ip":"...","createdAt":"..."}
```

Business requirement: "revoke **all sessions belonging to U-42**." Because keys contain only `sessionId`, the app cannot derive keys from user ID. Scanning every session and parsing values to match `userId` can be very expensive.

One option is maintaining an auxiliary structure:

```text
user-sessions:U-42 -> {sessionA, sessionB, sessionC}
```

Workflow on session creation:

1. Write `session:<sessionId>`.
2. Register `sessionId` in `user-sessions:<userId>`.
3. On revocation, read the set of session IDs and delete/invalidate each session.

This provides a direct user-ID access path, yet **introduces synchronization problems**: what if creating the session succeeds but updating the auxiliary set fails? What if a session expires via TTL while its ID lingers in the set? The two updates may need transactions, scripts, event logs, or cleanup routines depending on the product.

This illustrates **trading read-time scan cost for write-time index maintenance cost**.

### 6.2. Bulk Deleting by Pattern Without Controlling Side Effects

Suppose you want to purge all `cache:tenant17:*` keys when a tenant is deactivated. A "SCAN all and DELETE matching keys" job can run into:

- New keys created while the job runs.
- Keys already removed by TTL or other jobs.
- Keys emitted multiple times by scan.
- Keys overwritten with fresh data between scan and delete.
- Large bursts of deletions impacting load or correctness.
- Cluster/tenant configurations causing incomplete scan coverage.

A safer, more effective pattern for **reconstructible caches** is **namespace versioning**:

```text
cache:tenant17:v7:<resourceId>
cache:tenant17:v8:<resourceId>
```

Bumping from `v7` to `v8` immediately steers new reads to the active namespace while old keys drain via TTL or rate-limited cleanup. This is a specific design technique—never apply it blindly to authoritative data requiring immediate deletion or legal compliance. You must also ensure version updates propagate consistently to readers.

### 6.3. Using `LIMIT 20` and Assuming "Top 20 Best Results"

In an unordered scan, taking the first 20 keys is **not equivalent** to "the 20 newest orders" or "the 20 highest-value orders." Accurate top-N results require a defined sort order and an access path maintaining that order.

Without an index, finding exact top-N may require examining every candidate and sorting/selecting. Limiting the item count in a **scan page** does not make it an ordered query.

### 6.4. Forgetting Data Mutates Between Pages

Suppose new user sessions are created and old ones expire continuously. An "all active sessions report" taking several minutes to scan does not match any single point-in-time state.

Define upfront what semantics the report accepts:

- **Best effort:** tolerates churn, handles duplicates, may miss brand-new keys.
- **At-least-once processing:** every eligible key may be processed multiple times; handlers must be idempotent.
- **Point-in-time correctness:** requires a snapshot or timestamped event stream.
- **Exactly-once business effect:** requires transactional/idempotent design and state tracking; scanning alone never guarantees this.

"Cursor reached the end" means **one API traversal finished**, not necessarily that completeness and consistency requirements were met.

## 7. Alternatives to Continuous Scanning

### 7.1. Define Access Patterns When Designing Keys

Map out every access type upfront:

| Requirement | Known Identifier(s) | Access Path to Consider |
|---|---|---|
| Fetch user profile | `userId` | Point lookup `user:<id>` |
| List a user's sessions | `userId` | Per-user ID set / secondary index |
| Fetch newest orders | `customerId` and timestamp | Composite key / range index or ordered structure |
| Order statistics by status | `status`, timestamp | Index / materialized view or analytics store |
| Purge cache by tenant | `tenantId` | Namespace versioning, per-tenant index, intentional TTL |
| Export full store for backup | Whole table/store | Product-native backup / export / snapshot |

Guiding rule: **primary access paths should scale with the size of the returned result set, not the total key count of the system**, whenever the workload and product allow.

### 7.2. Maintaining Application-Layer Secondary Indexes

Suppose we need all orders for customer `C-42`:

```text
order:O-1001 -> {..., "customerId":"C-42"}
order:O-1002 -> {..., "customerId":"C-42"}

orders-by-customer:C-42 -> [O-1002, O-1001]
```

A secondary index lets you fetch IDs by customer and batch-read values. Still, plan for:

- Who updates the index when orders are created, edited, or deleted?
- Are index and primary record updates atomic?
- If the index references an expired or deleted key, how is it skipped/cleaned?
- If the index misses a new ID, how do you detect drift and rebuild?
- Could the ID list grow too large to fit comfortably inside one value?
- How are chronological sorting, pagination, list size caps, and concurrent updates handled?

**A secondary index is managed data**, not just "another key." When strict correctness is paramount, a database with managed indexes and transactions may fit better.

### 7.3. Partitioning Data by Time or Tenant

Instead of appending infinitely to one list, split into groups:

```text
orders:tenant17:2026-11 -> [orderId...]
orders:tenant17:2026-12 -> [orderId...]
```

If screens mainly view orders within a single month, the app already knows which bucket to read. This narrows retrieval for targeted queries, though cross-month queries or global sorting still require merging, deduplication, and bounds.

Never assume a key holding a daily/monthly list performs well automatically: evaluate value size, write frequency, hot spots, and structural scalability.

### 7.4. Using a Separate Query, Search, or Analytics System

If the application regularly filters across multiple independent attributes, such as:

```text
status = "PAID"
AND createdAt between A and B
AND customerCountry = "VN"
ORDER BY totalAmount DESC
```

then scanning keys and filtering values is usually a poor design. Consider an indexed document database, search engine, relational database, or analytics pipeline fed from the primary source.

Multi-store architectures carry real overhead: data synchronization, consistency lag, operations, monitoring, and failure recovery. Adopt them when query requirements and scale justify that cost.

### 7.5. Scans Still Have Legitimate Uses

Scanning makes sense when:

- Bootstrapping an index or migrating data.
- Running offline maintenance/cleanup under rate limits.
- Auditing data or debugging small keysets.
- Batch processing genuinely requires reading the entire dataset.
- Sampling data when no index exists yet.

The prerequisites are **quantifying cost, throttling load, scheduling carefully, and accepting scan semantics**. For exact backups, prefer dedicated snapshot/export mechanisms designed by the product.

## 8. Designing a Safer Scan Job

A production multi-key scan job should enforce rate limits and recover cleanly after failures.

### 8.1. Reference Processing Flow

```mermaid
flowchart TD
    A["Receive job and define scope"] --> B["Load checkpoint/cursor if valid"]
    B --> C["Read one small page"]
    C --> D["Bound in-flight concurrency"]
    D --> E["Process each key idempotently"]
    E --> F["Persist progress durably"]
    F --> G{"API signals completion?"}
    G -->|No| H["Check load budget and continue"]
    H --> C
    G -->|Yes| I["Reconcile results and finish job"]
```

Caution: not all cursors remain valid across long pauses. Some cursors/tokens bind to point-in-time state, connections, cluster topology, or short lifetimes. **Persist cursors for resume only if product documentation explicitly permits it.** Otherwise, design jobs to restart safely from the beginning using idempotency and independent progress markers.

### 8.2. Pseudocode with Paging and Load Budgets

```python
def run_keyspace_job(store, cursor):
    # Pseudocode; cursor and completion flags depend on the API.
    while True:
        page = store.scan_page(
            cursor=cursor,
            pattern="cache:tenant17:*",
            batch_hint=200
        )

        for key in page.keys:
            # Duplicate keys may appear across pages.
            # Business logic must define idempotent handling.
            process_idempotently(key)

        # Save cursor only if the API supports resuming safely.
        record_progress_if_supported(page.next_cursor)

        # Throttle items/sec and concurrency based on live load.
        enforce_load_budget()

        if page.completed:
            break

        cursor = page.next_cursor
```

This illustrates logical structure and omits full handling of timeouts, retries, ambiguous write outcomes, cluster sharding, permissions, and transactions. Those details depend on the product and job goals.

### 8.3. Metrics to Observe

To prevent overloading the system, monitor at least:

| Metric Group | Purpose |
|---|---|
| Keys examined / matched / processed | Separate total work performed from matched output |
| Page count, page size, API call count | Catch overly tiny pages or anomalous behavior |
| Scan and live-traffic p95/p99 latency | Verify scans do not slow down user requests |
| CPU, memory, I/O, and network | Spot actual bottlenecks on nodes/services |
| Read capacity / throughput / quota | Track service impact and cost |
| Timeout, retry, and throttling rates | Detect overload or poorly tuned batch sizes |
| Duplicate keys, vanished keys, parse errors | Understand data churn and job resilience |
| Processing rate, progress, resume count | Estimate remaining runtime and recovery health |

Always **prioritize live business query stability**. Throttling a scan job to run slower so primary traffic stays unaffected is a deliberate, worthwhile trade-off.

### 8.4. Scope and Access Control

Enumerating keys can leak structural details, identifiers, or data existence. Never let callers pass arbitrary `pattern = "*"` inputs to scan the entire store through a public endpoint.

In multi-tenant systems, ensure:

- Access is enforced at both API and storage layers.
- Tenant isolation never relies on "nobody will guess another tenant's key."
- Filters or access patterns never cause one tenant's request to scan all tenants' data.
- Logged key names and values follow sensitive-data redaction rules.
- Bulk-delete jobs enforce strict scoping plus confirmation/recovery safeguards per business requirements.

## 9. Design Case Study: Finding All User Sessions for Global Logout

Suppose an application has 10 million active sessions:

```text
session:8c01 -> {"userId":"U-42","device":"phone"}
session:3c90 -> {"userId":"U-42","device":"laptop"}
session:f218 -> {"userId":"U-19","device":"tablet"}
...
```

User `U-42` clicks "Log out of all devices."

### Option A — Scan All Sessions

1. Scan all `session:*` keys.
2. Read each key's value.
3. Select sessions where `userId = "U-42"`.
4. Delete/invalidate those sessions.

This keeps storage simple, yet work scales linearly with total active sessions while new sessions keep arriving and old ones expire mid-scan. It is rarely suitable for an interactive endpoint expecting fast responses.

### Option B — Per-User Session Index

Maintain an auxiliary key:

```text
sessions-by-user:U-42 -> {8c01, 3c90}
```

Update the secondary structure whenever sessions are created or deleted. On global logout, fetch the IDs and revoke each session. This eliminates full scans, at the cost of managing mapping consistency, TTLs, concurrency, and orphaned IDs.

### Option C — Session Version / Epoch

In some auth designs, tokens/sessions carry or reference a version number, while user security state stores:

```text
security-session-version:U-42 -> 7
```

"Log out of all devices" bumps the version to `8`; requests presenting older versions are rejected during verification. This avoids enumerating and deleting every individual session, though it **does not solve** every security requirement by itself: the system must verify versions reliably at the right points, handle long-lived tokens and permission caches, and account for revocation lag and store outages.

All three options address the same feature yet differ sharply in **read cost, write cost, complexity, and revocation guarantees**. That is why access patterns must be designed before locking down key schemes.

## 10. Practice Exercises

### Exercise 1 — Classify the Access Pattern

For each requirement below, classify it as point lookup, batch lookup, index/range lookup, or scan:

1. Fetch the shopping cart at `cart:42`.
2. Fetch carts for 100 users given 100 known `userId`s.
3. Find all carts containing SKU `BK-01` when SKU is stored only inside the JSON value.
4. List orders for customer `C-42` when a per-customer index exists.
5. Count every key currently stored in the data store.

**Hint:** (1) point; (2) batch; (3) requires scanning unless an index/other path exists; (4) index/range depending on data layout; (5) may require scanning or a dedicated stats API depending on the product and accuracy needs.

### Exercise 2 — Does an Empty Page End the Scan?

An API returns:

```text
cursor=0    -> keys=["a"], cursor=15
cursor=15   -> keys=[],    cursor=9
cursor=9    -> keys=["b"], cursor=0
```

After which page must the client stop?

**Answer:** Stop when the API signals completion on the third page, not on the empty second page. Termination follows the cursor or completion flag defined in the documentation.

### Exercise 3 — Analyzing Scan and Filter

A table contains 5 million items, of which only 500 have `status = "FAILED"`. The application plans to export those 500 items by scanning the whole table with a filter.

**Question:** Does the small returned count prove the read cost is low?

**Answer:** No. Unless the filter narrows reads via an index, huge numbers of items must still be evaluated; in DynamoDB `Scan`, `FilterExpression` runs after reading each page per service contract. If querying by `status` is frequent, design an appropriate key/index model.

### Exercise 4 — Designing an Alternative Access Path

A system stores:

```text
order:<orderId> -> {customerId, createdAt, status, total}
```

New requirement: "Display a customer's 20 most recent orders with pagination."

Propose:

1. Key and index/grouping structure per customer.
2. How to break ties when two orders share `createdAt`.
3. How to keep the index synchronized on order create, update, and delete.
4. How to handle pagination if a new order arrives while the user requests the next page.
5. How to verify the solution never scans all `order:*` keys.

**Hint:** You can order by `(createdAt, orderId)` as a tie-breaker and maintain a per-customer index if supported by the product, using a continuation token aligned with that ordering. Verify consistency and index capabilities in the target system's docs rather than assuming every key–value store supports range queries.

## 11. Technical Checklist Before Deploying a Scan

Before introducing any scan into production, specify:

- **Scope:** all keys, one table, one partition, one tenant, or a subset of keys?
- **API:** returns key names only or values too; filters before or after reads; uses an index?
- **Cost:** how many keys/items/bytes may be scanned; how many pages and read capacity units?
- **Ordering:** is order stable; is true range querying supported?
- **Consistency:** are snapshots available; how are mid-scan inserts/deletes handled?
- **Duplicates and failures:** is the job idempotent; are retries and resumes safe?
- **Production impact:** batch/concurrency caps, quotas, runtime budget, and monitoring metrics?
- **Alternatives:** could an index, grouped structure, event stream, or adjusted access pattern avoid the scan?

In the key–value model, **knowing the exact key** is the simplest access case. Once you need to **locate multiple keys**, you must reason carefully about data organization, traversal scope, pagination, ordering, and consistency. A `SCAN` API breaks the work into incremental calls, yet it does not turn an entire keyspace into a cheap query index. Designing data around real access patterns is how you proactively control cost and reliability as the system scales.
