# Measuring on Representative Data and Database Systems for Production Deployment in JPA

A JPA query running quickly on a laptop with 200 records **is insufficient proof** that it will stay fast once deployed to a system holding millions of orders, multiple tenants, dozens of concurrent connections, and a different database engine. Performance tuning is not just flipping `LAZY` to `JOIN FETCH`, adding `@BatchSize`, or timing a single repository call. You must measure on a combination of **data – schema – DBMS – infrastructure – traffic load** sufficiently representative of where the application will run.

For instance, take a JPQL query:

```java
List<SalesOrder> orders = em.createQuery(
    """
    select o
    from SalesOrder o
    where o.tenantId = :tenant
      and o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    SalesOrder.class
)
.setParameter("tenant", authorizedTenant)
.setParameter("status", OrderStatus.PAID)
.setMaxResults(50)
.getResultList();
```

On a test database with 100 Orders and no indexes, it may return in a few milliseconds. On production PostgreSQL with 10 million Orders, millions of rows for one "hot" tenant, heavy concentrations of `PAID` status, different collations, long-lived churned tables, and hundreds of concurrent requests, runtime can spike dramatically. Conversely, **a sequential scan on a tiny table is not necessarily "slow"**: adding an index solely after spotting `Seq Scan` can slow writes without speeding up reads.

To make trustworthy engineering decisions, answer:

1. **What is being measured?** A single `SELECT`, an endpoint doing DTO mapping, or an entire Order-creation transaction?
2. **Do dataset size and distribution mirror reality?** Row counts, child/parent ratios, tenant skew, null percentages, `UPDATE`/`DELETE` churn?
3. **Does the DBMS match the deployment target?** Engine, major version, dialect, extensions, indexes, optimizer statistics, isolation, and settings?
4. **Are operational conditions realistic?** Cold/warm caches, connection pool, network latency, concurrency, background jobs?
5. **Are results repeatable?** Fixed seed data, consistent queries/parameters, warmup, baselines, monitoring, and variance reporting?
6. **Is correctness verified?** A fast query missing rows, breaking page order, or leaking cross-tenant data fails optimization.

> **Principle:** A JPA benchmark has value when it reflects **production workload** closely enough while remaining **reproducible and able to isolate causes**. A production-grade DBMS with tiny toy data still misleads; huge data on a completely different database engine can likewise yield wrong conclusions.

This lesson belongs to the **Performance** chapter of *Data Persistence Relational Access ORM JPA*. It focuses on designing evidence-based measurements rather than running risky benchmarks against production or tuning commands just for flattering numbers.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish isolated microbenchmarks, integration performance tests, load tests, and production observability.
2. Identify the **representativeness** axes: DB engine/version, schema, data, load, topology, and configuration.
3. Explain why H2/SQLite or empty databases cannot prove PostgreSQL/MySQL/Oracle/SQL Server performance.
4. Generate test datasets with realistic scale, distributions, hot keys, tenants, and relationships.
5. Use real migrations and DB statistics to mirror production schemas and query planners.
6. Measure p50/p95/p99 latency, throughput, error rates, SQL counts, pool wait, row counts, CPU, and memory.
7. Separate cold cache, warm cache, L1/L2/query cache, DB buffer cache, and JIT warmup.
8. Interpret `EXPLAIN`/`EXPLAIN ANALYZE` properly: plans, estimates, actual rows, and `BUFFERS`.
9. Use Testcontainers or standardized staging DBs to validate SQL and JPA runtime behavior.
10. Benchmark N+1 queries, collection fetches, projections, pagination, batch inserts/updates, and transaction contention.
11. Design A/B experiments with baselines, controlled variables, sample counts, and repeated runs.
12. Write regression tests with sensible thresholds uncoupled from shared CI timing jitter.
13. Document results in reproducible, decision-ready engineering reports.
14. Avoid unauthorized copies of sensitive production personal data in benchmark fixtures.

## 2. What Does "Representative of the Deployment Environment" Mean?

Representativeness is not one single metric. It spans at least **five axes**:

| Axis | Must Reflect | Common Mismatch |
|---|---|---|
| **Database** | Engine, major version, dialect, extensions, collation, isolation, planner settings | Testing on H2 then deploying to PostgreSQL |
| **Schema** | Tables, column types, indexes, FK/UNIQUE/CHECK constraints, partitions, migrations | Auto-DDL creates tables in tests while prod misses indexes |
| **Data** | Row counts, key distributions, NULL ratios, child cardinality, tenant skew, historical data | Seeding 3 Orders with 1 Line each |
| **Workload** | Query mix, parameters, concurrency, hot endpoints, background jobs | Running one sequential `SELECT` alone |
| **Infrastructure** | CPU/RAM, disk latency, IOPS, network RTT, pool size, replicas, contention | PostgreSQL on localhost with zero RTT or concurrent writes |

Measurements need not clone every byte of production. Yet you must **know which axes match**, which diverge, and **how far conclusions may generalize**.

### 2.1. Example of Two Incomparable Benchmarks

```text
Benchmark A:
  H2 in-memory
  1,000 orders
  1 HTTP thread
  Hibernate provider
  all data cached

Benchmark B:
  PostgreSQL server
  10,000,000 orders
  100 HTTP threads
  10 DB connections
  network latency + background writes
```

If A takes 3 ms and B takes 45 ms, you cannot conclude "PostgreSQL is 15× slower than H2." Too many variables changed at once.

### 2.2. Representativeness Depends on the Question

If you only ask **whether JPQL syntax executes cleanly on PostgreSQL**, PostgreSQL Testcontainers with minimal rows suffices. If you claim **offset pagination at page 100,000 achieves p95 under 200 ms**, you need huge data, indexes/planner statistics, hot/cold profiles, and realistic concurrency.

### 2.3. Aim for Trustworthy Decisions, Not Identical Hardware Clones

An effective experiment answers: "Under workloads mirroring our hot search endpoint, DTO projection cuts p95 and DB CPU while keeping pagination intact." It need not replicate an entire payment ecosystem, provided query-affecting factors remain faithful.

---

## 3. Four Levels of Performance Verification

| Level | Focus | Use When |
|---|---|---|
| **Microbenchmark** | Tiny transformation, JVM/code path speed | Measuring pure Java mapper/converter CPU cost |
| **JPA/DB integration test** | Mappings, SQL, constraints, plans against target DB | Checking N+1, indexes, batching, pagination, dialect |
| **Load/soak test** | Concurrency, tail percentiles, saturation, sustained stability | Tuning API hot paths, pools, GC, lock contention |
| **Production observability** | Real users, real data, real infrastructure | Regression alerting, prioritizing fixes, incident triage |

### 3.1. Never Use Microbenchmarks for End-to-End Transaction Conclusions

Measuring a Java mapper with JMH compares mappers well. Yet it omits TCP round trips, SQL planners, pool waits, locks, and commit overhead. **JMH does not turn a snippet into a production database workload.**

### 3.2. Never Substitute Load Tests for Correctness Tests

An endpoint reaching high throughput by dropping a tenant predicate or returning 10 out of 50 Orders is **broken**. Performance checks must accompany or follow functional and transactional correctness tests.

### 3.3. Never Rely Solely on Production Telemetry for Root Cause

Dashboards show p99 rising without automatically distinguishing missing indexes from N+1 or lock waits. Reproducible experiments confirm hypotheses.

### 3.4. Do Not Copy Production Datasets onto Laptops by Default

When PII, secrets, or sensitive data exist, use policy-approved sanitized/anonymized snapshots or synthetic generators matching aggregate statistics.

---

## 4. Set Clear Goals Before Measuring

A vague request:

> "OrderRepository is slow—optimize it."

Should become:

> "On a 50-Order list page for a high-volume tenant, running our target PostgreSQL version at 40 concurrent users with comparable cache hit ratios, the endpoint must return exact authorized data with p95 under the agreed budget."

### 4.1. Types of Targets

- **Latency:** p50/p95/p99 for `GET /orders`, through serialized DTO response.
- **Throughput:** completed requests or business operations per second.
- **Resource use:** database CPU, I/O, memory, network, connection pool wait.
- **Correctness:** exact rows and tenant isolation.
- **Stability:** latency and error rates remain bounded over soak runs.
- **Cost:** DB connections, transfer volume, and provisioned capacity.

### 4.2. SLOs and Benchmark Thresholds Differ

An SLO is an operational service commitment. Test thresholds serve as early laboratory signals. Without matching load and topology, CI hitting 50 ms does not promise production p95 is 50 ms.

### 4.3. A Hypothesis Template

```text
Hypothesis:
  Replacing Order entities + lazy Customer with a DTO projection
  cuts queries from roughly 1+N down to 1 query per page.

Held constant:
  PostgreSQL version, dataset snapshot, query filters,
  page size, pool size, concurrency, warmup procedure.

Measured:
  SELECT count, rows, endpoint p50/p95/p99,
  database CPU, and transferred bytes.

Success criteria:
  Same 50 Orders, same sort order and values;
  no cross-tenant leakage;
  fewer round trips without p95 regression.
```

---

## 5. Representative Data: Volume Is Necessary Yet Insufficient

A dataset with **many rows** still misleads if distributions fail to reflect production.

Example:

```text
Production:
  8,000,000 Orders
    400,000 Customers
 32,000,000 OrderLines
      2,000 tenants
  Top 10 tenants drive 60% of traffic
  20% of Orders in NEW/PAID
  1% of Orders exceed 80 Lines

Synthetic test:
  8,000,000 Orders
  8,000,000 Customers (1 per Order)
  8,000,000 OrderLines (1 per Order)
  uniformly spread across 2,000 tenants
  50% PAID
```

Same 8 million Orders, yet **join cardinality, index selectivity, cache reuse, and skew diverge completely**.

### 5.1. Statistics to Gather Before Seeding

- Row counts per table.
- Rows by tenant, status, and time window.
- Distinct foreign-key counts.
- Percentiles of Lines per Order (p50, p95, max).
- NULL, blank, and soft-deleted percentages.
- Recent vs. historical data proportions.
- Special values or "hot keys."
- Update/Delete/Insert ratios.
- Filter combinations frequent in `WHERE` clauses.

### 5.2. Maintain at Least Three Dataset Tiers

| Tier | Purpose | Example |
|---|---|---|
| Small deterministic | Fast correctness tests | 100 Orders covering edge cases |
| Medium integration | Catch N+1 and query-plan surprises | 100,000 Orders, 400,000 Lines |
| Representative perf | Measure scale and production-like load | Millions of Orders per target stats |

Exact counts are illustrative. Smaller products may never hit millions of rows. **Representative** means matching the scale your system actually serves, not blindly chasing "10 million rows everywhere."

### 5.3. Include Valid "Ugly" Data

Avoid seeding only neat uniform rows:

- Very long names near column limits.
- Customers with 0, 1, 50, or 500 Orders.
- Orders with 0 or hundreds of Lines per domain rules.
- Multiple Orders sharing exact timestamps.
- Repeated foreign keys creating hot spots.
- Interleaved old and recent timestamps.
- Soft-deleted records if supported.
- Giant tenants dwarfing average tenants.

These shapes govern query plans, join row counts, sorting, and caches.

---

## 6. How Data Distribution Drives the Query Planner

Optimizers pick plans from cardinality estimates:

- How many rows match `tenant_id = ?`?
- What fraction of rows have `status = PAID`?
- How selective is the index filter?
- How much does joining `OrderLine` multiply rows?
- Does sorting require large buffers or disk spills?

### 6.1. Uniform Distributions Produce False Confidence

If 1,000 tenants hold equal Order counts, `tenant_id = :id` always looks like 0.1% of the table. When a hot tenant holds 15% in production, planners can flip to entirely different scan/join strategies for that tenant.

### 6.2. Correlated Columns

`tenant_id` and `order_status` often correlate: one tenant has 90% `PAID`, another 5% `PAID`. Never assume two filter predicates are statistically independent.

### 6.3. Time Distributions

Real data clusters heavily around recent weeks, seasonal peaks, and retention cutoffs. Testing time-window queries over uniformly distributed 10-year data behaves differently from a system where 80% of traffic hits the last 90 days.

### 6.4. Test Varied Parameter Classes

Never test only `tenant='small-test'`. Include representative sets:

- Small tenant.
- Medium tenant.
- Large/hot tenant.
- Rare status.
- Common status.
- Narrow and wide date ranges.
- Highly selective vs. very common search terms.
- Page 1 and deep pages.

### 6.5. Query Plan Parameter Sensitivity

Prepared statements can use cached generic or custom plans depending on driver, config, and DB. A plan ideal for tiny tenants can cripple hot tenants. Test across parameter classes rather than one key.

---

## 7. Representative DBMS: What Should You Test Against?

Suppose production runs PostgreSQL. Usual preference order:

1. Matching PostgreSQL major version and identical extensions.
2. Isolated PostgreSQL matching target config and dialect closely.
3. PostgreSQL Testcontainers for CI integration tests.
4. H2/HSQLDB only for unit/smoke checks independent of planner/dialect.
5. Mocked `EntityManager` only for service control-flow unit tests, never SQL performance.

### 7.1. H2 Is Not Miniature PostgreSQL

H2 has its own optimizer, type system, locking, indexing, collations, sequences, and transaction semantics. H2 compatibility modes help SQL syntax parse, **never replicating PostgreSQL's planner or performance**.

### 7.2. Version Drift Within the Same Engine Still Carries Risk

Major upgrades alter planner heuristics, index options, statistics tracking, parallel queries, and defaults. For critical benchmarks, pin exact target engine versions and images.

### 7.3. Dialects Must Match

Hibernate's SQL dialect dictates generated pagination, functions, generated keys, and locking clauses. Inferring PostgreSQL plans from Hibernate + H2 dialect output is invalid.

### 7.4. Extensions and Collations

If production uses `pg_trgm`, full-text indexes, ICU collations, or custom operators, tests missing them produce unrelated query plans.

### 7.5. Embedded SQLite Has Legitimate Uses

Useful for local/offline tools or apps genuinely deploying SQLite in production. It only misleads when substituted silently for another server DBMS without noting limits.

---

## 8. Schemas Must Match Production Faithfully

Representative data on the wrong schema still invalidates results.

Check:

- Column types and lengths.
- Nullability, defaults, and check constraints.
- PK, FK, and `UNIQUE` constraints.
- Single-column and composite indexes.
- Partial and functional indexes.
- Partitioning and partition keys.
- Materialized views and triggers if queries touch them.
- Generated columns.
- Tablespaces and storage settings when relevant.
- Table statistics, index bloat, and vacuum state when influential.

### 8.1. Migrations Are the Authoritative Schema Source

Instead of letting Hibernate `create-drop` invent test tables diverging from production, execute deployment migrations:

```text
Fresh database
   |
   v
Flyway / Liquibase migrations
   |
   v
Seed representative dataset
   |
   v
ANALYZE / update planner statistics
   |
   v
Run integration/performance scenarios
```

### 8.2. `ddl-auto=validate` Does Not Replace Migrations

Hibernate `validate` catches basic column/table mismatches yet ignores partial index predicates, statistics, collations, and physical storage layouts.

### 8.3. Indexes Must Reflect Reality

Example:

```sql
CREATE INDEX idx_order_tenant_status_created
ON sales_order (
    tenant_id,
    order_status,
    created_at DESC,
    order_id DESC
);
```

An index accelerating list reads adds `INSERT`/`UPDATE`/`DELETE` overhead. Never add indexes solely from a read-only benchmark; measure mixed read/write load.

### 8.4. Partial Indexes Must Match Business Predicates

PostgreSQL example:

```sql
CREATE INDEX idx_active_order_lookup
ON sales_order (tenant_id, created_at DESC)
WHERE deleted_at IS NULL;
```

If queries omit matching predicates or soft-delete rules vary, the index won't match. Partial indexes are database-specific and belong in migrations.

---

## 9. Example JPA Model Used in Measurements

Order entity:

```java
package com.example.shop.persistence;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;

@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "total_amount", precision = 16, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    protected SalesOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public Customer getCustomer() { return customer; }
    public Instant getCreatedAt() { return createdAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public List<OrderLine> getLines() { return lines; }
}
```

Customer and OrderLine:

```java
@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @Column(name = "customer_id")
    private Long id;

    @Column(name = "customer_name")
    private String name;

    protected Customer() {}

    public String getName() { return name; }
}

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @Column(name = "line_id")
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public int getQuantity() { return quantity; }
}
```

Enum:

```java
public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

This model serves read/query benchmarking; organize imports and repository/service layers per project conventions. Assigned IDs simplify reproducible SQL seeding; production may use `@GeneratedValue` per design.

---

## 10. Reproducible Synthetic Datasets

For clean baseline vs. candidate comparisons, datasets must not shift randomly across runs.

### 10.1. Use Fixed Seeds

Pseudocode example:

```text
randomSeed = 20261115

for orderId from 1 to 1_000_000:
    tenantId = sampleTenantFromSkewedDistribution()
    customerId = sampleCustomer()
    status = sampleStatusConditionalOnTenant()
    createdAt = sampleTimeDistribution()
    lineCount = sampleLinesPerOrder()
    write Order and lines
```

Pin generator specifications, seeds, and dataset versions so runs reproduce identically.

### 10.2. Seed by Business Segments

A realistic dataset might break down as:

| Segment | Illustrative Share | Profile |
|---|---:|---|
| Small tenants | 60% of tenants | Few Orders each |
| Medium tenants | 35% of tenants | Moderate data |
| Large tenants | 5% of tenants | Hold majority of Orders |
| Small Orders | 75% of Orders | 1–3 Lines |
| Medium Orders | 20% of Orders | 4–20 Lines |
| Large Orders | 5% of Orders | 21–100+ Lines |

**These figures are illustrative**, not default e-commerce distributions. Substitute distributions aggregated/anonymized from your target system.

### 10.3. Avoid Seeding via One Giant JPA Transaction When Measuring Reads

Use batched JDBC/SQL imports, split transactions, or bulk loaders. Isolate seeding from benchmark timing so fixture `INSERT`s never pollute read measurements.

### 10.4. Seeding with PostgreSQL `generate_series`

PostgreSQL-specific example:

```sql
-- Assumes sales_order and customers tables exist
-- with matching Customer IDs seeded beforehand; illustrative only.
INSERT INTO sales_order (
    order_id,
    tenant_id,
    customer_id,
    order_status,
    total_amount,
    created_at,
    row_version
)
SELECT
    i,
    CASE
        WHEN i % 10 < 6 THEN 'tenant-hot'
        ELSE 'tenant-' || ((i % 100) + 1)::text
    END,
    ((i % 100000) + 1),
    CASE
        WHEN i % 10 < 2 THEN 'PAID'
        WHEN i % 10 < 7 THEN 'SHIPPED'
        ELSE 'NEW'
    END,
    (i % 10000)::numeric / 100,
    TIMESTAMP '2026-01-01'
        + (i % 300) * INTERVAL '1 day',
    0
FROM generate_series(1, 1000000) AS g(i);
```

This SQL **runs only once matching Customers/FKs and column types exist**. Its modulo pattern is artificial and overly regular; use it as a technical demo rather than claiming full representativeness. Real benchmarks need controlled statistical distributions, correlations, and domain constraints.

### 10.5. Verify Seeded Datasets via Aggregate Queries

```sql
SELECT count(*) FROM sales_order;

SELECT tenant_id, count(*)
FROM sales_order
GROUP BY tenant_id
ORDER BY count(*) DESC
LIMIT 10;

SELECT order_status, count(*)
FROM sales_order
GROUP BY order_status;

SELECT min(created_at), max(created_at)
FROM sales_order;
```

Do not just check "`INSERT` succeeded"; verify the dataset produced the exact skew and shape intended.

---

## 11. Child/Parent Cardinality Statistics

N+1 queries and fetch joins depend heavily on relationship cardinality.

PostgreSQL example:

```sql
WITH line_counts AS (
    SELECT order_id, count(*) AS line_count
    FROM order_line
    GROUP BY order_id
)
SELECT
    min(line_count) AS min_lines,
    percentile_cont(0.5)
        WITHIN GROUP (ORDER BY line_count) AS p50_lines,
    percentile_cont(0.95)
        WITHIN GROUP (ORDER BY line_count) AS p95_lines,
    max(line_count) AS max_lines
FROM line_counts;
```

### 11.1. Watch Out for Orders Without Lines

The query above covers only Orders having at least one Line. If domain rules allow zero-line Orders, `LEFT JOIN` from `sales_order` when calculating full distributions.

### 11.2. Why Does p95 Matter More Than Average?

If the average Order has 4 Lines while 1% of Orders hold 2,000 Lines, detail fetch graphs trigger sharp memory spikes on tail requests. Averages hide tail distributions.

### 11.3. Multiple Collections

If an Order holds 30 Lines and 20 Payments, fetching both concurrently can multiply ~600 SQL rows per Order before filtering. Benchmarks with 1 child per collection miss Cartesian explosions.

### 11.4. Check Distinct Key Counts

100 Orders sharing 1 Customer behave very differently from 100 Orders pointing to 100 distinct Customers. L1 caches mask N+1 in the first case; test both.

---

## 12. Planner Statistics: Big Data Without `ANALYZE` Still Misleads

PostgreSQL and similar DBs rely on statistics for selectivity/cardinality estimates. After bulk seeding or migrations:

```sql
ANALYZE sales_order;
ANALYZE order_line;
ANALYZE customer;
```

### 12.1. Stale or Missing Stats Produce Unrepresentative Plans

Bulk-loading a table without updating stats causes optimizers to misestimate row counts and pick bad join or index strategies.

### 12.2. Production Stats Can Also Lag

If production experiences heavy churn, autovacuum/analyze schedules affect live plans. Benchmarks on freshly analyzed tables reflect **a healthy state**, without modeling stale stats or bloat unless intentionally simulated.

### 12.3. `ANALYZE` Does Not Create Indexes

It updates statistics without changing schema. Missing indexes still stay missing.

### 12.4. Caution with `VACUUM FULL`/`REINDEX`

These maintenance operations carry heavy locks and cost. Never run them blindly on production to "boost benchmarks." Follow controlled maintenance procedures and permissions.

---

## 13. Testcontainers: Using Production-Like Engines in Integration Tests

When production runs PostgreSQL, Testcontainers spins up temporary PostgreSQL instances for tests instead of H2.

Spring Boot / JUnit 5 example (illustrative of current library APIs):

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
class OrderQueryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry
    ) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Test
    void loadsExpectedOrders() {
        // Seed and assert result correctness using
        // the database/provider setup under test.
    }
}
```

### 13.1. Image Versions in Examples Are Not Production Recommendations

`postgres:16` simply illustrates pinning the major version. In real projects, pick images matching production versions, pinning digests/minor versions per policy.

### 13.2. Testcontainers Tests Compatibility Better Than H2

It catches PostgreSQL syntax, JSON, sequences, collations, locking, indexes, and dialect behaviors that H2 fails to emulate.

### 13.3. Local Containers Do Not Represent Production Capacity

Laptop/CI PostgreSQL containers differ from production in CPU, RAM, network, and storage. They excel for **integration behavior and relative comparisons**, never proving production p99 SLAs alone.

### 13.4. Run Real Migrations

Avoid `ddl-auto=create` constructing test schemas differing from production if you want plan fidelity. Execute migrations, seed, and validate the schema.

### 13.5. CI Time Budgets

Loading 10 million rows on every commit slows CI pipelines excessively. Keep fast integration tests on PRs while running large representative performance suites on scheduled or release pipelines.

---

## 14. Never Claim "Production-Identical" When It Isn't

Reports should disclose transparently:

```text
Database:
  PostgreSQL 16.x, Testcontainers
  same major version as staging, different hardware

Schema:
  Flyway migrations V1..V42

Data:
  1.2m Orders, 5.8m Lines
  anonymized distribution estimates from production

Runtime:
  Java 21, Hibernate version X
  pool max 20

Workload:
  read-only list endpoints
  10 and 50 concurrent virtual users

Limitations:
  local network, no read replica,
  no background jobs, no production bloat
```

An honest report stating exact limits carries far more weight than claiming "100% production-like benchmark" with zero reproducible metadata.

---

## 15. Cache Layers to Control During Measurements

```text
HTTP/request cache
       |
       v
Application memoization / Redis
       |
       v
JPA L1 persistence context
       |
       v
JPA L2 entity cache / provider query cache
       |
       v
JDBC/driver prepared statement caches
       |
       v
Database shared buffers / OS page cache
       |
       v
Disk / remote storage
```

### 15.1. L1 Cache

Inside a single `EntityManager`, loading `Product#42` a second time skips SQL. Running 1,000 repository calls inside **one long-lived EM** mostly measures L1 cache hits rather than the database.

### 15.2. L2 Cache

Hibernate and other providers can cache entities across persistence contexts. Warm L2 speeds reference lookups, though not all tables are cacheable. Reports must specify L2 state (on/off/hit ratio).

### 15.3. Query Cache

Some providers offer query-result caching with proprietary invalidation semantics. Query cache hits dramatically alter repeated JPQL timings. Never assume query caching is standard JPA default behavior.

### 15.4. Database Buffer Cache

PostgreSQL shared buffers and OS page caches make repeated `SELECT`s faster than disk-cold reads. Resetting database OS caches safely and consistently on shared servers is rarely practical.

### 15.5. App Caches Differ from JPA Caches

If an endpoint reads from Redis, it may skip JPA completely. That benchmarks the endpoint cache rather than the JPA query path; keep scenarios distinct.

---

## 16. Cold vs. Warm: Specify Exact Conditions

"Cold cache" can mean multiple layers:

- Fresh `EntityManager` (cold L1).
- Evicted L2 regions.
- Empty application cache.
- Unbuffered database pages.
- Un-JIT-warmed JVM.
- Unopened JDBC pool connections.

Never state "cold" without naming **which layer is cold**.

### 16.1. Two Sensible Scenarios

**Cold L1, warm DB:** Every operation opens a new `EntityManager`/transaction while the DB stays warmed. Reflects steady-state web endpoints hitting an active database.

**Warm L2 reference data:** Each request gets its own EM while Customer/Product L2 hit rates remain high. Reflects hot reference tables, requiring cache-invalidation correctness checks.

### 16.2. Never Drop OS Caches on Shared Databases

Commands dropping OS caches or restarting DBs for cold runs disrupt other users. Use dedicated isolated environments and approved procedures when cold-storage benchmarks are needed.

### 16.3. Measure Both Cold and Warm When Relevant

If an optimization shines only once caches warm while crawling post-deploy or post-restart, capture both to plan startup/traffic ramp safety.

### 16.4. Document Cache State Explicitly

For example: "new EntityManager per request; Hibernate L2 disabled; DB warm after 10-minute warmup." Far clearer than "cache off."

---

## 17. JVM and Connection Pool Warmup

A freshly started Java app behaves differently from one running for 10 minutes due to:

- JIT compilation.
- Classloading.
- Lazy bean initialization.
- JDBC connection establishment.
- Prepared-statement initialization.
- HikariCP pool ramp-up.
- L2/app cache warmup.
- Database plan/buffer warmup.

### 17.1. Measure Post-Warmup

A sensible protocol:

```text
Start application + database
Verify schema/data
Warmup: 5–10 minutes under target workload
Measure: fixed window
Cooldown / record metrics
Repeat: several independent runs
```

Durations are examples, not universal standards. Verify metrics stabilize before starting measurement windows.

### 17.2. Do Not Ignore Cold-Start Entirely

Startup latency, first-request latency, and cache-fill storms sometimes carry strict SLOs. Track them as **separate metrics** rather than mixing them into steady-state distributions.

### 17.3. Avoid Reusing Pooled Connections Unnaturally

A micro-loop holding one transaction/connection hides pool-acquisition contention faced by real incoming requests.

### 17.4. Connection Pool Size Is an Independent Variable

If 200 concurrent HTTP requests hit a Hikari pool capped at 10, most wait on connections. Raising pool size does not always boost throughput: too many concurrent DB queries can saturate the database. Measure both pool wait and DB saturation.

---

## 18. Measuring the Right Scope: End-to-End vs. JDBC vs. Database Execution

A request spans multiple stages:

```text
HTTP request enters
   |
   +-- Authentication/authorization
   +-- Application mapping/validation
   +-- Wait for JDBC connection
   +-- SQL execution + network round trip
   +-- Hydrate entities/proxies
   +-- Lazy association SQL (maybe many)
   +-- DTO mapping
   +-- JSON serialization
   +-- Commit/read-only transaction cleanup
   v
HTTP response delivered
```

Corresponding measurements:

| Metric | Where Measured | Purpose |
|---|---|---|
| HTTP latency | Request/response boundary | User-perceived latency |
| Service method latency | Application span | Business/service overhead |
| JDBC span latency | `DataSource` instrumentation | SQL + network + driver |
| Database execution time | DB statistics/`EXPLAIN` | Pure DB server cost |
| Connection acquire wait | Pool metrics | Pool contention |
| JPA hydration/allocation | Profiling/tracing | ORM materialization cost |
| SQL count | Hibernate `Statistics`/JDBC proxy | N+1, lazy loads |
| Rows returned/processed | DB plans/JDBC profiling | Join amplification |

### 18.1. A 5 ms DB Query Does Not Mean a 5 ms API

20 SQL queries × network RTT compound latency even when every query runs in < 1 ms on the DB server. Localhost benchmarks mask N+1 severity.

### 18.2. SQL Count Is Not Latency

One fetch join transferring 1 million duplicated rows can run slower than 5 bounded queries. Measure rows, bytes, and Java hydration.

### 18.3. Percentiles Need Sufficient Samples

p99 over 20 requests is noise. Gather enough samples for target load/stability and report sample count, window length, and variance/confidence.

### 18.4. Separate Successes from Errors and Timeouts

An endpoint showing low p95 because 20% of requests failed/timed out early is broken. Report latency alongside throughput and error/timeout rates.

---

## 19. p50, p95, p99, and Latency Distributions

Suppose 1,000 requests mostly finish fast with a slow tail:

```text
p50 = 20 ms
p95 = 90 ms
p99 = 400 ms
max = 2,000 ms
```

Numbers are illustrative.

### 19.1. Why Averages Mislead

If 990 requests finish in 10 ms and 10 take 1,000 ms, the mean hides severe delays suffered by a noticeable slice of users.

### 19.2. Tail Latency and Databases

p99 reacts to:

- GC pauses.
- Connection pool waits.
- Database lock waits.
- Occasional poor query plans.
- Large Orders holding many Lines.
- Disk cache misses.
- Network jitter.
- Background batch jobs.

### 19.3. Inspect Histograms and Time Series

A single aggregated p95 hides whether latency stayed flat or spiked hourly. Track time-series latency alongside throughput.

### 19.4. Avoid Coordinated Omission

Closed-loop load generators that wait for each reply before issuing the next request miss stall intervals, underreporting latency. Use arrival-rate/open-loop generators when simulating continuous incoming traffic.

---

## 20. Concurrency: Why Sequential Single-User Tests Are Insufficient

A `SELECT` running fast for 1 user can slow drastically at 100 users due to:

- Queued connection pool waits.
- DB CPU/IO saturation.
- Contention on indexes, pages, and locks.
- Transaction isolation and row locks.
- Shared buffer churn.
- Checkpoints/WAL pressure.
- Concurrent background writes.
- JPA L2/query cache contention.

### 20.1. Picking Load Levels

```text
  1 concurrent user  -> Baseline latency
 10 users            -> Light load
 40 users            -> Expected steady load
100 users            -> Peak estimate
200 users            -> Stress (beyond normal)
```

These numbers illustrate stepping load; base yours on observed arrival rates and traffic distributions.

### 20.2. Concurrency vs. Throughput

**Concurrency** counts simultaneous in-flight operations. **Throughput** counts operations completed per second. Beyond saturation, raising concurrency stalls throughput while inflating latency.

### 20.3. Test Realistic Operation Mixes

Example traffic mix:

```text
70% GET /orders list
15% GET /orders/{id} detail
10% POST /orders
 5% PATCH /orders/{id}
```

These weights are illustrative. Testing read lists alone hides write contention and index-maintenance overhead present in real workloads.

### 20.4. Account for Background Jobs

Nightly cleanups, bulk imports, or report exports can contend with hot endpoints. When present in production, run mixed-load scenarios incorporating controlled background load.

---

## 21. Even Identical DBMS Versions Differ Across Infrastructure

A PostgreSQL container on a laptop diverges from a managed PostgreSQL cluster in:

- CPU count, clock, and throttling.
- RAM, `shared_buffers`, and `work_mem`.
- SSD/NVMe/EBS/network storage characteristics.
- IOPS and throughput caps.
- App ↔ DB network RTT.
- Backup, checkpoint, and autovacuum interference.
- Read replicas and replication lag.
- Max connection caps.
- Parallel query settings.
- DB parameter groups.

### 21.1. Relative Comparisons vs. Absolute SLAs

Seeing query A beat query B on CI Testcontainers gives valid signal **within that environment**. Never project CI timings directly into production p99 guarantees.

### 21.2. Validating Production SLOs

Use staging/perf environments matching production CPU, storage, network, topology, dataset scale, and traffic profiles. Document any remaining deltas.

### 21.3. Network RTT Multiplies N+1

With 3 ms RTT per query, 50 secondary `SELECT`s add over 150 ms in sequential round-trip time alone in a hypothetical scenario—showing why localhost benchmarks hide N+1.

### 21.4. Never Run Destructive Load Tests on Production DBs

Heavy load tests risk customer outages, locks, storage spikes, and cost. Use isolated perf DBs; any production canary/load verification requires explicit approval, guardrails, and rollback budgets.

---

## 22. `EXPLAIN`: Inspecting How the DB Plans SQL

Providers ultimately translate JPQL into SQL. Check **actual generated SQL** with representative bind parameters and query shapes.

PostgreSQL example:

```sql
EXPLAIN
SELECT
    o.order_id,
    o.created_at,
    o.total_amount
FROM sales_order o
WHERE o.tenant_id = 'tenant-hot'
  AND o.order_status = 'PAID'
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 50;
```

### 22.1. Common Plan Nodes

| Plan Node | General Meaning |
|---|---|
| `Seq Scan` | Sequential table/partition scan |
| `Index Scan` | Traverse index then fetch heap rows |
| `Index Only Scan` | Reads columns from index, though visibility checks may hit heap |
| `Bitmap Index/Heap Scan` | Collect row locations then scan matching heap blocks |
| `Nested Loop` | Iterates inner input per outer row |
| `Hash Join` | Builds/probes hash table on join keys |
| `Merge Join` | Joins pre-sorted inputs |
| `Sort` | Sorts rows |
| `Aggregate`/`HashAggregate` | Computes `COUNT`/`SUM`/`GROUP BY` |
| `Gather` | Combines parallel worker results |

### 22.2. `Seq Scan` Is Not Automatically Bad

Reading 80% of a table or scanning tiny tables favors sequential scans over random index lookups.

### 22.3. `Index Scan` Is Not Automatically Optimal

An index lookup matching 1 million rows with heavy random heap fetches can perform worse than alternatives. Never stop analyzing upon seeing "Index Scan."

### 22.4. Plans Depend on Exact Executed SQL

Exact column lists, predicates, joins, `ORDER BY`, `LIMIT`, parameter casts, and index expressions decide plans. Hand-typed SQL "similar" to ORM output can choose differently.

---

## 23. `EXPLAIN ANALYZE BUFFERS`: Estimates vs. Actuals

PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    o.order_id,
    o.total_amount,
    o.created_at
FROM sales_order o
WHERE o.tenant_id = 'tenant-hot'
  AND o.order_status = 'PAID'
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 50;
```

### 23.1. `EXPLAIN` vs. `EXPLAIN ANALYZE`

- `EXPLAIN` displays planned execution without executing the query the way `ANALYZE` runs it.
- `EXPLAIN ANALYZE` **actually executes the statement** to collect real row counts and timings.

**Critical warning:** On `INSERT`/`UPDATE`/`DELETE`, `EXPLAIN ANALYZE` mutates data. Run it only in controlled test environments or properly rolled-back transactions, keeping in mind triggers and external effects might not unwind cleanly.

### 23.2. What to Read

- Estimated costs/rows.
- Actual times/rows.
- Loop counts.
- Buffer hits/reads.
- Rows removed by filter.
- Sort methods and memory/disk spills.
- Join strategies.
- Parallel worker counts.
- Planning vs. execution time.

### 23.3. Huge Gaps Between Estimated and Actual Rows

If the plan estimates 50 rows yet encounters 500,000 rows, join and index choices will be wrong. Check statistics, parameter skew, correlations, and indexes.

### 23.4. What Does `BUFFERS` Show?

`shared hit`, `shared read`, and related buffer counters reveal relative memory vs. disk reads. High buffer hits do not mean zero cost: CPU, locks, and network still consume time.

### 23.5. `EXPLAIN ANALYZE` Excludes Full API Latency

It times DB SQL execution only, omitting JDBC network round trips, JPA hydration, DTO serialization, pool waits, and external calls.

---

## 24. Query Planners and Bind Parameters

Application code:

```java
.setParameter("tenant", tenant)
.setParameter("status", OrderStatus.PAID)
```

Generated SQL typically binds parameters rather than inlining literals. Drivers/servers use prepared statements, plan caches, and selectivity-aware planning.

### 24.1. Do Not Compare the Wrong SQL Form

A manual `EXPLAIN` inlining `'tenant-small'` does not prove what a prepared query plan does for `'tenant-hot'`.

### 24.2. Parameter Distribution Matters

Benchmark across all representative tenant, status, and date-range classes. If timings diverge dramatically by parameter, never report a single average.

### 24.3. Dynamic `IN` Lists

`WHERE id IN (:ids)` with 10 IDs differs from 10,000 IDs in bind counts, plan shapes, and serialization overhead; test with real page/chunk sizes.

### 24.4. Pagination Parameter Values

`LIMIT 50 OFFSET 0` differs sharply from `LIMIT 50 OFFSET 500000`. Test page 1 and deep pages; evaluate keyset pagination where business rules permit.

---

## 25. Benchmarking N+1 on Sufficiently Diverse Data

A naive check:

```java
List<SalesOrder> orders = repository.findTop50();

for (SalesOrder order : orders) {
    String customerName =
        order.getCustomer().getName();
}
```

### 25.1. Datasets Easily Hide N+1

50 Orders sharing 1 Customer → L1 loads Customer once. Benchmarks need 50 Orders referencing 50 distinct Customers in a cold L1 context to expose query growth.

### 25.2. Baseline and Candidates

**Baseline:** Root entity query + lazy Customer access in loop.

**Candidate A:** JPQL `JOIN FETCH o.customer`.

**Candidate B:** DTO projection `select new OrderRow(o.id, c.name, ...)`.

Measure:

- SQL `SELECT` count.
- Rows transferred.
- Entity/DTO allocations.
- API p95.
- DB CPU.
- Exact correctness of all 50 rows.

### 25.3. Query Count Is Only One Dimension

Candidate A cuts 51 SQLs to 1 yet materializes 50 Order + 50 Customer entities. Candidate B avoids managing 100 entities by hydrating DTOs directly. Read-only lists usually favor B; domain write workflows may favor A.

### 25.4. Test Both Cold and Warm Scenarios

Warm L2 can reduce the baseline's lazy Customer queries. Uncached keys or newly onboarded customers still expose the N+1 pattern.

---

## 26. Benchmarking Collection Fetch Joins and Row Explosion

Suppose 50 Orders average 20 Lines/Order:

```text
Root query:
  50 Order rows

Fetch join Lines:
  about 1,000 joined rows

Fetch join Lines + Payments:
  potentially thousands of rows, depending on cardinality.
```

### 26.1. Measure SQL Row Counts Too

One single query transferring 1,000 Order+Line joined rows duplicates parent Order columns repeatedly, inflating network transfer and hydration despite cutting SQL count.

### 26.2. Watch for Nested Lazy Loads

If reading `Product.name` per Line triggers lazy Product loads, nested N+1 persists. Verify subgraphs or dedicated Line+Product queries.

### 26.3. Compare Against Two-Phase Reads

An alternative:

1. Page 50 Order IDs.
2. Fetch Orders + to-one Customer.
3. Fetch Lines + Products for those page IDs.

Three bounded queries often outperform one giant multi-collection join.

### 26.4. Watch Pagination Correctness

Collection fetch joins + `setMaxResults` risk in-memory provider pagination or failures. Assert Order counts, complete Lines, exact page order, and where `LIMIT` executes in SQL.

---

## 27. Benchmarking Offset vs. Keyset Pagination

JPQL offset:

```java
query
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize);
```

Keyset ordered by `createdAt DESC, id DESC`:

```jpql
select o.id
from SalesOrder o
where o.tenantId = :tenant
  and (
      o.createdAt < :cursorTime
      or (
          o.createdAt = :cursorTime
          and o.id < :cursorId
      )
  )
order by o.createdAt desc, o.id desc
```

### 27.1. Vary Depth

```text
Page 0
Page 100
Page 10,000
Page 100,000
```

Only depths actually present in the dataset carry meaning; never test page 100 on a tiny table and declare "offset is fast."

### 27.2. Ensure Comparable Semantics

Keyset/cursors cannot jump arbitrarily to page index N without cursor state—two UX contracts differ. Compare fairly within aligned goals.

### 27.3. Needs Matching Ordered Indexes

PostgreSQL example:

```sql
CREATE INDEX idx_order_tenant_created_id
ON sales_order(
    tenant_id,
    created_at DESC,
    order_id DESC
);
```

Having the index does not guarantee the planner selects an index scan; verify actual selectivity and plans.

### 27.4. Concurrent Writes Affect Paging Results

Inserts/deletes between page requests shift offsets causing duplicates/skips; keysets also carry nuances if sort keys mutate. Test correctness and define snapshot/cursor rules.

---

## 28. Benchmarking `COUNT` and Aggregate Queries

Returning `Page<Order>` often executes both a list query **and** a total count query. On huge tables, `COUNT(*)` can cost more than fetching the page itself.

### 28.1. Do Not Time Only the List Query

Measure the full repository method/endpoint:

- Root data `SELECT`.
- Count `SELECT` if total count is required.
- Entity/DTO mapping.
- Any nested lazy loads.

### 28.2. When UX Needs Only "Has Next Page"

Consider `Slice` or fetching `pageSize + 1` rows to detect a next page without running full `COUNT(*)` where feasible.

### 28.3. Per-Parent Aggregates in a Loop

Wrong:

```java
for (SalesOrder order : orders) {
    long lines = repository.countLines(order.getId());
}
```

Produces 1+N queries. Optimize via:

```jpql
select l.order.id, count(l)
from OrderLine l
where l.order.id in :orderIds
group by l.order.id
```

Benchmark both on 50/100 Orders with realistic Line distributions.

### 28.4. Aggregate Queries Can Burn DB CPU

Grouping across millions of child rows is not automatically cheap. Evaluate indexes, partition pruning, or maintained read-model summaries with clear consistency rules.

---

## 29. Benchmarking `INSERT` and Batching

Creating 10,000 child entities depends on:

- Generated ID strategy.
- JDBC batching.
- Flush frequency.
- Persistence context size.
- Cascades.
- Index maintenance.
- FK/`UNIQUE` checks.
- WAL/disk durability.
- Transaction boundaries.

### 29.1. Hibernate JDBC Batch Size

Example extension properties:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

Behavior is Hibernate-specific and varies by provider, dialect, ID strategy, and SQL shape.

### 29.2. `IDENTITY` Can Limit Insert Batching

With database-generated `IDENTITY`, providers often need the key immediately at `INSERT`, limiting JDBC batching. Compare against `SEQUENCE` only when both key designs are valid—never change production ID generators solely for nicer benchmark scores.

### 29.3. Batching Does Not Mean Per-Batch Commits

`hibernate.jdbc.batch_size=50` groups JDBC operations; it does not commit every 50 rows. Transaction boundaries are separate.

### 29.4. Test Varied Transaction Sizes

```text
100 entities per transaction
1,000 entities per transaction
10,000 entities per transaction
```

Measure memory, flush latency, transaction duration, throughput, and rollback cost. Overly large transactions hold locks, bloat contexts, and complicate recovery.

### 29.5. Chunked Flush/Clear

In batch jobs:

```java
for (int i = 0; i < items.size(); i++) {
    em.persist(items.get(i));

    if ((i + 1) % 50 == 0) {
        em.flush();
        em.clear();
    }
}
em.flush();
```

Illustrative pattern. `clear` detaches the entire context, affecting associations and pending work; verify domain flows carefully. `flush` never commits and exceptions still roll back.

---

## 30. Benchmarking `UPDATE`, Dirty Checking, and `@Version`

Mutating 1,000 Orders behaves differently from bulk SQL `UPDATE`.

### 30.1. Managed Entity Loop

```java
for (Long id : ids) {
    SalesOrder o = em.find(SalesOrder.class, id);
    o.changeStatus(OrderStatus.SHIPPED);
}
em.flush();
```

Can generate N `SELECT`s + N `UPDATE`s (depending on context, cache, and batching). `changeStatus` is an illustrative domain method.

### 30.2. Bulk JPQL Update

```java
int changed = em.createQuery(
    """
    update SalesOrder o
    set o.status = :next
    where o.tenantId = :tenant
      and o.status = :current
    """
)
.setParameter("next", OrderStatus.SHIPPED)
.setParameter("tenant", tenant)
.setParameter("current", OrderStatus.PAID)
.executeUpdate();
```

Bulk `UPDATE` cuts SQL statements yet bypasses entity lifecycle callbacks, automatic version checks, and dirty checking per bulk DML semantics. **Never compare raw throughput unless both preserve required business contracts.**

### 30.3. Versioning and Callbacks Gate Measurements

If managed updates trigger validation/listeners and `@Version` checks while bulk updates skip them, the two are not equivalent. Establish requirements first.

### 30.4. Measure Contention

When concurrent transactions update hot Orders/Products, lock waits and optimistic conflict rates can outweigh SQL planning costs.

---

## 31. Transaction Isolation and Locking Affect Measurements

Databases implement isolation levels differently; single-transaction benchmarks miss contention completely.

### 31.1. `READ COMMITTED`

Reads may see newly committed data between statements; fits many APIs without guaranteeing whole-use-case repeatable snapshots.

### 31.2. `REPEATABLE READ` / `SNAPSHOT` Behaviors

Protects snapshot reads per DB semantics yet does not replace business uniqueness or lock designs. Benchmark your real engine/version instead of generalizing isolation names.

### 31.3. `SERIALIZABLE`

Can elevate abort/retry rates under contention. Measure **successful business transaction latency including retries**, not just single attempt times.

### 31.4. Optimistic Locking

Test competing transactions updating the same `@Version` entity, tracking conflict rates and client retries. Discarding failures to report only fast successes gives overly rosy metrics.

### 31.5. Pessimistic Locking

`PESSIMISTIC_WRITE` induces queueing and lock waits. Benchmark hot keys under realistic contention rather than distinct keys if production contends.

---

## 32. Connection Pools and Database Capacity

Suppose:

```text
HTTP concurrency = 100
Hikari maximumPoolSize = 10
PostgreSQL available connections = 50
```

When 100 concurrent requests need JDBC connections, most queue for one of the 10 pool slots even when SQL runs in milliseconds.

### 32.1. Pool Metrics to Collect

- Active connections.
- Idle connections.
- Pending threads / connection waits.
- Connection acquire latency.
- Connection timeout counts.
- DB active sessions/locks.
- DB CPU/I/O saturation.

### 32.2. Larger Pools Are Not Automatically Better

If DB CPU is already 100%, jumping from 10 to 100 active queries amplifies contention and cache churn, hurting p99.

### 32.3. Transaction Duration Is Linked

Holding connections open during remote HTTP calls or file streaming starves pools. Investigate transaction hold times before raising pool size.

### 32.4. Vary One Parameter at a Time

Hold dataset, query, and load fixed while stepping `maximumPoolSize` across 10, 20, and 40. Never alter pool, indexes, JVM heap, and SQL simultaneously and claim one single cause.

---

## 33. Impact of Query Shapes with JSON/LOBs and Wide Columns

Suppose an entity maps:

```text
Order.id
Order.status
Order.totalAmount
Order.largeJsonDocument
Order.binaryAttachment
```

If a list endpoint needs only id/status/total while an entity query eagerly fetches wide columns, network and hydration costs balloon.

### 33.1. DTO Projection

```jpql
select new com.example.api.OrderRow(
    o.id, o.status, o.totalAmount
)
from SalesOrder o
where o.tenantId = :tenant
```

Selecting only required columns skips transferring giant unused payloads.

### 33.2. `@Basic(fetch=LAZY)` on Basic Fields Is Not Guaranteed Everywhere

Lazy basic attributes commonly require bytecode enhancement and provider support; never assume the annotation automatically defers large fields on every runtime.

### 33.3. Measure Row Width

Two queries returning 50 rows behave completely differently when one transfers 50 × 1 KB vs. 50 × 100 KB.

### 33.4. Watch Out for N+1 on LOB Access

Loading root rows and invoking a LOB getter per row triggers costly secondary loads. Design DTO/read models to fit needs.

---

## 34. Transaction Size, GC, and ORM Hydration

JPA tracks entity states in the persistence context. Reading 100,000 entities via one `getResultList()` piles managed instances and collections into memory.

### 34.1. Measure More Than Database Latency

The DB server may emit rows quickly while the JVM spends substantial CPU and heap building entities, proxies, snapshots, and collections.

### 34.2. Track

- Pre/post heap utilization.
- Allocation rate.
- GC pause p95/p99.
- Managed entity counts.
- Persistence-context clear/detach cadence.
- Response serialization memory.
- Batch/chunk buffer footprints.

### 34.3. Use DTO Streams/Chunks for Large Exports

For huge read-only exports, combine projections, provider/driver streaming or chunk APIs, keyset pagination, and bounded transactions. Never hydrate full entity graphs unless updating them.

### 34.4. Streaming Does Not Auto-Release Resources

Open ResultSets/streams hold JDBC connections and transactions active. Ensure deterministic closing, backpressure, and failure/retry testing.

---

## 35. Benchmark Scenario with Testcontainers and Spring

A disciplined sequence:

```text
 1. Start PostgreSQL container matching target major version.
 2. Apply migrations.
 3. Seed representative dataset with pinned seed.
 4. Run ANALYZE and verify indexes.
 5. Boot app with pinned Hibernate/Spring settings.
 6. Warm up queries, pool, and JVM.
 7. Run baseline scenario at fixed concurrency.
 8. Record metrics and query plans.
 9. Reset state if needed (or use immutable dataset snapshot).
10. Run candidate on identical workload.
11. Repeat runs and report variance.
12. Assert correctness and compare distributions.
```

### 35.1. Never Measure While Still Seeding

Seeding creates WAL churn and perturbs caches/stats. For steady-state read benchmarks, let the DB settle and run `ANALYZE` beforehand.

### 35.2. Avoid Heavy Debug SQL Logging Under Load Tests

Logging every SQL string and parameter skews CPU/disk timings. Use sampled tracing or aggregate metrics under load, checking SQL counts separately in integration tests.

### 35.3. Keep Configurations Pinned

Record Java version, ORM provider version, JDBC driver, DB image/version, migration commit, container resources, and pool settings in every report.

### 35.4. Beware Noisy CI Neighbors for Absolute Timings

Shared CI runners fluctuate heavily in CPU/IO. Reserve absolute latency comparisons for dedicated runners; use SQL-count and correctness checks on shared CI.

---

## 36. Using Hibernate `Statistics` Properly

When using Hibernate ORM, enable statistics:

```properties
hibernate.generate_statistics=true
```

Java usage:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();
stats.setStatisticsEnabled(true);
stats.clear();

// Execute one isolated test use case.

long preparedStatements =
    stats.getPrepareStatementCount();

long entityLoads =
    stats.getEntityLoadCount();

long collectionFetches =
    stats.getCollectionFetchCount();
```

### 36.1. Hibernate API, Not Standard JPA

`unwrap(SessionFactory.class)` and `Statistics` are provider-specific. For EclipseLink or other providers, use their instrumentation equivalents.

### 36.2. Statistics Are Scoped to `SessionFactory`

Parallel tests share the same factory and cross-contaminate statement counts. Never reset global stats in production or trust unisolated global counts under parallel test runs.

### 36.3. PreparedStatement Count Does Not Equal Round Trips

Prepared statement creation, execution, batching, and caching follow distinct semantics; understand what each counter measures, pairing with JDBC proxies and DB monitoring.

### 36.4. Count `SELECT`s Separately

To assert "at most 3 `SELECT`s for 50 Orders," a datasource proxy filtering `SELECT`s inside test scope is clearer than raw prepare counts when writes or metadata queries occur.

---

## 37. Production Observability: Finding Truly Expensive Queries

Key signal sources:

- HTTP latency histograms.
- Distributed traces (OpenTelemetry).
- JDBC spans.
- Connection pool metrics.
- Sampled Hibernate metrics/statistics.
- Database slow query logs.
- PostgreSQL `pg_stat_statements` where permissions allow.
- Database dashboards (waits, locks, buffer hits, CPU, I/O).
- Controlled query-plan sampling.

### 37.1. `pg_stat_statements`

On PostgreSQL, it aggregates total execution time and call counts by normalized query fingerprint—pinpointing cumulative database hogs, though without showing Java callsites or HTTP latency.

### 37.2. Query Fingerprints Differ from Raw SQL Strings

Same SQL across differing parameter values shares one fingerprint; add per-tenant/parameter diagnostics when performance varies by skew.

### 37.3. Spotting N+1 in Traces

A single trace showing 51 identical `SELECT customer WHERE id=?` JDBC spans links SQL directly back to mapper/resolver code.

### 37.4. Never Abuse Production Logs

Full parameter logging exposes PII and adds overhead. Restrict logging levels and mask sensitive values cleanly.

### 37.5. Prioritize via Production Telemetry

A query running 10 times/day at 2 seconds may matter less than a 30 ms query firing millions of times daily and burning DB CPU. Weigh latency × frequency × business criticality.

---

## 38. Comparing Baseline vs. Candidate Fairly

To draw valid conclusions:

- Same dataset snapshot.
- Same database engine/version.
- Same schema/indexes (unless the index itself is the test variable).
- Same result contract.
- Same workload mix and parameters.
- Same virtual users / arrival rate.
- Same warmup procedure.
- Same cache policy.
- Same measurement duration.
- Same instrumentation overhead.
- Same application/runtime configuration.

### 38.1. Change One Variable at a Time

To prove DTO projections beat lazy entities, never add an index and double pool size simultaneously while crediting all gains to DTOs.

### 38.2. Evaluating Multi-Part Packages

A candidate bundle ("DTO + index + keyset") can be measured end-to-end to gauge business impact, yet isolating individual contributions requires separate ablation runs.

### 38.3. Repeat Multiple Runs

One run showing A = 30 ms vs. B = 25 ms can easily be noise. Run multiple independent windows and report medians, variance, or confidence intervals.

### 38.4. Alternate A/B Ordering

Running A then B always risks favoring B via warm DB caches. Alternate A/B ordering or apply deterministic state resets.

### 38.5. Never Compare Uncontrolled Runs Across Different Days

Infrastructure, background load, data growth, and plans drift over time. Record full metadata and use controlled statistical comparisons.

---

## 39. Example Benchmark Results Table

**Hypothetical numbers solely illustrating report layout**, not actual measured data:

| Metric | Baseline: Entity + Lazy Customer | Candidate: DTO Join |
|---|---:|---:|
| Orders/page | 50 | 50 |
| Distinct Customers | 50 | 50 |
| `SELECT` statements/request | 51 | 1 |
| p50 API latency | 120 ms | 28 ms |
| p95 API latency | 260 ms | 52 ms |
| p99 API latency | 490 ms | 110 ms |
| Throughput at fixed load | 210 req/s | 345 req/s |
| Error rate | 0% | 0% |
| Page correctness | Pass | Pass |
| Tenant filter | Pass | Pass |

### 39.1. Never Report "% Faster" If Contracts Differ

If a candidate omits Customer names or returns 20 Orders instead of 50, the comparison is invalid.

### 39.2. Include DB Metrics

Apps can speed up via app-side caching while leaving the DB saturated. Track DB CPU, I/O, and pools alongside client latency.

### 39.3. Record Sample Counts and Durations

Real reports include measured request counts, measurement/warmup windows, environment specs, and statistical methods.

### 39.4. State Conditional Conclusions

"Candidate improved list endpoint on dataset/perf environment X" is accurate; "DTO projection always beats `EntityGraph` across all JPA workloads" is not.

---

## 40. Layered Bottleneck Analysis

Suppose `GET /orders` is slow:

### Step 1 — Map the Critical Path

```text
Network
  -> HTTP middleware
  -> App/service
  -> Connection pool
  -> JDBC calls
  -> Database execution
  -> ORM hydration
  -> DTO mapping
  -> JSON response
```

### Step 2 — Time Each Segment

If 300 ms total comprises 200 ms pool wait, 30 ms SQL, and 70 ms hydration/serialization, adding an index will barely move the needle.

### Step 3 — Match Symptoms to Bottleneck Class

- Many JDBC spans → N+1 / loop queries.
- One slow SQL span → plan / index / stats.
- High pool wait → transaction duration / pool / DB capacity.
- High GC → entity graph / huge results / allocations.
- High lock waits → concurrency / transaction conflicts.
- High network bytes → over-fetching / wide rows.

### Step 4 — Make the Minimal Verifiable Change

Compare DTO vs. `JOIN FETCH`; add an index; drop redundant collection joins; raise batch size; try keyset; tune pool/transaction scope. Never mix changes before pinning down the bottleneck.

### Step 5 — Re-Measure End-to-End and on the DB

Optimizing SQL can shift work to JVM mapping or network. Inspect end-to-end performance.

---

## 41. Never Optimize Away Access-Control Predicates

Query A:

```jpql
select o
from SalesOrder o
where o.status = :status
```

runs faster than Query B:

```jpql
select o
from SalesOrder o
where o.tenantId = :authorizedTenant
  and o.status = :status
```

yet in multi-tenant apps Query A leaks unauthorized data. No speedup is valid if security predicates disappear.

### 41.1. Seed Multi-Tenant Data

Single-tenant benchmarks never catch missing tenant predicates. Seed multiple tenants and assert isolation.

### 41.2. Scope Cache Keys Too

L2, Redis, and application caches must enforce tenant isolation; performance tests must validate cache-hit isolation.

### 41.3. Never Put Raw Production PII in Fixtures

When email/phone/address distributions matter, capture aggregate histograms or generate synthetic values matching lengths and selectivity instead of copying raw PII.

### 41.4. Manage Test Data Retention

Snapshots require deletion, rotation, and access controls. Benchmark logs and artifacts can also leak sensitive metadata.

---

## 42. Real Data vs. Synthetic Data vs. Anonymized Data

Three common approaches:

| Approach | Strength | Risk / Weakness |
|---|---|---|
| Distribution-based synthetic data | Reproducible, minimal PII risk | Can miss subtle cross-column correlations |
| Anonymized production snapshot | Close to real shapes | Privacy/security risks; masking can distort stats |
| Curated anonymized aggregates + generator | Combines realism with safety | Requires careful generator engineering |

### 42.1. Anonymization Is More Than Renaming Columns

Preserving customer IDs, exact timestamps, and order amounts still risks re-identification. Follow organizational data policies and strip fields unneeded for benchmarking.

### 42.2. Preserve Relevant Statistics

When testing `tenant_id` selectivity, randomizing tenant IDs is fine **provided tenant-size skew stays intact**. For text search benchmarks, random ASCII fails to mirror real Unicode/collation/token distributions.

### 42.3. Keep Keys and Secrets Out of Fixtures

Generate fake tokens and credentials. Never commit production connection strings containing passwords.

### 42.4. Version Benchmark Seeds

Record seeds, generator versions, and dataset checksums/aggregate stats so A/B runs always operate on identical inputs.

---

## 43. Schema Drift and Measurement Environments

Production runs migration V42 while benchmark DB sits at V39: query plans diverge because V40 added an index, V41 altered a column type, and V42 partitioned a table.

### 43.1. Record Migration Versions

Example:

```text
Application commit: abc1234
Migrations: V1..V42
Database major version: PostgreSQL 16
Data generator version: 3
Seed: 20261115
```

### 43.2. Avoid Benchmarking Hibernate `create-drop` Schemas for Production Fidelity

Auto-DDL misses partial indexes, triggers, collations, partitioning, and legacy constraints.

### 43.3. Inspect Real DB Indexes and Constraints

Query DB system catalogs on test instances rather than checking only Java `@Index`/`@Column` annotations. Migrations govern reality.

### 43.4. Plan Migration Rollbacks

An optimization relying on a new index when rolling back app code usually tolerates leaving the additive index around, whereas destructive schema edits require expand/contract plans.

---

## 44. Measuring Under Write Load and DB Maintenance

Read-only tests against immutable tables look cleaner than production.

Real production sees:

- Continuous `INSERT`/`UPDATE`.
- Dead tuples and table/index bloat.
- Autovacuum runs.
- Checkpoints and WAL flushes.
- Index page splits.
- Replication overhead.
- Backups.
- Archival jobs.
- Maintenance tasks.

### 44.1. Mixed Workloads

If production sees 80% reads / 20% writes, include a mixed-load test scenario (after measuring a clean read baseline to understand baseline behavior).

### 44.2. Never Wreck Production to Simulate Bloat

Spin up isolated test DBs, seed them, and execute controlled update/delete cycles when testing bloat sensitivity. Never run destructive experiments on customer databases.

### 44.3. Measure Commit Latency

Writes can execute fast at flush yet crawl at commit due to WAL/`fsync`/replication latency. Timing `em.flush()` alone is insufficient.

### 44.4. Log DB State Metrics

Document DB config parameters, checkpoints, autovacuum activity, and replica lag whenever they influence results.

---

## 45. Benchmarking Read Replicas: More Than Single-DB SELECTs

When production reads from replicas:

- Replicas sit across different network hops.
- Data lags behind primary commits.
- Query planner statistics may vary.
- Connection routing determines which endpoints hit replicas.
- Long read queries can conflict with replication replay/cleanup depending on DB.

### 45.1. Fast Is Wrong If Stale Breaks Contracts

A fast yet lagged replica violates "read-your-writes" immediately post-mutation.

### 45.2. Test Real Topologies When Necessary

For primary-write / replica-read architectures, single-node local DB benchmarks cover query execution only partially.

### 45.3. Never Ignore Replica Lag

Reporting endpoints can accept eventual consistency; payment or order-confirmation screens often cannot.

### 45.4. Separate Pools per DataSource

Read and write pools have separate sizes and saturation points affecting latency. Track both separately.

---

## 46. When Is H2 Acceptable in a JPA Project?

H2 remains useful for:

- Fast local smoke tests.
- Simple dialect-independent repository checks.
- Pure database-independent unit tests.
- Training examples when no target engine is chosen yet.

Never treat H2 as **final evidence** for:

- PostgreSQL-specific JSONB or native SQL.
- Sequence/identity pooling behavior.
- Locking and transaction isolation.
- SQL optimizer/index performance.
- Collation and case-insensitive sorting/searching.
- Dialect pagination or fetch-join behavior.
- Large-table index selectivity.
- Production throughput or p95 latency.

### 46.1. H2 Compatibility Mode

Helps SQL syntax compile; it never reproduces production planners, stats, locks, or transaction behavior.

### 46.2. Name Tests Honestly

`OrderRepositorySmokeTest` on H2 is transparent. Naming an H2 test `PostgresOrderPerformanceTest` misleads teams.

### 46.3. A Real Target DB Beats Mocks for Persistence

Mocked `EntityManager` verifies method invocations only—emitting zero SQL and testing no query plans. Measuring persistence requires a real database.

---

## 47. Performance Regression Tests in CI

Split into two suites:

**Stable checks suitable for frequent runs:**

- Result data, sorting, and tenant isolation correctness.
- SQL counts not scaling with N.
- Zero pagination-over-collection-fetch occurrences.
- Critical query plans using expected index/predicates (assert cautiously).
- Zero per-row `SELECT`s inside mappers.

**Heavy tests needing dedicated isolated environments:**

- End-to-end p95/p99 latency.
- Throughput at 100 concurrency.
- DB CPU/I/O saturation.
- Multi-hour soak runs.
- Large-scale export memory profiles.

### 47.1. Avoid Flaky Timing Assertions on Shared Runners

Assertions like `assertTrue(durationMs < 20)` flake under unrelated CI load. Use SQL query budgets or relative comparisons in dedicated perf environments.

### 47.2. Avoid Over-Brittle Exact SQL String Assertions

Minor provider updates shift aliases and whitespace without changing semantics. Normalize SQL or inspect query ASTs/fingerprints instead.

### 47.3. Enforce Budgets Without Dropping Correctness

A test asserting "listing 50 Orders uses <= 3 `SELECT`s" must simultaneously verify all 50 Orders and accurate Customer names so nobody cheats by dropping data.

### 47.4. Catch Regressions on Every PR

When someone adds `customer.country.name` into a DTO mapper, SQL count jumps by 50. Regression tests seeded with diverse distinct entities catch this immediately.

---

## 48. End-to-End Practical Benchmark Protocol

Suppose a team evaluates optimizing `GET /orders`:

### Step 1 — Define the Question

```text
Goal:
  50-row Orders page with Customer.name.
  Eliminate N+1 while keeping exact results and paging.
```

### Step 2 — Pin Target Stack

```text
PostgreSQL major version = matches staging/production
JPA provider = application's Hibernate version
JDBC driver = deployed version
Java runtime = deployed version
```

### Step 3 — Initialize Schema

Apply current migrations. Verify indexes, constraints, collations, time zones, and DB settings.

### Step 4 — Seed Data

Seed deterministically with enough Orders/Customers, tenant skew, and distinct Customers to expose N+1.

### Step 5 — Verify Distributions

Check row counts, per-tenant counts, lines/Order p50/p95, statuses, and timestamp ranges.

### Step 6 — Run `ANALYZE`

Ensure planner statistics are current before testing query plans.

### Step 7 — Choose Parameter Matrix

Pick small, medium, and hot tenants; common vs. rare `PAID` ratios; page 1 and deep pages.

### Step 8 — Warmup

Stabilize JVM, JDBC pool, DB buffers, and app caches per scenario; record duration and state.

### Step 9 — Baseline

Run entity list + lazy mapping; record SQL counts, p50/p95/p99, and DB metrics.

### Step 10 — Candidate

Switch to DTO join projection under identical data, parameters, and load.

### Step 11 — Repeat / Alternate A/B

Run multiple windows, alternating A/B to neutralize cache/drift bias.

### Step 12 — Correctness

Assert identical IDs, sort order, customer names, counts, and tenant isolation.

### Step 13 — Inspect Query Plans

Examine `EXPLAIN ANALYZE BUFFERS` for generated SQL across representative parameters.

### Step 14 — Conditional Conclusion

Document gains, regressions, resource trade-offs, test limitations, and production monitoring plan.

---

## 49. Technical Report Template Worth Saving

```text
Title:
  GET /orders performance comparison

Code:
  commit abc1234
  Java 21, Hibernate X.Y, JDBC driver Z

Database:
  PostgreSQL 16.x
  schema migrations V1..V42
  indexes recorded
  ANALYZE completed

Dataset:
  generator v3, seed=20261115
  Orders=1,200,000; Lines=5,600,000
  top 10 tenants hold 55% of Orders
  p95 Lines/Order=14

Workload:
  50 Orders/page
  tenant-small, tenant-medium, tenant-hot
  concurrency=1,20,50
  10-min warmup, 15-min measurements
  5 repeated runs

Cache:
  L1 new EM/request
  L2 disabled during SQL-count test
  database buffer cache warm

Metrics:
  p50/p95/p99, throughput, errors
  SELECT count, rows, DB CPU/IO
  pool wait, GC pauses

Correctness:
  same IDs/order/tenant scope
  no missing Lines or duplicate roots

Limitations:
  single DB node, no production replica
  storage/network smaller than production

Decision:
  candidate accepted/rejected; reasons
  rollback/monitoring plan
```

All figures illustrate template layout only; substitute real observed numbers and exact environment details.

---

## 50. Most Common Mistakes

### 50.1. Drawing Conclusions from 100 Rows in H2

Fails to reflect production index selectivity, SQL dialect, and scale.

### 50.2. Matching Engine Yet Wrong Major Version

Planner/optimizer behavior differs; pin versions explicitly.

### 50.3. Large Dataset with Artificially Uniform Skew

Fails to expose hot tenants, selectivity swings, and parameter skew.

### 50.4. Seeding One Customer Across All Orders

L1 caches mask N+1 queries.

### 50.5. Only One Line per Order

Misses collection join row explosions.

### 50.6. Missing Soft-Deleted, Null, or Legacy Data

Filter predicates and partial indexes remain untested against real edge shapes.

### 50.7. Testing Only Small Tenants

Misses query plans and tail latencies hit by giant tenants.

### 50.8. Skipping Production Migrations

Test schema diverges from live constraints and indexes.

### 50.9. Forgetting `ANALYZE` After Bulk Seeding

Optimizer cardinality estimates drift wildly.

### 50.10. Reading Only `EXPLAIN` Estimated Cost

Ignores actual rows, execution times, and buffer reads.

### 50.11. Running `EXPLAIN ANALYZE UPDATE` in Production Unaware It Writes

Dangerous—`EXPLAIN ANALYZE` executes the DML statement.

### 50.12. Optimizing Only for Lowest SQL Count

Giant fetch joins can exhaust memory and transfer huge duplicated rows.

### 50.13. Optimizing Only Mean Latency

Hides p95/p99 tail latency and timeout spikes.

### 50.14. Omitting Throughput and Error Rates

Latency can look fast simply because requests crashed early.

### 50.15. Extrapolating Sequential Single-Request Timing to High Concurrency

Misses pool queues and lock contention.

### 50.16. Comparing Cold A Against Warm B

Cache state skews A/B results unfairly.

### 50.17. Skipping JVM/Pool Warmup

JIT, classloading, and connection startup distort measurements.

### 50.18. Reusing One `EntityManager` Across Thousands of Iterations

Measures L1 hits rather than fresh incoming requests.

### 50.19. Claiming Warm L2 Eliminates N+1

Cold cache misses still unleash N+1 storms.

### 50.20. Asserting Strict Millisecond Thresholds on Shared CI Runners

Noisy neighbors cause flaky builds and unrepresentative timings.

### 50.21. Changing Index, Fetch Plan, and Pool Size Simultaneously

Makes attributing the real driver of improvement impossible.

### 50.22. Committing Raw Production PII into Test Fixtures

Violates data governance; use authorized synthetic or anonymized distributions.

### 50.23. Dropping Tenant Filters for Faster Queries

Breaks security and correctness, invalidating performance wins.

### 50.24. Not Asserting Result Shapes and Order

Faster queries might silently drop rows or return duplicates.

### 50.25. Benchmarking Batch JPA Without Measuring Commit

Fast `flush()` alone proves neither durability nor commit latency.

### 50.26. Flipping `IDENTITY` to `SEQUENCE` Solely for Benchmarks

Impacts migrations and ID semantics—an architectural decision requiring dedicated evaluation.

### 50.27. Running Destructive Load Tests on Shared DBs

Causes locks, I/O spikes, and disruption for other services.

### 50.28. Enlarging Pools Without Watching DB Saturation

Can worsen p99 latency under DB overload.

### 50.29. Ignoring Network RTT

N+1 hides on localhost while exploding across separate app and DB hosts.

### 50.30. Not Testing Long-Tail Orders with Many Lines

Detail endpoint p99 stays awful despite nice averages.

### 50.31. Explaining Hand-Written SQL Instead of ORM-Generated SQL

ORM aliases, casts, extra joins, and `LIMIT` clauses shift plans.

### 50.32. Concluding from One Run

Variance, cache state, and background drift skew single samples.

### 50.33. Dropping Timeouts When Analyzing Results

Masks load failures under high concurrency.

### 50.34. Ignoring Lock Waits and Retries

Misreports effective business transaction throughput.

### 50.35. Failing to Archive Benchmark Metadata

Prevents reproducing findings when slowdowns reappear months later.

---

## 51. Practice Exercises

### Exercise 1 — H2 vs. Production

A repository query takes 1 ms on H2 with 300 Orders. Can you promise < 1 ms on production PostgreSQL?

**Hint:** No. Engines, planners, data scale, network, load, and caching differ completely.

### Exercise 2 — Equal Row Counts

Two datasets both hold 1 million Orders: Dataset A links all Orders to 1 Customer; Dataset B links to 500,000 Customers. Can measured N+1 behavior differ?

**Answer:** Yes, because L1/L2 cache reuse and distinct foreign keys differ sharply.

### Exercise 3 — Tenant Skew

Orders per tenant vary dramatically. Which tenants should benchmarks target?

**Hint:** Small, median, and hot tenants—never just an average tenant.

### Exercise 4 — Child Distribution

Average 4 Lines/Order, p99 100 Lines. Why is benchmarking averages inadequate?

**Hint:** Tail requests and join row explosions hit worst-case Orders.

### Exercise 5 — Default Database

Production runs PostgreSQL 16 while tests use H2 PostgreSQL mode. Which metrics cannot be inferred?

**Hint:** Locking, optimizer/indexes, SQL dialect edge cases, query plans, and p95 timings.

### Exercise 6 — Schema Version

Test DB uses Flyway V39; production V42 added an index. Is concluding "no index exists" valid?

**Answer:** Invalid—schema does not match production.

### Exercise 7 — Statistics

After importing 5 million rows, the planner still estimates only a few thousand rows. What do you check?

**Hint:** `ANALYZE`, statistics freshness, and selectivity stats.

### Exercise 8 — Parameter Skew

`tenant_id=:tenant` runs fast on `tenant-small` yet slowly on `tenant-hot`.

**Hint:** Inspect plans, row estimates, selectivity, and prepared-plan caching for both.

### Exercise 9 — Count vs. Page

`GET /orders` executes 1 page `SELECT` and 1 full `COUNT`. Tuning the page query still leaves p95 high.

**Hint:** Measure the count query too; if UI needs only `hasNext`, consider `Slice`/cursors.

### Exercise 10 — `EXPLAIN`

Does `Seq Scan` always mean an index must be created?

**Answer:** No; table scans often win on tiny tables or large row percentages.

### Exercise 11 — `EXPLAIN ANALYZE`

Does `EXPLAIN ANALYZE DELETE ...` actually delete rows?

**Answer:** Yes, it executes the DML; run only with safe environments or rollbacks.

### Exercise 12 — Actual vs. Estimated

Optimizer estimates 100 rows yet actual rows hit 500,000.

**Hint:** Inspect statistics, correlated predicates, data skew, and query plans.

### Exercise 13 — Buffers

Query hits 100% shared buffers yet API latency remains slow.

**Hint:** Check network RTT, SQL counts, locks, ORM hydration, CPU, and pool waits.

### Exercise 14 — Network N+1

50 secondary queries with 3 ms RTT per query. Roughly what minimum sequential network latency does RTT alone contribute ideally?

**Answer:** Around 150 ms before counting DB execution or JVM overhead.

### Exercise 15 — Warmup

Case A is timed right after startup; Case B after 15 minutes. Fair comparison?

**Hint:** No, JIT, pools, and caches were not held steady.

### Exercise 16 — L1 Cache

Benchmark calls `find` 1,000 times with the same ID inside one EM. What is mostly being timed?

**Hint:** L1 identity-map lookups after the first load.

### Exercise 17 — L2 Cache

Warm L2 drops SQL count. Does that prove no N+1 pattern exists?

**Answer:** Not yet; test cold/cache-miss paths too.

### Exercise 18 — SQL Count

Candidate uses 1 query returning 200,000 joined rows vs. baseline 3 queries returning 1,000 total rows. How do you decide?

**Hint:** Measure end-to-end latency, bytes, heap, CPU, and correctness.

### Exercise 19 — p99

A subset of Orders hold 5,000 Lines. Which metric surfaces this best?

**Hint:** Tail latencies p95/p99, row distributions, and GC/allocation spikes.

### Exercise 20 — Throughput

Raising concurrency from 50 to 200 leaves throughput flat while latency climbs.

**Hint:** System is saturated or contended; check CPU, I/O, pool, and locks.

### Exercise 21 — Pool Size

Pool max 10, 100 concurrent requests. Why can 2 ms DB queries yield 300 ms HTTP p95?

**Hint:** Connection pool queueing, long transactions, network RTT, and app work.

### Exercise 22 — HikariCP

Does enlarging the pool 10 → 100 guarantee higher throughput?

**Answer:** No; DB saturation can cause regressions.

### Exercise 23 — Pagination

`OFFSET 0` is instant while `OFFSET 500000` stalls. What should you test?

**Hint:** Keyset/cursor pagination paired with a matching composite sort index.

### Exercise 24 — Pagination Correctness

`JOIN FETCH Lines` + `setMaxResults(20)`: what goes wrong?

**Hint:** SQL row limits differ from distinct Order limits; providers may paginate in memory.

### Exercise 25 — Two-Step Fetch

How do you paginate 50 Orders and load Lines without N+1?

**Hint:** Page Order IDs first, fetch children for those bounded IDs, map to DTOs, and restore page order.

### Exercise 26 — Data Consistency

Can two-step reads under `READ COMMITTED` observe two different snapshots?

**Answer:** Yes, depending on concurrent transactions and DB isolation semantics.

### Exercise 27 — Batch Inserts

Comparing JPA insert throughput under `IDENTITY` vs. `SEQUENCE`. What variables must stay fixed?

**Hint:** Schema/constraints, generator settings, batch sizes, transaction sizes, and correctness.

### Exercise 28 — Flush vs. Commit

Measuring `em.flush()` at 5 ms—can you report 5 ms transaction completion?

**Answer:** No; commit adds WAL/durability/lock release costs.

### Exercise 29 — Optimistic Conflicts

20% of concurrent updates throw `OptimisticLockException`. Exclude them from latency/throughput?

**Hint:** No; track error/retry rates and total latency of successful business operations including retries.

### Exercise 30 — Testcontainers

Does running Testcontainers matching PostgreSQL major version prove production SLA?

**Answer:** No; hardware, network, and live contention differ.

### Exercise 31 — SQL Plan Fidelity

You ran `EXPLAIN` on handwritten SQL, whereas Hibernate emits extra `JOIN` and `ORDER BY` clauses. Valid conclusion?

**Hint:** No; inspect exact ORM-generated SQL and bind parameter shapes.

### Exercise 32 — Indexing Trade-Offs

A new index speeds list queries while slowing writes. Next step?

**Hint:** Benchmark the combined read/write mix and resource usage rather than reads alone.

### Exercise 33 — Anonymization

May teams copy raw customer emails into benchmark fixtures?

**Answer:** No without explicit approval/policy; use synthetic or sanitized statistical equivalents.

### Exercise 34 — Cold vs. Warm

Which layers can "cold cache" refer to?

**Hint:** L1, L2, app cache, DB shared buffers, JVM/pool—always state which layer.

### Exercise 35 — CI Thresholds

`assertTrue(apiTimeMs < 10)` occasionally fails on shared CI runners. Better alternative?

**Hint:** SQL-budget and correctness regressions in CI; timed benchmarks in dedicated perf environments.

### Exercise 36 — Query Count Regression

Before adding a response field: 1 `SELECT`; after adding `customer.country.name`: 51 `SELECT`s.

**Hint:** Mapper N+1; fix fetch plan/projection and add a regression test with 50 distinct relations.

### Exercise 37 — Exports

Exporting 1 million Orders via `findAll()` throws OOM even though SQL runs fast.

**Hint:** Bounded chunked DTO projections, streaming/cursors, keyset pagination, and memory/transaction monitoring.

### Exercise 38 — Monitoring

Production p95 rises while DB SQL time stays flat and pool wait climbs.

**Hint:** Investigate pool sizing and transaction hold times rather than adding indexes.

### Exercise 39 — Environment Metadata

Benchmark report omits Java/DB/provider versions and dataset seeds. What is broken?

**Hint:** Results cannot be reproduced or attributed when performance shifts.

### Exercise 40 — Choosing Between Options

Option A: 2 `SELECT`s, p95 80 ms, accurate data. Option B: 1 `SELECT`, p95 120 ms, high memory, accurate data.

**Answer:** Never assume B wins for having 1 query. Pick based on SLOs, resource footprints, and competing workloads.

---

## 52. Checklist Before Trusting Performance Results

- [ ] Described exact use case and expected read/write contract.
- [ ] Defined explicit baseline and hypothesis.
- [ ] Established SLO or performance budget to test against.
- [ ] Used the same database engine as production.
- [ ] Recorded major/minor versions, dialect, extensions, and collations where relevant.
- [ ] Built schema using actual versioned migrations.
- [ ] Verified indexes, FK/`UNIQUE`/`CHECK` constraints, and partitioning match.
- [ ] Executed `ANALYZE`/updated planner statistics post-seed.
- [ ] Scaled dataset volume enough to exercise the performance question.
- [ ] Included realistic skew across tenants, statuses, dates, NULLs, and soft deletes.
- [ ] Modeled child collection p50/p95/max cardinality distributions.
- [ ] Versioned dataset seed/generator with recorded summary stats for repeatability.
- [ ] Avoided unauthorized sensitive production PII.
- [ ] Covered common and worst-case query parameter distributions.
- [ ] Measured actual generated SQL/dialect rather than handwritten guesses.
- [ ] Inspected sample query plans comparing estimated vs. actual rows.
- [ ] Separated cold vs. warm states across L1, L2, app, and DB caches.
- [ ] Warmed up JVM, DB, and pools and documented warmup details.
- [ ] Tested appropriate concurrency levels and read/write mixes.
- [ ] Reported error, timeout, and retry rates alongside latency.
- [ ] Reported p50/p95/p99, throughput, and sample counts.
- [ ] Captured JDBC SQL counts and query durations/traces.
- [ ] Tracked DB CPU/I/O/lock waits, pool waits, and JVM heap/GC.
- [ ] Timed full endpoints and transaction commits where applicable.
- [ ] Verified fewer queries did not cause massive row multiplication.
- [ ] Tested pagination, sorting, and `COUNT` semantics accurately.
- [ ] Verified authorization and tenant isolation thoroughly.
- [ ] Avoided comparing cold A with warm B.
- [ ] Varied one factor per causal experiment.
- [ ] Repeated measurements and reported variance.
- [ ] Used dedicated environments for absolute latency claims.
- [ ] Kept destructive load tests off production and shared DBs.
- [ ] Added CI-friendly performance regression checks.
- [ ] Documented measurement environment limitations transparently.
- [ ] Prepared production monitoring, canary checks, and rollback plans before rollout.

## 53. Quick Reference Table

| Question | Recommended Approach |
|---|---|
| Does H2 represent production PostgreSQL? | Not for planner, locking, or latency claims |
| How to run prod-like engine in Java tests? | Testcontainers with matching engine/version |
| Representative schema? | Versioned migrations + catalog index check |
| Representative data? | Scale + distributions + skew + cardinality |
| Especially testing N+1? | Distinct referenced IDs, cold L1, many roots |
| Especially testing to-many joins? | p95/max children/parent, multi-collection cases |
| Seed reproducibility? | Fixed seed + generator version + aggregate stats |
| Right after bulk seeding? | Run `ANALYZE`/refresh planner stats |
| Inspect PostgreSQL SQL plans? | `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)` |
| Does `EXPLAIN ANALYZE` run DML? | Yes; protect against real data mutation/side effects |
| Sign of stale/bad estimates? | Big gap between estimated and actual rows |
| Hibernate SQL metrics? | `SessionFactory.getStatistics()` |
| Is Hibernate `Statistics` standard JPA? | No |
| Measure HTTP p99? | Histograms, load tests, and observability |
| Is SQL count enough to judge changes? | No; inspect rows, bytes, CPU, memory |
| When to time commit? | Write transactions, batching, consistency checks |
| What does L1 cache do? | Reuses managed entities within an EM |
| What does L2 cache do? | Shared entity cache across EMs if enabled |
| Warm DB buffer cache? | Repeated pages likely reside in RAM |
| Why warm up JVM? | Stabilizes JIT, classloading, pools, caches |
| Where to run concurrency tests? | Dedicated perf/staging environment |
| Pool bottleneck? | Connection wait, pending, active counts |
| Deep `OFFSET`? | Test keyset/cursor + matching indexes |
| Multiple to-many joins? | Watch Cartesian rows/GC, split queries |
| Raw production datasets? | Only under approved policy; prefer sanitized/synthetic |
| Stable CI checks? | SQL budgets and correctness, avoid hard ms asserts |
| SQL faster yet endpoint still slow? | Profile pools, network, ORM, serialization |
| Nice p95 yet bad p99? | Tail child counts, GC, locks, plan instability |
| DB busy with writes? | Mixed read/write workload, I/O/WAL/lock metrics |
| Hot tenant query slow? | Skew, column correlation, indexes, plan caching |
| What belongs in reports? | Environment, dataset, workload, metrics, limits |
| Minimum bar for success? | Correctness + performance + security |

## 54. Summary

Core principles:

1. **JPA optimizations must be measured against representative datasets and DBMS engines**, not tiny in-memory test DBs.
2. **Row volume alone is not enough**: skew across tenants, statuses, timestamps, child counts, and hot keys shapes plans and N+1 exposure.
3. **Matching engine, version, schema, indexes, and statistics** is prerequisite to production-relevant SQL plans.
4. **Testcontainers with the target DB excels for integration tests**, though laptop containers do not match production hardware.
5. **Query count alone never suffices**; track p50/p95/p99, throughput, error rates, SQL rows/bytes, DB CPU/I/O, pool waits, and memory/GC.
6. **Cache state and JVM/pool warmup must be stated explicitly**, otherwise A/B tests mislead.
7. **`EXPLAIN ANALYZE` compares estimates vs. actuals**, yet executes real DML—requiring safe environments.
8. **Benchmark realistic concurrency and traffic mixes**, never projecting high-load p99 from single sequential calls.
9. **Validate correctness, paging, authorization, and transaction semantics** before claiming any improvement.
10. **Batch write benchmarks must include commit and rollback paths**, not just `persist`/`flush` loops.
11. **Controlled comparisons and repeated runs** filter out cache bias, jitter, and drift.
12. **Data privacy and operational safety are integral to benchmark design**; never leak raw PII or overload production DBs recklessly.
13. **Full metadata reporting on environment, data, load, and limitations** makes conclusions verifiable and reproducible.
14. **Combine frequent CI SQL-budget/correctness tests with periodic representative-scale load testing**.

**Conclusion:** JPA performance measurement creates real value when it answers practical questions about your actual deployment target: queries executed on the matching database engine, against production-faithful schemas and skewed datasets, under meaningful concurrency, while returning strictly accurate results. By designing disciplined workloads, controlling caches and environments, inspecting query plans, timing whole transactions/endpoints, and repeating controlled A/B runs, you choose fetch plans, projections, indexes, batching, or pagination based on solid evidence rather than tricks that only shine on toy test databases.
