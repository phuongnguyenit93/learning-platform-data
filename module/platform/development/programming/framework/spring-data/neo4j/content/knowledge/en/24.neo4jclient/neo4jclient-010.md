# Delegating Driver Operations When Low-Level Access Is Needed

`Neo4jClient` provides a fluent API to write Cypher, bind parameters, and map results. Most application queries can use this API directly. However, a use case sometimes needs finer control over how statements are executed, reading `Record` instances, retrieving `ResultSummary`, or performing multiple Driver operations inside a single callback. In those cases, `Neo4jClient.delegateTo(...)` lets you delegate database interaction to the Neo4j Java Driver through a Spring-managed query runner.

The key point is that the delegated runner can participate in the active Spring transaction. If you open a new session or transaction manually using `Driver` inside a `@Transactional` method, that operation may run outside the Spring-managed transaction. Therefore, when you need low-level API access while preserving transaction integration, prefer the runner provided by `Neo4jClient`.

## 1. When Is Low-Level Access Needed?

`Neo4jClient.query(...).fetch()` and `fetchAs(...).mappedBy(...)` already satisfy most read and write needs. Only consider delegation when you need a specific capability that the fluent API does not express conveniently, such as:

- Making multiple `runner.run(...)` calls within the same callback.
- Reading `Record` directly and calling Neo4j Java Driver methods.
- Retrieving `ResultSummary` and counters from write operations.
- Leveraging an API that expects a `QueryRunner` or `ReactiveQueryRunner`, such as an internal utility or Cypher-DSL integration.
- Explicitly controlling result consumption and data conversion at the Driver level.

Do not use `delegateTo` merely to run a simple `MATCH`, bind a few parameters, or map a DTO. For those cases, `Neo4jClient`'s `query`, `bind`, `fetchAs`, and `run` APIs are much easier to read.

## 2. How Does delegateTo() Work?

With the imperative `Neo4jClient`, `delegateTo(...)` accepts a callback that uses a `QueryRunner`. The callback returns `Optional<T>`, and then `.run()` executes the delegation and returns the result:

```java
Optional<Long> count = neo4jClient
        .delegateTo(runner -> {
            long total = runner
                    .run("MATCH (n) RETURN count(n) AS total")
                    .single()
                    .get("total")
                    .asLong();

            return Optional.of(total);
        })
        .run();
```

Elements in the example:

- `delegateTo(...)` hands query execution control over to the callback.
- `runner` is the query runner supplied by Neo4jClient; it is compatible with the Neo4j Java Driver's low-level query API.
- `runner.run(...)` executes Cypher and returns a Driver result.
- `single()` reads one record and requires the result to contain exactly one record.
- `Optional.of(total)` returns the result to the outer caller.
- `.run()` finally triggers the callback and returns `Optional<Long>`.

In Spring Data Neo4j 8.1, the callback type is declared using `QueryRunner` from the `org.neo4j.driver` package. Some reference materials use the name `StatementRunner` to describe the runner. Always verify the API signature against the exact SDN version your project uses.

## 3. Reading Records and Binding Parameters with the Driver API

Inside the callback, use `QueryRunner.run(...)` overloads to pass Cypher along with a parameter map. This still keeps data separate from the statement and avoids string concatenation:

```java
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Repository;
import org.springframework.data.neo4j.core.Neo4jClient;

@Repository
public class PersonDriverReader {

    private final Neo4jClient neo4jClient;

    public PersonDriverReader(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<PersonSummary> findByEmail(String email) {
        return neo4jClient.delegateTo(runner -> {
            var result = runner.run("""
                    MATCH (p:Person {email: $email})
                    RETURN p.personId AS personId,
                           p.name AS name
                    """, Map.of("email", email));

            var records = result.list();
            if (records.isEmpty()) {
                return Optional.empty();
            }
            if (records.size() > 1) {
                throw new IllegalStateException("Email must identify one person");
            }

            var record = records.get(0);
            return Optional.of(new PersonSummary(
                    record.get("personId").asString(),
                    record.get("name").asString()));
        }).run();
    }
}
```

Result DTO:

```java
public record PersonSummary(String personId, String name) {
}
```

`single()` fits when the query condition is guaranteed to return exactly one record. If zero or more than one record is found, this operation throws an error per Driver semantics. When a result might not exist, use controlled reading like `list()` and handle empty lists, or use the result API suited to your Driver version.

`Map.of(...)` does not accept null keys or values. If a parameter can be null, use a `Map` that allows null values as accepted by the Driver and explicitly define what null means in Cypher.

## 4. Performing Multiple Operations in the Same Callback

One benefit of delegation is executing multiple statements via the same runner within one callback. For example, reading the node count and fetching the list of labels:

```java
import java.util.List;
import java.util.Optional;

public record GraphOverview(long nodeCount, List<String> labels) {
}
```

```java
public Optional<GraphOverview> readOverview() {
    return neo4jClient.delegateTo(runner -> {
        long nodeCount = runner
                .run("MATCH (n) RETURN count(n) AS total")
                .single()
                .get("total")
                .asLong();

        List<String> labels = runner
                .run("CALL db.labels() YIELD label RETURN label ORDER BY label")
                .list(record -> record.get("label").asString());

        return Optional.of(new GraphOverview(nodeCount, labels));
    }).run();
}
```

The callback returns an aggregated object built from two Driver results. Consume each `Result` immediately inside the callback via `single()`, `list(...)`, or `consume()`; do not return an unconsumed `Result` outside the callback to use after the delegation scope ends.

Keeping both operations in the same callback lets them share the runner provided for that interaction scope. If atomicity across multiple statements is required, invoke the delegation inside a configured Spring transaction and ensure the transaction manager and `Neo4jClient` share the same Driver.

## 5. Retrieving ResultSummary and Counters

For write statements without `RETURN`, you can read `ResultSummary` from the Driver result to see how many nodes, relationships, or properties were modified:

```java
import java.util.Map;
import java.util.Optional;

import org.neo4j.driver.summary.ResultSummary;

public Optional<Long> deactivatePerson(String personId) {
    return neo4jClient.delegateTo(runner -> {
        ResultSummary summary = runner.run("""
                MATCH (p:Person {personId: $personId})
                SET p.active = false,
                    p.updatedAt = datetime()
                """, Map.of("personId", personId))
                .consume();

        long propertiesSet = summary.counters().propertiesSet();
        return Optional.of(propertiesSet);
    }).run();
}
```

`consume()` consumes the result and returns the summary. `propertiesSet()` is the number of properties set by that statement; it does not necessarily equal the number of updated nodes because a single node can have multiple properties modified. If you need to know how many nodes were updated, design the query and counters accordingly, or return an explicit count from Cypher.

For queries with `RETURN`, read all results before inspecting the summary. For queries returning no records, `consume()` is a clean way to complete execution and retrieve execution statistics.

## 6. Selecting a Database When Delegating

By default, `delegateTo` uses the database configured in `Neo4jClient`. If you need to run against a different database, select the database before calling `.run()`:

```java
Optional<Long> count = neo4jClient
        .delegateTo(runner -> {
            long total = runner
                    .run("MATCH (n) RETURN count(n) AS total")
                    .single()
                    .get("total")
                    .asLong();
            return Optional.of(total);
        })
        .in("analytics")
        .run();
```

The database name must be a value trusted and accessible by the application. Do not take a database name directly from a request and pass it into `.in(...)` without checking an allowlist. If the application always targets a single database, let `Neo4jClient`'s configuration decide rather than passing the database repeatedly everywhere.

## 7. Preserving Spring Transactions When Using QueryRunner

`Neo4jClient` integrates with Spring's transaction management. The runner supplied to the callback is provided so that Driver operations can participate in the active transaction.

Example transactional service:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonMaintenanceService {

    private final Neo4jClient neo4jClient;

    public PersonMaintenanceService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public long archiveInactivePeople() {
        return neo4jClient.delegateTo(runner -> {
            var summary = runner.run("""
                    MATCH (p:Person {active: false})
                    SET p.status = 'ARCHIVED'
                    """).consume();

            return Optional.of(summary.counters().propertiesSet());
        }).run().orElse(0L);
    }
}
```

In this example, `@Transactional` opens a transaction at the service layer; delegation uses the runner supplied by `Neo4jClient` to execute within that transaction's scope. If an error causes the transaction to roll back, changes made within the transaction are rolled back as well.

The critical requirement is that `Neo4jClient` and `Neo4jTransactionManager` must share the same `Driver` instance. The Spring Boot starter usually provides aligned beans; if you configure the client or transaction manager manually, ensure they share the same Driver.

### Avoid Opening Sessions Manually Inside a Spring Transaction

The following code can create a separate session and transaction that do not automatically join the active Spring transaction:

```java
// Do not use this approach to join an active Spring transaction.
try (var session = driver.session()) {
    session.executeWrite(tx -> tx.run("MATCH (n) RETURN count(n)").consume());
}
```

If this runs inside a `@Transactional` method, the transaction opened directly from the Driver may commit or roll back independently. When you need low-level interaction inside a Spring transaction, use the runner provided by `Neo4jClient`'s `delegateTo` or `getQueryRunner()` according to your project's SDN API version.

## 8. ReactiveNeo4jClient and ReactiveQueryRunner

For reactive applications, use `ReactiveNeo4jClient.delegateTo(...)`. The callback receives a `ReactiveQueryRunner` and returns `Mono<T>`; do not block the thread with `.block()` inside the callback:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Mono;

@Repository
public class ReactivePersonMaintenance {

    private final ReactiveNeo4jClient client;

    public ReactivePersonMaintenance(ReactiveNeo4jClient client) {
        this.client = client;
    }

    public Mono<Long> deleteUnusedPeople() {
        return client.delegateTo(runner ->
                Mono.from(runner.run("MATCH (p:Person {unused: true}) DETACH DELETE p").summary())
                        .map(summary -> summary.counters().nodesDeleted())
        ).run();
    }
}
```

The reactive runner uses the Neo4j Driver's reactive API. `Mono.from(...summary())` converts the summary publisher into a `Mono`, and `map` extracts the deleted node count. The query executes only when the publisher is subscribed to.

Do not mix imperative `Neo4jClient` with `ReactiveQueryRunner`, or `ReactiveNeo4jClient` with the blocking `QueryRunner` API. Choose the client matching your application's transaction manager and programming model.

## 9. When to Use getQueryRunner()?

In modern SDN versions, `Neo4jClient` also provides `getQueryRunner()` to obtain a `QueryRunner` compatible with the Neo4j Java Driver and bound to the active Spring transaction. You can use it when another API expects a runner instead of the full `Neo4jClient`.

```java
import org.neo4j.driver.QueryRunner;

QueryRunner runner = neo4jClient.getQueryRunner();
```

For a specific database, the API has an overload taking `DatabaseSelection`. Type names and overloads can vary across SDN versions; check the Javadoc of your project's dependency. When you only need to run a group of operations inline, `delegateTo(...)` usually makes the callback scope and outcome clearer.

Do not retain the runner or `Result` for use after the transaction/callback completes. Perform and consume operations within the scope where the runner was provided.

## 10. Safety and Resource Lifecycle Notes

- Use named parameters for all data values; never concatenate input strings into Cypher.
- Select databases only from configuration or an allowlist.
- Consume results with `single()`, `list(...)`, or `consume()` before leaving the callback.
- Do not open independent sessions or transactions when the goal is to join a Spring transaction.
- Do not manually close a Spring Boot-managed Driver.
- Do not retain `QueryRunner`, `Result`, or `Record` for use outside the interaction scope.
- For large result sets, avoid `list()` if you do not need all data in memory at once; consider batch processing or an appropriate streaming API.
- When using the reactive runner, keep the pipeline non-blocking and execute only when subscribed.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `Driver.session()` inside a `@Transactional` method | The new session may run outside the Spring transaction | Use the runner from `delegateTo` or `getQueryRunner()` |
| Creating a separate Driver for `Neo4jClient` | Transaction fails to synchronize with the transaction manager using another Driver | Share a single Spring-managed Driver instance |
| Not consuming `Result` | Results or Driver-side resources are not properly finalized | Call `single()`, `list(...)`, or `consume()` inside the callback |
| Returning `Result` outside the callback | Accessing results outside the runner or transaction scope | Map to materialized DTOs or values inside the callback |
| Using `single()` when a query can return multiple records | Driver throws an error due to unexpected cardinality | Use `list()` or tighten the query conditions |
| Using `Map.of()` with null parameters | Java throws an exception before the query runs | Normalize nulls or use a null-compatible map |
| Concatenating parameter strings into Cypher | Injection risk and escaping bugs | Use the overload accepting a parameter map |
| Calling blocking APIs inside a reactive callback | Blocks the event loop and reduces scalability | Use `ReactiveQueryRunner` and Reactor operators |
| Assuming `delegateTo` automatically targets the desired database | Query executes on the default database | Use `.in("database")` when needed and validate database names |

## 12. Hands-On Exercise

Create a few `Person` nodes and try the low-level operations:

```cypher
CREATE
  (:Person {personId: 'P-101', name: 'Lan', active: true}),
  (:Person {personId: 'P-102', name: 'Minh', active: false}),
  (:Person {personId: 'P-103', name: 'Hoa', active: false});
```

Complete the tasks:

1. Use `delegateTo` and `QueryRunner` to count `Person` nodes.
2. Bind a parameter with the `runner.run(cypher, parameters)` overload to find a person by `personId`.
3. Use `single()` when querying by unique key and test the zero-result case.
4. Use `list(...)` to fetch inactive people into DTOs.
5. Use `consume()` to read `ResultSummary` after updating the status of a group of people.
6. Call the method inside a `@Transactional` service, then intentionally raise an error to observe rollback.
7. Compare running through the delegated runner against manually opening `Driver.session()`; explain why the two approaches behave differently with transactions.
8. If your project uses the reactive stack, write a `ReactiveNeo4jClient.delegateTo(...)` version and verify that the query only executes when the publisher is subscribed to.

After the exercise, be able to explain why `delegateTo` bridges the SDN API and the Driver, the role of the managed runner, how to select databases, and how to preserve Spring transactions when low-level operations are needed.

## Conclusion

When `Neo4jClient`'s fluent API is not enough for a use case, `delegateTo(...)` lets you perform operations through the Neo4j Java Driver's query runner. The imperative callback returns `Optional<T>`; the reactive callback returns `Mono<T>`. The provided runner participates in Spring transactions, so ensure it shares the same Driver instance as the transaction manager, consume results inside the callback, and avoid opening independent sessions when atomicity is required. Drop down to the Driver level only when a specific need arises; for standard queries, continue using `Neo4jClient`'s fluent API to keep code simple and maintainable.