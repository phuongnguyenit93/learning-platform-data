# Choosing Transaction Boundaries for Custom Read or Write Queries

When using Spring Data Neo4j (SDN), an application can declare Cypher directly with `@Query`, execute queries via `Neo4jClient`, or use `Neo4jTemplate`. These APIs give flexible control over queries, but the author must clearly specify whether a query is read-only or modifies the graph and which operations a transaction should span.

The practical rule is to place transaction boundaries according to business workflows in the service layer. For a read-only workflow, use `@Transactional(readOnly = true)`. For write workflows or combined read/write workflows, use the default `@Transactional` in read/write mode. Crucially, do not assume SDN parses Cypher to recognize that a `@Query` is read-only: custom queries are assumed potentially write-capable because `MERGE`, procedures, or nested subqueries may mutate data.

## 1. What Role Do Transactions Play When Running Custom Cypher?

Neo4j executes data modifications inside transactions. A transaction groups one or more statements into a single unit of work: if all succeed, it commits; if an error triggers a rollback, changes made within the transaction are undone.

For example, a movie publishing workflow might consist of:

1. Finding the movie by ID.
2. Updating the movie status to `PUBLISHED`.
3. Writing an `AuditEvent` node.
4. Returning the updated movie details.

If writing the audit event fails, the application typically wants the movie status change to roll back as well. Placing the transaction at the service layer allows both repository or Cypher operations to participate in the same unit of work.

```mermaid
flowchart TD
    A["Service: publishMovie()"] --> B["Start read/write transaction"]
    B --> C["Run Cypher to update Movie"]
    C --> D["Write AuditEvent"]
    D --> E{"All steps succeeded?"}
    E -->|"Yes"| F["COMMIT"]
    E -->|"No"| G["ROLLBACK"]
```

Transactions maintain atomicity across Neo4j operations participating in the same transaction manager. They do not automatically cover HTTP calls, sending emails, or writing to another external system. If a workflow has side effects outside Neo4j, design an outbox, post-commit events, or an appropriate compensating process.

## 2. Distinguishing Read Queries from Write Queries

You cannot judge the transaction type from the method name alone. Read the entire Cypher statement, including any procedures invoked.

| Cypher Element | Typical Meaning | Transaction Type |
|---|---|---|
| `MATCH ... RETURN` | Matches and reads data | Read-only |
| `OPTIONAL MATCH ... RETURN` | Reads data that may have no matching relationships | Read-only |
| `CREATE`, `MERGE` | Creates nodes or relationships | Read/write |
| `SET`, `REMOVE` | Modifies properties or labels | Read/write |
| `DELETE`, `DETACH DELETE` | Deletes relationships or nodes | Read/write |
| `CALL` procedure | Depends on procedure behavior | Must be verified; may read or write |
| `MATCH` followed by `SET` and `RETURN` | Reads, updates, and returns results | Read/write |

A query with `RETURN` can still be a write query. For instance, `MERGE` matches or creates a node and then `RETURN`s that node. Likewise, a procedure invoked via `CALL` may perform updates even when the outer query has no `CREATE` or `SET`.

SDN and the Neo4j Java Driver do not inspect Cypher contents to infer read/write intent automatically. Therefore, custom queries need explicit classification through transaction configuration. Certain built-in methods such as `findById`, `findAllById`, `findAll`, and predefined existence methods are marked read-only by SDN; do not generalize that default to all `@Query` or custom repository methods.

## 3. `@Transactional(readOnly = true)` for Read Queries

When a method only reads data, mark the transaction as read-only:

```java
public interface MovieRepository extends Neo4jRepository<Movie, String> {

    @Transactional(readOnly = true)
    @Query("""
        MATCH (m:Movie {id: $id})
        RETURN m
        """)
    Optional<Movie> findMovieDetails(@Param("id") String id);
}
```

`@Transactional(readOnly = true)` declares that the operation only reads. This is especially important when running on a Neo4j cluster with primary and read-replica servers: read-only transactions can be routed to read-serving servers, reducing load on the primary. Without this marker, SDN and the driver default to treating the operation as potentially write-capable.

A service reading multiple data sources can wrap all calls in a single read-only transaction:

```java
@Service
public class MovieQueryService {

    private final MovieRepository movieRepository;
    private final ActorRepository actorRepository;

    public MovieQueryService(
            MovieRepository movieRepository,
            ActorRepository actorRepository) {
        this.movieRepository = movieRepository;
        this.actorRepository = actorRepository;
    }

    @Transactional(readOnly = true)
    public MovieDetails getMovieDetails(String movieId) {
        Movie movie = movieRepository.findMovieDetails(movieId)
                .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

        List<Actor> actors = actorRepository.findByMoviesId(movieId);
        return new MovieDetails(movie, actors);
    }
}
```

DTOs and helper repository methods are omitted in the example. Both read operations participate in the same service-level read-only transaction instead of creating separate boundaries for each call.

`readOnly = true` is metadata controlling transaction behavior and routing; do not rely on it in place of database permissions. The Neo4j account still needs appropriate privileges. If a query invokes a procedure or branch that can write, never mark it read-only merely because the method name starts with `find`.

## 4. Default `@Transactional` for Write Queries

For queries containing `CREATE`, `MERGE`, `SET`, `REMOVE`, or `DELETE`, use a read/write transaction. For example, a repository declaring a query that updates movie status:

```java
public interface MovieRepository extends Neo4jRepository<Movie, String> {

    @Query("""
        MATCH (m:Movie {id: $id})
        SET m.status = $status
        RETURN m
        """)
    Optional<Movie> changeStatus(
            @Param("id") String id,
            @Param("status") String status);
}
```

This method mutates the graph even though it has `RETURN m`. A transaction can be placed directly on the repository method:

```java
@Transactional
@Query("""
    MATCH (m:Movie {id: $id})
    SET m.status = $status
    RETURN m
    """)
Optional<Movie> changeStatus(
        @Param("id") String id,
        @Param("status") String status);
```

However, when the query is part of a multi-step business workflow, place the boundary in the service layer:

```java
@Service
public class MovieCommandService {

    private final MovieRepository movieRepository;
    private final AuditEventRepository auditEventRepository;

    public MovieCommandService(
            MovieRepository movieRepository,
            AuditEventRepository auditEventRepository) {
        this.movieRepository = movieRepository;
        this.auditEventRepository = auditEventRepository;
    }

    @Transactional
    public Movie publish(String movieId) {
        Movie updated = movieRepository.changeStatus(movieId, "PUBLISHED")
                .orElseThrow(() -> new IllegalArgumentException("Movie not found"));

        auditEventRepository.save(
                new AuditEvent("MOVIE_PUBLISHED", movieId));

        return updated;
    }
}
```

In this example, updating the movie and writing the audit event share the same read/write transaction. If saving `AuditEvent` fails and the exception propagates out, the movie status change also rolls back. Classes and constructors are abbreviated to focus on transaction boundaries.

Do not mark a write service as `readOnly = true`. Likewise, do not rely on a repository method being named `change`, `update`, or `save` to determine transaction semantics implicitly; declare them explicitly.

## 5. Choosing Service-Level Boundaries Over Statement-Level Boundaries

A service method is usually the right business unit for defining a transaction. When multiple calls across repositories, `@Query`, `Neo4jClient`, or `Neo4jTemplate` share the same transaction manager, they can join the active transaction.

Example:

```java
@Transactional
public void addActorToMovie(String movieId, String actorId) {
    movieRepository.assertExists(movieId);
    actorRepository.assertExists(actorId);
    castingRepository.createCredit(movieId, actorId);
    auditEventRepository.save(new AuditEvent("CASTING_ADDED", movieId));
}
```

When one step throws an exception, all Neo4j operations within the same transaction can roll back together. This avoids half-completed states, such as creating a relationship without recording the audit event.

If each repository method opens its own independent transaction, operations commit individually. When a later step fails, previously committed steps are not automatically undone. Placing the transaction at the service layer groups them into a single unit of work.

### Keep Transaction Scopes Short and Purposeful

Do not hold transactions open while waiting for user input, calling external services, or processing large files. Long-running transactions hold resources and increase contention. Prepare external data before opening a transaction whenever possible, perform the atomic graph operations in a tight scope, and emit events after commit or use an outbox.

## 6. `Neo4jClient` and `Neo4jTemplate` Participating in Spring Transactions

`Neo4jClient` and `Neo4jTemplate` integrate with Spring transaction management. When a service method is annotated with `@Transactional`, operations through both abstractions can use the active transaction.

Example updating status with `Neo4jClient`:

```java
@Service
public class MovieCypherService {

    private final Neo4jClient neo4jClient;

    public MovieCypherService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public long updateStatus(String movieId, String status) {
        return neo4jClient.query("""
                MATCH (m:Movie {id: $id})
                SET m.status = $status
                RETURN count(m) AS updated
                """)
                .bind(movieId).to("id")
                .bind(status).to("status")
                .fetchAs(Long.class)
                .mappedBy((typeSystem, record) -> record.get("updated").asLong())
                .one()
                .orElse(0L);
    }
}
```

The query returns the number of matched and updated nodes. If no matching movie exists, `count(m)` returns 0. Values are bound separately via parameters rather than concatenating input strings into Cypher.

For read-only operations via `Neo4jClient`, place `@Transactional(readOnly = true)` on the service or repository fragment method. `Neo4jClient` does not determine whether a query is read or write by parsing Cypher; transaction metadata still needs to be declared accurately.

`Neo4jTemplate` also honors Spring transactions. If a service uses the template to read an entity and then calls a repository to write another entity, placing `@Transactional` on the service coordinates both as long as they use the same transaction manager configuration.

## 7. `TransactionTemplate` When Programmatic Control Is Needed

`@Transactional` fits service methods invoked through a Spring proxy. Sometimes you need a transaction inside an internal code block, a private method, or when deciding read-only/read-write dynamically at runtime. In those cases, you can use `TransactionTemplate`.

Example read transaction:

```java
@Service
public class MovieReportService {

    private final TransactionTemplate readOnlyTransaction;
    private final Neo4jClient neo4jClient;

    public MovieReportService(
            PlatformTransactionManager transactionManager,
            Neo4jClient neo4jClient) {
        this.readOnlyTransaction = new TransactionTemplate(transactionManager);
        this.readOnlyTransaction.setReadOnly(true);
        this.neo4jClient = neo4jClient;
    }

    public List<String> findMovieTitles() {
        return readOnlyTransaction.execute(status ->
                neo4jClient.query("MATCH (m:Movie) RETURN m.title AS title")
                        .fetchAs(String.class)
                        .mappedBy((typeSystem, record) -> record.get("title").asString())
                        .all());
    }
}
```

`TransactionTemplate` begins and ends the transaction around the callback. If the callback throws an unhandled exception, the transaction rolls back according to Spring's rules. For write transactions, use a default read/write template or configure `setReadOnly(false)`.

Do not reach for `TransactionTemplate` just because a method runs a single Cypher statement. Use it when programmatic control is needed, when boundaries do not align with proxies, or when transaction attributes must be chosen dynamically.

## 8. Notes When Using the Neo4j Java Driver Directly

`Driver` and `Session` are low-level APIs. You can open transactions explicitly via `executeRead` or `executeWrite`:

```java
try (Session session = driver.session()) {
    long updated = session.executeWrite(tx -> {
        Result result = tx.run("""
                MATCH (m:Movie {id: $id})
                SET m.status = $status
                RETURN count(m) AS updated
                """, Values.parameters("id", movieId, "status", status));

        return result.single().get("updated").asLong();
    });
}
```

`executeWrite` creates a driver-managed transaction and may retry the callback on appropriate transient errors. Because the callback can be re-executed, do not place non-database side effects such as sending emails or making HTTP calls inside the callback unless they are designed to be idempotent.

A critical point: transactions managed directly by the Java Driver do not automatically join Spring transactions. If a `@Transactional` service opens a new `Session` and calls `executeWrite`, the Driver operation runs in a separate transaction. If the Spring transaction rolls back, the committed Driver transaction will not roll back with it. When you want a unified Spring unit of work, prefer `Neo4jClient` or `Neo4jTemplate`. If you genuinely need the Driver API, design and manage the independent transaction boundary explicitly.

Always close sessions with `try-with-resources`. Never store a session in a service field or share a session across threads.

## 9. Nested Transactions and the Outermost Rule

Spring defaults to `REQUIRED` propagation for `@Transactional`: if a transaction is already active, inner calls normally join the existing transaction. In that situation, the outer method's transaction configuration determines the effective transaction attributes.

Example to avoid:

```java
@Transactional(readOnly = true)
public void processRequest(String id) {
    reportRepository.readSummary(id);
    movieRepository.changeStatus(id, "PUBLISHED");
}
```

The outer method opened a read-only transaction. An inner repository method marked read/write does not automatically switch the existing transaction to read/write. Do not mix write operations into a service transaction declared read-only.

Keep read use cases and write use cases clearly separated:

```java
@Transactional(readOnly = true)
public MovieDetails getDetails(String id) {
    return queryMovieDetails(id);
}

@Transactional
public Movie publish(String id) {
    return updateMovieAndAudit(id);
}
```

Additionally, `@Transactional` is typically applied via Spring proxies. Calling a transactional method from another method on the same instance (self-invocation) can bypass the proxy, so the inner annotation is not activated as expected. Place transaction boundaries on methods called from another bean, or use `TransactionTemplate` when appropriate.

By default, Spring rolls back on unchecked exceptions (`RuntimeException`) and `Error`. Checked exceptions do not trigger automatic rollback unless configured with `rollbackFor`, such as `@Transactional(rollbackFor = IOException.class)`. Choose rollback rules suited to your business exceptions.

## 10. Reactive Transactions

If the application uses reactive repositories or `ReactiveNeo4jClient`, use the reactive transaction manager and keep all operations within the Reactor pipeline. Reactive transaction context is propagated via Reactor Context rather than relying on thread-locals like imperative flows.

Example:

```java
@Service
public class ReactiveMovieService {

    private final ReactiveMovieRepository movieRepository;

    public ReactiveMovieService(ReactiveMovieRepository movieRepository) {
        this.movieRepository = movieRepository;
    }

    @Transactional
    public Mono<Movie> publish(String id) {
        return movieRepository.changeStatus(id, "PUBLISHED");
    }
}
```

Repository and DTO definitions are omitted. For reactive applications, Spring must select `ReactiveNeo4jTransactionManager`; an imperative transaction manager does not coordinate reactive pipelines. Do not call `.block()` or manually `subscribe()` inside a reactive service to execute queries, as doing so detaches the operation from the pipeline and its transaction context.

If you need operator-based reactive transaction control, you can use `TransactionalOperator` to wrap a `Mono` or `Flux`. Do not mix imperative queries with reactive transactions in the same unit of work without a clear coordination design.

## 11. Testing Transaction Boundaries

Integration tests should verify both query outcomes and commit/rollback behavior. You can use `@DataNeo4jTest` with a Neo4j test instance or Testcontainers.

Essential scenarios to include:

1. Read queries marked read-only return accurate data without mutating the graph.
2. Write queries update the intended properties or relationships.
3. A service performs two write operations and then throws an exception; verify both changes roll back.
4. Read-only services do not accidentally call queries with `MERGE`, `SET`, `DELETE`, or side-effecting procedures.
5. Write queries return the expected data or count of updated records.
6. For reactive applications, verify rollback within the same reactive pipeline.

Example rollback test idea:

```java
@Test
void rollsBackAllWritesWhenLaterStepFails() {
    assertThatThrownBy(() -> movieCommandService.publishThenFail("movie-42"))
            .isInstanceOf(IllegalStateException.class);

    Movie movie = movieRepository.findById("movie-42").orElseThrow();
    assertThat(movie.getStatus()).isEqualTo("DRAFT");
    assertThat(auditEventRepository.existsByMovieId("movie-42")).isFalse();
}
```

`publishThenFail` is a test-fixture method that runs write operations within a single service transaction and then intentionally throws an exception. The test verifies state after the transaction has completed. When the test framework opens its own transaction around a test, understand whether the test transaction and the service transaction share or run independently to avoid drawing wrong conclusions.

## 12. Transaction Boundary Selection Checklist

| Question | Decision |
|---|---|
| Does Cypher only read nodes, relationships, and properties? | Mark the custom query or read service `@Transactional(readOnly = true)` |
| Does Cypher contain `CREATE`, `MERGE`, `SET`, `REMOVE`, or `DELETE`? | Use a read/write transaction |
| Might a `CALL` procedure create or update data? | Treat as a write query and choose read/write |
| Does the business flow call multiple repositories or `Neo4jClient`? | Place the transaction in the service to group operations |
| Need custom mapping while still participating in Spring transactions? | Prefer `Neo4jClient` or `Neo4jTemplate` |
| Need to use the Driver API directly? | Manage `Session` and `executeRead`/`executeWrite` explicitly; do not assume it joins Spring transactions |
| Running on a cluster with read replicas? | Mark read operations read-only accurately to support routing |
| Using reactive repositories? | Use the reactive transaction manager and keep the pipeline non-blocking |
| Is an outer transaction already active? | Check the outermost configuration; avoid calling writes inside a read-only transaction |

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming SDN detects read-only `@Query` automatically | Read queries may be treated as writes and routed suboptimally | Declare `@Transactional(readOnly = true)` explicitly |
| Marking a query with `MERGE` as read-only | Writes may fail on read replicas or violate transaction semantics | Classify according to actual side effects |
| Marking an entire write service as read-only | Inner transactions still inherit the outermost configuration | Separate read and write services |
| Letting each repository call commit separately | Business flow may complete only partially | Place `@Transactional` on the service |
| Calling `Driver.executeWrite` inside a Spring transaction expecting shared rollback | Two independent transactions that can commit inconsistently | Use `Neo4jClient`/`Neo4jTemplate` or manage Driver transactions separately |
| Calling procedures without checking side effects | A seemingly read-only query can mutate the graph | Check procedure documentation and behavior |
| Using `@Transactional` in self-invocation | Spring proxy may not apply the annotation | Call through a bean proxy or use `TransactionTemplate` |
| Calling `.block()` in a reactive service | Breaks transaction context and blocks threads | Use reactive operators |
| Emitting external events before transaction commit | Other systems may observe events for unsaved changes | Use post-commit events or a transactional outbox |

## 14. Self-Check

1. Why cannot SDN assume every method named `find...` or annotated with `@Query` is read-only by default?
2. When does `@Transactional(readOnly = true)` matter particularly in a Neo4j cluster?
3. Which transaction type does a Cypher statement containing `MERGE` and `RETURN` belong to, and why?
4. Why should transactions be placed at the service layer when a business flow calls multiple repositories or `Neo4jClient`?
5. How does `Neo4jClient` differ from the direct Driver API regarding Spring transaction integration?
6. What happens when a read-only service calls a repository method marked read/write?
7. Why can self-invocation prevent `@Transactional` from working as expected?
8. How does a reactive transaction context differ from an imperative transaction context?
9. How do you test that two write operations both roll back when the second step fails?

When choosing transaction boundaries properly, you can classify custom Cypher by side effects, route read queries appropriately, group multiple write operations into a single unit of work, and avoid mixing Spring-managed transactions with manually managed Driver transactions in Spring Data Neo4j applications.

## References

- [Spring Data Neo4j Reference — FAQ: Read-only transactions and Neo4j cluster](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j Reference — Custom queries and custom mappings](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Framework Reference — Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
