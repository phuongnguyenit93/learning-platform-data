# Distinguishing Test Rollback Behavior from Actual Post-Commit Results

When testing Spring Data Neo4j, a test may read data it just wrote and still finish with that data absent from the database. The typical reason is that the test is running inside a Spring TestContext **test-managed transaction**, which rolls back by default after the test completes.

This behavior differs from a transaction opened by an application service. A service annotated with `@Transactional` can commit successfully when the method returns, or roll back when a runtime exception escapes the transaction boundary. To verify actual post-commit results, a test must observe the database from a new transaction after the write transaction has completed.

## 1. Two Types of Transactions to Distinguish

In synchronous Spring Data Neo4j integration tests, two types of transactions commonly appear:

| Transaction Type | Who Starts It? | When Does It End? | Default |
|---|---|---|---|
| Test-managed transaction | Spring TestContext when a test method/class is configured with `@Transactional` | After the test method | Rollback |
| Application transaction | Spring transaction proxy when a service/repository has `@Transactional` | When the transactional method finishes | Commit on success; roll back per rollback rules on failure |

The test-managed transaction belongs to Spring Framework's testing support. It helps isolate data between tests by rolling back changes after each method. Transactions opened by services represent application behavior and must be tested at the service's real commit/rollback boundary.

With default `REQUIRED` propagation, a service method invoked while a test-managed transaction is active joins the existing transaction. In that case, the service method returning does not mean data has committed; the outer test transaction is still open.

Spring TestContext must select the right `PlatformTransactionManager` to open the test-managed transaction. If the application has multiple transaction managers, specify the appropriate Neo4j manager in `@Transactional` on the test and service using the exact bean name declared in the application. If a test slice or custom annotation carries `@Transactional` as a meta-annotation, it can also open a transaction even if the test method does not declare the annotation directly.

## 2. Why Can a Test Read Data Yet the Database Does Not Keep It?

Suppose the test is annotated with `@Transactional`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class PersonRepositoryTest {

    @Autowired
    PersonRepository repository;

    @Test
    @Transactional
    void savesPerson() {
        repository.save(new Person("P-100", "An"));

        assertThat(repository.findById("P-100")).isPresent();
    }
}
```

While the method runs, `save` and `findById` both participate in the test-managed transaction. The test sees the newly written data because it reads within the same transaction. After the method finishes, Spring TestContext rolls back the transaction, so the `Person` node is not retained in the database.

The assertion above only proves that a read sees changes made inside the current transaction. It does not prove that the transaction committed or that another session can read the data.

## 3. Spring TestContext Default Rollback

When a test method or test class is annotated with `@Transactional`, Spring TestContext opens a test-managed transaction before running the method. After the method finishes, the transaction rolls back by default.

This behavior can be stated explicitly with `@Rollback`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.Rollback;
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional
@Rollback(true)
void changesAreRolledBackAfterTest() {
    repository.save(new Person("P-101", "Binh"));
}
```

`@Rollback(true)` is the default for test-managed transactions, so writing this annotation is optional. Writing it explicitly can be useful for documenting the test's intent.

`@Commit` or `@Rollback(false)` instructs Spring to commit the test-managed transaction after the method finishes. However, that commit occurs during test teardown, after the method body has already finished running. If you need to read from a new transaction inside the same test method after committing, use `TestTransaction` as shown later.

## 4. When Does a Service's Application Transaction Commit?

A service method annotated with `@Transactional` typically starts a transaction when invoked through a Spring proxy. If there is no outer transaction, the proxy opens a new transaction and commits before returning the result to the caller when the method completes normally. If the method joins an existing `REQUIRED` transaction, the method only finishes its own work; the outer transaction still controls when commit happens. If a runtime exception or `Error` escapes the transaction boundary, the transaction rolls back by default.

Entity and repository example:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Version
    private Long version;

    private String name;

    protected Person() {
    }

    public Person(String personId, String name) {
        this.personId = personId;
        this.name = name;
    }

    public String getPersonId() {
        return personId;
    }

    public String getName() {
        return name;
    }
}
```

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

`personId` is an application-assigned ID. `@Version Long` stays `null` on a new entity and is managed by SDN on save; it supports new-entity detection along with optimistic locking. Never assign the version manually in a service.

Service creating data and a flow that intentionally throws an error after saving:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository repository;

    public PersonService(PersonRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Person create(String personId, String name) {
        return repository.save(new Person(personId, name));
    }

    @Transactional
    public void createThenFail(String personId) {
        repository.save(new Person(personId, "Rollback candidate"));
        throw new IllegalStateException("Simulated failure after save");
    }
}
```

When `create` is called via the Spring proxy with no outer transaction, the service transaction commits before the caller receives `Person`. When `createThenFail` throws `IllegalStateException`, the exception escapes the proxy so the transaction rolls back, including the `repository.save` operation that participated in that transaction.

## 5. Verifying Actual Commit Using a Test Without @Transactional

To confirm that a service transaction genuinely commits, do not open a test-managed transaction around the test method. Call the Spring-injected service bean, wait for the method to return, and then read back with a fresh repository call:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class PersonCommitIntegrationTest {

    @Autowired
    private PersonService personService;

    @Autowired
    private PersonRepository personRepository;

    @Test
    void dataIsVisibleAfterServiceTransactionCommits() {
        String personId = "commit-" + UUID.randomUUID();

        try {
            Person saved = personService.create(personId, "An");

            assertThat(saved.getPersonId()).isEqualTo(personId);
            assertThat(personRepository.findById(personId))
                .get()
                .extracting(Person::getName)
                .isEqualTo("An");
        } finally {
            personRepository.deleteById(personId);
        }
    }
}
```

The test has no `@Transactional`, so `personService.create` runs the application transaction and commits when the method ends. The subsequent `findById` runs outside the write transaction, so the assertion verifies committed data.

Random IDs keep runs from colliding on data. The `finally` block deletes the node so the test leaves no leftover data; deletion also runs in the repository's own transaction.

Ensure `personService` is a Spring-injected bean. If you instantiate the service directly via `new PersonService(...)`, the call bypasses the transaction proxy and the test no longer verifies `@Transactional` behavior.

## 6. Verifying Actual Service Rollback

Service rollback should be tested under the same principle: the test opens no outer transaction, calls the service method, catches the exception on the caller side, and then reads back in a new transaction.

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class PersonRollbackIntegrationTest {

    @Autowired
    private PersonService personService;

    @Autowired
    private PersonRepository personRepository;

    @Test
    void rollsBackWritesWhenRuntimeExceptionEscapesService() {
        String personId = "rollback-" + UUID.randomUUID();

        assertThatThrownBy(() -> personService.createThenFail(personId))
            .isInstanceOf(IllegalStateException.class);

        assertThat(personRepository.findById(personId)).isEmpty();
    }
}
```

After `createThenFail` throws the exception, the Spring transaction interceptor rolls back the transaction before the exception reaches the test. `findById` is then called in a fresh read transaction and confirms the node does not exist.

If the test method itself is annotated with `@Transactional`, a service with `REQUIRED` propagation joins the test's transaction. In that case, catching the exception and reading immediately inside the same transaction can still see uncommitted data; that assertion does not prove post-rollback state. Remove `@Transactional` from the test when verifying a service's real transaction boundary.

## 7. Using TestTransaction to Explicitly Commit a Test-Managed Transaction

Sometimes a test needs a transaction to prepare data yet still wants to verify post-commit state within the same method. Spring TestContext provides `TestTransaction` for explicitly ending the test-managed transaction:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ExplicitCommitIntegrationTest {

    @Autowired
    private PersonService personService;

    @Autowired
    private PersonRepository personRepository;

    @Test
    @Transactional
    void canReadFromANewTransactionAfterExplicitCommit() {
        String personId = "explicit-commit-" + UUID.randomUUID();

        personService.create(personId, "Chi");

        TestTransaction.flagForCommit();
        TestTransaction.end();

        try {
            assertThat(personRepository.findById(personId)).isPresent();
        } finally {
            personRepository.deleteById(personId);
        }
    }
}
```

`TestTransaction.flagForCommit()` changes the outcome of the current test-managed transaction. `TestTransaction.end()` ends the transaction right at the call site and commits the changes. Afterward, `findById` runs in a new repository transaction rather than reading from the just-ended test transaction.

Only call `TestTransaction` when Spring TestContext has opened a test-managed transaction. If the test has no active transaction, `TestTransaction.end()` is not a way to commit an application transaction and will fail reporting no active transaction.

Because the test committed explicitly, the default end-of-test rollback cannot undo that data. Use a dedicated ID and clean up via `finally` or a reliable cleanup mechanism.

## 8. @Commit and @Rollback(false) Are Not the Same as TestTransaction.end()

`@Commit` and `@Rollback(false)` configure how Spring TestContext ends the test-managed transaction after the test method finishes:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.Commit;
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional
@Commit
void commitsChangesAfterTheTestMethod() {
    repository.save(new Person("P-200", "Dung"));
}
```

In this example, commit happens after the method body completes. You cannot call `findById` right after `save` and conclude the data has committed, because the read still executes inside the active test-managed transaction.

If you need to read after commit within the same test method, use `TestTransaction.flagForCommit()` followed by `TestTransaction.end()`. If you only want data retained after the test runs, `@Commit` or `@Rollback(false)` may be appropriate, provided you manage leftover data between runs yourself.

## 9. Rollback Rules of @Transactional

By default, Spring rolls back a transaction when a `RuntimeException` or `Error` escapes the transactional method. Checked exceptions do not trigger rollback by default.

Example requiring rollback when a checked exception is thrown:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(rollbackFor = BusinessRuleException.class)
public void createThenReject(String personId) throws BusinessRuleException {
    repository.save(new Person(personId, "Pending"));
    throw new BusinessRuleException("Business rule rejected the operation");
}
```

`BusinessRuleException` in this example is an application-defined checked exception extending `Exception`.

If you want to specify no rollback for a certain exception type, Spring supports `noRollbackFor`. Avoid this setting if write operations preceding the exception cannot safely stand on their own.

The exception must escape the transaction interceptor for rollback rules to take effect. If the service catches the exception and returns normally, the transaction may commit. If business requirements force catching the exception internally, you can mark the transaction rollback-only using the appropriate transaction API, though it is better to design errors to propagate past the transaction boundary.

## 10. Impact of Propagation on Test Outcomes

Propagation determines how a transactional method joins or starts a transaction:

| Propagation | Behavior in a Test with a Test-Managed Transaction |
|---|---|
| `REQUIRED` | Joins the test's transaction if one exists; changes usually roll back with the test |
| `REQUIRES_NEW` | Suspends the test transaction and opens an independent transaction; the new transaction can commit even if the outer test transaction rolls back |
| `MANDATORY` | Requires an existing transaction; fails if none exists |
| `SUPPORTS` | Joins a transaction if present; otherwise runs non-transactionally |
| `NOT_SUPPORTED` | Suspends the current transaction and runs outside any transaction |

A test annotated with `@Transactional` does not guarantee that every write in the call graph will roll back. If a service method uses `REQUIRES_NEW`, its independent transaction can commit and data will persist even after the outer test transaction rolls back.

When testing `REQUIRES_NEW`, re-read the data after both the service transaction and the test-managed transaction have ended. Explicit cleanup is also required because rolling back the outer transaction does not erase changes committed in the new transaction.

## 11. Verifying That Transactions Actually Open Through the Spring Proxy

`@Transactional` operates via Spring AOP proxies under standard configurations. Several call patterns can bypass the proxy:

- Instantiating the service directly with `new` instead of retrieving the bean from the Spring context.
- Calling another transactional method on the same instance via `this.otherMethod()` (self-invocation).
- Placing the annotation on a method not intercepted by the active proxy type and visibility/configuration rules.
- Invoking logic before Spring initializes the bean or after the bean has been destroyed.

In integration tests, inject the service bean via `@Autowired` or constructor injection. If a method needs its own transaction boundary, place it on a bean invoked through its proxy or extract it into a separate collaborator; never rely on self-invocation.

## 12. Inspecting Post-Commit Data Using Another Session

Reading via a repository after a service method returns normally opens a new transaction. If you want to inspect at the driver level, you can open a new session after commit:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public boolean existsInNewDriverSession(Driver driver, String personId) {
    try (Session session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        return session.executeRead(tx ->
            tx.run("MATCH (p:Person {personId: $personId}) RETURN count(p) > 0 AS found",
                    java.util.Map.of("personId", personId))
                .single()
                .get("found")
                .asBoolean()
        );
    }
}
```

This is an independent session that does not see uncommitted state from the write transaction. In a Neo4j cluster, this session maintains causal consistency only if initialized with the corresponding bookmark, such as bookmarks collected by the application via SDN's bookmark management mechanism. Sharing the `Driver` does not automatically transfer SDN bookmarks to sessions created directly via the Driver API. If an independent driver/session lacks bookmarks, a reader may lag behind replication; to test read-after-write on a cluster, pass the appropriate bookmark or route verification to the writer.

Usually, a repository read after the service transaction commits is enough to verify application behavior. Open a separate driver session only when explicitly verifying connection boundaries or integration with non-SDN components.

## 13. Test Rollback Does Not Replace Cleanup for Data Outside the Transaction

Rollback only undoes changes belonging to that Neo4j transaction. Actions outside the transaction such as sending emails, calling HTTP services, writing files, or publishing messages to systems not participating in the same transaction can still occur even if Neo4j rolls back.

In multi-component business tests, verify non-database side effects separately. If atomicity is needed between Neo4j and a message broker, a single Neo4j transaction does not automatically create a distributed transaction; design an outbox or suitable coordination mechanism instead.

For committed test data, use one of these cleanup strategies:

- Delete by unique ID after assertions finish.
- Use an isolated database/schema per test suite or test run.
- Create namespaced fixtures and delete the entire fixture by namespace after the test.

Do not rely on test-managed transaction rollback to clean up data written by `REQUIRES_NEW`, independent sessions, or Cypher operations executed outside that transaction.

## 14. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Test sees node after `save`, yet node disappears after test | Default test-managed transaction rollback | Distinguish in-transaction assertions from post-commit checks |
| Test catches exception yet still reads the node | Exception was caught inside test-managed transaction; data is not rolled back until the transaction ends | Verify from a test without `@Transactional` after the service proxy rolls back |
| Test assumes service committed when method returned | Service joined the outer test transaction via `REQUIRED` | Run test without test-managed transaction or end transaction via `TestTransaction` |
| Test rolls back yet data still exists | Service uses `REQUIRES_NEW` or wrote via a separate committed session | Check propagation and clean up independent transactions |
| Checked exception does not roll back | Spring rolls back by default only for unchecked exceptions and `Error` | Use `rollbackFor` for checked exceptions requiring rollback |
| Runtime exception caught inside service yet data still commits | Exception never escaped the transaction interceptor | Rethrow the exception or mark the transaction rollback-only |
| `@Transactional` has no effect in test | Service instantiated via `new` or self-invocation bypassed the proxy | Use Spring-managed beans and call via proxy |
| Committed test data causes next test to fail | Used `@Commit`, `@Rollback(false)`, or `TestTransaction.end()` without cleanup | Use unique IDs and clean up inside `finally` |
| New session on cluster reads stale data | Session lacks causal bookmark and reader lags | Pass bookmark or read from writer in read-after-write tests |

## 15. Workflow for Testing Rollback and Commit

1. Confirm the test uses real Neo4j or an integration environment with equivalent transaction semantics; mocked repositories cannot prove database rollback.
2. Check whether the test method has `@Transactional` or a meta-annotation opening a test-managed transaction.
3. Inspect the service method's propagation, especially `REQUIRED` and `REQUIRES_NEW`.
4. To test service commit/rollback, prefer test methods without a test-managed transaction.
5. Call the Spring-injected service bean so the transaction proxy actually executes.
6. For rollback, let a runtime exception escape the service proxy and then read back via a new repository call.
7. For commit, invoke the service method successfully and then read back via a new repository call after the method returns.
8. If a test-managed transaction is needed, call `TestTransaction.flagForCommit()` and `TestTransaction.end()` before checking from a new transaction.
9. Test rollback rules for checked exceptions and exceptions caught inside the service.
10. Use unique IDs, clean up all committed data, and verify external side effects separately.
11. If checking via an independent session on a cluster, ensure causal bookmarks or read from the writer.

## 16. Takeaways

Spring TestContext's test-managed transaction typically rolls back after each test method; it allows a test to read freshly written data while leaving no data behind after the test. A `@Transactional` service's application transaction commits when the method returns normally and rolls back per rollback rules when a matching exception escapes the transaction boundary.

To verify actual post-commit results, run tests without test-level `@Transactional`, invoke the service bean via its Spring proxy, and read back through a repository in a new transaction. To explicitly finish a test-managed transaction mid-test, use `TestTransaction.flagForCommit()` and `TestTransaction.end()` before re-reading. Watch out for `REQUIRES_NEW`, checked exceptions, self-invocation, and committed data requiring cleanup; test rollback cannot undo independent transactions or side effects outside Neo4j.

## References

- [Spring Framework – TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework – Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework – Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)
- [Spring Data Neo4j – Transactions](https://docs.spring.io/spring-data/neo4j/reference/transactions.html)
- [Neo4j Java Driver – Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
