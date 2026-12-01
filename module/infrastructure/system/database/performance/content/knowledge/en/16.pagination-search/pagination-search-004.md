# Pagination Under Concurrent Data Mutations and Consistency Requirements

Pagination is often viewed simply as splitting query results into small batches so an API or UI loads only a few rows at a time. However, when multiple users concurrently insert, delete, or update data, the second page may no longer represent a clean continuation of the first page. Users may see duplicate records, miss records, or receive values from different points in time.

In database performance optimization, pagination must balance three goals: fast retrieval, stable traversal, and a consistency level aligned with business requirements. OFFSET/LIMIT is simple yet can become expensive at large offsets and is sensitive to row position shifts. Keyset pagination uses the last row's keys as the continuation point, which is typically more efficient on large datasets, though a cursor by itself does not create a consistent snapshot. If every page must reflect the same point in time, the pagination strategy must be paired with snapshots, data versioning, or a materialized result set.

## 1. The Challenge of Paginating Mutating Data

Suppose a UI displays the newest orders, 20 rows per page. A user opens the first page, and then a new order is created before they navigate to the second page. If the second page executes OFFSET 20 against the new database state, row positions have shifted. The last row of page one may reappear on page two, or a row originally on page two may be pushed to page three.

Common concurrent mutations:

- **INSERT:** new rows are added before or within the section being browsed.
- **DELETE:** deleted rows cause subsequent positions to shift upward.
- **UPDATE of sort keys:** a row moves from one position to another because `created_at`, `priority`, `status`, or another sort column changes.
- **UPDATE of filter predicates:** a row enters or leaves the result set because its status, tenant, access permission, or filtered attribute changes.
- **UPDATE of displayed values:** row position remains unchanged, yet values returned on a later page reflect a different point in time than the first page load.
- **Relationship changes:** related records are inserted or deleted, causing a join to alter the result row count.

No single pagination strategy satisfies every requirement. An activity feed may tolerate new data appearing on refresh; a financial report or audit trail may require a fixed dataset at a specific point in time.

## 2. Why Can OFFSET/LIMIT Duplicate or Skip Rows?

OFFSET skips a leading number of rows according to the sort order and returns the next slice. For example:

~~~sql
SELECT id, created_at, total_amount
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;
~~~

Next page:

~~~sql
SELECT id, created_at, total_amount
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;
~~~

These two statements usually execute across two separate HTTP requests—meaning two separate statements that may read two different data snapshots.

### 2.1. INSERT Before the Offset Position

Suppose the initial order is:

| Position | Record |
|---:|---|
| 1 | A |
| 2 | B |
| 3 | C |
| 4 | D |
| 5 | E |
| 6 | F |

The first page retrieves A, B, C. Before page two is loaded, a new row X is inserted at the top of the list:

| New Position | Record |
|---:|---|
| 1 | X |
| 2 | A |
| 3 | B |
| 4 | C |
| 5 | D |
| 6 | E |
| 7 | F |

If page two uses OFFSET 3, the result is C, D, E. C already appeared on the first page and is therefore duplicated.

### 2.2. DELETE Before the Offset Position

If A is deleted after the first page loads, the list becomes B, C, D, E, F. Page two using OFFSET 3 starts at E, causing D to be skipped because positions shifted upward.

### 2.3. UPDATE of Sort Keys

If a row's `created_at` or `priority` is updated, it can move across a page boundary. A previously viewed row may appear again; an unseen row may move ahead of the offset and be skipped.

### 2.4. OFFSET Without Deterministic Ordering

Never use LIMIT/OFFSET without ORDER BY. The database does not guarantee a stable row order when no ordering is specified. Even with ORDER BY on a non-unique column, rows sharing the same sort value can change relative order between executions.

Always establish deterministic ordering by adding a unique key as a tie-breaker:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

This ordering makes row positions unambiguous within a single snapshot. It does not prevent rows from shifting when data mutates between two snapshots.

## 3. Holding One Snapshot Across Multiple Pages

If the requirement is for every page to reflect the same data state, the most semantically direct approach is reading all pages from the same consistent snapshot.

For example, a user opens a report at 10:00. Page 1, Page 2, and Page 3 must all reflect the data visible at 10:00, even as other transactions continue inserting or updating orders afterward.

### 3.1. Snapshot Isolation and Long-Lived Transactions

Many database engines support MVCC or row versioning. A transaction at an appropriate isolation level can observe a consistent snapshot throughout the transaction's lifetime.

Advantages:

- Rows committed after the snapshot timestamp do not appear in pages read by that transaction.
- Rows deleted or updated after the snapshot can still be read in their older versions if the engine retains the required versions.
- Pages are read from a single consistent view of the data, making reports consistent.

Limitations:

- The transaction must stay open across multiple user page requests.
- Database connections may be held for long durations, reducing capacity for other requests.
- Old row versions or undo information must be retained longer, increasing vacuum/undo pressure and storage usage.
- Transactions may time out, disconnect, or exceed snapshot retention limits.
- Stateless APIs and multi-instance services struggle to pin separate requests to the same transaction/connection.

Consequently, holding a transaction open while a user browses page by page with arbitrary think time is usually unsuitable for web UIs. It can fit bounded-duration background exports or reports with controlled lifecycles.

### 3.2. Distinguishing Statement-Level vs. Transaction-Level Consistency

Each database engine has its own isolation levels and snapshot rules. A new page request may receive a new snapshot even when applications use an isolation level with the same name.

| Database Engine | Common Mechanism | Snapshot Scope to Understand |
|---|---|---|
| PostgreSQL | REPEATABLE READ uses a transaction-wide stable snapshot | SELECTs inside the same transaction see the same snapshot; READ COMMITTED typically takes a fresh snapshot per statement |
| SQL Server | SNAPSHOT isolation; READ COMMITTED SNAPSHOT (RCSI) | SNAPSHOT maintains a transaction-level view; RCSI provides statement-level row versioning |
| MySQL InnoDB | Consistent read with REPEATABLE READ or READ COMMITTED | REPEATABLE READ typically reuses the consistent read snapshot within a transaction; READ COMMITTED creates a new snapshot for each consistent read |
| Oracle Database | Statement-level read consistency by SCN; Flashback Query | Each statement normally has its own read-consistent view; AS OF SCN/TIMESTAMP can pin a read point if undo remains available |

Do not infer behavior solely from an isolation level's name. Check documentation for your exact engine version, statement type (consistent read vs. locking read), autocommit behavior, and system configuration.

## 4. PostgreSQL: REPEATABLE READ and Snapshots

In PostgreSQL, READ COMMITTED typically establishes a snapshot at the start of each statement. If page 1 and page 2 are two separate SELECT statements, each can see data newly committed before its respective statement start time.

REPEATABLE READ preserves the transaction's snapshot once established. Illustration:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;

-- Subsequent pages are read within the same transaction.
SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;

COMMIT;
~~~

All SELECTs in this transaction read from the same consistent snapshot. Another transaction committing new orders after the snapshot is established does not alter the dataset visible to the current transaction.

For web APIs, avoid keeping transactions and connections open between user clicks by default. For bounded-duration exports, you can open a transaction in a worker, read batches sequentially, and close the transaction upon completion.

PostgreSQL offers exported snapshots, yet sharing a snapshot across transactions requires precise coordination, and the exporting transaction must remain alive throughout the import window. This is a specialized technique and should not be used like a simple cursor token in a public API.

## 5. SQL Server: SNAPSHOT and READ_COMMITTED_SNAPSHOT

SQL Server supports row versioning for consistent reads. Distinguish between:

- **Standard READ COMMITTED:** locking behavior depends on configuration; statements can be affected by concurrent transactions.
- **READ_COMMITTED_SNAPSHOT (RCSI):** each statement reads a consistent snapshot as of the moment the statement starts.
- **SNAPSHOT isolation:** statements within the same transaction see a transaction-level snapshot.

If each page is a separate statement running under RCSI, the second page can see data committed after the first page. RCSI prevents statements from reading uncommitted data and reduces certain blocking, but it does not automatically preserve the same snapshot across multiple requests.

When ALLOW_SNAPSHOT_ISOLATION is enabled on the database, a transaction can use:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT id, created_at
FROM dbo.Orders
ORDER BY created_at DESC, id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;

SELECT id, created_at
FROM dbo.Orders
ORDER BY created_at DESC, id DESC
OFFSET 20 ROWS FETCH NEXT 20 ROWS ONLY;

COMMIT;
~~~

Both SELECTs in the same transaction read against the transaction snapshot. Verify database settings, tempdb version store or persistent version store depending on version/configuration, transaction duration, and operational limits.

## 6. MySQL InnoDB: Consistent Read Within a Transaction

InnoDB uses MVCC for consistent nonlocking reads. Under REPEATABLE READ, consistent reads within the same transaction typically reuse the same read view once established. Under READ COMMITTED, each consistent read receives a fresh read view.

Example:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION WITH CONSISTENT SNAPSHOT;

SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;

SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;

COMMIT;
~~~

WITH CONSISTENT SNAPSHOT establishes the read view at transaction start under supported InnoDB and REPEATABLE READ conditions. Locking reads such as SELECT ... FOR UPDATE follow different rules from consistent nonlocking reads; do not mix them without clearly understanding snapshots and locking.

Long-running read transactions can prevent needed undo history from being purged, increasing storage pressure and slowing maintenance operations. Bound export durations, batch counts, and error handling so transactions always close promptly.

## 7. Oracle Database: SCN and Flashback Query

Oracle provides read consistency by System Change Number (SCN). A normal statement reads data consistent as of that statement's SCN. If each page is a separate statement, different pages can observe different SCNs.

To pin a data point across multiple queries, you can use Flashback Query with the same SCN:

~~~sql
SELECT id, created_at
FROM orders AS OF SCN :snapshot_scn
ORDER BY created_at DESC, id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
~~~

The next page uses the same SCN:

~~~sql
SELECT id, created_at
FROM orders AS OF SCN :snapshot_scn
ORDER BY created_at DESC, id DESC
OFFSET 20 ROWS FETCH NEXT 20 ROWS ONLY;
~~~

The SCN must be captured and stored safely at the start of the pagination session. Flashback depends on retained undo data, privileges, and object constraints. If the snapshot becomes too old relative to undo retention, queries can fail. Do not treat an SCN as a permanent copy of the data.

## 8. Keyset Pagination: Continuing from the Last Key Instead of Offset

Keyset pagination (also called the seek method or cursor-based pagination) uses the sort values of the current page's last row to find subsequent rows. It avoids skipping a large number of leading rows in the result set.

Suppose the ordering is `created_at` descending, followed by `id` descending:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

This tuple comparison syntax is supported by PostgreSQL and certain other database engines. For SQL Server or broader portability, express the lexicographical order explicitly:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE created_at < @last_created_at
   OR (
       created_at = @last_created_at
       AND id < @last_id
   )
ORDER BY created_at DESC, id DESC
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
~~~

For the initial load, there is no cursor predicate; the query fetches the first 20 rows in deterministic order. Subsequent pages pass the `created_at` and `id` of the last received row.

### 8.1. Why Must There Be a Unique Tie-Breaker Key?

If you sort only by `created_at`, multiple rows can share the same timestamp. A cursor storing only `created_at` cannot pinpoint the continuation boundary; rows with equal timestamps may be duplicated or skipped.

Adding a unique `id` creates a total order:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

The cursor must store both values. The continuation predicate must match the exact ordering:

~~~sql
WHERE created_at < :last_created_at
   OR (
       created_at = :last_created_at
       AND id < :last_id
   )
~~~

If the order is ascending, the comparison operators flip accordingly. With multiple sort columns, expand the lexicographical predicate across each equality prefix.

### 8.2. Indexes Supporting Keyset

For a query filtering by tenant and status and then sorting by `created_at, id`, a candidate index might be:

~~~sql
CREATE INDEX ix_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

Actual column order depends on equality/range predicates, data distribution, returned columns, and the database engine. If there are multiple statuses or queries do not always filter by status, evaluate alternative index designs.

Keyset pagination usually maintains more stable complexity when paging deep into a dataset because the engine seeks from the cursor key instead of skipping a large offset. Still, efficiency depends on indexes, predicates, selectivity, and page size.

## 9. Keyset Is More Stable, Yet Does Not Automatically Create a Snapshot

Keyset prevents positional drift caused by INSERT/DELETE operations ahead of an offset, but it does not guarantee all pages belong to the same point in time.

Suppose you are browsing newest orders by `created_at DESC, id DESC`:

- New rows with keys greater than the cursor typically sit before the browsed position and do not appear on subsequent pages. This prevents new rows from shifting offsets, though users will not see new rows unless they reload from the beginning.
- Rows inserted with a `created_at` older than the cursor can appear on a later page, even though they did not exist when the first page loaded.
- Unread rows deleted before their page is reached will not appear.
- Deleting an already-read row does not shift offsets, though reloading or opening its detail view will no longer find it.
- An unread row whose `created_at` is updated to a value ahead of the cursor can be skipped.
- An already-read row whose `created_at` is updated to a value behind the cursor can reappear on a subsequent page.
- Non-sort columns can change, and subsequent pages will return the updated values unless a snapshot is used.

Thus, keyset provides key-anchored traversal with clear boundaries, yet the consistency level still depends on whether sort keys are immutable and whether pages read from the same snapshot.

### 9.1. Choosing Low-Mutation Sort Keys

Prefer keys that are:

- Non-NULL or governed by well-defined NULL rules.
- Ordered consistently.
- Backed by a unique tie-breaker.
- Rarely or never updated after record creation.
- Supported by an index matching the continuation predicate.

A server-assigned write-once `created_at` and a unique `id` are usually better choices than `priority` or `status` if those columns change frequently. However, if the application allows backdated imports or editing `created_at`, even timestamps are not strictly immutable.

### 9.2. Handling NULLs in Cursor Keys

Tuple comparisons with NULL can yield UNKNOWN. If a sort column allows NULL, define `NULLS FIRST/LAST` and construct the continuation predicate accordingly. Simpler alternatives are choosing NOT NULL cursor columns or adding a deterministic NULL-classification expression to the ordering and including all those components in the cursor.

Never replace NULL with an arbitrary sentinel value if that value can occur naturally or alter business ordering. Use explicit expressions and NULL ordering, and check the execution plan and expression index support where applicable.

## 10. High-Water Mark: Pinning the Upper Bound of the Dataset

A common requirement is letting users browse all records that existed at start time without seeing records created afterward. You can capture a high-water mark on the initial load—such as the maximum value of a monotonically increasing key—and use it as an upper bound on every page.

Example:

~~~sql
SELECT MAX(id) AS initial_max_id
FROM orders;
~~~

Store `initial_max_id` in the cursor. Each subsequent page bounds the query:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE id <= :initial_max_id
  AND id < :last_id
ORDER BY id DESC
LIMIT 20;
~~~

A high-water mark can exclude records with IDs greater than the initial boundary, yet it only forms a reliable boundary when the key has suitable properties. It does not prevent updates, deletes, or inserts with keys smaller than the boundary.

### 10.1. Limitations of a High-Water Mark

- Sequences/auto-increment values are typically allocated before transaction commit; a transaction assigned an ID below the boundary that commits late can appear after pagination has begun.
- Historical records can be imported with IDs lower than the boundary.
- UPDATEs can modify the contents or filter eligibility of existing rows.
- DELETEs still remove rows from unread pages.
- If the ordering is `created_at` while the high-water mark is only `id`, the two keys may not represent the same ordering boundary.

A high-water mark suits append-only workloads with well-understood key allocation and commit behavior. It is a candidate-bounding technique, not a replacement for snapshot isolation.

### 10.2. Combining a High-Water Mark with Keyset

If a table is append-only and `id` increases according to business rules, you can combine the upper boundary with a lower keyset cursor:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE id <= :initial_max_id
  AND id < :last_id
ORDER BY id DESC
LIMIT 20;
~~~

The `initial_max_id` condition pins the upper bound; `last_id` sets the continuation point. If sorting by another key, design both conditions around the same ordering and account for late commits, updates, and deletes.

## 11. Cursor Tokens for Stateless APIs

A cursor-based API typically returns data alongside `next_cursor`. The cursor should be an opaque token that the client sends back verbatim without needing to interpret its internal structure.

It can contain:

- Values of all sort columns from the page's last row.
- Traversal direction and sort definition version.
- Filter predicates affecting the result set.
- Tenant or data scope, if aligned with the authorization model.
- High-water mark or snapshot identifier/SCN if supported.
- Creation timestamp and cursor expiration time.

Example internal payload before encoding:

~~~json
{
  "version": 1,
  "sort": "created_at_desc_id_desc",
  "last_created_at": "2026-11-19T08:30:00Z",
  "last_id": 918273,
  "filter_hash": "a1b2c3",
  "snapshot_scn": null,
  "expires_at": "2026-11-19T09:00:00Z"
}
~~~

This only illustrates the structure. A production API can sign or encrypt the token to prevent clients from altering cursor values, changing filters, or accessing another data scope. A cursor does not replace access control checks; the server must still enforce tenant isolation and authorization from the authenticated identity.

### 11.1. Binding Cursors to Filters and Ordering

Do not reuse an old cursor after the client changes filters, sort direction, or page size in ways that alter query semantics. The server can store a hash of normalized filters and reject mismatched cursors.

If the sort order changes from `created_at DESC` to `total_amount DESC`, old cursor values no longer identify the same position. Include a `version` field in the token so old cursors can be rejected or expired when pagination logic changes.

### 11.2. A Cursor Is Not Proof of Authorization

Even when a token is signed, the server must still verify the user is authorized to read the records and current tenant. Avoid placing secrets or unnecessary personal data in tokens that a client can decode. If the token carries a snapshot identifier, enforce an expiration window and verify the snapshot is still valid.

### 11.3. Previous Page

To fetch the previous page, invert the comparison operator and query sort order, fetch N rows nearest to the cursor in the reverse direction, and reverse the display order in the application layer. Test edge cases with duplicate sort values and unique tie-breakers.

For example, if the display order is DESC, to fetch rows immediately before the cursor you can query with a greater-than-cursor condition and `ORDER BY ASC` on the same key tuple with `LIMIT N`, then reverse the result array to display DESC. Exact details depend on whether the cursor marks the first or last row of the current page.

## 12. Choosing a Consistency Level Based on Business Requirements

Not every list needs a frozen snapshot. Choose a strategy based on the consequences of data mutating mid-traversal:

| Need | Candidate Strategy | Characteristics |
|---|---|---|
| Live feed where new items may appear on refresh | Keyset with stable keys | Efficient for forward browsing; normally not a fixed snapshot |
| Large list prioritizing speed and avoiding deep offset | Keyset pagination | Avoids skipping many rows; requires cursor and tie-breaker |
| Report needing identical data state across pages | Snapshot/AS OF SCN or materialized snapshot | All pages see the same data point; requires snapshot lifecycle management |
| Long bounded-duration export | Transaction snapshot in a worker or materialized result | Easier to control than transactions tied to user interaction |
| Append-only traversal from a starting point | Keyset + high-water mark | Blocks some new inserts; does not guard against all updates/deletes/late commits |
| Worker queue claiming tasks without duplicates | Dedicated claim/lease/locking protocol | Requires transaction and lock design; distinct from UI pagination |

### 12.1. Standard Lists

For product catalogs, tickets, or orders, it is usually acceptable for contents to change between loads. Keyset with deterministic ordering prevents duplicates/omissions caused by offset drift. Users can refresh the list to see newly arrived records.

### 12.2. Reports and Audits

For reports requiring numerical reconciliation, establish a clear data boundary. You can use a snapshot transaction inside an export job, Flashback/AS OF where supported, or a time-bounded temporary result table. Record the snapshot identifier alongside query metadata so reports remain reproducible.

### 12.3. Processing Queues

If the goal is having multiple workers pick up distinct jobs, standard pagination is insufficient. You need a claim/lease mechanism or locking such as `SELECT ... FOR UPDATE SKIP LOCKED` when supported by the database engine, combined with short transactions and atomic status updates. A queue's goal is safe work distribution, not presenting an immutable list view.

## 13. Performance Trade-Offs of OFFSET, Keyset, and Snapshots

| Method | Cost at Depth | Stability Under Pre-Position INSERT/DELETE | Cross-Request Consistency | Complexity |
|---|---|---|---|---|
| OFFSET/LIMIT | Can grow with skipped row count | Low if each request gets a new snapshot | Not guaranteed | Low |
| Keyset/cursor | Usually more stable with a matching index | Better because it does not rely on offset position | Does not guarantee the same snapshot | Medium |
| OFFSET inside a snapshot transaction | Offset remains costly when deep | Stable within the snapshot | Yes, within the same transaction | High operational cost if long-lived |
| Keyset inside a snapshot transaction | Avoids deep offset and keeps one snapshot | Stable within the snapshot | Yes, within the same transaction | High operational cost if long-lived |
| Keyset + high-water mark | Typically efficient with monotonic keys and matching index | Blocks some new inserts | Partial bound only; not a snapshot | Medium |
| Materialized result/ID set | Fast page reads after materialization | Stable over the materialized set | Yes if row payloads are also frozen | High storage and lifecycle overhead |

OFFSET still has valid uses: initial pages, small datasets, UIs needing arbitrary page jumps, or bounded queries. Keyset generally fits "Load more / Next" flows on large sets. Snapshots/materialization serve stricter consistency requirements where operational overhead is acceptable.

## 14. Total Counts and Page Counts

A separate `COUNT(*)` executed in a subsequent request may read a different snapshot from the list query. When data changes, the total count may not match the number of rows the user actually traverses.

Options:

- Do not display an exact total; return only `has_next` or `next_cursor`.
- Display an estimated or cached total while clearly indicating its freshness.
- Compute the count in the same snapshot as the page if business rules require consistency.
- Materialize the ID/result set and count over that exact set.

Running `COUNT` on large sets can be costly, especially with complex filters or joins. Avoid running `COUNT(*)` just to display "page 1 of 8,245" if users do not need it and the system has to recompute it on every request.

## 15. Process for Designing and Verifying Pagination

1. **Define consistency level:** can users tolerate new data appearing between pages? Must old values be frozen, or do you only need to prevent offset-induced duplicates/skips?
2. **Choose deterministic ordering:** apply `ORDER BY` on appropriate columns and add a unique tie-breaker.
3. **Evaluate immutability:** check whether sort or filter columns can change during traversal.
4. **Select the method:** OFFSET for small sets/page jumps; keyset for sequential continuation; snapshots or materialization for consistent reports.
5. **Design indexes:** create indexes aligned with filters, ordering, and cursor predicates; measure size and write overhead.
6. **Design the cursor:** store all sort keys, filter identity, direction, version, and snapshot/high-water mark if used.
7. **Define lifecycle rules:** cursor TTL, snapshot TTL, retry handling, expired cursors, and deleted records.
8. **Test concurrent mutations:** simulate inserts, deletes, sort-key updates, status transitions, and late commits between page fetches.
9. **Reconcile results:** check for duplicate records, missing records, mutated values, and total counts.
10. **Measure performance:** compare p50/p95, logical/physical reads, CPU, rows read, temp I/O, and throughput on both first and deep pages.
11. **Load-test concurrency:** run multiple clients paginating and mutating data simultaneously; monitor connection pools, version stores/undo, and lock waits.
12. **Monitor post-deployment:** watch expired cursor rates, snapshot errors, long-running transactions, deep-page latency, and resource usage.

## 16. Consistency Testing Scenarios

A test suite should simulate mutations occurring directly between two requests:

| Step | Read Client | Concurrent Write Client | What to Observe |
|---|---|---|---|
| 1 | Fetch first page | No changes | Record the last key and page-one ID set |
| 2 | Before fetching page two | INSERT row with newest sort key | OFFSET may duplicate rows; keyset typically avoids position shift |
| 3 | Fetch page two | DELETE row before the boundary | OFFSET may skip a row; keyset continues by key |
| 4 | Fetch page three | UPDATE sort key of an unread row | Row may cross the cursor, causing omission or late appearance |
| 5 | Fetch next page | UPDATE display column of an already-read row | New value may appear unless a snapshot is used |
| 6 | Fetch next page | INSERT backdated record or late-committing transaction | High-water mark may fail to exclude the record |
| 7 | Re-read same page inside snapshot | Perform the same writes in the write client | Results must hold the snapshot view if properly configured |

For keyset, verify every row appears at most once during traversal when sort keys are immutable and no rows are deleted. If sort keys can change, document this as a model limitation and consider snapshots or immutable sort keys.

For snapshots, verify pages observe the same dataset and values at the snapshot point. Also measure transaction duration and retained version/undo volume to confirm consistency requirements do not exceed system capacity.

## 17. Common Mistakes

- **Using ORDER BY on a non-unique column:** order among rows with equal keys is indeterminate.
- **Assuming ORDER BY solves concurrent mutations:** ORDER BY only defines order within a single snapshot.
- **Assuming keyset creates a snapshot:** a cursor only marks position; underlying data can still change.
- **Using mutable sort keys:** rows can move across the cursor boundary.
- **Treating a high-water mark as a snapshot:** monotonically increasing IDs do not prevent updates, deletes, backdated ID imports, or late-committing transactions.
- **Keeping web transactions open too long:** holds connections and version/undo data, hurting vacuum or purge.
- **Confusing RCSI with SNAPSHOT transactions in SQL Server:** RCSI normally scopes snapshots per statement, not across a sequence of requests.
- **Failing to distinguish READ COMMITTED and REPEATABLE READ:** snapshot scope differs across engines.
- **Ignoring Oracle undo retention:** AS OF SCN can fail if required undo data has aged out.
- **Building cursors with only one sort column:** omits the tie-breaker and risks duplicates/skips on equal values.
- **Applying separate LIMITs per branch without proper merging:** can distort the global top N.
- **Running COUNT in a different snapshot:** total counts and list pages fall out of sync.
- **Not binding cursors to filters:** clients can replay an old cursor against a different query.
- **Treating cursors as access control:** the server must still authenticate and authorize on every request.

## 18. Checklist for Choosing a Pagination Strategy

- [ ] Defined the required business consistency level across pages.
- [ ] Established deterministic ORDER BY with a unique tie-breaker.
- [ ] Assessed whether sort or filter columns can mutate mid-traversal.
- [ ] Selected OFFSET, keyset, snapshot, or materialized results to match requirements.
- [ ] If using keyset, stored all ordering components in the cursor.
- [ ] Handled NULLs, timestamp precision, time zones, and sort directions.
- [ ] Designed indexes supporting filters and cursor predicates.
- [ ] Verified statement-level vs. transaction-level snapshot behavior on the target DBMS.
- [ ] Bounded transaction durations and monitored version store/undo usage.
- [ ] If using a high-water mark, checked for late commits and pre-commit key allocation.
- [ ] Bound cursors to filters, sort version, tenant, and expiration.
- [ ] Tested INSERT, DELETE, UPDATE, and filter changes between pages.
- [ ] Verified zero duplicates/omissions within the promised consistency guarantees.
- [ ] Measured first-page/deep-page latency, reads, CPU, throughput, and snapshot overhead.
- [ ] Defined handling for total counts, expired cursors, and unavailable snapshots.

Consistent pagination begins by deciding whether users need to browse a live changing list or a point-in-time snapshot. OFFSET/LIMIT suits many simple scenarios yet is sensitive to position shifts and deep offsets. Keyset uses stable sort keys for efficient continuation, though it does not replace a snapshot. When business requirements demand that every page reflect the exact same data state, use a snapshot or materialization mechanism with a controlled lifecycle, and validate it with concurrent write tests and real performance metrics.
