# Choosing Data to Write Together and Read Together

## Learning Objectives

In Apache Cassandra, asking "which data is related to each other?" is not enough to design tables. A designer also needs to know **which data is typically read together in a single request**, **which data is created or updated within the same business operation**, and **which boundaries could grow into oversized or hot partitions**.

After this lesson, you will be able to:

- Translate a business flow into concrete **query patterns** and **write patterns**.
- Decide which records should reside in the **same partition** to reduce scattered reads.
- Distinguish **colocating data** from **atomic writes or transactions**: these two concepts are not synonymous.
- Design multiple tables serving different read paths while recognizing duplication write costs and data synchronization needs.
- Apply design decisions in **Spring Data Cassandra** via entity mapping, repositories, `CassandraTemplate`, and CQL queries, accounting for partition keys, paging, consistency, and performance.

## 1. Query-first thinking before table-first thinking

In relational databases, design typically starts from entities, relationships, and normalization; read paths can rely on `JOIN` and indexes. Cassandra is a distributed database following a **wide-column** model: tables are divided into **partitions** by the partition key, and rows within each partition are identified and sorted by clustering columns.

Therefore, a good Cassandra design usually starts from how the application will access data:

1. **On read:** which keys does the request already know? Does it need one row, multiple related rows, or multiple pages of results? Are there time conditions, sort orders, or row limits?
2. **On write:** what information does a single business operation create/update? Which details must appear on different screens? What happens if one write step succeeds while another fails?
3. **At scale:** how many rows will each key hold, what storage size, and at what access frequency? Do specific customers or keys generate most of the traffic?

A useful starting rule is:

> **Group data that is read together into the same partition when partition size and load can be kept reasonable; design write paths to maintain the data views the application needs.**

This rule comes with conditions. Not all data in "the same business domain" belongs in one partition, and writing them at the same time does not make Cassandra automatically guarantee that every record succeeds together.

## 2. Three easily confused concepts: same row, same partition, same business operation

| Concept | Example | Practical meaning |
| --- | --- | --- |
| **Same CQL row** | Status and total amount of an order in a summary row. | Read that row's columns by primary key; updates may touch only a subset of columns. |
| **Same partition** | Line items of order `order_id = O1`. | One query with the full partition key can fetch related line items without scanning across every partition. |
| **Same business operation** | Creating an order, writing line items, and updating the customer's order list. | May touch **multiple partitions, multiple tables**; requires designing writes, retries, and drift recovery. |

**Reading together** is usually the signal for choosing the partition key and clustering columns. **Writing together** is the signal for examining update patterns, safe repeatability (*idempotency*), and consistency needs.

Cassandra does not provide arbitrary multi-table relational transactions with isolation like an RDBMS. You should not infer that because two tables are updated from the same service, other clients will always observe the new state simultaneously. CQL `BATCH` is also not a mechanism to turn multi-partition updates into fully isolated ACID transactions.

## 3. Running example: an order system

Suppose a sales service has these domain objects: customers, orders, and order line items. The system must support three operations:

| ID | Application operation | What the request knows | Desired result |
| --- | --- | --- | --- |
| R1 | View **order details** | `tenant_id` and `order_id` | Status, total amount, and all line items in order. |
| R2 | View **20 most recent orders** of a customer in a month | `tenant_id`, `customer_id`, and `order_month` | Order list in descending creation time, paginatable. |
| W1 | **Create an order** | Order info, multiple line items | After processing, the order can be found via both R1 and R2. |

When an order transitions from `CREATED` to `SHIPPED`, both the detail page and the list page must reflect that change. This is write pattern W2.

If you only create an `orders` table keyed by `order_id`, query R1 is relatively natural, but R2 has no way to locate a customer's monthly orders without adding another access model. If you partition data solely by `customer_id`, reading details of a single order might have to inspect a very large partition and filter many rows.

Because the two read paths differ, we will design **two query-driven tables** with clear responsibilities.

## 4. Detail read: placing an order's line items in one partition

### 4.1. Designing from query R1

R1 always knows `tenant_id` and `order_id`. These two values can form a **composite partition key**. Each line item has a `line_no`, which serves as the **clustering column**.

```sql
CREATE TABLE order_lines_by_order (
    tenant_id uuid,
    order_id uuid,
    line_no int,
    sku text,
    quantity int,
    unit_price_cents bigint,
    customer_id uuid STATIC,
    placed_at timestamp STATIC,
    order_status text STATIC,
    total_amount_cents bigint STATIC,
    PRIMARY KEY ((tenant_id, order_id), line_no)
) WITH CLUSTERING ORDER BY (line_no ASC);
```

**How to read the primary key:**

- `(tenant_id, order_id)` is the **partition key**: line items of the same order within the same tenant belong to one logical partition.
- `line_no` is the **clustering column**: distinguishes line items and sorts them by line order.
- `sku`, `quantity`, `unit_price_cents` are columns specific to each line item.
- `customer_id`, `placed_at`, `order_status`, and `total_amount_cents` are **static columns**: storing partition-level shared data. When a query returns multiple rows, static values can appear alongside each result row even though they are stored once at partition scope.

Logical diagram:

```text
order_lines_by_order
  Partition (tenant=T1, order=O100)
    Static: customer=C7, status=CREATED, total=450000
    line_no=1 -> sku=BOOK-A, quantity=2, unit_price_cents=100000
    line_no=2 -> sku=PEN-B,  quantity=5, unit_price_cents=50000

  Partition (tenant=T1, order=O101)
    Static: customer=C7, status=SHIPPED, ...
    line_no=1 -> ...
```

This diagram illustrates **grouping data by key**, not that a partition always resides on a single node. Cassandra distributes and replicates partitions across the cluster according to tokens and replication settings.

### 4.2. Writing an order's data

The following examples assume the table already exists in the application's keyspace. Prices use the smallest currency unit (*cents*) for illustration; in a real system, currency conventions and units must be consistent.

```sql
INSERT INTO order_lines_by_order (
    tenant_id, order_id, line_no,
    customer_id, placed_at, order_status, total_amount_cents,
    sku, quantity, unit_price_cents
) VALUES (
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb,
    1,
    cccccccc-cccc-4ccc-8ccc-cccccccccccc,
    '2026-11-25T08:15:00Z', 'CREATED', 450000,
    'BOOK-A', 2, 100000
);

INSERT INTO order_lines_by_order (
    tenant_id, order_id, line_no, sku, quantity, unit_price_cents
) VALUES (
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb,
    2, 'PEN-B', 5, 50000
);
```

Both statements write into the same partition because `tenant_id` and `order_id` match; differing `line_no` values create two CQL rows. Static columns are written in the first statement and shared across the partition. Note: **two independent `INSERT` statements do not guarantee readers always observe both lines at the exact same moment**. If business rules require exposing an order only when every line item is ready, design a completion state and appropriate publishing sequence.

### 4.3. Reading details with a full partition key

```sql
SELECT line_no, sku, quantity, unit_price_cents,
       customer_id, placed_at, order_status, total_amount_cents
FROM order_lines_by_order
WHERE tenant_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
  AND order_id = bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb;
```

This query targets a single partition and returns rows ordered by `line_no ASC`. That is the benefit of **putting frequently co-read data in the same partition**.

However, if a single order had millions of line items, this design would create an **oversized partition**, heavy reads, heavy compaction, and costly pagination risks. Same-partition colocation only fits when the data volume of one order has a realistic acceptable bound. For unbounded objects like event logs, you typically need **time buckets** or size/load-based splitting.

## 5. List read: creating a dedicated view per customer

R2 does not know `order_id` before displaying the list. It knows `tenant_id`, `customer_id`, and the selected month; users want the newest orders first.

Therefore, create a table dedicated to R2:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    order_month text,
    placed_at timestamp,
    order_id uuid,
    order_status text,
    total_amount_cents bigint,
    PRIMARY KEY ((tenant_id, customer_id, order_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC, order_id ASC);
```

In this table:

- `(tenant_id, customer_id, order_month)` identifies the partition.
- `placed_at` and `order_id` are clustering columns, preserving newest-to-oldest order and distinguishing orders created at the exact same timestamp.
- `order_status` and `total_amount_cents` are replicated as list-screen display fields; there is no need to load all line items just to render an order card.

A summary record for the newly created order:

```sql
INSERT INTO orders_by_customer_month (
    tenant_id, customer_id, order_month,
    placed_at, order_id, order_status, total_amount_cents
) VALUES (
    aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa,
    cccccccc-cccc-4ccc-8ccc-cccccccccccc,
    '2026-11',
    '2026-11-25T08:15:00Z',
    bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb,
    'CREATED', 450000
);
```

Query R2:

```sql
SELECT placed_at, order_id, order_status, total_amount_cents
FROM orders_by_customer_month
WHERE tenant_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
  AND customer_id = cccccccc-cccc-4ccc-8ccc-cccccccccccc
  AND order_month = '2026-11'
LIMIT 20;
```

The application retrieves the latest orders **within the partition of the selected customer and month**. This is not a query for "the customer's 20 most recent orders across all months." To read across multiple months, the application must sequentially query the relevant buckets and merge results, or design another view if that is a frequent query.

### Why is `order_month` needed?

If only `(tenant_id, customer_id)` were used as the partition key, every order accumulated over many years by a customer would live in the same partition. Splitting by month bounds orders per partition, while adding responsibilities to the application:

- Must compute `order_month` consistently, such as a `YYYY-MM` string derived from `placed_at` in UTC.
- When loading history across multiple months, must know which partitions to read and how to stitch result pages together.
- For extraordinarily high-volume customers, a monthly bucket can still be too large; choose granularity based on row count, row size, and actual traffic.

There is no rule saying "every Cassandra table must be bucketed by month." Daily, hourly, or other splitting dimensions only make sense when they serve queries and bound size/load.

## 6. Writing together: from one business operation to multiple tables

After designing both views, write path W1 for creating an order can be expressed as follows:

```mermaid
flowchart TD
    A["Create order request"] --> B["Validate and assign order_id"]
    B --> C["Write lines into order_lines_by_order"]
    C --> D["Write summary into orders_by_customer_month"]
    D --> E["Confirm business processing status"]
    E --> F["R1: order details"]
    E --> G["R2: order list"]
```

The diagram depicts a **reference business sequence**, not an automatic distributed transaction. A request can fail between C and D. If only the detail table is written, a user can open the order by ID yet not see it in the list.

### 6.1. Distinguishing three goals

| Goal | Design solution | Limitation to understand |
| --- | --- | --- |
| **Read an order's line items together** | Use `(tenant_id, order_id)` as the partition key for the detail table. | Avoid creating unbounded or overly hot partitions. |
| **Read a customer's order list quickly** | Create a summary table by customer and month. | Must write extra data copies and maintain synchronization. |
| **Do not drop steps during order creation** | Define processing status, idempotent retries, and error reconciliation/recovery. | Does not automatically become an ACID transaction across partitions. |

In systems requiring very strong consistency for operations like inventory deduction or payment, design appropriate business constraints and coordination mechanisms; **simply choosing the same partition or raising the consistency level is insufficient to guarantee end-to-end correctness in every scenario**.

### 6.2. Why not bundle everything into one `BATCH`?

Cassandra supports `BEGIN BATCH ... APPLY BATCH` with its own semantics and costs, but `BATCH` **is not a bulk-write speed button** and does not provide relational transaction isolation when touching multiple partitions.

- Writes within the same partition can be grouped when appropriate, provided you understand the atomicity semantics of the operation type used.
- Multi-partition logged batches incur coordination overhead and batch-log storage; overusing them for high-volume writes can degrade performance.
- Even when a batch supports atomicity for a set of mutations, concurrent readers should not be assumed to observe an isolated "transaction snapshot" across multiple partitions.

A more common choice for two tables serving two read paths is a write path with **stable identifier keys**, safe retries, progress tracking, and drift-repair mechanisms. For example, reusing the exact same `order_id` and line-item keys on retries avoids creating extra logical orders when an earlier call succeeded but the client lost the response.

### 6.3. When order status changes

Suppose status changes from `CREATED` to `SHIPPED`. Both the detail table and the list table must be updated:

```sql
UPDATE order_lines_by_order
SET order_status = 'SHIPPED'
WHERE tenant_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
  AND order_id = bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb;

UPDATE orders_by_customer_month
SET order_status = 'SHIPPED'
WHERE tenant_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
  AND customer_id = cccccccc-cccc-4ccc-8ccc-cccccccccccc
  AND order_month = '2026-11'
  AND placed_at = '2026-11-25T08:15:00Z'
  AND order_id = bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb;
```

The second `UPDATE` must know the **complete primary key** of the list row. Therefore, the write flow must retain or look up `customer_id`, `order_month`, `placed_at`, and `order_id`; Cassandra does not automatically join another table.

The two commands can temporarily leave two views showing different statuses. Decide which table is the **authoritative source** for each field, how to detect lagging secondary tables, and what lag is tolerable. For out-of-order updates, use explicit event versioning/sequencing or conflict rules; blindly retrying an older status value can corrupt the final state.

## 7. Same partition helps, but more is not always better

Suppose instead of designing per order, we placed **all orders and all line items of a customer into one partition** keyed by `customer_id`. When opening details of a single order, the application might have to handle a massive partition. High-volume customers become hot keys, worsening load balance across nodes.

Signals to check when choosing same-partition data:

| Question | If the answer is "yes" | Handling direction |
| --- | --- | --- |
| Do requests typically read the whole group or an ordered range within it? | Data benefits from residing in the same partition. | Choose partition key from keys the request already knows. |
| Does the row count in the group grow unbounded? | Risk of oversized partitions. | Add a time bucket or queryable segmentation. |
| Does one group receive the majority of requests? | Risk of hot partition even if storage is small. | Evaluate key spread, caching, sharding, and result aggregation. |
| Does the screen need only a few summary fields? | Reading full details causes unnecessary data transfer. | Create a summary table tailored to the query. |
| Must a single value be updated in multiple tables? | Introduces write amplification and temporary drift. | Design authoritative source, retries, and reconciliation. |

**Do not assume:** "Cassandra is always fast if data is in the same partition." Accessing a large partition, one containing many tombstones, or one under heavy load can still be slow. Conversely, not every multi-partition query is forbidden; evaluate concrete cost, frequency, partition count, and system limits.

### Choosing clustering columns from the read pattern

Clustering columns **identify and order rows inside a partition**. In the list table, `placed_at DESC` supports reading newest orders first; `order_id` prevents two orders created at the same timestamp from overwriting one row.

A common anti-pattern is making `customer_id` a regular column and expecting `WHERE customer_id = ... ORDER BY placed_at DESC` across the whole table like SQL. CQL restricts key conditions and sorting; adding `ALLOW FILTERING` does not fix the root cause that the table model does not serve the query properly.

### Choosing summary columns vs detail columns

For the order list, store only data needed to render each entry: order ID, timestamp, status, total amount. Do not copy every product line item into the list table if the screen does not use it. Every duplicated column increases storage footprint and update cost.

Conversely, if the list screen **always** displays a representative product name, duplicating a single summary field may be more reasonable than issuing an extra detail lookup per order. Base the decision on real read paths and data maintenance costs.

## 8. How do consistency, paging, and performance affect decisions?

### Consistency level solves a different problem

Cassandra replicates partitions according to keyspace settings. The consistency level of each operation, such as `LOCAL_QUORUM` when topology and replica count permit, governs how many replicas must respond for a read or write. This choice relates to observed consistency, latency, and availability.

Consistency level **does not turn two independent tables into one transactional table**, does not add `JOIN` capability, and does not replace partitioning design. If a business operation updates two tables via two requests, you cannot simply raise the consistency level and assume both views update atomically together.

### Paging is not `OFFSET`

In R2, `LIMIT 20` describes the maximum rows returned in a sample query; when scrolling multiple pages, the Cassandra client/driver can use **page size** and **paging state** to continue reading. Paging state is a query continuation state, not an arbitrary row index like `OFFSET 10000` in many SQL engines.

For a consistent paging experience, the application must preserve the exact query conditions and handle records inserted or deleted between page fetches. Paging does not create an immutable snapshot of the entire result set and does not automatically solve aggregating data across multiple buckets.

### Metrics to measure

Before locking in a schema, estimate and measure with representative data:

- **Rows and size per partition:** orders per customer per month, line items per order.
- **Traffic distribution across partition keys:** which customers read/write the most, whether hot keys exist.
- **Read/write latency and request counts:** how many reads an auxiliary table saves versus how many extra writes it introduces.
- **Paging, scanned data, and tombstones:** whether queries read unnecessary rows or suffer from deletes/TTLs.
- **Sync lag between views:** how long order updates take to converge between the detail table and list table.

Do not choose bucket granularity solely from average row counts. A handful of high-volume customers can dictate real operational limits.

## 9. Bringing the design into Spring Data Cassandra

Only after finalizing the CQL tables comes the mapping step in Java:

1. Map `order_lines_by_order` to an entity with `@Table`, declaring the composite key via `@PrimaryKeyClass` and `@PrimaryKeyColumn` distinguishing partition keys from clustering columns.
2. Create a repository for reading by **both** `tenant_id` and `order_id`. Do not name repository methods as if Cassandra could automatically link the list table and detail table.
3. Map `orders_by_customer_month` separately to execute query R2 with the complete partition key and return results in clustering order.
4. Use `CassandraTemplate` or prepared CQL when finer control over writes, reads, and query options is needed. Always pass parameters via binding rather than concatenating user input strings.
5. At the service layer, orchestrate writes W1/W2, preserve stable identifiers, retry appropriately, and monitor sync status between the detail and list tables.

Repository example for query R1 (assuming entities and the composite key class are properly mapped):

```java
public interface OrderLineRepository
        extends CassandraRepository<OrderLine, OrderLineKey> {

    @Query("""
        SELECT *
        FROM order_lines_by_order
        WHERE tenant_id = ?0 AND order_id = ?1
        """)
    List<OrderLine> findLinesOfOrder(UUID tenantId, UUID orderId);
}
```

Here `?0` and `?1` are bound parameters; the two filter columns match the partition key. Writing the query through a Spring Data repository does not alter Cassandra's underlying access path. For orders with large line-item counts, consider a paginated or streaming read API instead of loading everything into one `List`.

Spring Data Cassandra makes data manipulation more convenient, yet the questions **"which partition?", "how many rows?", "in what order?", and "how are multiple views written?"** must still be answered at the CQL model and business flow level.

## 10. A repeatable decision process for projects

When designing a new feature, quickly write up a "data access card":

| Item | Example for the order system |
| --- | --- |
| **Primary queries** | Order details R1; order list by customer/month R2. |
| **Keys always known by request** | R1: `tenant_id + order_id`; R2: `tenant_id + customer_id + order_month`. |
| **Order/range to read** | R1: `line_no ASC`; R2: `placed_at DESC`. |
| **Data to display** | R1: line items and metadata; R2: summary metadata. |
| **Data to write/update in same flow** | Line items, order info, and list summary record. |
| **Growth bounds** | Lines per order; orders per customer per month. |
| **Behavior on partial writes** | Explicit processing status; retries with stable `order_id`; secondary table reconciliation. |
| **Validation metrics** | Partition size, load distribution, latency, sync lag, paging. |

From this card, proceed step by step:

1. Write key `SELECT` queries upfront, including `WHERE` clauses, sort order, and expected row counts.
2. Pick a partition key known from the request, then pick clustering columns supporting ordering/range conditions.
3. Verify the expected data group inside a partition has reasonable bounds and load distribution.
4. Add query-specific tables if needed; document which fields are the authoritative source and which are read copies.
5. Describe the write path under normal execution, retries, late updates, and mid-flight failures.
6. Implement Spring Data Cassandra mappings and benchmark with representative volume; adjust the schema based on findings.

## 11. Practice exercise

**Scenario:** A customer support app stores messages. API A reads the 50 newest messages of a conversation; API B lists the 20 most recently active conversations for a user; a single conversation can accumulate millions of messages.

Answer for yourself:

1. If all messages of a conversation are placed under partition key `conversation_id`, what risks does the system face over time?
2. Should API A and API B share the exact same CQL table?
3. When a new message arrives, what information is written to serve each API?
4. If writing the message succeeds but updating the conversation list fails, how do you recover?

**Suggested solution:** API A may need a messages table keyed by `conversation_id` and a time bucket (or a time-ordered splitting scheme), because a single partition for an entire conversation grows without bound. API B typically needs a dedicated user summary table holding conversations and latest activity timestamps; ordering across conversations must be reflected by a key/clustering structure matching the concrete query. A new message updates detail data and the list view, yet individual writes can fail independently; you need durable event IDs, safe retries, and secondary-table repair. To avoid duplicate data or wrong ordering, explicitly define how concurrent and late-arriving updates are handled.

## Conclusion

In Cassandra, choosing data to "write together and read together" means choosing **partition boundaries and query-driven data views**, while designing **sufficiently reliable write paths** to maintain those views. Putting co-read rows in one partition can keep queries fast and clear, provided size and load are controlled. Replicating data across tables lets screens query by their natural keys, in exchange for write cost and synchronization management.

Understanding these trade-offs before writing entities, repositories, or `CassandraTemplate` helps a Spring Data Cassandra application leverage Apache Cassandra's distributed strengths without carrying relational `JOIN`, transaction, and arbitrary-query assumptions straight into CQL.
