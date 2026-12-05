# Listing Read Patterns, Filter Conditions, and Sorting Requirements

In **Spring Data Cassandra**, table design should start with the question: **How does the application need to read data?** Apache Cassandra distributes data by **partition key** and orders rows *within each partition* by **clustering columns**. A table that looks reasonable under a relational model is not guaranteed to satisfy the application's list screens, filters, and sorting rules.

This lesson belongs to the **Query-Driven Design** chapter. Its goal is to turn user reading needs into a **catalog of read/query patterns** clear enough to decide the partition key, clustering key, which tables to create, and how the application accesses them with CQL, repositories, or `CassandraTemplate`. Decisions about consistency, paging, and performance need to be recorded right when gathering requirements.

> **Key takeaway:** With Cassandra, list *who reads, which dataset is read, which fields are filtered, how it is sorted, and how many rows are fetched* before drawing tables. Do not derive every query screen solely from the list of entity attributes.

## 1. What is a read pattern?

A **read pattern** describes a specific way of retrieving data that the application must support. A read pattern is not just a `SELECT` statement. It also includes the call site, frequency, required conditions, ordering requirements, number of rows returned, pagination needs, and latency expectations.

For example, in an order management application:

- A customer opens their **20 most recent orders**.
- A customer opens the **details of one order** from the order ID.
- Operations staff view **pending orders for today** at a store.
- The reporting team views **monthly aggregated revenue**.

Those are four different read patterns, even though they all relate to "orders." They do not necessarily fit into a single Cassandra table.

### Template for capturing a read requirement

| Component | What to record | Example |
| --- | --- | --- |
| **Read pattern ID** | Stable ID for communication between product, backend, and data teams | `R01` |
| **Call source** | Which screen/API/business flow uses it | `GET /customers/{id}/orders` |
| **Actor and scope** | Who is allowed to read; tenant/store/customer boundary | One customer within one tenant |
| **Required conditions** | Fields that always have values when querying | `tenant_id`, `customer_id` |
| **Optional conditions** | Which filters users can add or remove | `status`, time range |
| **Sorting** | Field and direction; whether deterministic order is needed | `created_at DESC, order_id DESC` |
| **Pagination/limit** | How many rows per fetch; whether load-more is supported | 20 orders/page; load more |
| **Data characteristics** | Expected number of rows in a scope; growth rate | A few orders to multi-year history/customer |
| **Priority/SLO** | Frequency and acceptable latency, if established | High-frequency pattern, target p95 confirmed by product |
| **Consistency** | Whether recently updated data not yet appearing is acceptable | List can tolerate brief delay; payments need separate rules |

The quantities and latency targets in this lesson are **illustrative examples**. During implementation, real figures must be taken from actual data and product requirements.

## 2. Process for surveying read patterns before designing tables

### Step 1 — Go from user behavior to read operations

Read UI flows, endpoints, search behaviors, and background jobs. Do not stop at "need an orders table." Break it down into data-answerable questions:

1. When opening the page, which records must be displayed first?
2. Which dataset does each user/tenant see?
3. Which filters or sorting options can the user change?
4. When clicking "Load more," does it load the next chunk of the same dataset or run a new query?
5. How much will the data grow after six months or one year?
6. If screens read the same entity via different access paths, which separate read patterns are needed?

For example, "view order history" is still vague. A designable version should look like:

> Within an authenticated tenant, a customer views their 20 most recent orders and can select a month. The default order is creation time descending; two orders with the same timestamp are ordered by ID. The "Load more" button continues from the previous position. The status filter is optional and has low usage.

This description contains enough information to evaluate whether the query can be served by one partition, needs an additional table, or requires UX adjustments.

### Step 2 — Separate filter conditions into three groups

| Group | Signal | Thinking direction in Cassandra |
| --- | --- | --- |
| **Required equality** | Always has `tenant_id = ...`, `customer_id = ...` | Candidate for partition key; locates the partition |
| **Range/ordering condition** | `created_at >= ... AND created_at < ...` | Candidate for clustering column matching access order |
| **Optional, many combinations** | `status`, price, keywords, tags | May require a specialized table, suitable index, or handling at another layer |

Having a field "in the UI" **does not mean** that field can be placed arbitrarily into `WHERE`. Cassandra is not optimized for full-table scans and arbitrary combinations of filters like a traditional relational database management system.

### Step 3 — Define sorting from real requirements

Record the complete **sort columns, direction, and tie-breaker rule**:

- "Newest" → `created_at DESC`.
- "Oldest" → `created_at ASC`.
- "Deterministic order for the same timestamp" → add `order_id` as a secondary key.
- "Arbitrary sorting by total amount, status, or name" → a time-ordered design cannot directly satisfy this; the feature and data strategy must be explicitly decided.

In Cassandra, efficient ordering relies primarily on **clustering columns within the same partition**. Therefore, "sort all orders from every customer globally by time" is a completely different problem from "sort the 20 most recent orders of one customer in a month."

### Step 4 — Record operational constraints and data scale

You cannot choose a partition key from query syntax alone. You need to know:

- How many records/partition can accumulate and how fast they grow.
- Whether there are unusually "hot" users/stores generating very high traffic.
- How much data a single read typically returns, and whether subsequent pages are fetched.
- Read/write ratio and frequency of status changes.
- Acceptable latency and tolerance for reading unconverged data across replicas/DCs.
- Whether business requires immediate consistency, conditional updates, or auditing.

An oversized partition can make reads, compaction, and repair heavy; a heavily accessed partition can create a **hot partition** even when the cluster has many nodes. Increasing RF does not automatically spread the load of *one* partition across unlimited nodes.

## 3. Building a read-pattern matrix for a real-world application

Suppose a multi-tenant sales platform has the attributes: `tenant_id`, `order_id`, `customer_id`, `created_at`, `status`, `total_amount`, and `updated_at`.

| ID | Read need | Required equality | Other filters | Order/limit | Suggested access path |
| --- | --- | --- | --- | --- | --- |
| **R01** | Customer's most recent orders in a month | `tenant_id`, `customer_id`, `bucket_month` | `created_at` range if needed | `created_at DESC, order_id DESC`; 20/page | Table by customer + month |
| **R02** | Order details by order ID | `tenant_id`, `order_id` | None | One record | Lookup table by ID |
| **R03** | Tenant's `PENDING` orders by day | `tenant_id`, `status`, `bucket_day` | Timestamp | Newest first; 50/page | List table by status + day |
| **R04** | Full history of a customer's orders across years | `tenant_id`, `customer_id` | Month range | Newest first; multi-page reads | Read multiple bounded buckets and merge results |
| **R05** | Monthly revenue report grouped by status | `tenant_id`, month | Status | Aggregation | Pre-aggregated data; consider an analytics engine |

The matrix surfaces two things early: **R01 and R03 do not share the same access key**, and **R05 is an aggregation problem** that should not by default be turned into a query scanning every order row.

Mark which patterns belong to critical access paths, which can be processed asynchronously, and which need UX changes to avoid infeasible filters.

## 4. Mapping read patterns to partition keys and clustering keys

A Cassandra table has a `PRIMARY KEY` consisting of:

- **Partition key**: determines the partition and replica group where data is stored.
- **Clustering columns**: determine row order **within the partition** and support range reads under valid conditions.

The design decision can be represented as follows:

```mermaid
flowchart TD
    A["Specific read pattern"] --> B{"Has required equality and bounded dataset?"}
    B -->|Yes| C["Choose suitable partition key"]
    B -->|No| D["Clarify UX / add read model / another query engine"]
    C --> E{"Needs ordering or range?"}
    E -->|Yes| F["Place fields into clustering columns in exact order"]
    E -->|No| G["Only key needed for direct lookup"]
    F --> H["Check partition size & load"]
    G --> H
    H --> I{"Could partition become too large or hot?"}
    I -->|Yes| J["Add bucket or adjust data splitting"]
    I -->|No| K["Verify CQL and operational criteria"]
    J --> K
```

### Case R01: orders by customer, month, newest first

Table designed directly from R01:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id uuid,
    customer_id uuid,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

In this design:

1. `(tenant_id, customer_id, bucket_month)` is a **composite partition key**. The application knows all three components when calling R01.
2. `created_at` is the primary clustering column, sorted descending to prioritize recent orders.
3. `order_id` is the next clustering column, distinguishing multiple orders with the same timestamp and providing deterministic ordering.
4. `status` and `total_amount` are display fields; they **do not naturally become efficient filter conditions**.
5. `bucket_month` bounds a customer's data per month, reducing the risk of multi-year history piling into one partition.

Suitable query:

```sql
SELECT created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 22222222-2222-2222-2222-222222222222
  AND bucket_month = '2026-11'
LIMIT 20;
```

The default order is the order declared in `CLUSTERING ORDER BY`. You can explicitly specify `ORDER BY created_at DESC, order_id DESC` when appropriate for Cassandra's ordering rules and the version in use.

If a time range within that month is needed:

```sql
SELECT created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND customer_id = 22222222-2222-2222-2222-222222222222
  AND bucket_month = '2026-11'
  AND created_at >= '2026-11-10T00:00:00Z'
  AND created_at < '2026-11-20T00:00:00Z'
LIMIT 20;
```

This is a range condition on the first clustering column after the full partition key has been specified. Pay attention to timestamp **timezones**: standardize storage time and day/month conversion in the API so orders near month boundaries are neither missed nor double-counted.

**Buckets are not a fixed formula.** If a customer places few orders, a monthly bucket may be unnecessary; if a month has millions of orders or excessive traffic, a monthly bucket can still be too wide. Use actual data distribution and traffic metrics to choose daily/monthly buckets or another strategy.

### Case R02: detail lookup by ID

R02 takes `tenant_id + order_id` as input, whereas R01 additionally needs `customer_id + bucket_month`. You cannot assume querying by `order_id` on the R01 table will locate the right partition automatically.

A more suitable read model table for R02:

```sql
CREATE TABLE orders_by_id (
    tenant_id uuid,
    order_id uuid,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Query:

```sql
SELECT customer_id, created_at, status, total_amount
FROM orders_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 33333333-3333-3333-3333-333333333333;
```

This is an example of **read-path denormalization**: the same order may appear in different tables. The application must design writes/updates for those logical copies, including retry handling, partial writes, and consistency requirements.

## 5. Identifying which filters CQL actually serves

In Cassandra, `WHERE` works most efficiently when restricting the **exact partition key** and then following valid ordering/conditions on clustering columns. Exact query validity depends on the schema, Cassandra version, and index type in use.

| Filter requirement | On table `orders_by_customer_month` | Handling approach |
| --- | --- | --- |
| Exact tenant, customer, and month | Matches partition key | Direct query |
| Month and `created_at` range in one partition | Matches first clustering column | Use valid range condition |
| Only `order_id`, without customer/month | Cannot locate partition in R01 table | Use `orders_by_id` |
| `status = 'PENDING'` across all customers | `status` is a regular column, not an R01 access path | Table by status or suitable index after evaluation |
| `total_amount > X` for all tenants | Not a good query on R01 table | Read model/analytics engine as needed |
| Free-text search on order description | Not an access path of this schema | Design dedicated search if required |

Example query to avoid with the R01 schema:

```sql
-- Does not match the partition key of orders_by_customer_month
SELECT *
FROM orders_by_customer_month
WHERE status = 'PENDING';
```

Adding `ALLOW FILTERING` just to make the query run does not turn it into a scalable solution. Cassandra may have to read/evaluate a large amount of data just to return a few records. Likewise, secondary indexes or Storage-Attached Indexes (SAI) should not be treated as automatic replacements for query-driven design: usability and performance depend on version, selectivity, cardinality, and actual workload.

### Optional filters create multiple read patterns

Suppose the UI provides:

- Filter by status: all / `PENDING` / `PAID`.
- Filter by time range.
- Sort by "newest" or "highest order value."

This is **not a single read pattern**. Common combinations must be listed separately:

| Combination | Suitability for R01 table | Decision to confirm |
| --- | --- | --- |
| Customer + month, newest | Good | Standard read pattern |
| Customer + month + time range | Good if range falls within the same bucket and follows clustering key | How to handle multiple months |
| Customer + month + status | No direct status filter path from this schema | Does filter frequency warrant a dedicated table? |
| Customer + month, sorted `total_amount DESC` | Not supported by current clustering order | Create table / sort in very small set or change UX |
| All customers in tenant, only today's `PENDING` orders | Not the same partition as R01 | Needs dedicated R03 design |

If an option is rarely used and each partition is already bounded small, the application can **read a small enough result set and filter in memory**, but row count and bandwidth limits must be explicitly documented. This approach is unsuitable when filtering across tens of thousands/millions of records or when accurate pagination over the entire dataset is required.

## 6. Designing sorting conditions from the start

Cassandra stores clustering rows in the key order defined in the schema. Therefore, the required order must be reflected in **clustering columns**, rather than waiting until writing a repository and passing an arbitrary `Sort.by(...)`.

Comparison examples:

| Desired behavior | Suggested key | Assessment |
| --- | --- | --- |
| A customer's orders by newest | `PRIMARY KEY ((tenant_id, customer_id, bucket_month), created_at, order_id)` | Good within one partition |
| A customer's orders by descending value | Needs a read model with `total_amount` as an appropriate clustering column | Not available for free from the time-ordered table |
| A store's `PENDING` orders by time | `(tenant_id, status, bucket_day)` as partition key; `created_at` as clustering | Needs an additional read model |
| All orders across multiple buckets globally sorted | No single shared partition | Must merge in order at the application layer or change the read model |

**Order within one partition differs from system-wide order.** When reading from two buckets, two customers, or two DCs, the application cannot fetch arbitrary pages and assume Cassandra has sorted them into one unified list.

### Deterministic order and tie-breaker keys

Using only `created_at` can encounter two orders with the same timestamp. Adding `order_id` to the clustering key expresses a deterministic order:

```text
2026-11-25T09:15:00Z | order_id = 9...
2026-11-25T09:15:00Z | order_id = 3...
2026-11-25T09:14:59Z | order_id = f...
```

With `created_at DESC, order_id DESC`, the two fields define the actual ordering of rows. If a screen requires "newest by update time" (`updated_at`) instead of creation time (`created_at`), treat it as a **different read pattern**: a mutable sort field affects the clustering key and the row-movement workflow on updates.

## 7. Pagination must be recorded in the read pattern

A long list often has a "Load more" button or infinite scroll. Cassandra **does not provide `OFFSET N` pagination** like many relational databases. Two common approaches:

1. **Driver paging state**: the driver provides the next page state for the same query and parameter set. This is an opaque token that must not be decoded manually; when returning it to a client, consider safe validation/wrapping and do not reuse it for another query.
2. **Cursor based on clustering key**: store the last displayed `created_at`, `order_id` pair and fetch next using a condition compatible with the schema/CQL. This approach needs careful design to avoid duplicates or missed items when data changes.

`LIMIT 20` **does not mean** the application already has a "page 2" mechanism. It only caps how many rows one query returns. Driver page size, query limit, paging state, and UI paging behavior are distinct concepts.

When gathering requirements, also ask:

- Is a previous-page button needed, or only "Load more"?
- Does the cursor need to stay valid across many minutes or after the user changes filters?
- Is a fixed snapshot required while new data is continuously inserted?
- Is it acceptable for new records to appear or order to shift between two page loads?
- Is one page allowed to merge results from multiple buckets/partitions?

**Changing filters or sort order = a new query pattern.** Do not reuse the paging state from the previous query.

### Why do buckets affect paging?

With R01, November and October data live in **two different partitions**. When a user scrolls past all November orders, the application can:

1. Exhaust the page/cursor for November.
2. Switch to the October partition.
3. Continue returning data and clearly track which bucket is being read.

If a single page must contain data from multiple buckets, the service layer needs to gather and merge results in the desired order, maintaining cursors for the necessary sources. There is no guarantee that a single `ORDER BY` on the R01 table will sort the entire history across partitions.

## 8. Closer look at R03: a different filter need may require another table

Suppose operations staff must view `PENDING` orders for a tenant by day, newest first. A dedicated read model for R03 could be:

```sql
CREATE TABLE orders_by_tenant_status_day (
    tenant_id uuid,
    status text,
    bucket_day date,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, status, bucket_day),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

Query:

```sql
SELECT created_at, order_id, customer_id, total_amount
FROM orders_by_tenant_status_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND status = 'PENDING'
  AND bucket_day = '2026-11-25'
LIMIT 50;
```

Trade-off: **`status` can change**. If an order transitions from `PENDING` to `PAID`, the row in the status-based table must be updated/moved out of the old partition according to business logic. In Cassandra, writing to different read models does not automatically form a cross-table relational transaction. Therefore, you must define the synchronization workflow and tolerance for temporarily inconsistent views.

If R03 requires "pending orders sorted by the time they entered pending status," do not use `created_at` just because it already exists: ask explicitly for the timestamp of the **status transition event** and how to maintain the read model.

## 9. From the read-pattern catalog to Spring Data Cassandra

In Spring Data Cassandra, entity mapping, repositories, and `CassandraTemplate` are ways to execute designed queries. They **do not make Cassandra support filters or orderings that the table was not designed to serve**.

Illustrative repository example for table R01 (assuming entity `OrderByCustomerMonth` and key `OrderByCustomerMonthKey` already map the schema properly):

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByCustomerMonthRepository
        extends CassandraRepository<OrderByCustomerMonth, OrderByCustomerMonthKey> {

    @Query("""
        SELECT tenant_id, customer_id, bucket_month,
               created_at, order_id, status, total_amount
        FROM orders_by_customer_month
        WHERE tenant_id = ?0
          AND customer_id = ?1
          AND bucket_month = ?2
        LIMIT 20
        """)
    List<OrderByCustomerMonth> findRecentInMonth(
        UUID tenantId,
        UUID customerId,
        String bucketMonth
    );
}
```

Here `?0`, `?1`, `?2` are positional parameters for `@Query` in Spring Data Cassandra, not user strings concatenated directly into CQL. The entity/primary-key class must declare mappings for the key components, including the composite partition key and clustering columns, appropriate for the Spring Data Cassandra version in use.

When queries need dynamic limits, criteria, or fine-grained paging control, you can use `CassandraTemplate` or the underlying driver/statements directly. Regardless of the API chosen, always verify the actual CQL statement against the designed **table + partition key + clustering order**.

### Do not let the repository API hide Cassandra's constraints

For example, a seemingly natural method like:

```java
// API idea only; does not mean the R01 schema runs efficiently:
List<OrderByCustomerMonth> findByStatusOrderByTotalAmountDesc(String status);
```

A method name does not guarantee Cassandra can execute the query on table R01: it lacks the partition key and requests sorting by a regular column. Spring Data may generate a query rejected by CQL or cause performance issues. Instead of adding `ALLOW FILTERING` to bypass the error, return to the read-pattern catalog and design the right read model.

### Put pagination/consistency details into the API contract

An R01 specification might record:

```text
Read pattern: R01
Endpoint: GET /customers/{customerId}/orders?month=2026-11
Tenant scope: derived from authenticated caller
Required filters: tenant_id, customer_id, bucket_month
Optional filter: created_at range within bucket
Sort: created_at DESC, order_id DESC
Initial result: up to 20 records
Next page: opaque cursor or driver paging state for same query
Consistency: selected according to business requirement
Query table: orders_by_customer_month
```

This contract helps the backend avoid common mistakes: forgetting tenant scope, applying a new sort order without checking the schema, returning a paging state for a different query, or reading across multiple months without a bucket-stitching mechanism.

`tenant_id` in the query key only restricts the read path; **access authorization** must still be enforced at the application layer. Do not accept an arbitrary tenant from the request and treat it as valid authorization.

## 10. Surveying consistency and read cost as well

In a distributed Cassandra cluster, each read pattern should define its required consistency level:

- Recent activity lists can sometimes tolerate newly written data not appearing immediately.
- Payment confirmation screens or critical state changes may require dedicated validation rules.
- Multi-datacenter reads with `LOCAL_QUORUM` across different DCs can still observe different values during convergence.
- If conditional updates for contention or strict guarantees are needed, consider the business model and appropriate mechanisms rather than merely increasing RF.

Costs to record separately for each read pattern:

| Metric | Why it matters |
| --- | --- |
| Number of partitions accessed | More partitions increase requests/merging in the application |
| Partition size and rows/partition | Affects storage, reads, compaction, and repair |
| Result payload size | Affects network, serialization, and memory |
| Call frequency / p95-p99 latency | Shows which read patterns need optimization first |
| Filter selectivity | Helps decide between a new table, index, or another approach |
| Update rate on replicated data | Determines cost of synchronizing multiple read models |
| Load of large tenants/customers | Helps detect hot partitions and load skew |

Decision accuracy depends on real data. Filtering across a few dozen rows is completely different from filtering across millions of rows, even if the API syntax looks identical.

## 11. Mistakes to avoid during requirements gathering

| Symptom | Why it is risky | How to fix |
| --- | --- | --- |
| "Need an `orders` table with all columns, then write queries later." | Easily leads to filters/sorts violating key structure | Start from the read-pattern catalog |
| "Every field on the screen should be filterable." | Filter combinations explode, hard to serve with one table | List truly required combinations and their frequency |
| "Need to sort by any column." | CQL ordering depends on clustering key and partition scope | Align on product-supported sort orders |
| "Just use `LIMIT` for pagination." | No mechanism to track position/cursor | Design paging state/cursor from the start |
| "Can use `ALLOW FILTERING` for every query." | Risks scanning huge amounts of data for few rows | Choose appropriate read model/index |
| "Table already has `order_id`, so ID lookup will be fast." | `order_id` might only be a clustering column without partition key | Use `orders_by_id` table |
| "Monthly bucket automatically prevents hot partitions." | Large tenants can still generate extreme load within a month | Measure cardinality and traffic, adjust bucket |
| "Data across two tables updates atomically on its own." | Denormalization requires a write strategy and consistency controls | Design update flows, retries, and reconciliation |

## 12. Exercise: building a read-pattern catalog

**Context:** A multi-tenant user notification system. Each record has `tenant_id`, `user_id`, `notification_id`, `created_at`, `is_read`, `priority`, and `title`.

Requirements:

1. Users view their **30 most recent notifications** and load subsequent pages.
2. Users toggle an **unread** filter.
3. Administrators view **high-priority notifications across the whole tenant** for the day.
4. Users search notifications whose `title` contains an arbitrary keyword.

Fill in the table:

| ID | Required conditions | Optional | Order | Limit | Separate read model needed? |
| --- | --- | --- | --- | --- | --- |
| N01 | ... | ... | ... | ... | ... |
| N02 | ... | ... | ... | ... | ... |
| N03 | ... | ... | ... | ... | ... |
| N04 | ... | ... | ... | ... | ... |

<details>
<summary>Suggested answer</summary>

- **N01**: `tenant_id + user_id + bucket`, sorted `created_at DESC, notification_id DESC`, 30/page. Can use a table by user and bucket, plus cursor/paging.
- **N02**: adds `is_read = false` to the requirement. If the filter is common and accurate pagination is needed, consider a table by user + unread + bucket; must handle state updates when marked as read.
- **N03**: `tenant_id + priority + bucket_day` as candidate partition key; `created_at` as candidate clustering column. This is a different scope from N01.
- **N04**: free-text search requires evaluating search/index capabilities based on feature needs and data volume; do not default to `ALLOW FILTERING` on the N01 table.

Without sufficient data statistics, these answers are **candidate designs**, not final decisions.

</details>

### Self-check criteria

- Did you clearly separate **always-present** filters from **optional** filters?
- Is each screen described with a deterministic order and page size?
- Did you distinguish lists within **one partition** from queries across **multiple partitions**?
- Did you identify filter/sort combinations requiring separate tables or mechanisms?
- Did you note how updated data will be handled after denormalization?
- Did you identify unknowns to clarify with product and operations teams?

## 13. Checklist template for a new feature

Before writing entities, repositories, or CQL, verify:

- [ ] Listed all important screens/APIs/background tasks that read data.
- [ ] Every read pattern has an ID, actor, tenant scope, and required equality fields.
- [ ] Distinguished optional filters, ranges, text search, and aggregations.
- [ ] Defined sort order, direction, and tie-breaker keys if needed.
- [ ] Agreed on page size, cursor/paging state, and behavior when filters change.
- [ ] Estimated record counts, storage size, and frequency for each pattern.
- [ ] Proposed candidate partition keys, clustering columns, and buckets based on read patterns.
- [ ] Identified patterns requiring denormalized tables or another query engine.
- [ ] Considered consistency levels and correctness when updating multiple read models.
- [ ] Drafted sample CQL queries to validate access paths rather than relying solely on repository method names.

**The expected outcome of this step** is a **verifiable read-pattern matrix**: each row clearly specifies filter conditions, sorting requirements, pagination approach, volume limits, and expected access path. That matrix serves as the reliable input for designing Cassandra tables, defining entity mappings, and implementing Spring Data Cassandra queries.
