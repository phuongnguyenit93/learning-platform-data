# Propagation and Interactions Between Nested Transactions

> **Chapter:** Transactions  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. The examples use JUnit Jupiter, Spring TestContext, PostgreSQL Testcontainers, fixtures, transactions, and data isolation to create a test suite stable in CI.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish a **logical transaction** (Spring method/advice scope) from a **physical transaction** (a real database connection transaction).
2. Explain Spring's seven propagation types: `REQUIRED`, `REQUIRES_NEW`, `NESTED`, `SUPPORTS`, `NOT_SUPPORTED`, `MANDATORY`, and `NEVER`.
3. Predict which rows commit and which roll back when one service calls another, when an inner method throws an exception, or when an outer method catches an exception and continues.
4. Recognize `UnexpectedRollbackException`, prerequisites for JDBC savepoints, and limits of `REQUIRES_NEW` under small connection pools or foreign keys to uncommitted data.
5. Write integration tests with **real PostgreSQL** via Testcontainers, testing propagation with JUnit, Spring-managed beans, `TransactionTemplate`, and SQL probes **after the transaction ends**.
6. Place transaction boundaries appropriately for APIs, outboxes, event listeners, messaging, and CI without confusing test-managed rollback with application rollback.

## 2. Scenario: Order Fails, Yet Audit Must Still Be Saved?

An order placement service executes:

~~~text
POST /orders
  └─ OrderService.placeOrder()
       ├─ INSERT orders
       ├─ AuditService.recordAttempt()
       ├─ call dependency or verify final condition
       └─ throw RuntimeException
~~~

When the outer operation fails, the question is not just "is `@Transactional` present?" but **which transaction the audit participates in**. Two different business requirements lead to two different designs:

- **Audit is part of the order:** if creating the order fails, the audit rolls back with the order. Typically `REQUIRED` and a single physical transaction can be used.
- **Audit must record even failed attempts:** when the order rolls back, the audit must still commit. `REQUIRES_NEW` can be used for an **independent** audit record, provided the audit data does not hold an FK to the uncommitted order.

A third scenario: the main workflow needs to **try writing an optional step**; if that step fails, roll back only that step while the workflow continues. When the transaction manager/database supports JDBC savepoints, `NESTED` can accomplish this within **the same physical transaction**.

~~~mermaid
flowchart TD
    A[Outer service method] --> B{Inner propagation}
    B -->|REQUIRED| R["Same physical transaction as outer"]
    B -->|REQUIRES_NEW| N["Suspend outer; open new physical transaction"]
    B -->|NESTED| S["Savepoint inside current physical transaction if supported"]
    R --> C["Inner failure can mark entire transaction rollback-only"]
    N --> D["Inner can commit even if outer rolls back"]
    S --> E["Roll back to savepoint; outer can continue"]
~~~

**Note:** "nested transactions" in Spring discussions do not necessarily mean database-level nested transactions. `REQUIRES_NEW` creates **two independent physical transactions over time**; `NESTED` typically uses **one physical transaction and a savepoint**. That is the central distinction of this lesson.

## 3. Two Layers to Observe: Logical Scope and Physical Transaction

A `@Transactional` call can create a *logical transaction scope*: where Spring applies rollback rules, propagation, and transaction states. Yet multiple logical scopes can share **one physical transaction**.

Example:

~~~java
@Transactional
public void outer() {
    innerService.requiredStep();
}

@Transactional(propagation = Propagation.REQUIRED)
public void requiredStep() {
    // Uses outer's physical transaction if one already exists.
}
~~~

If both methods are invoked **through Spring proxies** and `outer()` opened a transaction:

~~~text
Logical scope: outer()       ┐
                             ├── ONE PostgreSQL physical transaction
Logical scope: requiredStep()┘
                             └── ONE final COMMIT or ROLLBACK
~~~

Conversely:

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void independentStep() { ... }
~~~

Spring suspends the outer's transaction resources/context and opens **another physical transaction** for the inner call. When the inner call finishes, the outer resumes.

| Concept | Nature | Appropriate observable signal |
|---|---|---|
| Logical transaction scope | A boundary managed by Spring's transaction interceptor/`TransactionTemplate` | Propagation, rollback-only, exceptions at the boundary |
| Physical transaction | Real database transaction, typically bound to a JDBC connection | Committed/rolled-back rows from an independent connection |
| Suspended transaction | Outer's context paused while independent inner runs | Inner does not see outer's uncommitted changes as committed |
| Savepoint | Marker inside a physical transaction | Roll back work after the savepoint; outer can still commit |
| Rollback-only | Transaction state requiring rollback even if caller tries to commit | `UnexpectedRollbackException` or rollback outcome |

Do not use mock `verify(txManager).commit(...)` as sole proof of business correctness. **Committed state in PostgreSQL** is a stronger oracle when requirements genuinely involve the database.

## 4. Spring Propagation Table

Spring defines the values in `org.springframework.transaction.annotation.Propagation`:

| Propagation | No existing transaction | Existing outer transaction | Key consequence |
|---|---|---|---|
| `REQUIRED` (default) | Opens a new transaction | **Joins** the existing physical transaction | Commits/rolls back together; inner can mark rollback-only |
| `REQUIRES_NEW` | Opens a new transaction | **Suspends outer**, opens another physical transaction | Inner commits/rolls back independently; uses an extra connection |
| `NESTED` | May start a new transaction | Creates a **savepoint** in the physical transaction if supported | Inner rolls back to savepoint; outer can still commit |
| `SUPPORTS` | Runs without a transaction | Joins current transaction | Does not enforce starting a transaction when called alone |
| `NOT_SUPPORTED` | Runs without a transaction | Suspends outer, runs without a transaction | JDBC statements may auto-commit, not rolled back with outer |
| `MANDATORY` | Fails because no transaction exists | Joins current transaction | Suited for methods that must be called from an outer transaction |
| `NEVER` | Runs without a transaction | Fails if a transaction exists | Suited for boundaries that must not run inside a transaction |

These rules describe Spring behavior **when the corresponding interceptor/manager actually applies**. They do not activate on objects created with `new`, self-invoked methods in proxy mode, or when a project adds annotations without a transaction manager.

### 4.1. Default Propagation Does Not Create a New Physical Transaction Per Method

`@Transactional` without specifying propagation equals `REQUIRED`. An inner method annotated with `@Transactional` and called through another bean **will join an existing outer transaction**. That is why an inner failure can doom the outer work even if the outer method does not rethrow the exception.

### 4.2. `NESTED` Is Not a Lightweight `REQUIRES_NEW`

A savepoint does not detach the inner outcome from the outer transaction. If the inner work succeeds and the outer later rolls back, the inner work **also rolls back**, because it resides in the same physical transaction. If business requirements demand "write audit that survives outer failure," savepoints do not satisfy that.

### 4.3. Propagation Differs from Isolation and Read-Only

`propagation` determines **joining, creating, suspending, or branching a transaction**. `isolation` determines change visibility across transactions; `readOnly` is an optimization hint/directive for the transaction/resource depending on manager; `timeout` bounds execution duration. Never conflate these concepts.

When `REQUIRED` joins an existing transaction, isolation/read-only/timeout parameters declared on the inner annotation **do not automatically recreate the physical transaction** with new settings. To enforce checking declared attributes against an existing transaction, the transaction manager can be configured to validate existing transactions; understand the default behavior of your application's manager.

## 5. `REQUIRED` and the Rollback-Only Trap

### 5.1. Scenario: Outer Catches Exception, Yet Still Rolls Back

~~~java
@Service
class OuterService {
    private final InnerRequiredService inner;

    OuterService(InnerRequiredService inner) {
        this.inner = inner;
    }

    @Transactional
    public void outerOperation(String requestKey) {
        saveOuterRow(requestKey);

        try {
            inner.failAfterWriting(requestKey);
        } catch (IllegalStateException expected) {
            // Caught exception for business handling.
        }

        saveAnotherOuterRow(requestKey);
        // Normal method return does NOT guarantee commit succeeds.
    }
}

@Service
class InnerRequiredService {
    @Transactional(propagation = Propagation.REQUIRED)
    public void failAfterWriting(String requestKey) {
        saveInnerRow(requestKey);
        throw new IllegalStateException("inner failed");
    }
}
~~~

`saveOuterRow`, `saveInnerRow`, and `saveAnotherOuterRow` are hypothetical helpers; the example highlights the transaction path, not a full JDBC API.

Although outer catches `IllegalStateException`, the transaction interceptor of the **inner logical scope** saw the unchecked exception and can mark the **shared physical transaction rollback-only**. When outer tries to commit, Spring detects it cannot commit safely and typically throws `UnexpectedRollbackException`.

~~~mermaid
sequenceDiagram
    participant C as Caller / test
    participant O as Outer proxy (REQUIRED)
    participant I as Inner proxy (REQUIRED)
    participant DB as PostgreSQL
    C->>O: outerOperation()
    O->>DB: BEGIN; INSERT outer row
    O->>I: failAfterWriting()
    I->>DB: INSERT inner row (same tx)
    I--xO: IllegalStateException
    Note over I,DB: Marks shared transaction rollback-only
    O->>DB: INSERT another outer row
    O->>DB: Attempt COMMIT
    DB-->>O: ROLLBACK
    O--xC: UnexpectedRollbackException
~~~

This is not a random JUnit bug: the exception tells the caller **what appeared to commit did not commit**. If Spring returned silently as if successful, the caller would misunderstand database state.

### 5.2. Catching an Exception Does Not Always Cause Rollback-Only

Distinguish:

1. Exception escapes an inner `@Transactional` method → inner interceptor applies rollback rules; with `REQUIRED` joining a transaction, it can mark global rollback-only.
2. Inner catches the exception **inside** the method and returns normally → interceptor sees no unchecked exception; if the resource/provider has not marked the transaction failed and code does not call `setRollbackOnly`, Spring may commit.
3. Inner calls `TransactionAspectSupport.currentTransactionStatus().setRollbackOnly()` and returns → the transaction can still roll back even without throwing outward.
4. Certain PostgreSQL/JPA errors put the transaction into an aborted/rollback-only state at the driver/provider level. Catching the Java exception does not restore the database transaction to a continuable state.

Therefore, tests must trigger **the failure at the exact intended point** and assert data after the boundary rather than inferring from the presence or absence of `catch`.

### 5.3. Limits of `@Transactional` with Exceptions

Under Spring's common default configuration, unchecked `RuntimeException` and `Error` trigger rollback; **checked exceptions** do not roll back automatically unless configured with rollback rules such as `rollbackFor`, altered global defaults in supported versions, or explicit rollback-only marking. Never assume a checked exception in an inner method will always produce `UnexpectedRollbackException`.

~~~java
@Transactional(rollbackFor = IOException.class)
public void importFile() throws IOException {
    // When IOException escapes through the proxy, rolls back per explicit rule.
}
~~~

In integration tests, verify the final database outcome as well. If the application maps exceptions in a controller, distinguish exceptions thrown by the service, exceptions at proxy commit, and HTTP responses translated by exception handlers.

## 6. `REQUIRES_NEW`: Independent Transactions and Subtle Limitations

### 6.1. Two Physical Transactions, Two Commit/Rollback Outcomes

~~~text
Outer transaction T1: BEGIN
  INSERT business row (uncommitted)
  suspend T1
    Inner transaction T2: BEGIN
      INSERT independent audit row
    T2 COMMIT
  resume T1
  throw RuntimeException
T1 ROLLBACK

Result: business row is gone; committed audit row remains.
~~~

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant O as Outer (T1)
    participant A as Audit (T2)
    participant DB as PostgreSQL
    C->>O: startWorkflow()
    O->>DB: T1 BEGIN; insert business
    O->>A: recordAttempt() REQUIRES_NEW
    Note over O,A: Suspends T1 transaction resources
    A->>DB: T2 BEGIN; insert audit
    A->>DB: T2 COMMIT
    A-->>O: Return
    O--xC: Outer failure
    O->>DB: T1 ROLLBACK
    Note over DB: audit remains; business is gone
~~~

### 6.2. Not Every Audit Should Use `REQUIRES_NEW`

In particular, if the audit has an FK to an order **just inserted in T1 and still uncommitted**, T2 running independently cannot see the parent. In PostgreSQL, inserting a child/FK can block waiting on the parent transaction, time out, or fail FK visibility under T2's snapshot. This can cause **self-blocking**: T1 is suspended waiting on T2, while T2 waits on T1 to commit.

A safer design for "record the attempt even when the order fails" is:

- Store `requestKey`/correlation ID, event type, and error in an **independent** audit table with no FK to the uncommitted order.
- Give the audit record a clear `ATTEMPTED` or `FAILED` status; never create the impression the order actually committed.
- If the audit must coexist atomically with the order, consider writing it in **the main transaction** with `REQUIRED`.
- For notifications/broker events, revisit atomicity requirements; never turn `REQUIRES_NEW` into an ad-hoc dual-write mechanism.

### 6.3. `REQUIRES_NEW` Consumes Its Own Connection

With Spring JDBC and a single `DataSource`, T1 typically holds a thread-bound connection while suspended. T2 needs **another connection** to execute. If the connection pool has only as many connections as are already held by outer transactions, inner `REQUIRES_NEW` calls can wait for a connection and time out.

For example, with 8 concurrent requests each opening T1 and calling T2:

~~~text
Pool size = 8
8 outer transactions hold 8 connections
8 inner REQUIRES_NEW calls simultaneously request a new connection
→ No connections available for inner calls to proceed
→ Requests wait on pool / time out.
~~~

Spring guidance typically requires the pool to exceed the number of concurrent threads by at least one connection when using `REQUIRES_NEW`; for real workloads, sizing also depends on nesting depth, concurrency, headroom, and non-transactional queries. Do not simply expand pools infinitely; size from load metrics and reduce independent transaction nesting depth where possible.

### 6.4. An Independent Transaction Does Not Solve External Side Effects

Using `REQUIRES_NEW` to commit an audit to PostgreSQL does not place HTTP payments, Kafka sends, or emails inside a database transaction. Nor does it guarantee the broker received an event. When consistency is required between an order and an outbox, writing them **in the same physical transaction** is usually preferable to writing/publishing the outbox via `REQUIRES_NEW` before the outer commit.

## 7. `NESTED`: Savepoints, Partial Rollback, and Support Prerequisites

### 7.1. One Physical Transaction, Multiple Rollback Levels

With a transaction manager supporting savepoints:

~~~text
T1 BEGIN
  INSERT main row
  SAVEPOINT sp1
    INSERT optional row
    error while validating optional row
  ROLLBACK TO SAVEPOINT sp1
  INSERT another main row
T1 COMMIT

Result: main rows remain; optional row is rolled back.
~~~

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant O as Outer T1
    participant N as NESTED scope
    participant DB as PostgreSQL
    C->>O: process()
    O->>DB: BEGIN; insert MAIN_A
    O->>N: optionalStep() NESTED
    N->>DB: SAVEPOINT sp
    N->>DB: insert OPTIONAL
    N--xO: IllegalStateException
    N->>DB: ROLLBACK TO SAVEPOINT sp
    O->>DB: insert MAIN_B
    O->>DB: COMMIT
    Note over DB: MAIN_A and MAIN_B remain; OPTIONAL is gone
~~~

This is **one physical transaction**: if outer subsequently rolls back, both `MAIN_A` and `MAIN_B` (along with any earlier successful nested changes) roll back as well. Savepoints do not make an inner record survive independently of the outer transaction.

### 7.2. Requires Transaction Manager and Driver Support for Savepoints

In Spring JDBC environments, `DataSourceTransactionManager` or `JdbcTransactionManager` over a savepoint-capable JDBC `Connection` is the standard case. `PROPAGATION_NESTED` does not automatically work with every transaction manager:

- `JpaTransactionManager` should not be assumed to support nested JPA persistence contexts consistently; JDBC savepoints can fall out of sync with entity state in the JPA persistence context.
- JTA/distributed transaction managers have different semantics and savepoint support.
- Reactive transaction managers/drivers have different propagation support; do not copy JDBC examples blindly to R2DBC.
- When no outer transaction exists, `NESTED` can start a new transaction per manager semantics rather than creating a savepoint.

**Never "fix" a test by assuming every `@Transactional(NESTED)` method works everywhere.** Verify the actual manager, datasource, driver, savepoint capability, and transaction boundaries.

### 7.3. How `NESTED` Differs from `REQUIRES_NEW` in Committed Data

| Scenario | `NESTED` | `REQUIRES_NEW` |
|---|---|---|
| Inner succeeds, outer commits | Inner commits with outer | Inner already committed independently |
| Inner succeeds, outer rolls back | Inner **lost** with outer | Inner **remains** if T2 committed |
| Inner fails, outer catches error | Can roll back to savepoint and outer continues | T2 rolls back independently; T1 can continue |
| Needs a second concurrent JDBC connection? | Usually no; reuses outer connection and savepoint | Usually yes, because suspended T1 still holds its connection |
| Reads outer's uncommitted data | Same transaction, so sees outer's data | Independent transaction does not treat outer's data as committed |
| FK dependency on parent newly inserted by outer | Can use parent in the same transaction | May block / fail to see parent |
| Support prerequisites | JDBC savepoints and compatible manager | Transaction manager supporting suspend and new transactions |

### 7.4. Do Not Use Savepoints to Mask Data Errors

Rolling back to a savepoint is useful for optional steps with clear business semantics. However, if a mandatory step like decrementing stock or writing an order fails, letting outer commit while skipping inner can corrupt invariants. Tests must verify **which steps are allowed to fail while the overall transaction still succeeds**.

## 8. The Remaining Propagation Types in Practice

### 8.1. `SUPPORTS`: Join If Present, Do Not Enforce

~~~java
@Transactional(propagation = Propagation.SUPPORTS, readOnly = true)
public OrderProjection loadOrder(UUID id) {
    return repository.findProjection(id);
}
~~~

When called from an outer `@Transactional`, the method can join that transaction; when called standalone, it can run outside a transaction. Hence `SUPPORTS` is unsuitable if an operation **requires** a specific snapshot or transaction atomicity.

### 8.2. `NOT_SUPPORTED`: Suspend Outer and Run Non-Transactionally

~~~java
@Transactional(propagation = Propagation.NOT_SUPPORTED)
public Report previewRemoteReport() {
    return externalClient.loadReport();
}
~~~

Suitable for operations that should not hold a database transaction open while calling an external dependency. However, if this method **performs JDBC writes** on an auto-commit connection, those changes can commit independently and will not roll back with outer. Never equate `NOT_SUPPORTED` with "no side effects."

### 8.3. `MANDATORY`: Force Caller to Manage a Transaction

~~~java
@Transactional(propagation = Propagation.MANDATORY)
public void insertOrderItem(...) {
    // Valid only when a current transaction already exists.
}
~~~

For a service that must write orders and items atomically, `MANDATORY` expresses a precondition: the caller must own a transaction. Integration tests should verify **calling outside a transaction is rejected**, while calling inside an outer transaction succeeds.

### 8.4. `NEVER`: Fail Fast on Accidental Transactions

~~~java
@Transactional(propagation = Propagation.NEVER)
public void callNonTransactionalBoundary() {
    // Framework throws an error if an active transaction is detected.
}
~~~

When called standalone, the method runs without a transaction; when the caller has an active transaction, Spring throws an exception. This does not guarantee that downstream dependencies have no transactions of their own (e.g., an external service still runs its own transactions).

### 8.5. Goal-Oriented Decision Table

| Business need | First option to evaluate | What to verify |
|---|---|---|
| Order + items + outbox commit together | `REQUIRED` / single outer transaction | No partial writes on failure |
| Failed attempts must still be audited | `REQUIRES_NEW` on another bean | Audit remains on outer rollback; no FK to uncommitted parent |
| Optional step rolls back alone, outer commits | `NESTED` if savepoints supported | Optional absent, main rows present |
| Read query runnable in or out of a transaction | `SUPPORTS` | Snapshot/consistency meets contract |
| HTTP call must not hold outer transaction | `NOT_SUPPORTED` or separate boundary | No unintended auto-committed JDBC side effects |
| Inner writer must always have caller transaction | `MANDATORY` | External non-tx call rejected |
| Operation must forbid active transaction | `NEVER` | In-tx call raises error |

## 9. Proxies and Self-Invocation: Annotations Can Be Bypassed

Spring `@Transactional` is typically applied via an **AOP proxy**. Calls from external beans go through the proxy and apply propagation; internal calls on the same object via `this` typically **bypass the proxy**.

~~~java
@Service
class IncorrectWorkflow {
    @Transactional
    public void outer() {
        independentAudit(); // self-invocation, does NOT go through proxy.
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void independentAudit() {
        // Does not open T2 per annotation when called directly from outer().
    }
}
~~~

If `outer` is already inside T1, SQL in the self-invoked method can **still participate in T1** because T1 already exists; what gets bypassed is the inner method's `REQUIRES_NEW` propagation. This is an easy false-positive trap if JUnit instantiates `new Workflow(...)` or uses Mockito `@InjectMocks` and claims transactions are managed.

Preferred fix: move the inner method to **another bean** injected via constructor, or use `TransactionTemplate` explicitly when a different boundary is truly required. Do not "fix" this by making every method `public` hoping self-calls will pass through the proxy.

**Other environments:** AspectJ weaving can intercept self-invocation through a different mechanism; this lesson focuses on the proxy mode common in Spring Boot. Interface vs. class proxies, method visibility, and `final` modifiers also affect advice; always test real container beans when verifying propagation.

## 10. Runnable Example: Same PostgreSQL, Three Distinct Outcomes

The hands-on section builds three independent checks:

1. `REQUIRES_NEW`: audit **commits**, business **rolls back** when outer throws an unchecked exception.
2. `REQUIRED`: inner marks the shared transaction rollback-only; outer catches the exception yet eventually receives `UnexpectedRollbackException`, **zero rows committed**.
3. `NESTED`: one inner step rolls back to a savepoint; outer continues and **commits two main rows**.

The examples use **Spring JDBC** to focus on propagation rather than JPA persistence context behavior. Results depend on a transaction manager matching the `DataSource` and real PostgreSQL; do not use a mock transaction manager.

### 10.1. Prerequisites and Dependencies

Assumptions:

- Java 17+, Spring Boot 3.1+ with `spring-boot-starter-jdbc`, `spring-boot-starter-test`, `spring-boot-testcontainers`.
- JUnit Jupiter, AssertJ, PostgreSQL Testcontainers, and JDBC driver.
- Docker daemon can pull/run image `postgres:16-alpine`.
- Spring Boot creates a JDBC transaction manager (e.g., `JdbcTransactionManager`) managing the right `DataSource`; the `NESTED` test requires JDBC savepoints.
- The application has migrations creating the two test tables below; snippets do not form a standalone buildable project.
- Services are Spring-component-scanned/imported, and JUnit **does not** put `@Transactional` on the test method or class.

Illustrative Gradle (Groovy DSL) dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Library versions are managed by the project's Spring Boot BOM. If using Maven, declare the corresponding artifacts in `test` scope. On Boot prior to 3.1, `@ServiceConnection` does not exist; use `@DynamicPropertySource` and manage the Testcontainers lifecycle appropriately instead of copying a newer annotation into an older project.

### 10.2. PostgreSQL Schema for the Practice

~~~sql
-- Example migration that must exist in the test application.
create table tx_demo_business (
    id uuid primary key,
    run_key varchar(120) not null,
    phase varchar(60) not null
);

create table tx_demo_audit (
    id uuid primary key,
    run_key varchar(120) not null,
    outcome varchar(60) not null
);

create index idx_tx_demo_business_run
    on tx_demo_business(run_key);

create index idx_tx_demo_audit_run
    on tx_demo_audit(run_key);
~~~

The two tables **have no FK between them** so `REQUIRES_NEW` does not reference an uncommitted parent in T1. `run_key` is a per-test ownership key, not production data; the table layout is solely illustrative.

### 10.3. `@ServiceConnection` to PostgreSQL Testcontainers

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgPropagationITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot obtains JDBC connection details from the container without hardcoding mapped ports. If a test slice such as `@JdbcTest` overrides the datasource, explicitly configure real PostgreSQL and ensure the Spring JDBC transaction manager targets that datasource. This example chooses `@SpringBootTest` because it needs **multiple service beans and transaction interceptors**.

### 10.4. Inner Bean with `REQUIRES_NEW`

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class IndependentAuditService {

    private final JdbcTemplate jdbc;

    IndependentAuditService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String runKey) {
        jdbc.update(
            "insert into tx_demo_audit(id, run_key, outcome) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), runKey, "ATTEMPTED");
    }
}
~~~

`IndependentAuditService` must be a Spring-managed bean and **invoked through an injected reference**. That gives `recordAttempt` a separate logical transaction scope and a new physical transaction when an outer one is active.

### 10.5. Inner Bean with `REQUIRED` and Failure

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class RequiredFailingStep {

    private final JdbcTemplate jdbc;

    RequiredFailingStep(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRED)
    public void writeThenFail(String runKey) {
        jdbc.update(
            "insert into tx_demo_business(id, run_key, phase) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), runKey, "INNER_REQUIRED");

        throw new IllegalStateException("inner required failed");
    }
}
~~~

Here the error is thrown **out of** the inner method so the transaction interceptor applies rollback rules. If the method caught the error and returned normally, the example would no longer test `REQUIRED` marking rollback-only.

### 10.6. Outer Workflow Calling Both Beans

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PropagationWorkflow {
    private final JdbcTemplate jdbc;
    private final IndependentAuditService audit;
    private final RequiredFailingStep required;

    PropagationWorkflow(
            JdbcTemplate jdbc,
            IndependentAuditService audit,
            RequiredFailingStep required) {
        this.jdbc = jdbc;
        this.audit = audit;
        this.required = required;
    }

    @Transactional
    public void outerFailsAfterIndependentAudit(String runKey) {
        writeBusiness(runKey, "OUTER_MAIN");

        // REQUIRES_NEW: separate T2, commits before T1 ends.
        audit.recordAttempt(runKey);

        // T1 rolls back, T2 audit remains committed.
        throw new IllegalStateException("outer failed");
    }

    @Transactional
    public void outerCatchesRequiredFailure(String runKey) {
        writeBusiness(runKey, "OUTER_BEFORE");

        try {
            // REQUIRED: same T1, exception crosses inner proxy.
            required.writeThenFail(runKey);
        } catch (IllegalStateException expected) {
            // Outer continues, yet T1 is already rollback-only.
        }

        writeBusiness(runKey, "OUTER_AFTER");
        // Normal return; outer commit may throw
        // UnexpectedRollbackException.
    }

    private void writeBusiness(String runKey, String phase) {
        jdbc.update(
            "insert into tx_demo_business(id, run_key, phase) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), runKey, phase);
    }
}
~~~

**Important:** `PropagationWorkflow` and the two inner services are **three separate Spring beans**. Never replace `audit.recordAttempt(...)` or `required.writeThenFail(...)` with a `this`-qualified call inside the same class, because doing so can bypass the inner method's propagation.

## 11. JUnit Integration Test: Verifying Commit/Rollback After the Proxy Exits

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.UnexpectedRollbackException;

@SpringBootTest
@Import(PgPropagationITConfig.class)
class PropagationSemanticsIT {

    @Autowired PropagationWorkflow workflow;
    @Autowired JdbcTemplate jdbc;

    private String runKey;

    @BeforeEach
    void createOwnerKey() {
        // Create ownership key before writing data.
        runKey = "it-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanupOwnerRows() {
        if (runKey != null) {
            jdbc.update(
                "delete from tx_demo_audit where run_key = ?",
                runKey);
            jdbc.update(
                "delete from tx_demo_business where run_key = ?",
                runKey);
        }
    }

    private long businessCount() {
        Long count = jdbc.queryForObject(
            "select count(*) from tx_demo_business where run_key = ?",
            Long.class, runKey);
        return count;
    }

    private long auditCount() {
        Long count = jdbc.queryForObject(
            "select count(*) from tx_demo_audit where run_key = ?",
            Long.class, runKey);
        return count;
    }

    @Test
    void requiresNewAuditCommitsEvenWhenOuterRollsBack() {
        assertThat(businessCount()).isZero();
        assertThat(auditCount()).isZero();

        assertThatThrownBy(() ->
                workflow.outerFailsAfterIndependentAudit(runKey))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("outer failed");

        // Query after the outer proxy completes rollback.
        assertThat(businessCount()).isZero();
        assertThat(auditCount()).isEqualTo(1);
    }

    @Test
    void requiredInnerMarksSharedTransactionRollbackOnly() {
        assertThatThrownBy(() ->
                workflow.outerCatchesRequiredFailure(runKey))
            .isInstanceOf(UnexpectedRollbackException.class);

        // OUTER_BEFORE, INNER_REQUIRED, OUTER_AFTER all roll back.
        assertThat(businessCount()).isZero();
        assertThat(auditCount()).isZero();
    }
}
~~~

Both tests use **real PostgreSQL** supplied via the Spring context and open no transaction on the test method. Consequently, queries after the service call observe **committed state or final rollback outcomes**, rather than pending uncommitted rows inside a shared test transaction.

### 11.1. Why Omit `@Transactional` from This Test Class?

If the JUnit method is annotated with `@Transactional`, Spring TestContext normally opens a **test-managed transaction** and rolls it back after the test. `PropagationWorkflow` using `REQUIRED` would join the test's transaction, altering **the very propagation under test**. Moreover, `UnexpectedRollbackException` could fire at the end of the test rather than where the caller expects, causing assertions to fail.

When verifying **service commit/rollback**, let the service proxy own the transaction and query after that boundary finishes.

### 11.2. What Are the Expected Outcomes?

| Test | Remaining business rows **before cleanup** | Remaining audit rows **before cleanup** | Exception |
|---|---:|---:|---|
| Outer + `REQUIRES_NEW` audit | 0 | 1 | `IllegalStateException` from outer |
| Outer + caught `REQUIRED` inner failure | 0 | 0 | `UnexpectedRollbackException` when outer attempts commit |

If the first test writes both business and audit in one transaction, it failed to activate `REQUIRES_NEW` as intended. If the second test leaves committed business rows, inspect the interceptor, rollback rules, and transaction manager.

### 11.3. What Does This Test **Not** Prove Yet?

- Does not test `NESTED`; the next section covers savepoints separately.
- Does not test HTTP APIs or `409`/`500` error mappings.
- Does not prove an outbox event was published to Kafka.
- Does not test deadlocks or connection pool exhaustion under high concurrency.
- Does not cover checked exceptions, custom rollback rules, or `@Async`.

Those concerns belong to other integration tests or targeted extensions; do not cram everything into one "two rows deleted" assertion.

## 12. JUnit Integration Test for `NESTED` with JDBC Savepoints

To avoid accidental dependence on self-invocation/AOP in the savepoint test, this example uses `TransactionTemplate` with explicit `PROPAGATION_NESTED`. Place it in a test class using a **JDBC transaction manager** and the container config above:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(PgPropagationITConfig.class)
class SavepointSemanticsIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager txManager;

    private void insert(String key, String phase) {
        jdbc.update(
            "insert into tx_demo_business(id, run_key, phase) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), key, phase);
    }

    private long count(String key, String phase) {
        return jdbc.queryForObject(
            "select count(*) from tx_demo_business " +
            "where run_key = ? and phase = ?",
            Long.class, key, phase);
    }

    @Test
    void nestedFailureRollsBackToSavepointAndOuterCommits() {
        String key = "it-savepoint-" + UUID.randomUUID();

        TransactionTemplate outer = new TransactionTemplate(txManager);
        TransactionTemplate nested = new TransactionTemplate(txManager);
        nested.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_NESTED);

        try {
            outer.executeWithoutResult(status -> {
                insert(key, "MAIN_BEFORE");

                assertThatThrownBy(() ->
                    nested.executeWithoutResult(nestedStatus -> {
                        insert(key, "OPTIONAL");
                        throw new IllegalStateException("optional failed");
                    }))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessageContaining("optional failed");

                // After ROLLBACK TO SAVEPOINT, outer continues.
                insert(key, "MAIN_AFTER");
            });

            // Query outside the committed physical transaction.
            assertThat(count(key, "MAIN_BEFORE")).isEqualTo(1);
            assertThat(count(key, "OPTIONAL")).isZero();
            assertThat(count(key, "MAIN_AFTER")).isEqualTo(1);
        } finally {
            jdbc.update(
                "delete from tx_demo_business where run_key = ?", key);
        }
    }
}
~~~

### 12.1. When the `NESTED` Test Cannot Run

If `txManager` does not support savepoints, Spring may throw `NestedTransactionNotSupportedException` or a resource/driver exception. Never catch all errors and pass anyway. Check:

1. `@Autowired PlatformTransactionManager` is actually a **JDBC transaction manager** for the `DataSource` under test.
2. The JDBC driver/database supports savepoints.
3. An outer transaction is active when inner `PROPAGATION_NESTED` is called.
4. Manager configuration allows nested transactions.
5. No JPA persistence context caches entities out of sync with in-memory state after a savepoint rollback.

**Do not swap `NESTED` for `REQUIRES_NEW` just to make the test green.** When outer rolls back, the outcomes differ; the two semantics serve different requirements.

### 12.2. Follow-Up Test: Outer Rolls Back After Nested Succeeds

Add a case:

~~~java
assertThatThrownBy(() ->
    outer.executeWithoutResult(status -> {
        insert(key, "MAIN");
        nested.executeWithoutResult(inner -> {
            insert(key, "NESTED_SUCCESS");
        });
        throw new IllegalStateException("outer finally failed");
    }))
    .isInstanceOf(IllegalStateException.class);

assertThat(count(key, "MAIN")).isZero();
assertThat(count(key, "NESTED_SUCCESS")).isZero();
~~~

This sketch lives in the same setup/cleanup environment as the main example, reusing `outer`, `nested`, `insert`, and `count`. It proves **a successful nested scope does not commit independently**: when outer rolls back, every change in the physical transaction is undone.

## 13. Data Visibility and Connection Pool Concerns

### 13.1. Inner `REQUIRES_NEW` Cannot Read Uncommitted State as Part of Outer

Suppose T1 inserts `orders(id = O)` without committing yet. T2 is invoked with `REQUIRES_NEW`:

~~~sql
-- T1: one connection holds an uncommitted transaction.
insert into orders(id, ...) values (:orderId, ...);

-- T2: another connection / physical transaction.
select * from orders where id = :orderId;
~~~

T2 does not see order `O` because T1 has not committed. Under normal PostgreSQL isolation, `SELECT` returns 0 rows. If T2 tries to insert a child audit row with an FK `order_id → orders.id`, checking the FK can block waiting for T1 to finish, causing a lock wait/timeout. Yet T1 is **suspended waiting for T2 to complete**, so that structure can deadlock on itself.

Do not use `REQUIRES_NEW` to bypass database visibility or atomicity rules. If the audit must record a request before the order exists, an independent identifier such as `requestKey` makes more sense than an FK to an uncommitted order.

### 13.2. Connection Pool Timeouts in Tests May Not Be Docker Errors

In CI, a test with `maximumPoolSize=1` can run `REQUIRED` fine yet stall on `REQUIRES_NEW` waiting for a connection. When this happens:

- Check pool size, number of concurrent outer transactions, and `REQUIRES_NEW` nesting depth.
- Check whether outer holds a connection while inner requests a connection.
- Check DB deadlocks, timeouts, lock waits, and connection leaks.
- Distinguish **connection acquisition timeouts** from **row lock timeouts** and Docker network errors.

An intentional tiny-pool test can be helpful to expose the risk, but do not put long hanging timeouts in the mandatory suite. Validate throughput/connection budgets with controlled load tests and matching monitoring.

### 13.3. `NESTED` Still Shares the Physical Transaction's Snapshot and Connection

A savepoint does not open an independent transaction to read newly committed external versions. `NESTED` retains the outer physical transaction's isolation and holds locks acquired per database semantics. Rolling back to a savepoint can release locks acquired **after the savepoint** per PostgreSQL rules, yet savepoints should never be used as cross-service/cross-thread lock coordination.

## 14. Propagation, Transaction Managers, and Multiple Data Sources

A project may simultaneously use:

- Spring JDBC/JPA with PostgreSQL for orders.
- Kafka producer/consumer.
- Redis cache.
- Payment Service or another database.

`@Transactional` coordinates only the resources managed by **the selected transaction manager**. When multiple `PlatformTransactionManager`s exist, specify the right manager/qualifier; propagation on a PostgreSQL manager does not magically open an atomic transaction spanning Kafka, Redis, and Payment Service.

~~~java
@Transactional(transactionManager = "orderTransactionManager")
public void createOrder(...) {
    // Operations belonging to orderTransactionManager are managed.
}
~~~

The bean name `orderTransactionManager` is illustrative. When a project has two datasources, an inner call using a different transaction manager **must not be assumed** to join the outer physical transaction. Combining two local transactions does not equal an ACID distributed transaction; design boundaries, mid-commit failures, and recovery mechanisms accordingly.

### 14.1. In Reactive Stacks, Transaction Context Differs from JDBC

With R2DBC, Spring typically uses `ReactiveTransactionManager` and Reactor Context; imperative JDBC transactions primarily use thread-bound resources. Scope-level propagation ideas may appear related, yet **support for specific propagation modes** (especially `NESTED`/savepoints) depends on the manager and driver. Do not copy a `JdbcTransactionManager` test into `TransactionalOperator` and assume identical behavior.

A pipeline using manual `subscribe()`, `@Async`, or a Kafka listener on another thread does not inherit the current JDBC transaction. To test consumer transactions, verify from the listener's entry point with the consumer's real transaction manager.

## 15. HTTP, Outbox, Event Listeners, and Post-Commit Boundaries

### 15.1. An API Transaction Does Not Pull Along Consumer Transactions

~~~mermaid
flowchart LR
    HTTP[HTTP request] --> CTRL[Controller]
    CTRL --> TX1[OrderService transaction T1]
    TX1 --> ORD[(Orders)]
    TX1 --> BOX[(Outbox)]
    BOX --> PUB[Outbox Publisher]
    PUB --> K[(Kafka)]
    K --> L[Payment Listener]
    L --> TX2[Payment transaction]
    TX2 --> P[(Payment DB)]
~~~

Order + outbox usually need **the same physical transaction T1** so that:

- If order creation fails, no committed outbox event claims the order exists.
- If order creation commits, the corresponding outbox row persists so the publisher can retry when the broker is temporarily down.

If `OutboxService.insert` uses `REQUIRES_NEW` while the outer order is uncommitted, you risk **events for nonexistent orders** or FK visibility/lock waits; that is normally the wrong boundary for a transactional outbox.

### 15.2. `@TransactionalEventListener(AFTER_COMMIT)` and Independent Inner Transactions

An event listener registered for `AFTER_COMMIT` can fire when **the transaction it is bound to** commits. With an inner `REQUIRES_NEW`, T2's commit happens **before** outer T1:

~~~text
Outer T1 begins
  Inner T2 REQUIRES_NEW begins
    publish application event inside T2
  Inner T2 commits -> listener bound to T2 can run AFTER_COMMIT
Outer T1 later rolls back
~~~

If the listener signals "order succeeded" from T2, downstream consumers hear an event even though T1 never committed the order. Tests must verify **which transaction the event belongs to**, not merely that a listener annotation says `AFTER_COMMIT`.

Conversely, when the listener runs after commit, the original transaction has already finalized its commit; any new DB writes inside the listener may need their own **suitable transaction** per contract. Never assume JDBC writes inside an after-commit callback commit automatically as part of the original transaction.

### 15.3. Outbox Differs from Audit

| Task | Should it be independent of outer? | Reason |
|---|---|---|
| Outbox describing a really committed order | Usually **no** | Requires atomicity with the order |
| Independent audit of "request attempted" | Possibly **yes**, per contract | Needs to persist even when the order fails |
| Payment created by consumer | Has its own service transaction | Does not share resource/transaction T1 |
| HTTP call to gateway | Cannot be pulled into PostgreSQL ACID via annotation | External side effects do not roll back with DB |
| Sent notification email | Cannot be recalled via SQL rollback | Needs queue/compensation/idempotent design |

Propagation is a tool for **enforcing a business decision about atomicity**, not a way to merge every dependency into one cross-network transaction.

## 16. Common Misconceptions and Diagnostic Signals

| Misconception or symptom | Possible root cause | How to verify |
|---|---|---|
| "Inner has `@Transactional`, so it always commits separately" | `REQUIRED` joins the outer transaction by default | Query after outer rollback; inspect scope |
| "Outer catches inner exception, so outer definitely commits" | Inner `REQUIRED` marked rollback-only | Expect `UnexpectedRollbackException` and zero rows |
| "`NESTED` succeeded, so outer rollback won't undo it" | Savepoint does not create a new physical transaction | Test outer rollback after nested success |
| "`REQUIRES_NEW` can never hit connection errors" | Outer holds connection while inner needs a new one | Check pool metrics and acquisition timeouts |
| "Audit can FK to uncommitted order" | T2 cannot see T1, may block on constraint lock | Test FKs and timeouts on real PostgreSQL |
| "`@Transactional` inside same class still applies propagation" | Self-invocation bypasses proxy | Extract bean and compare committed state |
| "`@Transactional` on JUnit test verifies service commits" | Test-managed rollback can mask commits | Remove outer test transaction; query after service proxy |
| "`NESTED` always works in JPA and R2DBC" | Manager/driver may not support savepoints | Check transaction manager and run integration test |
| "`NOT_SUPPORTED` means nothing is written" | Non-tx JDBC may auto-commit | Check whether rows survive outer rollback |
| "Spring rolls back every checked exception" | Default rollback rules depend on exception/policy | Test checked exception + explicit `rollbackFor` |
| "Transactional outbox can use `REQUIRES_NEW` to guarantee saving" | Outbox can commit even if order never commits | Induce outer failure, verify both order and outbox vanish |
| "`Connection refused` is a propagation bug" | Wrong Docker, datasource, or broker config | Preflight Testcontainers and smoke-test queries |

### 16.1. Read Logs, Yet Never Treat Logs as the Final Oracle

Logs such as `Creating new transaction`, `Suspending current transaction`, or `Participating in existing transaction` aid diagnosis, yet can change across Spring versions and logging setups. **Tests should assert data** with independent SQL:

~~~sql
select phase, count(*)
from tx_demo_business
where run_key = :runKey
group by phase;

select outcome, count(*)
from tx_demo_audit
where run_key = :runKey
group by outcome;
~~~

A `REQUIRED` rollback test case may yield no rows to group; that is **correct** when the transaction rolled back. In a `REQUIRES_NEW` test, audit commits while business does not; that provides concrete evidence of inner independence.

### 16.2. Exceptions Can Surface at Commit

Not every transaction error throws at the `jdbc.update(...)` line. With JPA, optimistic conflicts or constraints can appear at flush/commit. With `REQUIRED` and rollback-only, `UnexpectedRollbackException` can throw when the outer proxy exits. Therefore:

- Catch errors at **the boundary wrapping the proxy call** when determining transaction outcome.
- Never place `assertThatThrownBy` solely around an inner helper and extrapolate the final result.
- If an HTTP controller has an exception handler, verify contract-accurate mapping once errors escape the transaction proxy.
- Do not use a `@Transactional` test wrapper and overlook differences in commit timing.

## 17. Designing a Propagation Test Matrix

| ID | Given / When | Outcome to observe | Scope |
|---|---|---|---|
| PROP-01 | Outer `REQUIRED` calls inner `REQUIRED`, both succeed | Both rows commit together | Spring JDBC → PostgreSQL |
| PROP-02 | Inner `REQUIRED` fails and outer does not catch | All rows roll back, exception propagates | Spring transaction |
| PROP-03 | Inner `REQUIRED` fails, outer catches and returns | Zero rows; typically `UnexpectedRollbackException` | Rollback-only |
| PROP-04 | Inner `REQUIRES_NEW` commits, outer rolls back | Only inner row remains | Two physical transactions |
| PROP-05 | Inner `REQUIRES_NEW` rolls back, outer catches and commits | Only outer row remains if business rules permit | Two physical transactions |
| PROP-06 | `NESTED` fails, rolls back to savepoint | Outer rows commit, failed nested row absent | JDBC savepoint |
| PROP-07 | `NESTED` succeeds, outer rolls back | Zero rows remain | One physical transaction |
| PROP-08 | `MANDATORY` called outside transaction | Precondition error, no side effects | Transaction advice |
| PROP-09 | `NEVER` called from outer transaction | Precondition error | Transaction advice |
| PROP-10 | `NOT_SUPPORTED` writes JDBC while outer active | If auto-commit, inner row may persist after outer rollback | Transaction suspension |
| PROP-11 | Self-invocation to `REQUIRES_NEW` method | No independent commit as expected | AOP proxy |
| PROP-12 | `REQUIRES_NEW` in narrow pool under concurrent outer | Does not hang indefinitely; failures/metrics diagnosable | Pool/concurrency |
| PROP-13 | Outbox inserted in same transaction as order | Order/outbox commit or roll back together | API + PostgreSQL |
| PROP-14 | T2 `AFTER_COMMIT` event while T1 rolls back | Listener side effect evaluated against T2's commit | Spring event lifecycle |

**Do not force the entire matrix into a single class.** Savepoint tests require a JDBC manager; event/listener lifecycles stand apart; connection pool stress tests belong in load-oriented runs. Splitting by boundary keeps failure causes clear.

## 18. Fixtures and Test Lifecycle for CI Stability

### 18.1. Per-Case Ownership

In the examples, a unique `run_key` allows:

- Querying only records owned by the current test.
- Cleaning up audit/business rows even when a test throws an exception.
- Parallel execution without unique-key collisions or deleting another test's rows.
- Retaining traceability when CI times out or investigates failures.

`@AfterEach` generally runs after assertion failures while JUnit controls the process, yet **is not guaranteed** if the JVM is hard-killed. If a DB environment is reused, maintain an orphan-scanning policy by run key or isolate schemas/containers per job.

### 18.2. Never Delete Before Asserting

A dangerous mistake:

~~~java
try {
    workflow.execute(runKey);
} finally {
    cleanup(runKey);
}
assertThat(countRows(runKey)).isZero();
~~~

This test can PASS because cleanup deleted the erroneously committed row! Observe the outcome **after the transaction boundary yet before teardown**, and clean up afterward. `@AfterEach` fits cleanup well; assertions must run inside the test method before teardown.

### 18.3. Docker and Real Postgres

For propagation, H2/mocked repositories cannot replace PostgreSQL because:

- Connection pools and suspend mechanics may differ.
- FK visibility, isolation, and deadlocks/lock timeouts vary by engine.
- JDBC savepoint support and transaction error semantics depend on the driver.
- Flush/commit timing between Hibernate and the database cannot be inferred from mocks.

Testcontainers supplies PostgreSQL matching the target DBMS. Ensure the Docker daemon, permissions, pulled images, and mapped ports are reachable by the test JVM. Do not misdiagnose Docker startup failures as `UnexpectedRollbackException` or propagation bugs.

### 18.4. CI Checklist

- [ ] Test runner actually discovers `*IT` classes; a green compile build does not mean integration tests ran.
- [ ] Services and inner methods are Spring beans; calls cross proxies at the right boundaries.
- [ ] Test methods are not wrapped in test-managed `@Transactional` when inspecting real commits.
- [ ] `DataSource` and `PlatformTransactionManager` manage the same PostgreSQL Testcontainers instance.
- [ ] Test database migrations reflect the schemas/constraints needed for the case.
- [ ] `REQUIRES_NEW` has connection pool headroom for concurrency/nesting depth.
- [ ] `NESTED` is used only when the manager and JDBC driver support savepoints.
- [ ] Queries filter by `run_key` after the transaction ends and before cleanup.
- [ ] Cleanup respects ownership and FKs; never `deleteAll()` on a shared DB.
- [ ] Event/broker/downstream side effects are verified separately if messaging is in scope.
- [ ] Finite timeouts, required transaction/SQLSTATE logs, and container logs on failure are enabled.
- [ ] Tests pass standalone, repeated, and in parallel without order or context-cache dependencies.

## 19. Practice Exercises

### Exercise A — Predict Which Rows Remain

Given:

~~~java
@Transactional
public void outer() {
    insert("A");
    inner(); // Assume called THROUGH another bean's proxy.
    throw new IllegalStateException("outer failed");
}
~~~

Fill in the table when `inner()` inserts `"B"` and returns normally:

| Inner propagation | `A` after outer rollback | `B` after outer rollback | Explanation |
|---|---|---|---|
| `REQUIRED` | No | No | Same physical transaction |
| `REQUIRES_NEW` | No | **Yes** | T2 commits independently before T1 rolls back |
| `NESTED` | No | No | Savepoint does not commit independently |
| `NOT_SUPPORTED` | No | Possibly yes | If JDBC writes auto-commit while running outside tx |

`NOT_SUPPORTED` also depends on dependencies/connections and whether the inner write actually auto-commits; verify against a real DB. Assume valid SQL statements and no FK to an uncommitted parent blocking the inner call.

### Exercise B — Why `UnexpectedRollbackException`?

~~~java
@Transactional
public void outer() {
    insert("A");
    try {
        requiredInner.failAfterWrite();
    } catch (IllegalStateException ignored) {}
    insert("C");
}
~~~

**Questions:**

1. Which propagation on inner is most likely to cause `UnexpectedRollbackException` when outer commits?
2. If inner uses `REQUIRES_NEW`, how does the result change?
3. If inner uses `NESTED` and the manager supports savepoints, can outer commit A and C?
4. If inner is a method on the same class called via `this`, does the conclusion change?

**Guided answer:** With `REQUIRED` invoked via proxy, an unchecked exception marks the shared transaction rollback-only. `REQUIRES_NEW` rolls back T2 independently, allowing outer to continue and commit if it catches the error without rolling back itself. `NESTED` rolls back to the savepoint and outer can commit, if business semantics allow. Self-invocation can bypass inner advice, so inspect the outer transaction and exception handling instead of reading the annotation alone.

### Exercise C — Spotting an Outbox Design Bug

An application creates an order in T1 while `OutboxService.insertOrderCreated` is marked `REQUIRES_NEW`; the service later calls a gateway and rolls back T1 when the gateway returns `503`.

Determine:

1. Can the outbox event persist while the order does not exist?
2. If the outbox has an FK to the uncommitted order, what can happen?
3. What is the right boundary for committing order + outbox together?
4. Which rows must the API–DB test assert after failure?
5. Can you infer Kafka received the message just because the outbox committed?

**Guided answer:** T2's outbox can commit independently before T1 rolls back, or block due to FK/visibility. To guarantee atomicity, write order and outbox inside the same physical transaction, typically `REQUIRED`. Tests assert no bogus order/outbox remains after rollback. Broker delivery and consumer effects must be verified separately.

### Exercise D — Designing Nested Savepoints for an Optional Step

A data import workflow writes:

~~~text
INSERT batch_header
INSERT optional_metadata    (may fail)
INSERT batch_summary
COMMIT entire batch
~~~

The contract allows missing optional metadata, yet forbids missing header/summary. Do the following:

1. Design the outer transaction and inner savepoint.
2. Write a test proving header/summary still commit when metadata fails.
3. Write a test where outer fails after nested succeeds, rolling back **everything**.
4. Explain why switching metadata to `REQUIRES_NEW` changes business semantics.
5. List the transaction manager/JDBC conditions to verify before choosing `NESTED`.

### End-of-Lesson Self-Check Questions

- Where does a logical transaction differ from a physical transaction?
- Why can `REQUIRES_NEW` cost a second connection and self-block on FKs?
- When outer catches an error from `REQUIRED`, why does `UnexpectedRollbackException` still occur?
- When are savepoints unsupported or incompatible with JPA entity state?
- With `NOT_SUPPORTED`, why can an SQL statement still commit?
- When an HTTP response fails, does data already committed by an inner `REQUIRES_NEW` vanish automatically?
- What does `@Transactional` **not** guarantee for Kafka, HTTP gateways, and payment services?

## 20. Summary

**Propagation defines the relationship between transaction scopes, not merely whether a method carries an annotation.** `REQUIRED` shares a physical transaction; an inner failure can mark it rollback-only and trigger `UnexpectedRollbackException` in outer even if caught. `REQUIRES_NEW` opens an independent transaction: inner can commit when outer rolls back, yet it needs its own connection and must avoid referencing uncommitted parents. `NESTED` uses savepoints when supported by JDBC/transaction managers, letting one step roll back while outer continues, yet **an outer rollback still discards all nested changes**. Other propagations express requirements for running with or without transactions, all requiring calls to cross the proper Spring proxy and manager.

In integration tests, use **PostgreSQL Testcontainers**, JUnit, Spring TestContext, fixtures with unique run keys, and post-transaction SQL reads to prove real commit/rollback outcomes. For APIs, outboxes, and messaging, preserve accurate atomicity boundaries; never rely on a Spring annotation to assume separate services, brokers, and databases roll back together. This design ensures tests catch propagation, rollback-only, savepoint, transaction-boundary, and side-effect bugs reproducibly in CI.
