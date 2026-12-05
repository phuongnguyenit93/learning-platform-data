# Programmatic Transaction Management with TransactionTemplate

Spring Data Neo4j (SDN) supports managing transactions in two common ways: declaring boundaries with `@Transactional` or controlling them explicitly with `TransactionTemplate`. With the latter approach, the application specifies the exact block of code to run inside a transaction, receives a `TransactionStatus` to mark rollback, and retrieves the result right after the transaction finishes.

`TransactionTemplate` is especially useful when transaction boundaries depend on runtime conditions, when wrapping a block of logic inside a private method or an internal call within the same bean, or when running a group of `Neo4jClient`, `Neo4jTemplate`, and repository operations as a single unit of work. This lesson focuses on synchronous (imperative) SDN applications, covering template configuration, commit/rollback, propagation, read-only mode, and testing.

## TransactionTemplate in Synchronous SDN Applications

Neo4j is a transactional database. Write operations must execute inside a transaction; the driver can manage transactions automatically for certain single operations, but when a use case consists of multiple statements, a shared boundary is required so all of them commit or roll back together.

`TransactionTemplate` belongs to Spring Framework, not a Neo4j-specific API. It accepts a `PlatformTransactionManager` and invokes a callback inside a transaction managed by that transaction manager. In an imperative SDN application, the corresponding transaction manager is `Neo4jTransactionManager`.

SDN integrates the transaction manager with the Neo4j Java Driver. When a transaction is opened, Neo4j's native session and transaction are synchronized with the Spring transaction. Operations from repositories, `Neo4jTemplate`, and `Neo4jClient` using the same transaction configuration can join the active transaction on the current thread.

Execution flow:

~~~text
Service
  |
  v
TransactionTemplate.execute(...)
  |
  v
Neo4jTransactionManager
  |
  v
Neo4j transaction
  |
  +--> PersonRepository.save(...)
  |
  +--> ProjectRepository.save(...)
  |
  +--> Neo4jClient.query(...).run()
  |
  v
Callback finishes
  |
  +--> commit if successful
  |
  +--> rollback if an error occurs or marked rollback-only
~~~

The important point is that operations must use the right `Neo4jTransactionManager` and run in the same synchronous context. If a repository uses a different transaction manager or an operation is offloaded to another thread, it may fail to join the open transaction.

## Obtaining the Transaction Manager and Creating TransactionTemplate

In a Spring Boot application with SDN, auto-configuration typically creates a `Neo4jTransactionManager` bean named `neo4jTransactionManager` with alias `transactionManager`. If the application has only one `PlatformTransactionManager`, you can inject that interface type directly. If multiple transaction managers exist, specify the Neo4j bean with `@Qualifier`.

Example of creating the template in a service:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class PersonProvisioningService {

    private final TransactionTemplate transactionTemplate;
    private final PersonRepository people;
    private final ProjectRepository projects;
    private final Neo4jClient neo4jClient;

    public PersonProvisioningService(
            @Qualifier("neo4jTransactionManager")
            PlatformTransactionManager transactionManager,
            PersonRepository people,
            ProjectRepository projects,
            Neo4jClient neo4jClient) {

        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.people = people;
        this.projects = projects;
        this.neo4jClient = neo4jClient;
    }
}
~~~

`TransactionTemplate` is configured once in the constructor and reused across service calls. The template holds the transaction settings; each time `execute` or `executeWithoutResult` is called, it opens or joins a transaction according to the configured propagation.

If the project has only one transaction manager, the constructor can accept `PlatformTransactionManager` without a qualifier. If the project has multiple Neo4j drivers, multiple databases, or multiple transaction managers, inject the specific manager matching the `Neo4jClient` and repositories being used.

Minimal repositories in the example:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
~~~

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProjectRepository extends Neo4jRepository<Project, String> {
}
~~~

## Running Multiple Operations in One Transaction

Suppose an internal user provisioning use case needs to save a `Person`, save a default `Project`, and create a `WORKS_ON` relationship. If any operation fails, previously written data must be rolled back.

~~~java
public void provision(Person person, Project project) {

    transactionTemplate.executeWithoutResult(status -> {

        people.save(person);
        projects.save(project);

        neo4jClient.query("""
            MATCH (p:Person {employeeCode: $employeeCode})
            MATCH (pr:Project {projectCode: $projectCode})
            MERGE (p)-[:WORKS_ON]->(pr)
            """)
            .bind(person.getEmployeeCode()).to("employeeCode")
            .bind(project.getProjectCode()).to("projectCode")
            .run();
    });
}
~~~

Inside the callback:

1. `people.save(person)` saves the Person node.
2. `projects.save(project)` saves the Project node.
3. `Neo4jClient` creates or preserves the `WORKS_ON` relationship.
4. When the callback finishes normally, the template requests transaction commit.

`Neo4jClient` integrates with SDN transactions. When used inside the callback with the same transaction manager and driver/database configuration, the query joins the active transaction rather than creating an independent one. Therefore, if the third step throws an exception, the two earlier save operations are rolled back as well.

This example assumes the entities already have the corresponding identifier properties and getters. In a real application, validate input data and ensure both nodes were saved successfully before creating the relationship. `MERGE` avoids creating duplicate relationships matching the specified pattern, but it does not replace checking other business rules.

### Using execute When a Return Value Is Needed

`execute(TransactionCallback<T>)` returns the value provided by the callback:

~~~java
String employeeCode = transactionTemplate.execute(status -> {
    Person saved = people.save(person);
    projects.save(project);

    return saved.getEmployeeCode();
});
~~~

The template returns the result only after the callback completes and the transaction has been processed. If the callback throws an exception, the exception is propagated outward and the transaction rolls back according to the transaction manager's rules.

Use `executeWithoutResult(...)` when no return value is needed. Use `execute(...)` when you need to return an ID, record count, or business result after the transaction.

## Rollback on Errors

If the callback throws an unchecked exception such as `IllegalStateException`, `RuntimeException`, or `Error`, `TransactionTemplate` requests a rollback and propagates the exception outward:

~~~java
public void createThenFail(Person person) {

    transactionTemplate.executeWithoutResult(status -> {
        people.save(person);

        throw new IllegalStateException("Simulated failure");
    });
}
~~~

Once the exception escapes the callback, the transaction does not commit. The Person node saved inside the callback is rolled back as well if the save operation joined that same transaction.

You can mark rollback-only without throwing an exception:

~~~java
Boolean accepted = transactionTemplate.execute(status -> {
    people.save(person);

    if (!businessRuleAllows(person)) {
        status.setRollbackOnly();
        return false;
    }

    return true;
});
~~~

In this example, the callback returns `false` and marks the transaction rollback-only. The template does not commit the earlier changes. This approach fits when a rejection condition is a normal business outcome and the caller needs to receive the result for further handling.

Pay attention to catching exceptions directly inside the callback:

~~~java
transactionTemplate.executeWithoutResult(status -> {
    try {
        people.save(person);
        projects.save(project);
        performAdditionalWork();
    } catch (RuntimeException ex) {
        logFailure(ex);
        // If not rethrown and not marked rollback-only,
        // the callback may finish normally and the transaction commits.
        status.setRollbackOnly();
    }
});
~~~

If an exception is caught and not rethrown, the template has no way of knowing the callback encountered an error. Rethrow the exception or call `status.setRollbackOnly()` before ending the callback. Do not swallow errors and let the transaction commit unintentionally.

`TransactionTemplate` does not provide checked-exception rollback rules in the same way many developers configure `@Transactional(rollbackFor = ...)`. `TransactionCallback` typically signals failure via unchecked exceptions; if a checked exception must be handled, convert it into an appropriate unchecked exception or mark rollback-only before returning.

## Configuring Transaction Properties on the Template

You can configure propagation, timeout, and read-only mode before using the template:

~~~java
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

TransactionTemplate readOnlyTemplate =
    new TransactionTemplate(transactionManager);

readOnlyTemplate.setReadOnly(true);
readOnlyTemplate.setTimeout(10);

TransactionTemplate requiresNewTemplate =
    new TransactionTemplate(transactionManager);

requiresNewTemplate.setPropagationBehavior(
    TransactionDefinition.PROPAGATION_REQUIRES_NEW
);
~~~

Properties to know:

| Property | Meaning |
|---|---|
| `setPropagationBehavior(...)` | Chooses how to join or create a transaction |
| `setIsolationLevel(...)` | Requests an isolation level per Spring's abstraction; effective support depends on the transaction manager and database |
| `setTimeout(...)` | Sets the maximum duration in seconds if supported by the transaction manager |
| `setReadOnly(true)` | Marks the transaction read-only so the transaction manager and infrastructure can optimize execution |
| `setName(...)` | Assigns a transaction name to assist monitoring if the transaction manager uses this metadata |

Do not mutate the configuration of a shared template on a per-request basis. If you need a read template and a write template, create two instances with fixed configurations. For Neo4j, do not assume relational-database-named isolation levels produce equivalent behavior; adhere to the isolation supported by Neo4j and check the transaction manager of your version.

### Common Propagations

Propagation determines how the template behaves when the current thread already has a transaction:

| Propagation | Behavior |
|---|---|
| `PROPAGATION_REQUIRED` | Default; joins the current transaction or creates a new one if none exists |
| `PROPAGATION_REQUIRES_NEW` | Suspends the current transaction and opens a new independent transaction |
| `PROPAGATION_SUPPORTS` | Joins a transaction if one exists; otherwise runs without a new transaction |
| `PROPAGATION_MANDATORY` | Requires an existing transaction; throws an error if none exists |
| `PROPAGATION_NEVER` | Requires no active transaction |
| `PROPAGATION_NOT_SUPPORTED` | Suspends the current transaction and runs outside a transaction |

With `REQUIRED`, nested template calls using the same transaction manager normally join the existing transaction. If the outer transaction rolls back, operations in the joined transaction roll back as well.

`REQUIRES_NEW` creates an independent boundary. If the inner transaction commits and then the outer transaction rolls back, changes committed in the inner transaction still remain. Use this propagation deliberately—such as saving an audit record that must exist independently—and understand the data consistency implications.

Do not assume `NESTED` works for Neo4j. Nested transactions and savepoints are capabilities dependent on the transaction manager; do not assume Neo4j has savepoints like some relational database systems. Verify actual support in your SDN and Neo4j versions before designing workflows around nested semantics.

## Read-Only Transactions

A read-only transaction helps SDN and the driver select an appropriate execution path. This is especially helpful when Neo4j runs in a cluster with a primary and read replicas: marking read operations enables the infrastructure to route read queries more appropriately.

Example configuring a separate read-only template in the service constructor:

~~~java
private final TransactionTemplate readOnlyTemplate;

public PersonReadService(PlatformTransactionManager transactionManager) {
    this.readOnlyTemplate = new TransactionTemplate(transactionManager);
    this.readOnlyTemplate.setReadOnly(true);
}
~~~

Using the template to read via `Neo4jClient`:

~~~java
import java.util.Collection;

public Collection<Person> findActivePeople() {

    return readOnlyTemplate.execute(status ->
        neo4jClient.query("""
            MATCH (p:Person)
            WHERE p.active = true
            RETURN p
            ORDER BY p.fullName, p.employeeCode
            """)
            .fetchAs(Person.class)
            .all()
    );
}
~~~

`readOnlyTemplate` is configured once when initializing the service. The snippet uses `Collection<Person>` because `Neo4jClient.fetchAs(...).all()` returns a collection.

`readOnly = true` is metadata/a hint for the transaction manager and infrastructure. Do not treat it as an authorization mechanism or a substitute for database access permissions. A custom query could invoke a procedure with write side effects; the application must still control query contents and database user privileges.

## Combining TransactionTemplate with Repositories, Neo4jTemplate, and Neo4jClient

Synchronous SDN APIs can coordinate within the same transaction when they share the same transaction manager and connection context:

- **Repositories:** suited for aggregate-oriented entity operations and defined query methods.
- **Neo4jTemplate:** suited when entity mapping is needed while operating through a template API.
- **Neo4jClient:** suited when writing Cypher directly and mapping records manually.

Combining repositories and `Neo4jClient` was shown in an earlier section. With `Neo4jTemplate`, usage is similar:

~~~java
transactionTemplate.executeWithoutResult(status -> {
    neo4jTemplate.save(person);
    neo4jTemplate.save(project);

    neo4jClient.query("""
        MATCH (p:Person {employeeCode: $employeeCode})
        MATCH (pr:Project {projectCode: $projectCode})
        MERGE (p)-[:WORKS_ON]->(pr)
        """)
        .bind(person.getEmployeeCode()).to("employeeCode")
        .bind(project.getProjectCode()).to("projectCode")
        .run();
});
~~~

Do not manually open a separate `Driver.session()` and native transaction for individual operations if the goal is to join an open Spring transaction. Manually created sessions/transactions may not belong to the transaction managed by `Neo4jTransactionManager`. Use the integrated SDN APIs or the native transaction retrieval mechanism supported by SDN documentation for special cases.

## TransactionTemplate vs. @Transactional

Both approaches use Spring's transaction manager, yet express transaction boundaries differently:

| Criterion | `@Transactional` | `TransactionTemplate` |
|---|---|---|
| Declaration style | Annotation on class/method | Callback wrapping a block of code |
| Boundary | Typically per proxy-managed method | Exactly the `execute` block |
| Private methods | Not intercepted directly by proxy | Template can be called from private methods |
| Self-invocation | Internal calls within same bean bypass default proxy | Template still executes when called directly |
| Rollback-only | Via `TransactionAspectSupport` or throwing an exception | Via `TransactionStatus.setRollbackOnly()` |
| Propagation/read-only | Via annotation attributes | Via template configuration |
| Best suited for | Service methods with stable boundaries | Dynamic boundaries or explicit programmatic control |

Use `@Transactional` for service methods with stable boundaries where readability is desired. Use `TransactionTemplate` when you need explicit control over when a transaction starts/ends, when only part of a method requires a transaction, or when calling from private methods/self-invocation where proxies do not intercept.

Do not wrap every single repository call in a template if the repository already manages transactions appropriately. The primary value of the template is grouping multiple operations into one unit of work and controlling transactions right at the execution site.

## Threads, Lifetime, and Non-Database Side Effects

Synchronous SDN transactions are bound to the execution thread. Keep the entire callback on the same thread:

~~~java
transactionTemplate.executeWithoutResult(status -> {
    people.save(person);

    // Do not offload database operations to @Async,
    // CompletableFuture, or another thread pool here.
});
~~~

If an asynchronous task is spawned inside the callback, the new thread does not automatically inherit the open transaction. Writes on another thread may run in a separate transaction or without the intended transaction.

Keep transactions short and focused on database operations. Do not open a transaction and then wait for user input, make slow HTTP calls, send emails, or run long jobs. Side effects outside Neo4j do not automatically roll back with the graph transaction. If notifications must be emitted after commit, use transaction synchronization/after-commit events or the outbox pattern to avoid sending notifications for rolled-back data.

`TransactionTemplate` drives transactions for the passed-in transaction manager. If the callback writes to both Neo4j and a relational database, using `Neo4jTransactionManager` does not automatically create a distributed transaction ensuring atomicity across both systems. Design an outbox, saga, or appropriate distributed transaction solution if the business workflow requires coordinating multiple resources.

## Testing Commit and Rollback

Integration tests should verify the final state in Neo4j after the callback completes. For example, use Spring Boot tests with the Neo4j test harness or Testcontainers, and avoid wrapping the test in an outer transaction that causes assertion reads to still participate in the test transaction:

~~~java
@Test
void rollsBackAllWritesWhenCallbackFails() {
    Person person = new Person("E-01", "Lan Nguyen");

    assertThrows(IllegalStateException.class, () ->
        transactionTemplate.executeWithoutResult(status -> {
            people.save(person);
            projects.save(new Project("PR-01", "Graph Search"));

            throw new IllegalStateException("force rollback");
        })
    );

    assertThat(people.findById("E-01")).isEmpty();
    assertThat(projects.findById("PR-01")).isEmpty();
}
~~~

The test verifies that neither Person nor Project remains after rollback. Entity and repository setup must match your project's actual constructors. You can add tests for normal callback completion to confirm data is committed, and tests for `setRollbackOnly()` to confirm the callback returns while data is still not persisted.

Additional cases worth testing:

- Multiple repositories participating in one transaction.
- `Neo4jClient` sharing a transaction with repositories.
- Exception thrown in the final step rolling back earlier steps.
- Exception caught inside the callback while the transaction is marked rollback-only.
- Read-only transactions used for read queries.
- Template joining an outer transaction when using `REQUIRED` propagation.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Injecting the wrong `PlatformTransactionManager` | Repository and template may not share the same transaction | Specify `neo4jTransactionManager` when multiple managers exist |
| Each repository call runs its own transaction | Part of the use case may commit even if a later step fails | Wrap related operations in one `TransactionTemplate` |
| Using `Neo4jClient` configured with a different manager/driver/database | Query does not join the open transaction | Use the same SDN configuration and transaction manager |
| Catching an exception and ignoring it | Callback finishes normally and the transaction may commit | Rethrow the exception or call `setRollbackOnly()` |
| Using `REQUIRES_NEW` without understanding independent commits | Inner transaction may commit even if outer transaction rolls back | Only use when explicit independence is needed |
| Assuming nested transactions/savepoints exist | Partial rollback does not behave as designed | Check Neo4j transaction manager support |
| Calling the database on another thread inside the callback | Operation does not belong to the current transaction | Keep the callback synchronous on the same thread |
| Sending emails or calling HTTP inside a transaction | Transaction is prolonged; side effects do not roll back | Execute after commit or use an outbox |
| Treating read-only as write-prevention permission | Queries/procedures with side effects may still mutate depending on infrastructure | Control permissions and actual statements |
| Using synchronous TransactionTemplate in a reactive flow | Blocks threads and does not join reactive transactions | Use `ReactiveTransactionManager` and `TransactionalOperator` |

## Practice Exercises

Using the `Person` and `Project` entities, complete the following:

1. Inject Neo4j's `PlatformTransactionManager` and create a `TransactionTemplate`.
2. Write a service saving a Person, a Project, and a `WORKS_ON` relationship within a single callback.
3. Intentionally throw `IllegalStateException` after the last save operation; verify all changes roll back.
4. Try using `status.setRollbackOnly()` and returning a business result instead of throwing an exception.
5. Use `execute(...)` to return the employeeCode after commit.
6. Create a read-only template and use `Neo4jClient` to query the list of Person nodes.
7. Test `PROPAGATION_REQUIRES_NEW` inside a scenario with an outer transaction and observe commit independence upon rollback.
8. Call the template from a private method and compare it with calling a private method annotated with `@Transactional`.
9. Create an integration test verifying that repositories and Neo4jClient participate in the same transaction.
10. Explain why work running on another thread or an email sent before commit is not rolled back together with the Neo4j transaction.

When managing transactions programmatically in Spring Data Neo4j, pass the right `Neo4jTransactionManager` to `TransactionTemplate`, place related repository/template/client operations inside the same callback, and decide explicitly how to commit or roll back. Use `TransactionStatus` when marking rollback-only, keep callbacks synchronous and short, and choose propagation that aligns with your business boundaries.

Official reference documentation:

- [Spring Data Neo4j FAQ - TransactionTemplate and Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Framework - Programmatic transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
