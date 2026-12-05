# Bounding Transaction Size and Elements per Batch

When writing many nodes and relationships with Spring Data Neo4j (SDN), an overly large transaction can hold many locks, consume substantial transaction memory, and take a long time to commit or roll back. Conversely, splitting data into too many tiny batches increases round trips, transaction open/commit overhead, and coordination cost. Both batch size and transaction scope must be chosen based on actual graph work.

These two concepts are related but not identical. **Batch size** is the number of input rows processed in one batch. **Transaction size** is the total database work committed or rolled back together, including affected nodes/relationships, property updates, lock hold duration, and transaction memory. A 500-row batch can generate hundreds of thousands of relationships if each row has high fan-out; thus row count alone does not capture transaction size.

## 1. Distinguishing Batch Size and Transaction Size

For instance, when importing customer data, each row might create a `Customer` node and link to multiple `Tag` nodes. If a batch has 500 rows and each customer links to an average of 4 tags, the transaction may modify roughly 2,500 nodes/relationships plus many properties. If each customer has 1,000 links, that same batch size of 500 generates vastly more work.

| Concept | What It Measures | Primary Impact |
|---|---|---|
| Batch size | Number of input rows in one batch | Payload sent to Neo4j, loop iterations, round-trip overhead |
| Transaction size | Total nodes, relationships, properties, and work inside one transaction | Transaction memory, lock duration, commit/rollback time |
| Transaction duration | Time from transaction start to commit/rollback | Lock hold time, contention likelihood, and timeouts |
| Concurrency | Number of batches/transactions running simultaneously | Throughput, aggregate memory usage, lock contention, and deadlocks |

If each batch invokes a separate `@Transactional` method, one batch can map to one transaction. If the batch loop sits inside an outer `@Transactional` method, repository calls typically join the active transaction; many logical batches can then collapse into one long transaction. Design transaction boundaries explicitly rather than relying on a variable named `batch`.

## 2. Why Do Overly Large Transactions Cause Problems?

Large transactions carry several costs:

- **Transaction memory:** Neo4j must track change state, locks, and metadata needed to commit or roll back.
- **Lock duration:** locks are held until the transaction finishes. Longer transactions make other transactions wait longer.
- **Rollback cost:** if an error happens near the end, all uncommitted changes in the transaction must roll back.
- **Recovery and retries:** retrying a large transaction costs more time and resources than retrying a small batch.
- **Operational visibility:** in one huge transaction, it is harder to tell which batch/record caused slowness or failure without metadata and checkpoints.

Overly small transactions also carry costs: many round trips, frequent commits, and per-batch handling overhead. The goal is finding a size large enough for good throughput yet small enough to keep memory, locks, and duration within operational limits.

## 3. Sizing Batches Based on Graph Work

No single number fits every application. You can start testing with 100–500 rows for simple node writes, then measure and scale up. For rows with many relationships, large payloads, or extra operations, start smaller. These numbers are merely starting points for benchmarking, not Neo4j defaults.

When choosing batch size, consider:

1. **Nodes created/updated per row:** one row may affect one node or many.
2. **Relationship fan-out:** one row can create many edges and touch nodes at both ends.
3. **Payload:** number and size of strings, lists, maps, or properties transmitted.
4. **Indexes/constraints:** `MERGE` locates nodes much faster when backed by matching indexes/uniqueness constraints.
5. **Overlap rate:** multiple rows updating the same node increase lock contention.
6. **Query duration:** batches must complete within acceptable bounds, including retries.
7. **Recoverability:** failed batches must be safely re-runnable without creating duplicate nodes or relationships.

An initial estimation technique is calculating average graph operations per row and capping total expected operations per batch. For example, if each row creates 1 node and averages 5 relationships, a 200-row batch touches about 1,200 graph elements before counting properties and indexes. This is just an estimate to guide initial testing; real cost depends on query plans and data.

## 4. Sending One Batch with UNWIND and Neo4jClient

`UNWIND` turns a list of maps into Cypher rows. This cuts round trips compared to sending a separate query per record:

```cypher
UNWIND $rows AS row
MERGE (c:Customer {externalId: row.externalId})
SET c.name = row.name,
    c.email = row.email,
    c.updatedAt = datetime();
```

In Java, bind the entire collection to one parameter:

```java
import java.util.Collection;
import java.util.Map;

import org.neo4j.driver.summary.ResultSummary;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class CustomerBatchRepository {

    private static final String UPSERT = """
            UNWIND $rows AS row
            MERGE (c:Customer {externalId: row.externalId})
            SET c.name = row.name,
                c.email = row.email,
                c.updatedAt = datetime()
            """;

    private final Neo4jClient client;

    public CustomerBatchRepository(Neo4jClient client) {
        this.client = client;
    }

    public ResultSummary write(Collection<Map<String, Object>> rows) {
        if (rows.isEmpty()) {
            throw new IllegalArgumentException("rows must not be empty");
        }

        return client.query(UPSERT)
                .bind(rows).to("rows")
                .run();
    }
}
```

Each `write` call sends one list of rows in a single query. However, `UNWIND` itself does not split the query into multiple transactions. If `$rows` holds 100,000 elements, the statement above still processes the entire list inside that call's transaction unless a separate transaction-batching mechanism like `CALL { ... } IN TRANSACTIONS` is used.

Bind only fields permitted to be written. Validate IDs, required values, and null semantics before sending. `MERGE` should rely on a stable key protected by a uniqueness constraint; mutable attributes should be updated via `SET`.

## 5. Splitting Data into Batches at the Application Layer

If the application needs per-batch checkpointing, validation, or retries, split the input source before calling the repository:

Example input record:

```java
public record CustomerRow(
        String externalId,
        String name,
        String email) {
}
```

```java
import java.util.ArrayList;
import java.util.List;

public final class BatchSupport {

    private BatchSupport() {
    }

    public static <T> List<List<T>> split(List<T> source, int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        List<List<T>> result = new ArrayList<>();
        for (int start = 0; start < source.size(); start += batchSize) {
            int end = Math.min(start + batchSize, source.size());
            result.add(source.subList(start, end));
        }
        return result;
    }
}
```

Example splitting 10,000 rows into batches of 250:

```java
for (List<CustomerRow> batch : BatchSupport.split(rows, 250)) {
    batchWriter.writeOneBatch(toMaps(batch));
}
```

In this example, `toMaps` is a mapper converting `CustomerRow` into maps whose keys match `$row` in Cypher; `log` in the example below is the service logger. The mapper should validate inputs and include only allowed writable properties in the map.

The snippet above illustrates splitting an in-memory list. For data sources larger than heap, do not load everything into a `List`; stream or paginate inputs and keep only the current batch in memory.

`subList()` returns a view backed by the source list. If a batch is processed asynchronously or retained for retry after the source list changes, create an immutable snapshot via `List.copyOf(source.subList(start, end))` or map to immutable DTOs before dispatching.

## 6. One Transaction per Batch in Spring Data Neo4j

To commit each successful batch independently, place `@Transactional` on the single-batch method in a separate bean:

```java
import java.util.Collection;
import java.util.Map;

import org.neo4j.driver.summary.ResultSummary;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalCustomerBatchWriter {

    private final CustomerBatchRepository repository;

    public TransactionalCustomerBatchWriter(CustomerBatchRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ResultSummary writeOneBatch(Collection<Map<String, Object>> rows) {
        return repository.write(rows);
    }
}
```

The orchestrator calls this bean once per batch:

```java
public void importCustomers(List<CustomerRow> rows, int batchSize) {
    for (List<CustomerRow> batch : BatchSupport.split(rows, batchSize)) {
        ResultSummary summary = batchWriter.writeOneBatch(toMaps(batch));
        log.info("Batch completed: nodesCreated={}, propertiesSet={}",
                summary.counters().nodesCreated(),
                summary.counters().propertiesSet());
    }
}
```

`importCustomers` does not open a transaction spanning the loop. Every call to `writeOneBatch` passes through the Spring proxy and gets its own transaction. If the 8th batch fails, previously committed batches remain intact; only the failing batch rolls back. Migrations need stable IDs and idempotent upserts so execution can resume from a checkpoint or replay the failed batch.

Do not place `@Transactional` on `importCustomers` when per-batch commits are desired. With an outer transaction active, the default `REQUIRED` propagation causes the child method to join that transaction instead of opening a fresh one. Also avoid calling `this.writeOneBatch(...)` inside the same class expecting proxy transactions; self-invocation bypasses the proxy.

## 7. Repository saveAll Is Not a Batch-Size Policy

`saveAll(entities)` is convenient when saving multiple entities through a repository, but calling it does not substitute for transaction-boundary and batch-size decisions. Do not assume `saveAll` always generates one `UNWIND` Cypher statement, splits collections into small transactions, or commits groups automatically.

Inspect your SDN version and how repositories are invoked in your application. If you need strict control over rows per transaction, split collections at the service layer and invoke a separate transactional method per batch. If you need a single Cypher statement processing a list, use `Neo4jClient` with `UNWIND` and benchmark real performance.

Do not pass a massive collection just because the API accepts `Iterable`. Collection size, mapped relationships, and active transactions all govern actual workload.

## 8. Using CALL { ... } IN TRANSACTIONS for Cypher-Side Batching

Cypher supports transaction batching directly inside a query:

```cypher
UNWIND $rows AS row
CALL {
    WITH row
    MERGE (c:Customer {externalId: row.externalId})
    SET c.name = row.name,
        c.email = row.email,
        c.updatedAt = datetime()
} IN TRANSACTIONS OF 500 ROWS;
```

Input rows are grouped into chunks of 500; each chunk executes in an inner transaction and commits independently. When `OF n ROWS` is omitted, current Cypher defaults to 1,000 rows. Choose a smaller or larger value based on benchmarks and per-row work.

Crucially, batching applies to input rows fed into the subquery. Place `UNWIND`, `LOAD CSV`, or `MATCH` generating the rows outside `CALL`; placing the entire data source inside the subquery prevents batching from splitting work as intended.

**`CALL { ... } IN TRANSACTIONS` only runs in implicit transactions.** Do not wrap this query inside an explicit transaction such as an active `@Transactional` method or Driver `executeWrite(...)`. When invoking via the Driver, use auto-commit `session.run(...)` appropriately; in Neo4j Browser, enable auto-commit mode per Browser instructions.

With SDN, when you want Spring-managed transaction boundaries, splitting batches in the application and calling a `@Transactional` method per batch is usually clearer. Use `CALL ... IN TRANSACTIONS` when you want Cypher to manage inner transactions itself and can satisfy the implicit-transaction requirement.

## 9. Transaction Batching Is Not Concurrent Batching

By default, `CALL { ... } IN TRANSACTIONS` executes batches sequentially. You can use `IN CONCURRENT TRANSACTIONS` to run multiple batches in parallel, though concurrency raises total active transactions, memory usage, I/O pressure, and lock contention/deadlock risk.

Only increase concurrency when:

- Rows are independent or partitioned so they rarely update the same nodes/relationships.
- The query has been measured and sequential execution is proven to be the bottleneck.
- Batch size is already stable in sequential mode.
- Retries exist for transient errors and you can identify exactly which batches committed.
- Total transaction memory and connection pools have ample headroom.

If multiple concurrent batches `MERGE` or update a hot node, adding concurrency can lower throughput because transactions stall waiting on locks. For interdependent data, parallel commit order is also not guaranteed like sequential execution. Start sequentially, then step up concurrency gradually in a test environment.

## 10. Managing Memory and Transaction Limits

Neo4j provides settings that cap transaction memory:

| Setting | Scope |
|---|---|
| `db.memory.transaction.max` | Memory limit for a single transaction in a database |
| `db.memory.transaction.total.max` | Aggregate transaction memory limit across all transactions in a database |
| `dbms.memory.transaction.total.max` | DBMS-wide aggregate transaction memory limit across server transactions |

Hitting one of these limits can terminate the transaction. This is a resource-protection safeguard, not a prompt to raise limits blindly. First reduce transaction size, bound fan-out, avoid retaining huge collections, and regulate concurrency. Adjust settings only after measuring memory and evaluating server heap/resource budgets. Check `SHOW SETTINGS` and documentation for your exact Neo4j version to confirm supported settings and effective values.

You can monitor active transactions with `SHOW TRANSACTIONS` and memory pools with `dbms.listPools()`:

```cypher
SHOW TRANSACTIONS;
```

```cypher
CALL dbms.listPools();
```

Combine these views with query logs, transaction durations, retry counts, and `ResultSummary` to spot abnormally heavy batches. Do not apply one memory limit blindly across all environments without measuring concurrent load and heap configuration.

## 11. Retries, Checkpoints, and Idempotency

When each batch runs in its own transaction, a migration can stop partway through. To resume safely:

1. Every record carries a stable ID from the source system.
2. `MERGE` relies on that stable ID backed by a uniqueness constraint.
3. `SET` assigns exact target values rather than unintentionally incrementing counters.
4. Record a checkpoint after a batch commits; if stored in the same database, it can be written inside the same transaction.
5. If checkpoints live outside Neo4j, accept that a crash after commit but before checkpointing can re-run a batch; queries must be idempotent.
6. Apply bounded retries with backoff for transient errors; never retry invalid data or constraint violations indefinitely.

Example of a re-runnable upsert query:

```cypher
UNWIND $rows AS row
MERGE (p:Product {sku: row.sku})
SET p.name = row.name,
    p.priceMinor = row.priceMinor,
    p.sourceVersion = row.sourceVersion;
```

Avoid `SET p.importCount = coalesce(p.importCount, 0) + 1` if the same batch can be replayed, as every retry increments the count again. If distinct events must be recorded, deduplicate by event ID before applying side effects.

Driver-managed transactions can retry callbacks on transient failures. Since a callback can execute multiple times, place only idempotent database operations inside it; do not send emails, call external APIs, or publish messages directly inside the callback. With Spring `@Transactional`, place retry logic outside the transaction boundary so each attempt opens a new transaction.

## 12. Measuring and Tuning Batch Size

Do not select batch size based solely on rows per second. Monitor multiple metrics together:

| Metric | What to Watch |
|---|---|
| Throughput | Rows, nodes, and relationships committed per second |
| Batch latency | Time from batch start to commit |
| Transaction duration | How long each transaction actually stays open |
| Transaction memory | Per-transaction and database-wide memory levels |
| Lock wait/contention | Lock wait times, deadlocks, and retry counts |
| Application heap | Memory holding input sources, DTOs, and parameter maps |
| Failure rate | Rolled-back batches, timeouts, constraint failures, and re-runs |

Benchmarking workflow:

1. Compare using the exact same dataset and query plan.
2. Run sequentially with a small batch first, such as 100 or 250 rows.
3. Step up batch size gradually, e.g., 250 → 500 → 1,000.
4. Record throughput, p95 batch latency, transaction memory, and errors.
5. Test high-fan-out data as well, not only average cases.
6. Test concurrent load resembling production.
7. Pick a balanced point leaving headroom for peak traffic and retries.

The optimal batch size is the point where increasing size further stops improving throughput noticeably while latency, memory, or failure rate starts climbing. Make batch size configurable per environment without code changes to business logic.

## 13. Example Comparing Two Transaction Organization Approaches

```mermaid
flowchart TD
    A[10,000 source rows] --> B{Transaction strategy}
    B --> C[One transaction for all]
    B --> D[40 batches x 250 rows]
    C --> E[Long lock holds and huge rollback scope]
    D --> F[Independent commits and small retry scope]
    F --> G[Checkpoint after each committed batch]
```

Suppose there are 10,000 rows:

| Approach | Transactions | When a Batch/Operation Fails |
|---|---|---|
| One huge transaction | 1 transaction for 10,000 rows | All 10,000 uncommitted rows roll back |
| Splitting 250 rows/batch | 40 transactions, 250 rows each | Committed batches remain; only the failed batch rolls back |
| `CALL ... IN TRANSACTIONS OF 250 ROWS` | Cypher creates inner transactions of 250 rows | Committed inner transactions are not rolled back with a failed one |

Splitting shrinks rollback scope and eases resumption, though it does not provide whole-migration atomicity. If business rules require all data to appear simultaneously, use another migration strategy such as loading into a separate staging area and flipping state in one controlled step; whole-migration atomicity cannot be achieved by committing per batch.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating batch size as transaction size | High-fan-out batches still create heavy transactions | Estimate affected nodes/relationships/properties |
| Sending a massive list via `UNWIND` | Remains one huge transaction without subtransactions | Chunk in the app or use `CALL ... IN TRANSACTIONS` |
| Placing `@Transactional` around the whole import | Logical batches join one long transaction | Place transactions on a single-batch writer method |
| Raising batch size just to boost throughput | Memory, lock duration, and rollback cost climb | Benchmark across multiple metrics and high-fan-out data |
| Shrinking batch size too far | Increases round trips and commit overhead | Increase gradually until throughput stabilizes |
| Using `saveAll` assuming automatic chunking | Transaction or write behavior may miss expectations | Split batches explicitly when control is needed |
| Running concurrent batches on the same hot nodes | Lock contention and deadlocks surge | Partition data or run sequentially |
| Using `CALL ... IN TRANSACTIONS` inside an explicit transaction | Invalid query in that execution mode | Run via implicit/auto-commit transactions |
| Retrying non-idempotent batches | Creates duplicate data or repeated increments | Use stable IDs, `MERGE`, uniqueness constraints, and exact `SET` |
| Writing checkpoints before commit | Risk skipping uncommitted batches | Write checkpoints post-commit or in the same transaction |
| Raising transaction memory limits to cure heavy queries | Can push the server toward out-of-memory errors | Tune queries, batch sizes, and concurrency first |

## 15. Hands-On Exercises

Suppose you need to import 20,000 `Customer` nodes, each having 0 to 50 `HAS_TAG` relationships:

1. Create uniqueness constraints for `Customer.externalId` and `Tag.tagId`.
2. Write an `UNWIND $rows` query using `MERGE` to upsert Customers.
3. Extend the query to create `HAS_TAG` relationships from a list of tag IDs.
4. Run batch sizes of 100, 250, 500, and 1,000 sequentially in a test environment.
5. Record throughput, p95 batch latency, created node/relationship counts, and transaction duration.
6. Test an additional high-fan-out dataset to see whether row-based batch size remains suitable.
7. Put `@Transactional` on the single-batch writer method and confirm each call commits independently.
8. Try placing a transaction outside the loop to observe how multiple logical batches collapse into one transaction.
9. Compare against `CALL { ... } IN TRANSACTIONS OF 500 ROWS` executed in an implicit transaction.
10. Simulate a failure on batch 5, resume from the checkpoint, and verify no duplicate Customers or relationships were created.
11. Experiment with increasing concurrency on disjoint data and then on overlapping nodes; compare lock contention.

After completing these exercises, you should be able to explain why row counts do not fully reflect transaction size, how to define transaction boundaries in SDN, and how to pick batch sizes using throughput, memory, lock behavior, and retry requirements.

## Conclusion

Batch size is the number of rows dispatched in one batch; transaction size is the total graph work committed or rolled back together. Use `UNWIND` to reduce round trips, while remembering that a large list still runs inside one large transaction by default. When partial commits are needed, split data in the application and call a `@Transactional` method per batch, or use `CALL { ... } IN TRANSACTIONS` in an implicit transaction. Measure actual node/relationship counts, transaction duration, memory, lock contention, and retries to pick an appropriate size. Stable IDs, uniqueness constraints, idempotent upserts, and checkpoints keep every batch safely re-runnable after failures.

## References

- [Neo4j Cypher Manual – CALL subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [Neo4j Operations Manual – Memory configuration](https://neo4j.com/docs/operations-manual/current/performance/memory-configuration/)
- [Neo4j Operations Manual – Configuration settings](https://neo4j.com/docs/operations-manual/current/configuration/configuration-settings/)
- [Neo4j Data Ingestion Guide – Transactional and concurrent Cypher ingestion](https://neo4j.com/docs/data-ingestion-guide/best-practices/transactional-and-concurrent-cypher-ingestion/)
- [Neo4j Java Driver Manual – Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
