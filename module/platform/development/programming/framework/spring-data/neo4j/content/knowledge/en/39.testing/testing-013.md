# Testing Reactive Code with Explicit Commit Scope and Cleanup

In reactive Spring Data Neo4j (SDN), a write operation executes only when its publisher is subscribed to. When a service returns a transactional `Mono` or `Flux`, Spring manages the transaction along the subscription lifecycle and stores transaction resources inside the Reactor Context. Therefore, tests must wait for the publisher to complete before concluding that data has committed or rolled back.

A reliable reactive test must prove three things: all operations belonging to the business flow run inside the same publisher/transaction; graph state is inspected after the transaction finishes; and fixtures are cleaned up by a separate cleanup publisher that is awaited to completion. Calling `subscribe()` ad hoc or firing an unawaited cleanup command can produce false-positive passes, leak data across tests, or mask transaction bugs.

## 1. Publisher Lifecycle Determines When Tests Execute

`Mono` and `Flux` are lazy publishers for regular reactive operations. Calling a method returning a `Mono` typically only assembles the pipeline; database queries run upon subscription.

Example:

~~~java
Mono<Person> result = personRepository.save(person);
~~~

That line alone is not enough to conclude `Person` was written. The test must subscribe and wait for the publisher to finish:

~~~java
StepVerifier.create(result)
    .assertNext(person -> assertEquals("person-1", person.getId()))
    .verifyComplete();
~~~

`verifyComplete()` subscribes to the publisher, asserts the signal sequence, and waits for completion. When a transactional method returns a reactive type, the transaction manager commits when the publisher completes normally or rolls back when the publisher terminates with an error according to rollback rules.

Never assert graph state right after merely constructing a publisher. Without subscribing, the write has not run yet. If a test calls `expectNext` without calling `verify` or `verifyComplete`, the subscription has not been executed either.

## 2. Reactive Transactions Attach to the Reactor Context

Imperative transactions are typically bound to the current thread. Reactive transactions use the Reactor Context to propagate transaction resources across the pipeline. Standard Reactor operators preserve context per subscription; switching schedulers does not automatically drop the transaction.

In reactive SDN, transactions are typically managed by `ReactiveNeo4jTransactionManager`. You can define boundaries via `@Transactional` on services returning `Mono`/`Flux` or via `TransactionalOperator`.

Example service using annotation:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonService {

    private final ReactivePersonRepository personRepository;

    public PersonService(ReactivePersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Mono<Person> create(Person person) {
        return personRepository.save(person);
    }
}
~~~

The method must be invoked through the Spring proxy for the transaction interceptor to apply. Tests should inject `PersonService` from the `ApplicationContext`, then subscribe to the returned publisher.

If using `TransactionalOperator`, wrap the entire atomic unit of work:

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<Person> create(Person person) {
    Mono<Person> work = personRepository.save(person)
        .flatMap(saved -> writeAudit(saved).thenReturn(saved));

    return work.as(transactionalOperator::transactional);
}
~~~

`TransactionalOperator` creates a transaction for the `work` publisher. There is no need to add an outer `@Transactional` around the same pipeline unless specific propagation behavior is intended.

## 3. Do Not Use Imperative Test Transactions to Simulate Reactive Transactions

Spring TestContext supports transactions on test methods. However, a synchronous JUnit method annotated with `@Transactional` normally uses the imperative transaction manager and thread-bound transactions. Do not assume that annotation automatically creates a reactive transaction in the Reactor Context; test-managed reactive transaction support also depends on the Spring version and how the test method declares the publisher.

A test like this is not a reliable way to test reactive transactions:

~~~java
@Transactional
@Test
void savesReactiveEntity() {
    personRepository.save(person).subscribe();
}
~~~

Here the test subscribes to the publisher manually, while the test method's transaction is not necessarily the reactive transaction the publisher requires. The test can finish before the publisher completes, and commit/rollback state will no longer match what needs testing.

Instead:

- Place `@Transactional` on a reactive service called through a Spring proxy; or
- Use `TransactionalOperator` to wrap the publisher in the service/test harness.
- Let `StepVerifier` subscribe and await publisher completion.
- Read the graph back after the transaction ends using a fresh publisher.

The test method itself can be a synchronous JUnit method; `StepVerifier.verifyComplete()` is the deliberate wait point inside the test. What to avoid is calling `subscribe()` or `block()` inside the application code under test.

## 4. Choosing the Test Boundary: Repository, Service, or Transaction

Not every reactive test needs the same scope:

| Goal | Testing Approach | Scope |
| --- | --- | --- |
| Reactive repository saves/loads entity properly | `StepVerifier` + real Neo4j | One or a few repository operations |
| Cypher via `ReactiveNeo4jClient` returns right data | `StepVerifier` + real Neo4j | Single query |
| Repository and client participate in the same transaction | Call reactive service via Spring proxy | Multi-operation use case |
| Rollback when an intermediate pipeline operation fails | Trigger error after a write then re-read graph | Complete transaction |
| Fixture cleanup does not race with tests | `StepVerifier` awaits cleanup publisher | Fixture lifecycle |
| Retry or cancellation | Assert signals, subscription count, and graph state | Specific reactive behavior |

Repository tests prove mapping and queries. Integration tests with service beans prove transaction boundaries and wiring. Mocking repositories cannot prove that two writes actually belong to the same Neo4j transaction.

## 5. Setting Up Real Neo4j for Reactive Tests

Use Neo4j Testcontainers so tests run against the same database type as the application. Pin an image tag compatible with the project's Neo4j and Driver versions; avoid `latest` in stable test suites.

Commonly needed dependencies:

~~~xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>neo4j</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

If the project manages dependencies via a BOM, use the BOM-managed versions. Reactive tests must run with the application's reactive SDN stack and reactive Driver configuration.

Example integration test configuration using a singleton container:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.Neo4jContainer;

@SpringBootTest
abstract class ReactiveNeo4jTestBase {

    static final Neo4jContainer<?> neo4j =
        new Neo4jContainer<>("neo4j:5.26")
            .withAdminPassword("test-password");

    static {
        neo4j.start();
    }

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username",
            () -> "neo4j");
        registry.add("spring.neo4j.authentication.password",
            () -> "test-password");
        registry.add("spring.data.neo4j.database", () -> "neo4j");
    }
}
~~~

This serves as the base class for integration examples. The container outlives `ApplicationContext` instances cached and reused by Spring TestContext, avoiding contexts pointing to a stopped container. In real projects, you can use your suite's shared container management mechanism; the key rule is that the container must not stop while a context still uses it.

If testing only reactive repositories, use the Neo4j test slice matching your Spring Boot version and reactive dependencies. If the slice does not load needed reactive configuration or custom beans, use `@SpringBootTest` or import the configurations explicitly.

## 6. Attaching a Dedicated Fixture ID Per Test

Tests running in parallel or repeatedly should not share fixed IDs. Generate a unique `testRunId` for each test method and attach it to every node and relationship created by that fixture.

Example:

~~~java
import java.util.UUID;

class ReactiveGraphIntegrationTest extends ReactiveNeo4jTestBase {

    // JUnit creates a new test instance per test method by default.
    private final String testRunId = UUID.randomUUID().toString();

    // Repository, ReactiveNeo4jClient, and service are injected.
}
~~~

In the fixture, embed `testRunId` in the ID or as a `testRunId` property:

~~~cypher
CREATE (person:Person {
    id: $personId,
    testRunId: $testRunId,
    name: $name
})
~~~

When creating relationships, attach the same `testRunId` to the relationship:

~~~cypher
MATCH (person:Person {testRunId: $testRunId, id: $personId})
MATCH (team:Team {testRunId: $testRunId, id: $teamId})
CREATE (person)-[:MEMBER_OF {testRunId: $testRunId}]->(team)
~~~

The marker ensures verification queries and cleanup target only the current test's data. Never share a single marker across the entire test suite if multiple tests can run concurrently.

For tests needing simulated global nodes or shared immutable data, create a separate global fixture and omit it from per-test cleanup. Test fixture nodes should remain isolated so cleanup never impacts another test's graph.

## 7. Cleanup Must Be a Reactive Publisher Awaited to Completion

Never call `subscribe()` inside `@BeforeEach` or `@AfterEach` and let the test proceed immediately. Cleanup must return a publisher and the test must wait for that publisher to complete.

Example using `ReactiveNeo4jClient`:

~~~java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Mono;

private Mono<Void> cleanupFixture(String testRunId) {
    Mono<?> deleteRelationships = neo4jClient.query("""
            MATCH ()-[relationship]-()
            WHERE relationship.testRunId = $testRunId
            DELETE relationship
            """)
        .bind(testRunId).to("testRunId")
        .run();

    Mono<?> deleteNodes = neo4jClient.query("""
            MATCH (node)
            WHERE node.testRunId = $testRunId
            DETACH DELETE node
            """)
        .bind(testRunId).to("testRunId")
        .run();

    return deleteRelationships
        .then(deleteNodes)
        .then();
}
~~~

First delete marked relationships, then delete fixture nodes. `DETACH DELETE` acts as a final safety net so test nodes leave no dangling relationships. This assumes fixtures are isolated and not linked to shared nodes. If a test creates relationships to global data, delete only test-owned relationships and check node scope carefully before using `DETACH DELETE`.

If the database schema allows diverse relationship types, `MATCH ()-[relationship]-()` without a type filter finds every relationship and filters by marker. On large graphs, you can specify known relationship types to narrow the scan. Either way, attach the marker consistently when creating fixtures.

You can run cleanup before and after each test:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import reactor.test.StepVerifier;

@BeforeEach
void cleanBefore() {
    StepVerifier.create(cleanupFixture(testRunId))
        .verifyComplete();
}

@AfterEach
void cleanAfter() {
    StepVerifier.create(cleanupFixture(testRunId))
        .verifyComplete();
}
~~~

`verifyComplete()` waits for the cleanup publisher to finish. For tests that could hang due to connections or an incomplete publisher, supply an appropriate verify timeout, such as `StepVerifier.create(cleanupFixture(testRunId)).verify(Duration.ofSeconds(10))`. If cleanup emits an error, the test must fail to expose the fixture cleanup issue. Never swallow cleanup errors with `onErrorResume(error -> Mono.empty())` because leftover data can corrupt subsequent tests.

Cleanup before a test helps tests rerun cleanly after an interrupted run. Cleanup after a test frees data even when test assertions fail. Both use the same unique `testRunId`, leaving other tests' fixtures untouched.

## 8. Verifying That a Reactive Operation Committed

After the service publisher completes, inspect data using a separate read publisher. Because the write publisher has already finished, the use case's transaction has completed before the verification query begins.

Service example:

~~~java
@Transactional
public Mono<Person> createPerson(Person person) {
    return personRepository.save(person);
}
~~~

Test:

~~~java
@Test
void commitsPersonAfterPublisherCompletes() {
    Person person = new Person(
        testRunId,
        testRunId,
        "An"
    );

    StepVerifier.create(personService.createPerson(person))
        .assertNext(saved ->
            assertEquals(testRunId, saved.getTestRunId())
        )
        .verifyComplete();

    StepVerifier.create(personRepository.findById(testRunId))
        .assertNext(loaded ->
            assertEquals("An", loaded.getName())
        )
        .verifyComplete();
}
~~~

This example assumes `Person` has an ID and `testRunId` matching the application's constructor, getters, and mapping. The key point is that the test verifies after `verifyComplete()` of the write publisher returns. Never wrap the whole test method in an outer transaction that would allow the read operation to participate in the same test transaction.

If the test uses `TransactionalOperator` instead of `@Transactional`, the same rule applies: verify the operator-wrapped publisher completes before reading data back.

## 9. Verifying Rollback After a Mid-Pipeline Failure

A multi-operation transaction needs tests for the case where the first operation succeeds yet a later operation fails. Trigger an error after both the repository and client have issued write statements, then verify no data remains after the transaction.

Service example:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class GraphWorkflowService {

    private final ReactivePersonRepository personRepository;
    private final ReactiveNeo4jClient neo4jClient;

    public GraphWorkflowService(
            ReactivePersonRepository personRepository,
            ReactiveNeo4jClient neo4jClient) {
        this.personRepository = personRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public Mono<Void> createThenFail(Person person, String testRunId) {
        return personRepository.save(person)
            .flatMap(saved ->
                neo4jClient.query("""
                        CREATE (:AuditEvent {
                            testRunId: $testRunId,
                            type: "PERSON_CREATED"
                        })
                        """)
                    .bind(testRunId).to("testRunId")
                    .run()
                    .then(Mono.error(
                        new IllegalStateException("Simulated failure")
                    ))
            )
            .then();
    }
}
~~~

Test:

~~~java
@Test
void rollsBackRepositoryAndClientWritesTogether() {
    Person person = new Person(
        testRunId,
        testRunId,
        "An"
    );

    StepVerifier.create(
        graphWorkflowService.createThenFail(person, testRunId)
    )
    .expectError(IllegalStateException.class)
    .verify();

    StepVerifier.create(countFixtureNodes(testRunId))
        .expectNext(0L)
        .verifyComplete();
}
~~~

`countFixtureNodes` is a helper using `ReactiveNeo4jClient` to count nodes with `testRunId`. The verification query must run after `verify()` has awaited the error signal and the transaction has rolled back.

Conditions for this test to prove atomicity:

- The service is injected from the Spring `ApplicationContext` and invoked via its proxy.
- The method returns `Mono` so Spring applies reactive transaction management.
- The repository and `ReactiveNeo4jClient` share the same reactive Driver/database selection and transaction manager.
- The `AuditEvent` creation statement is chained onto the publisher via `flatMap`/`then`.
- The error signal escapes the transactional publisher rather than being converted into completion before the transaction boundary.

If `onErrorResume` turns an error into `Mono.empty()` inside the transaction, the transaction may see normal completion and commit. When a fallback response is needed, handle the error outside the transaction boundary.

## 10. Verifying Commit of Multiple Repository/Client Operations

Rollback tests prove mid-pipeline errors undo earlier writes. You also need a success test confirming all changes coexist after commit.

Example of a service saving `Person` and creating an `AuditEvent`:

~~~java
@Transactional
public Mono<Person> createWithAudit(Person person, String testRunId) {
    return personRepository.save(person)
        .flatMap(saved ->
            neo4jClient.query("""
                    CREATE (:AuditEvent {
                        testRunId: $testRunId,
                        type: "PERSON_CREATED"
                    })
                    """)
                .bind(testRunId).to("testRunId")
                .run()
                .thenReturn(saved)
        );
}
~~~

After the publisher completes, the test runs an independent query to confirm there is exactly one `Person` and one `AuditEvent`:

~~~java
private Mono<Long> countFixtureNodes(String testRunId) {
    return neo4jClient.query("""
            MATCH (node)
            WHERE node.testRunId = $testRunId
            RETURN count(node) AS total
            """)
        .bind(testRunId).to("testRunId")
        .fetchAs(Long.class)
        .mappedBy((typeSystem, record) ->
            record.get("total").asLong()
        )
        .one();
}
~~~

The success test can verify both writes committed:

~~~java
@Test
void commitsPersonAndAuditEventTogether() {
    Person person = new Person(testRunId, testRunId, "An");

    StepVerifier.create(
        graphWorkflowService.createWithAudit(person, testRunId)
    )
    .assertNext(saved -> assertEquals(testRunId, saved.getTestRunId()))
    .verifyComplete();

    StepVerifier.create(countFixtureNodes(testRunId))
        .expectNext(2L)
        .verifyComplete();
}
~~~

If the test wants to distinguish each node type, write a count query by label or return two separate counts. Do not assert only total node count if one node type could be missing while another was duplicated.

## 11. Cancellation, Timeout, and Retry Are Also Subscription Terminations

A reactive publisher can terminate via completion, error, or cancellation. Cancellation is not a successful commit. When a subscriber cancels before the pipeline finishes, the transaction manager may roll back the open transaction; exact behavior must be tested against your transaction manager and framework version.

Never call `StepVerifier.thenCancel()` and assume data committed. If a use case involves timeouts or client disconnects, define whether business logic expects rollback, retry, or indeterminate state.

Retries can also re-subscribe or re-execute the transaction callback. When testing retries:

- Use commands with stable idempotency keys.
- Verify invocation counts using a counter or spy at the right boundary.
- Verify no duplicate nodes/events are created.
- Use a small retry budget and controlled backoff durations.
- Never use sleep in tests; for time-based backoff, consider Reactor virtual time if supported by the operators.

Keep cancellation and retry tests separate from basic commit/rollback tests so each test proves one behavior.

## 12. Isolating Tests When Running in Parallel

When multiple tests share a Neo4j container or database, global cleanup such as `MATCH (n) DETACH DELETE n` can delete another test's fixtures. This bug is especially likely when CI runs tests in parallel.

Isolation principles:

1. Every test method gets a unique `testRunId`.
2. Every fixture node and relationship carries the marker.
3. Cleanup deletes only data carrying the current test's marker.
4. Never share fixed IDs across tests running in parallel.
5. Do not share fixture nodes across tests if per-test cleanup might detach relationships on those nodes.
6. For tests needing dedicated schemas/databases, use separate databases or containers per suite/worker.
7. If tests modify constraints/indexes or DBMS configuration, do not run them in parallel against the same database unless isolated.
8. Cleanup must finish before a subsequent test reuses any fixture or ID.

A random `testRunId` prevents ID collisions but does not solve two tests mutating the same global node simultaneously. Isolate graph fixtures and share only immutable data.

## 13. Cleanup When Tests Fail or Are Cancelled

`@AfterEach` remains the proper place to clean up fixtures after ordinary assertion failures. If the process is killed or the container stops abruptly, test cleanup might not execute. Thus, a dedicated container/database per test suite provides an essential isolation layer.

You can add a namespace-scoped cleanup step before running the suite to clear remnants from a previous run, provided that namespace is exclusive to the suite and unused by any other environment. Never run whole-graph deletion commands on a shared database.

If cleanup requires multiple queries, chain them sequentially into a single publisher and verify that publisher completes. If a cleanup query emits an error, let the error fail the test so it gets investigated. Never turn a cleanup error into success just to report green tests.

## 14. Common Mistakes When Testing Reactive Code

| Mistake | Why It Is Wrong | Resolution |
| --- | --- | --- |
| Creating a publisher without subscribing | Query never executes | Use `StepVerifier` and verify |
| Calling `subscribe()` inside a service | Creates a subscription detached from the caller's transaction | Return the publisher and chain via `flatMap`/`then` |
| Placing `@Transactional` on test method and calling reactive repository | Imperative test transaction does not create a reactive context | Put transaction on reactive service or `TransactionalOperator` |
| Asserting graph immediately after calling service | Transaction may not have completed yet | Wait for `verifyComplete`/`verify` before reading |
| Using one transaction for both test and cleanup | Cleanup may not be independent of the operation under test | Run cleanup after the transaction and await separately |
| Cleanup using `MATCH` over whole graph | Deletes other tests' fixtures | Use `testRunId` and dedicated data scope |
| Fire-and-forget cleanup `subscribe()` | Next test may start before deletion completes | Return `Mono<Void>` and call `verifyComplete` |
| Swallowing cleanup errors | Leftover data corrupts later results | Let cleanup errors fail the test |
| Mocking repository to prove rollback | Mocks have no Neo4j transaction | Use real Neo4j and call service through Spring proxy |
| Reading back inside the same transaction | Does not prove commit to the database | Read after the transactional publisher finishes |

## 15. Workflow for Writing a Reactive Integration Test

1. Define the behavior to prove: commit, rollback, operation ordering, or cleanup.
2. Choose a real Neo4j version compatible with the application.
3. Configure reactive SDN, Driver, and `ReactiveNeo4jTransactionManager`.
4. Inject services/repositories/clients from the Spring context.
5. Generate a dedicated `testRunId` for the test method.
6. Clean up prior fixtures with the cleanup publisher and await completion.
7. Build fixtures via publishers chained into the pipeline.
8. Use `StepVerifier` to subscribe and wait for completion or error.
9. After the transaction, read the graph with a new publisher to verify committed/rolled-back state.
10. Clean up fixtures in `@AfterEach` using a dedicated publisher and await completion.
11. Run tests in parallel to expose shared cleanup or shared IDs.
12. If tests use retry/cancellation, verify subscription counts and idempotency separately.

A strong reactive test verifies more than the value emitted by a `Mono`. It proves the transaction terminates at the right point, graph state matches commit/rollback expectations afterward, and cleanup finishes before the test exits.

## 16. Self-Check Exercises

1. Why does calling a reactive repository without subscribing not execute the query?
2. How are reactive transactions propagated through the Reactor Context?
3. Why does `@Transactional` on a JUnit test method not automatically create a reactive transaction?
4. When should you use `@Transactional` versus `TransactionalOperator`?
5. Why must you wait for `StepVerifier.verifyComplete()` before re-reading the graph?
6. How can you test that a repository and `ReactiveNeo4jClient` roll back together?
7. Why must the error signal cross the transactional boundary to trigger rollback?
8. What difference does placing `onErrorResume` inside versus outside the transaction make?
9. Why must cleanup return a publisher and be awaited to completion?
10. How does `testRunId` isolate fixtures during parallel execution?
11. Why must `DETACH DELETE` be restricted to nodes owned by the test?
12. How does cancellation differ from completion with respect to transactions?
13. What must be verified when retries can re-execute a reactive transaction?

Upon completing this lesson, you should be able to write reactive tests that properly await publisher lifecycles, prove repository/client operations commit or roll back together, inspect graph state after transactions finish, and perform explicit fixture cleanup. This foundation keeps reactive SDN tests reliable even under repeated runs, parallel execution, and mid-pipeline failures.

## References

- [Spring Data Neo4j – Transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
- [Spring Framework – Reactive Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Project Reactor – Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Project Reactor – Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html)
- [Testcontainers – Neo4j Module](https://java.testcontainers.org/modules/databases/neo4j/)
