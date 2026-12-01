# Reducing Round Trips with Set-Based Processing Instead of Row-by-Row

## Learning Objectives

After this lesson, you can:

- Identify row-by-row processing patterns and N+1 phenomena that inflate round trips between application and database.
- Convert read/write loops into set-based SQL statements when business semantics allow.
- Choose among single set-based statements, multi-row statements, JDBC batching, and bulk load tools.
- Design transactions, batch sizes, and error-handling strategies suited to data volume.
- Measure round trips, throughput, latency, locks, logs, and resources to verify effectiveness.

## 1. Why Do Round Trips Affect Performance?

Applications typically communicate with databases over a network or protocol layer. Every command sent and awaited incurs fixed overhead: request encoding, network transmission, protocol handling, plan compilation or lookup, execution, result transmission, and driver-side data conversion.

When an application processes thousands of records by sending one statement per record, this fixed overhead repeats thousands of times. Even if each SQL statement takes only a few milliseconds, total round-trip wait time can dominate business latency.

For example, an application needs to update the status of 1,000 orders. A sequential approach may send 1,000 separate UPDATE statements. If each round trip has an average network and protocol latency of 2 ms, sequential waiting alone can consume around 2 seconds, before even counting server execution and result processing. This is an illustrative calculation; actual time depends on driver, connection, network, server, and pipelining capabilities.

Set-based processing describes the desired change across a set of rows and lets the database engine perform the work close to where data is stored. Rather than driving row by row from the application, the application sends one statement or a small number of appropriately sized batches.

Within DATABASE_PERFORMANCE, reducing round trips is part of SQL and workload optimization. Gains must be evaluated alongside row counts processed, data transferred, lock hold duration, transaction logs, and concurrent load levels.

## 2. Row-by-Row Processing and the N+1 Pattern

### Row-by-Row Query Loops

For example, an application fetches a list of orders and then queries each customer individually:

```java
List<Order> orders = orderRepository.findRecentOrders();

for (Order order : orders) {
    Customer customer = customerRepository.findById(order.getCustomerId());
    order.setCustomerName(customer.getName());
}
```

If the list has N orders, the application may send one query for orders plus N queries for customers. Total queries are roughly `1 + N`. This is the N+1 pattern.

The problem is not merely statement count. The loop can:

- Generate many network round trips and protocol context switches.
- Repeat identical lookups for keys seen earlier.
- Hold connections longer as the application continuously issues commands.
- Create high planning, logging, and statement-management overhead.
- Scale latency linearly with record count and blow up as data grows.

### Using JOIN to Fetch Related Data in One Pass

```sql
SELECT
    o.order_id,
    o.created_at,
    o.total_amount,
    c.customer_name
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.created_at >= ?
ORDER BY o.created_at DESC;
```

This query retrieves needed information in a single JOIN. The optimizer can choose nested loop, hash join, or merge join depending on data size, statistics, and indexes. The application avoids sending an extra query per customer.

If you only need to check whether a related row exists, EXISTS expresses intent more clearly than JOIN and avoids row multiplication. If you need child lists, use JOIN, a key-set query, or a second batched query rather than one query per record.

### Batching by Key Set

When you cannot or do not want to JOIN all data, the application can collect keys and issue a query using `IN` or a parameter table:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE customer_id IN (?, ?, ?, ?, ?);
```

This issues one query for a group of customers. With large key counts, chunk into batches to avoid parameter-count limits, overly long SQL strings, or poor plans. Some DBMSs support array parameters, table-valued parameters, temporary tables, or staging tables that fit better than huge IN lists.

## 3. Converting UPDATE Loops into a Set-Based Statement

Suppose an application needs to increase shipping fees for pending orders in a region.

Row-by-row loop:

```java
for (Long orderId : orderIds) {
    orderRepository.increaseShippingFee(orderId, 5000);
}
```

Each iteration may issue an UPDATE. If the same rule applies to the whole set, express it directly in SQL:

```sql
UPDATE orders
SET shipping_fee = shipping_fee + 5000
WHERE region_id = ?
  AND status = 'PENDING';
```

A single statement describes the entire target row set. The database can filter, lock, and update rows according to its plan, avoiding separate round trips per ID.

### Updating with Distinct Values per Row

If each order has its own adjustment, pass a dataset into the statement. PostgreSQL example using `VALUES`:

```sql
UPDATE orders AS o
SET shipping_fee = v.new_fee
FROM (VALUES
    (101, 15000),
    (102, 18000),
    (103, 12000)
) AS v(order_id, new_fee)
WHERE o.order_id = v.order_id;
```

Each `order_id` in the source must appear at most once. If the source has duplicate keys, update results can be non-deterministic relative to application intent or DBMS-dependent. Deduplicate or enforce uniqueness before updating.

For very large lists, do not build a massive VALUES statement. Load data into a temporary/staging table, add appropriate key constraints, and JOIN the target table with the staging table.

## 4. Multi-Row INSERT and Bulk Load

### Multi-Row INSERT

Instead of sending one INSERT per row:

```sql
INSERT INTO order_items (order_id, product_id, quantity)
VALUES (?, ?, ?);
```

insert multiple rows in a single statement when supported by DBMS and driver:

```sql
INSERT INTO order_items (order_id, product_id, quantity)
VALUES
    (1001, 501, 2),
    (1001, 502, 1),
    (1002, 503, 4);
```

Multi-row INSERT reduces statement count and round trips. However, huge statements can exceed parameter limits, packet sizes, or parser limits. They also create a larger failure unit: if one row violates a constraint, how the whole statement behaves depends on the DBMS and configuration.

### Bulk Load

When ingesting large data volumes, bulk tools are usually more efficient than ordinary INSERTs because they optimize data transfer, parsing, and batched writes.

| DBMS/tool | Common mechanism |
| --- | --- |
| PostgreSQL | `COPY` from file or stream into table |
| SQL Server | `BULK INSERT`, `bcp`, or `SqlBulkCopy` in .NET apps |
| MySQL | `LOAD DATA` from file or appropriate data stream |

Bulk load typically fits periodic data imports, syncing, staging loads, or ETL. Understand how the tool handles triggers, constraints, identity columns, per-row errors, transactions, and logging; never assume bulk load skips all constraints.

### PostgreSQL COPY Example

```sql
COPY staging_order_items (order_id, product_id, quantity)
FROM STDIN WITH (FORMAT CSV, HEADER TRUE);
```

The application or tool streams content via the COPY protocol. After loading staging, validate data and insert into the main table in one statement:

```sql
INSERT INTO order_items (order_id, product_id, quantity)
SELECT order_id, product_id, quantity
FROM staging_order_items
WHERE is_valid = TRUE;
```

This separates data transport from validation and application to the business table.

## 5. JDBC Batching and Batching Limits

Not everything can be rewritten as one set-based SQL statement. For instance, rows may need custom validation logic, stored procedure calls, or fixed prepared statement structures. JDBC batching lets you group multiple executions of the same PreparedStatement.

```java
String sql = "UPDATE orders SET status = ? WHERE order_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    connection.setAutoCommit(false);

    int batchSize = 500;
    int pending = 0;

    for (OrderUpdate update : updates) {
        ps.setString(1, update.status());
        ps.setLong(2, update.orderId());
        ps.addBatch();
        pending++;

        if (pending == batchSize) {
            ps.executeBatch();
            pending = 0;
        }
    }

    if (pending > 0) {
        ps.executeBatch();
    }

    connection.commit();
} catch (SQLException e) {
    connection.rollback();
    throw e;
}
```

This snippet illustrates batching inside one transaction. In production code, restore auto-commit state or use an appropriate transaction manager, close statements/connections properly, and handle errors per driver rules.

JDBC `executeBatch()` does not guarantee every driver collapses the entire batch into a single round trip or single SQL statement. Some drivers have options to rewrite batched INSERTs into multi-row INSERTs; behavior depends on driver and configuration. Check driver documentation and measure actual network requests.

Batching reduces API calls and can reduce round trips, yet still executes multiple logical operations. If all rows can be updated with a single UPDATE, set-based SQL usually lets the optimizer see the whole dataset and pick a better plan.

## 6. Choosing Among Set-Based SQL, Batching, and Bulk Load

| Approach | Best suited when | Considerations |
| --- | --- | --- |
| Single set-based SQL | One rule applies to the row set; can use JOIN, UPDATE, DELETE, or INSERT ... SELECT | Plan may touch large sets; must control lock scope and affected rows |
| Multi-row INSERT/UPDATE | Data arrives in moderate chunks and each row has distinct values | Parameter, packet, SQL size limits, and error handling |
| JDBC/driver batch | Same statement executes repeatedly, hard to merge into one statement | Actual round trips depend on driver; control transactions and batch size |
| Temporary/staging table | Large input set needing JOINs, validation, or transforms before applying | Staging load, index, cleanup, and session/transaction lifecycle costs |
| Bulk load | High-volume data ingestion or ETL | Constraint, trigger, logging, error, and consistency policies |

Choose based on row count, operation uniformity, atomicity requirements, DBMS capabilities, and logic complexity. The largest batch is not always the fastest.

## 7. Using Staging Tables for Large Datasets

Staging tables are useful when an application receives tens of thousands or millions of input records. Instead of stuffing every value into one huge SQL string, the application loads data via stream or batch, then executes a set-based JOIN.

PostgreSQL example:

```sql
CREATE TEMP TABLE incoming_order_updates (
    order_id BIGINT PRIMARY KEY,
    new_status VARCHAR(20) NOT NULL
) ON COMMIT DROP;

-- Load multiple rows into incoming_order_updates using COPY

UPDATE orders AS o
SET status = u.new_status
FROM incoming_order_updates AS u
WHERE o.order_id = u.order_id
  AND o.status <> u.new_status;
```

The primary key on staging guarantees each order_id appears once and can support the JOIN. `ON COMMIT DROP` drops the temporary table when the transaction commits in PostgreSQL; keep the same transaction and connection across loading and updating.

Staging tables also allow pre-application validation:

- Received row count and duplicate key counts.
- Keys missing from the target table.
- Invalid values or business rule violations.
- Expected number of rows to be updated.
- Changes conflicting with current state.

On SQL Server, temporary tables or table-valued parameters can be used; MySQL can use temporary tables or regular staging tables depending on ingestion architecture. Syntax and lifecycle differ by product.

## 8. UPSERT and Dataset Synchronization

When inserting new rows or updating existing ones, an UPSERT statement can replace a check-then-INSERT/UPDATE loop.

### PostgreSQL

```sql
INSERT INTO inventory (product_id, quantity)
VALUES
    (501, 20),
    (502, 35),
    (503, 12)
ON CONFLICT (product_id)
DO UPDATE
SET quantity = EXCLUDED.quantity;
```

`ON CONFLICT` uses a unique constraint or unique index to detect conflicts. If the source contains multiple rows with the same key in one statement, PostgreSQL may raise an error because the same target row would be affected multiple times; deduplicate and establish precedence rules before UPSERT.

### MySQL

MySQL supports `INSERT ... ON DUPLICATE KEY UPDATE` for conflicts on unique or primary keys:

```sql
INSERT INTO inventory (product_id, quantity)
VALUES
    (501, 20),
    (502, 35),
    (503, 12)
ON DUPLICATE KEY UPDATE
    quantity = VALUES(quantity);
```

Syntax for referencing new row values has changed across MySQL versions; `VALUES(column)` is deprecated in newer releases and row aliases can be used per version syntax. Check exact version documentation before deploying.

### SQL Server

On SQL Server, you can use a staging table and execute UPDATE for matching rows and INSERT for missing rows inside an appropriate transaction. When concurrent sessions may insert the same key, design unique constraints and locking/isolation to handle race conditions. Do not assume an `IF NOT EXISTS THEN INSERT` pattern is safe without concurrency protection.

MERGE has concurrency, trigger, and version-specific details requiring careful evaluation. For simple logic, separate UPDATE and INSERT inside a transaction backed by a unique constraint are often easier to control; choose patterns per documentation and testing.

UPSERT reduces round trips yet does not automatically resolve business conflicts. Clearly define whether updates overwrite, accumulate, apply only for newer versions, or reject stale updates.

## 9. Set-Based DELETE and High-Volume Processing

If all expired records must be deleted, a conditional DELETE can be far more efficient than a loop deleting ID by ID:

```sql
DELETE FROM session_records
WHERE expires_at < CURRENT_TIMESTAMP;
```

However, deleting millions of records in one large transaction can hold locks for a long time, generate massive transaction logs/WAL, increase replication lag, create many dead tuples, or pressure storage.

When chunking is needed, batch by a stable key and deterministic predicate—PostgreSQL example:

```sql
WITH batch AS (
    SELECT session_id
    FROM session_records
    WHERE expires_at < CURRENT_TIMESTAMP
    ORDER BY session_id
    LIMIT 5000
)
DELETE FROM session_records AS s
USING batch AS b
WHERE s.session_id = b.session_id;
```

The application can repeat the statement in batches, commit each group, and stop when no rows remain. `session_id` must be a stable key and the batch selection predicate must align with an index. Design ways to prevent multiple workers from hitting the same rows, such as `SKIP LOCKED` when appropriate for the DBMS and task semantics.

Batched deletes reduce transaction hold time and log burst size, yet change atomicity: earlier batches remain committed even if a later batch fails. If business rules demand all-or-nothing, evaluate a large transaction or design compensating/recovery procedures.

## 10. Transactions and Batch Size

Batch size is the number of records or operations sent in a group. Batches that are too small increase round trips and overhead; batches that are too large increase memory, request size, transaction duration, locks, logs, and rollback cost.

Choose batch size based on:

- Bytes per row and total network payload.
- Driver/DBMS parameter, packet, and statement size limits.
- Execution time and transaction duration.
- Number of locked rows and contention level.
- Log write speed, I/O, and replication rate.
- Error handling, retry, and resume capabilities.

You can start testing sizes like 100, 500, 1,000, or 5,000 rows depending on record size, then measure. These are testing starting points, not universal defaults.

### One Transaction or Multiple Transactions?

Keeping all batches in one transaction preserves atomicity for the whole set, yet the transaction can grow very long. Committing per batch reduces resource hold times and persists progress, yet data may exist in a partially updated state.

Decide based on business requirements:

- If all rows must change together, use an enclosing transaction and provision sufficient resources.
- If partial progress is acceptable, commit per batch and record checkpoints.
- If safe re-runs are needed, design idempotent operations or track processing state.
- If multiple workers run, partition keys or data ranges to avoid duplicate work and reduce contention.

## 11. Error Handling and Retries in Batches

A batch may fail due to constraint violations, deadlocks, timeouts, dropped connections, or a data error on a single row. Define rollback boundaries and how to isolate failing rows.

Important principles:

- Log batch ID, key range, expected row count, and processed row count.
- Do not assume `executeBatch()` returns identical results across all drivers; JDBC throws `BatchUpdateException` and update-count arrays may contain success, unknown, or error codes depending on the driver.
- When a transaction fails, roll back strictly at the transaction boundary; never reuse a connection in an errored state without rolling back/recovering.
- Retry only transient errors like deadlock victims or connection drops per policy; never infinitely retry bad data or constraint violations.
- Retries must be safe when part of an operation may already have committed or commit outcome is uncertain due to a connection drop.

Idempotency can be achieved via unique business keys, well-defined upserts, batch tracking tables, or version-conditioned updates. For instance, `SET status = 'PAID'` is much safer to repeat than `SET balance = balance + amount`, which double-adds if executed twice.

## 12. When Set-Based Is Not the Best Choice

Set-based processing usually cuts round trips, yet some situations warrant row-level logic or smaller chunks:

- Each row must call an external service or different business workflow.
- Processing rules depend on prior step outcomes that cannot be expressed safely in SQL.
- A single set-based transaction would lock too many rows or generate unacceptable log volume.
- Errors must be isolated per row so valid rows continue processing.
- Datasets are so large that streaming or partitioning is needed to bound memory.

In these cases, use grouped batches or workers. The goal remains reducing round trips and bounding work units rather than forcing every rule into one giant SQL statement.

## 13. Measuring the Effectiveness of Reducing Round Trips

Do not measure only total run time. Break down components:

| Metric | Meaning |
|---|---|
| Round trips or execute count | How many times the application communicates with the database |
| Rows affected / rows per second | Volume of work completed |
| p50/p95/p99 latency | Typical latency and slow tail |
| CPU and logical reads | Server-side processing cost |
| Physical I/O and bytes transferred | Storage I/O and network transfer cost |
| Transaction duration | Time holding transactions and resources |
| Lock waits/deadlocks | Contention from set or batch updates |
| Log/WAL generation | Log volume from data changes |
| Replication lag | Impact of write volume on replicas |
| Error/retry rate | Stability when batches hit errors |

Comparison example:

| Approach | Command count | Total time (illustrative) |
|---|---|---:|
| Row-by-row UPDATE | 1,000 | 2,800 ms |
| JDBC batch of 100 rows | 10 batches | 620 ms |
| Single conditional UPDATE | 1 | 180 ms |

These figures are illustrative. A single set-based UPDATE can be fastest when all rows share one rule, yet if it locks broad ranges and triggers lock contention, batching can deliver better overall throughput.

### Designing a Fair Benchmark

1. Use the same dataset, initial state, and row count to process.
2. Use identical concurrency and equivalent connections.
3. Separate warm-up from the measurement window and run multiple trials.
4. Record actual round trips rather than inferring from API calls.
5. Measure both application side and database server side.
6. Verify final data state matches across every approach.
7. Evaluate both single-run latency and multi-worker throughput.

## 14. Workflow for Moving from Row-by-Row to Set-Based

1. **Find query loops.** Use logs, traces, or stats to spot identical query fingerprints called repeatedly per row.
2. **Define business goals.** Document target row sets, conditions, update rules, and expected outputs.
3. **Check data relationships.** Identify unique keys, one-to-many relations, duplicate risks, and NULLs.
4. **Write set-based SQL.** Test JOIN, EXISTS, UPDATE FROM, INSERT SELECT, multi-row INSERT, or staging tables.
5. **Verify semantics.** Compare row counts, values, duplicates, ordering if required, and edge-case data behavior.
6. **Read execution plans.** Check access paths, join algorithms, estimated/actual rows, pages read, and operator spills.
7. **Choose transaction and batch sizes.** Balance round trips, atomicity, locks, logs, and retryability.
8. **Measure the workload.** Compare round trips, throughput, p95/p99, CPU, I/O, logs, lock waits, and replication lag.
9. **Roll out with monitoring.** Track affected rows, errors, transaction duration, and data correctness.
10. **Preserve recoverability.** Record checkpoints or design idempotency when committing multiple batches incrementally.

## 15. End-to-End Example: Bulk Status Updates

Suppose an input file contains new statuses for 200,000 orders. Each entry has order_id and new_status.

Row-by-row approach:

```java
for (OrderUpdate u : updates) {
    orderRepository.updateStatus(u.orderId(), u.status());
}
```

Batch approach:

```java
for (List<OrderUpdate> batch : partition(updates, 500)) {
    orderRepository.batchUpdateStatus(batch);
}
```

Staging and set-based approach:

```sql
-- Load file into staging_order_status using a bulk load tool

UPDATE orders AS o
SET status = s.new_status
FROM staging_order_status AS s
WHERE s.order_id = o.order_id
  AND o.status IS DISTINCT FROM s.new_status;
```

`IS DISTINCT FROM` is PostgreSQL syntax for NULL-safe inequality; other DBMSs may use different syntax. Staging needs a unique constraint on order_id to guarantee each order has one unique input status.

To pick an approach, measure:

- Staging load time and UPDATE time separately.
- Round trips, rows affected, and bytes transferred.
- Lock waits, deadlocks, and transaction log/WAL.
- Replication lag and any resulting vacuum or maintenance overhead.
- Behavior when an order_id does not exist or a status is invalid.

If all 200,000 orders must update as a single atomic change, one set-based transaction may fit, though logs and locks must be evaluated. If incremental processing is acceptable, splitting staging into key batches and storing checkpoints bounds resource usage.

## 16. Common Mistakes

- **Just turning a loop into one gigantic SQL statement.** Oversized statements can breach packet/parameter limits and create heavy transactions.
- **Assuming JDBC batching is always one round trip.** Behavior depends on driver and config; measure or inspect protocol traces.
- **Increasing batch size without measuring.** Large batches can increase lock duration, memory, logs, and rollback cost.
- **Using JOIN when only existence is needed.** Can multiply rows; EXISTS usually expresses intent accurately.
- **Not deduplicating input keys.** Multiple staging rows with the same key can make UPDATE/UPSERT non-deterministic or fail.
- **Not checking affected row counts.** A buggy WHERE clause can update far too many or too few rows.
- **Committing per batch without checkpoints.** On failure, you lose track of what finished and retries may reprocess work.
- **Retrying every error.** Permanent data errors do not heal themselves; infinite retries amplify load.
- **Ignoring deadlocks and locks.** A set-based UPDATE can lock large row sets and contend with other transactions.
- **Evaluating solely by single-query duration.** Measure throughput and p95/p99 under concurrent load.

## 17. Pre-Deployment Checklist

- [ ] Identified the loop causing N+1 or excessive round trips.
- [ ] Evaluated JOIN/EXISTS or set-based UPDATE/DELETE/INSERT.
- [ ] Verified new SQL preserves cardinality, NULLs, and business rules.
- [ ] Deduplicated input data and validated keys.
- [ ] Chose multi-row statements, JDBC batching, staging, or bulk load based on scale.
- [ ] Benchmarked batch size with representative payloads and concurrency.
- [ ] Aligned transaction boundaries with atomicity and recovery requirements.
- [ ] Defined error handling, retries, idempotency, and checkpoints.
- [ ] Inspected execution plans and indexes supporting set-based queries.
- [ ] Measured round trips, throughput, p50/p95/p99, CPU, I/O, and logs.
- [ ] Monitored lock waits, deadlocks, replication lag, and post-deploy errors.
- [ ] Verified final data correctness and expected affected row counts.

## Conclusion

Set-based processing lets the database perform work close to where data lives and cuts repeated round trips between application and server. Replace N+1 patterns with JOIN, EXISTS, or set-based statements when semantics fit; use multi-row statements, driver batching, staging tables, or bulk loads for large inputs. Choose batch sizes and transaction boundaries based on round trips, atomicity, locks, logs, and retryability. Finally, verify with execution plans and representative workloads, measuring throughput, latency, resources, and data correctness.
