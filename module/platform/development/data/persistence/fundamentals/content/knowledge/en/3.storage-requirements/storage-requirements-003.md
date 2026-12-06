# Defining Read, Write, and Access Frequency Patterns

> **Chapter:** Storage Requirements  
> **Module:** DATA_PERSISTENCE_FUNDAMENTALS  
> **Context:** When designing persistence for a Java application, you need to understand how data is read and written, how often, when, and under what latency, consistency, security, and recovery guarantees. These characteristics guide choices of data model, schema, queries, indexes, transactions, isolation, concurrency control, connection management, and performance tuning.

## 1. Why Define Access Patterns Before Designing Storage?

Two applications may both store an orders table with `id`, `customer_id`, `status`, and `created_at` yet have very different storage requirements:

- Application A mostly **reads** each customer's order history; few new orders arrive daily.
- Application B receives thousands of status-update events per minute; new orders are continuously written while history is rarely viewed.
- Application C must both accept orders during peak hours and export multi-year aggregate reports.

Looking solely at **data fields** does not tell us which indexes to build, how to paginate, where to cache, how to structure transactions, or how to size the connection pool. We must understand **access patterns** and **workload**.

A good specification should describe:

1. **What is read or written?** A single record, a subset, multiple tables, an aggregate, or a large file?
2. **How is it located?** By key, time range, status, filter predicates, sort order, or full-text search?
3. **How frequently?** Average, peak hours, multi-second bursts, and growth rate over time.
4. **How many concurrent actors?** Concurrent requests, concurrent writers on the same record, and sharing across instances.
5. **What guarantees are needed?** Latency, data freshness, atomicity, durability, recoverability, and access control.

The goal of this lesson is to **produce a quantitative workload description sufficient for design and verification**, rather than merely labeling a system "read-heavy" or "write-heavy".

## 2. Core Concepts: Requests, Logical Operations, and Resources

A **business request** is one application action served for a caller: opening an order list, viewing details, placing an order, or confirming a payment.

A **logical read operation** is one query or data retrieval requested by the application; a **logical write operation** is one insert, update, or delete under the data-access contract. A single request may generate multiple database operations.

**Physical access** is the actual work at the storage layer, such as reading data pages, traversing indexes, writing transaction logs, or syncing storage devices. You cannot infer exact physical operations solely from SQL statement counts; you must measure, inspect query plans, and understand the underlying technology.

| Unit | Meaning | Example |
| --- | --- | --- |
| **RPS** (*requests per second*) | Business requests per second | 20 order views/second |
| **QPS** (*queries per second*) | Queries/second; must specify scope and query type | 50 `SELECT` statements/second at the database |
| **Write ops/s** | Logical write operations/second | 10 `INSERT`/`UPDATE` statements/second |
| **TPS** (*transactions per second*) | Completed transactions/second as defined by the system | 5 order-creation transactions/second |
| **Latency** | Time taken for one operation to complete | p95 list query = 80 ms |
| **Concurrency** | Operations/requests in flight simultaneously | 30 requests currently executing |
| **Throughput** | Work completed per unit time | 3,000 events ingested/minute |

Do not automatically equate `RPS = QPS = TPS`. One order-detail request may execute several queries. One order-creation transaction may contain three write statements and two read statements. A single `UPDATE` statement may modify multiple data pages, multiple indexes, and the transaction log.

**Terminology note:** Many tools report "QPS" as total statements including writes; some dashboards count only read queries. When presenting metrics, explicitly write "read queries/s", "write statements/s", or the exact operation type.

## 3. Classifying Read Patterns by Retrieval and Usage

Each screen or API typically exhibits a few dominant read patterns:

| Read pattern | Example | Design consequence |
| --- | --- | --- |
| **Point lookup** | Open an order by `order_id` | Primary key or highly selective index |
| **Attribute filtering** | `PAID` orders for a customer | Composite index column order and selectivity |
| **Range query** | Orders created in the last 7 days | Index supporting time ranges; consider partitioning at scale |
| **Sorted and paginated list** | 20 most recent orders for a customer | Index matching filter/sort order; stable pagination |
| **Relational read** | Order along with line items and payment status | Joins/batching to avoid N+1 queries |
| **Aggregation** | Daily revenue or order count by status | Execution frequency, scan scope; may need summary tables or materialized views |
| **Bulk scan/export** | Export a report of 1 million orders | Batch/stream, isolated schedule, limit impact on OLTP |
| **Fresh read** | Check whether payment has been deducted | Requires consistent reads; be cautious with stale caches or lagging replicas |
| **Stale-tolerant read** | Reference product catalog | Cache or read replica may be appropriate |

A read pattern must specify both **filters** and **sort order**. Saying "read orders by customer" is incomplete if the UI actually needs "the customer's 20 most recent orders, sorted descending by timestamp and ID".

### 3.1. Fetching Only the Required Amount of Data

Compare two read approaches:

~~~sql
-- Broad and unbounded row count:
SELECT *
FROM orders
WHERE customer_id = :customerId;

-- Serving a bounded list screen:
SELECT id, status, total_minor, created_at
FROM orders
WHERE customer_id = :customerId
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

The second query states its goal clearly: select needed columns, bound row count, and enforce deterministic ordering. Both statements illustrate PostgreSQL syntax; parameters like `:customerId` represent application-bound parameters rather than literal syntax for every SQL console.

For multi-page lists, **offset pagination** grows progressively more expensive at large offsets and can shift results when new data arrives. For stably ordered streams, **keyset/cursor pagination** is often suitable:

~~~sql
SELECT id, status, total_minor, created_at
FROM orders
WHERE customer_id = :customerId
  AND (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :pageSize;
~~~

For the first page, omit the cursor condition. The tuple `(created_at, id)` breaks ties if multiple orders share the same creation timestamp. Designers must align the cursor predicate with sort direction and the policy for concurrent data changes between pages.

## 4. Classifying Write Patterns by Business Semantics

For writes, the crucial questions are **what the change means** and **what else must be protected alongside it**:

| Write pattern | Example | Details to clarify |
| --- | --- | --- |
| **Insert/append** | Create new order, record event | Frequency, unique keys, retry and duplicate handling |
| **Keyed update** | Edit address on draft order | Status preconditions, version, authorization, and conflicts |
| **Conditional increment/decrement** | Deduct inventory | Atomic update, affected row check, prevent negative quantities |
| **Multi-table write in one transaction** | Create order and line items | Commit/rollback boundary and business invariants |
| **Upsert/idempotent write** | Sync profile by identifier | Unique key and semantics when replayed |
| **Batch write/import** | Import thousands of products | Batch size, transaction bounds, per-row errors |
| **Delete/retention** | Purge expired records | Soft/hard delete, foreign keys, retention period, and audit |
| **Event-driven write** | Payment webhook or shipping event | Duplicates, out-of-order delivery, late events, reconciliation |

One request can perform **multiple writes yet remain a single transaction**. For instance, placing an order involves `INSERT orders`, multiple `INSERT order_items`, and one `UPDATE inventory`. Counting "three write operations" is only a rough initial model; actual statement counts depend on line-item counts, batching, and business logic.

### 4.1. Hot Writes on the Same Record

A table with moderate aggregate write throughput can still struggle if many requests update **one single row**. For instance, 1,000 requests/second incrementing the counter of one popular product will contend on that row.

Therefore, measure both **total write ops/s** and **key distribution of writes**. Load spread evenly across 100,000 orders behaves very differently from 100,000 requests contending on one SKU. Solutions may include conditional updates, event batching, sharded counters, or workflow redesign; evaluate accuracy and freshness requirements before applying them.

### 4.2. Steady Writes vs. Burst/Batch Writes

User-initiated order creation usually arrives continuously and is latency-sensitive. Data import jobs might push 100,000 rows in one batch; batching improves throughput, but oversized batches prolong transactions, hold locks longer, and consume heavy resources.

Two write patterns can have the same **daily row count** yet require different memory limits, timeouts, batch sizes, connection pool settings, and schedules.

## 5. Access Frequency Must Be Described by Time Windows

Saying "100,000 reads per day" only gives total volume, not the **peak load** the system must survive. If all reads occur within 10 minutes, requirements differ completely from an even 24-hour distribution.

Collect or estimate:

- **Daily volume** per use case as a starting point for capacity and cost.
- **Per-minute/per-hour averages** to identify peak hours and quiet periods.
- **Short-window peaks**, such as 1 second, 10 seconds, or 1 minute; note that the measurement window itself affects peak numbers.
- **Bursts and exceptional events:** flash sales, marketing campaigns, cron jobs, imports, retry storms.
- **Seasonality and growth:** days of week, month-end, year-end, new customer acquisition, accumulated data.
- **Read/write mix** by API and by storage target; a service may be read-heavy overall while one specific table is write-heavy.

Average rate calculations:

~~~text
average requests/s = total requests / seconds in observation period

read queries/s ≈ sum across use cases:
                 use-case requests/s × read queries/request

write statements/s ≈ sum across use cases:
                     use-case requests/s × write statements/request
~~~

For one day, the denominator is `86,400 seconds`. These formulas estimate **logical statements**, not physical I/O, index maintenance, WAL, replication, or cache hits.

### 5.1. Quantitative Example: Order API

Suppose the team measures or estimates the following workload. These are **illustrative figures**, not measurements from a live system:

| Use case | Requests/day | Reads/request | Writes/request | Peak requests/s |
| --- | ---: | ---: | ---: | ---: |
| List orders by customer | 120,000 | 1 | 0 | 12 |
| View order details | 60,000 | 2 | 0 | 8 |
| Create order | 12,000 | 2 | 3 | 3 |
| Receive payment notification | 12,000 | 1 | 2 | 5 |
| **Total requests** | **204,000** | — | — | **28*** |

\*`28 requests/s` assumes **peaks occur simultaneously** to establish a conservative load scenario. In practice, align peaks within the same time window rather than blindly summing peaks from different hours.

Calculations:

~~~text
Average requests:
204,000 / 86,400 ≈ 2.36 requests/s

Read queries/day:
120,000×1 + 60,000×2 + 12,000×2 + 12,000×1
= 276,000 read queries/day ≈ 3.19 queries/s average

Write statements/day:
12,000×3 + 12,000×2
= 60,000 write statements/day ≈ 0.69 statements/s average

If peaks coincide:
Read queries/s = 12×1 + 8×2 + 3×2 + 5×1 = 39
Write statements/s = 3×3 + 5×2 = 19
~~~

From this we see:

1. Average read/write ratio is roughly `276,000 : 60,000 = 4.6 : 1`.
2. When peaks coincide, the statement read/write ratio drops to roughly `39 : 19 = 2.1 : 1`. The workload can become noticeably more write-intensive at peak.
3. Average load is only `2.36 requests/s` while the peak scenario is `28 requests/s`. Designing only for averages underestimates demand.
4. A single payment request can impose greater load than a list view because it triggers multiple writes, locks, transaction logs, and uniqueness checks.

If line items per order grow from 1 to 20, the "three write statements per order" assumption may no longer hold. Measure statement or row counts by **distribution**, not a single constant.

## 6. Read-Heavy vs. Write-Heavy: Look Beyond Aggregate Ratios

Read/write ratio is a useful signal, but insufficient on its own to pick a design. Ask further:

| Question | Why does it matter? |
| --- | --- |
| Read from **which tables**, by key or range? | Determines indexes and record organization |
| Write to **which rows**, concentrated on one key? | Determines contention and concurrency strategy |
| Must reads see the latest writes? | Determines whether replicas/caches and consistency policies apply |
| Can writes be retried/duplicated? | Determines unique keys, idempotency, and retry handling |
| How large is the returned payload? | Determines I/O, bandwidth, and application memory cost |
| Do writes trigger many indexes/logs/replicas? | Determines write amplification and throughput limits |
| Is traffic batch-oriented or bursty? | Determines queues, rate limits, and schedule isolation |

For instance, a system with `95%` reads can still bottleneck on write locks if every write updates one hot row. Conversely, an append-only event writer can sustain high write throughput when appending sequentially without multi-record locks.

### 6.1. Data Distribution Is Also a Requirement

Counting total stored records does not reveal **skew**. One customer with 2 million orders while others have a few produces a different workload than 2 million orders spread evenly across hundreds of thousands of customers.

Measure records per key, top N hot keys, query share hitting large customers, unusually large records, and potential **noisy neighbors** in multi-tenant systems. These details expose indexes or partitions that look fine on average data yet fail in real scenarios.

## 7. Data Volume: Access Frequency Tied to Growth Rate

When defining storage requirements, separate:

- **Current record count:** dataset size that queries traverse or indexes manage.
- **New records/day:** data generation rate.
- **Record size:** attributes, metadata, and child rows.
- **Retention period:** days/years retained; deletion or archival policies.
- **Copy count:** replicas, backups, standby environments, and deployment regions.

For example, generating `12,000 orders/day` where an order plus its line items averages `1.5 KiB` of raw data yields:

~~~text
12,000 orders/day × 1.5 KiB/order = 18,000 KiB/day
                                  ≈ 17.6 MiB/day
After 365 days: ≈ 6.3 GiB raw data/year
~~~

This is only a **rough estimate**. The database also holds indexes, page metadata, free space, transaction logs, update history, replicas, and backups. Under MVCC, updates can also leave old row versions awaiting cleanup. Do not use raw payload size alone to provision disk capacity.

**Reading one year of data** can slow down even if QPS stays flat. Account for accumulated volume, rows scanned, and query behavior over time.

## 8. Latency and Priority per Access Pattern

Two operations can share the same QPS yet require different speeds:

- When viewing order details, users expect low, predictable response times.
- When exporting a monthly report, longer execution is acceptable if run asynchronously with progress tracking.
- When confirming payment, **correctness and deterministic write outcomes** can matter more than shaving a few milliseconds.

Define targets per flow:

| Flow | Illustrative target for discussion | Purpose |
| --- | --- | --- |
| Read order by key | p95 app-to-DB query under 50 ms | Fast interactive UX |
| List 20 orders | p95 under 100 ms | Control tail latency and pagination |
| Create order with transaction | p95 under 200 ms | Balance latency and atomicity |
| Monthly report | Complete within 10 minutes | Separate batch work from interactive requests |

**These numbers are hypothetical examples**, not mandatory standards. Real SLOs must specify the layer measured (SQL only, repository, API, or end-to-end), measurement window, error rate, concurrency, and test conditions.

Tracking **p50, p95, and p99** alongside throughput and error rate is far more informative than averages alone: a handful of very slow requests can degrade UX despite a healthy average.

### 8.1. Estimating In-Flight Requests

For a relatively stable system, Little's Law provides an estimate:

~~~text
Average in-flight requests ≈ throughput (requests/s)
                           × average processing time (seconds)
~~~

If during a steady interval throughput is `28 requests/s` with average processing time `0.2 s`, average concurrent requests are roughly `5.6`. This number is **not** the required database connection count: a request may spend time on business logic, network, cache, or only part of its lifetime holding a DB connection.

Do not substitute p95 for average processing time in Little's Law. Near saturation, queueing grows and steady-state assumptions break down.

## 9. Turning Access Patterns into Schema, Queries, and Indexes

Suppose a PostgreSQL orders table has these columns:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    created_at TIMESTAMPTZ NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

Two main read patterns:

1. **View details:** `SELECT ... WHERE id = :orderId`. The primary key already provides an index for ID lookups in most RDBMSs.
2. **List by customer and time:** `WHERE customer_id = ... ORDER BY created_at DESC, id DESC LIMIT ...`. Consider a composite index:

~~~sql
CREATE INDEX idx_orders_customer_recent
    ON orders (customer_id, created_at DESC, id DESC);
~~~

With an equality predicate on `customer_id` and matching sort order, this index can support the list query well. However:

- **Do not index every column "just in case"**: every index adds storage and overhead to inserts, updates, and deletes.
- **Do not optimize purely from read/write ratio**: inspect which queries are slow, their frequency, rows scanned, and actual selectivity.
- **Do not assume one index solves all queries**: adding `WHERE status = ...` or changing sort order can alter the execution plan.
- **Do not rely on a single run timing**: warm caches, table size, concurrency, and planner statistics all affect latency.

Use `EXPLAIN` to inspect plans, and `EXPLAIN (ANALYZE, BUFFERS)` to measure execution in a safe environment with representative data. **ANALYZE actually executes the statement**, so exercise extra caution with write statements and production load.

### 9.1. How Write Patterns Interact with Indexes

Suppose the application frequently updates `status`. An index including `status` must be maintained whenever status changes, increasing write cost. If queries filtering by status are rare, that index may not pay for itself.

Conversely, if a background job polls every minute for the "oldest pending order", write down the exact query. In PostgreSQL, a *partial index* can target only pending rows, provided the predicate matches the query exactly and is verified against real data and load.

## 10. Java: Expressing Bounded Read Patterns in a Repository

A repository serving **the 20 most recent orders per customer** should accept explicit parameters rather than returning the whole table for the service to filter.

Java 17+ example using JDBC and `DataSource`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import javax.sql.DataSource;

record OrderSummary(
        UUID id,
        String status,
        long totalMinor,
        OffsetDateTime createdAt) {}

final class OrderQueries {
    private final DataSource dataSource;

    OrderQueries(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<OrderSummary> latestByCustomer(long customerId, int requestedLimit)
            throws SQLException {
        if (customerId <= 0 || requestedLimit <= 0) {
            throw new IllegalArgumentException("Invalid query parameters");
        }
        int limit = Math.min(requestedLimit, 100);

        String sql = """
            SELECT id, status, total_minor, created_at
            FROM orders
            WHERE customer_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, customerId);
            statement.setInt(2, limit);

            try (ResultSet rs = statement.executeQuery()) {
                List<OrderSummary> result = new ArrayList<>();
                while (rs.next()) {
                    result.add(new OrderSummary(
                            rs.getObject("id", UUID.class),
                            rs.getString("status"),
                            rs.getLong("total_minor"),
                            rs.getObject("created_at", OffsetDateTime.class)));
                }
                return result;
            }
        }
    }
}
~~~

This illustrates a workload-aware repository contract:

- **One clear use case:** fetch the latest list for a customer.
- **Parameterized query:** never concatenate raw input into SQL.
- **Bounded results:** prevents accidentally returning millions of rows.
- **Minimal column projection:** reduces network traffic and object allocation.
- **Resource management:** `try-with-resources` closes `ResultSet`, statement, and connection.

This is a first-page query example, not a full pagination API. To support subsequent pages, add a stable cursor as in Section 3.1. Production systems must also verify the caller is authorized to read `customerId` and configure appropriate timeouts, pooling, and tracing.

### 10.1. Avoiding N+1 Queries

Suppose opening a list of 20 orders runs one query for the 20 orders and 20 additional queries for each order's line items. One request executes **21 queries**, invalidating the "1 query/request" estimate.

If the API needs line items, consider controlled joins, batching by `order_id` set, or a dedicated query. Joining one-to-many relationships multiplies returned rows, so measure total payload and pagination semantics. **Access maps must track actual executed queries**, not just endpoint call counts.

## 11. Write Path: Transactions, Contention, and Freshness

Example of deducting inventory under concurrent orders:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :quantity
WHERE product_id = :productId
  AND available_qty >= :quantity;
~~~

The application must verify that updated row count equals 1; otherwise handle out-of-stock or missing product. If order creation and inventory deduction must succeed as one business unit, wrap both in an appropriate transaction.

The heavier and more concentrated writes are on the same record, the more critical lock waits and deadlock risk become. In requirements, specify:

- **Which operations belong to each transaction**, expected row counts, and transaction duration.
- **Which locks may contend**, concurrent write rates on the same key, and lost-update risks.
- **Required isolation and consistency level**; never assume default transaction settings prevent every anomaly.
- **Retry rules:** which errors are retryable, whether idempotency keys exist, and duplicate-effect risks.
- **When success is reported:** after commit or after enqueueing, as each offers different guarantees.

If the application returns "order created" before durable persistence finishes, document this explicitly in the API contract. An asynchronous workflow may return "accepted for processing" sooner, provided status tracking and recovery mechanisms exist.

## 12. Caches, Replicas, and Batching: Guided by Access Patterns

### 12.1. When Is Caching Appropriate?

Caching works well for **repeated reads of the same data**, expensive computations, or infrequently changing data. For example, short-lived caching of a product catalog can reduce database read queries.

Before introducing a cache, answer:

1. How stale can the data be?
2. When source data is written, how is the cache updated or invalidated?
3. Could many concurrent requests read a newly expired key simultaneously (*cache stampede*)?
4. What are the real cache hit/miss ratios, RAM cost, and eviction churn from infrequent keys?
5. If the cache is lost, can the application fall back to the durable source?

Never assume "adding a cache cuts DB QPS by 90%" without knowing **key distribution** and **hit ratio**. Caching also complicates consistency requirements.

### 12.2. When Are Read Replicas Appropriate?

Read replicas can offload primary read traffic when some requests tolerate data **slightly behind the primary**. However, replicas experience replication lag. If a user just completed payment and immediately reloads order details, reading from a lagging replica may show an outdated status.

Flows needing **read-after-write** or feeding critical write decisions should be routed under an appropriate consistency policy (such as reading from the primary or ensuring a minimum replicated version). Replicas do not fix poor queries or missing indexes.

### 12.3. When Are Batching and Queues Appropriate?

Report exports, bulk imports, aggregations, and data enrichment can be queued or batched to avoid competing with real-time APIs.

When sizing batches, measure throughput, memory, commit latency, locks, log volume, and checkpoint recovery. Queues absorb bursts by design, yet if producers consistently outpace consumers, backlogs still grow; set bounds and scaling plans.

## 13. Measuring and Verifying Workloads on Live Systems

If a system already exists, start from **measurements**. Otherwise, start with explicit estimates and update them once real traffic arrives.

| Metric group | Examples to collect | Helps detect |
| --- | --- | --- |
| API/use case | RPS, p95/p99, error rate per endpoint | Critical paths, abnormal spikes |
| Repository/SQL | Queries/request, query duration, rows returned | N+1, redundant queries, or over-fetching |
| Database | Slow queries, query plans, rows scanned vs. returned | Missing indexes, poor index choice, full scans |
| Connections | Pool active/idle/wait counts, connection wait time | Pool exhaustion or transactions held open too long |
| Transactions | TPS, rollbacks, deadlocks, lock wait time | Contention, conflicts, retries |
| Resources | CPU, RAM, disk IOPS/throughput, network, logs | Infrastructure limits and write amplification |
| Cache/replica | Hit ratio, evictions, replication lag | Stale reads, cache misses, lagging replicas |
| Data | Row counts, growth, key distribution, top hot keys | Load skew, runaway table/index growth |

In Java, instrument metrics at controllers, services, repositories, and connection pools; in the database, use engine-specific query observability tools. Distributed tracing links an incoming request to the actual SQL statements executed. **Never log raw sensitive values, tokens, or PII-bearing query parameters** solely for performance profiling.

### 13.1. Step-by-Step Verification Workflow

1. **List use cases** and build a "request → queries/transactions → tables/keys" map.
2. **Attach frequencies:** average, p95/p99 latency, peak windows, and error rates per use case.
3. **Use representative data** for row counts, row sizes, and customer/key skew.
4. **Inspect slow queries** and execution plans; measure rows scanned, payload returned, and index impact.
5. **Run mixed load tests** matching actual read/write ratios and same-key contention.
6. **Test spikes, batches, and failures**, such as mass cache misses, transient disconnects, or retries.
7. **Compare results against targets**, then refine the design or workload assumptions.

Testing 1,000 isolated read queries does not represent peak hours if production simultaneously executes write transactions, inventory updates, and aggregation jobs.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Designing from registered user counts instead of real traffic | Severe over- or under-estimation | Measure requests and active-user behavior |
| Counting only requests/day | Fails to predict per-second/per-minute peaks | Build time-of-day profiles and burst scenarios |
| Assuming one request equals one query | Misses N+1 and multi-table writes | Count real queries and transactions per use case |
| Summing non-simultaneous peaks without stating assumptions | Unrealistic load scenarios | Separate conservative concurrent peaks from observed peaks |
| Using average latency for SLAs | Hides slow tail requests | Track p95/p99 and error rates |
| Indexing every column | Wastes disk, slows writes | Tie indexes to specific queries; measure before/after |
| Adding cache blindly on read-heavy labels | Stale data or low hit ratios | Specify freshness requirements; measure hit/miss |
| Ignoring key distribution | One hot row bottlenecks writes | Monitor hot keys and contention |
| Treating cache/replica as latest state | Business decisions made on stale data | Define read-after-write and proper read routing |
| Letting batch jobs contend unboundedly with APIs | Long locks, degraded p99 | Bound batch sizes, rate-limit, and schedule |
| Retrying all writes on timeout without stable IDs | Duplicate orders or payments | Implement idempotency and commit verification |

## 15. Practice: Building an Access Profile for a Feature

Select an "order history and order placement" feature in a Java application. Fill out the template below for **each use case**:

| Descriptor field | Value to fill in |
| --- | --- |
| Use case/API | Example: `GET /customers/me/orders` |
| Access type | Point lookup / range / list / aggregate / insert / update / batch |
| Filter, sort, result size | Example: by `customer_id`, newest first, 20 rows/page |
| Read queries and write statements/request | Measured or explicitly assumed |
| Requests/day and windowed peak | Example: 120,000/day, peak 12 requests/s over 1 minute |
| Key and data distribution | Orders/customer, largest customer |
| Performance target | Example: repository p95, API p99, error rate |
| Correctness requirements | Freshness, transactions, constraints, idempotency |
| Failure behavior | Timeout, retry, outcome verification, user messaging |
| Observability | Counters, histograms, query plans, pool metrics |

### Exercise 1: Computing Logical Load

An API receives `4,800 requests/minute` during a 10-minute peak. Each request runs 3 `SELECT` statements and 1 `UPDATE` statement.

Calculate requests/s, read queries/s, and write statements/s assuming every request issues the same statements.

**Hint:** `4,800 / 60 = 80 requests/s`; `80 × 3 = 240 read queries/s`; `80 × 1 = 80 write statements/s`. These are logical statement rates, not physical I/O counts.

### Exercise 2: Write Contention

One product has only 1 unit left, yet many customers try to buy it simultaneously. Overall workload is only 10 write statements/s, but most updates target the same `product_id`. Explain why total write ops/s is insufficient and propose how to protect inventory.

**Hint:** This is a **hot key** with lost-update/oversell risk. Use conditional updates, check affected row counts, keep order creation and inventory deduction in one transaction, and measure lock wait times.

### Exercise 3: Choosing Where to Read After Write

The application commits `PAID` status on the primary, then immediately redirects the customer to the order details page. The read replica lags by 2 seconds. Explain why `SUBMITTED` might still appear and propose an appropriate read policy.

**Hint:** The replica has not applied the change yet. If the screen requires read-after-write, route reads to the primary or use a consistency mechanism that meets the requirement.

### Exercise 4: Query-Targeted Indexes

Two queries are executed:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE customer_id = :id
ORDER BY created_at DESC, id DESC
LIMIT 20;

SELECT COUNT(*)
FROM orders
WHERE status = 'PAID'
  AND created_at >= :fromTime;
~~~

Explain why an index on `(customer_id, created_at DESC, id DESC)` fits the first query, yet is unlikely to be ideal for the second. List what measurements are needed before adding another index.

**Hint:** The second query does not filter on `customer_id`; measure status/time selectivity, row counts, query frequency, and write overhead before deciding.

## 16. Pre-Signoff Storage Requirements Checklist

- [ ] Listed all key read/write use cases and the tables/keys they touch.
- [ ] Exactly specified filter predicates, sort orders, pagination, and rows/bytes per read.
- [ ] Identified write types, affected row counts, transaction boundaries, and retry exposure.
- [ ] Captured requests/day, average load, clearly windowed peaks, and growth rates.
- [ ] Distinguished RPS, read queries/s, write statements/s, TPS, and physical I/O.
- [ ] Measured or estimated hot-key distribution, concurrency levels, and lock hold times.
- [ ] Set p95/p99 targets, error rates, consistency levels, and per-flow read-after-write needs.
- [ ] Calculated raw data size, history, indexes, replicas, and retention periods.
- [ ] Tied every proposed index, cache, replica, and batch mechanism to verifiable access patterns and assumptions.
- [ ] Defined metrics, tracing, and mixed-load tests for post-deployment validation.

## 17. Key Takeaway

**Read and write patterns describe how the system uses data; access frequency tells you at what scale it must perform that work.** Both pieces of information belong together. A simple query can become a bottleneck at hundreds of calls per second; an infrequent write can still cause severe corruption if updated incorrectly under contention.

In `DATA_PERSISTENCE_FUNDAMENTALS`, starting from the workload lets learners design Java persistence boundaries on verifiable evidence: **choose schemas and indexes from real queries**, **use transactions and concurrency control for critical writes**, **design caches and replicas around freshness requirements**, and **measure recoverability, cost, and performance as data grows**. A good workload profile is updated continuously with live operational metrics throughout the system's lifecycle.
