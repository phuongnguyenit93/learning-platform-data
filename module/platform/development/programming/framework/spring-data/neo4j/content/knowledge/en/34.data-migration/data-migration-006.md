# Using UNWIND with Batched Data and Stable IDs

When importing thousands or millions of records into Neo4j, sending one query per record typically creates excessive round trips and increases transaction overhead. Cypher provides `UNWIND` to turn a parameter list into input rows; the application can send a batch of maps in a single call, then use `MERGE` and `SET` to create or update nodes and relationships.

To allow a migration to resume after a timeout, crash, or retry, each record needs a stable identifier taken from the data source. Use that identifier as the `MERGE` key, place a corresponding uniqueness constraint, and design write operations to be idempotent. Batching only reduces processing overhead; stable IDs and transaction boundaries are what allow a migration to resume safely.

## 1. UNWIND Turns a List into Rows

`UNWIND` takes a list and produces one row for each element. Each element is bound to the variable in the `AS` clause:

```cypher
UNWIND ["Lan", "Minh", "Hoa"] AS name
RETURN name;
```

The result has three rows, each containing one `name` value. For migration data, the list is usually passed as a parameter rather than hardcoded into Cypher:

```cypher
UNWIND $rows AS row
RETURN row.externalId AS externalId,
       row.name AS name;
```

`$rows` is a parameter holding a list of maps. `row` represents one element, from which keys such as `row.externalId`, `row.name`, or `row.email` can be read.

`UNWIND` is very useful when the application has read data from CSV, an API, or a legacy system and wants to send multiple records in a single Neo4j request. Split data into moderately sized batches instead of sending an unbounded list.

## 2. Using a Stable ID as the MERGE Key

Suppose the source data has a customer table with a `legacyCustomerId` code. This code is stable across imports and unique in the source system. You can map it to `externalId` on the `Customer` node.

Before importing, create a uniqueness constraint:

```cypher
CREATE CONSTRAINT customer_external_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.externalId IS UNIQUE;
```

The constraint protects the data invariant even when two concurrent transactions write the same external ID. Inspect existing data before creating the constraint if the graph already contains legacy `Customer` nodes.

Upsert query by stable ID:

```cypher
UNWIND $rows AS row
MERGE (c:Customer {externalId: row.externalId})
SET c.name = row.name,
    c.email = row.email,
    c.sourceSystem = row.sourceSystem,
    c.updatedAt = datetime();
```

`MERGE` finds the node with the matching `externalId`; if it does not exist yet, it creates a new node. `SET` updates the remaining properties. When the same batch is re-run, the query matches the existing node instead of creating a duplicate.

Include only the stable key in the `MERGE` pattern. Do not put mutable properties such as name, email, or address inside the pattern, because when they change, Neo4j will fail to find the existing node and will create a new one.

### Do Not Generate a New Random ID on Every Retry

Unsafe example:

```java
Map<String, Object> row = Map.of(
        "externalId", UUID.randomUUID().toString(),
        "name", source.name());
```

If a new UUID is generated on every retry, the same source record receives different IDs and `MERGE` fails to recognize it as the existing record. Use a stable source key or generate a UUID exactly once and persist it for reuse across all attempts.

Do not use `id(node)` or `elementId(node)` as long-term migration keys. Internal IDs are managed by Neo4j and are meaningful within the database and node lifecycle; they do not replace a stable business key from the source system.

## 3. Preparing and Validating Data Before Sending a Batch

A batch should have a consistent structure. Example Java record for a source customer row:

```java
public record CustomerRow(
        String externalId,
        String name,
        String email,
        String sourceSystem) {
}
```

Before converting records to maps for binding, verify:

- `externalId` is non-null, non-empty, and properly formatted.
- IDs are not duplicated within the same batch.
- `sourceSystem` comes from a configured list of sources.
- Required fields have values.
- Optional fields have clear rules when null or empty.
- Data is normalized consistently, such as trimming source codes or normalizing casing according to business rules.

If a batch contains two rows with the same `externalId` but different `name` values, the final outcome may depend on processing order. Deduplicate or apply a winner-selection rule before sending the data. Do not rely on input order as an implicit rule for conflicting data.

## 4. Binding a List of Maps with Neo4jClient

`Neo4jClient` lets you bind a collection of maps to the named parameter `$rows`:

```java
import java.util.Collection;

import org.neo4j.driver.summary.ResultSummary;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class CustomerBatchWriter {

    private static final String UPSERT_CUSTOMERS = """
            UNWIND $rows AS row
            MERGE (c:Customer {externalId: row.externalId})
            SET c.name = row.name,
                c.email = row.email,
                c.sourceSystem = row.sourceSystem,
                c.updatedAt = datetime()
            """;

    private final Neo4jClient neo4jClient;

    public CustomerBatchWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public ResultSummary writeBatch(Collection<Map<String, Object>> rows) {
        if (rows.isEmpty()) {
            throw new IllegalArgumentException("Batch must not be empty");
        }

        return neo4jClient.query(UPSERT_CUSTOMERS)
                .bind(rows).to("rows")
                .run();
    }
}
```

Each call to `writeBatch` sends the entire batch in one query. `ResultSummary` provides counters such as nodes created and properties set. These metrics are useful for logging migration progress and detecting batches that did not produce the expected changes.

The example assumes maps contain keys `externalId`, `name`, `email`, and `sourceSystem` matching the Cypher query. Centralize DTO-to-map conversion in a dedicated mapper and validate the input schema before calling the repository.

### Note on Null Values

In Cypher, assigning `null` to a property removes that property. Therefore, `SET c.email = row.email` means that if `row.email` is null, the `email` property on the node will be removed. This is appropriate if null in the source means deleting the value; if null means "do not update this field," design a different query to preserve the existing property.

Do not mechanically use `SET c += row` if maps might contain unexpected keys or ambiguous null semantics. Whitelist allowed fields and explicitly define null handling for each field.

## 5. Splitting Data into Batches in Java

Batch size is the number of rows sent in one transaction or processing unit. Batches that are too small increase round trips; batches that are too large increase memory usage, lock hold times, and the amount of work rolled back on failure.

You can split a list into equal-sized chunks:

```java
import java.util.List;

public final class Batches {

    private Batches() {
    }

    public static <T> List<List<T>> split(List<T> items, int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        List<List<T>> batches = new java.util.ArrayList<>();
        for (int start = 0; start < items.size(); start += batchSize) {
            int end = Math.min(start + batchSize, items.size());
            batches.add(items.subList(start, end));
        }
        return batches;
    }
}
```

Example picking 500 rows per batch:

```java
for (List<CustomerRow> batch : Batches.split(rows, 500)) {
    writer.writeBatch(toParameterMaps(batch));
}
```

`500` is only a starting point for testing, not an optimal limit for every graph. Measure batch duration, heap usage, transaction duration, lock contention, and payload size on production-like data. You can start with small batches and gradually increase until throughput stabilizes.

If the data source is large, there is no need to load the entire file into a `List` before splitting. Stream or page from the source and keep only one batch in memory at a time.

## 6. Setting Transaction Boundaries per Batch

For long migrations, it is usually best to commit per batch so you can resume from the last completed batch if a later batch fails. Each batch is an independent transaction; successful batches are preserved, while a failed batch is retried or handled separately.

In Spring, you can place the single-batch write method in a separate bean annotated with `@Transactional`:

```java
import java.util.Collection;
import java.util.Map;

import org.neo4j.driver.summary.ResultSummary;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalCustomerBatchWriter {

    private final CustomerBatchWriter writer;

    public TransactionalCustomerBatchWriter(CustomerBatchWriter writer) {
        this.writer = writer;
    }

    @Transactional
    public ResultSummary writeOneBatch(Collection<Map<String, Object>> rows) {
        return writer.writeBatch(rows);
    }
}
```

The orchestrator calls `writeOneBatch` through the Spring bean for each batch:

```java
for (List<CustomerRow> batch : batches) {
    transactionalWriter.writeOneBatch(toParameterMaps(batch));
    checkpointStore.markCompleted(batch.get(batch.size() - 1).externalId());
}
```

Do not put `@Transactional` on the entire orchestrator if the goal is for each batch to commit separately; otherwise every repository call could join the orchestrator's single long transaction. Also avoid self-invocation: call the transactional method through another bean so the call goes through the Spring proxy.

If the checkpoint resides in the same Neo4j database and requires atomicity with batch data, update the checkpoint in the same transaction as the batch. If the checkpoint lives in an external system, a crash window exists after the batch commits and before the checkpoint is saved; on restart, that batch will be re-sent. `MERGE` on a stable ID and deterministic `SET` ensure re-running does not create duplicate nodes.

## 7. Using CALL { ... } IN TRANSACTIONS for Large Imports

Cypher supports `CALL { ... } IN TRANSACTIONS OF n ROWS` to process input rows in sub-transactions. This is useful when data is ingested by a single large query or `LOAD CSV`:

```cypher
UNWIND $rows AS row
CALL {
    WITH row
    MERGE (c:Customer {externalId: row.externalId})
    SET c.name = row.name,
        c.email = row.email,
        c.sourceSystem = row.sourceSystem
} IN TRANSACTIONS OF 500 ROWS;
```

Neo4j groups input rows into chunks of 500 and runs the subquery in sub-transactions. Each group commits independently; if one group fails, previously committed groups do not automatically roll back with it.

**Important:** `CALL { ... } IN TRANSACTIONS` only runs inside an implicit transaction (auto-commit). Do not run this statement inside an explicit transaction such as `Driver.executeWrite(...)` or an SDN `@Transactional` method that already opened a transaction. When calling from Neo4j Browser, use the appropriate auto-commit mode; when calling via the driver, use `session.run(...)` directly instead of an explicit transaction callback. Check the execution mode of your client before applying this pattern.

Choose one of two batching approaches:

- **Application-side batching:** the application sends each list in its own SDN transaction. This integrates easily with repositories, checkpoints, and per-batch error handling.
- **In-Cypher transaction batching:** one large input query uses `CALL { ... } IN TRANSACTIONS`. This reduces application-level orchestration, but requires implicit transactions and a clear understanding of per-chunk commit behavior.

Do not nest both approaches without a compelling reason; transaction boundaries must be clear so you do not mistakenly assume the whole migration is atomic when part of it has already committed.

## 8. Using UNWIND to Create Relationships by Stable IDs

Migrations often need to create nodes first and then connect them with relationships. For example, each row contains `customerExternalId` and `orderExternalId`. Both nodes are looked up by stable keys, then the relationship is created via `MERGE`:

```cypher
UNWIND $rows AS row
MATCH (c:Customer {externalId: row.customerExternalId})
MATCH (o:Order {externalId: row.orderExternalId})
MERGE (c)-[r:PLACED {sourceRelationId: row.relationId}]->(o)
SET r.createdAt = datetime(row.createdAt);
```

`sourceRelationId` is the link's stable ID in the data source. If there is no separate relationship ID, you can use the pair of source keys plus relationship type as the identity when the domain guarantees at most one link per pair. If the same two nodes can have multiple relationships of the same type with distinct meanings, an explicit relationship key is required.

If `MATCH` does not find either node, that row does not create a relationship. Therefore, the migration should include a check for missing endpoints and record the count of unlinked rows; do not silently treat a batch as complete if fewer relationships were created than expected.

## 9. UNWIND Does Not Guarantee Row Order

Neo4j does not guarantee that rows produced by `UNWIND` are processed in the order of the input list. If results or execution require a deterministic order, use `ORDER BY`:

```cypher
UNWIND $rows AS row
WITH row
ORDER BY row.externalId
MERGE (c:Customer {externalId: row.externalId})
SET c.name = row.name;
```

Sorting by a stable key is also helpful when multiple batches or competing transactions update the same set of nodes. However, `ORDER BY` only controls row order within that query stream; it does not replace transaction design and does not guarantee that other writers in the system follow the same ordering.

If a batch contains multiple rows with the same external ID, deduplicate or aggregate them according to business rules before running. Do not rely on `UNWIND` order to decide which row overwrites which.

## 10. Designing Resumable Migrations After Failures

A migration can halt due to a network timeout, process crash, data error, or temporary Neo4j overload. Persist progress and design each batch to be re-runnable.

Principles:

1. Every row has a stable ID preserved across all runs.
2. `MERGE` relies solely on the stable key, protected by a uniqueness constraint.
3. `SET` assigns deterministic values from the source instead of unintended increments.
4. Every batch has a clear transaction boundary.
5. Checkpoints are recorded only after a batch commits; if possible, record checkpoints in the same transaction as the data.
6. Log rows read, valid rows, skipped rows, newly created nodes/relationships, and updated rows.
7. Record IDs or failure reasons for erroneous rows so data can be fixed and re-run.

### Distinguishing Idempotent vs. Non-Idempotent Operations

Idempotent:

```cypher
MERGE (c:Customer {externalId: row.externalId})
SET c.name = row.name,
    c.email = row.email;
```

Re-running with the same row brings the node to the exact same desired state.

Non-idempotent:

```cypher
MATCH (c:Customer {externalId: row.externalId})
SET c.importCount = coalesce(c.importCount, 0) + 1;
```

Every retry increments `importCount` again; the outcome varies with execution count. If you need to count source events, use a dedicated event ID and deduplicate before incrementing counters.

## 11. Transaction Retries and Per-Batch Error Handling

For transient errors such as temporary connection drops or deadlocks, a batch can be retried. When using Neo4j Java Driver managed transactions, the `executeWrite` callback may be invoked multiple times by the Driver. Therefore, the callback must contain only database operations and be safe to re-run:

```java
try (var session = driver.session()) {
    ResultSummary summary = session.executeWrite(tx ->
            tx.run(UPSERT_CUSTOMERS, Map.of("rows", rows))
                    .consume());

    log.info("Created nodes: {}", summary.counters().nodesCreated());
}
```

Do not send emails, publish messages, or update external systems inside a retryable transaction callback. If side effects are required, write an outbox record in the same transaction and process it after commit.

Error classification:

- **Transient:** deadlocks, temporary connectivity or recoverable leader/server errors; retry with bounded attempts and backoff.
- **Permanent:** missing IDs, malformed data, constraint violations from duplicate data; record the failing rows and fix the source before retrying.
- **Unknown outcome:** client timeout after the server may have already committed; re-running the batch is safe thanks to stable IDs and idempotent upserts.

Do not retry indefinitely. Record attempt counts, timestamps, batch IDs, and failure causes. Once the threshold is exceeded, move the batch to a state requiring intervention to avoid blocking the entire migration.

## 12. Benchmarking Performance and Choosing Batch Size

No single batch size is optimal for every graph. Measure on production-like data and infrastructure. Influencing factors include:

- Size of each map and total payload sent over Bolt.
- Number of properties updated and relationships created per row.
- Indexes/constraints used to locate nodes during `MERGE`.
- Degree to which multiple batches update the same nodes or graph regions.
- Transaction duration, lock contention, and application-side heap usage.
- Retry cost when a batch fails.

Empirical workflow:

1. Start with a small batch, such as 100 or 250 rows.
2. Measure throughput, latency, and memory.
3. Gradually increase batch size while transactions remain stable.
4. Monitor lock contention and rollback time when intentionally injecting errors in a test environment.
5. Pick a size balancing throughput, retryability, and recovery time.

Before tuning batch size, make sure `MERGE` can locate nodes using an appropriate index or uniqueness constraint. Otherwise, every batch may scan many nodes and throughput will degrade as the graph grows.

## 13. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `CREATE` when a migration can re-run | Creates duplicate nodes after retries | Use `MERGE` on stable IDs with a uniqueness constraint |
| Generating a new UUID on every run | Same source record becomes multiple nodes | Keep external IDs or persist the UUID from the first run |
| Putting mutable properties in the `MERGE` pattern | Property changes cause new nodes to be created | Put only identity keys in `MERGE`, update fields via `SET` |
| Omitting uniqueness constraints | Concurrent transactions can create duplicate data | Create constraints before migrating and clean existing duplicates |
| Sending all data in a single batch | Huge payloads, long transactions, hard to retry | Split into batches, commit incrementally |
| Batches too small | Many round trips and transaction overhead | Measure and increase batch size appropriately |
| Assuming `UNWIND` preserves list order | Non-deterministic results or write ordering | Use `ORDER BY` when order matters |
| Undefined null semantics | Old properties may be unexpectedly deleted | Normalize data and define explicit null rules |
| Recording checkpoint before commit | Risk of skipping batches that never saved | Record checkpoints after commit or in the same transaction |
| Using `CALL { ... } IN TRANSACTIONS` inside `@Transactional` | Fails because transactional subqueries require implicit transactions | Run in auto-commit or batch in the application |
| Retrying permanent data errors | Wastes resources without any chance of success | Separate transient and permanent errors |
| Performing external side effects inside a retry callback | Emails/messages may be sent multiple times | Use a transactional outbox and idempotent consumers |

## 14. Hands-On Exercise

Suppose a source file has the following customer rows:

```json
[
  {"externalId":"LEG-001","name":"Lan","email":"lan@example.test","sourceSystem":"CRM"},
  {"externalId":"LEG-002","name":"Minh","email":"minh@example.test","sourceSystem":"CRM"},
  {"externalId":"LEG-003","name":"Hoa","email":null,"sourceSystem":"CRM"}
]
```

Complete the following tasks:

1. Create a uniqueness constraint on `Customer.externalId`.
2. Write an `UNWIND $rows` query to `MERGE` Customers by external ID and update name and email.
3. Bind a collection of maps using `Neo4jClient`.
4. Split 1,000 rows into batches of 100 or 250 rows and write each batch.
5. Re-run the same batch twice; confirm the node count does not increase after the second run.
6. Test a row missing an external ID and verify validation rejects it before writing.
7. Test a null email and determine whether the property should be deleted or retained according to migration policy.
8. Create relationships from Customer to Order using stable IDs of both endpoints and a relation ID.
9. Simulate a crash after batch commit but before checkpointing; re-run and verify no duplicate data is created.
10. Compare Java-side batching against `CALL { ... } IN TRANSACTIONS` executed in an implicit transaction.

After the exercise, explain the role of `UNWIND`, `MERGE`, stable IDs, uniqueness constraints, transaction boundaries, checkpoints, and why a batch must be safe to re-run.

## Conclusion

`UNWIND` turns a parameter list into rows so Neo4j can process multiple records in a single query. Use `MERGE` on stable IDs with uniqueness constraints to avoid creating duplicate nodes on retries; update properties with deterministic `SET` so operations remain re-runnable. Split data into batches with clear transaction boundaries and checkpoints, control null handling, deduplicate inputs, and do not rely on default `UNWIND` ordering. For large imports, choose application-side batching or `CALL { ... } IN TRANSACTIONS` with the proper execution mode. Measure batch sizes on realistic data and design retries only for recoverable errors.

## References

- [Neo4j Cypher Manual – UNWIND](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/)
- [Neo4j Cypher Manual – MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual – CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [Neo4j Java Driver Manual – Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Spring Data Neo4j – Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
