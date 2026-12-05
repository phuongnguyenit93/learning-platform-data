# UNWIND, Collections, Maps, and Batch Data Processing

In Cypher, data is typically processed row by row. `UNWIND` expands elements of a collection into multiple rows so you can filter, transform, join with nodes, or write data. Collections group multiple values into a single parameter pass; maps represent a record with explicit field names. By combining these three mechanisms, a Spring Data Neo4j application can send a list of records into one Cypher statement to create or update multiple nodes and relationships.

This lesson focuses on reading and transforming collections, accessing maps, using `UNWIND` to process multiple records, and applying these techniques in Spring Data Neo4j applications. The examples use standard Cypher syntax common in modern Neo4j.

## 1. Collections in Cypher

A collection is an ordered list of values. You can construct a list literal directly using square brackets:

```cypher
RETURN ["An", "Bình", "Chi"] AS names,
       [10, 20, 30] AS scores
```

Common operations:

| Expression | Meaning |
|---|---|
| `size(names)` | Number of elements in the list |
| `names[0]` | Element at the first position (0-based indexing) |
| `names[-1]` | Last element |
| `head(names)` | First element |
| `last(names)` | Last element |
| `'An' IN names` | Checks whether a value is in the list |
| `names[1..3]` | Takes a slice of the list, from index 1 up to (excluding) index 3 |

Example of filtering and transforming elements with a list comprehension:

```cypher
WITH ["neo4j", "spring", "cypher", "java"] AS topics
RETURN [topic IN topics
        WHERE topic <> "spring"
        | toUpper(topic)] AS selectedTopics
```

The `WHERE` part retains elements matching the condition; the expression after `|` specifies the value placed in the resulting list. List comprehensions are useful when you only need to transform one collection into another without producing separate result rows per element.

You can also construct a list from rows using the `collect` aggregate function:

```cypher
MATCH (p:Person)
RETURN collect(p.name) AS names
```

`collect` gathers values into a list. When you need to process each value in that list in a later step, you can pair it with `UNWIND`.

## 2. UNWIND Expands a Collection into Rows

`UNWIND` takes a list and produces one row per element. Basic syntax:

```cypher
UNWIND expression AS variable
```

Example:

```cypher
UNWIND [2, 4, 6] AS number
RETURN number, number * number AS squared
```

The result has three rows, each containing an element and its square. After `UNWIND`, the `number` variable represents the current element and can be used in `WHERE`, `WITH`, `MATCH`, `CREATE`, `MERGE`, or other expressions.

```mermaid
flowchart TD
    A[Collection: 2, 4, 6] --> B[UNWIND]
    B --> C[Row 1: number = 2]
    B --> D[Row 2: number = 4]
    B --> E[Row 3: number = 6]
    C --> F[WHERE / MATCH / CREATE / RETURN]
    D --> F
    E --> F
```

`UNWIND` does not sort results on its own. If ordering matters, specify `ORDER BY`:

```cypher
UNWIND ["Chi", "An", "Bình"] AS name
RETURN name
ORDER BY name
```

A few behaviors to keep in mind:

- An empty list `[]` produces zero rows. Subsequent steps in the same pipeline therefore do not execute.
- Duplicate elements still produce separate rows. Use `DISTINCT` if business logic requires deduplication.
- Unwinding a `null` value produces zero rows; conversely, `UNWIND [null] AS value` produces one row where `value` is `null`.
- If deterministic ordering is needed, use `ORDER BY` after `UNWIND` or in the appropriate result step.

## 3. Using UNWIND with Application Parameters

In real applications, lists typically come from a request or a Java service. Pass the list as a Cypher parameter rather than concatenating data directly into the query string.

```cypher
UNWIND $names AS name
RETURN name, toUpper(name) AS normalizedName
```

Here `$names` is a parameter. The application passes a list, such as `List.of("An", "Bình", "Chi")`. Neo4j receives the list and creates one row for each name.

Example using `Neo4jClient` in Spring Data Neo4j:

```java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonQueryRepository {

    private final Neo4jClient neo4jClient;

    public PersonQueryRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<String> normalizeNames(List<String> names) {
        return neo4jClient.query("""
                UNWIND $names AS name
                RETURN toUpper(name) AS normalizedName
                ORDER BY normalizedName
                """)
            .bind(names).to("names")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) ->
                record.get("normalizedName").asString())
            .all();
    }
}
```

`bind(names).to("names")` binds the Java list to the `$names` parameter. `mappedBy` maps each record into a string. For large collections, validate input and cap batch size per call to control memory, execution time, and network payload size.

## 4. Maps Represent a Record

A map is a collection of key-value pairs. In Cypher, a map literal uses curly braces:

```cypher
RETURN {
    externalId: "person-101",
    name: "An",
    age: 28,
    active: true
} AS person
```

Access values inside a map using dot notation:

```cypher
WITH {name: "An", age: 28} AS person
RETURN person.name AS name, person.age AS age
```

Maps are particularly useful when passing batch data, because each item can carry multiple fields. For example, a `$people` parameter structured as a list of maps:

```json
[
  {"externalId": "p-101", "name": "An", "age": 28},
  {"externalId": "p-102", "name": "Bình", "age": 31},
  {"externalId": "p-103", "name": "Chi", "age": 25}
]
```

In Cypher, `UNWIND $people AS person` binds each map to the `person` variable. You can read fields such as `person.externalId`, `person.name`, and `person.age`.

## 5. Map Projections Create Structured Results

Map projections let you build a map from an existing node or map. The common syntax is `node { .property }`:

```cypher
MATCH (p:Person)
RETURN p {
    .externalId,
    .name,
    .age,
    displayName: p.name
} AS personView
```

Entries starting with a dot pull the matching property name from the node. The entry `displayName: p.name` creates a new field from an expression. Map projections fit well when an API only needs to return a subset of node fields, or needs to rename and add derived fields in the output.

You can also construct maps from aggregated rows:

```cypher
MATCH (p:Person)
WITH p
ORDER BY p.name
RETURN collect(p {
    .externalId,
    .name
}) AS people
```

The result is a list of maps. This is often convenient for building responses or intermediate structures, though it does not mean nested maps can be stored directly as a node property.

## 6. Combining UNWIND and Maps for Batch Writes

A common pattern is passing a list of maps into one statement, then using `MERGE` to find or create nodes by business key and `SET +=` to update properties:

```cypher
UNWIND $people AS person
MERGE (p:Person {externalId: person.externalId})
SET p += person
RETURN count(*) AS rowsProcessed
```

Explanation:

1. `UNWIND` turns each map in `$people` into a row.
2. `MERGE` finds or creates the `Person` node by `externalId`.
3. `SET p += person` merges properties from the map onto the node. Other properties not present in the map are preserved.
4. `count(*)` counts rows passing through the pipeline and returns the number of records processed by the statement.

`SET p = person` has a different meaning: it replaces the node's entire existing property set with the properties in the map. Therefore, when updating only specific fields, `SET p += person` is usually more suitable. With `+=` map assignment, a `null` value can delete the corresponding property; clearly define the meaning of `null` in your input data.

The example above assumes each map has a valid, unique `externalId`. In production applications, create a uniqueness constraint on the appropriate business key and validate input records before writing.

## 7. Creating Relationships from a List of Maps

A collection of maps can also describe edges to create. For example, each element holds sender and receiver IDs:

```json
[
  {"from": "p-101", "to": "p-102"},
  {"from": "p-101", "to": "p-103"},
  {"from": "p-102", "to": "p-103"}
]
```

Cypher uses `UNWIND` to look up both nodes and create the relationship:

```cypher
UNWIND $connections AS connection
MATCH (source:Person {externalId: connection.from})
MATCH (target:Person {externalId: connection.to})
MERGE (source)-[:KNOWS]->(target)
RETURN count(*) AS relationshipsProcessed
```

`MATCH` requires both nodes to exist. If either endpoint is missing, that row does not proceed to `MERGE`, so no relationship is created. If you need to report missing IDs, write a dedicated validation query or use `OPTIONAL MATCH` to classify results before writing.

## 8. Combining UNWIND with WITH, WHERE, and collect

Cypher clauses can be chained to form a data-processing pipeline. For example, filtering a list of maps before writing:

```cypher
UNWIND $people AS person
WITH person
WHERE person.externalId IS NOT NULL
  AND person.name IS NOT NULL
MERGE (p:Person {externalId: person.externalId})
SET p.name = person.name,
    p.age = person.age
RETURN count(*) AS rowsProcessed
```

`WITH` carries the required variables into the next part of the query and allows filtering with `WHERE`. Rows dropped by `WHERE` do not reach the write operation. If you need to know how many records were rejected, validate the data in the application before sending it or write a separate summary query.

Example of grouping names and returning each group:

```cypher
UNWIND $people AS person
WITH person.city AS city, collect(person.name) AS names
RETURN city, names, size(names) AS memberCount
ORDER BY city
```

Here `collect` gathers names per `city` value. The output has one row per city group.

## 9. Invoking Batch Queries from Spring Data Neo4j

You can place a batch write statement in a repository using `@Query`. The example below accepts a list of maps from Java:

```java
import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("""
        UNWIND $people AS person
        MERGE (p:Person {externalId: person.externalId})
        SET p += person
        RETURN count(*) AS rowsProcessed
        """)
    Long upsertPeople(@Param("people") List<Map<String, Object>> people);
}
```

The method takes a `List<Map<String, Object>>`, where each map is one record. `@Param("people")` binds to `$people` in Cypher. The `count(*)` result maps to `Long`. When writing custom write queries, verify the return type and mapping behavior for your Spring Data Neo4j version.

If you need finer control over result mapping, use `Neo4jClient` as shown below:

```java
public long upsertPeople(List<Map<String, Object>> people) {
    return neo4jClient.query("""
            UNWIND $people AS person
            MERGE (p:Person {externalId: person.externalId})
            SET p += person
            RETURN count(*) AS rowsProcessed
            """)
        .bind(people).to("people")
        .fetchAs(Long.class)
        .mappedBy((typeSystem, record) ->
            record.get("rowsProcessed").asLong())
        .one()
        .orElse(0L);
}
```

This snippet assumes `neo4jClient` has been injected into the enclosing class. In both approaches, parameters are bound separately so input data is never concatenated directly into the Cypher string.

## 10. Transactions and Batch Size

A standard `UNWIND` statement runs within the statement's transaction. If a write fails inside the transaction, the transaction can roll back all changes belonging to it. `UNWIND` does not automatically split data into multiple transactions, nor does it execute in parallel.

When processing large datasets, consider:

- Splitting the list in the application layer into appropriately sized chunks, then calling the query once per chunk.
- Measuring execution time, memory usage, number of written nodes/relationships, and transaction size to choose the chunk size.
- Deciding clearly whether each chunk has its own transaction or multiple chunks share one larger business transaction. If a service wraps the entire loop in `@Transactional`, all calls may share the same transaction.
- Designing operations to be safely re-runnable where appropriate, typically using stable business keys and `MERGE`.
- Validating input data, required fields, and endpoint nodes before writing relationships.

For very large data ingestion scenarios, Neo4j also provides transaction subquery mechanisms such as `CALL { ... } IN TRANSACTIONS`. This mechanism has specific execution requirements and generally needs to run in an implicit transaction; do not drop it as-is into a method already participating in an explicit `@Transactional` transaction. Check your Neo4j version, driver invocation mode, and transaction boundaries before using it.

## 11. Common Mistakes

| Issue | Cause | How to fix |
|---|---|---|
| Query returns no rows | Empty list parameter or all rows filtered out | Check input data and `WHERE` conditions |
| A record is written multiple times | List contains duplicate items or query creates a new node every time | Use business keys, uniqueness constraints, and `MERGE` |
| Results change order | `UNWIND` does not guarantee order | Add `ORDER BY` |
| Node loses properties after update | Using `SET p = map` instead of `SET p += map` | Choose the assignment operator matching update vs. replacement intent |
| Relationships are not created | One of the two nodes fails to match `MATCH` | Check endpoint keys or handle missing-node cases |
| Transaction is too large | Sending too many records at once or bundling many chunks into one transaction | Reduce chunk size and redefine transaction boundaries |
| Property rejects nested map | Neo4j properties do not directly store arbitrary nested maps or nested collection structures | Model the data as nodes/relationships or serialize to a deliberate string format |

Maps are very useful intermediate data structures inside queries, yet Neo4j does not store arbitrary maps as node or relationship properties. Neo4j properties use supported value types such as numbers, strings, booleans, temporal/spatial values, and valid lists of property types. When data has nested structure, consider modeling it as nodes and relationships.

## 12. Self-Check

1. Into what data form does `UNWIND` transform a list inside a Cypher pipeline?
2. Why does `UNWIND` not guarantee result row order, and why is `ORDER BY` needed when order matters?
3. What is the difference between `SET p = person` and `SET p += person`?
4. Why should a list of maps be passed through the `$people` parameter instead of concatenating data into the Cypher string?
5. Does a single `UNWIND` statement automatically split data into multiple transactions?

Once you understand collections, maps, and `UNWIND`, you can pass structured data cleanly from a Java application into Cypher, process each record within the same pipeline, and build controlled batch write operations. This is a foundational technique for working effectively with nodes, relationships, and repositories in Spring Data Neo4j.
