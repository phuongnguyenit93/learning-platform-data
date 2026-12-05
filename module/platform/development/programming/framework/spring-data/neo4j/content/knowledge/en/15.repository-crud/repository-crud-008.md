# Distinguishing Batch API Calls from Bulk Performance Guarantees

This lesson belongs to the **Repository CRUD** chapter of the **SPRING_DATA_NEO4J** module. When writing multiple nodes to Neo4j, Spring Data Neo4j provides `saveAll()` to save a collection of entities via a repository or `Neo4jTemplate`. However, the method name and passing multiple entities in a single call do not automatically guarantee that all data is written in a single Cypher statement, a single network round-trip, or an appropriately sized transaction.

To make the right choice, distinguish three levels: a **batch API** is how the application invokes an operation for multiple entities; a **bulk query** is how many data rows are sent into a single Cypher statement, typically using `UNWIND`; **transaction batching** is how a large dataset is split into smaller chunks with separate commit boundaries. These three levels can be combined, but they are not synonymous.

## 1. What Does `saveAll()` Guarantee?

Spring Data Neo4j repositories inherit the CRUD API and provide `saveAll(Iterable<S> entities)`. For example:

```java
import com.example.graph.domain.Person;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

The application can save multiple people in one call:

```java
import java.util.List;

List<Person> people = List.of(
    new Person("p-101", "An"),
    new Person("p-102", "Binh"),
    new Person("p-103", "Chi")
);

List<Person> saved = personRepository.saveAll(people);
```

The contract of `saveAll()` is to save multiple instances of the same entity type and return the saved instances. Per the `Neo4jOperations` API, this operation also includes related entities declared in the graph mapping. Therefore, if each `Person` has many relationships or related nodes, the workload can be much larger than the number of root nodes in the list.

`saveAll()` lets code express the intent to save multiple entities in a single repository operation. It does not guarantee:

- Generating only one Cypher statement for the entire dataset.
- Only one network round-trip to Neo4j in all cases.
- Every entity being written via an optimal batch statement.
- Any arbitrarily large dataset being held in a single transaction without affecting memory or processing time.
- Linear execution time or a fixed throughput.

This is a domain-level persistence API. Spring Data Neo4j must preserve the semantics of entities, IDs, versions, and mapped relationships. Those requirements can force the framework to generate multiple distinct statements.

## 2. Why Can saveAll Use Different Execution Strategies?

The Spring Data Neo4j 8.2 query creation documentation describes two important cases when saving multiple entities:

1. If an entity uses an auto-generated ID or optimistic locking, each entity may result in a separate `CREATE` statement.
2. In other cases, SDN may construct a parameter list containing information for multiple entities and execute a `UNWIND` pattern combined with `MERGE`.

Example Cypher pattern illustrated by the documentation:

```cypher
UNWIND $__entities__ AS entity
MERGE (n:Person {customId: entity.$__id__})
SET n = entity.__properties__
RETURN collect(n.customId) AS $__ids__;
```

This is a conditional optimization of the persistence engine. Do not rely on this implementation detail as a fixed performance contract for every entity or version. Entities with relationships, generated IDs, versions, or complex mappings may require additional statements.

### Role of IDs and Optimistic Locking

Suppose an entity uses an application-assigned ID:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;
}
```

SDN can use the `id` property as the identifying key to generate a `MERGE` query for multiple entities. If the entity uses a Neo4j-generated internal ID, the framework must handle generating and retrieving the ID for each entity.

An entity with optimistic locking:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;
}
```

`@Version` helps detect updates based on the current version. Each entity may have a different version and require per-instance validation on update. This is one reason SDN may execute separate operations per entity instead of merging every record into a single shared `MERGE` statement.

| Condition | How SDN may execute | Implication to understand |
|---|---|---|
| Application-assigned ID, no optimistic locking | May batch parameters and use `UNWIND`/`MERGE` | Opportunity to reduce query round-trips |
| Auto-generated ID | May create each entity individually | Do not assume one statement for the whole list |
| With `@Version` | May execute separate `CREATE` per entity | Preserves per-instance version checking |
| Entity with a complex relationship graph | May require extra operations for related nodes and relationships | Cost depends on graph structure, not just root entity count |

## 3. How Do a Batch API and a Bulk Query Differ?

A batch API focuses on entities and mapping. A bulk query focuses on input rows and how Cypher processes multiple rows in a single execution.

| Criterion | `repository.saveAll()` | Cypher `UNWIND` |
|---|---|---|
| Abstraction level | Entity/domain model | Query statement and parameters |
| Entity mapping | Uses Spring Data Neo4j metadata | Application decides operations and outputs directly |
| Relationship mapping | Includes relationships per graph mapping | Must explicitly write `MATCH`, `MERGE`, `CREATE`, `SET` for edges |
| ID and version | Handled by framework per metadata | Application designs keys and version checks if needed |
| Statement count | Depends on conditions and persisted graph | One Cypher call can process many input rows |
| Best suited for | Saving aggregates and domain entities | Large structured imports/updates with row-by-row repetition |

`UNWIND` expands a list parameter into rows for the rest of the query to process. Instead of sending one statement per person, the application sends a list and executes a single Cypher query that can `MERGE` or `CREATE` row by row.

Simple example:

```cypher
UNWIND $rows AS row
MERGE (p:Person {externalId: row.id})
SET p.name = row.name;
```

Such a query can significantly reduce round-trips compared to a loop issuing one query per row. However, it still must process each row, check indexes/constraints, write transaction logs, and acquire necessary locks. A single query does not mean zero cost or unlimited throughput.

## 4. Using Neo4jClient to Send an UNWIND Batch

When input data consists of simple records and the operation can be expressed directly in Cypher, `Neo4jClient` lets you bind a list of maps to the `$rows` parameter:

```java
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record PersonRow(String id, String name) {
}

@Service
public class PersonBulkWriter {

    private final Neo4jClient neo4jClient;

    public PersonBulkWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void writeBatch(List<PersonRow> people) {
        List<Map<String, Object>> rows = people.stream()
            .map(person -> Map.<String, Object>of(
                "id", person.id(),
                "name", person.name()
            ))
            .toList();

        neo4jClient.query("""
                UNWIND $rows AS row
                MERGE (p:Person {externalId: row.id})
                SET p.name = row.name
                """)
            .bind(rows).to("rows")
            .run();
    }
}
```

In this example:

- Java builds a list of maps matching the input column structure.
- `.bind(rows).to("rows")` passes the list as a parameter instead of concatenating data into the Cypher string.
- `UNWIND $rows AS row` turns each element into the `row` variable.
- `MERGE` finds the node by `externalId` or creates it if it does not exist.
- `SET` updates the properties to write.
- `@Transactional` wraps the entire batch in a Spring-managed transaction.

This example assumes `id` and `name` are non-null. If input fields can be missing, explicitly define whether to keep, clear, or skip that property; do not let a null value unintentionally erase existing data.

### Creating Constraints for Keys Used in MERGE

If `externalId` is the identifying key for `Person`, enforce uniqueness with a constraint:

```cypher
CREATE CONSTRAINT person_external_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.externalId IS UNIQUE;
```

The constraint protects data against duplicate-key nodes. Its backing index makes key lookups in `MERGE` more efficient. Create the constraint before running batches and clean up any existing duplicates if the database already contains data.

`MERGE` on a stable key also makes the operation more repeatable: re-running the same batch does not create new nodes for an already existing `externalId`. However, if multiple workers concurrently write the same key, you must still design and test concurrency behavior with appropriate constraints and transactions.

## 5. When Should You Choose saveAll?

Prefer `saveAll()` when the application works with domain entities and needs to preserve Spring Data Neo4j semantics:

- Saving aggregates along with relationships declared on entities.
- Using IDs and versions managed by metadata.
- Needing the saved entities returned.
- Keeping domain logic and mapping consistent with standard CRUD repositories.
- Moderate dataset sizes or performance already measured to meet requirements.

Example of a service saving orders together with mapped line items:

```java
import java.util.List;

import com.example.graph.domain.Order;
import com.example.graph.repository.OrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public List<Order> saveOrders(List<Order> orders) {
        return orderRepository.saveAll(orders);
    }
}
```

Here, each `Order` is an aggregate root and relationships are managed through entity mapping. Using `saveAll()` lets the framework handle the graph described by the domain model. Replacing it with raw Cypher would force the application to implement all node creation, relationship property updates, versioning, and related business rules manually.

## 6. When Should You Use UNWIND?

Prefer an `UNWIND` query when the operation is row-by-row repetitive and can be clearly expressed in Cypher:

- Importing many records from files or APIs.
- Updating a simple set of properties by key.
- Synchronizing data from external systems.
- Creating many uniformly structured nodes.
- Creating or updating relationships across a normalized set of keys.

Example creating membership relationships between teams and people from an input list:

```cypher
UNWIND $rows AS row
MATCH (t:Team {externalId: row.teamId})
MATCH (p:Person {externalId: row.personId})
MERGE (t)-[r:HAS_MEMBER]->(p)
SET r.role = row.role;
```

For this query to run accurately and stably, `Team.externalId` and `Person.externalId` need appropriate indexes or unique constraints. If either node is not found, that row creates no relationship. If you need to report skipped rows, design an explicit `RETURN` or a separate validation step.

With `UNWIND`, the application takes responsibility for rules that entity mapping normally handles:

- Selecting identifying keys and protecting uniqueness.
- Updating or removing properties according to business semantics.
- Creating relationships with the exact type and direction.
- Checking versions if optimistic locking is required.
- Publishing domain events or invoking necessary business logic.
- Tracking input row counts, processed counts, and unmatched rows.

Do not rewrite a complex aggregate operation in Cypher solely to get a single statement. In that case, the cost of maintaining semantics manually can outweigh the performance benefit.

## 7. Data Chunking and Transactions

A single `UNWIND` statement can accept a very large list, but sending all data in one request also has limits. The application must construct input objects, serialize the payload, send it over the network, and Neo4j must retain transaction state for uncommitted changes.

Neo4j recommends chunking data into batches on the client side. The ingestion guide suggests starting trials around one thousand to a few thousand rows, then tuning based on work per row and measured results. The optimal size depends on property count, relationship count, indexes, lock contention, transaction timeout, and server resources.

Example splitting `saveAll()` into separate transactions of around 1,000 entities per batch:

```java
import java.util.List;

import com.example.graph.domain.Person;
import org.springframework.stereotype.Service;

@Service
public class PersonImportService {

    private static final int BATCH_SIZE = 1_000;

    private final PersonChunkWriter chunkWriter;

    public PersonImportService(PersonChunkWriter chunkWriter) {
        this.chunkWriter = chunkWriter;
    }

    public void importPeople(List<Person> people) {
        for (int start = 0; start < people.size(); start += BATCH_SIZE) {
            int end = Math.min(start + BATCH_SIZE, people.size());
            chunkWriter.saveChunk(people.subList(start, end));
        }
    }
}
```

```java
import java.util.List;

import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonChunkWriter {

    private final PersonRepository personRepository;

    public PersonChunkWriter(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public void saveChunk(List<Person> chunk) {
        personRepository.saveAll(chunk);
    }
}
```

`PersonImportService` orchestrates the chunks. Each call to `PersonChunkWriter.saveChunk()` goes through the Spring proxy and opens a separate transaction; when the chunk finishes successfully, that transaction commits. Separating the services avoids self-invocation bypassing the transaction proxy.

Do not annotate `importPeople()` with an enclosing `@Transactional` if the goal is to commit each chunk separately. With an outer transaction, inner default transactions join the existing transaction and all work may only commit when the outer method completes.

Chunking provides clearer recovery boundaries: if batch 8 fails, previously committed batches are preserved. Therefore, the import process should have stable keys, safe idempotent re-runs, and checkpoints or progress logging to resume from unfinished portions.

## 8. How Do Batch Size and Concurrency Affect Performance?

Small and large batches carry different trade-offs:

| Batch size | Pros | Risks |
|---|---|---|
| Too small | Short transactions, easy retries, minimal temporary state | Many round-trips and commits; higher overhead |
| Moderate | Balances payload, memory, and transaction size | Needs measurement under real workload |
| Too large | Fewer network sends and commits | Large payloads, heavy transaction state, long-held locks, timeouts, or OOM |

Do not choose batch size based solely on node count. One row might create one node and two properties, while another creates multiple nodes, relationships, and index updates. Their transaction costs differ dramatically.

Do not immediately increase concurrency before single-threaded batching is tuned. Multiple transactions updating hot nodes can contend on write locks or deadlock. When importing relationships, a high-degree node can become a bottleneck because multiple batches attach edges to the same node simultaneously.

Start with sequential batches, measure time and memory, and only then experiment with concurrency. If parallel execution is needed, partition data by key or node group to reduce the chance of multiple workers writing to the same node. Always include a retry strategy for transient errors and track which batches have committed.

## 9. Factors Determining Performance Beyond Call Count

A single query can still be slow if the inner query execution is poorly designed. Key factors include:

1. **Indexes and constraints:** keys used in `MATCH` or `MERGE` should have appropriate indexes; unique keys should have unique constraints.
2. **Graph size per row:** updating one node differs greatly from creating nodes with many relationships and linked nodes.
3. **Number of properties written:** avoid rewriting entire property maps when only a few attributes changed.
4. **Lock contention:** concurrent transactions modifying the same nodes or relationships may wait on one another.
5. **Transaction state and timeout:** large transactions hold more uncommitted state and retain locks longer.
6. **Returned result size:** return only needed values; do not hydrate the entire graph if the batch only needs a processed row count.
7. **Query plan:** use `EXPLAIN` to inspect the plan and `PROFILE` to measure operators on representative data.

In `UNWIND` queries, `MERGE` on a stable identifying key and then `SET` mutable properties. Avoid putting many mutable attributes into the `MERGE` pattern, as doing so can alter matching semantics and create unintended nodes.

## 10. Notes on Transactions and CALL IN TRANSACTIONS

Cypher supports `CALL { ... } IN TRANSACTIONS` to break a large query into sub-transactions. This mechanism is useful for very large imports, with one crucial difference: queries using `IN TRANSACTIONS` must execute in an implicit/auto-commit transaction. They cannot run inside an explicit transaction managed by `@Transactional` or a transaction function.

Therefore, do not place a `CALL { ... } IN TRANSACTIONS` query inside a method participating in a Spring-managed transaction and expect Neo4j to split the transaction automatically. Choose one strategy explicitly:

- The application splits into chunks and invokes each batch in a separate Spring transaction.
- Neo4j splits sub-transactions via `CALL { ... } IN TRANSACTIONS`, executed through an appropriate auto-commit operation.

For typical batch imports from a Spring application, client-side chunking is usually easier to observe, test, and retry. Use server-side transaction batching when there is a clear reason and you have verified the query's execution requirements.

## 11. When Are Specialized Import Tools Needed?

If you must load millions or billions of nodes/relationships into a fresh database or one that can be taken offline, repository `saveAll()` and `UNWIND` are not always the best tools. `neo4j-admin database import` writes data directly in native storage format and is designed for initial bulk imports when you have server access and normalized input data.

For online imports, where the database continues serving the application and data arrives from APIs, queues, or external systems, `UNWIND` combined with batching is a common choice. Choose based on operational constraints, downtime tolerance, data volume, and requirements for updating an existing graph.

## 12. How to Measure and Verify That a Batch Is Truly Effective

Do not judge efficiency just because code has a single `saveAll()` call or a single `UNWIND` statement. Measure with a repeatable workload:

1. Create a representative dataset containing new entities, updated entities, and graphs with relationships.
2. Record the number of entities, relationships, properties, and payload size.
3. Measure total batch duration, throughput (records/second), application heap usage, and Neo4j transaction memory usage.
4. Check statement/transaction counts via logging or by observing transaction and query logs.
5. Use `EXPLAIN`/`PROFILE` to inspect index seeks, scans, row counts, and expensive operators.
6. Test multiple batch sizes, such as 500, 1,000, 2,000, and 5,000 rows; pick the balance point from results.
7. Verify correctness after writing: node counts, relationship counts, duplicate keys, properties, and batch re-runnability.

A fast batch that produces duplicate nodes, drops relationships, or bypasses version checks is not a successful batch. Performance must be evaluated alongside correctness and recoverability.

## 13. Common Misconceptions

| Misconception | Reality |
|---|---|
| `saveAll()` always executes one Cypher statement | Execution depends on IDs, versions, and graph mapping |
| One method call means one network round-trip | The API does not guarantee round-trip count in all cases |
| `UNWIND` makes each row free | Neo4j still performs work for every row within the transaction |
| Larger batches are always faster | Overly large batches increase transaction memory, lock hold times, and timeouts |
| Running more workers always increases throughput | Hot nodes and lock contention can lower throughput or trigger deadlocks |
| `MERGE` guarantees uniqueness under all concurrency | Requires an appropriate unique constraint on the identifying key |
| Bulk Cypher is equivalent to entity saving | Raw Cypher does not automatically apply entity mapping and version semantics |
| One transaction for the entire import is always safe | Huge transactions hold large uncommitted state and are hard to recover |

## 14. Selection Principles

- Use `saveAll()` when saving multiple domain entities and relationships according to Spring Data Neo4j mapping.
- Read the query creation documentation for your exact SDN version to understand conditions affecting how `saveAll()` executes.
- Use `UNWIND` when the operation has a clear repetitive structure and the application needs to send many rows in a single Cypher query.
- Create indexes/unique constraints for keys used in `MATCH` and `MERGE`.
- Split large datasets into chunks with measured sizes and clear transaction boundaries.
- Do not wrap the entire import pipeline in a single transaction if you want each chunk to commit independently.
- Do not assume custom Cypher automatically applies `@Version`, entity lifecycle, or relationship mapping.
- Use `EXPLAIN`, `PROFILE`, and real metrics to validate performance.
- Choose `neo4j-admin database import` for massive initial bulk loads when operational conditions allow.

`saveAll()` answers the question "how do I save multiple entities through a repository?". `UNWIND` answers "how can a single query process multiple rows of data?". Transaction batching answers "how do I control memory, commits, and recoverability at scale?". Separating these three questions helps you choose the right tool while preserving domain semantics and measurable performance.

## References

- [Spring Data Neo4j 8.2 – Query creation: Save and multiple entities](https://docs.spring.io/spring-data/neo4j/reference/appendix/query-creation.html)
- [Spring Data Neo4j 8.2 – Neo4jOperations API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
- [Neo4j Data Ingestion Guide – Loading data with UNWIND](https://neo4j.com/docs/data-ingestion-guide/ingestion-methods/unwind/)
- [Neo4j Data Ingestion Guide – Transactional and concurrent Cypher ingestion](https://neo4j.com/docs/data-ingestion-guide/best-practices/transactional-and-concurrent-cypher-ingestion/)
- [Neo4j Operations Manual – Import](https://neo4j.com/docs/operations-manual/current/import/)
