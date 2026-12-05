# Tuning Batch Insert Size in Spring Batch

## 1. Why can raising batch insert size from 100 to 5,000 make a job slower?

A pipeline ingesting 20 million transactions into PostgreSQL uses four workers, each reading data, normalizing it, and writing via `JdbcBatchItemWriter`. At `chunkSize=100`, the system finishes in 28 minutes. The operations team bumps `chunkSize=5_000` thinking "fewer round-trips means faster execution." The outcome: memory consumption rises, each transaction holds connections longer, table/row locks stay held longer, a failing chunk forces re-running far more items, and total job duration climbs to 35 minutes.

Conversely, keeping `chunkSize=1` forces every item to pay transaction/commit, DB network, and framework overhead; that can also crawl.

**The problem is never picking the largest possible number.** You need to find a **sensible batch insert size for your workload, database, driver, transactions, concurrency, and SLA**, while guaranteeing accurate outputs across retries and restarts.

The lesson **"Tuning Batch Insert Size"** belongs to the **Configuration Tuning** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models; measuring bottlenecks, guaranteeing thread safety, retry/restart behavior, operating jobs, and choosing architectures based on real resources.

After completing this lesson, you will be able to:

1. Distinguish **Spring Batch chunk size**, **JDBC batch size**, **Hibernate JDBC batch size**, multi-row `INSERT` statement size, and request/message size.
2. Understand `JdbcBatchItemWriter`, `PreparedStatement.addBatch()`/`executeBatch()`, and how transaction commits impact throughput.
3. Configure writers and worker steps in Spring Batch 5.2.x with PostgreSQL without confusing `executeBatch` with commit.
4. Pick a starting point, measure throughput, latency, allocations, WAL, locks, and pool pressure, and identify saturation points.
5. Test `chunkSize` and JDBC batch size values separately instead of changing multiple variables at once.
6. Tune around row width, indexes, `ON CONFLICT`, primary key generation, JPA/Hibernate, native SQL, and driver rewrites.
7. Budget resources when multiple workers/partitions run concurrently and check retry/rollback impacts.
8. Write performance tests **with data reconciliation** verifying idempotency, checkpoints, and restarts before production.

**Example assumptions:** Java 17+, Spring Batch 5.2.x, Spring Boot 3.x, Spring JDBC, PostgreSQL, JUnit 5, Testcontainers. For Spring Batch 6.x/Spring Boot 4.x, Spring Data JPA, or other databases/JDBC drivers, verify APIs and settings against your project. Batch size numbers below are **experimental test points**, not universal rules.

## 2. "Batch insert size" has at least five meanings

In a tuning discussion, saying "set batch size = 500" does not specify what actually changed.

| Concept | Configuration layer | Meaning | Primary impact |
|---|---|---|---|
| **Chunk size** | Spring Batch `StepBuilder.chunk(n, txManager)` | Read/process/write up to `n` items inside one chunk transaction (modulo filtering/skipping/EOF and special policies) | Commit frequency, checkpoints, memory, rollback/replay |
| **JDBC statement batch size** | `PreparedStatement.addBatch()` / `executeBatch()` or writer wrapper | Parameter sets sent in one JDBC batch call | JDBC/driver overhead, DB round-trips |
| **Hibernate JDBC batch size** | `hibernate.jdbc.batch_size` | Compatible DML statements grouped into a JDBC batch by Hibernate | ORM SQL grouping, flushes, memory/ID strategy |
| **Multi-row INSERT size** | SQL `INSERT INTO ... VALUES (...), (...)` | Rows packed into **one** SQL statement | SQL parse/bind counts, driver/server limits |
| **Remote message/broker batch size** | Spring Integration/JMS/Kafka/transport | Items/chunks/requests packed or delivered in one message/batch per model | Broker payloads, in-flight volume, retries, and backpressure |

**Never conflate layers:** `chunk(500)` does not set `hibernate.jdbc.batch_size=500`. With standard `JdbcBatchItemWriter`, the writer receives a `Chunk` and builds a JDBC batch from its received items; in ordinary chunk-oriented flows, the JDBC batch call roughly contains **the chunk's output items**, not an independent inner writer batch limit. If you need `executeBatch` capped at 100 inside a 500-item chunk, implement/customize the writer or pick a batching mechanism supporting split calls; the chunk transaction still spans all 500 items.

### 2.1. A chunk does not always insert exactly n rows

Example with `chunk(500)`:

~~~text
Reader:                    500 input items
ItemProcessor:             30 items filtered (return null)
ItemWriter receives:       470 items
ON CONFLICT DO NOTHING:    20 business keys already present
PostgreSQL new rows:       450
Spring Batch writeCount:   reflects writer items per lifecycle (not
                           new row count from the database)
~~~

Hence "500 rows per batch" holds only when zero items are filtered, the writer receives every item, zero duplicates exist, and the database actually inserts them all.

### 2.2. Commit units and network units are not the same

~~~mermaid
flowchart LR
    R["ItemReader"] --> P["ItemProcessor"]
    P --> C["Spring Batch chunk (n items)"]
    C --> W["ItemWriter"]
    W --> J["JDBC addBatch / executeBatch"]
    J --> D[(PostgreSQL)]
    C --> T["Transaction COMMIT or ROLLBACK"]
    T -.-> D
~~~

`executeBatch()` can transmit multiple statements to the DB **before the transaction commits**. An exception in the writer, transaction callback, or DB commit can roll back every write in that chunk transaction. **A successful JDBC batch does not mean data is committed.**

## 3. Why does batching boost throughput?

Inserting item by item pays per-interaction overhead: method calls, parameter binding, wire protocol, SQL execution, and transaction management. Batching reduces the combinable overhead, yet **it does not eliminate row-write or index-maintenance costs**.

A rough model:

\[
T(N,B)\approx
N t_{\mathrm{row}}+
\left\lceil \frac{N}{B}\right\rceil t_{\mathrm{batch}}+
\left\lceil \frac{N}{C}\right\rceil t_{\mathrm{commit}}+
T_{\mathrm{contention}}+
T_{\mathrm{framework}}
\]

Where:

- `N` is output items, `B` is items per JDBC batch call, `C` is items per chunk transaction.
- `t_row` is per-row DB processing/writing cost, which varies if row widths differ.
- `t_batch` is fixed per-batch/round-trip overhead amortizable by grouping.
- `t_commit` is transaction/commit overhead.
- `T_contention` captures locks, WAL/I/O, index contention, and pool waits; **it can climb as batch/chunk sizes and worker counts grow**.
- This is an **explanatory model**, not an exact PostgreSQL performance predictor.

If `B` grows too large:

- The driver holds many bind values in memory; network packets and statement payloads expand.
- The DB processes bigger statements/batches, adding CPU, memory, and WAL pressure.
- Transactions hold connections/locks longer when `C` rises alongside `B`.
- On failure, more items roll back and retry within the same chunk.
- A batch insert of just a few very wide rows can consume megabytes even when `B` is small.
- Large batches fail to help when bottlenecks lie in index updates, row locks, or downstream constraints.

### 3.1. Small vs. large chunk sizes: trade-offs

| Size | Pros | Cons/risks |
|---|---|---|
| Tiny (1–10) | Minimal memory, tiny failure rework, steady commits | Heavy commit/checkpoint/round-trip overhead |
| Medium (50–500) | Often a sensible starting sweep across workloads | Still depends on row width, driver, DB, concurrency |
| Large (1,000+) | Cuts chunk commits if DB has headroom | Huge transactions/rollbacks, long connection holds, big batch payloads |
| Very large (10,000+) | Useful for certain purpose-built bulk loads | Easily hits resource/parameter/payload caps, lock/WAL/GC, tail latency |

**Never treat this table as a fixed rule:** PostgreSQL writing narrow rows via `COPY` behaves completely differently from PostgreSQL writing 2 MiB/row JSONB with heavy triggers and multiple unique indexes. One system peaks at 100, another at 2,000, and another needs bulk `COPY` instead of JDBC batches.

### 3.2. Example transaction and JDBC batch counts

For 100,003 output items with zero filters/skips:

| Chunk size C | Theoretical chunks \(\lceil100003/C\rceil\) | If writer issues one JDBC batch/chunk, batch calls |
|---:|---:|---:|
| 1 | 100,003 | 100,003 |
| 50 | 2,001 | 2,001 |
| 100 | 1,001 | 1,001 |
| 250 | 401 | 401 |
| 500 | 201 | 201 |
| 1,000 | 101 | 101 |
| 5,000 | 21 | 21 |

These are **theoretical counts assuming one commit per chunk**, not actual transactions/JDBC round-trips once retries, skips, processor filters, driver rewrites, pool/metadata operations, or multi-step flows occur. Spring Batch's `StepExecution.commitCount` also carries specific lifecycle semantics and does not always equal the table above.

## 4. Business example: ingesting snapshot payment events

For reproducible benchmarks and restart tests, source data must remain **immutable throughout a `JobInstance`**. Use durable business keys rather than execution-attempt IDs.

### 4.1. PostgreSQL schema

~~~sql
CREATE TABLE source_payments (
    snapshot_key  VARCHAR(80) NOT NULL,
    payment_id    BIGINT NOT NULL,
    account_id    BIGINT NOT NULL,
    amount_cents  BIGINT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_key, payment_id)
);

CREATE TABLE posted_payments (
    snapshot_key  VARCHAR(80) NOT NULL,
    payment_id    BIGINT NOT NULL,
    account_id    BIGINT NOT NULL,
    amount_cents  BIGINT NOT NULL,
    posted_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_key, payment_id)
);
~~~

PostgreSQL's primary key `(snapshot_key, payment_id)` automatically creates a matching index, usually sufficient for range readers filtering `snapshot_key` and scanning `payment_id` intervals. **Never add redundant indexes on overlapping keys without evidence from `EXPLAIN`/workloads**: every extra index raises insert cost, memory, and WAL.

### 4.2. Reproducible fixture

~~~sql
INSERT INTO source_payments
    (snapshot_key, payment_id, account_id, amount_cents, created_at)
SELECT
    'insert-bench-001',
    n,
    MOD(n, 101),
    n * 10,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
FROM generate_series(1, 100003) AS g(n);
~~~

Expected **100,003 unique business keys** and total amount:

\[
\sum_{n=1}^{100003} 10n
=10\cdot \frac{100003\cdot 100004}{2}
=50\,003\,500\,060\ \text{cents}.
\]

Record `snapshotKey`, input count, amount sum, and primary keys. For pipelines that transform or filter, expected outputs must match the **business-processed set**, not blindly match the raw source.

### 4.3. Java 17 DTO

~~~java
public record Payment(
        String snapshotKey,
        long paymentId,
        long accountId,
        long amountCents) {}
~~~

Place the record in `Payment.java` in your application package. Subsequent examples assume `businessDataSource` and `businessTransactionManager` beans pointing to the PostgreSQL business database; metadata/`JobRepository` beans may share or separate datasources, but the worker chunk must wire the right transaction manager.

## 5. Configuring JdbcBatchItemWriter at the right boundary

### 5.1. Writer using named parameters

~~~java
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Configuration
public class PaymentWriterConfiguration {

    @Bean
    public JdbcBatchItemWriter<Payment> paymentWriter(
            @Qualifier("businessDataSource") DataSource businessDataSource) {

        return new JdbcBatchItemWriterBuilder<Payment>()
                .dataSource(businessDataSource)
                .sql("""
                    INSERT INTO posted_payments
                        (snapshot_key, payment_id, account_id, amount_cents)
                    VALUES
                        (:snapshotKey, :paymentId, :accountId, :amountCents)
                    ON CONFLICT (snapshot_key, payment_id) DO NOTHING
                    """)
                .itemSqlParameterSourceProvider(payment ->
                        new MapSqlParameterSource()
                            .addValue("snapshotKey", payment.snapshotKey())
                            .addValue("paymentId", payment.paymentId())
                            .addValue("accountId", payment.accountId())
                            .addValue("amountCents", payment.amountCents()))
                // Valid replay may affect 0 rows.
                .assertUpdates(false)
                .build();
    }
}
~~~

`JdbcBatchItemWriter` is a **JDBC batch** writer, not a manual `jdbcTemplate.update(...)` loop per item. When `write(Chunk<? extends Payment>)` runs, the writer executes JDBC batching over the parameter sets; SQL and driver govern how bytes travel on the wire.

**Why `assertUpdates(false)`?** With `ON CONFLICT DO NOTHING`, an already-existing row affects 0 rows, which can be a valid replay after restart/redelivery. If the business contract guarantees **all IDs are brand new and every `INSERT` must affect one row**, leaving `assertUpdates(true)` (builder/version default) catches 0-affected-row anomalies. Also understand driver update-count semantics: some drivers return `SUCCESS_NO_INFO` during batching, so never treat affected-row counts as a business checksum.

**Critical note:** `ON CONFLICT DO NOTHING` can also mask identical keys arriving with **differing payloads/amounts**. To catch data conflicts, enforce immutable snapshots, checksum/version checks, or SQL/business logic separating identical-payload duplicates from conflicting-payload duplicates. Idempotency never means silently ignoring conflicts.

### 5.2. Chunk writer wired to the chosen transaction

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class PaymentStepConfiguration {

    @Bean
    public Step paymentWorkerStep(
            JobRepository jobRepository,
            @Qualifier("businessTransactionManager")
                PlatformTransactionManager businessTransactionManager,
            JdbcCursorItemReader<Payment> paymentReader,
            JdbcBatchItemWriter<Payment> paymentWriter) {

        return new StepBuilder("paymentWorkerStep", jobRepository)
                .<Payment, Payment>chunk(250, businessTransactionManager)
                .reader(paymentReader)
                .writer(paymentWriter)
                .build();
    }
}
~~~

This is an illustrative **worker step** (reader in Section 6); define the `Job`, manager topology, and partition handler separately. `chunk(250)` is the **chunk tuning knob**, not `hibernate.jdbc.batch_size`. Without filtering/skipping, the writer typically receives up to 250 `Payment` items at a time and executes batch SQL inside the chunk transaction.

**Never add `@Transactional` onto `JdbcBatchItemWriter` to open an independent transaction.** The Step chunk transaction already defines the boundary; if the writer opens `REQUIRES_NEW` or an auto-commit connection, a chunk rollback **will not undo** business rows. Test explicitly by throwing after SQL execution before `COMMIT` prior to benchmarking.

## 6. Reader with checkpoints and fixed input ranges

Batch insert size cannot rescue a job that **double-reads or skips inputs**. Under partitioning, each worker must read an isolated range in deterministic order for clean restarts.

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PaymentReaderConfiguration {

    @Bean
    @StepScope
    public JdbcCursorItemReader<Payment> paymentReader(
            @Qualifier("businessDataSource") DataSource businessDataSource,
            @Value("#{jobParameters['snapshotKey']}") String snapshotKey,
            @Value("#{stepExecutionContext['fromInclusive']}") Long from,
            @Value("#{stepExecutionContext['toExclusive']}") Long to) {

        if (snapshotKey == null || snapshotKey.isBlank()
                || from == null || to == null || from >= to) {
            throw new IllegalArgumentException("Invalid snapshot/ID range");
        }

        return new JdbcCursorItemReaderBuilder<Payment>()
                .name("paymentRangeReader")
                .dataSource(businessDataSource)
                .sql("""
                    SELECT snapshot_key, payment_id,
                           account_id, amount_cents
                    FROM source_payments
                    WHERE snapshot_key = ?
                      AND payment_id >= ?
                      AND payment_id < ?
                    ORDER BY payment_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotKey);
                    ps.setLong(2, from);
                    ps.setLong(3, to);
                })
                .rowMapper((rs, n) -> new Payment(
                        rs.getString("snapshot_key"),
                        rs.getLong("payment_id"),
                        rs.getLong("account_id"),
                        rs.getLong("amount_cents")))
                .saveState(true)
                .build();
    }
}
~~~

**Preconditions:** `ExecutionContext` keys must be populated deterministically by the `Partitioner`, and the job must launch with an identifying `snapshotKey`. In a non-partitioned step, replace range bounds with job parameters or another reader. This snippet is a **worker reader** only—it does not create the manager, `Job`, or broker.

- `@StepScope` scopes the reader per **`StepExecution`** (via scoped proxy); it does not make it thread-safe if multiple chunk threads share one `StepExecution`.
- `[from,to)` is a half-open interval, preventing boundary duplicates across partitions.
- `ORDER BY payment_id` guarantees deterministic key order within the snapshot for meaningful checkpoints/restarts; input must stay **immutable** throughout the job.
- `JdbcCursorItemReader` holds internal cursor state and typically holds a JDBC connection while the step reads; count it in your Hikari pool budget.
- Raising `chunkSize` retains more `Payment` objects before commit; monitor memory, JDBC driver fetch behavior, and GC.

### 6.1. Chunk size differs from fetch size

`JdbcCursorItemReader` exposes `fetchSize`/driver fetch hints to tune how the driver pulls result-set blocks. It is **not** writer JDBC batch size or chunk size. For PostgreSQL cursor fetching, auto-commit/fetch preconditions apply; never assume `fetchSize(500)` alone makes the server stream 500-row blocks in all modes.

| Knob | Data direction | Tuning target |
|---|---|---|
| Reader `fetchSize` | DB → reader | Cut round-trips / right-size read buffers per driver |
| Chunk `chunk(n)` | Reader/process → transaction boundary | Commits / restarts / memory |
| Writer JDBC batch size | Writer → DB | Cut statement/driver/network overhead |
| Broker prefetch | Broker → remote worker | Bound in-flight messages |

Evaluate each knob independently with metrics. Reading from S3/files uses buffering distinct from JDBC; never confuse `fetchSize` with writer batching.

## 7. When you want JDBC batch size smaller than chunk size

Inside a 500-item chunk transaction, an application might want to send at most 100 parameter sets per `executeBatch` while **still committing all 500 items in a single transaction**.

Spring JDBC provides a matching overload:

~~~java
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class PaymentSplitBatchWriterConfiguration {

    @Bean("splitBatchPaymentWriter")
    public ItemWriter<Payment> splitBatchPaymentWriter(
            @Qualifier("businessJdbcTemplate") JdbcTemplate jdbc,
        @Value("${app.insert.jdbc-batch-size:100}") int jdbcBatchSize) {

        if (jdbcBatchSize <= 0) {
            throw new IllegalArgumentException(
                    "app.insert.jdbc-batch-size must be positive");
        }

        return chunk -> {
            jdbc.batchUpdate("""
                INSERT INTO posted_payments
                    (snapshot_key, payment_id, account_id, amount_cents)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (snapshot_key, payment_id) DO NOTHING
                """,
                chunk.getItems(),
                jdbcBatchSize,
                (ps, payment) -> {
                    ps.setString(1, payment.snapshotKey());
                    ps.setLong(2, payment.paymentId());
                    ps.setLong(3, payment.accountId());
                    ps.setLong(4, payment.amountCents());
                });
        };
    }
}
~~~

**Code note:** `@Value("${app.insert.jdbc-batch-size:100}")` is a standard Spring placeholder; in real Java source **never** put a backslash before `$`. `JdbcTemplate.batchUpdate(String, Collection<T>, int, ParameterizedPreparedStatementSetter<T>)` returns `int[][]` update counts; this example intentionally avoids treating them as business committed-row counts.

Example:

~~~yaml
app:
  insert:
    jdbc-batch-size: 100
~~~

With `StepBuilder.chunk(500, businessTransactionManager)`, a 500-output-item chunk issues roughly **5 JDBC batch calls** of 100 items. All five calls still participate in **the same chunk transaction**, provided `JdbcTemplate` and the transaction manager share the same datasource. An exception in the fifth call before commit causes writes across all five calls to **roll back together**.

**Solution limits:**

- This is a **custom `ItemWriter`**, not a built-in config knob on `JdbcBatchItemWriter`.
- Splitting `batchUpdate` calls inside one transaction does not create extra checkpoints/commits.
- All 500 `Payment` objects remain in chunk memory even though JDBC batch size is 100.
- The driver may perform additional internal batching/rewrites/round-trips.
- If `JdbcTemplate` points to the wrong datasource, transaction-boundary tests will fail.
- `ON CONFLICT DO NOTHING` makes some update counts 0 and some drivers return `SUCCESS_NO_INFO`; never sum those blindly to count new business rows.

### 7.1. Independence matrix between C and B

| Chunk C | JDBC batch B | JDBC calls/chunk (theoretical) | Chunk transactions |
|---:|---:|---:|---|
| 500 | 500 | 1 | 1 |
| 500 | 100 | 5 | 1 |
| 500 | 50 | 10 | 1 |
| 1,000 | 100 | 10 | 1 |
| 250 | 100 | 3 (100+100+50) | 1 |
| 250 | 250 | 1 | 1 |

Never equate "JDBC calls/chunk" with exact **network packets**, server SQL statements, or `COMMIT` duration; driver/SQL rewrites/protocol govern the wire details. A clean benchmark holds `C` fixed while tuning `B`, then adjusts `C`.

### 7.2. Do not set `B > C` expecting extra batching

If a writer receives at most 250 items/chunk, setting custom `jdbcBatchSize=2_000` will not build a 2,000-item batch; it only sends **at most the items actually received** and never batches across chunk transactions. Buffering items across multiple chunks inside the writer to hit 2,000 **breaks transaction/checkpoint semantics**, because workers may report chunks committed before rows ever flush to the DB.

Batching across chunk boundaries requires redesigning transactions/outboxes/bulk loading explicitly—never a mutable global `List<Payment>` inside the writer.

## 8. PostgreSQL JDBC: `reWriteBatchedInserts` and practical limits

The PostgreSQL JDBC driver (`pgjdbc`) supports the connection property:

~~~properties
reWriteBatchedInserts=true
~~~

When conditions match, the driver can **rewrite a JDBC batch of compatible `INSERT`s** into multi-values statements to cut overhead and network round-trips.

JDBC URL example:

~~~text
jdbc:postgresql://postgres-host:5432/payments?reWriteBatchedInserts=true
~~~

Or configure Hikari via Spring Boot when the datasource is auto-configured:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://postgres-host:5432/payments
    hikari:
      data-source-properties:
        reWriteBatchedInserts: true
~~~

If the app builds a custom `businessDataSource` under a custom prefix, `spring.datasource.*` above **may not apply to that pool**. Pass the property to the **exact PostgreSQL JDBC `DataSource`/`HikariConfig`** and verify active connections.

### 8.1. Rewriting does not always apply

Rewrite eligibility depends on:

- Whether the SQL is a compatible `INSERT` matching patterns the driver recognizes.
- Whether statements use `RETURNING`, generated keys, complex SQL forms, or update-count retrieval modes affecting grouping.
- Whether your `ON CONFLICT` clause and driver version support rewriting for that **exact SQL**.
- Driver version, prepared statement mode, row/bind-parameter counts, and internal limits.
- Whether triggers/constraints introduce behavior requiring observation.

**Never promise flipping the flag speeds up every `INSERT`, including UPSERT or `RETURNING`.** Benchmark `false` vs. `true` on identical input/schema, inspect generated SQL/`pg_stat_statements`/logs, and verify update-count/error semantics.

### 8.2. Conceptual network/SQL illustration

~~~sql
-- Initial JDBC parameter sets effectively resemble:
INSERT INTO posted_payments(snapshot_key, payment_id, account_id, amount_cents)
VALUES (?, ?, ?, ?);
-- repeated for rows in the batch

-- When eligible, the driver can rewrite into:
INSERT INTO posted_payments(snapshot_key, payment_id, account_id, amount_cents)
VALUES (?, ?, ?, ?),
       (?, ?, ?, ?),
       (?, ?, ?, ?);
~~~

This illustrates **SQL shape conceptually**, not wire SQL captured from a specific app. The driver may split huge batches into multiple statements due to parameter caps or internal heuristics; SQL rewriting does not alter transaction correctness when driver and JDBC connections are wired properly.

### 8.3. Stay within bind-parameter and payload budgets

PostgreSQL's extended query protocol/pgjdbc enforces a practical bind-parameter limit per statement; many versions cap at roughly **65,535 parameter slots/statement**. With 4 bind values per row, a multi-row rewrite of 20,000 rows requires 80,000 slots, breaching that cap unless split.

**Do not treat 65,535 as the sole limit:** payload bytes, memory, server statement limits, JDBC driver split heuristics, row width, indexes, and SQL variants also apply. When assembling `INSERT ... VALUES (...), ...` manually, cap parameter counts in your code; with pgjdbc rewrite, verify your exact driver version's behavior.

### 8.4. Rewriting can change error handling and counts

When multi-row `INSERT`s are combined, one row triggering a unique violation (without `ON CONFLICT`) can fail the entire statement; JDBC `BatchUpdateException`/`getUpdateCounts()` may report differently than unrewritten inserts. Even so, **transaction rollback** still rests with the transaction manager; never infer durable rows from partial `SUCCESS_NO_INFO` entries.

Benchmarks must include a testcase with **one bad row mid-batch**, checking outputs after rollback and fault-tolerant retry/skip if enabled on the step.

## 9. JPA/Hibernate: `hibernate.jdbc.batch_size` is not chunk size

When workers use JPA/Hibernate instead of `JdbcBatchItemWriter`, the ORM has its own batch size. A typical Spring Boot 3.x/Hibernate 6.x config looks like:

~~~yaml
spring:
  jpa:
    properties:
      hibernate.jdbc.batch_size: 50
      hibernate.order_inserts: true
      hibernate.order_updates: true
~~~

**These are Hibernate-specific knobs.** Spring Batch `chunk(250)` does not set `hibernate.jdbc.batch_size=50`; Hibernate must receive these properties on the exact target `EntityManagerFactory`. With multiple entity managers/datasources, verify each factory.

### 9.1. `order_inserts` and ID generation

Hibernate groups SQL statements better when inserting entities into the same table in order. However:

- `GenerationType.IDENTITY` often **restricts/disables JDBC insert batching** under certain Hibernate ID generation paths because generated IDs must return immediately after insert. Verify with your ORM/driver version.
- `SEQUENCE` with proper allocation strategies enables much better batching while preserving ID uniqueness/restart semantics.
- Cascades, entity graphs, inheritance, versioning, and flush timing can fracture batches into tiny groups.
- `hibernate.order_inserts=true` adds sorting overhead and must be tested for constraint/order-sensitive side effects.

**Never alter production primary key strategies solely for batching** without analyzing schemas, migrations, business identities, and consistency.

### 9.2. Memory and persistence context

A `JpaItemWriter`/`EntityManager` retains managed entities in the persistence context until flushed/cleared per lifecycle. With huge chunks and heavy entity graphs:

- Heap and GC climb sharply.
- Dirty checking, cascades, and SQL ordering burn CPU.
- Flushes may emit SQL before `COMMIT`; post-flush exceptions still roll back the transaction.
- A stale persistence context after rollback must be handled/cleared per ORM contract.

Tests must measure **allocated bytes, GC pauses, max live heap, and flush latency** alongside database throughput. For high-volume ETL needing no entity lifecycle, `JdbcBatchItemWriter` or PostgreSQL `COPY` often fits better than JPA—subject to validation, business logic, and restart/idempotency evaluation.

### 9.3. Two easily confused cases

~~~text
Case A:
  Spring Batch chunkSize = 500
  Hibernate jdbc.batch_size = 50
  Hibernate can flush multiple JDBC batches <= 50 statements
  The chunk transaction still spans up to 500 output items.

Case B:
  Spring Batch chunkSize = 50
  Hibernate jdbc.batch_size = 500
  Does NOT combine entities across 10 committed chunks into
  one 500-row JDBC batch in the same transaction.
~~~

Inspect Hibernate statistics and JDBC SQL traces (when enabled for benchmarks) to observe **actual executed batches** rather than guessing from config.

## 10. PostgreSQL `COPY` and bulk load: when JDBC batching falls short

For append-only pipelines loading hundreds of millions of rows into staging tables, PostgreSQL `COPY FROM STDIN` can vastly outperform repeated `INSERT`s thanks to its streamlined ingestion path. Still, it is **not simply "batch size = huge"**:

- `COPY` uses distinct streaming APIs and error behavior.
- A massive `COPY` transaction runs long unless partitioned into blocks.
- Direct `COPY` into indexed/constrained tables still pays index/constraint costs; staging → validate → merge trades off storage, WAL, indexes, and write passes.
- `ON CONFLICT`/row-level UPSERT requires an explicit merge step rather than applying directly inside `COPY`.
- Restarts must track committed blocks rather than replaying blindly without idempotency.
- Multiple workers running concurrent `COPY` into the same hot table/index can still hit DB bottlenecks.

A reference architecture:

~~~mermaid
flowchart LR
    S["Immutable snapshot"] --> W["Workers: transform + stream"]
    W --> ST[(Staging table / COPY)]
    ST --> V["Validate counts, keys, checksums"]
    V --> U["INSERT ... SELECT / UPSERT"]
    U --> T[(Final business table)]
    U --> L["Committed batch ledger"]
~~~

When should you benchmark `COPY` too?

| Workload | JDBC batches | `COPY` + staging |
|---|---|---|
| Thousands of rows/job | Simple, fast enough in most cases | Staging overhead rarely worthwhile |
| Millions of append-only rows, light transform | Worth measuring | Can slash protocol overhead dramatically |
| Key-based UPSERT with complex duplicate detection | Direct `ON CONFLICT` is simple | Needs staging/merge/ledger |
| Per-row triggers/special validation | SQL writer is easy to control | Must verify compatibility |
| Strict per-item chunk restarts | Spring Batch manages cleanly with reader/writer | Requires custom checkpoint/idempotency design |

**Never switch to `COPY` off a single synthetic benchmark.** Evaluate DDL/indexes, error recovery, business constraints, and worker partition outputs end to end.

## 11. Resources that govern batch insert size

Batch size impacts the **entire pipeline**, not just DB networking. Tuning aims to locate the **first** limit hit as size grows.

### 11.1. Memory and row width

A simple estimate for `C` items retained in a chunk:

\[
M_{\mathrm{chunk}}\approx C\times
(\mathrm{object\ footprint}+\mathrm{payload}+\mathrm{intermediate\ references})
\]

Examples:

- `C=250`, ~1 KiB per processed object footprint ⇒ ~250 KiB for payload objects, **excluding driver bindings, raw inputs, processor allocations, ORM state, and thread-local state**.
- `C=5,000`, ~64 KiB per object footprint ⇒ ~312.5 MiB for payload objects (`64 KiB × 5,000 / 1,048,576`), **before** copies and buffers.

These are **illustrative estimates**; real JVM/ORM/driver object overhead varies widely. Measure heap allocations, GC pauses, max live sets, and pod memory limits under real concurrency. A batch size safe for tiny rows can trigger OOM on wide JSONB/documents.

### 11.2. Transaction duration and lock footprint

Large chunks lengthen transactions. This becomes critical when writers:

- `UPSERT` overlapping business keys from multiple workers.
- Update shared aggregate rows or hot partitions.
- Trigger foreign keys, triggers, or expensive constraints.
- Read/write multiple tables within one transaction.
- Wait on disk fsync/WAL, replication lag, or downstream DB resources.

With row locks, a transaction holds acquired locks until commit/rollback; raising `C` extends how long other workers wait. **A batch insert size that runs fast with one worker can slow the whole system with 16 workers.**

### 11.3. WAL, indexes, and constraints

Every inserted row also pays for:

- Writing heap pages + index entries.
- Generating WAL records and potential full-page images.
- Enforcing primary/unique keys, foreign keys, and triggers.
- Transaction commit/fsync and replication policies.

Grouping JDBC calls **does not erase** these costs. If WAL or disk I/O is saturated, enlarging batch size mainly turns steady cost into sharper I/O spikes.

**Never disable unique constraints, triggers, or `synchronous_commit` casually** to inflate benchmark charts. Those changes alter durability, replication, and correctness contracts.

### 11.4. CPU and connection pools

If workers are CPU-bound in the processor, larger writer batches barely move end-to-end wall clock. If workers constantly wait on Hikari connections, inspect connection hold times, reader cursors, `REQUIRES_NEW`, DB locks, and total pool sizing before growing `B`.

**A bigger pool does not automatically solve a DB bottleneck:** more concurrent transactions can simply intensify lock contention and WAL pressure. Track **unique committed rows/second**, not just "batch executed" log lines.

## 12. Multi-threaded steps, parallel steps, and remote partitioning

Once Spring Batch scales out, a batch size optimal **for one worker** may fail **cluster-wide**.

~~~mermaid
flowchart TB
    M["Manager: partition plan + dispatch"] --> Q[(Broker)]
    Q --> W1["Worker A: chunk C, JDBC batch B"]
    Q --> W2["Worker B: chunk C, JDBC batch B"]
    Q --> W3["Worker C: chunk C, JDBC batch B"]
    W1 --> D[(Shared PostgreSQL)]
    W2 --> D
    W3 --> D
    W1 --> J[(Shared JobRepository)]
    W2 --> J
    W3 --> J
~~~

### 12.1. A cluster-level bound

Suppose:

- 8 worker pods.
- Max 4 active partition `StepExecution`s per pod.
- `chunkSize=500` with writer batching per chunk by default.
- Hikari business pool max 10 connections/pod.

Listener/worker limits allow up to `8×4=32` active executions, and pools can open up to `8×10=80` business connections **under demand**. Yet a `JdbcCursorItemReader` may hold one connection to read while the writer transaction takes another; also add **manager, metadata pools, other applications, and rolling-deploy surges** if sharing the PostgreSQL instance.

\[
\mathrm{activeExecutions}_{\max}\le
\mathrm{workerPods}\times\mathrm{maxConcurrentPerPod}
\]

\[
\mathrm{businessPoolConnections}_{\max}\le
\sum_{\mathrm{pods}}\mathrm{maximumPoolSize}_{\mathrm{business}}
\]

Do not assume these two quantities equal each other or that every execution borrows strictly one connection. Measure Hikari active/idle/pending/acquire p95 and `pg_stat_activity`.

### 12.2. In-flight JDBC batches and memory

If 32 concurrent executions each hold a chunk of 500 `Payment` objects:

\[
\mathrm{logical\ inMemoryItems}\lesssim 32\times500=16,000
\]

This is an **illustrative budget for chunk payloads**, excluding reader buffers, input streams, processor intermediates, nested writers, Hibernate persistence contexts, and driver bind arrays. A multi-threaded chunk step can run multiple concurrent chunks inside **one `StepExecution`**, so measure real concurrency rather than multiplying partitions blindly.

### 12.3. Raising chunk size can worsen partition tails

A partition might have only 300 rows left while `chunk(5_000)` is active, or hot rows across a few partitions might drag out oversized transactions—leaving idle pods waiting on the **slowest partition**.

Size batches for **concurrent throughput, tail latency, rollback cost, and bytes per item**, not solely peak single-worker `rows/s`.

### 12.4. Remote chunking introduces another buffer

In **remote chunking**, the manager reads and sends chunks to workers; raising chunk size sharply increases **broker message payloads**, serialization memory, retry/redelivery size, and manager checkpoint scope. Alongside DB write batching, measure:

- Message bytes vs. payload limits.
- Queue age, unacked/in-flight messages, and prefetch.
- Worker processing/commit p95.
- Duplicate deliveries and side effects when replies/ACKs drop.
- Manager reader checkpoints and worker idempotency.

Never transplant a 5,000-record/chunk size from a local JDBC job to remote chunking without benchmarking brokers, networks, and transport caps.

### 12.5. Thread safety is a prerequisite

In a **multi-threaded step**, a `@StepScope` reader can still be shared across chunk threads **within the same `StepExecution`**. A non-thread-safe stateful reader can drop or duplicate inputs as concurrency grows, making throughput look "fast" only because work was skipped.

For benchmarks to mean anything, enforce **exact business key-set/checksum validation**, never just `readCount/writeCount` and wall clock.

## 13. Settings easily misunderstood in production

| Knob | Actual effect | Do NOT infer |
|---|---|---|
| `chunk(500, tm)` | Commit/checkpoint granularity of chunk step | Hibernate will emit one 500-row statement |
| `hibernate.jdbc.batch_size=50` | JDBC DML grouping inside ORM | Spring Batch reader reads 50 items at a time |
| `reWriteBatchedInserts=true` | PgJDBC **may** rewrite compatible batched inserts | Every UPSERT/`RETURNING`/JPA SQL becomes multi-values |
| Hikari `maximumPoolSize=20` | Connection cap of **one pool** | Optimal for 20 workers or requires larger chunks |
| Reader `fetchSize=1000` | Driver/reader fetch hint | Writer JDBC batch size = 1000 |
| `gridSize=16` | Logical partition hint/split per handler/partitioner | 16 worker processes running in parallel |
| Broker prefetch=10 | Unacked deliveries pushed to consumer by broker | Chunk transaction holds 10 items |
| Java `List` buffer of 1000 items | App-level memory batching | JDBC has executed or committed |
| `ON CONFLICT DO NOTHING` | Duplicate insert guard by unique key | Same key with differing payload is always caught |
| `JdbcTemplate.batchUpdate()` | Executes JDBC batch | Data is committed while surrounding TX is still open |

When reviewing configurations, start by asking: **"Which layer is this batch size at, does it apply per process or cluster-wide, and where is the commit boundary?"**

## 14. Never optimize INSERTs before checking SQL and indexes

A database can be slow due to query plans, indexes, or locks—not because `B` is too small.

### 14.1. Reader needs indexes covering filters, ranges, and sorting

Example:

~~~sql
SELECT snapshot_key, payment_id, account_id, amount_cents
FROM source_payments
WHERE snapshot_key = :snapshotKey
  AND payment_id >= :fromInclusive
  AND payment_id < :toExclusive
ORDER BY payment_id;
~~~

The primary key `(snapshot_key, payment_id)` from Section 4 **already provides a leading-column index** here. Never add duplicate-key indexes just to chase a chart spike: every extra index raises insert and WAL costs.

In staging:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT snapshot_key, payment_id, account_id, amount_cents
FROM source_payments
WHERE snapshot_key = 'insert-bench-001'
  AND payment_id >= 1
  AND payment_id < 25002
ORDER BY payment_id;
~~~

`EXPLAIN (ANALYZE, BUFFERS)` **executes the actual `SELECT`** to measure; for DML, run against a test DB or inside a controlled rolled-back transaction if using `EXPLAIN ANALYZE` (since DML mutates state). Never run heavy plans on production solely to inspect queries under load.

### 14.2. Writer conflicts

When targets have primary keys, unique indexes, triggers, and FKs, every insert runs multiple checks. With `ON CONFLICT DO NOTHING`, if most rows already exist, a second benchmark **writes almost zero new outputs**; comparing elapsed times no longer compares **the same workload**.

Measure separately:

- **Cold inserts:** target has none of the business keys yet.
- **Replay no-ops:** same snapshot/keys already present, valid idempotency path.
- **Mixed upserts:** e.g., 80% new, 20% existing on a fixed fixture.
- **Conflict mismatches:** same key with different amount, caught per contract.

### 14.3. Too many tiny chunks also create transaction overhead

If a worker creates 100,003 chunks with `chunk(1)`, `JobRepository` updates checkpoints/`StepExecution` continuously; alongside business WAL writes, metadata DB traffic surges. Writer tuning changes not only business DB networking, but also the frequency of Batch transaction/metadata lifecycles.

When **`JobRepository` DB and business DB differ**, chunk commits may **not be atomic** with checkpoint metadata; test restarts and idempotency, not just throughput.

## 15. Combining retry, skip, and rollback when tuning size

A 5,000-row chunk failing after 4,999 uncommitted SQL operations may roll back and reprocess the entire chunk per policy. With a small batch of 100, rework from a localized fault is smaller, though transactions/round-trips rise.

~~~text
Chunk size = 1,000
Input items 1..1,000
Writer executes many statements
Item 999 triggers transient DB error
Chunk transaction rolls back (if transaction wiring is correct)
Retry policy replays work per Spring Batch lifecycle

If the writer has external side effects outside the transaction:
  side effects from the prior attempt DO NOT automatically roll back.
~~~

### 15.1. Impact of batch size on rework rate

Let:

- `B`: items per JDBC batch call.
- `C`: items per chunk transaction.
- `p`: probability an **item** causes a rollback-triggering error, assumed independent and small.

Probability of at least one failing item in a chunk:

\[
P(\mathrm{error\ in\ chunk})=1-(1-p)^C
\]

This is a **hypothetical model**, no substitute for real measurement: DB errors correlate with time windows, hot keys, SQL plans, or cluster resources. In this model, larger `C` raises the chance a chunk hits an error, though real retry/skip semantics depend on error type and SQL execution/commit timing.

### 15.2. Fault-tolerant step

~~~java
return new StepBuilder("resilientPaymentWorkerStep", jobRepository)
        .<Payment, Payment>chunk(250, businessTransactionManager)
        .reader(reader)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(3)
        .skip(InvalidPaymentException.class)
        .skipLimit(10)
        .build();
~~~

**Code notes:** Spring's `TransientDataAccessException`, business `InvalidPaymentException`, and reader/writer beans must be wired. Retries must classify SQLState/error semantics rather than retrying every PostgreSQL exception alike. `40P01` deadlock/`40001` serialization failure typically requires **rolling back and retrying the whole transaction**; `23505` may indicate a business duplicate or payload mismatch—never retry blindly.

### 15.3. Skips can invoke the writer multiple times

When a JDBC batch contains one bad item, the framework may roll back, replay, and scan to isolate the skippable item in a fault-tolerant step. `ItemWriter.write()` can be re-invoked on subgroups; **attempted JDBC statements** can exceed committed new rows.

Therefore never infer business outputs from `writerInvocationCount` or `batchUpdate` counts. Tests must verify:

- Exact valid unique business keys.
- Skipped item IDs and `read/process/writeSkipCount` matching policy.
- Zero partially committed writes from rolled-back chunks.
- Bounded retries/backoff without retry storms.
- Idempotency across every replay, especially when workers touch multiple resources.

### 15.4. `noRollback` is not a rescue for oversized batches

Never use `noRollback(...)` to salvage earlier `INSERT`s once a PostgreSQL transaction enters an aborted state after a SQL error. Subsequent statements will keep failing or leave hard-to-reason-about state. Transaction tuning relies on error classification, DB semantics, and business invariants—never skipping rollbacks just to shave seconds.

## 16. Designing benchmarks: measure optimal size instead of guessing

The benchmark objective is not "which size achieves the highest `writeCount/s` peak," but **which size commits the most valid business rows per unit time/resource**, under identical workloads, while meeting tail latency, memory, and restart SLOs.

### 16.1. Establish the baseline

Before altering settings:

1. Lock the **input snapshot** and expected counts/checksums.
2. Record worker process counts, consumer concurrency, partition ranges, `chunkSize`, and JDBC batch settings.
3. Record JDK, Spring Batch/Boot, PostgreSQL, pgjdbc versions, Hikari settings, and JVM heap limits.
4. Keep production-like DDL/indexes/constraints/triggers; never disable durability for prettier numbers.
5. Measure **end-to-end job wall clock** from a consistent start mark, `time-to-first-chunk`, and slowest partition.
6. Measure `writer-call` p50/p95, `chunk elapsed` p95, DB commit latency, and Hikari acquire p95 where observable.
7. Record PostgreSQL locks/WAL/IO/CPU and Hikari active/idle/pending; separate shared background load from job load.
8. Reconcile unique business keys, payloads/aggregates, and `StepExecution` states after completion.

Run benchmarks in **test/staging** with isolated data and steady resource budgets; never launch 100,000 production jobs just to benchmark.

### 16.2. Sweep chunk sizes across spaced intervals

A sensible initial grid:

~~~text
chunkSize: 1, 50, 100, 250, 500, 1000, 2000
~~~

**This is an experimental grid, not default recommended settings.** For wide JSONB, test only 10/25/50/100; for narrow bulk loads, also test 5,000. Sweep `B` and `C` separately:

| Phase | Fixed | Varied | Goal |
|---|---|---|---|
| A | Workers=1, per-chunk JDBC writer, fixed DB/DDL | `chunkSize=1/50/100/250/500/1000` | Find commit/round-trip overhead vs. memory trade-off |
| B | `chunkSize=500`, workers=1, custom split writer | `jdbcBatchSize=25/50/100/250/500` | Isolate JDBC call size from chunk transactions |
| C | Selected `chunkSize=250` & `jdbcBatchSize` | `reWriteBatchedInserts=false/true` | Measure driver rewrite on real SQL |
| D | Selected `chunkSize`/`B`, same snapshot | 1/2/4/8/16 worker slots | Locate DB saturation and scaling efficiency |
| E | Selected configuration | Uniform vs. skewed data; new vs. replay | Verify tails, conflicts, and idempotency |

**Never jump from Phase A chunk 250 directly to Phase C rewrite=true with 16 workers** and credit a single knob: multiple variables changed together, breaking causality.

### 16.3. Every run must see an equivalent target state

With `ON CONFLICT DO NOTHING`, a classic benchmark mistake is:

~~~text
Run 1: 100,003 source items -> INSERT 100,003 new rows
Run 2: 100,003 same source items -> DO NOTHING 100,003 conflicts
Run 3: 100,003 same source items -> DO NOTHING 100,003 conflicts
~~~

Comparing those three runtimes **does not compare the same work**. To benchmark **cold new inserts**, reset the target/test schema safely between runs or use distinct snapshots/partitions with **identical data/sizes/constraints**. To benchmark replays, run every candidate with **all target keys already populated**.

If using `TRUNCATE` to reset, run it strictly in an isolated benchmark DB/schema, never on tables shared with other workers or tests.

### 16.4. Randomize order and collect multiple samples

Running size 1, then 100, then 1,000 lets database caches/JIT warm up for later sizes. To minimize confounding:

- Run warm-ups before steady-state measurement, or report cold vs. warm separately.
- Rotate/randomize candidate order across rounds.
- Collect multiple repetitions on equivalent fixtures.
- Report medians, p95, and variance—never pick solely the single fastest run.
- Log cache state, vacuum/checkpoint activity, replication, and competing workloads.
- For jobs shorter than Prometheus scrape intervals, use timestamps/traces/job metadata rather than sparse `rate(...[5m])`.

### 16.5. Illustrative results example

The table below uses **hypothetical numbers for reading practice**, not measured benchmarks:

| Chunk size | End-to-end unique rows/s | Chunk duration p95 | Writer/transaction symptoms |
|---:|---:|---:|---|
| 1 | 1,200 | 4 ms | Heavy transaction/metadata overhead |
| 50 | 6,200 | 18 ms | Better round-trip efficiency |
| 100 | 7,800 | 30 ms | Steady gains |
| 250 | 9,100 | 60 ms | Potentially strong candidate |
| 500 | 9,500 | 120 ms | Slightly higher throughput, costlier chunk rollbacks |
| 1,000 | 9,200 | 280 ms | Latency/locks begin climbing |
| 5,000 | 7,900 | 1,400 ms | Transaction/pool/GC pressure |

If SLOs require chunk p95 below 100 ms, **250** in this hypothetical table fits better than **500**, even though 500 gains ~4.4% unique throughput. Always verify p95 and worker/DB resources under identical conditions; never extrapolate real systems from illustrative tables.

### 16.6. Decision metrics

Evaluate side by side:

\[
\mathrm{usefulRate}=\frac{\text{new valid unique business keys}}
{\text{job wall time}}
\]

\[
\mathrm{speedup}(N)=\frac{T(1)}{T(N)},\qquad
\mathrm{efficiency}(N)=\frac{\mathrm{speedup}(N)}{N}
\]

Optimize for **SLOs and resource budgets**, not a single rate number. If size 500 is 3% faster while doubling p99 commit latency and adding deadlocks, size 250 is safer.

## 17. Real metrics to collect while tuning

### 17.1. Spring Batch metadata

Via `JobExplorer`/`JobRepository` or read-only queries against your schema version:

~~~sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       FILTER_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       READ_SKIP_COUNT,
       PROCESS_SKIP_COUNT,
       WRITE_SKIP_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

`writeCount` reflects writer items per Batch semantics—**not newly inserted rows** when writers use `DO NOTHING`, multi-table updates, retries, or triggers. `commitCount`/`rollbackCount` track `StepExecution` lifecycle transactions, not exact business SQL commits/rollbacks. On job restarts, one logical partition can also have multiple executions.

### 17.2. Business output oracle

~~~sql
SELECT count(*) AS committed_unique_keys,
       sum(amount_cents) AS total_amount_cents
FROM posted_payments
WHERE snapshot_key = 'insert-bench-001';
~~~

For Section 4's fixture, expect:

~~~text
committed_unique_keys = 100003
total_amount_cents    = 50003500060
~~~

The primary key guarantees at most one row per `(snapshot_key, payment_id)`, yet **counts and sums still cannot detect every payload swap or paired error** if logic transforms data. Run two-way set checks:

~~~sql
-- Expected inputs missing from output:
SELECT payment_id, account_id, amount_cents
FROM source_payments
WHERE snapshot_key = 'insert-bench-001'
EXCEPT
SELECT payment_id, account_id, amount_cents
FROM posted_payments
WHERE snapshot_key = 'insert-bench-001';

-- Extra outputs or mismatched payloads:
SELECT payment_id, account_id, amount_cents
FROM posted_payments
WHERE snapshot_key = 'insert-bench-001'
EXCEPT
SELECT payment_id, account_id, amount_cents
FROM source_payments
WHERE snapshot_key = 'insert-bench-001';
~~~

Both sets must be empty for an **identity** transformation; for filtering/transforming steps, compare outputs against the **expected transformed set**. `EXCEPT` uses set semantics; if the output lacks a unique constraint, check duplicate multiplicity separately.

### 17.3. HikariCP connection pool

Key signals to capture (exact Prometheus/Actuator names depend on registry):

~~~text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.pending
hikaricp.connections.acquire
hikaricp.connections.usage
~~~

Rising connection acquisition waits as `chunkSize` or workers grow can indicate pool starvation, long reader cursors, `REQUIRES_NEW`, or DB lock waits. Never assume growing the pool is optimal; diagnose why **connections are held long**.

### 17.4. PostgreSQL wait events

~~~sql
SELECT
    state,
    wait_event_type,
    wait_event,
    count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

Inspect blockers when locks are suspected:

~~~sql
SELECT
    pid, application_name, state,
    wait_event_type, wait_event,
    pg_blocking_pids(pid) AS blockers,
    now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND cardinality(pg_blocking_pids(pid)) > 0;
~~~

`transaction_age` is not exact lock-wait time. Multi-writer workloads can hit `transactionid`/row lock contention; combine query/SQL logs and resource metrics to pinpoint hot keys.

### 17.5. WAL and write amplification

On PostgreSQL, inspect:

~~~sql
SELECT
    wal_records,
    wal_fpi,
    wal_bytes,
    wal_write,
    wal_sync,
    wal_write_time,
    wal_sync_time,
    stats_reset
FROM pg_stat_wal;
~~~

These are usually **PostgreSQL cluster/instance-level counters**, not scoped to a single worker. `wal_write_time`/`wal_sync_time` depend on tracking settings (such as `track_wal_io_timing` on supported versions). Take **equal-window deltas** across runs while watching competing DB traffic; never compare WAL bytes on a table with 3 indexes against one stripped of indexes.

### 17.6. Observing the actual SQL executed

Use PostgreSQL `pg_stat_statements` where installed and permitted, query sampling/`auto_explain`/targeted logging, or APM JDBC traces. Verify:

- SQL execution/batch call counts and mean/p95 where supported.
- Whether statements actually rewrote into multi-row `INSERT`s.
- Whether `RETURNING`/UPSERT clauses prevented driver rewriting.
- Affected row counts and errors/`BatchUpdateException`s.
- WAL/lock duration/commit latency.

**Never log every parameter value in production**: logs leak sensitive data and distort benchmarks.

## 18. Instrument right: attempted vs. committed

An `ItemWriter` decorator can time **writer call duration** and **items handed to the writer**:

~~~java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;

public final class TimedPaymentWriter implements ItemWriter<Payment> {

    private final ItemWriter<Payment> delegate;
    private final Counter attemptedItems;
    private final Timer writerCallDuration;

    public TimedPaymentWriter(
            ItemWriter<Payment> delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.attemptedItems = Counter.builder(
                "batch.insert.writer.items.attempted")
                .tag("step_role", "payment-worker")
                .register(registry);
        this.writerCallDuration = Timer.builder(
                "batch.insert.writer.call.duration")
                .tag("step_role", "payment-worker")
                .register(registry);
    }

    @Override
    public void write(Chunk<? extends Payment> chunk) throws Exception {
        attemptedItems.increment(chunk.size());
        long began = System.nanoTime();
        try {
            delegate.write(chunk);
        } finally {
            writerCallDuration.record(
                    System.nanoTime() - began, TimeUnit.NANOSECONDS);
        }
    }
}
~~~

**Never label `attemptedItems` as committed new rows.** If the writer fails after `executeBatch` runs and the transaction rolls back, the counter still incremented. The timer captures `write()` duration **excluding** transaction `COMMIT` after the writer returns.

If the delegate implements `ItemStream`, a wrapper implementing only `ItemWriter` can **hide `open/update/close` lifecycle callbacks**; forward lifecycle methods or register components properly when combining stateful readers/writers. With standard `JdbcBatchItemWriter`, verify threading/bean scope; never share non-thread-safe mutable writers.

### 18.1. Micrometer/Prometheus is for observation only

If the counter exports to Prometheus as `batch_insert_writer_items_attempted_total`:

~~~promql
sum(rate(batch_insert_writer_items_attempted_total[5m]))
~~~

To break down by role:

~~~promql
sum by (step_role) (
  rate(batch_insert_writer_items_attempted_total[5m])
)
~~~

**Exact exported names depend on the registry**; check `/actuator/prometheus` or your collector. Always apply `rate` **per counter series before `sum`** to handle pod restarts/counter resets, remembering unscraped metrics before a crash **cannot be recovered**. Business databases/ledgers remain the source of truth.

Never attach unbounded tags like `paymentId`, `jobExecutionId`, `stepExecutionId`, or `partitionName`. Use low-cardinality `step_role`, `error_category`, `pool_name`, keeping detailed IDs in structured logs/traces with appropriate retention.

### 18.2. Commit duration is not included in the writer timer

To measure exact commit latency, instrument the transaction manager/JDBC/DB resource or transaction lifecycle hooks with clear semantics. `beforeCommit`/`afterCommit` callbacks do not guarantee every resource committed visibly to clients or that metrics survive crashes. With separate metadata and business DBs, state explicitly which transaction is measured.

### 18.3. Why not maximize throughput while ignoring latency?

A 5,000-item batch may trim writer-call overhead while pushing chunk commit p99 to several seconds; in remote chunking, message timeouts/redeliveries trigger needless replays, and in DBs, row locks stall peer workers. Evaluate:

~~~text
unique committed business rows/s
job wall-clock / deadline
writer-call latency p95
chunk/commit latency p95, p99
rollback/retry counts
Hikari pending/acquire p95
PostgreSQL locks/WAL/IO
GC/heap/CPU
max partition duration / broker queue age
~~~

**Speed never substitutes for quality or resilience**. A fast job that drops 20 payment IDs is broken, not optimized.

## 19. Transaction test: split JDBC batches still roll back as one chunk

If a custom writer splits `JdbcTemplate.batchUpdate` into 100-item calls inside a 500-item chunk, tests must prove **all 500 items still share one transaction**. Failure on the last batch call must not leave earlier calls committed.

### 19.1. PostgreSQL Testcontainers and Spring Boot Test

The example below **tests a local Spring JDBC transaction running two JDBC batches inside one transaction**. This is a foundational layer test, **not an E2E Spring Batch job**. In an existing Spring Boot app, replace `TestApplication` with your app/test configuration.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(classes = SplitJdbcBatchRollbackIT.TestApplication.class,
        properties = {
            "spring.batch.job.enabled=false",
            "spring.batch.jdbc.initialize-schema=always"
        })
class SplitJdbcBatchRollbackIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("batch_size_test")
                    .withUsername("test")
                    .withPassword("test");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApplication {}

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    record Row(long id, long amount) {}

    @BeforeEach
    void setUp() {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS insert_probe (
                payment_id BIGINT PRIMARY KEY,
                amount_cents BIGINT NOT NULL
            )
            """);
        jdbc.update("DELETE FROM insert_probe");
    }

    private void insertInTwoJDBCBatches(List<Row> rows) {
        jdbc.batchUpdate("""
            INSERT INTO insert_probe(payment_id, amount_cents)
            VALUES (?, ?)
            """, rows, 2, (ps, row) -> {
                ps.setLong(1, row.id());
                ps.setLong(2, row.amount());
            });
    }

    @Test
    void throwsAfterAllJDBCCallsAndRollsBackWholeTransaction() {
        List<Row> rows = List.of(
                new Row(1L, 10L), new Row(2L, 20L),
                new Row(3L, 30L), new Row(4L, 40L));

        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        assertThatThrownBy(() ->
                tx.executeWithoutResult(status -> {
                    insertInTwoJDBCBatches(rows);
                    // Executed 2 JDBC batch calls, not yet COMMITted.
                    throw new IllegalStateException("Injected rollback");
                }))
                .isInstanceOf(IllegalStateException.class);

        // Query from test thread after transaction callback exits.
        Long committed = jdbc.queryForObject(
                "SELECT count(*) FROM insert_probe", Long.class);
        assertThat(committed).isZero();
    }

    @Test
    void commitsAllFourRowsWhenNoFailure() {
        List<Row> rows = List.of(
                new Row(1L, 10L), new Row(2L, 20L),
                new Row(3L, 30L), new Row(4L, 40L));

        new TransactionTemplate(transactionManager)
                .executeWithoutResult(status -> insertInTwoJDBCBatches(rows));

        Long committed = jdbc.queryForObject(
                "SELECT count(*) FROM insert_probe", Long.class);
        assertThat(committed).isEqualTo(4L);
    }
}
~~~

**Requirements to run:** `spring-boot-starter-jdbc`, PostgreSQL JDBC driver, Spring Boot Test, JUnit 5, AssertJ, Testcontainers JUnit/PostgreSQL modules, and a container runtime. When Spring Batch Starter is present, `spring.batch.jdbc.initialize-schema=always` initializes the metadata schema on an **isolated test database**—never use it on production databases with preserved metadata. `spring.batch.job.enabled=false` disables Boot auto-launching jobs; if multiple transaction managers exist, inject the **exact business manager via qualifier**. Keep test methods **free of `@Transactional`** so JUnit's test transaction does not mask rollback behavior.

This test proves **splitting JDBC calls does not create extra commit boundaries** within the same transaction. It **does not prove** Spring Batch's `JdbcBatchItemWriter` uses the same datasource, nor does it test `ExecutionContext`/restarts. Add a Step integration test next.

### 19.2. Spring Batch step integration test

Using Spring Batch Test 5.2.x with a real `JobRepository`:

1. Create a reader with 1,003 immutable `Payment`s, writer from Section 5/7, and `chunk(250)`.
2. Write outputs using an explicitly wired business transaction manager.
3. Inject a writer failure after SQL execution on the chunk containing `payment_id=600`, before `COMMIT`.
4. Wait for the job/worker to become `FAILED` (under a fail-fast policy).
5. Query outputs on a separate connection: the chunk containing 600 has **zero committed rows**, while prior chunks remain.
6. Restart the **exact `JobInstance`** with a restart-capable reader/checkpoint and idempotent writer.
7. Once `COMPLETED`, verify exact 1,003 keys + amount sum, zero duplicates.

If you test `JdbcBatchWriter` using a single-use `ListItemReader` across multiple runs, exhausted reader state will mislead you; use `@StepScope`/`ItemStream` readers with proper lifecycles or recreate readers per attempt in the fixture.

### 19.3. Fault injection before and after COMMIT

| Point | Can it roll back? | Test oracle |
|---|---|---|
| Writer called `addBatch` before `executeBatch` | Yes per transaction; SQL may not have run yet | No committed output |
| `executeBatch` ran, before `COMMIT` | Yes if sharing physical transaction and rollback succeeds | Zero rows from failing chunk |
| PostgreSQL `COMMIT` in progress, connection drops | **Unknown outcome** possible | Reconcile business key before replay |
| Business `COMMIT` confirmed, before `StepExecution` metadata | Cannot "undo" business commit via Java exception | Idempotent restart/reconciliation |
| Reply/ACK lost after business `COMMIT` | Business output may already exist | Zero duplicate effects on redelivery |

**Never merge "failure after `batchUpdate`" and "failure after commit" into one testcase.** Failures near `COMMIT` require checking real transaction outcomes rather than guessing from stack traces.

## 20. Benchmarking concurrency without corrupting results

Testing 1/2/4/8/16 worker slots is valid only when:

- Input snapshots and business key counts match across runs.
- Writer SQL/indexes/constraints stay constant outside the tested variable.
- Partition plans use half-open `[from,to)` coverage without overlap and with deterministic sort keys.
- Each worker's reader and transaction state remain isolated.
- At least **two workers genuinely overlap in execution** when measuring distributed concurrency.
- Post-run outputs reconcile exact unique keys, payloads, and aggregates.
- Total `writeCount` across retries is never used as business committed count.

### 20.1. Range partition fixture

For `payment_id` 1 through 100,003 across four ranges:

~~~text
P0 [1, 25002)       25,001 IDs
P1 [25002, 50003)   25,001 IDs
P2 [50003, 75004)   25,001 IDs
P3 [75004, 100004)  25,000 IDs
~~~

Reader SQL uses `payment_id >= fromInclusive AND payment_id < toExclusive`. Using `<= toExclusive` overlaps boundary keys; unique constraints might hide the bug in final row counts while **double reading/writing** skews throughput benchmarks.

### 20.2. Worker-to-database budget

A worker step reading via cursor holds one connection, the writer takes a transaction on another connection if needed, and the metadata pool may differ:

| Metric | Why it matters |
|---|---|
| Worker pods + concurrent partitions/pod | Upper bound on active work |
| Hikari business max per pod | Per-pod business connection ceiling |
| Reader cursor/statement lifetime | Long-held connections drive pool pending waits |
| Transaction duration p95 | Lock and connection hold times |
| PostgreSQL `max_connections`/other workloads | System-wide DB budget, not job-only |
| `JobRepository` metadata pool | Extra connections under many partitions |
| Rolling deployment surge | Old and new pods holding pools simultaneously |

If PostgreSQL hits lock or WAL I/O saturation, raising JDBC batch size and worker count together can **cut unique committed throughput**. Growing the connection pool may not help either; measure root causes.

### 20.3. Partition skew and batch size

If one partition holds tiny records while another holds huge documents, the same `chunk(500)` produces **drastically different bytes/chunk**. A tail partition can dictate total job wall-clock time while other pods sit idle.

Analyze:

- Rows, bytes, and payload distributions per partition.
- Mean/p95/max partition durations.
- DB lock/IO/CPU and GC per worker instance.
- Slowest partition and retry/rollback counts.
- Whether partition boundaries/weights need tuning on **new job instances**.

Never alter partition names/ranges mid-restart on a failed job and assume old `ExecutionContext` checkpoints remain valid.

### 20.4. Avoiding OOM in remote chunking

In remote chunking, the manager sends chunk payloads over a broker. A 5,000-item chunk of 64 KiB `Payment` payloads is already ~**312.5 MiB** raw before serialization, headers, and memory copies. Messages can exceed broker/producer/consumer limits, trigger retries, or cause severe GC pressure.

Never copy a local PostgreSQL writer batch size directly as the message batch size for distributed remote chunking. Measure broker message bytes, prefetch, in-flight counts, and retry/checkpoint contracts independently.

## 21. Batch insert size test matrix

Promoting a size change to production requires both **performance tests** and **correctness/recovery tests**. Never treat `JobExecution.COMPLETED` or high `rows/s` alone as sufficient.

| Test ID | Condition | Expected outcome |
|---|---|---|
| BS-01 | `chunkSize=1`, 1 worker | Baseline and exact business keys |
| BS-02 | `chunkSize=50/100/250/500/1000` | Measure throughput, p95 latency, heap, retries, WAL |
| BS-03 | `chunkSize=250`, 100,003 input items | Uneven final chunk drops zero items |
| BS-04 | Processor filters 30/500 items | Writer batch size tracks actual output, not input count |
| BS-05 | `chunkSize=500`, JDBC batch B=100 | Multiple JDBC calls inside one chunk transaction |
| BS-06 | 5th JDBC batch call throws before `COMMIT` | Entire chunk writes roll back if sharing transaction |
| BS-07 | Chunk 1 commits, chunk 2 rolls back | Only chunk 1 output persists |
| BS-08 | PostgreSQL unique constraint violation | Zero partial committed rows from failed transaction |
| BS-09 | `ON CONFLICT DO NOTHING` replay | Zero duplicate business keys added |
| BS-10 | Same business key with differing payload | Data conflict detected per policy |
| BS-11 | `reWriteBatchedInserts=false/true` | Measurable effect on identical SQL/schema; accurate semantics |
| BS-12 | Driver `RETURNING`/generated keys | Rewrite eligibility and counts verified |
| BS-13 | Very wide JSONB records | Zero OOM; reasonable throughput and chunk bytes |
| BS-14 | Many bind params/row | Batches split cleanly within driver/server limits |
| BS-15 | Hibernate `IDENTITY` vs. `SEQUENCE` | Actual JDBC batching observed, never assumed |
| BS-16 | ORM flush then throw | Transaction rolls back; flush never treated as commit |
| BS-17 | Deadlock `40P01`/serialization `40001` | Bounded whole-transaction retry; idempotent output |
| BS-18 | Process crash after business `COMMIT` | Restart creates zero double effects |
| BS-19 | Network drop with unknown `COMMIT` outcome | Key reconciliation and safe retry |
| BS-20 | Worker A rolls back, worker B commits | Transaction isolation; data remains accurate |
| BS-21 | 1/2/4/8/16 worker slots | Speedup/efficiency and DB saturation |
| BS-22 | Hot row on shared aggregate key | Lock waits cause zero lost/double updates |
| BS-23 | Partition skew | Slowest partition/worker tail measured |
| BS-24 | Remote partitioning broker duplicate request | Zero duplicate business outputs |
| BS-25 | Large remote chunking payload | Stays within message limits/in-flight budget |
| BS-26 | Undersized Hikari pool | Explicit timeout/backpressure, zero lost data |
| BS-27 | Pod churn/rolling deployment | Correctness/restart and connection surge budget |
| BS-28 | Empty target vs. populated target | Benchmarks never mix fresh inserts with replay no-ops |
| BS-29 | Mixed success/skip/retry | `writeCount` differs from newly committed rows per semantics |
| BS-30 | Spring Batch `JobInstance` restart | Identifying params, checkpoints, partition plan stay stable |

### 21.1. Data to record per run

To compare runs reliably, capture in each benchmark report:

~~~text
testRunId:
inputSnapshot:
inputRows / expectedKeys / expectedSum:
rowWidthDistribution:
schema/indexes/triggers:
springBatchVersion / pgjdbcVersion / postgresVersion:
chunkSize / jdbcBatchSize / rewriteBatchedInserts:
workerPods / concurrentPartitions / brokerPrefetch:
businessHikariMax / metadataHikariMax:
jobWallTime / timeToFirstChunk:
attemptedWriterRows / committedUniqueRows:
readCount / writeCount / commitCount / rollbackCount:
writerP95 / chunkP95 / transactionP95:
HikariPending / DBLockWait / WALBytes / CPU / GC:
exactKeySetMismatchCount:
~~~

**Never put sensitive data or raw production payloads in CI artifacts**. For realistic datasets, use anonymized/reproducible snapshots or distribution-matched synthetic data.

### 21.2. When can you conclude "batch 500 beats 250"?

Only when:

- Identical input, output state, SQL/indexes, hardware, and competing workloads.
- Results repeat consistently rather than one lucky run.
- Useful business throughput gains **exceed variance meaningfully**.
- Writer/commit tails, memory, Hikari pending, and WAL/locks stay within SLOs.
- Retry/rollback and idempotency tests all PASS.
- Gains hold when scaling out to production concurrency, not just one worker.

If a change boosts single-worker throughput while job wall-clock stays gated by the slowest partition, prioritize balancing workloads/partition sizes over raising `B`.

## 22. Choosing sizes by workload pattern

### 22.1. Small inputs, CPU-heavy pipeline

If each item spends 20 ms in the processor and 0.1 ms inserting (illustrative numbers), writer batching is not the bottleneck. Raising `chunkSize` only inflates heap and rollback rework. Profile CPU, allocations, GC, algorithms, and thread safety first.

### 22.2. Narrow data, append-only inserts

When rows are narrow, indexes are minimal, and the DB has spare WAL/I/O:

- `JdbcBatchItemWriter` + medium chunks make a solid baseline.
- Benchmark pgjdbc rewrite on the real SQL.
- At massive volumes, test `COPY`/staging if business constraints and restarts permit.
- Never drop unique keys if outputs require idempotency.

### 22.3. Heavy UPSERT/ON CONFLICT

When most rows already exist or require `DO UPDATE`:

- Unique-index lookups, row locks, and update writes dominate cost.
- Driver rewrite may not help as much as on append-only inserts.
- Large chunks prolong lock ownership.
- If the same business key spans multiple partitions, redesign ownership/aggregation rather than just raising `B`.
- Business updates must be idempotent across broker redeliveries/restarts.

### 22.4. Wide JSONB, BLOBs, or large entity graphs

When payloads are large:

- Enforce **bytes/chunk** as a guardrail, not item counts alone.
- Lower `C`/`B` if heap, network packets, or DB memory saturate.
- With JPA, persistence contexts and dirty checking add heavy memory pressure.
- Consider streaming/`COPY` or staging depending on DB and business contracts.

### 22.5. Workloads writing multiple tables

One item may insert into parent, child, audit, and outbox tables. When transactions must be all-or-nothing:

- Keep operations inside the same transaction/business manager.
- Per-table JDBC batches may require ordering to satisfy FKs.
- "One 500-row JDBC batch" does not exist if each item executes statements across multiple tables.
- Hibernate `order_inserts` can help group SQL, though constraints/flush timing require testing.
- Rollbacks and retries must remain safe if one table succeeds before another fails.

### 22.6. Configurations must enforce defaults and bounds

Application-specific example:

~~~yaml
app:
  insert:
    chunk-size: 250
    jdbc-batch-size: 100
    max-workers-per-pod: 4
~~~

These are **custom application properties**, not automatically applied by Spring Batch. Your `StepBuilder.chunk(...)` code must bind `app.insert.chunk-size` via `@Value`/`@ConfigurationProperties`, validate `>0`, and cap upper bounds sensibly. Never allow operators to inject `chunkSize=-1` or 1,000,000 via environment variables without validation.

**Size changes require compatible execution/`JobInstance` handling:** never casually alter chunk size mid-restart on a failed job without checking reader state, checkpoints, repeatability, and writer idempotency. Tuning changes often belong on a **new job instance**, not live hot reloads.

## 23. Phased configuration rollout

Never turn on a new chunk size across all workers alongside simultaneous schema/driver/SQL changes. Controlled rollout:

1. **Baseline:** snapshot config, metrics, throughput, and output oracle.
2. **Staging:** test candidate sizes against equivalent target states, recording cold vs. warm runs.
3. **Fault tests:** rollback-before-commit, crash-after-commit, replays, and restarts.
4. **Load/stress:** scale workers to production concurrency; monitor DB locks/WAL/pools.
5. **Canary:** apply the new config to a scoped subset of job instances/worker deployments.
6. **Compare:** within the same input/workload class, compare unique business outcomes/s, wall-clock, error rates, tail latency, and DB saturation.
7. **Rollback config:** on regression, revert to the old size for **new jobs** while staying consistent with running/restartable jobs.
8. **Document:** record decisions, assumptions, driver versions, DBA limits, and alert thresholds.

### 23.1. Rolling deployment warning

When scaling from 4 to 8 pods during a rollout, old and new pods may overlap, opening extra connection pools and processing partitions with differing batch sizes. You must:

- Budget the **surge** in total Hikari connections.
- Preserve schema/message-converter compatibility.
- Keep `JobRepository` and partition plans consistent.
- Drain old workers cleanly or fence stale worker effects.
- Log configuration version per `JobExecution`/worker instance for forensics.

Never kill active JDBC sessions mid-chunk commit just to change `B`; use controlled lifecycle shutdown/stop/restart.

### 23.2. When to revert?

Roll back the canary upon any of these signals:

- Output mismatch or duplicate business effect.
- Clear jump in job failures/retries after the change.
- Chunk/commit p95/p99 breaching SLOs.
- Sustained PostgreSQL lock/WAL/IO or Hikari pending saturation.
- Heap/GC or OOM risk breaching budgets.
- Job wall-clock fails to improve even though writer attempt rate rose.
- Broker queue age or consumer timeouts climb due to oversized chunks/messages.

**Correctness regressions are hard blockers**—never trade them for a few percent of throughput.

## 24. Runbook: larger batch insert size lowers throughput

Suppose ops raises `chunkSize=250` to `2_000` and observes:

~~~text
writer-attempts/s:         45k -> 66k
new-unique-business/s:     39k -> 31k
Hikari pending:             0  -> 28
DB Lock waits:             spiked sharply
chunk p95:                 80ms -> 920ms
rollback/retry rate:       up 3x
job wall-clock:            18m -> 25m
~~~

This is **not a successful optimization** merely because writer attempts climbed. The system is likely reworking items, holding transactions/locks longer, contending on connections, and reducing **useful committed outputs**.

### Step 1 — Verify which size actually changed

Check:

- `chunkSize` in `StepBuilder.chunk(...)`.
- `jdbcBatchSize` in custom writers or Hibernate.
- PostgreSQL `reWriteBatchedInserts` on the **exact business datasource**.
- Row widths and SQL `INSERT/UPSERT/RETURNING`.
- Active workers/partitions, broker prefetch, and Hikari pool limits.

Never call an environment variable "batch size" unless application code actually reads it. Check config versions and any overlapping old/new pods from rolling deploys.

### Step 2 — Lock numerator and denominator

Does the dashboard show writer **attempted** items/s, `StepExecution.writeCount/s`, or **new unique committed business keys/s**? Are retries, filters, skips, or `ON CONFLICT DO NOTHING` active? Measure over the exact same snapshot and time window rather than summing asynchronous worker peaks.

### Step 3 — Verify input/output correctness

Compare expected unique keys/amounts/checksums via output SQL; on mismatch, halt rollout and investigate data integrity. Never "fix" things by raising chunk size further or skipping extra items just to reach `COMPLETED`.

### Step 4 — Inspect transaction boundaries and commit costs

Verify `businessTransactionManager`, connections, pools, and `ItemWriter`. Did a writer open `REQUIRES_NEW` or auto-commit? SQL `executeBatch` is not `COMMIT`; if a transaction rolled back, its SQL writes do not count as new outputs. When commit outcomes are unknown, reconcile before retrying.

### Step 5 — Analyze the database

Inspect `pg_stat_activity`, `pg_blocking_pids`, WAL rates, disk latency, CPU, indexes, triggers, and `pg_stat_statements` if available. If lock waits/transaction ages climb at large sizes:

- Lower chunk size/concurrency for **new work**.
- Locate hot update keys or foreign-key/index contention.
- Optimize transaction duration and SQL plans.
- Avoid expanding connection pools just to queue more threads behind the same lock.

### Step 6 — Analyze memory/JVM

Inspect heap allocations, GC pauses, RSS/pod memory, and payload bytes per item. If large chunks retain thousands of entity graphs/JSONB payloads, lower chunk/JDBC batch size or use properly contracted streaming/staging. Never size solely by item count when row widths vary wildly.

### Step 7 — Analyze reader/broker/metadata

If the worker writer is not the bottleneck:

- Reader `fetchSize`, SQL `EXPLAIN`, input network/I/O.
- `JobRepository` write latency, partition counts/manager aggregation.
- Broker queue age, ready/unacked messages, prefetch, serialized bytes.
- CPU-bound processors, GC, or external APIs.

If one trailing partition dominates, tuning `Partitioner`/workload balance on a **new job** works better than changing batch size.

### Step 8 — Shed load safely and protect retries

Throttle new worker/manager dispatches or consumer concurrency per backpressure policy. Apply bounded retries/backoff/jitter for `40P01`/`40001`. Never mass-kill workers mid-chunk commit just to see if things speed up—that creates unknown commit outcomes and extra replays.

### Step 9 — Revert to a proven configuration

For **new `JobInstance`s**, restore `chunkSize`/JDBC batch size/driver flags to the benchmarked baseline. For restarting `FAILED` jobs, inspect checkpoints, input snapshots, partition names, chunk semantics, and writer idempotency before changing any knob.

### Step 10 — Re-benchmark and add regression coverage

Re-run equivalent fixtures recording **useful throughput, job wall-clock, p95/p99, WAL/locks, Hikari pending, retries, and the output oracle**. Add regression tests covering the exact failure boundary uncovered rather than raising timeouts and declaring victory.

## 25. Anti-patterns when tuning batch insert size

| Anti-pattern | Why it is dangerous | Correct practice |
|---|---|---|
| "More rows/batch is always faster" | Memory, locks, WAL, rollback costs grow | Benchmark sizes against SLOs and DB pressure |
| Confusing `chunkSize` with `hibernate.jdbc.batch_size` | Two separate layers | Separate transaction granularity from ORM/JDBC batches |
| Tuning only `fetchSize` to speed up inserts | Reader knob is not a writer knob | Measure reads, writes, and commits separately |
| Calling `JdbcTemplate.update()` row-by-row and calling it JDBC batching | Excessive SQL calls and round-trips | `JdbcBatchItemWriter` or `batchUpdate` |
| Buffering items across multiple committed chunks | Checkpoints advance ahead of DB flush | Keep writes inside transactions or design staging/outbox |
| `ON CONFLICT DO NOTHING` and calling `writeCount` = new rows | Duplicate no-ops and update-count semantics | Business unique counts/checksums |
| Running benchmark 2 against a populated target | Measures no-ops instead of new inserts | Reset/reseed equivalent target states |
| Enabling `reWriteBatchedInserts` assuming all SQL rewrites | SQL/driver/version restrictions apply | Inspect actual SQL and benchmark on/off |
| Building multi-row `INSERT` with unbounded binds | Breaches PostgreSQL/driver limits | Split by parameter/payload budgets |
| Using Hibernate `IDENTITY` expecting automatic batching | ID generation can disable batching | Inspect ORM SQL statistics |
| Dropping primary/unique indexes for throughput | Can break idempotency | Preserve correctness constraints |
| Adding duplicate indexes "for faster reads" | Increases insert/WAL overhead | Use `EXPLAIN` and index inventories |
| Counting `BatchUpdateException.updateCounts` as committed rows | SQL execution is not commit | Query outputs after transaction completes |
| Treating `EntityManager.flush` as `COMMIT` | Flushes can still roll back | Test physical transaction boundaries |
| Writer using a datasource outside the chunk transaction | Rollbacks fail to undo outputs | Wire matching manager + rollback tests |
| `REQUIRES_NEW` to "avoid rollbacks" on every insert | Inner commits survive outer rollbacks | Use only when business semantics intend it |
| Benchmarking one worker and jumping straight to 16 | Shared DB saturates/locks | Load test production concurrency |
| Growing Hikari pool when DB is lock-bound | More connections just wait on locks | Find blockers and reduce contention |
| Measuring only peak writer attempts/s | Retries inflate fake numbers | Unique business outcomes and wall-clock |
| Putting `paymentId` into metric labels | Cardinality explosion | Low-cardinality tags + logs |
| Infinite retries on failing batches | Retry storms and duplicate side effects | Bounded retries/backoff/idempotency |
| Changing `run.id` on restart | Spawns a new `JobInstance`, skips checkpoints | Preserve identifying parameters |
| Altering partition plans mid-restart | Work ownership/checkpoints misalign | Keep stable plans or explicit migrations |
| Testing huge chunks on H2 to claim PostgreSQL behavior | Transactions/SQL/locks differ | Real PostgreSQL Testcontainers |
| Returning `COMPLETED` solely from manager replies | Replies differ from business commits | Shared repository + business reconciliation |

## 26. Pre-decision checklist for batch insert size

- [ ] Distinguished `chunkSize`, JDBC batch size, Hibernate batching, multi-row SQL, and remote message batch size.
- [ ] Defined goals: useful throughput, wall-clock SLA, resource budgets, rollback/restartability.
- [ ] Immutable input snapshot and reproducible output target state established.
- [ ] Reader uses stable sort keys, non-overlapping partition ranges, and proper checkpoints.
- [ ] `JdbcBatchItemWriter`/custom writer targets the **exact business datasource**.
- [ ] Chunk step uses a transaction manager covering the SQL writer.
- [ ] Tested SQL execution followed by pre-`COMMIT` throw, verifying chunk outputs roll back cleanly.
- [ ] Verified previously committed chunks are not expected to roll back when a later chunk fails.
- [ ] When splitting `jdbcBatchSize < chunkSize`, preserved the exact same transaction boundary.
- [ ] Avoided buffering items in custom writers across chunk commits without recovery design.
- [ ] `ON CONFLICT DO NOTHING` handles duplicate keys with **differing payloads**.
- [ ] For external APIs/brokers/files, designed outboxes/idempotency/compensation as required.
- [ ] Avoided using `writeCount` or JDBC update counts as business committed-row oracles.
- [ ] Verified exact key sets/checksums/totals after every benchmark and restart.
- [ ] Configured `reWriteBatchedInserts` on the **exact target pool** and inspected real SQL.
- [ ] Benchmarked rewrite `true` vs. `false` on identical driver/database/SQL.
- [ ] Kept batch bind-parameter counts and payload bytes below real limits.
- [ ] For Hibernate, verified `jdbc.batch_size`, `order_inserts`, entity ID strategy, and actual SQL.
- [ ] Measured heap, GC, and row-width distributions at target chunk sizes.
- [ ] Measured Hikari active/idle/pending/acquire p95.
- [ ] Measured PostgreSQL lock waits, WAL, indexes/triggers, I/O, and CPU.
- [ ] Avoided adding duplicate indexes when primary key indexes suffice.
- [ ] Isolated chunk size, JDBC batch size, and worker concurrency in separate benchmark phases.
- [ ] Executed multiple runs with medians/variance, warm-ups, and rotated config ordering.
- [ ] Tested 1/2/4/8/16 worker slots on realistic workloads.
- [ ] Measured slowest partition/max duration to expose skew and tails.
- [ ] For remote chunking, checked message bytes, broker limits, and redeliveries.
- [ ] Configured bounded retry/skip policies with backoff and tested on real PostgreSQL.
- [ ] Tested worker crashes before/after commit and restarts on the same `JobInstance`.
- [ ] Avoided changing chunk size/partition plans mid-restart without compatibility tests.
- [ ] Budgeted connection surges and worker draining for canary/rolling deploys.
- [ ] Prepared rollback configs/runbooks for throughput drops or data mismatches.
- [ ] Built dashboards for useful rows/s, job wall-clock, p95/p99, retries, and DB pressure.
- [ ] Finalized size only after both performance and data correctness gates passed.

## 27. Practice exercises

### Exercise 1 — Distinguishing C and B

A worker uses `chunkSize=600`, a custom writer caps each JDBC batch at 125 items, and 1,330 valid items need writing.

1. Compute the theoretical chunk count (no filters/skips/retries).
2. Compute JDBC batch calls inside each chunk (including the final chunk).
3. If the fourth call of the first chunk throws before `COMMIT`, do earlier calls of **that same chunk** keep rows in the business DB?
4. If the first chunk `COMMIT`s and the second chunk fails, does the first chunk's output remain?

**Hint:** distinguish `executeBatch` call counts from transaction commits. Splitting JDBC calls inside a chunk does not split the transaction boundary.

### Exercise 2 — Benchmarking chunk size

Seed 100,003 `Payment`s per Section 4. Run a single worker with `chunkSize=1/50/100/250/500/1000`:

- Reset/reseed target staging before each run.
- Hold DDL, driver, Hikari, and resource budgets fixed.
- Measure job wall-clock, unique business keys/s throughput, chunk p95, and PostgreSQL WAL/locks.
- Run at least three rounds with rotated size order.
- Choose a size based on SLOs and variance rather than solely the fastest single run.

Explain why a second run over an already-populated target using `DO NOTHING` yields misleading results compared to fresh inserts.

### Exercise 3 — Hold chunk size, split JDBC batch size

Use `chunk(500)` and a custom `JdbcTemplate.batchUpdate(sql, items, batchSize, setter)` writer. Test `B=25/50/100/250/500` on identical inputs and target states. Inspect returned `int[][]` counts to understand driver behavior, yet **never** treat them as proof of commit; query unique business rows after the job completes.

### Exercise 4 — Testing rollback across multiple JDBC calls

Take `SplitJdbcBatchRollbackIT` from Section 19. Change `batchSize=2` to 1, 3, and 4; keep four records in the transaction and inject an exception **after `batchUpdate` before `COMMIT`**. For every size, expected output after rollback is **0 rows**. Remove the exception and verify **4 rows**.

What happens if `JdbcTemplate` points to the wrong datasource with an auto-committing connection? Design a negative test in your test database to catch it.

### Exercise 5 — Driver rewrite

On real PostgreSQL/pgjdbc, create two pool configs differing only in `reWriteBatchedInserts`. Compare:

1. Simple parameterized `INSERT`.
2. `INSERT ... ON CONFLICT DO NOTHING`.
3. Inserts needing returned generated keys/`RETURNING`.

Record actual SQL behavior, execution time, update counts, memory, and output correctness. Explain why you cannot claim rewrites always help or always apply from the config flag alone.

### Exercise 6 — Bind-parameter limits

An app-constructed multi-row insert has 12 placeholders/row. With a confirmed practical cap of 65,535 binds/statement on your driver/protocol, compute the **maximum rows from the bind-count constraint alone**:

\[
\left\lfloor \frac{65535}{12}\right\rfloor.
\]

Then design a **lower cap driven by payload bytes, memory, and transaction latency**. Never assume the mathematical ceiling is the optimal operational size.

### Exercise 7 — JPA ID strategy

Create a `PaymentEntity` persisted via JPA. Benchmark `hibernate.jdbc.batch_size=50` with `IDENTITY` vs. a project-supported sequence allocation strategy. Read Hibernate/JDBC statistics and actual SQL batches. Explain why `chunk(500)` does not guarantee Hibernate emits 500 rows per JDBC batch.

### Exercise 8 — Row width and memory

Create two fixtures of 100,000 items each:

- A: small `Payment` payloads (a few hundred bytes each).
- B: records carrying ~64 KiB JSONB or document payloads.

Compare `chunkSize=100/500/2000` under identical worker/memory limits. Measure heap/GC/RSS, writer p95, DB WAL/IO, and OOM risk. Design a **max bytes per chunk** or split writer strategy when row widths vary widely.

### Exercise 9 — Do extra workers still help?

Run the same snapshot with 1/2/4/8/16 workers at chunk 250. Compute speedup and efficiency from job wall-clock. Once Hikari pending/DB lock waits climb while unique throughput drops, pick a new worker/batch size instead of blindly expanding the connection pool.

### Exercise 10 — Partition tail

Create four partitions: three with 25,000 narrow rows each, and the fourth with 25,000 wide rows/hot keys. Measure max partition duration, worker utilization, and job wall-clock at the same `chunkSize`. Propose partition weighting for a **new job instance**, and explain why the partition map must not change when restarting a failed instance.

### Exercise 11 — Idempotent replay

Run the writer with 1,003 payments, then simulate retrying an already-committed chunk after a lost worker reply. `ON CONFLICT DO NOTHING` preserves unique keys; measure differences among writer attempts, `writeCount`, and affected new rows. Next change one payment's amount while reusing `payment_id` and design a policy to detect **conflicting duplicate payloads** rather than silently ignoring them.

### Exercise 12 — Failure mid-JDBC batch

Inject a unique constraint violation at item 125 inside a 250-item chunk. Compare:

- Fail-fast: chunk rolls back, job becomes `FAILED`, zero partially committed rows from the chunk.
- Fault-tolerant skip: framework handles retry/scan/skip per policy and commits valid items exactly once.

Verify `read/write/skip/rollback counts`, exact key sets, and zero duplicate non-transactional side effects when the writer replays.

### Exercise 13 — Remote chunking message size

A message holds 1,000 items averaging 100 KiB each before serialization. Estimate raw payload MiB; check broker message/frame/prefetch limits and memory copying overhead. Design a safe chunk size, retry/ACK/correlation strategy, and test losing a reply after business commit.

### Exercise 14 — Comparing JDBC batches with PostgreSQL COPY

In staging, ingest 5 million append-only records two ways:

1. `JdbcBatchItemWriter`/custom `batchUpdate` keeping indexes and business constraints intact.
2. PostgreSQL `COPY` into staging, validate, then merge into the final table.

Record total wall time, DB/WAL/IO, disk footprint, idempotency/restart steps, data integrity, and operational complexity. Never declare `COPY` superior for every workload if staging merges bottleneck or semantics differ.

### Exercise 15 — Incident runbook

A system switches from `chunkSize=250` to 5,000 and scales from 4 to 16 workers simultaneously. Post-rollout:

~~~text
Hikari pending:      0 -> 44
DB Lock waits:       up
WAL write latency:   up
writer attempts/s:   1.8x
business rows/s:     down 25%
job wall-clock:      up
rollback count:      up
~~~

Outline the investigation sequence to determine:

- Did batch size cause it, worker count, or both?
- Which transaction manager and writer SQL are actually active?
- Are duplicates/retries/`DO NOTHING` inflating an "artificial" attempt rate?
- Should you lower concurrency, shrink chunk size, tune hot keys/indexes, or grow pools?
- How do you roll back the canary while preserving restart correctness?

Propose a follow-up benchmark matrix changing only **one variable per phase**.

### Exercise 16 — Designing production guardrails

Build `@ConfigurationProperties` for `chunk-size` and `jdbc-batch-size`, validating `min=1` and a max grounded in your project's row widths and DB budget. Log the config version in worker logs/traces. Simulate invalid configs, rolling pod deployments, stale worker requests, and restarting a `FAILED` job. Verify the app rejects bad configs **before launching jobs** without silently mutating partition/checkpoint logic.

### Self-check questions

- Can chunk size and JDBC batch size differ?
- What unit does standard `JdbcBatchItemWriter` normally batch by?
- Why is a successful `JdbcTemplate.batchUpdate()` not yet a commit?
- If a 500-item chunk splits into five 100-item JDBC batch calls, can one failing call roll back all 500 items?
- How does `hibernate.jdbc.batch_size` interact with `GenerationType.IDENTITY`?
- Why does `reWriteBatchedInserts=true` not prove SQL was rewritten?
- How do bind-parameter counts and row width affect batch size?
- Why does having 100,003 rows from run 1 make run 2 with `ON CONFLICT DO NOTHING` a non-equivalent benchmark?
- Why can `StepExecution.writeCount` not be used as PostgreSQL's newly inserted row count?
- When many workers run concurrently, why can an optimal single-worker size turn bad?
- Why does `COPY` require dedicated staging/restart design?
- What checks are needed before changing chunk size on a failed job awaiting restart?
- If p95 commit latency breaches SLOs while throughput rises slightly, how should you decide?

## 28. Summary

**Tuning batch insert size** means optimizing a chain of boundaries: **reader fetching, Spring Batch chunk transactions, JDBC/Hibernate batching, PostgreSQL execution/commits, and worker concurrency**. These sizes are **not synonymous**, nor do they automatically scale together when changing `chunkSize`.

A reliable workflow:

1. **Redefine "fast"** via unique valid committed business rows/s, job wall-clock, tail latency, and resource budgets.
2. **Keep data/DDL constant**, measure baselines, and vary `chunkSize`, JDBC `batchSize`, and driver rewrites one by one before scaling workers.
3. **Verify transaction boundaries** with PostgreSQL tests: multiple JDBC batches inside one chunk must roll back together when sharing a physical transaction.
4. **Monitor the full pipeline:** heap/GC, writer latency, commit/WAL/locks, Hikari pending, broker/`JobRepository`, and partition tails.
5. **Protect correctness:** business unique keys/checksums, retry/skip, idempotency, checkpoints, restarting the exact `JobInstance`, and handling unknown commit outcomes.
6. **Roll out with control:** staging, load tests, canaries, phased rollouts, backpressure, and config rollback runbooks.

**No single batch insert size fits every workload.** The best value is one benchmarked on a real system that delivers high useful throughput within memory/database/latency limits and still produces accurate business outputs after rollbacks, retries, or restarts.
