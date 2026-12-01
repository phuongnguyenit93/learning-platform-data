# Counters, Sequences, and Write Hotspots

Counters and sequences appear across many business domains: inventory quantities, usage counts, invoice numbers, order codes, event sequence numbers, and record IDs. They often look like simple numbers, yet when many transactions update them concurrently, they can become write hotspots.

A centralized counter on a single row forces every transaction wishing to increment the value to coordinate through the same resource. That protects update ordering, but also forces writers to queue up. A dedicated sequence can issue numbers to many transactions without updating a shared business row. In return, sequences usually allow gaps and do not guarantee that issued numbers reflect commit order.

Proper design starts from the business question: do you need a unique value, an exact counter, an ascending order, or a gapless contiguous number? These requirements differ and lead to different concurrency mechanisms.

## 1. What Needs Do Counters and Sequences Solve?

A **counter** is a value incremented or decremented by business operations. Examples:

- Remaining items in stock.
- Download or view counts.
- Number of reserved seats.
- Requests consumed within a quota.
- Number of items in a group.

A counter is typically part of business state. If two transactions concurrently increment or decrement it, the result must reflect both changes.

A **sequence** is a mechanism for issuing distinct values in ascending order or according to DBMS allocation rules. It is commonly used to generate IDs, reference numbers, or technical sequence numbers.

For example, an orders table can use a sequence to generate `order_id`. Issuing an ID does not have to be part of order creation business logic; a sequence may keep an issued number even if the order-creating transaction later rolls back.

| Need | Meaning | Question to Clarify |
|---|---|---|
| Business counter | Value reflecting current state | Must every mutation be applied accurately? |
| Unique ID | Distinguishes a record | Must it be contiguous or just duplicate-free? |
| Ascending sequence | Issues numbers in an order | Must issuance order match commit order? |
| Contiguous invoice number | Business numbering rule | Are gaps strictly forbidden? |
| View counter | Tracks occurrence counts | Is immediate exactness needed or is delayed aggregation acceptable? |

Do not use a single mechanism for all requirements. For example, a sequence fits generating unique IDs very well, yet it does not automatically guarantee contiguous invoice numbers or accurate stock totals.

## 2. Why Does a Counter Row Become a Write Hotspot?

Suppose an application stores usage count in a single row:

~~~sql
CREATE TABLE usage_counters (
    counter_name VARCHAR(100) PRIMARY KEY,
    counter_value BIGINT NOT NULL
);

INSERT INTO usage_counters (counter_name, counter_value)
VALUES ('downloads', 0);
~~~

Each request increments the counter:

~~~sql
UPDATE usage_counters
SET counter_value = counter_value + 1
WHERE counter_name = 'downloads';
~~~

The UPDATE statement is atomic. The DBMS coordinates transactions writing to the same row so increments do not overwrite each other. However, every request targets the same row with primary key `downloads`.

If 5,000 requests concurrently increment this counter, they must acquire the right to update that row one after another. Other requests may wait on a write lock. The counter row becomes a hot contention point, even though each UPDATE only modifies one integer.

This is a trade-off between immediate accuracy and parallel write throughput:

- A single row provides an exact value at read time once related transactions complete.
- Every writer updating that row must coordinate.
- As write rate increases, lock wait time and latency can climb.
- Adding more CPUs or connections does not remove the serialization point on the same row.

### Illustrating Contending Writers

~~~text
Request A ----\
Request B -----\
Request C ------> [counter: downloads] ---> sequential updates
Request D -----/
Request E ----/

Many requests need to write to one row at the same time.
~~~

A write hotspot is not necessarily a deadlock. Usually one transaction holds the lock while others wait. A deadlock requires a wait cycle across multiple resources; a single hot row typically produces a lock queue or lock contention.

## 3. Atomic Counter Updates to Prevent Lost Updates

A common bug is reading the counter into the application, incrementing in memory, and writing the new value:

~~~sql
SELECT counter_value
FROM usage_counters
WHERE counter_name = 'downloads';

-- Application adds 1 and sends an absolute value.
UPDATE usage_counters
SET counter_value = 101
WHERE counter_name = 'downloads';
~~~

If two requests both read 100, both can write 101. One increment is lost.

Let the increment happen directly inside the UPDATE statement:

~~~sql
UPDATE usage_counters
SET counter_value = counter_value + 1
WHERE counter_name = 'downloads';
~~~

In PostgreSQL, you can retrieve the new value with RETURNING:

~~~sql
UPDATE usage_counters
SET counter_value = counter_value + 1
WHERE counter_name = 'downloads'
RETURNING counter_value;
~~~

The DBMS coordinates writers on the row and evaluates the expression from the current value per the engine's update semantics. The application does not need to send back an absolute value calculated from a stale read.

If the counter must stay within a limit, place the condition right inside the UPDATE:

~~~sql
UPDATE usage_counters
SET counter_value = counter_value + 1
WHERE counter_name = 'active_sessions'
  AND counter_value < 1000
RETURNING counter_value;
~~~

If one row is returned, the request claimed one unit of quota. If zero rows are returned, the counter does not exist or the limit has been reached. The application must distinguish these cases per the data model and run additional checks when needed.

You can add a CHECK constraint to guard the valid domain:

~~~sql
ALTER TABLE usage_counters
ADD CONSTRAINT usage_counter_nonnegative
CHECK (counter_value >= 0);
~~~

Conditional UPDATE protects the increment decision within the limit; the CHECK constraint prevents any write path from committing a negative value.

## 4. Business Counters Differ from ID Sequences

The two examples below look similar because both produce ascending numbers, yet their concurrency requirements differ.

### A Counter Must Reflect Every Change

Inventory quantity example:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity > 0
RETURNING quantity;
~~~

If two customers buy the last item simultaneously, the DBMS serializes the updates. Only one transaction can decrement `quantity` from 1 to 0; after waiting, the other transaction no longer satisfies `quantity > 0` and updates zero rows.

Here the counter *is* the business state. You cannot issue a number and skip updating actual stock.

### A Sequence Only Needs to Issue Unique Values

PostgreSQL example:

~~~sql
CREATE SEQUENCE order_id_seq
    START WITH 1000
    INCREMENT BY 1;

INSERT INTO orders (order_id, customer_id, status)
VALUES (nextval('order_id_seq'), 42, 'NEW');
~~~

A sequence issues values to each request without forcing all transactions to update the same counter row in the `orders` table. The DBMS has a dedicated allocation mechanism to support concurrent sessions.

ID 1000 can be issued to transaction A and ID 1001 to transaction B. If A rolls back, ID 1000 may remain unused. A sequence is not a count of committed rows.

### Do Not Use MAX(id) + 1 to Issue Numbers

The following pattern is unsafe under concurrent transactions:

~~~sql
SELECT MAX(order_id) + 1
FROM orders;
~~~

Two transactions can both read `MAX(order_id) = 999` and both compute 1000. If the column has a PRIMARY KEY/UNIQUE constraint, one transaction fails with a duplicate key error. Without a constraint, duplicate data can be stored.

Adding locks or higher isolation can complicate the query, whereas a sequence/identity column or a synchronized number allocator is usually the right choice. Do not use `MAX(id) + 1` as a concurrent ID generator.

## 5. Sequences Can Have Gaps

A standard sequence guarantees distinct values according to its rules, but it does not guarantee gapless numbering.

Common causes:

- A transaction draws a number and then rolls back.
- The application draws a number and does not use it.
- A transaction errors after calling the allocation function.
- The DBMS caches a batch of values and the process stops unexpectedly.
- Multiple sessions draw numbers in a different order than they commit.

Example:

~~~text
Transaction A: gets nextval -> 1000
Transaction B: gets nextval -> 1001
Transaction B: INSERT and COMMIT
Transaction A: ROLLBACK

Table has order_id = 1001.
Number 1000 was issued, yet no corresponding order row exists.
~~~

This is normal sequence behavior. Sequences optimize efficient, multi-session safe allocation—not maintaining an unbroken chain with zero missing numbers.

### Sequences Do Not Represent Commit Order

Suppose A draws 1000 and takes a long time processing. B draws 1001 and commits before A. Later A commits.

When reading the table, `order_id` 1001 may appear committed before `order_id` 1000. Therefore:

- A larger ID did not necessarily commit later.
- A smaller ID is not necessarily visible earlier.
- A sequence is not a timestamp.
- A sequence is not proof of business completion order.

If event ordering is needed, define the ordering scope and choose an appropriate recording mechanism, such as per-partition sequences, an append log, or timestamps with explicit contracts. Even a global sequence does not automatically establish global commit order.

## 6. Why Do Sequences Usually Scale Better Than a Counter Row?

A counter row in a business table requires transactions to update that row and hold a lock for the transaction's duration. A dedicated sequence allocates values via an internal mechanism optimized for concurrent generation, often caching values in memory to reduce synchronization work.

Comparison:

| Criterion | Single Counter Row | Sequence/Identity |
|---|---|---|
| Purpose | Business state or exact count | Issuing identifiers/sequence numbers |
| Concurrent writers | Contend on the same row | DBMS uses sequence allocation mechanism |
| Rollback | Counter UPDATE in transaction can roll back | Drawn values are typically not returned |
| Gaps | Can avoid gaps from rollback if counter updates in same transaction, though gaps can still arise from other business flows | Gaps are normal behavior |
| Commit order | Not guaranteed automatically | Not guaranteed automatically |
| Reading current value | Counter state value | Allocated sequence value depends on API/session |
| Best fit | Quotas, inventory, exact counts | Unique IDs, technical codes not requiring contiguity |

You cannot replace an inventory counter with a sequence. A sequence can number purchase requests, yet it cannot determine how much stock remains.

Conversely, never use a single counter row to generate technical IDs for millions of transactions per second when the DBMS offers a sequence or dedicated ID mechanism.

## 7. When Are Gapless Contiguous Numbers Required?

Some business domains require contiguous numbering within a scope, such as periodic document numbers or invoice numbers under internal regulations. Before designing, confirm whether the true requirement is:

- Unique numbers, gaps allowed.
- Ascending numbers, gaps allowed.
- Contiguous numbers within a tenant/year/document type.
- Contiguous numbers for issued documents, where cancelled documents still remain recorded for auditability.

If only unique IDs are needed, a sequence is the simple choice. If zero gaps among issued numbers is mandatory, you need a serialized allocation protocol tied to the business transaction.

### Counter Row Issuing Numbers Inside a Transaction

Example yearly counter table:

~~~sql
CREATE TABLE document_number_counters (
    document_year INT PRIMARY KEY,
    last_number BIGINT NOT NULL
);
~~~

Inside the same document-creation transaction:

~~~sql
BEGIN;

UPDATE document_number_counters
SET last_number = last_number + 1
WHERE document_year = 2026
RETURNING last_number;

-- Use the returned number to INSERT the document.
INSERT INTO documents (document_year, document_number, status)
VALUES (2026, :allocated_number, 'ISSUED');

COMMIT;
~~~

The UPDATE locks the counter row until the transaction finishes. Other transactions allocating numbers in the same year must wait. If the first transaction rolls back, the counter update rolls back too, allowing the uncommitted number to be reused.

For this to be correct, ensure:

- The counter row exists before allocating numbers.
- Every document-issuing path uses the same protocol.
- `UNIQUE(document_year, document_number)` protects uniqueness.
- A number is considered issued only when the document-creation transaction commits.
- Never delete issued documents; if cancelled, record a cancelled status to preserve the audit trail of allocated numbers.
- Never send a number to an external system before knowing the transaction committed, unless an idempotency/reconciliation mechanism exists.

In return, every number allocation within the same scope contends on one row. This is an intentional serialization point. Under high load, consider scoping by period or relaxing the gapless requirement.

### Contiguous Numbering Has a Concurrency Cost

To prevent gaps caused by rollbacks, a transaction must hold the allocation right until it knows whether the business record commits. That forces subsequent transactions to wait behind earlier ones.

If the allocating transaction stays open long, all requests in the same scope queue up. Never call external services or wait on users while holding the counter lock. Gapless numbering and high parallel issuance throughput are fundamentally competing goals.

## 8. Reducing Hotspots with Scoped Counters

If the business does not require a single global counter, split counters by tenant, event type, date, or partition.

Example:

~~~sql
CREATE TABLE tenant_counters (
    tenant_id BIGINT PRIMARY KEY,
    value BIGINT NOT NULL
);
~~~

Each tenant has its own counter row:

~~~sql
UPDATE tenant_counters
SET value = value + 1
WHERE tenant_id = :tenant_id
RETURNING value;
~~~

Requests from tenant A and tenant B update two different rows and do not contend on the same row lock. However, all requests for tenant A can still contend on tenant A's row.

This fits when sequence numbers are scoped per tenant or per business resource. It does not produce a global sequence. If two tenants both issue number 1, the composite code must include `tenant_id` to remain unique:

~~~sql
UNIQUE (tenant_id, value)
~~~

### Partitioning by Time

A daily or monthly counter can shrink contention scope:

~~~sql
CREATE TABLE daily_counters (
    counter_date DATE PRIMARY KEY,
    value BIGINT NOT NULL
);
~~~

Each day has its own row. Different days do not contend with one another. Still, on a day with very high traffic, that day's counter row remains a hotspot.

Choose partition keys aligned with real business boundaries. Do not split a counter arbitrarily if callers still require a globally unique sequence across the whole system.

## 9. Striped Counters: Boosting Throughput When Only the Total Matters

When the goal is tracking page views, downloads, or event counts, you do not always need a single aggregate row updated immediately. You can split the counter into multiple stripes (buckets), with each request choosing one stripe:

~~~sql
CREATE TABLE striped_counters (
    counter_name VARCHAR(100) NOT NULL,
    stripe_id INT NOT NULL,
    value BIGINT NOT NULL,
    PRIMARY KEY (counter_name, stripe_id)
);
~~~

For example, with 32 stripes, each request picks a stripe based on a hash of the request ID or a random value, then increments that stripe:

~~~sql
UPDATE striped_counters
SET value = value + 1
WHERE counter_name = 'page_views'
  AND stripe_id = :stripe_id;
~~~

To read the total:

~~~sql
SELECT SUM(value)
FROM striped_counters
WHERE counter_name = 'page_views';
~~~

Writers spread across multiple rows instead of locking one row. In exchange, reading the total requires summing stripes and can be costlier. If totals are cached or aggregated periodically, displayed counts may lag.

### When Should You NOT Use Striped Counters?

Do not use this pattern if every update must enforce a strict global limit, such as allowing at most 100 bookings system-wide. If each stripe checks only a local quota slice, the combined total can exceed the limit when multiple stripes accept concurrently.

Striped counters suit aggregatable statistics. For strict quotas or inventory, use a global protection mechanism such as a counter/guard row, pre-allocated partition quotas, or a reservation protocol.

## 10. Block Allocation via Hi-Lo

One way to reduce update frequency on a central counter is allocating a numeric range to each node or process. Rather than requesting one number per record, a node fetches a block—say 1,000 numbers—and allocates from it in memory.

Allocator table:

~~~sql
CREATE TABLE id_allocators (
    allocator_name VARCHAR(100) PRIMARY KEY,
    next_value BIGINT NOT NULL
);
~~~

Allocate a block of 1,000 numbers in one transaction:

~~~sql
UPDATE id_allocators
SET next_value = next_value + 1000
WHERE allocator_name = 'orders'
RETURNING next_value - 1000 AS range_start,
          next_value - 1 AS range_end;
~~~

If `[10000, 10999]` is returned, the node can issue IDs within that range without hitting the DBMS per record. Another node takes the next block, such as `[11000, 11999]`.

Advantages:

- Reduces write frequency on the allocator row.
- Reduces lock contention on the ID generator.
- Allocates IDs rapidly in memory.
- Each block has a disjoint range, preventing collisions when block allocation is atomic.

Limitations:

- A node may stop before exhausting its block, leaving gaps.
- Restarts must know which blocks were issued or safely discard old blocks.
- Two nodes must never share the same block.
- If a node loses in-memory state, unused numbers are skipped.
- Numbers allocated inside a block do not necessarily match record commit order.

Hi-lo fits technical IDs where gaps are fine. It is unsuitable for invoice numbers requiring zero gaps.

## 11. Distributed IDs and Snowflake-Style IDs

In multi-node or multi-database systems, a central sequence can become a network dependency or shared allocation bottleneck. One alternative is generating composite distributed IDs:

~~~text
| timestamp | worker/node id | per-millisecond sequence |
~~~

A Snowflake-style ID typically combines:

- A timestamp component for approximate chronological sorting.
- A worker ID to distinguish nodes.
- A small sequence to generate multiple IDs on the same node within one time unit.

This lets each node generate IDs without a round trip to a central sequence per record.

However, you must address:

- Worker IDs must be unique across the deployment.
- Clock regressions can cause out-of-order or duplicate IDs unless guarded by the algorithm.
- There is an upper bound on IDs per time unit.
- Embedded timestamps do not reflect exact commit order.
- Node restarts and worker ID reassignment must be safe.
- IDs can have gaps and are not contiguous.

Snowflake-style IDs suit distributed unique IDs with approximate time ordering. They do not automatically replace business sequences or contiguous document-numbering mechanisms.

## 12. Exact, Approximate, and Aggregated Counters

Not every counter needs synchronous updates inside the business transaction.

### Immediately Exact Counters

Examples include inventory quantities, remaining seats, or used quota amounts. A business decision depends directly on that value. They must be updated atomically with invariants enforced in the DBMS.

### Approximate or Delayed Counters

Examples include page views, download counts, or interest counts on content. The system can log events first and aggregate later. Requests can be batched or updated asynchronously.

In exchange, displayed numbers may lag and require rules for handling duplicate, late, or lost events.

### Counters Aggregated from Source Data

If a counter is purely derived information, it can be computed via COUNT/SUM over an event or detail table. However, aggregate queries over large datasets can be expensive. Materialized views or batch-updated aggregate tables may be suitable options.

When maintaining a separate aggregate, specify the source of truth, recovery procedures if the counter drifts, and protection against applying an event twice.

| Counter Type | Accuracy | Sync Level | Examples |
|---|---|---|---|
| Business counter | Must be exact at commit | Synchronous in transaction | Inventory, quotas, bookings |
| Statistical counter | Can be approximate or delayed | Asynchronous/batch | Page views, downloads |
| Aggregate | Depends on requirements | Direct or derived | Total revenue, order count |
| Sequence ID | Unique per contract | Separate allocation | `order_id`, `event_id` |

## 13. Reading Counters Can Create Different Load Than Writing Counters

A hot counter row does not affect writers alone. Read patterns also matter:

- Reading a single counter row is usually cheap, though the row changes constantly.
- Reading the sum of many stripes requires SUM and can scan multiple rows.
- Reading `COUNT(*)` on a large table can be resource-intensive depending on indexes and DBMS.
- Caching reduces read load at the cost of staleness.
- Snapshots or read replicas can return stale values.
- A transaction that reads a counter to make a decision must protect that decision with an appropriate update condition or lock.

For instance, do not read remaining seats and check in the application before inserting a reservation:

~~~sql
SELECT capacity - reserved_count
FROM events
WHERE event_id = 7;
~~~

Two transactions can both read one seat left. Use a conditional update instead:

~~~sql
UPDATE events
SET reserved_count = reserved_count + 1
WHERE event_id = 7
  AND reserved_count < capacity
RETURNING reserved_count;
~~~

If one row is returned, the seat is reserved. Otherwise, the event is full or does not exist. Inserting the reservation must reside in the same transaction so the counter and booking record commit or roll back together.

Add a CHECK constraint:

~~~sql
ALTER TABLE events
ADD CONSTRAINT event_reserved_within_capacity
CHECK (
    reserved_count >= 0
    AND reserved_count <= capacity
);
~~~

If multiple tables participate, ensure every write path uses the same transaction and necessary constraints.

## 14. Common Design Mistakes

### Using SELECT Followed by Absolute-Value UPDATE

Multiple requests read the same value and write results computed in the application. Increments overwrite each other. Use `counter = counter + delta` in the UPDATE statement or an appropriate version check.

### Using a Sequence for Quotas

A sequence issues distinct numbers, yet it does not enforce a business limit on its own. You need a counter or conditional reservation to determine whether quota remains.

### Using MAX(id) + 1

Two transactions can compute the same number. Use a sequence/identity or synchronized allocator backed by a UNIQUE constraint.

### Assuming Sequences Have No Gaps

Rollbacks, caching, application errors, and restarts can leave issued numbers unused. Never use a sequence if gapless issued numbering is truly required.

### Using One Global Row for All Statistics

A single counter becomes a hotspot. If statistics can be aggregated, consider striped counters, event logs, or batch aggregation.

### Sharding Counters While Requiring an Exact Global Limit

Each stripe may accept requests while the combined total already exceeds the quota. Pre-allocate slices or keep a single synchronization point for global decisions.

### Resetting Counters While Old Clients Are Still Active

A token or sequence number can be reused. Old clients, caches, or delayed messages may confuse two generations of values. If periodic resets are needed, include the period in the identifier key or create a new scope instead of arbitrarily resetting a shared counter.

## 15. Observing Write Hotspots

When a counter becomes a hotspot, measure both contention and business behavior.

Monitor:

- Which rows or keys have the most waiting transactions.
- Row/key lock wait times and p95/p99 percentiles.
- Number of concurrent transactions updating the same counter.
- Deadlock and lock timeout rates.
- How long transactions hold locks.
- Counter increment throughput per second.
- Retry rate and average retry count.
- Write load on associated indexes and pages.
- Read latency for counter totals or aggregates.
- Drift between stored counters and figures computed from source data.

Use DBMS diagnostics to identify lock holders, waiters, and involved rows/indexes or sequences. If multiple services update a counter, log the business operation name, tenant/resource ID, and correlation ID to trace write paths.

Do not confuse lock contention with latch contention. Locks generally protect transaction consistency and may last until commit. Latches protect internal structures briefly, such as an index page. Both can create hotspots, yet they require different diagnostic tools.

## 16. Process for Choosing a Counter or Sequence Mechanism

1. **Identify the meaning**: is this business state, a unique ID, an order number, or a statistic?
2. **Write the invariant**: e.g., non-negative quantity, `reserved_count` never exceeds capacity, or document number unique within a year.
3. **Define the scope**: global, per tenant, per resource, per day, or per document type?
4. **Choose required properties**: unique, ascending, contiguous, commit-ordered, or exact sum?
5. **Select the mechanism**: atomic UPDATE, sequence/identity, counter row, striped counter, hi-lo, or distributed ID.
6. **Guard with constraints**: PRIMARY KEY, UNIQUE, CHECK, and appropriate constraints.
7. **Define transaction boundaries**: must the counter and business record commit/roll back together?
8. **Test under contention**: run concurrent connections incrementing, decrementing, allocating, and rolling back simultaneously.
9. **Measure hotspots**: lock waits, throughput, retries, index/page contention, and read latency.
10. **Design recovery**: reconciliation, rebuilding aggregates, handling unused ID blocks, and duplicate requests.

## 17. Quick Selection Table

| Requirement | Suitable Mechanism | Main Trade-Off |
|---|---|---|
| Accurate stock increment/decrement | Conditional atomic UPDATE + CHECK | Hot product rows can contend |
| Enforce exact quota | Counter/guard row or atomic reservation | Global decisions need a sync point |
| Unique record ID | Sequence/identity or distributed ID | May have gaps |
| Contiguous invoice number per period | Per-period counter row in transaction + UNIQUE | Allocation is serialized |
| High-volume views/downloads | Striped counter, event log, or aggregation | Totals may lag or require summing stripes |
| Reduce ID allocation round trips | Hi-lo / block allocation | Crashes can skip unused block tail |
| Independent IDs across many nodes | Snowflake-style ID | Requires worker ID and clock-regression handling |
| Per-tenant sequence numbers | Per-tenant counter + `UNIQUE(tenant_id, number)` | A single hot tenant can still contend |

Counters and sequences both produce ascending numbers, yet they enforce different conditions. Business counters must preserve exact state under concurrent updates; sequences primarily issue unique identifiers and usually tolerate gaps. When a counter row becomes a write hotspot, you can partition scope, use striped counters, allocate blocks, or aggregate asynchronously when business rules allow. Before optimizing, clarify whether you need uniqueness, ascending order, contiguity, or immediate exactness; that requirement dictates the right mechanism and acceptable contention level.
