# Propagating Transaction Boundaries Through Custom Methods

A custom repository method may perform multiple Neo4j operations within a single use case: updating a node, modifying relationship properties, and writing an audit node. If each operation ran in its own transaction, a failure in a later step could leave the graph in a partially updated state. Spring Data Neo4j (SDN) coordinates with Spring transaction management to group these operations inside a clear transaction boundary.

When customizing a repository, you need to determine which layer owns the transaction boundary, which methods join an existing transaction, and which methods require an independent transaction. `@Transactional` and its `propagation` attribute control how calls passing through services, repository fragments, `Neo4jTemplate`, and `Neo4jClient` participate in a transaction.

## 1. Where Does the Transaction Boundary Belong?

A transaction is a unit of work that must execute consistently. With SDN, a single Neo4j transaction can encompass multiple Cypher statements and multiple repository operations. If a step fails and the error triggers a rollback under Spring's rules, changes made within that transaction are rolled back together.

~~~mermaid
flowchart TD
    A[Controller] --> B[Service use case]
    B -->|@Transactional| C[Repository proxy]
    C --> D[Custom repository fragment]
    C --> E[Neo4jRepository / Template]
    D --> F[Neo4jClient]
    E --> G[Neo4j transaction manager]
    F --> G
    G --> H[(Neo4j transaction)]
~~~

The service layer is usually the right place for the transaction boundary because it knows the full set of business steps that must execute atomically. Repositories focus on data operations. A custom repository method can still declare its own transaction if it is called standalone or has specific propagation requirements.

## 2. Configuring the Neo4j Transaction Manager

In a Spring Boot application using `spring-boot-starter-data-neo4j`, auto-configuration creates the connection components and Neo4j transaction manager based on the configured `Driver`. SDN operations via Spring-managed repositories, templates, and clients can participate in this transaction.

A typical connection configuration resides in `application.yml`:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: secret-from-environment
    database: neo4j
~~~

If the application has multiple transaction managers—such as one for a relational database and one for Neo4j—specify the right manager in `@Transactional`. The `transactionManager` value must match the actual transaction manager bean name in the application context.

Example when the Neo4j transaction manager bean is named `neo4jTransactionManager`:

~~~java
@Transactional(transactionManager = "neo4jTransactionManager")
public void updateGraph() {
    // SDN operations belonging to the Neo4j transaction.
}
~~~

If there is only one matching transaction manager, `@Transactional` can be used without specifying a name. Do not assume a Neo4j transaction automatically spans operations on another database; local transactions in separate systems do not automatically form a distributed transaction.

## 3. Declaring a Custom Repository Fragment

Spring Data lets you extend a repository with a fragment interface and corresponding implementation class. For example, an operation to rename a person and record an audit entry can be placed in a separate fragment:

~~~java
import org.springframework.transaction.annotation.Transactional;

public interface PersonWriteOperations {

    @Transactional
    void renameAndRecord(String personKey, String newName, String message);
}
~~~

The main repository combines the fragment with `Neo4jRepository`:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, Long>, PersonWriteOperations {
}
~~~

The fragment implementation class uses the `Impl` suffix by Spring Data's default convention:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class PersonWriteOperationsImpl implements PersonWriteOperations {

    private final Neo4jClient neo4jClient;

    public PersonWriteOperationsImpl(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Override
    @Transactional
    public void renameAndRecord(
            String personKey, String newName, String message) {

        neo4jClient.query("""
                MATCH (p:Person {personKey: $personKey})
                SET p.name = $newName
                """)
            .bind(personKey).to("personKey")
            .bind(newName).to("newName")
            .run();

        neo4jClient.query("""
                MATCH (p:Person {personKey: $personKey})
                CREATE (p)-[:HAS_AUDIT {
                    action: 'RENAMED',
                    recordedAt: datetime()
                }]->(:Audit {message: $message})
                """)
            .bind(personKey).to("personKey")
            .bind(message).to("message")
            .run();
    }
}
~~~

In the example, `personKey` is an application-managed identifier property on the `Person` node; it is not Neo4j's internal ID. Both Cypher statements use the Spring-configured `Neo4jClient`. The `@Transactional` annotation on the fragment contract and implementation method makes explicit that the custom operation requires a transaction.

If the second statement fails with a runtime error, the transaction enclosing the method rolls back the name change from the first statement. Do not open an independent driver session or transaction inside the fragment if you want the statements to join the active Spring transaction.

## 4. Calling Custom Methods Inside a Service Transaction

A use case may call multiple repository methods. Placing the transaction at the service layer keeps all Neo4j operations within the same unit of work:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public void changeName(
            String personKey, String newName, String auditMessage) {

        people.renameAndRecord(personKey, newName, auditMessage);
    }
}
~~~

By default, `@Transactional` uses `REQUIRED` propagation. When the service has already started a transaction, calling `renameAndRecord` with `REQUIRED` joins the active transaction instead of opening an independent one. Both Cypher statements in the fragment and any other repository operations invoked in the same use case can commit or roll back together.

If the custom method is called standalone without an outer transaction, `REQUIRED` creates a new transaction for that method. Thus, the same method can join a caller's transaction or establish its own boundary when invoked directly.

## 5. Common Propagation Modes

`Propagation` defines how a method behaves when a transaction is already active:

| Propagation | Behavior | When appropriate |
|---|---|---|
| `REQUIRED` | Joins the existing transaction; creates a new one if none exists | Default for most use cases requiring atomicity |
| `REQUIRES_NEW` | Suspends the existing transaction and creates an independent transaction | An operation must commit/roll back independently of the outer use case |
| `MANDATORY` | Requires an existing transaction; throws an exception if none exists | The method is only valid when called inside a use case that already opened a transaction |
| `SUPPORTS` | Joins if a transaction exists; otherwise runs without a new transaction | Operations that can run with or without a transaction depending on context |
| `NOT_SUPPORTED` | Suspends the existing transaction and runs non-transactionally | Work intentionally executed outside a transaction |
| `NEVER` | Requires no active transaction; throws an exception if one exists | Methods not permitted to run inside a transaction |

For most graph update operations requiring atomicity, start with `REQUIRED`. Other propagation modes alter commit and rollback boundaries, so choose them based on explicit business requirements.

## 6. When to Use `REQUIRES_NEW`?

`REQUIRES_NEW` creates a transaction independent of the outer transaction. For example, an audit record may need to be persisted even if the main use case rolls back:

~~~java
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class AuditRepository {

    private final Neo4jClient neo4jClient;

    public AuditRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String personKey, String message) {
        neo4jClient.query("""
                CREATE (:Audit {
                    personKey: $personKey,
                    message: $message,
                    recordedAt: datetime()
                })
                """)
            .bind(personKey).to("personKey")
            .bind(message).to("message")
            .run();
    }
}
~~~

If the outer transaction rolls back after the independent audit transaction has committed, the audit record remains persisted. This behavior is intentional and differs from writing the audit entry within the same transaction.

Do not use `REQUIRES_NEW` for a step that must succeed or fail together with the main operation. For instance, if renaming and creating a required relationship must commit together, keep both on `REQUIRED`. If the relationship is written in a separate transaction and the main operation rolls back, the graph may retain business-inconsistent state.

`REQUIRES_NEW` also holds additional transaction resources while the outer transaction is suspended. Overusing independent nested transactions can increase connection load and make commit flows harder to reason about.

## 7. `MANDATORY` to Protect a Method's Contract

A custom method can be designed to run only inside a transaction opened by a service:

~~~java
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

public interface PersonGraphOperations {

    @Transactional(propagation = Propagation.MANDATORY)
    void replaceMemberships(String personKey);
}
~~~

If the caller has no active transaction, Spring throws an error instead of silently running the operation on its own. This is useful when a method is an internal step of a larger workflow and must not be called standalone.

Consider reusability before choosing `MANDATORY`. If a method needs to be invoked standalone in other use cases, `REQUIRED` is usually more flexible.

## 8. Rollback on Errors

By Spring's default rules, a transaction rolls back when a method exits with an unchecked exception (`RuntimeException`) or `Error`. Checked exceptions do not automatically trigger rollback by default.

If business rules require rolling back on checked exceptions as well, declare `rollbackFor`:

~~~java
@Transactional(rollbackFor = Exception.class)
public void renameAndPublish(String personKey, String newName)
        throws Exception {

    people.renameAndRecord(personKey, newName, "Name changed");
    publishChange(personKey);
}
~~~

Only declare `rollbackFor` when business rules require it. If an exception is caught and not rethrown out of the transactional method, Spring may not know the use case failed. When a rollback is needed after handling an error, rethrow the exception or mark the transaction rollback-only via Spring's mechanism.

Never swallow an exception just to return a fake success result. Doing so can cause the transaction to commit even though part of the business operation did not complete.

## 9. `readOnly` and Transactions for Read Queries

For read-only methods, you can declare:

~~~java
@Transactional(readOnly = true)
public Optional<Person> findPerson(String personKey) {
    return people.findByPersonKey(personKey);
}
~~~

`readOnly = true` expresses read-only intent and may be used by the transaction manager or data access layer as an optimization hint. Do not treat this attribute as an authorization mechanism or a guarantee that the database will reject every write command. To forbid writes, use database permissions and proper API controls.

Inherited CRUD methods and custom-declared query methods may follow different transaction rules depending on repository configuration and Spring Data version. When a custom query or fragment requires a transaction, declare it explicitly on the service or method rather than assuming all repository methods share identical settings.

## 10. Proxies, Self-Invocation, and Annotation Placement

Spring normally applies `@Transactional` through proxies. Calls from another bean pass through the proxy and trigger the transaction interceptor. Internal calls from one method to another on the same object (such as `this.someMethod()`) bypass the proxy in standard proxy mode, so annotations on the called method may not take effect as expected.

Misleading example:

~~~java
public void process() {
    updateGraphInNewTransaction(); // self-invocation
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void updateGraphInNewTransaction() {
    // Do not assume REQUIRES_NEW is triggered via internal self-invocation.
}
~~~

If you need a separate propagation boundary, place that operation in another bean and call it through a Spring-injected dependency. Keep transactional methods at the appropriate visibility, typically public methods invoked through the proxy.

For custom repository fragments, declare transactions on the fragment interface methods or implementation methods consistently with your repository configuration. What matters is that the actual call goes through a proxy carrying the transaction interceptor and uses the right transaction manager.

## 11. Neo4j-Specific Limitations to Keep in Mind

- A Neo4j transaction is scoped to a single database transaction. Do not assume a Spring Neo4j transaction automatically spans a relational database or external service.
- Do not mix a manually created standalone `Driver` or `Session` with an SDN-managed transaction if you expect them to commit/roll back together.
- Do not assume `Propagation.NESTED` creates savepoints as in some relational databases; Neo4j does not provide nested transactions/savepoints in that way in SDN. If an independent transaction is needed, evaluate `REQUIRES_NEW` and its separate commit semantics.
- With reactive APIs, the transaction context travels via Reactor context and requires a reactive transaction manager. Do not invoke imperative `Neo4jClient` inside a reactive pipeline and assume it joins the reactive transaction.
- Long-running transactions hold resources and can increase contention. Keep boundaries wide enough to preserve business consistency while avoiding network calls or user waits inside transactions.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Omitting a transaction for a custom method with multiple Cypher statements | Each statement may run independently, leaving partial writes in the graph | Place `@Transactional` on the service or custom method |
| Using `REQUIRES_NEW` for a step that must commit with the main workflow | The inner transaction may commit even if the outer transaction rolls back | Use `REQUIRED` for steps belonging to the same unit of work |
| Assuming `REQUIRED` always creates a new transaction | Calls may join the caller's existing transaction | Understand that default propagation joins when a transaction already exists |
| Calling a `REQUIRES_NEW` method via self-invocation | The proxy is bypassed so propagation does not apply | Move the method to another bean or call through the proxy |
| Catching and swallowing an exception after a write failure | The transaction may commit unless marked rollback-only | Rethrow the error or mark rollback according to explicit rules |
| Using `readOnly = true` as a security mechanism | Does not guarantee the database blocks all writes | Use database privileges and access controls |
| Opening a separate driver session inside an SDN transaction | Operations may run outside the expected transaction | Use Spring-managed `Neo4jClient`/template or explicit driver integration |
| Expecting one transaction to span multiple independent databases | No automatic atomic commit across systems | Design an outbox, saga, or appropriate coordination pattern |

## 13. Transaction Design Workflow for Custom Methods

1. Identify which nodes, relationships, and operations must succeed or roll back together.
2. Place the boundary on the service if the use case coordinates multiple repositories or business steps.
3. Use `REQUIRED` as the default for methods that should join the same transaction.
4. Choose `REQUIRES_NEW`, `MANDATORY`, `SUPPORTS`, or other modes only with an explicit business reason.
5. Ensure custom fragments, repositories, templates, and clients use the right Neo4j transaction manager.
6. Verify calls go through Spring proxies; avoid self-invocation when separate propagation is needed.
7. Identify which exceptions should trigger rollback; configure `rollbackFor` if checked exceptions must also roll back.
8. Test both success and mid-flow failure cases, then read the graph to confirm data committed or rolled back properly.

## 14. Self-Check

1. Why is the service layer usually the right place for a use case's transaction boundary?
2. How does `REQUIRED` behave when the caller already has an active transaction?
3. What is the difference between `REQUIRED` and `REQUIRES_NEW` when the outer transaction rolls back?
4. When does `MANDATORY` help protect a custom repository method's contract?
5. Which exception types does Spring roll back for by default?
6. Why can self-invocation prevent `@Transactional` from behaving as expected?
7. Why should you not assume a Neo4j transaction automatically covers a relational database?

When designing custom repositories, have operations requiring atomicity join the same `REQUIRED` transaction and set boundaries at the service layer per use case. Create independent transactions only when intentionally committing separately, and verify proxies, transaction managers, and rollback rules so the graph always reflects accurate business outcomes.
