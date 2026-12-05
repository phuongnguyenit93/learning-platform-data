# fetch, one, first, all, and Result Cardinality Conventions

`Neo4jClient` provides a fluent API to send Cypher queries, bind parameters, and retrieve results. After declaring the query, the application chooses how to terminate it with `fetch().one()`, `fetch().first()`, `fetch().all()`, or `run()`. Each choice expresses a different expectation about how many records the query returns.

Choosing the right terminal operation makes the data contract explicit in code: whether you expect at most one result, want the first result, need the full list, or only want to execute a statement without reading records. In particular, `one()` enforces cardinality and throws an error if more than one record is returned; `first()` accepts multiple records and returns only the first one.

## 1. The Neo4jClient Call Flow

An imperative query typically consists of these steps:

1. Call `neo4jClient.query(...)` to declare the Cypher query.
2. Bind named parameters with `.bind(value).to("name")`.
3. Choose the result shape with `fetch()` or `fetchAs(...)`.
4. Choose how to collect results with `one()`, `first()`, `all()`, or use `run()` if no records are needed.

Minimal example:

```java
Optional<Map<String, Object>> result = neo4jClient
        .query("MATCH (p:Person {email: $email}) RETURN p.name AS name")
        .bind(email).to("email")
        .fetch()
        .one();
```

`fetch()` maps each record into a `Map<String, Object>`, where keys are the aliases in the `RETURN` clause. `one()` executes the query and retrieves the result under a single-record expectation. With the imperative `Neo4jClient`, results are returned directly as `Optional` or `Collection`.

## 2. fetch(): Retrieving Records as Maps

`fetch()` is a simple option when you do not need to map directly into a dedicated Java class. Each record becomes a map whose keys correspond to the returned expressions:

```java
Collection<Map<String, Object>> people = neo4jClient
        .query("""
            MATCH (p:Person)
            RETURN p.personId AS personId,
                   p.name AS name,
                   p.active AS active
            ORDER BY p.name
            """)
        .fetch()
        .all();
```

The map contains the keys `personId`, `name`, and `active`. Aliases in `RETURN` are part of the contract between Cypher and Java; if an alias changes, the Java code reading the map must be updated accordingly.

Reading a field from the map:

```java
Optional<Map<String, Object>> person = neo4jClient
        .query("MATCH (p:Person {personId: $id}) RETURN p.name AS name")
        .bind(personId).to("id")
        .fetch()
        .one();

String name = person
        .map(row -> (String) row.get("name"))
        .orElse(null);
```

Values in the map are Java types converted by the Neo4j Driver from record values. Check data types and potential nullability before casting in queries with `OPTIONAL MATCH` or optional properties.

## 3. one(): Expecting At Most One Record

`one()` fits when a query is designed to return no more than one record, such as looking up by a unique key or computing an aggregate value. Its imperative return type is `Optional<T>`:

```java
Optional<Map<String, Object>> person = neo4jClient
        .query("""
            MATCH (p:Person {personId: $personId})
            RETURN p.personId AS personId, p.name AS name
            """)
        .bind(personId).to("personId")
        .fetch()
        .one();
```

Conventions of `one()`:

- Zero records: returns `Optional.empty()`.
- Exactly one record: returns `Optional.of(record)`.
- More than one record: throws a result size exception, typically represented by `IncorrectResultSizeDataAccessException`.

Thus, `one()` does not mean "just pick any single record". It verifies that the query result conforms to the single-record expectation. This makes it useful for catching queries assumed to be unique that actually match multiple nodes or relationships.

### Using one() with Aggregations

A `count()` query without grouping typically returns one record even when no nodes match:

```java
long count = neo4jClient
        .query("MATCH (p:Person {city: $city}) RETURN count(p) AS total")
        .bind(city).to("city")
        .fetchAs(Long.class)
        .mappedBy((typeSystem, record) -> record.get("total").asLong())
        .one()
        .orElse(0L);
```

Here, `count(p)` returns one numeric value, such as `0`, so `one()` is appropriate. Distinguish between "no record returned" and "one record with value 0": they are two different situations.

Do not add `LIMIT 1` merely to prevent `one()` from throwing an error when a query is supposed to be unique. Doing so hides duplicate data or overly loose `MATCH` conditions. If the business logic requires a unique node, protect the key with a uniqueness constraint and keep `one()` to enforce cardinality.

## 4. first(): Retrieving the First Record If Present

`first()` fits when a query may return multiple records but the use case only needs the first one. Its imperative return type is also `Optional<T>`:

```java
Optional<Map<String, Object>> newestOrder = neo4jClient
        .query("""
            MATCH (o:PurchaseOrder {customerId: $customerId})
            RETURN o.orderId AS orderId,
                   o.createdAt AS createdAt
            ORDER BY o.createdAt DESC, o.orderId ASC
            """)
        .bind(customerId).to("customerId")
        .fetch()
        .first();
```

Conventions of `first()`:

- Zero records: returns `Optional.empty()`.
- One or more records: returns the first record.
- Remaining records are not included in the returned result.

Always use `ORDER BY` when "first" carries business meaning such as newest, cheapest, or highest priority. Without explicit ordering, Neo4j does not guarantee which record comes first across executions.

When you want to limit the number of records produced and returned by the query itself, you can add `LIMIT 1`:

```cypher
MATCH (o:PurchaseOrder {customerId: $customerId})
RETURN o.orderId AS orderId, o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.orderId ASC
LIMIT 1
```

`first()` picks the first record of the result; `LIMIT 1` caps the result set inside Cypher. For queries that could generate many records, limiting in Cypher clearly states the intended result scope and helps control database work.

## 5. all(): Retrieving All Records

`all()` is used when the application genuinely needs all results from the query:

```java
Collection<Map<String, Object>> activePeople = neo4jClient
        .query("""
            MATCH (p:Person {active: true})
            RETURN p.personId AS personId, p.name AS name
            ORDER BY p.name
            """)
        .fetch()
        .all();
```

With the imperative client, `all()` returns a `Collection<T>`. The collection holds every record returned by the query. If the result set is large, keeping the entire collection in memory can increase heap usage and processing time.

To control result volume, consider:

1. Filtering with selective conditions.
2. Returning only the fields needed in `RETURN`.
3. Using `ORDER BY` with `SKIP`/`LIMIT` or an appropriate pagination strategy.
4. Processing in batches instead of pulling an entire graph into one large collection.
5. Measuring execution time and data volume with `PROFILE` and application metrics.

Do not use `all()` just to "read safely". If the use case expects a single result, use `one()`; if it only needs the leading result, use `first()`.

## 6. Comparing one(), first(), and all()

| Method | Expected record count | Imperative return type | Behavior with multiple records |
|---|---|---|---|
| `one()` | At most one record | `Optional<T>` | Throws a result size error |
| `first()` | First record if present | `Optional<T>` | Returns only the first record |
| `all()` | Unbounded by contract | `Collection<T>` | Returns all records |

For example, if the same query returns 3 people:

- `one()` throws an error because there is more than one record.
- `first()` returns the person in the first row of the result.
- `all()` returns all 3 people.

If the query returns zero records, both `one()` and `first()` return `Optional.empty()`, while `all()` returns an empty collection.

## 7. fetchAs(): Mapping Each Record to a Java Type

When you prefer not to work with `Map<String, Object>`, use `fetchAs(Target.class)` and supply a mapper via `mappedBy(...)`:

```java
public record PersonSummary(String personId, String name, Boolean active) {
}
```

```java
Optional<PersonSummary> person = neo4jClient
        .query("""
            MATCH (p:Person {personId: $personId})
            RETURN p.personId AS personId,
                   p.name AS name,
                   p.active AS active
            """)
        .bind(personId).to("personId")
        .fetchAs(PersonSummary.class)
        .mappedBy((typeSystem, record) -> {
            var activeValue = record.get("active");
            Boolean active = activeValue.isNull()
                    ? null
                    : activeValue.asBoolean();

            return new PersonSummary(
                    record.get("personId").asString(),
                    record.get("name").asString(),
                    active);
        })
        .one();
```

The mapper is called for each record. After specifying the Java type, you must still choose the appropriate terminal operation: `one()`, `first()`, or `all()`. `fetchAs()` decides how each record is mapped; it does not decide how many records to retrieve.

## 8. run(): Executing When No Records Are Needed

If Cypher only writes or deletes data and has no `RETURN` clause, use `run()` instead of `fetch()`:

```java
import org.neo4j.driver.summary.ResultSummary;

ResultSummary summary = neo4jClient
        .query("""
            MATCH (p:Person {personId: $personId})
            SET p.active = false,
                p.updatedAt = datetime()
            """)
        .bind(personId).to("personId")
        .run();

long nodesCreated = summary.counters().nodesCreated();
long propertiesSet = summary.counters().propertiesSet();
```

`run()` executes the query and returns the Neo4j Driver's `ResultSummary`, including counters such as nodes or relationships created/deleted and properties set. It fits when no record mapping is needed. If the query has a `RETURN` clause and you need to read results, use `fetch()` or `fetchAs(...)`.

## 9. Rules for Choosing a Terminal Operation

Before terminating a `Neo4jClient` query, determine the cardinality contract:

| Use case question | Choice |
|---|---|
| Must the query return at most one record and detect duplicates? | `one()` |
| Can there be multiple records, but only the first by business order is needed? | `first()` and `ORDER BY` |
| Are all matching records needed? | `all()` |
| Is it only a write command where summary counters suffice? | `run()` |

For example, finding a product by unique SKU should use `one()` backed by a uniqueness constraint on SKU. Fetching a customer's newest order should use `first()` ordered descending by timestamp with a stable tie-breaker. Exporting products within a scope should use `all()` or batched pagination. A status update statement returning no records should use `run()`.

## 10. Imperative and Reactive Neo4jClient

SDN provides two separate clients:

- `Neo4jClient` for imperative flows.
- `ReactiveNeo4jClient` for reactive flows.

Both clients share a similar API vocabulary but have incompatible return types. With the imperative client, `one()` and `first()` return `Optional<T>`, and `all()` returns `Collection<T>`. With the reactive client, the corresponding operations return publishers such as `Mono<T>` or `Flux<T>`.

A reactive query only executes when its publisher is subscribed to. Therefore, constructing a `Flux` or `Mono` does not mean the query has executed. A publisher should also not be subscribed to arbitrarily multiple times if the business flow expects a single execution.

Do not mix imperative `Neo4jClient` with reactive repositories/clients in the same flow merely by adapting return types. Choose a synchronous or reactive model consistent with your application stack and transaction manager.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `one()` on a query that can return multiple rows | Throws a result size error | Use `all()` or `first()` depending on business requirements |
| Using `first()` without `ORDER BY` | Unstable first record | Specify an explicit order and add a tie-breaker when needed |
| Adding `LIMIT 1` to hide duplicate data errors from `one()` | Uniqueness violations go undetected | Keep `one()` and enforce uniqueness with a constraint |
| Using `all()` for very large result sets | High application memory usage | Filter, limit, or process in batches |
| Using `fetch()` for statements returning no records | Fails to express execution intent cleanly | Use `run()` and inspect `ResultSummary` |
| Confusing `fetchAs()` with row limiting | Can still return multiple records | Also select `one()`, `first()`, or `all()` |
| Reading a nonexistent alias from Map/Record | Errors or unexpected null values | Keep `RETURN` aliases in sync with mapping code |
| Calling `asBoolean()` or `asLong()` on null values | Runtime conversion error | Check `Value.isNull()` first |
| Assuming a reactive query runs when the publisher is created | No database operation occurs | Subscribe once at the publisher's consumption point |

## 12. Hands-On Exercise

Create some `Person` nodes:

```cypher
CREATE
  (:Person {personId: 'P-01', name: 'Lan', city: 'Da Nang', active: true}),
  (:Person {personId: 'P-02', name: 'Minh', city: 'Da Nang', active: true}),
  (:Person {personId: 'P-03', name: 'Hoa', city: 'Hue', active: false});
```

Complete the tasks:

1. Use `fetch().one()` to find a person by `personId` and test the not-found case.
2. Remove the identifier filter so the query returns multiple records; observe the error when using `one()`.
3. Use `fetch().first()` with `ORDER BY name` to fetch the first person alphabetically.
4. Use `fetch().all()` to retrieve all active people and count the elements in the collection.
5. Use `fetchAs(PersonSummary.class).mappedBy(...)` to map records to a DTO.
6. Execute a `SET` query without `RETURN` using `run()` and inspect `ResultSummary.counters()`.
7. Compare results when the query returns zero records, one record, and multiple records.

After the exercise, be able to explain why `one()` detects duplicate results, why `first()` needs deterministic ordering, when `all()` can consume significant memory, and when to use `run()`.

## Conclusion

With the imperative `Neo4jClient`, `fetch()` retrieves records as maps, while `fetchAs(...).mappedBy(...)` maps each record to a Java type. `one()` requires at most one record and errors if more than one is returned; `first()` returns the first record if present; `all()` returns all records; `run()` executes a statement without returning records and returns a summary. Choose the terminal operation based on your use case's cardinality contract, use `ORDER BY` when the first record must be deterministic, and bound data volume when fetching large collections.