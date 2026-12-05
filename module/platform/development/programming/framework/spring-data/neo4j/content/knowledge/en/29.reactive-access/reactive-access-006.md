# Custom Queries with ReactiveNeo4jClient

`ReactiveNeo4jClient` lets you send custom Cypher queries to Neo4j and process results as `Mono` or `Flux`. This API fits when queries require graph patterns, aggregations, relationship operations, or result shapes that standard repository methods struggle to express. The client provides parameter binding, mapping each `Record` to a DTO, and participation in Spring-managed reactive transactions.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer through node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, and `ACTED_IN` to find actors, aggregate movie counts, update relationships, and combine multiple queries inside a single reactive transaction.

## 1. When to Use ReactiveNeo4jClient?

Spring Data Neo4j offers multiple data access layers:

| API | Best Suited When |
|---|---|
| `ReactiveNeo4jRepository` | Entity-based CRUD, derived queries, and well-structured repository queries |
| `ReactiveNeo4jTemplate` | General entity operations using mapping metadata and fluent APIs |
| `ReactiveNeo4jClient` | Writing custom Cypher, binding parameters, and mapping results as needed |
| Neo4j Java Driver reactive API directly | Low-level control required; you actively manage transaction integration and resources |

`ReactiveNeo4jClient` is a thin client layer over the Neo4j Java Driver. It preserves a fluent syntax close to the imperative `Neo4jClient` while returning reactive publishers. The client does not automatically turn every Cypher result into a `@Node` entity; when a query returns a DTO or custom structure, you map the results explicitly.

The imperative and reactive clients share similar method names but have incompatible API types. Do not assign `Mono`/`Flux` results to `Optional`/`List` variables as you would with the synchronous `Neo4jClient`.

## 2. Injecting ReactiveNeo4jClient from Spring

In a Spring Boot application with Spring Data Neo4j and Project Reactor on the classpath, reactive repositories/template configuration can be auto-configured. Inject the Spring-managed `ReactiveNeo4jClient` instead of creating a driver or client in each service:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Service;

@Service
public class MovieQueryService {

    private final ReactiveNeo4jClient neo4jClient;

    public MovieQueryService(ReactiveNeo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }
}
```

If configuring SDN manually without Spring Boot, you can use `AbstractReactiveNeo4jConfig` and `@EnableReactiveNeo4jRepositories` to register the reactive infrastructure. Use the same `Driver` managed by that configuration.

### 2.1. Configuring ReactiveNeo4jTransactionManager

Reactive repositories and the template can be configured when Reactor is present, but Spring Boot does not automatically create a `ReactiveTransactionManager` for Neo4j. If you need `@Transactional` for reactive flows, declare a `ReactiveNeo4jTransactionManager`:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ReactiveNeo4jTransactionConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider) {
        return new ReactiveNeo4jTransactionManager(
            driver,
            databaseSelectionProvider
        );
    }
}
```

The transaction manager and client must use the same `Driver` configuration and agree on database selection. If the starter or SDN configuration already provides the appropriate client, use that bean; do not create a standalone `Driver` solely for the client.

This note is based on current Spring Boot documentation: Boot can auto-configure reactive repositories/template when Reactor is present, but requires the application to declare a reactive transaction manager. For projects using a different Spring Boot or SDN version, verify against the documentation matching your project's dependency management before adding beans to avoid duplicate configuration.

In non-Boot Spring configurations, enable transaction annotation management in the configuration alongside the reactive repository infrastructure. When an application has multiple transaction managers, explicitly specify the reactive Neo4j bean on `@Transactional` via the `transactionManager` attribute.

## 3. Structure of a Reactive Query

A query typically flows through these steps:

1. `query(...)`: declares the Cypher as a `String` or `Supplier<String>`.
2. `in(...)`: optionally selects the target database.
3. `bind(...).to(...)` or `bindAll(...)`: binds values to named parameters.
4. `fetch()` or `fetchAs(...)`: chooses how results are read and mapped.
5. `all()`, `first()`, `one()`, or `run()`: produces the final result publisher.

Example retrieving a list of movies by release year:

```java
import java.util.Map;
import reactor.core.publisher.Flux;

public Flux<Map<String, Object>> findMoviesReleasedSince(int year) {
    return neo4jClient.query("""
            MATCH (m:Movie)
            WHERE m.released >= $year
            RETURN m.movieId AS movieId,
                   m.title AS title,
                   m.released AS released
            ORDER BY released DESC, title ASC
            """)
        .bind(year).to("year")
        .fetch()
        .all();
}
```

`fetch().all()` returns `Flux<Map<String, Object>>`. Each map corresponds to one Cypher row; map keys match the aliases in `RETURN`. The method returns the publisher to the caller without subscribing itself.

## 4. Choosing one(), first(), all(), or run()

The reactive client provides different terminal operations:

| Method | Return Type | Semantics |
|---|---|---|
| `one()` | `Mono<T>` | Requires at most one row; emits an error if more than one row exists. Completes empty if no rows |
| `first()` | `Mono<T>` | Takes the first row if present; completes empty if no rows |
| `all()` | `Flux<T>` | Emits all result rows sequentially |
| `run()` | `Mono<ResultSummary>` | Executes the query without mapping rows; returns the driver's summary and counters |

Example finding one person by ID:

```java
public Mono<Map<String, Object>> findPerson(String personId) {
    return neo4jClient.query("""
            MATCH (p:Person {personId: $personId})
            RETURN p.personId AS personId, p.name AS name
            """)
        .bind(personId).to("personId")
        .fetch()
        .one();
}
```

Only use `one()` when the query condition guarantees at most one row, such as `personId` backed by a uniqueness constraint. If a query can return multiple rows and business logic only wants one result, use `first()` together with `ORDER BY` to make the selection deterministic.

Example updating a relationship without reading rows:

```java
public Mono<ResultSummary> addActingCredit(
        String personId,
        String movieId) {
    return neo4jClient.query("""
            MATCH (p:Person {personId: $personId})
            MATCH (m:Movie {movieId: $movieId})
            MERGE (p)-[:ACTED_IN]->(m)
            """)
        .bind(personId).to("personId")
        .bind(movieId).to("movieId")
        .run();
}
```

The publisher returned by `run()` can be used to read how many nodes or relationships were created:

```java
public Mono<Long> addCreditAndCountChanges(String personId, String movieId) {
    return addActingCredit(personId, movieId)
        .map(summary -> summary.counters().relationshipsCreated());
}
```

When using `MERGE` on relationships, clearly identify the keys and uniqueness of both graph endpoints; `MERGE` does not automatically create uniqueness constraints for all business data.

## 5. Binding Parameters with bind() and bindAll()

Cypher should use named parameters instead of concatenating input directly into query strings:

```java
return neo4jClient.query("""
        MATCH (p:Person)
        WHERE toLower(p.name) CONTAINS toLower($fragment)
          AND p.born >= $minBorn
        RETURN p.personId AS personId, p.name AS name
        ORDER BY p.name
        """)
    .bind(fragment).to("fragment")
    .bind(minBorn).to("minBorn")
    .fetch()
    .all();
```

When there are multiple parameters, you can pass a map:

```java
Map<String, Object> parameters = Map.of(
    "fragment", fragment,
    "minBorn", minBorn
);

return neo4jClient.query("""
        MATCH (p:Person)
        WHERE toLower(p.name) CONTAINS toLower($fragment)
          AND p.born >= $minBorn
        RETURN p.personId AS personId, p.name AS name
        ORDER BY p.name
        """)
    .bindAll(parameters)
    .fetch()
    .all();
```

Simple types understood by the Neo4j Java Driver can be bound directly. For complex Java objects, convert the object into a map of supported properties using a binder function; do not assume the driver automatically serializes arbitrary domain objects.

The client does not automatically validate at assembly time that every placeholder is bound or that no extra parameters exist; the driver reports errors at execution time. Keep placeholder names in Cypher consistent with the names passed to `.to(...)` or the map keys.

`Map.of(...)` only works when all values are non-`null`. If an optional filter needs to bind `null`, construct a `HashMap` or equivalent mutable map and pass it via `bindAll(...)`.

### 5.1. Labels, Properties, and Cypher Keywords Cannot Be Bound

Cypher parameters are for values, such as `$personId`, `$year`, or `$title`. You cannot use parameters to substitute label names, property names, relationship types, or keywords like `ASC`/`DESC`.

If a query must sort by a user-selected field, map that selection through a whitelist:

```java
String orderBy = switch (sortField) {
    case "released" -> "m.released";
    case "title" -> "m.title";
    default -> "m.title";
};

String direction = descending ? "DESC" : "ASC";
String cypher = "MATCH (m:Movie) RETURN m ORDER BY "
        + orderBy + " " + direction;

return neo4jClient.query(cypher)
    .fetch()
    .all();
```

This example illustrates selecting identifiers from a whitelist; results are returned as maps. In a real application, encapsulate the whitelist in a dedicated helper and consider mapping results to a DTO. Never concatenate unvalidated `sortField`, `direction`, labels, or relationship types from requests directly into Cypher.

## 6. Mapping Results to a DTO with fetchAs()

If a query returns aggregate statistics or a custom subset of fields, use a DTO instead of trying to map an incomplete entity graph.

Java record DTO:

```java
public record MovieSummary(
        String movieId,
        String title,
        Integer released,
        long actorCount) {
}
```

Query and mapping:

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.types.TypeSystem;
import reactor.core.publisher.Flux;

public Flux<MovieSummary> findMovieSummaries() {
    return neo4jClient.query("""
            MATCH (m:Movie)
            OPTIONAL MATCH (p:Person)-[:ACTED_IN]->(m)
            RETURN m.movieId AS movieId,
                   m.title AS title,
                   m.released AS released,
                   count(DISTINCT p) AS actorCount
            ORDER BY released DESC, title ASC
            """)
        .fetchAs(MovieSummary.class)
        .mappedBy((TypeSystem typeSystem, Record record) ->
            new MovieSummary(
                record.get("movieId").asString(),
                record.get("title").asString(),
                record.get("released").isNull()
                    ? null
                    : record.get("released").asInt(),
                record.get("actorCount").asLong()
            )
        )
        .all();
}
```

`fetchAs(MovieSummary.class)` declares the target type; `mappedBy(...)` receives `TypeSystem` and a `Record` for each row. The mapping function reads aliases from `RETURN` and constructs the DTO. Cypher's `count()` returns a 64-bit integer, so `actorCount` uses `long` and is read via `asLong()`.

If a property can be `null`, check `Value.isNull()` before calling `asString()`, `asInt()`, or `asLong()`. If the query renames aliases, the mapping callback must be updated accordingly. Java records require Java 16 or later; you can substitute a DTO class with an appropriate constructor.

## 7. When You Need to Map a Node or Relationship

When `RETURN` returns a node, relationship, or path, `Record` contains the corresponding driver values. You can use `fetchAs(...)` with manual mapping, or retrieve an existing mapping function from `Neo4jMappingContext` if the node already has entity mapping.

Example query returning node `m`:

```cypher
MATCH (m:Movie {movieId: $movieId})
RETURN m AS movie;
```

If you only need a DTO, read properties directly from `record.get("movie")`. If you need to map the node using SDN metadata, inject `Neo4jMappingContext`, obtain the mapping function for `Movie`, and apply it to the corresponding `MapAccessor`. This is helpful when a custom query combines extra non-entity data while still needing to convert one node into a mapped entity.

Do not assume every `Record` is an entity. `RETURN p.name` returns a scalar; `RETURN p, m` returns two graph values per row; `RETURN p, collect(m) AS movies` returns a node alongside a collection. Always verify the shape of `RETURN` before writing the mapper.

## 8. Executing Writes and Reading Summaries with run()

For `CREATE`, `MERGE`, `SET`, or `DELETE` when you do not need to read result rows, use `run()`:

```java
public Mono<Long> deleteActingCredits(String personId) {
    return neo4jClient.query("""
            MATCH (p:Person {personId: $personId})-[r:ACTED_IN]->(:Movie)
            DELETE r
            """)
        .bind(personId).to("personId")
        .run()
        .map(summary -> summary.counters().relationshipsDeleted());
}
```

`ResultSummary` provides counters such as the number of nodes, relationships, or properties created/deleted/updated along with execution metadata. Use the summary to return an appropriate result for your use case without running an extra count query if counters already meet the need.

The relationship deletion in the example only deletes `ACTED_IN` edges from that person to movies; `Person` and `Movie` nodes remain. Replacing it with `DETACH DELETE p` would have a very different scope of impact. Always verify exactly which graph elements a Cypher statement modifies.

## 9. ReactiveNeo4jClient Only Runs When Subscribed To

The most important difference compared to the imperative `Neo4jClient` is when execution happens:

- Calling `query()`, `bind()`, and `fetch()` builds a publisher description.
- The database is only accessed when the publisher is subscribed to.
- `Flux` emits multiple rows according to downstream demand; `Mono` emits at most one value.
- Publishers produced by the reactive client are designed for single subscription; do not store and reuse the same publisher as a materialized result.

Example service returning a publisher:

```java
public Flux<MovieSummary> listSummaries() {
    return findMovieSummaries();
}
```

In a WebFlux controller, you can return `Flux` or `Mono` directly; the framework subscribes to write the response. In tests, use `StepVerifier` to subscribe and assert results.

Do not call `.subscribe()` inside a service just to "trigger" the query. Subscribing manually detaches execution from the caller: errors are hard to propagate back to the controller, reactive transactions may fail to cover the work, and the caller cannot coordinate backpressure or cancellation.

Do not call `.block()` on a reactive request path. `block()` turns the operation synchronous and can block the event-loop thread. If an application requires a synchronous API, use the imperative stack intentionally instead of mixing both models in the same flow.

## 10. Combining Multiple Queries in a Reactive Transaction

`ReactiveNeo4jClient` integrates with Spring's reactive transactions. When a service method returns `Mono` or `Flux` and is annotated with `@Transactional`, the transaction is bound to the publisher's Reactor context. Client operations in the same reactive chain can participate in the same transaction provided the client and transaction manager share the same `Driver`/database selection.

Example renaming a person and writing an audit record within one transaction:

```java
public record PersonName(String personId, String name) {
}

@Service
public class PersonCommandService {

    private final ReactiveNeo4jClient neo4jClient;

    public PersonCommandService(ReactiveNeo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public Mono<PersonName> renameAndAudit(
            String personId,
            String newName) {

        return neo4jClient.query("""
                MATCH (p:Person {personId: $personId})
                SET p.name = $newName
                RETURN p.personId AS personId, p.name AS name
                """)
            .bind(personId).to("personId")
            .bind(newName).to("newName")
            .fetchAs(PersonName.class)
            .mappedBy((typeSystem, record) -> new PersonName(
                record.get("personId").asString(),
                record.get("name").asString()
            ))
            .one()
            .flatMap(updated -> neo4jClient.query("""
                    MATCH (p:Person {personId: $personId})
                    CREATE (event:AuditEvent {
                        eventType: 'PERSON_RENAMED',
                        createdAt: datetime(),
                        newName: $newName
                    })
                    CREATE (event)-[:ABOUT]->(p)
                    """)
                .bind(personId).to("personId")
                .bind(newName).to("newName")
                .run()
                .thenReturn(updated));
    }
}
```

Both queries belong to the same reactive chain. If the audit query emits an error, the error propagates down the publisher and the reactive transaction can roll back the person rename. If the first query finds no `Person`, `one()` completes empty; `flatMap` does not run the audit creation step.

Conditions for transactions to work properly:

- A `ReactiveNeo4jTransactionManager` is configured.
- `ReactiveNeo4jClient` uses the same `Driver` and matching database selection.
- The method invocation passes through the Spring transaction proxy.
- The publisher is returned to the caller and subscribed to within the managed invocation scope.
- Database operations are not detached into an independent subscription inside the method.

If the application has multiple transaction managers, explicitly specify the reactive Neo4j bean:

```java
@Transactional(transactionManager = "reactiveTransactionManager")
public Mono<PersonName> renameAndAudit(String personId, String newName) {
    // Reactive chain as in the example above.
}
```

The bean name must match the actual configuration. `@Transactional` on a method returning `void` does not achieve the same reactive semantics because Spring has no publisher to manage the transaction lifecycle.

## 11. Selecting a Database for a Query

The client uses the default database per SDN configuration. If you need to target a specific database, call `.in("databaseName")` after `query(...)`:

```java
Flux<Map<String, Object>> actors = neo4jClient
    .query("MATCH (p:Person) RETURN p.name AS name ORDER BY name")
    .in("movies")
    .fetch()
    .all();
```

Inside a managed transaction, the query's database selection must be consistent with the database chosen by the transaction manager. If the application uses a tenant-based `ReactiveDatabaseSelectionProvider`, share the same provider between the client and transaction manager. Do not switch to another database mid-transaction and expect queries to stay in the same transaction.

## 12. Building Dynamic Cypher Safely

The client accepts a `Supplier<String>` when you want deferred Cypher construction or use a query builder:

```java
return neo4jClient.query(() -> queryBuilder.build())
    .bindAll(parameters)
    .fetch()
    .all();
```

A `Supplier` only defers string construction; it does not make a query safe by itself. Data values must still be bound via parameters. If a query builder appends labels, relationship types, property names, or sort expressions, those fragments must come from application-controlled metadata or whitelists.

For optional filters, you can keep a single query and bind `null` for unused conditions:

```cypher
MATCH (p:Person)
WHERE ($namePart IS NULL OR toLower(p.name) CONTAINS toLower($namePart))
  AND ($born IS NULL OR p.born = $born)
RETURN p.personId AS personId, p.name AS name
ORDER BY p.name, p.personId;
```

If filters branch extensively or hinder query optimization, generate a small set of Cypher variants from an explicit whitelist and bind all values. Use `EXPLAIN` or `PROFILE` to inspect query plans against realistic data.

## 13. Backpressure, Limiting Results, and Memory

`Flux<T>` allows downstream to request data at its consumption pace. Nevertheless, calling `collectList()` materializes the entire result into a `List` in memory:

```java
Mono<List<MovieSummary>> allMovies = findMovieSummaries()
    .collectList();
```

Only use this when the result set is reasonably bounded. For large datasets:

- Add filter predicates and `LIMIT` in Cypher.
- Paginate with deterministic ordering, including a unique secondary key.
- Return `Flux` to process row-by-row instead of collecting everything.
- Avoid converting `Flux` into a `List` prematurely in repository/service layers.
- Monitor cancellation and ensure publishers are not subscribed to multiple times.

Backpressure does not replace database-side pagination. If a query still asks Neo4j to scan and sort millions of rows, emitting elements one-by-one downstream does not eliminate the database execution cost.

## 14. Error Handling in Reactive Queries

Errors from the driver or Cypher propagate as error signals in Reactor. You can translate errors in services using `onErrorMap`:

```java
public Mono<PersonName> rename(String personId, String newName) {
    return runRenameQuery(personId, newName)
        .onErrorMap(
            Neo4jException.class,
            ex -> new PersonGraphException("Cannot rename person", ex)
        );
}
```

If a transaction must roll back, do not swallow the error with `onErrorResume` and replace it with a fake success value. When a fallback must be returned, understand that turning an error signal into normal completion can cause the transaction to commit unless marked rollback-only.

For write operations, consider idempotency before using `retry`. Retrying can re-execute a query after network errors or transient failures. `MERGE` on business keys, uniqueness constraints, and idempotent command design reduce the risk of duplicate data; do not blindly retry a `CREATE` statement lacking an identifying key.

## 15. Delegating to the Reactive Driver Runner

When the fluent API is not sufficient and you need lower-level reactive driver access, `ReactiveNeo4jClient` provides `delegateTo(...)`. The callback receives a `ReactiveQueryRunner` and returns a `Mono`:

```java
public Mono<Long> countPeople() {
    return neo4jClient.delegateTo(runner ->
        Flux.from(runner.run(
                "MATCH (p:Person) RETURN count(p) AS total")
            .records())
            .map(record -> record.get("total").asLong())
            .single()
    ).run();
}
```

This snippet requires importing `reactor.core.publisher.Flux`. This is a lower-level API; the callback must follow Reactive Streams semantics and must not block. For most use cases, `query(...).fetch()` or `fetchAs(...).mappedBy(...)` is cleaner and sufficient. Only use `delegateTo` when you need driver capabilities not exposed via the fluent API.

## 16. Testing with StepVerifier

Because queries only execute upon subscription, reactive tests should use `StepVerifier`:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import reactor.test.StepVerifier;

@SpringBootTest
class MovieQueryServiceTest {

    @Autowired
    MovieQueryService movieQueryService;

    @Test
    void shouldReturnMovieSummaries() {
        // Assumes the fixture has created at least one Movie in the test database.
        StepVerifier.create(movieQueryService.findMovieSummaries())
            .expectNextMatches(summary ->
                summary.title() != null && summary.actorCount() >= 0
            )
            .thenConsumeWhile(summary -> true)
            .verifyComplete();
    }
}
```

With deterministic fixture data, assert the exact row count and contents rather than only checking a broad condition. You can use `expectNext(...)`, `expectNextCount(...)`, `expectError(...)`, or `verifyComplete()` to verify the corresponding scenarios.

When testing transactions, create a service method combining multiple write queries, intentionally emit an error signal after the first step, and verify with a fresh query that data rolled back. Do not call `.subscribe()` inside the method under test because tests need to control subscription and observe outcomes.

## 17. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Using imperative `Neo4jClient` in a reactive flow | Calls database synchronously and can block threads | Use `ReactiveNeo4jClient` |
| Calling `.subscribe()` inside a service | Detaches query from caller lifecycle and transaction | Return `Mono`/`Flux` to upper layers |
| Calling `.block()` on the event loop | Blocks reactive processing threads | Keep publishers across the application |
| Assuming queries run immediately on `query()` | Ignores publisher laziness | Treat queries as executing only upon subscription |
| Using `one()` for multi-row queries | Emits an error when more than one row exists | Use `all()` or `first()` with `ORDER BY` |
| Using `first()` without `ORDER BY` | Selected row is non-deterministic | Order explicitly and include a tie-breaker |
| Forgetting to bind a placeholder | Driver reports missing parameter at runtime | Match `$name` with `.to("name")` or `bindAll` |
| Using parameters for labels/properties | Cypher does not substitute identifiers via parameters | Pick identifiers from a whitelist and bind values |
| Returning DTOs via default `fetch()` | Receives maps instead of the expected DTO | Use `fetchAs(...).mappedBy(...)` |
| Reading nullable `Value` directly with `asString()` | Runtime conversion error | Check `isNull()` first |
| `@Transactional` without `ReactiveNeo4jTransactionManager` | No matching reactive transaction manager | Declare the manager bean sharing the same `Driver` |
| Client and manager use different database selection | Query does not belong to intended transaction/database | Share the same provider and select the same database |
| Calling `collectList()` on large results | Memory grows with full result set | Use `Flux`, filters, and `LIMIT` in Cypher |
| Retrying non-idempotent `CREATE` statements | Can create duplicate data | Design `MERGE` with keys and uniqueness constraints |

## 18. Checklist Before Using ReactiveNeo4jClient

- Inject the Spring-managed `ReactiveNeo4jClient`.
- If using `@Transactional`, configure `ReactiveNeo4jTransactionManager` with the same `Driver` and database selection.
- Write Cypher with named parameters and bind all input values.
- Never concatenate input directly into labels, properties, relationship types, or sort expressions.
- Choose `one()`, `first()`, `all()`, or `run()` based on result shape.
- Add `ORDER BY` when result ordering affects business logic.
- Use `fetchAs(...).mappedBy(...)` for DTOs or custom mappings.
- Check nullability and data types for every `Value`.
- Return publishers; do not manually subscribe or block inside services.
- Keep queries belonging to one transaction within the same reactive chain.
- Do not swallow error signals when rollback is required.
- Limit results in the database and avoid `collectList()` on large datasets.
- Test with `StepVerifier`, covering success, empty results, and error/rollback cases.

## 19. Hands-On Exercises

1. Write a query finding `Movie` nodes by release year and returning `Flux<Map<String, Object>>` using `fetch().all()`.
2. Write a query finding one `Person` by `personId`; explain when to use `one()` versus `first()`.
3. Define `MovieSummary` as a Java record and map `count(DISTINCT p)` results via `fetchAs().mappedBy()`.
4. Write a `MERGE` statement creating an `ACTED_IN` relationship and read the created relationship count from `ResultSummary`.
5. Write a query with optional filters `namePart` and `born`; bind `null` for unused conditions.
6. Write a `@Transactional` service method that renames a `Person` and creates an `AuditEvent` with a second query; chain both operations using `flatMap`.
7. Intentionally emit an error after the first query and verify in an integration test that the reactive transaction rolls back.
8. Write a query selecting a database with `.in(...)` and explain why database selection must match the transaction manager.
9. Write a query returning multiple rows, process them sequentially with `Flux`, and compare against `collectList()`.
10. Build a query builder supporting dynamic sort fields; allow only whitelisted fields and bind all remaining values.
11. Use `StepVerifier` to verify successful results, empty publishers, and error signals.
12. Use `delegateTo()` to read `count(p)` via the reactive driver runner; explain why the callback must not block.

Upon completion, you should know how to build custom queries with `ReactiveNeo4jClient`, bind parameters safely, select terminal operations, map `Record`s to DTOs, and combine multiple queries within a reactive transaction. Most importantly, keep publishers inside the same reactive flow so subscription, backpressure, errors, and transactions remain managed end-to-end.

## References

- [Spring Data Neo4j — Neo4jClient and ReactiveNeo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j — ReactiveNeo4jClient API 8.1.2](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.html)
- [Spring Data Neo4j — ReactiveNeo4jClient.RecordFetchSpec API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.RecordFetchSpec.html)
- [Spring Data Neo4j — FAQ and reactive configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Boot — Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/)
