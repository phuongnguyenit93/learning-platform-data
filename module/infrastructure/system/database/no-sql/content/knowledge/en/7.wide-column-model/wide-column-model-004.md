# Duplicating Data Across Tables to Serve Different Access Paths

## 1. Why Is the Same Data Stored in Multiple Tables?

Suppose an e-commerce system needs to answer three frequent questions:

1. **Order details:** what status is the order with a specific `order_id` currently in?
2. **Customer history:** fetch the 20 most recent orders for customer A.
3. **Seller processing queue:** fetch pending orders for seller B, newest orders first.

In a relational database, you can store a single normalized `orders` table, place appropriate indexes, and serve multiple query patterns from the same table. In a **wide-column** model such as Apache Cassandra, a common design approach is to create **multiple tables with different key structures**, each optimized for a known access path.

For example, the same order appears in:

```text
                   Order ORD-1001
                          |
           +--------------+------------------+
           |              |                  |
           v              v                  v
      orders_by_id   orders_by_customer  orders_by_seller_status
       Find by ID     Customer history        Seller queue
```

In the example above, the table name expresses the **question the table answers**. Several fields such as `order_id`, `created_at`, `status`, or `total_cents` are stored repeatedly across multiple tables.

This is intentional **denormalization**. The goal of duplicating data is to establish **simple read paths that can locate a partition and leverage clustering order**. In exchange, the system incurs additional writes, storage, and work to maintain consistency across logical copies.

> In this lesson, "duplicating data across tables" means creating **multiple business projections (read models)** in different tables. It is **different from replication**: replication copies a table or partition to multiple nodes to satisfy availability, fault tolerance, and consistency requirements.

## 2. Characteristics of the Wide-Column Model That Shape Table Design

### 2.1. The Partition Key Determines Where to Find Data

In Cassandra, a table uses a **primary key** consisting of:

- **Partition key:** determines the partition holding the rows and serves as input for distributing data across nodes.
- **Clustering columns:** determine the order of rows within the partition.

Example:

```sql
CREATE TABLE events_by_user_day (
    user_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    action text,
    PRIMARY KEY ((user_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

With this table:

- `(user_id, event_day)` is a composite partition key.
- `occurred_at` and `event_id` are clustering columns.
- A query knowing both `user_id` and `event_day` can locate the partition to read.
- Rows inside the partition are already organized in clustering order, making it convenient to retrieve the newest events.

Suitable query:

```sql
SELECT occurred_at, event_id, action
FROM events_by_user_day
WHERE user_id = ?
  AND event_day = ?
LIMIT 20;
```

The `?` marks represent parameters of a prepared statement; the application must bind values of the correct types before execution.

### 2.2. One Table Does Not Automatically Optimize All Filter Conditions

If you want to "get the 20 newest events **across all users** on day D," the table above no longer has a direct single-partition access path because the query lacks `user_id`.

You should not assume that simply adding `WHERE event_day = ?` will let the database efficiently retrieve all matching rows. With Cassandra, filtering capability and cost depend on the partition key, clustering key, indexes, and product version. Scanning many partitions or using `ALLOW FILTERING` on a large dataset can incur substantial cost.

One approach is adding an `events_by_day` table with partitions/buckets designed for the "by day" question. In that case, events are additionally written to the new read path.

### 2.3. Differences from Normalized Thinking

| Perspective | Normalized Relational Design | Query-Driven Wide-Column Design |
|---|---|---|
| Starting point | Entities, attributes, relationships, and constraints | Important queries and ability to locate partitions |
| Where does an entity appear? | Usually one canonical record per entity | Can appear in multiple tables according to read paths |
| Combining data | JOINs and indexes serve multiple views | Typically reads directly from an appropriately organized table |
| When adding a new query | Can add/adjust indexes or queries | May need a new table/read model |
| Updating data | Fewer logical copies, transactions manage constraints | Must update and reconcile multiple projections |
| Trade-offs | JOINs, indexes, and transactions carry costs | Writes, storage, sync, and schema changes carry costs |

Relational databases can still be denormalized; Cassandra also has various indexing and supplementary query mechanisms. The table above describes the **dominant design direction** commonly applied, not an absolute limitation of each product.

## 3. Running Example: Three Ways to Read the Same Order

Suppose an order service has these fields:

| Field | Meaning |
|---|---|
| `order_id` | Unique order identifier |
| `customer_id` | Customer who placed the order |
| `seller_id` | Seller fulfilling the order |
| `created_at` | Time the order was created |
| `status` | Status such as `CREATED`, `PAID`, `SHIPPED`, `CANCELLED` |
| `total_cents` | Total amount in the smallest currency unit |
| `currency` | Currency code |

To focus on query organization, assume an order has a single seller, status is represented by a controlled string, and monetary amounts use `bigint` to avoid decimal rounding errors from `double`. A real order system may also need line-item details, transactions, inventory, and business rules.

Three read requirements:

- **Q1:** find an order by `order_id`.
- **Q2:** get the 20 newest orders for a `customer_id` in a chosen month.
- **Q3:** get 20 orders by `seller_id`, `status`, and chosen month, newest first.

With only a single table keyed by `order_id`, Q1 is convenient while Q2 and Q3 require different access paths. We create three tables, with primary keys tailored to each query.

## 4. Designing the First Table: Detail Lookup by Order ID

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    seller_id uuid,
    created_at timestamp,
    status text,
    total_cents bigint,
    currency text
);
```

Access path:

```sql
SELECT order_id, customer_id, seller_id,
       created_at, status, total_cents, currency
FROM orders_by_id
WHERE order_id = ?;
```

Because `order_id` is the partition key, the query can locate the partition holding the target order. This is a **point lookup**, ideal for an order detail page, status-check API, or processing an event related to one order.

However, if you query:

```sql
-- Not the access path designed for this table
SELECT *
FROM orders_by_id
WHERE customer_id = ?;
```

then `customer_id` is not part of the primary key. You should not treat adding a `WHERE` clause as sufficient to filter efficiently by customer. Depending on the system and configuration, the query may be rejected or require another index/filtering mechanism.

We need a table dedicated to customer order history.

## 5. Designing the Second Table: Customer History Query

### 5.1. Why Keying Only by Customer Is Not Enough

If `customer_id` alone is used as the partition key, a frequent buyer can accumulate too many orders in a single partition. Reading and maintaining a large partition can become costly; access load concentrated on one heavy customer can turn into a **hot partition**.

To bound by time, we add `bucket_month` as a string in `YYYY-MM` format. A partition then holds the orders of **one customer in one month**.

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    seller_id uuid,
    status text,
    total_cents bigint,
    currency text,
    PRIMARY KEY ((customer_id, bucket_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Meaning of the key parts:

- `(customer_id, bucket_month)`: determines the partition.
- `created_at DESC`: newer orders are accessed first within the same partition.
- `order_id`: distinguishes orders sharing the same `created_at`, ensuring deterministic ordering.
- The remaining fields are **duplicated** data to render the list without reading each order individually from `orders_by_id`.

### 5.2. The Optimized Query

```sql
SELECT created_at, order_id, seller_id,
       status, total_cents, currency
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
LIMIT 20;
```

Once the list is retrieved, the customer history page can display status and total amount directly from this table. If full details for a particular order are needed, the application can perform an additional read from `orders_by_id` for selected orders.

### 5.3. What If the User Wants to View the Last 3 Months?

One partition contains only one month. The application can:

1. Determine which months need to be read.
2. Query each corresponding `(customer_id, bucket_month)` partition.
3. Merge results by `created_at` and then `order_id`.
4. Limit result count and use an appropriate pagination mechanism.

Splitting by month **reduces partition size** but causes cross-month queries to require multiple reads. If customers place very few orders, quarterly/yearly buckets may be simpler; if volume is massive, daily buckets or extra sharding may make more sense.

Bucket selection must be based on traffic, data size, and real query patterns.

## 6. Designing the Third Table: Queue by Seller and Status

Sellers frequently view a list of **pending orders** in chronological order. The query asks:

- Which `seller_id`?
- Which `status`?
- Which month?
- Which are the 20 newest orders?

Create the table:

```sql
CREATE TABLE orders_by_seller_status_month (
    seller_id uuid,
    status text,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_cents bigint,
    currency text,
    PRIMARY KEY ((seller_id, status, bucket_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Query path:

```sql
SELECT created_at, order_id, customer_id,
       total_cents, currency
FROM orders_by_seller_status_month
WHERE seller_id = ?
  AND status = ?
  AND bucket_month = ?
LIMIT 20;
```

**Status is placed in the partition key** so that the question "orders with status `CREATED` for seller B" immediately identifies the partition to read. This is a useful design if status grouping is an important filter criterion.

However, placing a **frequently changing field** into the key has significant consequences: Cassandra does not allow altering a row's primary key via a normal `UPDATE`. When status changes, you must **delete the record at the old key position and insert a record at the new key position**.

This is not necessarily wrong, but it must be factored into update workflows, error handling, and synchronization.

## 7. Seeing Clearly How Data Is Duplicated

An order:

```text
order_id      = 44444444-4444-4444-8444-444444444444
customer_id   = 11111111-1111-4111-8111-111111111111
seller_id     = 22222222-2222-4222-8222-222222222222
created_at    = 2026-11-14T08:30:00Z
bucket_month  = "2026-11"
status        = "CREATED"
total_cents   = 25990
currency      = "USD"
```

appears logically across three tables:

| Table | Access Key | Some Duplicated Fields |
|---|---|---|
| `orders_by_id` | `order_id` | `customer_id`, `seller_id`, `created_at`, `status`, `total_cents` |
| `orders_by_customer_month` | `(customer_id, bucket_month)` + `created_at, order_id` | `seller_id`, `status`, `total_cents`, `currency` |
| `orders_by_seller_status_month` | `(seller_id, status, bucket_month)` + `created_at, order_id` | `customer_id`, `total_cents`, `currency` |

Duplicated fields earn their keep by **matching the exact content needed for display**. You do not have to copy every field of an order into every table. If a list view does not need shipping address details and every line item, keeping that large payload elsewhere reduces storage and update costs.

This is the trade-off between:

- **Fewer reads and simpler queries** on list-serving tables.
- **More logical copies** to maintain when an order is created, updated, or deleted.

### 7.1. Reading and Writing an Order Using CQL

Suppose the application uses prepared statements for the following operations:

```sql
-- Table by order ID
INSERT INTO orders_by_id
(order_id, customer_id, seller_id, created_at,
 status, total_cents, currency)
VALUES (?, ?, ?, ?, ?, ?, ?);

-- Customer history table
INSERT INTO orders_by_customer_month
(customer_id, bucket_month, created_at, order_id,
 seller_id, status, total_cents, currency)
VALUES (?, ?, ?, ?, ?, ?, ?, ?);

-- Seller queue table
INSERT INTO orders_by_seller_status_month
(seller_id, status, bucket_month, created_at, order_id,
 customer_id, total_cents, currency)
VALUES (?, ?, ?, ?, ?, ?, ?, ?);
```

These three statements write to **three distinct physical structures**. They are not three commands creating a single shared row. When the application executes them, ordering, write acknowledgment levels, retries, and mechanisms to detect missing operations must be explicitly designed.

In Cassandra, `INSERT` is fundamentally an upsert operation for the supplied primary key: writing with the same key can update columns of an existing row according to timestamp/conflict rules. This helps with retries, yet **does not automatically prevent** an old replayed event from overwriting newer data.

## 8. The "One Table per Access Path" Mindset and Its Limits

A practical design methodology:

1. **List real queries:** inputs, outputs, filters, sorts, limits.
2. **Group queries sharing the same access path:** not every query necessarily requires its own separate table.
3. **Design the partition key:** is it known at query time, and does it distribute data evenly enough?
4. **Design the clustering key:** does it support required sorting/ranges and pagination?
5. **Select duplicated fields:** carry only data actually needed to return results.
6. **Calculate write and synchronization costs:** how many tables does one change touch?
7. **Measure in practice:** partitions read, p95/p99 latency, row sizes, operational cost.

The slogan "one table per query" helps build query-first thinking, but **should not be applied mechanically**. One table can serve multiple queries that share the same partition key and clustering order. Conversely, a complex question may require multiple tables or a specialized analytical system.

### 8.1. Do Not Turn Cassandra into a Cross-Entity JOIN Engine

For instance, an order history page needs `order_id`, `status`, and `total_cents`. If the list table only contains `order_id`, the application will have to read a list and then fire many detail queries to fetch display fields:

```text
Read 20 order IDs
    |
    +--> read order 1
    +--> read order 2
    +--> ...
    +--> read order 20
```

This is the **fan-out / N+1 reads** pattern. It may be acceptable in some situations, especially if data rarely changes or is cached. However, if nearly every list page always needs status and total amount, duplicating those small fields into the list table usually keeps the read path cleaner.

There is no need to copy an entire large object just to avoid an infrequent extra lookup.

## 9. When an Order Changes: Three Tables Must Converge to the Same State

Suppose order `ORD-1001` transitions from `CREATED` to `PAID`.

Three primary effects:

1. `orders_by_id` must have `status = PAID`.
2. `orders_by_customer_month` must display `PAID` so the customer sees the accurate status.
3. `orders_by_seller_status_month` must delete the row in the `CREATED` partition and insert a row in the `PAID` partition.

Illustrative CQL:

```sql
-- Update status on the record by ID
UPDATE orders_by_id
SET status = ?
WHERE order_id = ?;

-- Update record in customer history
UPDATE orders_by_customer_month
SET status = ?
WHERE customer_id = ?
  AND bucket_month = ?
  AND created_at = ?
  AND order_id = ?;

-- Remove order from the old status list
DELETE FROM orders_by_seller_status_month
WHERE seller_id = ?
  AND status = ?
  AND bucket_month = ?
  AND created_at = ?
  AND order_id = ?;

-- Add order to the new status list
INSERT INTO orders_by_seller_status_month
(seller_id, status, bucket_month, created_at, order_id,
 customer_id, total_cents, currency)
VALUES (?, ?, ?, ?, ?, ?, ?, ?);
```

In the delete statement, the `status` parameter must be the **old status**; in the insert statement, `status` is the **new status**. The application must know both.

### 9.1. Temporary Out-of-Sync States

Suppose the application or a worker updates the tables step by step:

```text
T0: orders_by_id               = CREATED
    orders_by_customer_month   = CREATED
    seller_status/CREATED      = order present

T1: orders_by_id               = PAID
    orders_by_customer_month   = CREATED
    seller_status/CREATED      = order present

T2: orders_by_id               = PAID
    orders_by_customer_month   = PAID
    seller_status/CREATED      = order present

T3: orders_by_id               = PAID
    orders_by_customer_month   = PAID
    seller_status/CREATED      = deleted
    seller_status/PAID         = order present
```

At T1 or T2, two pages of the application may display different statuses. This is the **consistency across read models** problem. Product must decide what window of data lag is acceptable and how to handle operations requiring immediate correctness.

If order processing depends on the exact status, it must verify status against the **source of data with business guarantees**, rather than automatically treating a denormalized queue table as the final authority.

### 9.2. Why Changing Key Columns Is Harder Than Changing Data Columns

In `orders_by_seller_status_month`, `status` is part of the primary key. Moving from `CREATED` to `PAID` changes the row's logical address across partitions. Cassandra does not move a row to a different key simply via:

```sql
-- Not a valid way to change a partition key
UPDATE orders_by_seller_status_month
SET status = 'PAID'
WHERE ...;
```

Instead, the system must delete the old key and write the new key. If status changes repeatedly through many stages, write costs and index maintenance increase.

This is one reason to weigh whether status belongs in the partition key or if another design is better, such as:

- A queue table containing **only active statuses**, not retaining all historical statuses.
- A table keyed by seller/time with status as a non-key column, though filtering by status may require extra filtering.
- Using a dedicated indexing/search/read engine when flexible multi-filter queries are needed.

No single structure is simultaneously optimal for every update and query pattern.

## 10. Three Ways to Maintain Data Across Tables

### 10.1. Synchronous Writes from the Application Service

The application creates the order and actively writes all three tables before returning a response.

```text
API createOrder
    |
    +--> write orders_by_id
    +--> write orders_by_customer_month
    +--> write orders_by_seller_status_month
    |
    +--> return response
```

**Advantages:**

- Easy to conceptualize, does not require a messaging system from day one.
- Read paths are generally updated quickly.
- Suitable for systems with modest load and a limited number of read models.

**Risks and limitations:**

- **Partial writes** can happen if one statement fails.
- Multiple network operations increase write latency.
- Retries can arrive out of order when concurrent updates occur.
- Hard to guarantee all tables reflect the exact same consistent snapshot at all times.

Risks can be mitigated with bounded retries, idempotent operations, sync-status logging, and a reconciliation process. **Do not assume** multiple separate `INSERT` statements form an RDBMS-style cross-table transaction.

### 10.2. Write to One Canonical Source and Update Projections Asynchronously

A more common architecture when multiple read models exist:

```text
                API / Command Handler
                          |
                          v
                Canonical Data Source
                  (canonical state)
                          |
                   Change event
                          |
                    Event stream
                          |
          +---------------+----------------+
          |                                |
          v                                v
     Projector A                       Projector B
          |                                |
          v                                v
 orders_by_customer_month     orders_by_seller_status_month
```

The canonical source could be `orders_by_id` if the overall business design and write guarantees permit, or another transactional service/database if atomicity over complex changes is required.

**Advantages:**

- Clear update path originating from one canonical state.
- Read models can be added or rebuilt from the source/events.
- Decouples multi-view update overhead from the API response path in some cases.

**Trade-offs:**

- Views experience **update lag**.
- Requires event infrastructure, retries, duplicate-event handling, and backlog monitoring.
- Must ensure change events **are not lost** once the primary write succeeds.

If the source of truth lives in a transactional RDBMS, the **transactional outbox** pattern typically writes both the business change and the outbox event record in the same transaction, then relays the event to a broker. If the source is Cassandra, you must evaluate CDC/event-stream mechanics, durability, and real product limits; **never assume** writing a Cassandra row and publishing a message are atomic together.

### 10.3. Using Product Materialized Views or Secondary Indexes

Some wide-column systems offer **materialized views**, **secondary indexes**, or specialized indexing technologies; these capabilities vary by product and version.

They can reduce application-written sync code in some scenarios, but you still need to check:

- Supported filter predicate types;
- Restrictions on primary keys and columns included in the view;
- Update lag and consistency guarantees;
- Write, update, rebuild, and operational overhead;
- Load on hot partitions;
- Limitations or recommendations for the exact version.

Do not assume that having materialized views solves every synchronization and query problem. **Application-managed denormalized tables** provide greater flexibility over read paths and data transformations, while placing maintenance responsibility on the application.

## 11. Syncing Correctly Under Retries, Duplicate Events, and Out-of-Order Arrival

Creating three tables is not the hardest part. The hard part is ensuring they continue returning accurate answers after millions of writes, across network failures, service restarts, or duplicated events.

### 11.1. Retries and Idempotency

Suppose a projector receives an order-created event twice because the consumer crashed after a successful write but before acknowledging the message.

With the same `order_id`, `created_at`, and view primary key, a repeated upsert can update the same row. However, **you cannot conclude from this that every workflow is automatically idempotent**:

- If the second run generates a new UUID for the view row, it creates a duplicate record.
- If a counter is incremented additively, running twice can double-count.
- If an older event arrives after a newer event, stale data can overwrite newer state.
- If a "delete old key, insert new key" step runs, step ordering and write timestamps affect the outcome.

A reliable design uses **stable row keys** derived from business IDs, avoids uncontrolled additive side effects, and has a way to recognize already-processed events.

### 11.2. Out-of-Order Events

An order transitions:

```text
CREATED -> PAID -> SHIPPED
```

Yet the projector might receive:

```text
1. OrderCreated(version=1)
2. OrderShipped(version=3)
3. OrderPaid(version=2)    <-- arrives late
```

If each event executes `UPDATE status = ...` using a fresh timestamp at processing time, the late `PAID` status can overwrite `SHIPPED`. Cassandra uses timestamp-based conflict resolution for written values; merely storing a `version` field **without checking it** is insufficient protection.

Handling options depending on architecture:

- Guarantee **per-`order_id` processing order** in a partitioned processing stream and disallow out-of-order concurrent processing for the same order.
- Attach a **monotonically increasing version** and check the version before applying; if atomic checking is required, evaluate conditional updates/LWT within supported key scopes and their cost.
- Use a write-timestamp strategy aligned with version order **that has been designed and tested**, since row deletes/tombstones and columns across multiple tables can affect outcomes.
- When ordering anomalies are detected, read the canonical state and **rebuild the view** for the affected order.

Atomic checks within a single partition **do not turn** multiple tables/partitions into an instantly consistent multi-table transaction.

### 11.3. Old State Must Be Cleaned Up

With `orders_by_seller_status_month`, a status transition can leave **ghost records in the queue**:

1. Order is already `SHIPPED` in the canonical source.
2. Insertion into the `SHIPPED` view succeeds.
3. Deletion from the `PAID` view fails.
4. For some time afterward, the order appears in both lists.

The solution needs delete retries, old key details, canonical-state verification before critical actions, and a **reconciliation job** to detect and purge lingering stale records.

### 11.4. One Canonical State and Multiple Read-Only Copies

A design principle:

> Every business field needs a defined **authoritative source for the canonical value** and **read-only views**.

For example, `orders_by_id` or the source transactional system decides the final order status. The other two tables are projections for fast access. Whenever a discrepancy is found, the canonical source is the basis for repairing views.

Do not rely on implicit **last-write-wins** behavior to decide what constitutes the latest business state, especially when multiple workers use different clocks and processing orders.

## 12. Do Cassandra Batches Replace Multi-Table Transactions?

This is a common misconception when learning wide-column denormalization.

Cassandra supports **batch statements**, including logged batches. However, batches **do not carry the full semantics of cross-table ACID transactions** expected in relational databases:

- Batches do not provide general **isolation** against interleaved reads across multiple partitions.
- A reader can observe some updates before all projections have updated and converged.
- Logged batches have mechanisms to help complete mutations under failure, but that does not mean every table is always observed transitioning atomically at one point in time.
- Batches spanning many partitions can introduce overhead and should not be used as a throughput trick for independent writes.

Illustrative syntax example:

```sql
BEGIN BATCH
  INSERT INTO orders_by_id
  (order_id, customer_id, seller_id, created_at,
   status, total_cents, currency)
  VALUES (?, ?, ?, ?, ?, ?, ?);

  INSERT INTO orders_by_customer_month
  (customer_id, bucket_month, created_at, order_id,
   seller_id, status, total_cents, currency)
  VALUES (?, ?, ?, ?, ?, ?, ?, ?);
APPLY BATCH;
```

Do not infer from `BEGIN BATCH` syntax that reading from two tables at any instant will see the exact same state. If business rules require multi-entity transactional consistency, you must design a dedicated mechanism provably satisfying that constraint.

### 12.1. Consistency Level and Divergent Read Models Are Two Separate Issues

Cassandra has read/write consistency levels such as `ONE` or `QUORUM` depending on topology. Consistency level governs how many replicas must acknowledge/respond **within the accessed data scope**.

Even when reading/writing a row at a stronger consistency level, that **does not automatically guarantee**:

- `orders_by_id` and `orders_by_customer_month` hold the same version;
- two view tables update simultaneously;
- a sequence of multi-table status updates forms an isolated transaction.

**Replication across nodes** and **denormalization across tables** solve two different problems. Replication guarantees do not replace workflows that maintain duplicated data.

## 13. The Costs of Data Duplication

### 13.1. Write Amplification

Suppose 250 new orders per second arrive, and each order is written to three tables:

```text
250 orders/s × 3 tables = 750 logical row writes/s
```

This is the **logical write count to populate read models** before accounting for replication, indexes, commit logs, compaction, and retry writes.

If each order changes status 3 times, and each update touches multiple views, update overhead can far exceed initial creation overhead.

Not every table needs every field updated:

- `total_cents` rarely changes after order confirmation; duplicating it for list reads can be reasonable.
- `status` changes multiple times; when placed in the partition key, status changes require moving the row.
- Customer profile data often changes independently; copying current email into every order can trigger unnecessary mass updates.

### 13.2. Storage Amplification

Suppose one order averages:

| Table | Illustrative Logical Size / Order |
|---|---:|
| `orders_by_id` | 650 bytes |
| `orders_by_customer_month` | 300 bytes |
| `orders_by_seller_status_month` | 250 bytes |
| **Total across three tables** | **1,200 bytes** |

For 10 million orders, illustrative logical data alone is roughly **12 GB** before metadata, replication, compression, indexes, tombstones, and storage overhead. Actual size depends on data types, encoding, partitioning, and storage engine.

With only the primary table at 650 bytes/order, logical total is about 6.5 GB. Adding views incurs storage cost, yet can eliminate many N+1 queries and reduce user response time. You must measure **total application cost**, rather than merely minimizing stored bytes.

### 13.3. More Tables Mean More Operational Responsibility

Each new table can require:

- Designing partition/clustering keys and monitoring load distribution;
- Tracking p95/p99 latency, partition sizes, and per-node reads/writes;
- Managing TTL, backup, restore, and retention;
- Migration workflows when adding fields or evolving schemas;
- Handling replay failures, rebuilds, and reconciliation;
- Controlling sensitive data replicated into multiple places;
- Auditing access permissions and data deletion policies.

"Faster queries" alone is not enough; the benefits must outweigh these costs.

## 14. Choosing Partition Keys for Each Access Path

### 14.1. Do Not Create Unbounded Partitions

For example, using only `customer_id` for all orders of a customer over 10 years can create a large partition. Bounding by month/day makes management and range queries easier.

However, **a time unit suitable for small customers can still be too large for very large customers**. A marketplace with a seller handling hundreds of thousands of orders per day may need extra bucketing/sharding.

Example of an augmented key:

```text
(seller_id, status, day, bucket)
```

The application can compute `bucket` via a deterministic hash of `order_id`. That spreads a large seller's orders across multiple partitions.

### 14.2. Every New Bucket Makes Reading Harder

If 8 buckets are used for a `seller_id` on a given day, fetching the 20 newest orders across that seller requires:

1. The application may have to query all 8 partitions.
2. Each partition returns a sorted slice of results.
3. The application merges by timestamp and tie-breaker key to select 20 orders.
4. Pagination must track positions per source or use an equivalent strategy.

Adding buckets can alleviate hot partitions, yet **increases fan-out**. The balance must be found by benchmarking with real data.

### 14.3. Be Careful with Status Keys

`status` typically has low cardinality. If the partition key is **solely** `status = CREATED`, all new orders can pile into one huge/hot partition.

Combining `seller_id`, time, and when necessary, bucketing provides better distribution. Still, an ultra-high-volume seller can remain hot within a single bucket; look at actual distribution, not just theoretical cardinality.

### 14.4. Changing Key Attributes Differs from Changing Regular Attributes

Changing `status` in the status-keyed table requires delete + insert. Changing `total_cents`, a regular column in the customer table, can update in place under the same key.

Therefore, ask before placing a field in the primary key: **Does this field change after record creation? If so, what is the frequency and row-migration cost?**

## 15. Deletes, TTL, and Tombstones Across Copies

### 15.1. Deletes Must Propagate Through Every Related Read Model

Suppose an order must be purged from the system under a data retention policy. Deleting the row in `orders_by_id` **does not automatically delete** the corresponding rows in `orders_by_customer_month` and `orders_by_seller_status_month`.

You need a plan specifying:

- Which views contain the order?
- What is the full primary key of each row?
- Where are old status/bucket values obtained?
- If one delete step fails, what handles retries?
- How are leftover stale views detected?
- If search engines, caches, or data warehouses also hold copies, how are deletes propagated there?

Duplicating data complicates **data deletion and personal data protection** requirements. Read models should not continue retaining information after the canonical source has been purged per policy.

### 15.2. TTL Does Not Mean Data Vanishes Instantly

In Cassandra, TTLs and deletes can create **tombstones**. Tombstones mark deleted/expired data so a distributed system can synchronize and prevent resurrecting stale data improperly.

If different TTLs are used across tables, an order may disappear from the history table while remaining in the main table, or vice versa. That only makes sense if **the retention policy of each read model has been explicitly defined**.

Excessive tombstones or query patterns scanning ranges packed with expired data can raise read/compaction overhead. Monitor tombstone metrics and run repairs/compactions per product guidance rather than treating TTL as free data cleanup.

### 15.3. Data That Should Not Be Duplicated Arbitrarily

For example, sensitive payment details or fields with strict access policies should not be copied into every list table just for read convenience. Spreading data across multiple locations expands the surface area for access control, encryption, backups, and deletion.

Pragmatic principle: **duplicate only the fields needed to answer the query, not the entire entity out of habit**.

## 16. When Adding a New Access Path

After launch, the product team wants to add a page for "all orders over \$1,000 this week, regardless of seller and customer."

The three current tables are designed for:

- Lookup by `order_id`;
- Lookup by `customer_id` and month;
- Lookup by `seller_id`, `status`, and month.

None of the tables has a natural access path for a **system-wide query by monetary threshold and time**. Possible solutions include:

1. **Adding a new read-model table** if this is an important query with fixed filters and a partition design that avoids hotspots.
2. **Using an index/search engine** if current technology and data volume fit.
3. **Streaming events/orders to an OLAP/warehouse analytics system** if the goal is large-scale, multi-dimensional reporting.
4. **Building an asynchronous reporting API** if immediate transactional-path responses are not required.

You do not have to create a Cassandra table for every ad-hoc reporting idea. Wide-column stores shine when **query patterns are known in advance** and key design delivers clear benefits.

### 16.1. Backfilling a New Table

When adding a new view, pre-existing orders must be **backfilled** so the new page returns complete data.

A viable workflow:

```text
1. Build the schema and view-generation logic.
2. Identify the canonical data source and historical cutoff to backfill.
3. Start capturing new changes that can be replayed.
4. Load historical data in rate-limited batches.
5. Apply changes that occurred during the backfill.
6. Reconcile counts and contents by business key.
7. Gradually shift read traffic to the new view.
8. Continue monitoring lag and discrepancies.
```

A risk is backfilled old data arriving **after** a newer update has entered the view and overwriting the newer state. Versioning/ordering strategies are needed rather than blindly "scanning the whole source table and inserting."

## 17. Evaluating Effectiveness with Numbers

A denormalized design should be tested at **realistic load levels**, covering both reads and writes.

### 17.1. Example Measurement Targets

Suppose the system expects:

- 250 new orders per second at peak.
- 500 status changes/second.
- 3,000 customer history reads/second.
- 1,000 seller queue reads/second.
- Each list page typically fetches 20 rows.

An illustrative set of metrics:

| Metric | What We Want to Know |
|---|---|
| Customer history read p95/p99 | Does it stay within API response thresholds at expected load? |
| Seller queue read p95/p99 | Are fan-out or hot partitions occurring? |
| Write throughput and latency | Can it sustain order creation and status transitions? |
| Projector lag | How far behind the canonical source are views updating? |
| View discrepancy rate | Do orders show wrong status or go missing from lists? |
| Partition sizes | Are large sellers/customers creating oversized partitions? |
| Tombstones, compaction, I/O | Are delete/status-transition costs growing? |
| Storage per view | Do query benefits justify storage cost? |

Traffic numbers are illustrative; concrete quality targets must be based on product requirements.

### 17.2. Testing Failure Scenarios

Do not test only "create an order and read it back." Simulate:

- Canonical source write succeeds while one view update fails.
- Events redelivered 2–3 times.
- `PAID` event arriving after `SHIPPED`.
- Deleting the old key fails after inserting the new key.
- Backfill running concurrently with live traffic.
- An unusually high-volume customer or seller.
- A slow node, replica lag, or network interruption.

Test results must answer: does the system **detect, repair, and measure divergence**, or silently retain stale data?

## 18. Common Mistakes

### Mistake 1: Designing one table and expecting every `WHERE` clause to be fast

In wide-column stores, partition keys and clustering keys are the core of the access path. Mismatched filters can force broad scans, be rejected, or rely on separate indexes. Tables must be designed from real queries.

### Mistake 2: Treating denormalization as copying the entire record

Copy only the fields needed for the screen/query. Larger copies increase update, storage, and data-management costs.

### Mistake 3: Treating batches as cross-table ACID transactions

Batches and replica consistency levels do not by default provide an instantaneous consistent snapshot across multiple tables. Appropriate business mechanisms are needed when strict cross-entity constraints apply.

### Mistake 4: Failing to handle out-of-order events

Retries alone are not enough. Old retries can overwrite newer values without a versioning/ordering guard. Status-keyed tables can also retain undeleted stale entries.

### Mistake 5: Using a low-cardinality partition key

A table keyed solely by `status = CREATED` can funnel all pending orders into one partition. Distribution must incorporate entity and time/bucketing as appropriate.

### Mistake 6: Assuming a new table does not affect the write path

Adding a view means adding processing and typically adding storage/write amplification. Costs, sync lag, and rebuild workflows must be accounted for.

### Mistake 7: Forgetting deletions and retention policies on copies

Deleting from the canonical source while forgetting a secondary table leaves stale data behind. Uncoordinated TTLs across tables can cause missing or inconsistent display data.

### Mistake 8: Using a read-model table to make critical transactional decisions without verifying state

A queue might not have received the latest status event yet. Business-critical operations must rely on a state source with explicitly defined correctness guarantees.

## 19. Practice Exercises

### Exercise 1: Choosing Keys for Event History

A service stores `device_id`, `occurred_at`, `event_type`, and `payload`. The UI frequently fetches the 100 most recent events for one device on a given day.

**Task:** Propose a partition key and clustering key. Should `event_type` be copied into the read table?

**Hint:** You can use `(device_id, event_day)` as the partition key and `occurred_at DESC, event_id` as the clustering key. If the event list always displays the event type, copying `event_type` allows returning results in a single read. Oversized partitions must be evaluated for high-write devices.

### Exercise 2: Adding a Query by Event Type

Building on Exercise 1's table, you now need "the newest `ERROR` events for device D." The existing table partitions by device/day and clusters by time.

**Task:** State at least two solutions and their trade-offs.

**Hint:** You can add an `events_by_device_type_day` table with `event_type` in the partition key—favorable for reads but increasing writes/sync—or use a suitable database index/filtering feature if it fits the actual workload. Do not assume adding `WHERE event_type = 'ERROR'` is naturally efficient without an access path.

### Exercise 3: Order Status Transition

An order already exists in `orders_by_seller_status_month` with `status = CREATED`. The status transitions to `PAID`.

**Task:** What effects must be applied across the three tables? What happens if only the first two tables are updated?

**Hint:** Update status in `orders_by_id` and `orders_by_customer_month`; for the status-keyed table, delete the `CREATED` key row and insert a `PAID` key row. If the last step is skipped, the seller's queue displays stale data.

### Exercise 4: Finding an Out-of-Order Event Bug

A projector receives `OrderCreated(v1)`, `OrderShipped(v3)`, and then `OrderPaid(v2)`.

**Task:** Why are plain `INSERT/UPDATE` statements insufficient? What design fixes this?

**Hint:** An older event can write status `PAID` after `SHIPPED` without ordering/version guards. You can partition processing by order ID, use version checks within an appropriate atomic scope, or rebuild the view from the canonical source. Retries, timestamps, and tombstones must be tested.

### Exercise 5: Estimating Write Amplification

A system receives 800 orders/s and writes to 4 read models per order. Each order later undergoes an average of 2 status transitions; each transition touches 3 read models with at least one logical operation per table.

**Task:** Estimate the minimum logical writes per second from creation and updates, before replication, key delete+insert pairs, retries, and indexes.

**Hint:**

```text
Creation:  800 × 4      = 3,200 logical writes/s
Updates:   800 × 2 × 3  = 4,800 logical writes/s
Minimum total           = 8,000 logical writes/s
```

This calculation assumes steady-state transition rates matching order arrival; actual transitions requiring delete + insert pairs can raise operation counts higher.

### Exercise 6: Designing a New Access Path

The operations team needs a report on "12-month total revenue of all sellers by city," without `seller_id` as an input.

**Task:** Should `orders_by_seller_status_month` be used for this report?

**Hint:** Current tables are optimized for queries by seller/status/month. Aggregating across many sellers and dimensions may require reading vast numbers of partitions. Consider a separately maintained aggregation table or an OLAP/warehouse system, depending on data freshness requirements.

## 20. Conclusion

In the wide-column model, **duplicating data across tables is a way of trading extra storage and write work for better-aligned read access paths**. Each table is designed from query predicates: the partition key locates the right data group, the clustering key reads in the desired order, and duplicated columns immediately supply the content the application needs.

Data duplication only pays off when the system manages **the source of truth, update ordering, deletions, retries, late-arriving data, partition bounds, and divergence between views**. Therefore, right after specifying queries, an equally critical design step is specifying **which tables a business change flows through and how the system recovers when only part of an update succeeds**.
