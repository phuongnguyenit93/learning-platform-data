# Optimizing Batch Operations and Transaction Hold Time

> Chapter: **Performance and Deployment**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using layered architecture. When processing many records, a good design balances database round trips, memory footprint, and transaction duration. This lesson focuses on two related techniques with different goals: **batching** to reduce the overhead of repeated operations, and **limiting transaction hold time** to reduce how long connections, locks, and database resources are held.

A large batch does not mean a long transaction. You can group many statements into a JDBC batch while still dividing work into chunk-sized transactions. Conversely, a single transaction can contain thousands of operations even if each SQL statement is sent individually. Both batch size and commit boundaries must be designed around business consistency requirements.

## 1. Why are row-by-row operations expensive?

Suppose a job imports 10,000 rows of data. If each row is saved via a separate repository call and each call makes a round trip to the database, the application incurs repeated network transfers, protocol handling, statement parsing/execution, and transaction coordination. The fixed overhead per call can outweigh the actual work on a single row.

A simple loop like this may work functionally yet perform poorly:

```java
for (ImportRow row : rows) {
    repository.save(mapToEntity(row));
}
```

If `save` emits a separate statement per object, 10,000 rows can create massive back-and-forth with the database. If all of them sit inside one transaction, the transaction remains open until the entire loop finishes.

Common problems include:

- Many round trips and repeated parsing/execution of small statements.
- ORM holding too many entities in the persistence context, increasing memory usage and dirty-checking cost.
- A long transaction holding a connection for a long time; write operations may hold locks until commit.
- When an error occurs near the end, rolling back a huge volume of work can take significant time.
- Other requests wait on resources or locks, raising system-wide latency.

Batching reduces how often repeated operations are sent. Chunking and shorter transactions control how much work commits together. Both techniques are commonly combined.

## 2. What is batching and where does it cut costs?

**Batching** groups similar operations to send or execute together. With JDBC, instead of calling `executeUpdate()` per record, the application can add multiple parameter sets to a `PreparedStatement` and call `executeBatch()`.

JDBC example:

```java
String sql = """
    insert into product_snapshot(product_id, quantity, captured_at)
    values (?, ?, ?)
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    int pending = 0;

    for (ProductSnapshot snapshot : snapshots) {
        statement.setObject(1, snapshot.productId());
        statement.setInt(2, snapshot.quantity());
        statement.setTimestamp(3, Timestamp.from(snapshot.capturedAt()));
        statement.addBatch();

        if (++pending == 100) {
            statement.executeBatch();
            statement.clearBatch();
            pending = 0;
        }
    }

    if (pending > 0) {
        statement.executeBatch();
    }
}
```

This snippet batches up to 100 parameter sets per `executeBatch()` call. In a real application, connections and transactions should be managed by the project's transaction manager or data access mechanism; the example omits that boilerplate to focus on batching.

Batching reduces how many times statements are sent from the application to the database, though it does not mean the database performs only one internal operation. The database still checks constraints, updates indexes, writes logs, and processes each row according to statement semantics. Actual gains depend on the driver, database, batch size, statement type, and data.

## 3. Choosing batch size and chunk size

Two parameters are often discussed:

- **Batch size:** the number of operations grouped in a single batch sent to the database or one ORM flush.
- **Chunk size:** the number of records processed in one unit of work, typically the scope of one transaction before committing.

For example, a chunk of 500 records may be sent in 10 batches of 50 statements each. Once the chunk finishes, the transaction commits. Batch size and chunk size do not have to match.

There is no single optimal number for every system. Too small a batch reduces the benefit of grouping; too large a batch can spike memory, create huge payloads, hold resources longer, or make errors harder to isolate. Too small a chunk increases commit frequency and transaction overhead; too large a chunk prolongs transactions and increases rollback work on failure.

Start with a moderate size and measure processing time, memory, round trips, lock waits, and error rates. Experiment with larger and smaller batch/chunk sizes on realistic data to find the balance. Do not pick sizes based solely on the line count of a tiny sample file.

## 4. Batch inserts and updates with JPA/Hibernate

Hibernate can group insert/update statements into JDBC batches. You can configure these properties in Spring Boot:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

- `hibernate.jdbc.batch_size` sets the maximum statements Hibernate groups per batch.
- `hibernate.order_inserts` and `hibernate.order_updates` ask Hibernate to sort operations by entity type so compatible statements have more opportunities to batch.

These properties enable Hibernate batching; they do not guarantee every operation will batch. Check SQL logs or Hibernate statistics to confirm that the driver and mappings actually produce batches.

### Saving many entities does not automatically mean JDBC batching

`JpaRepository.saveAll(...)` is an API for saving a collection of entities, yet the method name itself does not guarantee a single JDBC batch. Implementation details, Hibernate settings, ID generation strategies, and entity state all influence the statements sent. Measure actual SQL instead of inferring performance from method names.

One point to watch: the `IDENTITY` ID generation strategy typically prevents Hibernate from batching inserts via JDBC, because Hibernate must execute each insert to retrieve the database-generated ID. For high-volume inserts, choose an ID strategy compatible with batching and database/provider support early on.

### Bounding the persistence context with flush and clear

When persisting thousands of entities inside one transaction, Hibernate may keep them in the persistence context until flush/clear. This increases memory consumption and dirty-checking overhead. You can flush and clear periodically:

```java
@Service
public class ProductChunkWriter {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void writeChunk(List<ProductImportRow> rows) {
        int count = 0;
        for (ProductImportRow row : rows) {
            entityManager.persist(ProductEntity.from(row));

            if (++count % 50 == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        entityManager.flush();
        entityManager.clear();
    }
}
```

`flush()` synchronizes pending changes to the database within the current transaction; it does not commit the transaction. `clear()` detaches managed entities from the persistence context. After `clear`, previously managed entities become detached; do not continue relying on dirty checking for them.

If an entity must be referenced after clearing, save its ID or needed data rather than expecting the old instance to stay managed. For relationships between entities within the same chunk, persist them in the right order or use explicitly designed mappings and flush points.

## 5. Splitting work into chunks and short transactions

To avoid wrapping an entire file in one transaction, split input into chunks and call a writer with its own transaction per chunk:

```java
@Service
public class ProductImportCoordinator {
    private final ProductChunkWriter writer;

    public ProductImportCoordinator(ProductChunkWriter writer) {
        this.writer = writer;
    }

    public void importAll(Iterator<ProductImportRow> input) {
        while (input.hasNext()) {
            List<ProductImportRow> chunk = new ArrayList<>(500);
            while (input.hasNext() && chunk.size() < 500) {
                chunk.add(input.next());
            }
            writer.writeChunk(chunk);
        }
    }
}
```

`ProductChunkWriter.writeChunk(...)` in the previous example is invoked through a separate Spring bean so `@Transactional` can be applied via proxy. If the coordinator and writer sit in the same class and invoke the transactional method via `this.writeChunk(...)`, internal self-invocation usually bypasses Spring's default proxy, so the annotation may not start a new transaction as expected.

Each time `writeChunk` succeeds, that chunk's transaction commits. If the 8th chunk fails, previously committed chunks remain persisted; only the failing chunk rolls back within its transaction. This is a key trade-off compared to a single transaction covering the entire dataset.

If business rules mandate that the whole file succeed or fail as one atomic unit, you cannot arbitrarily commit per chunk and treat it as equivalent. You may need one large transaction, or an alternative design such as loading into a staging table, validating everything, and promoting state in a controlled operation. The choice depends on data volume, database limits, and atomicity requirements.

## 6. Reading data in batches to avoid loading everything into memory

Batching does not apply only to writes. When processing large datasets, avoid calling `findAll()` and holding every entity in memory. Read by pages or ID groups instead.

Example using offset pagination:

```java
Pageable pageable = PageRequest.of(0, 500, Sort.by("id"));
Page<Product> page;

do {
    page = productRepository.findAll(pageable);
    process(page.getContent());
    pageable = page.nextPageable();
} while (page.hasNext());
```

This is straightforward, yet large offsets can get expensive because the database skips many rows before returning later pages. When data is very large and has a stable sort key, keyset pagination can be faster: query the next page with `id > :lastSeenId`, ordered by `id`, and limited to the page size.

```sql
SELECT id, sku, name
FROM product
WHERE id > :lastSeenId
ORDER BY id
LIMIT 500;
```

Keyset pagination requires deterministic ordering and a pagination key that does not mutate during processing. With multi-column sorting, the continuation predicate must compare columns in exact order and end with a unique tie-breaker. On continuously changing data, define a snapshot or filter condition to avoid skipping or reprocessing records.

## 7. Why limit transaction hold time?

Long transactions create multiple costs:

- **Holding connections longer:** a pool connection stays occupied for the entire transaction, leaving fewer connections for other requests.
- **Holding locks longer:** write operations generally hold locks until commit/rollback; other transactions may have to wait.
- **Database pressure:** depending on isolation level and engine, old snapshots or long-running sessions can delay version cleanup, inflate logs, or hold internal resources.
- **Expensive rollbacks:** the more changes accumulated, the longer aborting the whole work can take.
- **Higher conflict probability:** long-lived transactions are more likely to hit lock contention, deadlocks, or serialization failures.

A common design mistake is opening a transaction and then calling an external service:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command) {
    Order order = createOrder(command);
    orderRepository.save(order);

    paymentClient.charge(order); // Network call inside transaction
    notificationClient.sendConfirmation(order);
}
```

HTTP calls can be slow, time out, or retry while the transaction holds a database connection and potentially database locks. Nor can a database transaction roll back a payment already captured by a provider or an email already sent.

Keep transactions focused on database reads/writes requiring consistency. For external integrations, consider suitable coordination patterns: persist state and an outbox event in the same transaction so a post-commit worker dispatches the message; or use a workflow/saga when a multi-system process needs compensating actions. Do not assume a JPA `@Transactional` encompasses an independent HTTP service.

## 8. Choosing transaction boundaries by business requirements

Short transactions are a useful goal, though not a reason to split boundaries arbitrarily. Transaction boundaries must protect changes that need to commit or roll back together.

| Organization style | Characteristics | When appropriate |
|---|---|---|
| One transaction for the entire job | All changes succeed or roll back together | Moderate data size and whole-job atomicity is mandatory |
| One transaction per chunk | Each group commits independently | High-volume import/export where partial progress and checkpoints are acceptable |
| One transaction per record | Errors isolated to single items, but high commit count | Independent processing, moderate volume, or per-item error isolation required |
| Staging then promotion | Data loaded and validated first, then applied in a controlled step | Large volume still needing a clear atomic publication step |

Define explicitly what is allowed to happen if part of the work fails. If each chunk commits independently, the system needs to know which chunks finished and how to resume. If everything must be atomic, account for transaction duration, log volume, locks, and operational limits.

## 9. Idempotency, checkpoints, and retries

When each chunk commits separately, the job may halt after several chunks finish. To resume safely, store a checkpoint or determine the processed range. A checkpoint might be the last committed ID, chunk index, or a stable source key.

Retries must also be designed carefully. If a client or worker cannot tell whether a write committed, rerunning can create duplicate data. Use idempotency keys, unique constraints, conditional upserts, or processing status markers so each record is applied at most once in business terms.

For transient failures like deadlocks or serialization failures, you can retry the entire transaction/chunk with bounded attempts and backoff. Do not retry only the final SQL statement when earlier steps relied on a snapshot or state that may no longer be valid. Deterministic validation or bad-data errors will not resolve on retry; log or route them for source data remediation.

If a chunk holds many records and only one fails, two common strategies apply:

- Roll back the whole chunk, record the error, and reprocess the chunk after fixing data.
- Isolate the invalid record and write only valid records according to a predefined business policy.

The second strategy can be useful for imports that do not require whole-file atomicity, though rejected records must be reported clearly. Do not silently swallow constraint errors.

## 10. Measuring effectiveness and detecting long transactions

You cannot tell whether batching improved performance merely by reading code. Measure:

- Number of SQL statements and round trips per chunk.
- Average and percentile processing time per chunk.
- Persistence context size and heap usage.
- Transaction duration from start to commit.
- Connection pool active/idle counts and connection acquisition wait time.
- Lock waits, deadlocks, rollbacks, and timeouts.
- Overall throughput under concurrent load, not only single-threaded run speed.

With Hibernate, enable SQL/batch logging or statistics in development to confirm batches are actually sent. On the database side, check slow query logs, execution plans, lock monitoring, and transaction metrics depending on the DBMS. Do not leave sensitive SQL logging or unnecessary verbose logging enabled in production if it exposes data or causes overhead.

Measure on data with distributions and sizes close to production. A batch running fast on 100 rows can behave very differently with millions of rows, multiple indexes, triggers, constraints, and concurrent users.

## 11. Common pitfalls

- **Putting all data in a single transaction:** makes atomicity easy yet can hold connections/locks too long and make rollbacks heavy.
- **Assuming `saveAll()` always performs batch inserts:** high-level APIs do not guarantee the driver receives JDBC batches.
- **Setting a huge batch size upfront:** can inflate memory and latency, or clash with driver/database limits.
- **Confusing `flush()` with `commit()`:** flush sends changes to the database within the transaction; commit finishes the transaction successfully.
- **Calling `clear()` and still treating entities as managed:** entities after clear are detached, so dirty checking no longer tracks them.
- **Calling external APIs inside long transactions:** network latency stretches database resource hold time without providing distributed atomicity.
- **Committing per chunk without checkpoints/idempotency:** reruns can write duplicates or skip records.
- **Splitting transactions too small without considering consistency:** records that belong together may commit in an incomplete state.

## 12. Checklist when designing batch processing

Before implementing, answer:

1. How large is the dataset, and is loading everything into memory avoided?
2. Which operations can group into JDBC/ORM batches? Do the driver and ID strategy support them?
3. What are the initial batch size and chunk size, and based on what measurements?
4. Should each chunk be atomic or must the entire job be atomic?
5. Does the transaction span long CPU work, user waits, or network calls?
6. After `flush`/`clear`, which entities become detached and where are they still referenced?
7. If the process stops midway, how will checkpoints and retries behave?
8. How are duplicate writes prevented when a chunk reruns?
9. Which metrics will confirm round trips, transaction duration, lock waits, and throughput improved?

A sound batch pipeline typically reads data in moderate groups, transforms outside transaction hold time when possible, writes with appropriate batching, commits at business boundaries, and records checkpoints for recovery. Verify with real measurements and adjust batch/chunk sizes based on load rather than applying a hardcoded constant to every environment.

## Key takeaways

- Batching reduces the cost of repeated database round trips; batch size is the number of operations grouped in one send.
- Chunk size typically defines the data processed in a unit of work or transaction; batch size and chunk size can differ.
- Hibernate must be configured and verified via actual SQL; `saveAll()` does not guarantee JDBC batching, and `IDENTITY` generation generally restricts batch inserts.
- `flush()` syncs changes within a transaction; `clear()` detaches entities from the persistence context; neither replaces commit.
- Long transactions hold connections and can hold locks/snapshots long, increasing contention and rollback cost.
- Choose transaction boundaries by atomicity needs; per-chunk commits require clear checkpoints, idempotency, and retry policies.
- Avoid calling external services inside long database transactions; use an outbox or suitable workflow when coordinating multiple systems.
- Measure round trips, throughput, heap, transaction duration, connection pools, and lock waits to confirm optimizations work.
