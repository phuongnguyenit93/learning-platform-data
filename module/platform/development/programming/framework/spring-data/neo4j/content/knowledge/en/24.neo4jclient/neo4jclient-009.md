# Sharing the Same Driver with the Transaction Manager to Join Spring Transactions

`Neo4jClient` is the Cypher access layer built on the Neo4j Java Driver that also integrates with Spring's transaction mechanism. As a result, a service method can invoke both a repository and `Neo4jClient` inside the same transaction: if one step fails and the transaction rolls back, graph changes from both steps are undone together.

The critical requirement is that the client and `Neo4jTransactionManager` must use **the same `Driver` instance**. Two drivers connecting to the same URI, database, and account are still two separate instances; a client using a different driver will not synchronize with the transaction currently managed by Spring.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer via node entities, relationships, repositories, and Cypher. We use `Person`, `Movie`, and `ACTED_IN` to illustrate combining repository operations with Cypher inside a Spring transaction, configuring the shared Driver, and testing rollbacks.

## 1. Why Do We Need Neo4jClient?

The Neo4j Java Driver provides direct APIs to open sessions, run Cypher, and read results. However, when you open a session/transaction manually with the driver, those operations do not automatically join an application-level transaction managed by Spring.

`Neo4jClient` adds a thin API layer on top of the driver with these goals:

- Integrate imperative and reactive operations with Spring transactions.
- Allow Cypher queries with named parameters.
- Return results as maps or allow manual mapping to Java types.
- Provide an extension point for low-level operations inside a managed transaction.

`Neo4jClient` does not replace the entity mapping of `Neo4jTemplate` or repositories. It fits when you need to write Cypher directly, control graph patterns, update relationships, or return custom-shaped data.

## 2. Core Requirement: The Same Driver Instance

In an imperative application, `Neo4jTransactionManager` manages Neo4j sessions and transactions for Spring. `Neo4jClient` must use the exact `Driver` used by the transaction manager in order to look up and join the active transaction.

```mermaid
flowchart TD
    A[Service with @Transactional] --> B[Neo4jTransactionManager]
    B --> C[Driver instance D]
    A --> E[Repository / Neo4jTemplate]
    A --> F[Neo4jClient]
    E --> C
    F --> C
    C --> G[Neo4j database]
```

Key points to remember:

- The client and transaction manager must receive the same `Driver` bean.
- Creating two separate `Driver` instances, even with identical URIs and credentials, does not satisfy this requirement.
- If the application uses a configured database selection, the client and transaction manager must target the same database.
- In a Spring Boot application using the SDN starter, a properly configured client bean is usually already available; prefer using the preconfigured bean.

## 3. Manual Configuration with the Same Driver

If your application needs to declare beans manually, inject the same `Driver` parameter into both the client and the transaction manager:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.transaction.Neo4jTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class Neo4jConfiguration {

    @Bean
    Neo4jClient neo4jClient(Driver driver) {
        return Neo4jClient.create(driver);
    }

    @Bean("neo4jTransactionManager")
    PlatformTransactionManager neo4jTransactionManager(Driver driver) {
        return new Neo4jTransactionManager(driver);
    }
}
```

Spring injects the same `Driver` bean into both methods. The single-argument constructor of `Neo4jTransactionManager` uses the default database. If the application uses `DatabaseSelectionProvider` to pick databases, use the corresponding constructor and ensure the database selection stays consistent with client queries.

This manual configuration helps illustrate how the beans relate. If the Spring Boot starter already provides `Neo4jClient` and the transaction manager, do not declare duplicate beans. Creating a new client via `Neo4jClient.create(driver)` is only necessary when you deliberately replace auto-configuration.

If the application has multiple `PlatformTransactionManager` beans, specify the Neo4j manager on methods requiring a graph transaction:

```java
@Transactional(transactionManager = "neo4jTransactionManager")
public void updateGraph() {
    // Both the repository and Neo4jClient participate in the Neo4j transaction.
}
```

The name in the annotation must match the actual bean name of the transaction manager.

## 4. Setting Transaction Boundaries with @Transactional

`@Transactional` defines the scope of work managed by Spring. When a method calls `Neo4jClient` backed by the right Driver, the Cypher statement joins the active transaction instead of starting an independent one.

```java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonGraphService {

    private final Neo4jClient neo4jClient;

    public PersonGraphService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void renamePerson(String personId, String newName) {
        neo4jClient.query("""
                MATCH (p:Person {personId: $personId})
                SET p.name = $newName
                """)
            .bind(personId).to("personId")
            .bind(newName).to("newName")
            .run();
    }
}
```

In this example, `run()` executes the imperative statement and returns `ResultSummary`. Because the update statement does not need to read result rows, `run()` is the appropriate choice.

For queries returning results, use terminal operations like `fetch().one()`, `fetch().first()`, or `fetch().all()`:

```java
import java.util.Optional;

Optional<String> name = neo4jClient.query("""
        MATCH (p:Person {personId: $personId})
        RETURN p.name AS name
        """)
    .bind(personId).to("personId")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("name").asString())
    .one();
```

Terminal operations are when the client actually interacts with the database in the imperative API. `one()` requires at most one result; `first()` retrieves the first result if present; `all()` collects all results.

## 5. Combining Repositories and Neo4jClient in One Transaction

A use case often needs both entity mapping and a specialized Cypher query. For example, saving a `Person` with a repository and then creating an audit node and relationship using `Neo4jClient`:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonRegistrationService {

    private final PersonRepository personRepository;
    private final Neo4jClient neo4jClient;

    public PersonRegistrationService(
            PersonRepository personRepository,
            Neo4jClient neo4jClient) {
        this.personRepository = personRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public Person register(Person person) {
        Person saved = personRepository.save(person);

        neo4jClient.query("""
                MATCH (p:Person {personId: $personId})
                CREATE (event:AuditEvent {
                    eventType: 'PERSON_REGISTERED',
                    createdAt: datetime()
                })
                CREATE (event)-[:ABOUT]->(p)
                """)
            .bind(saved.getPersonId()).to("personId")
            .run();

        return saved;
    }
}
```

When the repository and client share the same Driver/transaction manager configuration, both operations belong to the transaction opened by `@Transactional`. If the Cypher statement creating the audit event fails, the changes from `personRepository.save()` are also rolled back. Conversely, if the save fails, the subsequent Cypher step does not execute.

Ensure `personId` is an appropriate business key and has a uniqueness constraint if uniqueness is required. This example assumes `PersonRepository` and `Neo4jClient` point to the same target database.

## 6. Verifying Rollback

You can test transactions by intentionally throwing an unchecked exception after the client has written data:

```java
@Transactional
public void createThenFail(String personId) {
    neo4jClient.query("""
            CREATE (:Person {personId: $personId})
            """)
        .bind(personId).to("personId")
        .run();

    throw new IllegalStateException("Simulated failure");
}
```

With the proper transaction manager and invocation going through a Spring proxy, `IllegalStateException` is an unchecked exception and therefore marks the transaction for rollback by default. After the method finishes, the newly created node is no longer in the database.

Spring's default rule is to roll back on `RuntimeException` and `Error`. If you need rollback on checked exceptions, declare it explicitly:

```java
@Transactional(rollbackFor = Exception.class)
public void importGraph() throws Exception {
    // Neo4jClient and repository operations.
}
```

In production, never leave simulated exceptions in business flows; use them in integration tests to prove rollback behavior.

## 7. Parameterizing Cypher

Neo4jClient supports binding simple values by parameter name:

```java
neo4jClient.query("""
        MATCH (p:Person {personId: $personId})
        SET p.name = $name,
            p.born = $born
        """)
    .bind(personId).to("personId")
    .bind(name).to("name")
    .bind(born).to("born")
    .run();
```

Or binding a parameter map:

```java
import java.util.Map;

Map<String, Object> parameters = Map.of(
    "personId", personId,
    "name", name,
    "born", born
);

neo4jClient.query("""
        MATCH (p:Person {personId: $personId})
        SET p.name = $name,
            p.born = $born
        """)
    .bindAll(parameters)
    .run();
```

Do not concatenate input data directly into Cypher strings. Parameterization avoids escaping bugs and reduces the risk of Cypher injection. Parameter names in `.to("...")` must match the `$...` placeholders in the query.

For complex objects, convert them into a map of values understood by the Java Driver using a binder function; do not assume the driver automatically converts an arbitrary domain object into a Neo4j property map.

## 8. Selecting a Database and Ensuring the Same Transaction

Neo4j supports multiple databases. By default the client uses the default database, but you can specify a database in the fluent API:

```java
neo4jClient.query("MATCH (p:Person) RETURN p.name AS name")
    .in("people")
    .fetch()
    .all();
```

While inside a Spring transaction, ensure the query targets the same database selected by the transaction manager. If the transaction manager uses `DatabaseSelectionProvider` to route by tenant or request, calling `.in(...)` for a different database may fall outside the intended transaction scope.

Beyond the database, SDN 8.1 allows transactions to be scoped by driver, database selection, and user selection. When an application uses custom database/user selection, ensure the client and transaction manager use matching selections.

## 9. Do Not Open Independent Driver Sessions Inside @Transactional

The following code opens a session directly through the driver:

```java
import org.neo4j.driver.Session;

try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run("CREATE (:AuditEvent {eventType: 'PERSON_REGISTERED'})");
        return null;
    });
}
```

This is a transaction managed directly by the Java Driver. It does not automatically join the active Spring transaction merely because it is called from a `@Transactional` method. The result can be two independent transactions: one managed by Spring and one opened by the session itself.

If you need a lower-level API while still participating in Spring transactions, `Neo4jClient` offers `delegateTo(...)` with `StatementRunner`:

```java
import java.util.Optional;

Optional<Long> countPeople = neo4jClient
    .delegateTo(runner -> {
        long count = runner.run(
                "MATCH (p:Person) RETURN count(p) AS total")
            .single()
            .get("total")
            .asLong();

        return Optional.of(count);
    })
    .run();
```

`delegateTo` lets you control statement invocation yourself while still letting the client manage transaction participation. Use this only when the normal fluent API is insufficient; most queries should use `query(...).bind(...).fetch()` or `run()`.

## 10. Distinguishing Imperative and Reactive Clients

SDN provides two separate APIs:

| Imperative | Reactive |
|---|---|
| `Neo4jClient` | `ReactiveNeo4jClient` |
| `Neo4jTransactionManager` | `ReactiveNeo4jTransactionManager` |
| `Optional<T>`, `Collection<T>`, `ResultSummary` | `Mono<T>`, `Flux<T>` |
| Executes when a terminal operation is called | Executes when the publisher is subscribed to |
| Imperative transaction via Spring's thread-bound mechanism | Reactive transaction propagated via Reactor context |

The two clients have similar fluent vocabularies but incompatible API types. Do not use the imperative `Neo4jClient` inside a reactive chain and expect reactive transactions to propagate automatically. A reactive application must use `ReactiveNeo4jClient`, `ReactiveNeo4jTransactionManager`, and reactive return types throughout the use case.

With imperative transactions, operations must execute within the same synchronous call and execution thread managed by Spring. Do not offload writes to another thread using `CompletableFuture` or `@Async` and expect them to join the transaction open on the original thread.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating two `Driver` instances for the client and transaction manager | Client does not synchronize with Spring transactions | Inject the same Driver bean into both |
| Manually opening `driver.session()` inside `@Transactional` | Creates an independent transaction outside Spring | Use `Neo4jClient` or `delegateTo` |
| Using the wrong transaction manager | `@Transactional` does not open the intended Neo4j transaction | Specify the proper transaction manager when multiple managers exist |
| Client and transaction manager select different databases | Queries may run outside the expected transaction | Align database selection and user selection |
| Calling a transactional method via self-invocation | Spring proxy may not apply the transaction | Invoke via another Spring bean/proxy or split services |
| Catching exceptions without marking rollback | Transaction may commit despite business failure | Throw an appropriate exception or mark rollback-only |
| Using checked exceptions without configuring rollback | Spring commits by default | Use `rollbackFor` when needed |
| Using the imperative client in a reactive flow | Loses non-blocking benefits and reactive transaction context | Use `ReactiveNeo4jClient` and the reactive transaction manager |
| Concatenating input strings into Cypher | Syntax errors and injection risks | Bind named parameters |

## 12. Configuration and Usage Checklist

- Use the `Neo4jClient` bean provided by the Spring Boot starter if suitable auto-configuration is already present.
- If configuring manually, build the client and `Neo4jTransactionManager` from the same `Driver` instance.
- Keep database selection consistent between the client and transaction manager.
- Inject the client into services via constructor.
- Place `@Transactional` on the service method encompassing the entire use case.
- Call `run()`, `fetch().one()`, `fetch().first()`, or `fetch().all()` matching the expected result.
- Bind parameters via `.bind(...).to(...)` or `.bindAll(...)`.
- Combine repositories and `Neo4jClient` in the same transaction when multiple operation styles are needed.
- Do not open independent driver sessions when the goal is to participate in a Spring transaction.
- Test rollback behavior after at least one write operation has executed.
- Choose the imperative or reactive client consistently with the application's transaction model.

## 13. Hands-On Exercise

1. Inject `Driver` into both `Neo4jClient` and `Neo4jTransactionManager` beans; explain why they must share the same instance.
2. Write a `@Transactional` service that updates a `Person` name using `Neo4jClient` with bound parameters.
3. Combine `PersonRepository.save()` and a Cypher statement creating an `AuditEvent`; verify that both changes commit together.
4. Intentionally throw `IllegalStateException` after a write operation and write an integration test confirming rollback.
5. Try creating a second `Driver` instance for the client; explain why the client does not join the manager-controlled transaction.
6. Write a query returning results with `fetchAs(...).mappedBy(...)` and distinguish `one()`, `first()`, and `all()`.
7. Use `delegateTo(StatementRunner)` to read `count(p)` inside a managed transaction.
8. Compare `Neo4jClient` with `driver.session()` when both are called inside a `@Transactional` method.
9. Describe how to replace the imperative client with `ReactiveNeo4jClient` in a reactive use case.

Once finished, you should be able to explain why sharing a single `Driver` instance is required for `Neo4jClient` to join Spring transactions, how to combine repositories and Cypher inside one transaction, and how to verify rollback behavior. This provides the foundation for high-level entity mapping and custom graph queries to maintain data consistency together.

## References

- [Spring Data Neo4j — Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j — Neo4jTransactionManager API 8.1.x](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j — FAQ](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)