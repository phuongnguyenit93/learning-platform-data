# Comparing `saveAll` with Batch Write Queries Using `UNWIND`

When writing hundreds or thousands of nodes into Neo4j, two common approaches in Spring Data Neo4j (SDN) are using a repository's `saveAll(...)` to persist domain entities, or passing a list parameter into a Cypher query using `UNWIND`. Both approaches can write many records, yet they differ in abstraction level, graph mapping capabilities, entity lifecycle hooks, query control, and transaction boundaries.

`saveAll` fits well when inputs are already domain entities and you want SDN to manage node/relationship mapping, versioning, auditing, and callbacks. `UNWIND` fits when you want direct control over the write statement, only update a specific subset of fields, or send many rows in a single Cypher call. By itself, `UNWIND` does not split a query into multiple transactions; if transaction batching is needed, you must chunk at the application layer or use `CALL { ... } IN TRANSACTIONS` with the appropriate transaction mode.

## 1. `saveAll` and `UNWIND` Solve Two Different Problems

| Criterion | `repository.saveAll(...)` | `UNWIND $rows` |
| --- | --- | --- |
| Input | Iterable of domain entities | List/map parameter prepared by the application |
| Goal | Persist entities and related graphs via SDN mapping | Execute custom Cypher across multiple input rows |
| Node/relationship mapping | SDN driven by entity metadata | Developer explicitly writes `CREATE`, `MERGE`, `MATCH`, relationships |
| SDN lifecycle | Goes through entity persistence path, including configured callbacks and auditing | Does not automatically run SDN entity callbacks/auditing for nodes written directly by query |
| `@Version` handling | Handled by SDN persistence mapping | Must manually write version predicates/updates for optimistic locking |
| Result | List of saved entities | Records or `ResultSummary` returned by the query |
| Cypher control | SDN generates queries from graph mapping | Direct control over Cypher statement and updated fields |
| Best suited for | Domain CRUD, graphs with rich relationships and lifecycle hooks | Flat data imports, key-based upserts, rule-driven bulk updates |

Do not choose `UNWIND` simply because `saveAll` has "all" in its name. The `saveAll` API promises to save multiple entities, including related graphs, and return the persisted entities. It does not promise that every SDN version emits a single `UNWIND` Cypher statement, nor does it guarantee a fixed query count. The exact persistence strategy depends on mapping and framework version. When performance requirements depend on round-trip count or query shape, measure on your exact SDN version and application data model.

## 2. Example Entity Model

Suppose an application manages products with business key `sku`:

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    @Version
    private Long version;

    private String name;

    private BigDecimal price;

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public String getSku() { return sku; }
    public Long getVersion() { return version; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
}
```

Repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository extends Neo4jRepository<Product, String> {
}
```

Because `sku` is an application-assigned business ID, the `Long` `@Version` field helps SDN distinguish new entities (`version == null`) from already-persisted ones. The business key needs a uniqueness constraint in Neo4j:

```cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE
```

The constraint lets Neo4j enforce uniqueness and accelerates key lookups. `MERGE` does not replace a uniqueness constraint under concurrent writes.

## 3. Using `saveAll` When Input Consists of Domain Entities

When you already have a list of `Product` instances, the most natural approach is passing them directly to the repository:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductImportService {

    private final ProductRepository productRepository;

    public ProductImportService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Transactional
    public List<Product> importProducts(List<Product> products) {
        return productRepository.saveAll(products);
    }
}
```

`SimpleNeo4jRepository.saveAll(...)` is annotated with `@Transactional`. When invoked through the Spring repository proxy, operations within a `saveAll` call participate in a single transaction per default propagation; if an outer transaction already exists, the method joins it. If an error rolls back the transaction, changes within that transaction are not committed per entity individually.

`saveAll` is valuable when SDN must be aware of the full entity structure:

- Determining new vs. existing nodes from ID/version.
- Mapping entity properties onto nodes.
- Traversing associations declared in the domain model and saving related relationships.
- Applying `@Version` for optimistic locking.
- Running auditing and entity callbacks configured in the persistence lifecycle.
- Returning the list of saved entities, including persistence-managed values.

This keeps business code concise. In return, the application delegates query generation and graph processing to SDN; you cannot assume one `saveAll` call translates into a single simple `UNWIND` over one label.

## 4. Is `saveAll` Always a Single Bulk Query?

Do not infer query counts from the method name. The public contract of `Neo4jOperations.saveAll(Iterable)` specifies saving multiple entity instances, including related entities. That contract does not promise the framework always collapses all entities into a single `UNWIND` query.

Actual execution depends on graph mapping, for instance:

- Entities with only scalar properties can produce a different workload than entities with many relationships.
- New entities and existing entities follow different persistence rules.
- Associations may trigger operations on related nodes/relationships.
- Callbacks, auditing, versioning, and custom mappings can alter the bound data.

Therefore, treat `saveAll` as an API for saving multiple domain entities within one transaction boundary, not as a guarantee of a fixed Cypher shape or round-trip count. If you need to know how many statements your SDN version emits, enable query logging/driver metrics in a test environment or inspect Neo4j's query log.

## 5. Using `UNWIND` to Write Many Rows in One Cypher Query

`UNWIND` expands a list parameter into rows so subsequent clauses process each element. Instead of sending one query per product, the application sends a single query with a `$rows` parameter:

```cypher
UNWIND $rows AS row
MERGE (p:Product {sku: row.sku})
SET p.name = row.name,
    p.price = row.price
RETURN count(*) AS processedRows
```

The application prepares the parameter list:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public record ProductInput(String sku, String name, BigDecimal price) {
}

List<Map<String, Object>> rows = new ArrayList<>();

for (ProductInput input : inputs) {
    Map<String, Object> row = new HashMap<>();
    row.put("sku", input.sku());
    row.put("name", input.name());
    row.put("price", input.price().doubleValue());
    rows.add(row);
}
```

Then bind the list to `Neo4jClient`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class ProductBulkWriter {

    private final Neo4jClient neo4jClient;

    public ProductBulkWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public long upsertProducts(List<Map<String, Object>> rows) {
        if (rows.isEmpty()) {
            return 0;
        }

        Map<String, Object> result = neo4jClient.query("""
                UNWIND $rows AS row
                MERGE (p:Product {sku: row.sku})
                SET p.name = row.name,
                    p.price = row.price
                RETURN count(*) AS processedRows
                """)
            .bind(rows).to("rows")
            .fetch()
            .one()
            .orElseThrow(() -> new IllegalStateException("Bulk write returned no summary"));

        return ((Number) result.get("processedRows")).longValue();
    }
}
```

`UNWIND` reduces round trips between application and database: one parameter list is sent in a single query call instead of one call per row. Values are passed as query parameters rather than concatenated into Cypher strings; this is both safer and allows query plan reuse. Converting `BigDecimal` to `double` in the example is only suitable when floating-point precision is acceptable; for monetary values requiring exact precision, pass integers in the smallest currency unit or store a decimal representation per an agreed convention.

### `UNWIND` Does Not Guarantee Row Order

Neo4j does not guarantee the order of rows produced by `UNWIND`. If processing order matters, apply an explicit `ORDER BY`. In particular, avoid sending multiple rows with the same `sku` and differing values while expecting the last row in the list to always win. Deduplicate in the application or establish a clear selection rule before sending.

## 6. Writing Nodes and Relationships with `UNWIND`

`UNWIND` is not limited to nodes. You can pass a list of edges and create relationships by business key:

```cypher
UNWIND $rows AS row
MATCH (c:Customer {customerId: row.customerId})
MATCH (p:Product {sku: row.sku})
MERGE (c)-[r:PURCHASED {purchaseId: row.purchaseId}]->(p)
SET r.quantity = row.quantity,
    r.orderNumber = row.orderNumber
RETURN count(*) AS processedRows
```

Each row describes a relationship to create/update. The query uses `MATCH` to locate both endpoint nodes, then `MERGE`s the relationship by business key. Ensure appropriate uniqueness constraints/indexes exist on `Customer.customerId`, `Product.sku`, and the relationship key if business rules require uniqueness.

Note: if either endpoint node does not exist, `MATCH` drops that row from the pipeline; the query can still succeed, yet `processedRows` will be smaller than the input size. Compare processed row counts against input counts or return unmatched rows so the application detects missing reference data.

If both nodes and relationships must be created together, you can write an `UNWIND` query that `MERGE`s nodes first and then `MERGE`s relationships. However, the query gets harder to read and debug when multiple relationship types are involved; separating steps with clear boundaries is usually easier to operate.

## 7. `UNWIND` Is Query Batching, Not Transaction Batching

This is a very common point of confusion:

```cypher
UNWIND $rows AS row
CREATE (:Product {sku: row.sku, name: row.name})
```

The entire `$rows` list is processed by one query. If that query runs inside a transaction, all changes belong to that same transaction. `UNWIND` does not automatically split 10,000 rows into 10 smaller transactions.

For moderate batches, a single `UNWIND` query is usually efficient because it takes only one query call and one transaction. For very large batches, a single transaction can hold substantial transaction state, locks, and uncommitted data in memory. In that case, break it into smaller units.

There are two main ways:

1. Chunk the input in the application, sending each chunk via an `UNWIND` call in its own transaction.
2. Use `CALL { ... } IN TRANSACTIONS OF n ROWS` so Neo4j splits input rows into inner transactions.

The two approaches have different commit boundaries and cannot be swapped mechanically.

## 8. Chunking at the Application Layer

Application-layer chunking integrates easily with `Neo4jClient`, Spring transactions, and retry workflows. Example splitting a list into groups of 500 rows:

```java
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;

@Service
public class ChunkedProductImportService {

    private static final int CHUNK_SIZE = 500;

    private final ProductChunkWriter chunkWriter;

    public ChunkedProductImportService(ProductChunkWriter chunkWriter) {
        this.chunkWriter = chunkWriter;
    }

    public long importProducts(List<Map<String, Object>> rows) {
        long total = 0;

        for (int start = 0; start < rows.size(); start += CHUNK_SIZE) {
            int end = Math.min(start + CHUNK_SIZE, rows.size());
            total += chunkWriter.writeChunk(rows.subList(start, end));
        }

        return total;
    }

}
```

`ProductChunkWriter` is a separate bean; its `@Transactional` method is invoked through the Spring proxy so each call starts its own transaction:

```java
import java.util.List;
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductChunkWriter {

    private final ProductBulkWriter bulkWriter;

    public ProductChunkWriter(ProductBulkWriter bulkWriter) {
        this.bulkWriter = bulkWriter;
    }

    @Transactional
    public long writeChunk(List<Map<String, Object>> chunk) {
        return bulkWriter.upsertProducts(chunk);
    }
}
```

`ProductBulkWriter` uses the `Neo4jClient` configured by SDN with the same `Driver` used by `Neo4jTransactionManager`. Thus the `UNWIND` query participates in the transaction opened by `ProductChunkWriter`; if the client used a standalone Driver, the query could run outside that transaction.

Do not annotate `importProducts` with `@Transactional` if the goal is committing each chunk independently: with `REQUIRED` propagation, `writeChunk` calls would join the outer transaction. If you want one transaction for the entire import, place `@Transactional` on the import service and remove per-chunk transactions. If you need programmatic control, use `TransactionTemplate` with the Neo4j transaction manager.

Each chunk commits independently. If the fourth chunk fails, the first three committed chunks remain persisted; the application should store progress to resume from the right position.

A size of 500 is merely a starting point. Measure with sizes of 100, 500, 1,000, or higher depending on payload size, work per row, indexes, network, and heap. Chunks that are too small increase round trips; chunks that are too large increase transaction state and lock hold times.

## 9. Using `CALL { ... } IN TRANSACTIONS` for Large Imports

Cypher supports inner transaction batching:

```cypher
UNWIND $rows AS row
CALL (row) {
    MERGE (p:Product {sku: row.sku})
    SET p.name = row.name,
        p.price = row.price
} IN TRANSACTIONS OF 500 ROWS
```

Neo4j groups 500 input rows per inner transaction and commits before moving to the next batch. The final batch may contain fewer than 500 rows.

The variable scoping syntax `CALL (row) { ... }` is supported starting in Neo4j 5.23. On older servers, import variables via `WITH` inside the subquery according to your Cypher version.

Important transaction points:

- `CALL { ... } IN TRANSACTIONS` requires the query to run in an implicit/auto-commit transaction.
- Do not run this query inside a Spring `@Transactional` method with an active explicit transaction; Neo4j will reject that transaction setup.
- Already-committed inner transactions will not be rolled back if a later batch fails.
- If all-or-nothing atomicity is required across the entire dataset, use a regular single transaction and accept the memory/lock cost, or design an appropriate staging/validation/compensation workflow.
- You can use `ON ERROR CONTINUE`, `BREAK`, `FAIL`, or `RETRY` depending on error-handling policy; record failed rows/batches so they can be fixed and re-run.

This is a strong option for large imports, provided you verify the execution API supports implicit transactions and is not wrapped in an active Spring transaction. When calling from application code, use an auto-commit execution mechanism appropriate for your Neo4j Driver/Neo4jClient version.

## 10. Lifecycle: `saveAll` Provides It, Custom `UNWIND` Must Handle It Manually

When using `saveAll`, SDN knows the entity types and mapping metadata. When writing custom `UNWIND`, Neo4j receives only Cypher and a parameter map; it has no knowledge of Java annotations on entity classes.

| Feature | `saveAll` | Custom `UNWIND` |
| --- | --- | --- |
| `@CreatedBy`, `@CreatedDate` | Handled by auditing infrastructure in SDN persistence path | Manually set required properties in Cypher/parameters |
| `@LastModifiedBy`, `@LastModifiedDate` | Handled by auditing infrastructure | Manually update |
| `@Version` | SDN checks and increments version | Manually design version checks and conflict handling |
| `BeforeBindCallback` | Invoked at the appropriate lifecycle stage | Not automatically invoked |
| Association mapping | SDN driven by entity metadata | Manually write relationship `MATCH`/`MERGE` |
| Entity state detection | Based on ID/version metadata | Manually choose `CREATE` vs. `MERGE` |

If a custom query needs to maintain audit metadata, pass a verified actor/timestamp and set them explicitly:

```cypher
UNWIND $rows AS row
MERGE (p:Product {sku: row.sku})
ON CREATE SET p.createdBy = row.actor,
              p.createdAt = datetime()
SET p.name = row.name,
    p.lastModifiedBy = row.actor,
    p.lastModifiedAt = datetime()
```

This example illustrates setting audit properties manually. If `actor` must be trustworthy, the application must source it from the security context/service identity, never directly from client input. If complex audit logic is needed, model audit events as separate nodes rather than only tracking last-modified metadata.

For optimistic locking, a custom query must validate the expected version and handle mismatched rows. Do not blindly increment `p.version`; if concurrent transactions compete to update the same node, ensure the version check and update are protected by an appropriate locking strategy. If you do not want to manage these details manually, use SDN's entity persistence path.

## 11. Choosing `CREATE`, `MERGE`, and Indexes Properly

In batch writes, clause selection directly affects performance:

- `CREATE` inserts new nodes/relationships and fits when inputs are guaranteed not to exist yet.
- `MERGE` matches or creates a pattern; it fits upserts, but requires indexed/constrained keys for fast lookups.
- `MATCH` only finds existing entities; unmatched rows drop out of the pipeline.
- `SET` updates properties; assigning `null` to a property removes that property in Neo4j.

Example `MERGE` by business key:

```cypher
UNWIND $rows AS row
MERGE (p:Product {sku: row.sku})
SET p.name = row.name,
    p.price = row.price
```

If every row is guaranteed to be a new product and duplicates are already prevented upstream, `CREATE` avoids `MERGE`'s existence check overhead. However, if inputs might be replayed or keys already exist, `CREATE` will produce duplicates unless blocked by a constraint. Choose based on business semantics, not just a micro-benchmark.

### Handling Null Properties

In Cypher, `SET p.description = null` deletes the `description` property. If `null` in a payload means "do not update this field", pass presence flags or split update groups rather than blindly overwriting every field:

```cypher
UNWIND $rows AS row
MATCH (p:Product {sku: row.sku})
SET p.name = row.name,
    p.description = CASE
        WHEN row.updateDescription THEN row.description
        ELSE p.description
    END
```

In this example, `updateDescription` distinguishes "field omitted" from "explicitly clear field with null".

## 12. Error Handling, Retries, and Idempotency

A batch write should be designed to be safe to re-run:

- Use business keys backed by uniqueness constraints.
- Use `MERGE` when semantics are upsert and clarify which properties get updated.
- Use an import ID or batch ID to track progress.
- When chunks commit independently, save a checkpoint after each committed chunk.
- Separate invalid-data errors from transient errors such as deadlocks or connection drops.
- Retry only transient errors and cap retry attempts.
- Ensure a retried request never creates duplicate relationships or overwrites newer data unintentionally.

With `CALL { ... } IN TRANSACTIONS`, `ON ERROR CONTINUE` allows subsequent batches to proceed, though the application must read statuses/errors and record failed rows. When an inner transaction fails, all rows in that batch roll back together; do not assume only the offending row was skipped.

With `saveAll`, an optimistic locking failure on a `@Version` entity must be handled via Spring Data's conflict mechanism. Do not retry with stale objects; reload the entity or return a conflict per business rules.

## 13. Reactive `saveAll` and `UNWIND`

SDN reactive repositories provide `saveAll(Publisher<S>)` returning `Flux<S>`. Example:

```java
Flux<Product> saved = reactiveProductRepository.saveAll(
    Flux.fromIterable(products)
);

return saved.collectList();
```

A publisher integrates cleanly with Reactor and backpressure. However, accepting a `Flux` does not imply SDN converts the entire publisher into a single `UNWIND` statement.

A reactive custom query can bind a list parameter just like the imperative version:

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.summary.ResultSummary;
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Mono;

@Repository
public class ReactiveProductBulkWriter {

    private final ReactiveNeo4jClient reactiveNeo4jClient;

    public ReactiveProductBulkWriter(ReactiveNeo4jClient reactiveNeo4jClient) {
        this.reactiveNeo4jClient = reactiveNeo4jClient;
    }

    public Mono<ResultSummary> writeRows(List<Map<String, Object>> rows) {
        return reactiveNeo4jClient.query("""
                UNWIND $rows AS row
                MERGE (p:Product {sku: row.sku})
                SET p.name = row.name,
                    p.price = row.price
                """)
            .bind(rows).to("rows")
            .run();
    }
}
```

Compose this publisher inside a reactive transaction when combining it with other operations. Do not call `subscribe()` inside a service and detach the query from the transaction context.

## 14. Fair Performance Measurement

There is no single optimal batch size for every graph. When comparing `saveAll` and `UNWIND`, keep test conditions uniform:

1. Same row count, same payload, and same graph schema.
2. Same uniqueness constraints/indexes and same cache state.
3. Same transaction boundaries, or explicitly document differing transaction counts.
4. Measure total duration, throughput, p95 latency, heap, transaction memory, and query invocation count.
5. Run multiple warm-up and measurement iterations rather than drawing conclusions from a single run.
6. Verify final database contents, node/relationship counts, and correctness after each write approach.

For custom Cypher, use `EXPLAIN` to inspect the plan and `PROFILE` to measure actual operators. Ensure business-key lookups use indexes/constraints rather than unnecessary label scans. For `saveAll`, enable query logging/driver metrics in a test environment to observe the queries your SDN version actually issues.

### Metrics to Monitor

| Metric | Meaning |
| --- | --- |
| Rows/second | Write throughput |
| p50/p95 latency | Request/batch completion time |
| Query round trips | Application/database communication cost |
| Transaction duration | How long transactions and locks are held |
| Heap/transaction memory | Memory pressure risk on large batches |
| Lock wait/deadlock | Contention when concurrent batches modify overlapping nodes |
| Retry count | Frequency of transient errors or conflicts |
| Rows accepted/rejected | Data completeness and quality |

## 15. Which Approach Fits Each Scenario?

| Scenario | Approach to Consider | Reason |
| --- | --- | --- |
| Saving domain entities with relationships | `repository.saveAll` | SDN handles graph mapping and lifecycle |
| Importing flat tabular data with a few fields | `UNWIND` | One parameter list and one clear Cypher statement |
| Business-key upserts | `UNWIND` + `MERGE` + constraint or `saveAll` | Choose based on lifecycle and mapping needs |
| Rule-based updates to a subset of fields | Custom `UNWIND` | Avoids hydrating the entire entity graph |
| Requiring SDN-managed auditing, callbacks, versioning | `saveAll` | Preserves full persistence lifecycle |
| Loading millions of nodes from files/import jobs | `LOAD CSV` or `UNWIND` with `CALL ... IN TRANSACTIONS` | Splits inner transactions and controls memory |
| Writing independent chunks from application workers | Chunked `UNWIND` per transaction | Per-chunk checkpointing and retries |
| Reactive domain persistence | `ReactiveNeo4jRepository.saveAll` | Publisher composition and SDN lifecycle |

## 16. Pre-Implementation Checklist for Batch Writes

1. Determine whether inputs are domain entities or normalized row data.
2. If graph mapping, callbacks, auditing, or `@Version` are needed, favor `saveAll`.
3. If using `UNWIND`, explicitly define `CREATE`, `MERGE`, `MATCH`, and relationship semantics.
4. Create uniqueness constraints/indexes on business keys prior to import.
5. Use parameter binding; never concatenate user data into Cypher strings.
6. Remember a standalone `UNWIND` is still one query/transaction and does not split batch commits.
7. Pick chunk sizes via benchmarking and monitor heap/transaction duration.
8. If using `CALL IN TRANSACTIONS`, run via implicit transactions without wrapping in explicit `@Transactional`.
9. Define atomicity clearly: whole batch vs. independent per-chunk commits.
10. Design idempotency, checkpoints, and retries for re-runnable imports.
11. Count actual processed rows; detect rows dropped by `MATCH`.
12. Test final data state and mid-run failure scenarios.

## Conclusion

`saveAll` is a persistence API for multiple domain entities: SDN manages graph mapping, associations, and lifecycle features such as auditing, callbacks, and versioning. The API does not guarantee a single `UNWIND` query or a fixed statement count. `UNWIND $rows` sends multiple rows inside one Cypher query to reduce round trips and control write operations directly; in return, the application manages mapping, auditing, versioning, and relationships itself. `UNWIND` does not split transactions automatically. For large batches, chunk in the application or use `CALL { ... } IN TRANSACTIONS` in implicit transactions, understanding that each batch commits independently and requires checkpointing/retries. The final choice should reflect required lifecycle hooks, graph shape, atomicity boundaries, and real benchmarks.

## References

- [Spring Data Neo4j 8.1.2 API — `Neo4jTemplate.saveAll`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j 8.1.2 API — `SimpleNeo4jRepository.saveAll`](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/SimpleNeo4jRepository.html)
- [Spring Data Neo4j — Neo4jClient parameter binding](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Data Ingestion Guide — Loading data from application code with `UNWIND`](https://neo4j.com/docs/data-ingestion-guide/ingestion-methods/unwind/)
- [Cypher Manual — `UNWIND`](https://neo4j.com/docs/cypher-manual/current/clauses/unwind/)
- [Cypher Manual — `CALL` subqueries in transactions](https://neo4j.com/docs/cypher-manual/current/subqueries/subqueries-in-transactions/)
- [Neo4j Data Ingestion Guide — Transactional and concurrent Cypher ingestion](https://neo4j.com/docs/data-ingestion-guide/best-practices/transactional-and-concurrent-cypher-ingestion/)
