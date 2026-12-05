# Reactive Testing with StepVerifier and Verifying Results After Commit

Reactive Spring Data Neo4j (SDN) uses Reactive Streams and Project Reactor to perform data operations as publishers such as **Mono** and **Flux**. Because a publisher only begins executing upon subscription, reactive tests need to verify both the signals emitted by the publisher and the final data state in Neo4j.

**StepVerifier** helps control subscription, demand, emitted items, errors, and completion signals. When testing transactions, merely verifying that the publisher returned an entity is not enough: you must wait for the transaction to complete, then re-read the data with an independent subscription to prove that the changes committed. For error cases, verify that earlier writes rolled back and are no longer visible in the database.

This lesson focuses on writing integration tests for reactive repositories and ReactiveNeo4jClient, using StepVerifier to assert signals, verifying commit/rollback via TransactionalOperator, and designing tests that do not depend on specific threads or arbitrary execution order.

## Lifecycle of a reactive publisher in a test

A reactive repository call typically only constructs a publisher. The database query executes when the publisher is subscribed to. Therefore, merely calling the method without subscribing does not prove the operation occurred:

~~~java
Mono<Person> saveOperation = people.save(person);
// No subscription yet: the save operation has not been executed.
~~~

StepVerifier performs the subscription when verify is called. You can picture the test flow as follows:

~~~text
Test
 |
 | create Mono/Flux
 v
Reactive repository or ReactiveNeo4jClient
 |
 | publisher not yet running
 v
StepVerifier.verify(...)
 |
 | subscribe and send demand
 v
Reactive transaction manager
 |
 | commit or rollback
 v
Neo4j
 |
 | new read subscription
 v
StepVerifier verifies persisted state
~~~

Distinguish three moments in time:

1. **Publisher creation:** builds the pipeline; database access does not necessarily occur yet.
2. **Subscription:** the publisher begins executing and emits signals according to demand.
3. **Transaction completion:** the transaction manager commits or rolls back before the publisher is considered terminated under the transaction operator's contract.

In tests verifying commit, wait for the transaction-wrapped publisher to finish before issuing an independent read query. This ensures the subsequent read inspects the committed state rather than merely seeing data inside an open transaction.

## Preparing the integration test

An integration test needs to connect to a real Neo4j instance or a Neo4j test instance compatible with your project's Driver and SDN versions. You can use Testcontainers, Neo4j Test Harness, or a dedicated test database. Do not use mock repositories to conclude that a transaction committed or rolled back in the database.

Minimal domain example:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String fullName;

    protected Person() {
    }

    public Person(String employeeCode, String fullName) {
        this.employeeCode = employeeCode;
        this.fullName = fullName;
    }

    public String getEmployeeCode() {
        return employeeCode;
    }

    public String getFullName() {
        return fullName;
    }
}
~~~

Reactive repository:

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface PersonRepository
        extends ReactiveNeo4jRepository<Person, String> {
}
~~~

To test a transaction writing multiple nodes, add a Project entity and its corresponding repository:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Project")
public class Project {

    @Id
    private String projectCode;

    private String name;

    protected Project() {
    }

    public Project(String projectCode, String name) {
        this.projectCode = projectCode;
        this.name = name;
    }

    public String getProjectCode() {
        return projectCode;
    }

    public String getName() {
        return name;
    }
}
~~~

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface ProjectRepository
        extends ReactiveNeo4jRepository<Project, String> {
}
~~~

Tests should use unique IDs to prevent data from prior runs from skewing results:

~~~java
String employeeCode = "test-" + UUID.randomUUID();
Person person = new Person(employeeCode, "Lan Nguyen");
~~~

In CI environments, provision an isolated database or container per test suite, or clean up test data using a well-managed label/namespace. Avoid wiping an entire shared graph if the database holds data from other processes.

## Creating a TransactionalOperator for reactive Neo4j

In a reactive SDN application, the transaction manager is **ReactiveNeo4jTransactionManager**. You can create a **TransactionalOperator** from this transaction manager to wrap publishers:

~~~java
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

TransactionalOperator transactions =
    TransactionalOperator.create(reactiveNeo4jTransactionManager);
~~~

In an integration test using a Spring context, inject the transaction manager configured by SDN:

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;
import org.junit.jupiter.api.BeforeEach;

@SpringBootTest
class ReactiveTransactionIntegrationTest {

    @Autowired
    PersonRepository people;

    @Autowired
    ReactiveNeo4jTransactionManager transactionManager;

    private TransactionalOperator transactions;

    @BeforeEach
    void setUp() {
        transactions = TransactionalOperator.create(transactionManager);
    }
}
~~~

This illustrates the test structure. The project needs its own Neo4j test connection configuration and corresponding test dependencies. If the application has multiple reactive transaction managers, inject the specific Neo4j bean using a qualifier instead of relying on automatic selection.

Do not create a new transaction manager inside each test. Use the manager that the Spring context's repositories and ReactiveNeo4jClient use; if components use different managers or drivers, they may not participate in the same transaction.

## Verifying publishers with StepVerifier

StepVerifier lets you declare expected signals sequentially. Common operations:

| API | Purpose |
|---|---|
| create(publisher) | Create verifier and prepare subscription |
| expectNext(value) | Expect an item equal to the specified value |
| expectNextMatches(predicate) | Check an item against a predicate |
| assertNext(consumer) | Run assertions on the next item |
| expectNextCount(n) | Expect an exact number of items |
| expectError(type) | Expect an error of the specified type |
| expectErrorMatches(predicate) | Check an error using a predicate |
| expectComplete() | Expect the completion signal |
| thenRequest(n) | Request n more items |
| thenCancel() | Cancel the subscription |
| verify(timeout) | Execute the scenario with a wait timeout |

Example verifying a repository method returns the expected Person:

~~~java
StepVerifier.create(people.findById(employeeCode))
    .assertNext(found -> {
        assertThat(found.getEmployeeCode()).isEqualTo(employeeCode);
        assertThat(found.getFullName()).isEqualTo("Lan Nguyen");
    })
    .verifyComplete();
~~~

When you need to bound execution time for tests that could hang due to connections or queries, use verify with a timeout:

~~~java
StepVerifier.create(people.findById(employeeCode))
    .expectNextMatches(person ->
        person.getEmployeeCode().equals(employeeCode)
    )
    .expectComplete()
    .verify(Duration.ofSeconds(10));
~~~

Avoid setting timeouts too short, which causes flaky tests under heavy CI load. Choose timeouts based on database startup time, network latency, and test environment limits.

## Verifying data after transaction commit

A commit test should perform two separate steps:

1. Write data inside TransactionalOperator and wait for the publisher to finish successfully.
2. After the verifier completes, open a new subscription to re-read via the repository.

Example:

~~~java
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ReactiveCommitIntegrationTest {

    @Autowired
    PersonRepository people;

    @Autowired
    ReactiveNeo4jTransactionManager transactionManager;

    @Test
    void savesPersonAndReadsItAfterCommit() {
        TransactionalOperator transactions =
            TransactionalOperator.create(transactionManager);

        String employeeCode = "test-" + UUID.randomUUID();
        Person person = new Person(employeeCode, "Lan Nguyen");

        Mono<Person> write = transactions.transactional(
            people.save(person)
                .thenReturn(person)
        );

        StepVerifier.create(write)
            .expectNextMatches(saved ->
                saved.getEmployeeCode().equals(employeeCode)
            )
            .expectComplete()
            .verify(Duration.ofSeconds(10));

        // This is a new subscription, after the transaction above has completed.
        StepVerifier.create(people.findById(employeeCode))
            .assertNext(found -> {
                assertThat(found.getEmployeeCode()).isEqualTo(employeeCode);
                assertThat(found.getFullName()).isEqualTo("Lan Nguyen");
            })
            .expectComplete()
            .verify(Duration.ofSeconds(10));

        StepVerifier.create(people.deleteById(employeeCode))
            .verifyComplete();
    }
}
~~~

**verify(...)** waits for the publisher wrapped by TransactionalOperator to finish. For a successful transaction, the transaction manager completes the commit before the termination signal is forwarded to the verifier. The subsequent **findById** query creates an independent subscription and verifies that the data can be read back from Neo4j.

Do not rely solely on the object returned from save as proof of commit. That object may simply reflect in-memory values or data visible inside the current transaction. An independent read after commit is what checks the persisted state.

If using a Neo4j cluster with read routing, ensure the test reads with appropriate causal consistency/bookmarking so the read query sees the newly committed transaction. When testing against a single Neo4j instance, replica routing issues typically do not arise.

## Testing multiple operations in the same transaction

A transaction often involves multiple repository operations. Tests should verify that all required data is present after commit:

~~~java
Mono<Person> writeAggregate = transactions.transactional(
    people.save(person)
        .then(projects.save(project))
        .thenReturn(person)
);

StepVerifier.create(writeAggregate)
    .expectNextMatches(saved ->
        saved.getEmployeeCode().equals(person.getEmployeeCode())
    )
    .expectComplete()
    .verify(Duration.ofSeconds(10));

StepVerifier.create(people.findById(person.getEmployeeCode()))
    .expectNextMatches(saved ->
        saved.getFullName().equals(person.getFullName())
    )
    .expectComplete()
    .verify(Duration.ofSeconds(10));

StepVerifier.create(projects.findById(project.getProjectCode()))
    .expectNextMatches(saved ->
        saved.getName().equals(project.getName())
    )
    .expectComplete()
    .verify(Duration.ofSeconds(10));
~~~

Both save calls live in the same publisher wrapped by a single TransactionalOperator, so they participate in the same reactive transaction provided the repositories use the same ReactiveNeo4jTransactionManager. The two subsequent read queries verify that both nodes exist after commit.

If the use case also creates a relationship with ReactiveNeo4jClient, include the relationship creation query in the same pipeline and transaction context. After commit, use an independent read query to verify both endpoints and the relationship. Checking only that both nodes exist does not prove the relationship was persisted.

## Testing rollback when the publisher emits an error

To test atomicity, build a publisher that executes one or more writes and then emits an error. TransactionalOperator receives the error signal and rolls back the transaction:

~~~java
@Test
void rollsBackWritesWhenPublisherFails() {
    String employeeCode = "test-" + UUID.randomUUID();
    Person person = new Person(employeeCode, "Rollback Candidate");

    Mono<Void> writeAndFail = transactions.transactional(
        people.save(person)
            .then(Mono.<Void>error(
                new IllegalStateException("force rollback")
            ))
    );

    StepVerifier.create(writeAndFail)
        .expectError(IllegalStateException.class)
        .verify(Duration.ofSeconds(10));

    // Read with a new subscription after the rollback has completed.
    StepVerifier.create(people.findById(employeeCode))
        .verifyComplete();
}
~~~

The test verifies two things: the publisher terminated with the expected error, and an independent query does not find the Person. Checking only the error without re-reading the database does not prove that the prior write rolled back.

You can extend the test to two save operations:

~~~java
Mono<Void> writeTwoNodesAndFail = transactions.transactional(
    people.save(person)
        .then(projects.save(project))
        .then(Mono.<Void>error(
            new IllegalStateException("fail after both writes")
        ))
);
~~~

After verifying the error, re-read both Person and Project. Neither should exist if all operations participated in the same transaction manager and the transaction rolled back.

If the exception originates from a constraint violation or Cypher error, inspect the actual exception propagated through Reactor. Some errors may be wrapped in Spring Data or Driver exceptions; in that case use **expectErrorMatches** to check the root error type or cause chain instead of assuming every error has the same class.

## Verifying rollback-only

Not every business failure needs to emit an exception. A reactive transaction callback can be marked rollback-only through the transaction status when using the appropriate Spring API. For simple tests, you can simulate a rejection condition using a publisher error since that is the common and explicit path.

When you need to verify rollback-only while still returning a business result, use TransactionalOperator's callback API with ReactiveTransaction:

~~~java
Flux<Boolean> rejected = transactions.execute(status ->
    people.save(person)
        .then(Mono.fromSupplier(() -> {
            status.setRollbackOnly();
            return false;
        }))
);

StepVerifier.create(rejected)
    .expectNext(false)
    .expectComplete()
    .verify(Duration.ofSeconds(10));
~~~

The callback receives the transaction status in the Reactor Context. Once status is marked rollback-only, the transaction does not commit even though the callback publisher completes normally. The `false` result is still emitted to the subscriber; after the verifier finishes, re-read with an independent subscription to confirm that the Person does not exist.

~~~java
StepVerifier.create(people.findById(person.getEmployeeCode()))
    .verifyComplete();
~~~

Verify the callback API signature for the Spring Framework version in use. If your project does not use this overload, place the rollback-only marking logic in the corresponding reactive transaction callback for that version, or use a publisher error to test the rollback path.

## Testing demand and cancellation

StepVerifier can start with an initial demand of 0 and request items incrementally:

~~~java
StepVerifier.create(people.findAll(), 0)
    .thenRequest(1)
    .expectNextCount(1)
    .thenRequest(2)
    .expectNextCount(2)
    .thenCancel()
    .verify(Duration.ofSeconds(10));
~~~

This test requires a fixture with at least four Person records. It verifies that the pipeline emits items only upon demand and that the subscriber can cancel after receiving three items while the publisher still has remaining data.

If the publisher is wrapped in a transaction, cancellation is also a termination signal that must be tested. Spring's reactive transactions treat cancel as a rollback trigger; the subscriber does not convey a cancellation reason to the transaction manager. Operators such as take(n), next(), or timeout can emit cancel once they have received enough items or timed out. Therefore, when wrapping a multi-element Flux in a transaction, consume the full output if committing is the goal. If cancelling deliberately, verify cleanup and database state afterward; do not treat thenCancel() alone as proof of rollback without re-reading state.

Example using take(1) to cancel a write batch after the first element:

~~~java
Flux<Person> batchWrite = transactions.transactional(
    Flux.just(first, second, third)
        .concatMap(people::save)
);

StepVerifier.create(batchWrite.take(1))
    .expectNextMatches(saved ->
        saved.getEmployeeCode().equals(first.getEmployeeCode())
    )
    .verifyComplete();

// take(1) cancelled upstream; the transaction rolled back.
StepVerifier.create(people.findById(first.getEmployeeCode()))
    .verifyComplete();
~~~

In this example, the source has multiple elements so take(1) completes downstream by cancelling upstream. TransactionalOperator receives the cancel signal and rolls back; the subsequent read query confirms that even the first node was not committed. If you replaced the source with a Mono or a single-element Flux, the publisher could complete naturally and commit, so the test must have multiple elements to genuinely test cancellation.

Demand tests should be kept separate from commit/rollback tests so each test clearly proves a single behavior. Do not use onBackpressureDrop in transaction test pipelines if business requirements demand that every write command be executed.

## Testing ReactiveNeo4jClient inside a transaction

Repositories are not the only way to manipulate the graph. ReactiveNeo4jClient also participates in reactive transactions when sharing the same SDN configuration and transaction manager.

Example writing nodes via repositories and then creating a relationship with Cypher inside the same transaction:

~~~java
Mono<Person> createAndLink = transactions.transactional(
    people.save(person)
        .then(projects.save(project))
        .then(
            client.query("""
                MATCH (p:Person {employeeCode: $employeeCode})
                MATCH (pr:Project {projectCode: $projectCode})
                MERGE (p)-[:WORKS_ON]->(pr)
                """)
                .bind(person.getEmployeeCode()).to("employeeCode")
                .bind(project.getProjectCode()).to("projectCode")
                .run()
        )
        .thenReturn(person)
);
~~~

After the verifier confirms the publisher completed, use an independent read query to verify the pattern:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
      -[:WORKS_ON]->
      (pr:Project {projectCode: $projectCode})
RETURN count(*) AS relationshipCount;
~~~

The expected result is 1 if the relationship was created once. If the relationship query could return multiple rows due to duplicate data in the graph, use data constraints and explicit match criteria so the test remains deterministic.

If testing rollback, intentionally emit an error after the relationship creation query and then re-read the graph. Both the nodes and the relationship created in that transaction must be absent. This verifies that both entity-mapping operations and Cypher operations participate together in one transaction.

## Cleaning up test data and avoiding test interdependence

Each test should generate unique IDs using a UUID or a dedicated test namespace. This avoids collisions when tests run in parallel and prevents accidentally reading leftover data from previous runs.

Several guidelines:

- Do not reuse hardcoded employee codes across tests that run concurrently.
- Do not wipe an entire shared database in every test.
- Clean up test nodes after completion using a reactive repository or a scoped query.
- Use a dedicated database/container for the test suite when a full reset is needed.
- If relationships exist, delete using the appropriate model and detach policy; avoid leaving orphan related nodes behind.
- Ensure rollback tests do not rely on data created by an earlier commit test.

Do not place a reactive test inside a test-framework imperative transaction assuming it will wrap the publisher. Reactive transactions use Reactor Context and ReactiveTransactionManager; create the transaction directly inside the reactive pipeline using TransactionalOperator or the corresponding reactive mechanism. For commit tests, let the transaction genuinely finish before re-reading.

## Common pitfalls

| Pitfall | Consequence | Resolution |
|---|---|---|
| Calling a repository method without subscribing | No proof the query executed | Use StepVerifier to subscribe |
| Asserting only the entity returned from save | Does not prove the transaction committed | Re-read with an independent subscription after verify |
| Asserting an error without checking the database | Does not prove rollback occurred | Re-read and verify the node/relationship does not exist |
| Using an imperative transaction manager for reactive repositories | Publisher does not join the proper transaction | Use ReactiveNeo4jTransactionManager |
| Repository and client use different managers/drivers | Operations may commit independently | Use the same configuration and transaction manager |
| Calling subscribe() manually inside a service | Detaches execution flow from the verifier and transaction context | Return Mono/Flux to the caller |
| Using a timeout that is too short | Flaky test failures in CI | Pick timeouts matching environment and database startup |
| Tests using hardcoded IDs | Collisions on parallel or repeated runs | Generate unique IDs per test |
| Relying on data from another test | Results depend on execution order | Build isolated fixtures and clean up data |
| Using imperative `@Transactional` at the test level | Does not guarantee management of reactive publishers | Use TransactionalOperator inside the pipeline |
| Cancelling a subscription and immediately asserting rollback | May check before cleanup finishes | Wait for cleanup signals and verify database state |
| Checking only both nodes and ignoring the relationship | Misses an uncommitted relationship | Re-read the full graph pattern |

## Hands-on exercises

Using the reactive `PersonRepository` and `ProjectRepository`, complete the following:

1. Create an integration test connecting to a Neo4j test instance.
2. Inject ReactiveNeo4jTransactionManager and create a TransactionalOperator.
3. Use StepVerifier to verify a Mono emits the expected Person and completes.
4. Write a Person and a Project in the same transaction, wait for verify to finish, and then re-read each node.
5. Create a relationship with ReactiveNeo4jClient in the same transaction and verify it with an independent read query.
6. Emit an IllegalStateException after both writes; verify that neither node exists.
7. Create a test failing due to a constraint or Cypher error and inspect the exception delivered to StepVerifier.
8. Start StepVerifier with demand 0, request elements incrementally, and cancel the subscription.
9. Verify cleanup after cancellation when the publisher is inside a transaction.
10. Use UUIDs to generate test data and design cleanup that does not delete other tests' data.
11. Run tests in parallel and verify there are no ID collisions or ordering dependencies.
12. Explain why the result returned from save cannot replace an independent read after commit.

When testing reactive transactions in Spring Data Neo4j, verify both publisher signals and the graph state after the transaction ends. StepVerifier checks demand, items, errors, and completion; reading via a new subscription confirms commit; and emitting an error then re-reading the database proves rollback. Use a properly configured ReactiveNeo4jTransactionManager, keep operations within the same Reactor Context, and isolate test data so results stay repeatable.

Official references:

- [Spring Data Neo4j - Reactive transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
- [Spring Framework - Reactive transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [TransactionalOperator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/reactive/TransactionalOperator.html)
- [Project Reactor - Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
- [Neo4j Java Driver - Reactive programming](https://neo4j.com/docs/java-manual/current/reactive/)
