# Practice: Migrating Data to a New-Key Table and Verifying Completeness

## 1. Context and Expected Outcomes

You are developing an order service with **Spring Data Cassandra**. Version 1 stored all orders for each customer in a single partition. As a customer places many orders, that partition can grow too large and time-based pagination becomes expensive. The engineering team decides to move to a new table whose partition key combines **customer ID and UTC day**.

This practice goes beyond creating a new table and copying a few rows. You will:

1. Create two Apache Cassandra tables with different key structures and seed a deliberate test dataset.
2. Map the target table with a Spring Data Cassandra entity and repository.
3. Write a backfill job using `CqlSession`, prepared statements, and Cassandra Java Driver paging.
4. Prove rows land on the right day with zero lost/duplicate keys and unchanged business values.
5. Practice resuming after failure, identify safe-retry boundaries, and design a rollback plan.
6. Define **Go/No-Go** criteria before switching production read repositories to the new table.

**Lab scope:** an isolated Cassandra cluster, a small known set of customers, and no concurrent writes during the copy phase. This deliberate condition makes initial reconciliation deterministic. Later sections expand to large datasets, continuous writes, consistency, and performance controls.

### 1.1. Tools to Prepare

- JDK 17+; Spring Boot 3.x with compatible Spring Data Cassandra and Cassandra Java Driver 4.x.
- Local Cassandra via Docker/Testcontainers or a permitted test cluster; never use a production keyspace.
- `cqlsh` or an equivalent CQL tool to run schema and fixture scripts.
- JUnit 5, AssertJ, and Testcontainers Cassandra if writing integration tests.
- An account with keyspace/table creation privileges **in the lab environment**; the runtime app account only needs read/write permissions on target tables.

Suggested directory layout when placing examples in a real project:

```text
src/main/java/.../migration/OrdersDayBackfill.java
src/main/java/.../order/OrderByCustomerDay.java
src/main/java/.../order/OrderDayKey.java
src/main/java/.../order/OrdersDayRepository.java
src/test/resources/cassandra/schema-lab.cql
src/test/resources/cassandra/seed-lab.cql
src/test/java/.../migration/OrdersDayBackfillIT.java
```

Package names are omitted in Java snippets to keep focus on the mechanics. Add proper packages, imports, getters/constructors, and bean wiring in your actual project. Do not create extra side files simply from reading this lesson.

## 2. Analyzing the Old Key and the New Key

### 2.1. Source Table V1

Table V1 serves the query "fetch orders of a customer over time":

```sql
CREATE KEYSPACE IF NOT EXISTS commerce_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE commerce_lab.orders_by_customer (
    customer_id text,
    created_at  timestamp,
    order_id    uuid,
    status      text,
    total       decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In V1, `customer_id` is the partition key, while `created_at` and `order_id` are clustering columns. For each customer, every order lives in one partition. `order_id` is the second clustering column to distinguish two orders with identical timestamps.

Valid query:

```sql
SELECT created_at, order_id, status, total
FROM commerce_lab.orders_by_customer
WHERE customer_id = 'KH-01';
```

### 2.2. Target Table V2

New requirement: read orders **by customer and day**.

```sql
CREATE TABLE commerce_lab.orders_by_customer_day (
    customer_id text,
    order_day   date,
    created_at  timestamp,
    order_id    uuid,
    status      text,
    total       decimal,
    PRIMARY KEY ((customer_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

V2 key breakdown:

| Component | V1 | V2 |
| --- | --- | --- |
| Partition key | `customer_id` | `(customer_id, order_day)` |
| Clustering key | `created_at, order_id` | `created_at, order_id` |
| Primary query | Orders by customer | Orders by customer and day |
| Partitions per customer | Typically one partition | Potentially many daily partitions |
| Partition predicate | `WHERE customer_id = ?` | `WHERE customer_id = ? AND order_day = ?` |

**You cannot change V1's primary key merely by editing Java annotations or running `ALTER TABLE`.** You need a new table, data backfill, and a traffic cutover. Nor does the new table automatically guarantee every partition stays small: if a customer places millions of orders in a single day, evaluate a finer bucket. Partition key design must stem from query patterns and expected data size.

### 2.3. Date Calculation Rule

The entire system uses **UTC date** for routing:

```java
LocalDate orderDay =
    createdAt.atZone(ZoneOffset.UTC).toLocalDate();
```

Never use the server's or user's local timezone when writing V2. An order at `2026-03-01T00:00:00Z` belongs to `2026-03-01`; an order one second earlier belongs to `2026-02-28`.

CQL `timestamp` maps to `Instant`; `date` maps to `LocalDate`. In the examples, timestamps use second precision to avoid ambiguity against Cassandra's millisecond timestamp precision.

## 3. Seeding a Manually Verifiable Fixture

First, create the keyspace and both tables from section 2 on an **empty lab cluster**. Then insert these orders:

| Customer | UTC Time | Order ID (suffix) | Status | Total | Expected V2 Partition |
| --- | --- | --- | --- | --- | --- |
| KH-01 | 2026-02-28 23:59:59 | 0001 | PAID | 100.00 | (KH-01, 2026-02-28) |
| KH-01 | 2026-03-01 00:00:00 | 0002 | NEW | 45.50 | (KH-01, 2026-03-01) |
| KH-01 | 2026-03-01 10:30:00 | 0003 | PAID | 220.10 | (KH-01, 2026-03-01) |
| KH-02 | 2026-03-01 01:15:00 | 0004 | CANCELLED | 0.00 | (KH-02, 2026-03-01) |
| KH-02 | 2026-03-02 00:10:00 | 0005 | PAID | 80.00 | (KH-02, 2026-03-02) |
| KH-02 | 2026-03-02 00:10:00 | 0006 | NEW | 12.00 | (KH-02, 2026-03-02) |
| KH-03 | 2026-03-02 14:00:00 | 0007 | PAID | 5.00 | (KH-03, 2026-03-02) |

The two records for KH-02 at `00:10:00` intentionally share the exact same timestamp while differing in `order_id`. If a job keys solely by `created_at`, verification will catch one missing order.

Run CQL on the source table:

```sql
INSERT INTO commerce_lab.orders_by_customer
(customer_id, created_at, order_id, status, total)
VALUES ('KH-01', '2026-02-28T23:59:59Z',
        00000000-0000-4000-8000-000000000001, 'PAID', 100.00);

INSERT INTO commerce_lab.orders_by_customer
(customer_id, created_at, order_id, status, total)
VALUES ('KH-01', '2026-03-01T00:00:00Z',
        00000000-0000-4000-8000-000000000002, 'NEW', 45.50);

INSERT INTO commerce_lab.orders_by_customer
(customer_id, created_at, order_id, status, total)
VALUES ('KH-01', '2026-03-01T10:30:00Z',
        00000000-0000-4000-8000-000000000003, 'PAID', 220.10);

INSERT INTO commerce_lab.orders_by_customer
(customer_id, created_at, order_id, status, total)
VALUES ('KH-02', '2026-03-01T01:15:00Z',
        00000000-0000-4000-8000-000000000004, 'CANCELLED', 0.00);

INSERT INTO commerce_lab.orders_by_customer
(customer_id, created_at, order_id, status, total)
VALUES ('KH-02', '2026-03-02T00:10:00Z',
        00000000-0000-4000-8000-000000000005, 'PAID', 80.00);

INSERT INTO commerce_lab.orders_by_customer
(customer_id, created_at, order_id, status, total)
VALUES ('KH-02', '2026-03-02T00:10:00Z',
        00000000-0000-4000-8000-000000000006, 'NEW', 12.00);

INSERT INTO commerce_lab.orders_by_customer
(customer_id, created_at, order_id, status, total)
VALUES ('KH-03', '2026-03-02T14:00:00Z',
        00000000-0000-4000-8000-000000000007, 'PAID', 5.00);
```

After seeding, inspect each source partition:

```sql
SELECT customer_id, created_at, order_id, status, total
FROM commerce_lab.orders_by_customer
WHERE customer_id = 'KH-01';

SELECT customer_id, created_at, order_id, status, total
FROM commerce_lab.orders_by_customer
WHERE customer_id = 'KH-02';

SELECT customer_id, created_at, order_id, status, total
FROM commerce_lab.orders_by_customer
WHERE customer_id = 'KH-03';
```

Expect **3, 3, 1** rows respectively. The target table must be empty before the first run. With Testcontainers creating a fresh container/keyspace per suite, that invariant is easy to maintain. If reusing a lab cluster, check existing rows first so tests do not run on dirty tables. Only run `TRUNCATE` to clean **an isolated lab table**, never a shared table.

**The lab's source customer list is complete:** `KH-01`, `KH-02`, `KH-03`. This is a critical precondition; if a list omits one customer, migrating 100% of the listed customers still leaves the table **incomplete**. In production, source partitions must come from a reliable inventory, token-range scanner, or stream guaranteed to cover the entire source.

## 4. Mapping the New Key in Spring Data Cassandra

Table V2 has **two partition-key columns**. The entity must capture the exact ordering of key columns:

```java
// OrderDayKey.java
@PrimaryKeyClass
public class OrderDayKey implements Serializable {
    @PrimaryKeyColumn(
        name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private String customerId;

    @PrimaryKeyColumn(
        name = "order_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate orderDay;

    @PrimaryKeyColumn(
        name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED
    )
    private UUID orderId;

    // Full constructor, getters/setters, equals/hashCode.
}

// OrderByCustomerDay.java
@Table("orders_by_customer_day")
public class OrderByCustomerDay {
    @PrimaryKey
    private OrderDayKey key;

    @Column("status")
    private String status;

    @Column("total")
    private BigDecimal total;

    // Constructors and getters/setters.
}

// OrdersDayRepository.java
public interface OrdersDayRepository
        extends CassandraRepository<OrderByCustomerDay, OrderDayKey> {

    List<OrderByCustomerDay> findByKeyCustomerIdAndKeyOrderDay(
        String customerId, LocalDate orderDay);
}
```

Annotations come from `org.springframework.data.cassandra.core.mapping`; the repository extends `org.springframework.data.cassandra.repository.CassandraRepository`. This snippet illustrates the structure—add standard imports and Java boilerplate when placing into a project.

Example Spring Boot config targeting the lab keyspace **without auto-modifying the schema**:

```yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: commerce_lab
    schema-action: NONE
```

Host/datacenter values are examples and must match your actual lab cluster. With Testcontainers, resolve host/port dynamically from the container rather than hardcoding `127.0.0.1:9042`. In production, schemas are applied by a dedicated migration job/role; runtime apps only access authorized tables.

**Check before proceeding:** the repository must return rows when querying with both `customerId` and `orderDay`. Writing `findByKeyCustomerId(...)` alone for V2 produces a query missing half the partition key, incompatible with this schema.

## 5. Writing the Backfill Job with `CqlSession`

### 5.1. Implementation Principles

To keep the migration observable, the job uses the Spring-managed `CqlSession` with two prepared statements:

- Read each V1 partition via `WHERE customer_id = ?`.
- Write each row into V2 using the computed `(customer_id, order_day, created_at, order_id)` key.

Use driver **paging** so an entire partition is never buffered into one large `List`. In this lab with zero concurrent writes, repeating `INSERT`s with **identical keys and values** produces a stable logical outcome. Never assume blindly re-writing is safe once V2 receives newer updates, TTLs, or deletes: those cases are covered separately in section 9.

### 5.2. Basic Backfill Source Code

Example using Java Driver 4.x:

```java
@Service
public class OrdersDayBackfill {
    private final CqlSession session;
    private final PreparedStatement readV1;
    private final PreparedStatement writeV2;

    public OrdersDayBackfill(CqlSession session) {
        this.session = session;

        this.readV1 = session.prepare("""
            SELECT created_at, order_id, status, total
            FROM commerce_lab.orders_by_customer
            WHERE customer_id = ?
            """);

        this.writeV2 = session.prepare("""
            INSERT INTO commerce_lab.orders_by_customer_day
            (customer_id, order_day, created_at, order_id, status, total)
            VALUES (?, ?, ?, ?, ?, ?)
            """);
    }

    public long migrateCustomer(String customerId) {
        BoundStatement read =
            readV1.bind(customerId).setPageSize(128);

        long copied = 0;

        // The driver fetches subsequent pages as ResultSet is iterated.
        for (Row row : session.execute(read)) {
            Instant createdAt = row.getInstant("created_at");
            LocalDate orderDay =
                createdAt.atZone(ZoneOffset.UTC).toLocalDate();

            UUID orderId = row.getUuid("order_id");
            String status = row.getString("status");
            BigDecimal total = row.getBigDecimal("total");

            BoundStatement write = writeV2.bind(
                customerId, orderDay, createdAt,
                orderId, status, total
            );

            session.execute(write);
            copied++;
        }

        return copied;
    }
}
```

Required imports include `java.time.Instant`, `LocalDate`, `ZoneOffset`, `java.util.UUID`, `java.math.BigDecimal`; `CqlSession` and CQL classes from Cassandra Java Driver 4; and `org.springframework.stereotype.Service`.

Explanation of key choices:

- `PreparedStatement` is prepared once per session, avoiding re-preparing on every row.
- `?` bind markers keep types explicit and prevent concatenating user data into CQL.
- `setPageSize(128)` sets the **fetch size**, not `LIMIT 128`: iterating to the end still reads every page of the partition.
- `getInstant(...)` and `getBigDecimal(...)` preserve `timestamp` and `decimal` types.
- `copied` counts driver-acknowledged writes; it **does not yet** prove the entire source was verified or that concurrent changes did not occur.
- Each write targets a V2 partition key; there is no need for a giant `BATCH` spanning the entire dataset.

In practice, add request/timeout bounds, error classification, row metrics, and durable checkpoints. The code above is a **verifiable lab core**, not a complete production job.

### 5.3. Invoking the Job with the Full Inventory

Run sequentially across the three fixture customers:

```java
List<String> sourceCustomers =
    List.of("KH-01", "KH-02", "KH-03");

for (String customerId : sourceCustomers) {
    long copied = backfill.migrateCustomer(customerId);
    System.out.printf(
        "customer=%s copied=%d%n", customerId, copied
    );
}
```

Expected per-customer row counts are `3 / 3 / 1`, for **7** successful V2 writes in total. This snippet illustrates invocation from a controlled runner/test, not code auto-executing on every API startup. In real environments, a backfill job should be an independently orchestrated task with proper privileges and pause/resume controls.

If an error happens mid-run, the job may have already written several rows before throwing. **Never mark a "customer completed" checkpoint before reading the entire partition, writing all rows, and passing reconciliation.** This lab lacks durable checkpoints, so you can re-run the whole customer while the source is frozen; on large datasets, persist progress in a durable checkpoint store and verify idempotency.

## 6. Inspecting Directly in Cassandra

### 6.1. Checking Row Counts of Each V2 Partition

Run queries specifying **both partition-key columns**:

```sql
SELECT created_at, order_id, status, total
FROM commerce_lab.orders_by_customer_day
WHERE customer_id = 'KH-01'
  AND order_day = '2026-02-28';

SELECT created_at, order_id, status, total
FROM commerce_lab.orders_by_customer_day
WHERE customer_id = 'KH-01'
  AND order_day = '2026-03-01';

SELECT created_at, order_id, status, total
FROM commerce_lab.orders_by_customer_day
WHERE customer_id = 'KH-02'
  AND order_day = '2026-03-01';

SELECT created_at, order_id, status, total
FROM commerce_lab.orders_by_customer_day
WHERE customer_id = 'KH-02'
  AND order_day = '2026-03-02';

SELECT created_at, order_id, status, total
FROM commerce_lab.orders_by_customer_day
WHERE customer_id = 'KH-03'
  AND order_day = '2026-03-02';
```

Expected counts in order are **1, 2, 1, 2, 1** rows—7 rows across 5 partitions.

### 6.2. Why Counting Rows Alone Is Not Enough

Suppose the job copied 7 rows, but computed the day using UTC+7 instead of UTC. Rows near midnight would land in the wrong partition. Total row count would still equal 7, yet the API querying by UTC day would miss records.

Or suppose the job accidentally turned `status = PAID` into `status = NEW` on one order. Both row count and key set would match, while business data is corrupted.

Therefore, compare the **full tuple**:

```text
(
  customer_id,
  order_day = UTC_DATE(created_at),
  created_at,
  order_id,
  status,
  total
)
```

The lab verifies partition placement, logical keys, and column values together.

## 7. Building Independent Reconciliation Tests

### 7.1. Normalizing a Record for Comparison

Model a record as a Java record, deriving expected `orderDay` from the source while **actually reading** `order_day` from the target:

```java
record CheckedOrder(
    String customerId,
    LocalDate orderDay,
    Instant createdAt,
    UUID orderId,
    String status,
    BigDecimal total
) {
    static CheckedOrder fromV1(Row row) {
        Instant t = row.getInstant("created_at");
        return new CheckedOrder(
            row.getString("customer_id"),
            t.atZone(ZoneOffset.UTC).toLocalDate(),
            t,
            row.getUuid("order_id"),
            row.getString("status"),
            normalizedTotal(row.getBigDecimal("total"))
        );
    }

    static CheckedOrder fromV2(Row row) {
        return new CheckedOrder(
            row.getString("customer_id"),
            row.getLocalDate("order_day"),
            row.getInstant("created_at"),
            row.getUuid("order_id"),
            row.getString("status"),
            normalizedTotal(row.getBigDecimal("total"))
        );
    }

    private static BigDecimal normalizedTotal(BigDecimal value) {
        return value == null ? null : value.stripTrailingZeros();
    }
}
```

Keep comparison rules consistent. Here, `100.0` and `100.00` are treated as numerically equal. If decimal scale is part of the business contract, remove normalization and verify scale as well. For tables with TTLs or write timestamps, add corresponding fields/criteria; this lab does not use TTL.

### 7.2. Full-Fixture Reconciliation Test

Because the fixture has only **7 rows** on an isolated cluster, the test can scan table V2 via CQL to catch **extra rows on unexpected days**. This is an acceptable exception for a tiny test fixture; **never** use full-table scans in APIs or production verification jobs.

Example inside an integration test class with `@Autowired CqlSession session` and `@Autowired OrdersDayBackfill backfill`:

```java
@Test
void migrationMatchesEveryKeyDayAndValue() {
    for (String customerId :
            List.of("KH-01", "KH-02", "KH-03")) {
        backfill.migrateCustomer(customerId);
    }

    List<CheckedOrder> expected = new ArrayList<>();

    for (String customerId :
            List.of("KH-01", "KH-02", "KH-03")) {

        ResultSet rows = session.execute(
            SimpleStatement.newInstance("""
                SELECT customer_id, created_at, order_id,
                       status, total
                FROM commerce_lab.orders_by_customer
                WHERE customer_id = ?
                """, customerId));

        rows.forEach(row ->
            expected.add(CheckedOrder.fromV1(row))
        );
    }

    // Only for the 7-row lab fixture:
    List<CheckedOrder> actual = session.execute("""
        SELECT customer_id, order_day, created_at,
               order_id, status, total
        FROM commerce_lab.orders_by_customer_day
        """).all().stream()
        .map(CheckedOrder::fromV2)
        .toList();

    assertThat(expected).hasSize(7);
    assertThat(actual)
        .containsExactlyInAnyOrderElementsOf(expected);
}
```

Relevant imports: `org.junit.jupiter.api.Test`, `org.assertj.core.api.Assertions.assertThat`, `java.util.ArrayList`/`List`, Driver 4 CQL classes. Seed the fixture before each test (or use a fresh container) and ensure the target table starts empty. Re-running tests over leftover rows invalidates the assertion.

`containsExactlyInAnyOrderElementsOf` protects multiple invariants simultaneously:

- Missing row -> mismatch.
- Extra row -> mismatch.
- Wrong `order_day` -> mismatch, even if total row count matches.
- Wrong `status`/`total` -> mismatch.
- Two orders sharing `created_at` with different `order_id`s remain distinct.

Using a hardcoded customer list is valid **only because the fixture's entire inventory is known**. On real data, prove inventory completeness or use token-range coverage and scoped source/target reconciliation.

### 7.3. Testing the V2 Repository Directly

Alongside raw CQL checks, verify the Spring Data mapping layer works properly:

```java
@Test
void repositoryReadsExpectedDayPartition() {
    List<OrderByCustomerDay> rows =
        dayRepository.findByKeyCustomerIdAndKeyOrderDay(
            "KH-01", LocalDate.parse("2026-03-01")
        );

    assertThat(rows)
        .extracting(row -> row.getKey().getOrderId())
        .containsExactlyInAnyOrder(
            UUID.fromString(
                "00000000-0000-4000-8000-000000000002"),
            UUID.fromString(
                "00000000-0000-4000-8000-000000000003")
        );
}
```

This test requires the fixture backfill/seed to have run before the assertions. It verifies column names, `@PrimaryKeyClass` metadata, `LocalDate`/`Instant` types, and querying with the full partition key. A passing raw-CQL job does not automatically guarantee the new entity/repository is wired properly.

## 8. Fault-Injection Exercises: Catching Discrepancies Even When Row Counts Match

To prove reconciliation catches subtle bugs, inject **one** deliberate fault in your lab and re-run the test.

### 8.1. Wrong Day on One Row

Suppose code replaces UTC with server timezone or deliberately writes order `0002` to `order_day = '2026-02-28'`. Total V2 row count remains 7, yet `CheckedOrder.fromV2` reads a different day than V1's derived `created_at`. The test must fail.

After reproducing it, fix the date logic, **explicitly delete/move the bad row** in the lab cluster, and re-run backfill. Simply `INSERT`ing a copy on the right day does not remove the row on the wrong day; because their primary keys differ, both rows coexist.

### 8.2. Wrong Business Value

Suppose order `0003`'s status in V2 flips from `PAID` to `NEW`. Queries still succeed, row count and keys still match, yet comparing `CheckedOrder` fails.

To pinpoint discrepancies, compare by logical key `(customer_id, created_at, order_id)` and report `missingKeys`, `extraKeys`, and `valueMismatches` separately. In production, never put customer IDs or sensitive data into high-cardinality metric labels; keep details in access-controlled logs/reports.

### 8.3. Omitting a Source Partition

Remove `KH-03` from `sourceCustomers`. The job copies 6 rows while the test still expects 7 -> failure.

However, if both the job and the verifier use **the same incomplete list missing KH-03**, the comparison can falsely report a match. That is why you need an **independent inventory/checkpoint** or a mechanism proving full source partition coverage rather than relying solely on rows "successfully read."

### 8.4. Incomplete Key Components

If V2 is altered to key only by `(customer_id, order_day, created_at)` without `order_id`, the two `KH-02` orders sharing a timestamp overwrite the same row, leaving 6 rows. This is a **key design flaw** that no amount of retries or paging tweaks can fix.

## 9. Resuming After Failures and Handling Concurrent Writes

### 9.1. Idempotency in an Immutable-Source Lab

Under lab conditions:

- V1 receives no `UPDATE`/`DELETE` during migration.
- V2 is written solely by backfill, with no other business writers.
- The same source row always computes the exact same V2 key and values.

Thus, after a mid-run crash, re-running `migrateCustomer("KH-02")` fills in unwritten rows while rewriting already-copied keys with identical values. Always run **full reconciliation** after resuming; relying solely on job counters is insufficient.

Do not generalize this property to all systems: rewriting identical values can alter write timestamps and TTLs, affecting conflict resolution against other writers. Idempotency at the **logical value level in a frozen fixture** does not mean total equivalence for timestamps, TTLs, or tombstones.

### 9.2. When Live Writes Occur: Solving the Data Race

Suppose the app updates an order's `status` from `NEW` to `PAID` after backfill already read the old value. If backfill writes `NEW` to V2 after the live writer wrote `PAID`, the stale value can win by write timestamp. Adding backfill threads or retries never solves a **stale write**.

In production, pick and verify an appropriate strategy:

1. **Maintenance window:** pause/restrict writes, pin a watermark, copy data, reconcile, cut over, then resume writes. Easiest to prove if downtime is acceptable.
2. **Dual-write + reconciliation:** write to both V1/V2, track per-branch failures, synchronize using business versions, and apply bounded retries; never assume two writes to different tables form an atomic transaction.
3. **Replayable CDC/event log:** capture mutations and deletes after a snapshot, backfill history, then catch up deltas to the watermark; prove ordering, retention, and consumer crash recovery.

Cassandra relies on timestamps and last-write-wins conflict resolution; `LOGGED BATCH` is not a general business transaction for multi-partition migrations. When tables use TTLs or tombstones, backfill must preserve expiration policies and avoid resurrecting deleted records.

### 9.3. Durable Checkpoints

At scale, never track progress solely in a `long copied` variable. Each checkpoint record should capture:

| Checkpoint Field | Purpose |
| --- | --- |
| `migration_id` and schema version | Identifies the migration run and transformation rules |
| Work unit (partition/token range) | Tracks processed scope |
| Start/end markers and row counts | Tracks progress |
| Status `COPYING / VERIFYING / VERIFIED / FAILED` | Distinguishes "writes issued" from "reconciled" |
| Watermark / delta position | Enables catching up concurrent changes where applicable |
| Source/target checksums or manifests | Detects scoped discrepancies |
| Retry count and error summary | Enables controlled resumption |

Mark `VERIFIED` only after reading back target data and validating completeness for that work unit. With multiple workers, use claims/leases so two workers never process the same slice concurrently. If storing checkpoints in Cassandra, design the checkpoint partition key, conditional writes/LWT, and consistency carefully; never assume more workers always improve throughput.

## 10. Large Scale: Never Scan an Entire Table in One API Request

The lab reads three partitions using a tiny inventory. For tables with millions of partitions, adapt the approach:

- Build a complete source inventory from verified business key lists, token-range scans, or suitable bulk/Spark tooling.
- Shard work into checkpointable ranges with rate limiting.
- Use driver paging state/fetch size on reads; never assume SQL offsets or attach `ALLOW FILTERING` across the table.
- Cap concurrent requests to cluster capacity while watching p95/p99 latency, timeouts, in-flight counts, and compactions.
- Reconcile per partition/day using row counts and normalized hashes, then inspect full keys/values on mismatched ranges.
- Detect **extra rows outside expected target partitions**; checking only source-listed partitions without scanning V2 inventory can miss rows routed to the wrong day.
- Never run `SELECT COUNT(*)` across a production table as if it were free.

Reconciling live mutable data also requires a logical watermark snapshot. Cassandra does not provide a cross-partition transactional snapshot simply because source and target queries run simultaneously. To confirm real discrepancies, control the write window or replay deltas up to an agreed watermark.

## 11. Testing Performance, Consistency, and Paging

### 11.1. Paging Differs from `LIMIT`

In the backfill code, `setPageSize(128)` lets the driver fetch pages incrementally. It does not restrict the job to copying only 128 rows. Create an extra fixture with over 128 orders for one customer to verify every page is traversed and all rows reach the right days.

For repositories returning `Slice` or Spring Data Cassandra paging, test continuation via paging state/tokens. Never default to SQL-style offsets. Once switched to V2, cursors issued for V1 queries are invalid for V2 queries; the API must handle legacy cursors gracefully.

### 11.2. Consistency Levels Do Not Prove Completeness

Single-node Cassandra Testcontainers tests verify CQL, mappings, and backfill logic, without simulating full distributed behavior. In multi-node environments, specify replication factor and consistency levels for source reads, target writes, and verification reads. For example, writing at `LOCAL_QUORUM` requires enough replicas per that datacenter's rules; a single UP node does not guarantee write success.

Even when every statement succeeds at the configured consistency level, the job can still drop rows if the inventory is incomplete or keys are transformed wrongly. Thus, **replica consistency** and **migration completeness** are two separate checks.

### 11.3. Monitoring During Cutover

| Signal | Meaning | Action When Abnormal |
| --- | --- | --- |
| Partitions/sec, rows/sec | Job progress | Inspect bottlenecks and checkpoints |
| Missing/extra/value mismatches | Data quality | Halt cutover and diagnose discrepancies |
| CQL timeouts/retries | Read/write stability | Lower concurrency, inspect coordinators/replicas |
| Driver in-flight/pool and p95/p99 | Client load and latency | Tune page size, worker count, and throttling |
| Disk, compaction, tombstones | Cluster impact | Throttle or pause if SLOs are threatened |
| API error rate / paging errors | User impact | Hold or revert feature flag if needed |

Never raise timeouts or add `ALLOW FILTERING` as a knee-jerk fix when a job slows down. Inspect partition keys, hot partitions, page sizes, concurrency, and cluster resources.

## 12. Switching Read Traffic and Recovery Plans

### 12.1. Safe Pre-Cutover Sequence

A practical rollout flow:

```mermaid
flowchart TD
  A[Backup + verify V1 restore] --> B[Create V2 schema via migration role]
  B --> C[Backfill by inventory + checkpoint]
  C --> D[Reconcile keys, values, order_day, and delta]
  D --> E{Criteria passed?}
  E -- No --> F[Halt cutover, fix, and re-run]
  E -- Yes --> G[Canary V2 reads behind feature flag]
  G --> H{Latency and data stable?}
  H -- No --> I[Revert reads to V1 if still complete]
  H -- Yes --> J[Expand V2 reads and monitor]
  J --> K[Retain V1 and backups per retention policy]
```

Never drop V1 immediately after initial tests pass. Keep an observation window aligned with rollback capabilities, backup schedules, and older app versions still hitting the legacy table.

### 12.2. When Can You Roll Back to V1?

| Failure Moment | Immediate Read Rollback to V1 Possible? | Reason |
| --- | --- | --- |
| Before cutover; V1 remains canonical writer | Usually yes | V1 still holds the latest data |
| Reading V2 while dual-writing fully to V1 | Conditionally | Must verify zero missed deltas in V1 |
| Stopped writing V1; writing V2 only | **No** | V1 is missing new writes; needs reverse sync/replay |
| V1 dropped or corrupted | No | Requires backup restore plus appropriate delta recovery |

Rolling back code does not automatically restore data. If V1 stopped receiving new writes, flipping a feature flag back to V1 hides newly created orders even though they exist in V2. Solve reverse synchronization before reverting read traffic.

### 12.3. Backups Before Destructive Changes

Before any real migration, take verified snapshots/backups and preserve schemas, metadata, topology/RF, and restore procedures. `nodetool snapshot` creates **per-node** SSTable snapshots; it does not produce an off-cluster cluster-wide copy or a globally consistent point-in-time snapshot under live writes.

For production, ship checksummed backups to external storage and rehearse restores. Recovery Point Objective (RPO) and Recovery Time Objective (RTO) dictate whether incremental backups, event/CDC replay, or write freezes are needed at migration cutover. When restoring, restore V1 data into a compatible schema first; never load V1 SSTables directly into a V2 table with a different primary key.

## 13. Grading Criteria and Acceptance Rubric

Consider the lab complete when all of the following evidence is present:

| Criterion | Passing Standard |
| --- | --- |
| Correct schema | V1 has partition key `customer_id`; V2 has `(customer_id, order_day)` |
| Fixture data | V1 holds exactly 7 rows across 3 customers |
| Backfill | V2 holds 7 rows across 5 UTC-day partitions |
| Complete keys | Both KH-02 orders with identical timestamps and different UUIDs exist |
| Accurate values | `status`/`total`/`created_at` match V1 after normalization |
| Spring Data testing | V2 repository reads exact partitions by customer and day |
| Negative tests | Wrong day, wrong status, or omitted customer causes reconciliation failure |
| Resumability | Can resume after mid-run stop under immutable fixture conditions |
| Risk awareness | Can explain why the raw job cannot be used as-is under concurrent writes |
| Go/No-Go | Includes checkpoints, delta reconciliation, backup, rollback, and performance thresholds |

Self-check checklist:

- [ ] Every V1 row maps to **one unique V2 key** with all key components populated.
- [ ] V2 dates are always computed from `created_at` in UTC.
- [ ] Source inventory completeness is verified, not merely listing a few customers.
- [ ] Verified **missing rows, extra rows, mismatched values, and wrong partitions**, not just total count.
- [ ] Tested equal-timestamp rows, midnight boundaries, and multi-partition reads.
- [ ] Job uses prepared statements, bounded page size, and never loads massive datasets into RAM.
- [ ] Never marks a backfill unit complete before reconciliation succeeds.
- [ ] Has a plan for `UPDATE`/`DELETE`/TTL and incoming writes during migration.
- [ ] Tested V2 queries/repositories, paging, consistency, and latency appropriately.
- [ ] Has rehearsed backup/restore and clear V1 rollback criteria prior to destructive steps.

## 14. Extension Exercises

**Exercise A — Resuming after failure:** modify the job to deliberately stop after KH-02's second row. Resume the unverified portion and verify the final dataset still has exactly 7 rows without creating wrong-day duplicates. Ensure code marks only genuinely verified ranges rather than merely counting `INSERT` executions.

**Exercise B — Migrating with TTL:** add a column written with a TTL and seed a nearly expired record. Define explicitly how remaining expiration time is preserved in V2. Prove the backfill does not reset a full TTL onto data that only had seconds left.

**Exercise C — Simulating a write race:** while backfill runs, change order `0003`'s `status`. Observe how V2 can end up holding stale data. Propose business versioning, a stop-the-world cutover, or delta catch-up before switching reads; document conflict-resolution rules.

**Exercise D — Multiple pages:** seed more than 128 orders in one V1 partition, keep `setPageSize(128)`, and verify every row migrates to V2. Then query per day via the repository and test paging state as supported by Spring Data Cassandra/the driver.

**Exercise E — Large-scale data completeness:** replace the fixed three-customer list with an independently verifiable inventory, shard work by checkpoints, and produce `missing/extra/mismatch` reports per partition group. Explain why a full-table `SELECT COUNT(*)` or comparing raw totals is insufficient.

**Key takeaway:** a Cassandra migration is a problem of **redesigning data around queries** while preserving business invariants as storage keys change. Spring Data Cassandra handles entity mapping, repositories, and CQL execution; inventory completeness, backfill correctness, consistency, paging, and recoverability must all be proved through data and testing. Cut over only when both functional verification and recovery plans pass.
