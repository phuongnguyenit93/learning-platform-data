# Transaction Synchronization with Spring

In a **Spring LDAP** application, some workflows both update a database via JPA/JDBC and access a directory service via `LdapTemplate`, `LdapClient`, or ODM. For example, once employee details are saved successfully in the database, the application needs to sync the employee's display name to LDAP; conversely, if the database rolls back, the application should not send an LDAP update command based on uncommitted data.

**Transaction synchronization** in Spring is the mechanism for registering tasks or callbacks at specific milestones in a transaction's lifecycle, such as **before commit, after commit, after rollback, or after transaction completion**. It helps coordinate when actions related to LDAP, caches, logs, or business events execute. However, **synchronization does not turn LDAP into a resource that commits or rolls back atomically with the database**.

This lesson belongs to the **Transaction** chapter of the **SPRING_LDAP** module. The focus is on understanding the Spring API, applying it properly in SQL–LDAP workflows, recognizing event-loss risks, and designing consistent, safe tests.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish *transaction synchronization*, *transaction manager*, and *LDAP compensating transaction*.
2. Explain the `beforeCommit`, `afterCommit`, and `afterCompletion` callbacks and completion statuses.
3. Register callbacks using `TransactionSynchronizationManager` and recognize when an actual transaction is active.
4. Use `@TransactionalEventListener` to call LDAP only after a database transaction commits successfully.
5. Explain why an LDAP failure in `AFTER_COMMIT` cannot roll back already-committed SQL data.
6. Compare direct callbacks with a *transactional outbox* when durable retries and reconciliation are needed.
7. Test commit, rollback, callback failures, timeouts, and invocation through a Spring proxy.

## 2. Three Easily Confused Concepts

### 2.1. The Transaction Manager Manages Resources

Spring's `PlatformTransactionManager` is the interface that manages transaction lifecycles. For JPA or JDBC, `JpaTransactionManager` and `DataSourceTransactionManager` manage the corresponding database resources. Spring LDAP also provides `ContextSourceTransactionManager` to support **client-side compensating transactions** when properly configured with `TransactionAwareContextSourceProxy`.

A Java method can invoke both a database and LDAP, yet the annotation:

```java
@Transactional(transactionManager = "databaseTransactionManager")
public void updateEmployee() {
    // Call JPA...
    // Call LDAP...
}
```

**only specifies that `databaseTransactionManager` controls the transaction here**. The LDAP command does not automatically become part of the SQL commit/rollback simply because it sits in the same method.

### 2.2. Transaction Synchronization Provides Lifecycle Hooks

A transaction manager can activate Spring's synchronization mechanism so interested components can register callbacks. For example:

- Before database commit: prepare auxiliary data or validate conditions within a safe scope.
- After database commit: notify another system that source data has been persisted.
- After rollback: clear in-memory state, record outcomes, or cancel pending tasks.
- After transaction completion: clean up resources or record metrics for both commit and rollback branches.

Synchronization manages **when callbacks run**; it does not provide a distributed commit protocol for LDAP.

### 2.3. Compensating Transactions Attempt to Undo LDAP Changes

If an application must modify multiple LDAP entries and recover when a later step fails, Spring LDAP provides a compensating mechanism (*compensating transaction*) via `ContextSourceTransactionManager` and the appropriate context proxy. This mechanism **attempts to send reverse LDAP operations**; it does not provide database-like isolation and ACID rollback.

| Concept | Purpose | Does It Make LDAP and SQL Commit Atomically? |
|---|---|---|
| `PlatformTransactionManager` for SQL | Start, commit, and roll back database transactions | No |
| `TransactionSynchronization` | Execute callbacks at milestones of the current transaction | No |
| `@TransactionalEventListener` | Bind event handling to a Spring transaction phase | No |
| `ContextSourceTransactionManager` | Coordinate LDAP compensating transactions | No |
| LDAP Transactions extension (RFC 5805) | Server-side LDAP transactions if supported | Does not auto-coordinate with SQL |

**Practical rule:** If you want "only send the LDAP command after SQL has committed," consider synchronization. If you want "multiple LDAP changes to be compensated on failure," evaluate compensating transactions. If you want "absolute guarantee that SQL and LDAP succeed together or fail together," the mechanisms above **do not satisfy that requirement on their own**.

## 3. How TransactionSynchronization Works in the Transaction Lifecycle

In Spring applications following the standard synchronous transaction model, Spring binds transaction state and synchronizations to the **current thread** via `TransactionSynchronizationManager`. As the transaction progresses through completion milestones, the framework triggers registered callbacks.

```mermaid
flowchart TD
    A["Service called via Spring @Transactional proxy"] --> B["Transaction manager opens SQL transaction"]
    B --> C["Application writes SQL and registers synchronization"]
    C --> D{"How does the flow end?"}
    D -->|Eligible to commit| E["beforeCommit / beforeCompletion"]
    E --> F{"SQL commit succeeds?"}
    F -->|Yes| G["afterCommit"]
    F -->|No| I["afterCompletion with error/rollback status"]
    D -->|Rollback| H["SQL rollback"]
    H --> I
    G --> J["afterCompletion: COMMITTED"]
    J --> K["Clean up transaction context"]
    I --> K
```

The diagram illustrates the main flow. When a pre-commit callback throws an exception, the transaction manager may switch to rollback; exact ordering and behavior when resource commit fails depend on the implementation. Do not infer from a single exception whether the database committed: verify the actual state.

### Callback Milestones

| API | When It Runs | Appropriate Use |
|---|---|---|
| `beforeCommit(boolean readOnly)` | Before the transaction attempts to commit; rollback is still possible | Flush/validate or prepare data; avoid triggering irreversible external side effects |
| `beforeCompletion()` | Before transaction completion | Clean up preparatory state; do not treat as commit confirmation |
| `afterCommit()` | After the transaction commits successfully | Run processing that depends on committed data, knowing later errors will not undo the commit |
| `afterCompletion(int status)` | After the transaction has completed | Logging, metrics, resource cleanup; inspect status `COMMITTED`, `ROLLED_BACK`, or `UNKNOWN` |
| `suspend()` / `resume()` | When Spring suspends or resumes synchronization | Mainly for resource-management components that must preserve context |

The status constants on `TransactionSynchronization` include `STATUS_COMMITTED`, `STATUS_ROLLED_BACK`, and `STATUS_UNKNOWN`. The `afterCompletion` callback may receive `UNKNOWN` if the outcome cannot be definitively determined due to a system failure.

**Do not equate `beforeCommit` with "already committed."** The transaction can still roll back after this callback executes. Therefore, sending permission emails, emitting non-durable events, or writing to LDAP inside `beforeCommit` can produce side effects for an SQL transaction that is later canceled.

## 4. Registering Callbacks with TransactionSynchronizationManager

`TransactionSynchronizationManager` provides key methods:

- `isSynchronizationActive()`: whether synchronization is active to register callbacks.
- `isActualTransactionActive()`: whether Spring recognizes an actual transaction as active.
- `registerSynchronization(TransactionSynchronization)`: registers a callback for the current synchronization; throws `IllegalStateException` if not active.
- `getSynchronizations()`: returns a snapshot of registered synchronizations; mainly used when building infrastructure, rarely needed in business logic.

**The first two checks are not synonymous.** A manager can enable synchronization even without an actual transaction at the resource layer. If logic needs certainty that a database transaction exists, verify the transaction manager, propagation, and actual transaction status.

### Helper Example for Registering a Post-Commit Action

```java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public final class CommitCallbacks {

    private CommitCallbacks() {
    }

    public static void afterSuccessfulCommit(Runnable action) {
        if (!TransactionSynchronizationManager.isSynchronizationActive()
                || !TransactionSynchronizationManager.isActualTransactionActive()) {
            throw new IllegalStateException(
                    "An active Spring transaction is required");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        action.run();
                    }

                    @Override
                    public void afterCompletion(int status) {
                        // Use status for cleanup/metrics if needed.
                        // STATUS_COMMITTED, STATUS_ROLLED_BACK, STATUS_UNKNOWN.
                    }
                });
    }
}
```

A service can call `CommitCallbacks.afterSuccessfulCommit(() -> ...)` while inside a `@Transactional` scope. However, the callback executes as the framework finishes the transaction; **if the post-commit action fails, the database has already committed**. The helper above illustrates the API mechanism; it does not handle retries or recovery after an unexpected application shutdown.

For business events, Spring provides `@TransactionalEventListener` to express intent more clearly. This approach is usually easier to maintain than scattering manual callbacks across services.

## 5. Transactional Event Listeners and Processing Phases

`@TransactionalEventListener` binds a listener to the transaction phase enclosing the moment an event is published. The phases are defined by `TransactionPhase`:

| Phase | Meaning | Suggested Usage |
|---|---|---|
| `BEFORE_COMMIT` | Executes before commit, while the transaction can still roll back | Prepare/validate data; do not trigger external side effects |
| `AFTER_COMMIT` | Runs only when the transaction completes with a successful commit | Best-effort synchronization after source data is accepted |
| `AFTER_ROLLBACK` | Runs only if the transaction rolled back | Clear temporary state, metrics, appropriate internal failure notices |
| `AFTER_COMPLETION` | Executes after completion, regardless of commit or rollback | Logging/metrics or general cleanup |

By default, `@TransactionalEventListener` uses **`AFTER_COMMIT`**. If an event is published **outside an appropriately managed transaction**, the listener typically **does not run** unless `fallbackExecution = true` is configured. Enable fallback only when running the listener without a transaction is acceptable; it does not create a prior commit.

A standard listener executes synchronously with event publication and transaction completion. Adding `@Async` moves execution to another thread; the transaction and context bound to the old thread **are not automatically propagated**. Likewise, offloading callbacks to an executor does not provide a durable queue if the application crashes.

## 6. Spring Boot Example: Updating LDAP Only After SQL Commits

Suppose the employee table in the database is the **primary source of truth**. When an administrator changes a display name, the system:

1. Updates `displayName` in SQL.
2. Publishes an `EmployeeNameChanged` event while the SQL transaction is active.
3. Only after SQL **commits successfully**, a listener sends an LDAP `Modify` command to update the user entry.

### 6.1. Event and SQL-Writing Service

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record EmployeeNameChanged(String uid, String displayName) {
}

@Service
public class EmployeeService {

    private final EmployeeRepository employees;
    private final ApplicationEventPublisher events;

    public EmployeeService(EmployeeRepository employees,
                           ApplicationEventPublisher events) {
        this.employees = employees;
        this.events = events;
    }

    @Transactional(transactionManager = "databaseTransactionManager")
    public void renameEmployee(String uid, String newDisplayName) {
        Employee employee = employees.findByUid(uid)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Employee not found: " + uid));

        employee.setDisplayName(newDisplayName);

        // Event published within the SQL transaction. Listener waits for AFTER_COMMIT.
        events.publishEvent(new EmployeeNameChanged(uid, newDisplayName));
    }
}
```

The example assumes the application already has `Employee` as a JPA entity, `EmployeeRepository` with `findByUid`, and a transaction manager bean named `databaseTransactionManager`. Inside a JPA transaction, entity changes are synchronized to the database at flush/commit according to JPA configuration; if commit fails, the `AFTER_COMMIT` listener does not perform the LDAP update.

### 6.2. Listener Sending LDAP Modify After Commit

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class EmployeeLdapSyncListener {

    private final LdapTemplate ldapTemplate;

    public EmployeeLdapSyncListener(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void syncName(EmployeeNameChanged event) {
        // Assumes LdapTemplate is configured with base dc=example,dc=org.
        // Entry uid=<uid>,ou=people must already exist.
        Name userDn = LdapNameBuilder
                .newInstance("ou=people")
                .add("uid", event.uid())
                .build();

        ModificationItem change = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("displayName", event.displayName()));

        ldapTemplate.modifyAttributes(
                userDn, new ModificationItem[] { change });
    }
}
```

**Prerequisites:** the LDAP server accepts `displayName` under the entry's schema, the service account has Modify permission, the DN is built validly, and `LdapTemplate` points to the right directory. Use `LdapNameBuilder` instead of raw string concatenation to avoid DN component escaping bugs. If the LDAP entry does not yet exist, `Modify` fails; the application needs a separate provisioning workflow.

### State Across Different Scenarios

| Scenario | Database | LDAP Listener | Final State |
|---|---|---|---|
| SQL commit succeeds, LDAP succeeds | New name saved | Runs and succeeds | Both systems match at verification time |
| SQL rollback | New name not saved | Does not run in `AFTER_COMMIT` phase | LDAP is not updated by this event |
| SQL commit succeeds, LDAP returns error | New name saved | Runs but fails | SQL committed; LDAP may still have the old name |
| SQL commit succeeds, app stops before callback | New name saved | May not have run | Risk of missed synchronization |
| LDAP timeout while sending Modify | New name saved | Unknown whether server applied it | Must re-read LDAP before deciding to retry |

**Semantics warning:** An error thrown from an `AFTER_COMMIT` listener can propagate up the call chain and make an HTTP request look like it failed, even though **SQL has already committed**. Never blindly retry the entire employee creation/update workflow based on "the request errored," as that can produce duplicate side effects.

### 6.3. When Is a Post-Commit Callback Sufficient?

Direct callbacks are better suited for **best-effort**, short tasks whose failures can be handled by other means and do not require strict delivery guarantees: metrics, recoverable cache invalidation, or non-critical notifications.

For LDAP used in authentication, authorization, or identity synchronization, missing an update can impact security and operations. In such cases, use a durable mechanism that tracks state, retries, and reconciles—such as the transactional outbox in the next section.

## 7. Transaction Synchronization Does Not Guarantee Atomicity Between SQL and LDAP

Two common ordering choices both leave a "gap":

**Writing LDAP before SQL commits**

```text
SQL transaction starts
  -> SQL UPDATE
  -> LDAP MODIFY succeeds
  -> SQL COMMIT fails
Result: LDAP changed, SQL did not commit.
```

**Writing LDAP only after SQL commits**

```text
SQL transaction starts
  -> SQL UPDATE
  -> SQL COMMIT succeeds
  -> LDAP MODIFY rejected or times out
Result: SQL committed, LDAP not guaranteed to be synchronized.
```

The second option avoids issuing LDAP commands when the SQL transaction rolls back, but **does not guarantee both resources succeed together**. The first option risks changing LDAP even when SQL fails. Both differ from XA/two-phase commit, which provides genuine commit coordination.

One more distinction: **Spring LDAP's compensating transaction** can try to undo a sequence of LDAP changes, but it does not create a joint ACID commit with `JpaTransactionManager`. Even when coordinating multiple managers in a logical transaction, sequential commits still leave a failure window between resources.

## 8. A Safer Design Using a Transactional Outbox

For critical LDAP synchronization, a practical approach is:

1. Within **the same SQL transaction**, update the employee record **and** insert a synchronization request record into an outbox table.
2. When SQL commits, both the employee data and the sync intent are durably saved together; if SQL rolls back, neither is stored.
3. A worker reads unprocessed outbox records, sends LDAP requests, and verifies outcomes.
4. On transient errors, the worker retries with backoff. On timeouts where server receipt is unclear, the worker **re-reads LDAP** before deciding the next step.
5. Mark the outbox event processed only after verifying the desired LDAP state; on permanent errors, alert and queue for reconciliation.

```mermaid
flowchart TD
    A["@Transactional service writes SQL"] --> B["Update employee and insert outbox"]
    B --> C{"SQL transaction"}
    C -->|Rollback| D["No durable event created"]
    C -->|Commit| E["Employee + outbox saved together"]
    E --> F["Worker picks up unprocessed outbox"]
    F --> G["LdapTemplate Modify"]
    G -->|Verified success| H["Mark DONE"]
    G -->|Transient error / timeout| I["Check LDAP and retry"]
    I --> F
    G -->|Permanent error| J["FAILED / NEEDS_REVIEW"]
```

### Example Write Operation Inside One SQL Transaction

```java
@Transactional(transactionManager = "databaseTransactionManager")
public void renameEmployee(String uid, String newName) {
    Employee employee = employees.findByUid(uid)
            .orElseThrow();

    employee.setDisplayName(newName);

    outboxRepository.save(new OutboxEvent(
            "EMPLOYEE_NAME_CHANGED",
            uid,
            newName,
            "PENDING"));
}
```

The snippet assumes `OutboxEvent` and `outboxRepository` types are defined by the application. In practice, the payload should include an **operation ID**, record version, creation timestamp, retry status, and attempt count. The worker should use `REPLACE_ATTRIBUTE` with a deterministic target value to support safe retries, while also handling event ordering so older updates do not overwrite newer ones.

**An outbox does not turn LDAP into an SQL transaction.** It provides a **durably stored synchronization intent** and recovery across restarts. Synchronization can still lag (*eventual consistency*), and events may be processed more than once; therefore, idempotency and version/order handling are required.

### Combining Post-Commit Events with an Outbox

You can use `@TransactionalEventListener(AFTER_COMMIT)` to **wake up the worker** immediately after SQL commits, reducing latency. However, the worker must still poll the outbox periodically or consume from a durable channel to recover if the callback is missed. **The outbox stored in SQL is the source of truth for pending work**, whereas the callback is merely a timing optimization signal.

## 9. What If the Active Transaction Is LDAP?

A service may declare:

```java
@Transactional(transactionManager = "ldapTransactionManager")
public void updateSeveralEntries() {
    // Multiple LdapTemplate calls through a transaction-aware ContextSource.
}
```

When configured properly, `ContextSourceTransactionManager` manages LDAP compensating transactions. Synchronizations registered for that transaction follow **the manager-controlled LDAP transaction lifecycle**, not an SQL transaction. An `afterCommit` callback means the manager passed through the successful completion phase of that logical transaction; it **does not prove other systems committed** or that all LDAP replicas already see the data.

Using compensating transactions properly typically requires:

- `ContextSourceTransactionManager` holding a reference to the target `ContextSource`.
- `TransactionAwareContextSourceProxy` wrapping the target context.
- `LdapTemplate`/`LdapClient`/ODM using the wrapped context and supported write APIs.
- The method being invoked through a Spring proxy with the correctly named `transactionManager`.

Compensating actions are **new LDAP requests** and can fail due to ACLs, schemas, connection loss, or concurrent changes. If a workflow uses both LDAP and JPA, clearly identify which transaction manager is driving synchronization and which system is the authoritative data source. Never infer that one manager's "after commit" callback means "after commit for all systems."

**You do not need custom transaction synchronization code to benefit from single-`Modify` atomicity.** Under LDAP semantics, changes within a single `ModifyRequest` on one entry have their own atomicity; synchronization challenges arise when multiple requests or multiple resources are involved.

## 10. Technical Pitfalls When Using Synchronization

### 10.1. Self-Invoking a `@Transactional` Method

In standard Spring AOP proxy mode:

```java
@Service
public class EmployeeFacade {
    public void outer() {
        changeName(); // Internal call: may bypass the transactional proxy.
    }

    @Transactional(transactionManager = "databaseTransactionManager")
    public void changeName() {
        // Publish event / register synchronization...
    }
}
```

An internal call via `this` is not intercepted by the Spring proxy like a call from another bean. As a result, the event may be published **outside an actual transaction**, preventing `@TransactionalEventListener` from running as expected. Place the transaction boundary on a service invoked by another bean, or use `TransactionTemplate` when direct programmatic control is needed.

### 10.2. Transactions on Another Thread

`TransactionSynchronizationManager` typically uses thread-bound state. Offloading work to `@Async`, an executor, or a newly spawned thread **does not automatically propagate** the active transaction. Do not check `isActualTransactionActive()` on the new thread and assume it shares the originating thread's SQL transaction.

If asynchronous post-commit processing is desired, use a durable work queue with its own ID and status; do not rely on a new thread inheriting context.

### 10.3. Writing to the Database Inside `AFTER_COMMIT`

Some transaction resources are still temporarily held by Spring during post-commit callbacks. If a listener needs to write **a new SQL record** and ensure it commits, invoke a method on another bean using a fresh transaction such as `@Transactional(propagation = Propagation.REQUIRES_NEW)` with the appropriate transaction manager.

```java
@Service
public class SyncAuditService {

    @Transactional(
        transactionManager = "databaseTransactionManager",
        propagation = Propagation.REQUIRES_NEW
    )
    public void recordSyncResult(String uid, String status) {
        // Write status in a new SQL transaction.
    }
}
```

The snippet assumes `org.springframework.transaction.annotation.Propagation` is imported and a corresponding repository exists. For the proxy to apply, invoke the method from **another bean**, not internally within the same class. Even then, if writing this audit fails after LDAP succeeded, you end up with another state requiring reconciliation; an outbox is generally a more resilient architecture for mandatory work.

### 10.4. Misunderstanding Rollback Rules

By default, `@Transactional` typically rolls back when a `RuntimeException` or `Error` escapes the method; checked exceptions require a `rollbackFor` rule if rollback is desired. Catching and swallowing an exception can cause the method to return normally and the manager to commit.

```java
@Transactional(
    transactionManager = "databaseTransactionManager",
    rollbackFor = Exception.class
)
public void changeCriticalData() throws Exception {
    // Requests rollback if a checked exception escapes.
}
```

Even with complete rollback rules, an error **after commit completes** cannot turn SQL into a rollback. Exception policies only apply before the transaction outcome is finalized.

### 10.5. Ordering Multiple Callbacks

Spring provides synchronization ordering via `Ordered`/`getOrder()` or `@Order`, depending on the listener type. If a flow depends on exact ordering among multiple callbacks, configure and test according to your Spring API/version; do not rely on accidental registration order. Callback ordering also does not solve the lack of cross-system atomicity.

## 11. Integration Testing: Observing Commit and LDAP State

Mocking an event publisher or `LdapTemplate` can be useful for unit tests, but is insufficient to confirm SQL actually committed and LDAP received the right change. Write **integration tests** using a test database, a test LDAP server, and properly configured transaction managers.

| Scenario | How to Trigger | What to Verify |
|---|---|---|
| SQL commit succeeds | Rename employee without errors | `AFTER_COMMIT` listener runs; LDAP receives the new value |
| SQL rollback | Throw `RuntimeException` before commit | Database does not store the new name; `AFTER_COMMIT` listener does not send LDAP update |
| SQL commit succeeds, LDAP fails | Have LDAP server reject Modify | SQL still holds the new name; error/reconciliation recorded, SQL rollback not falsely reported |
| LDAP timeout after commit | Simulate dropped response | Re-read LDAP before retrying because the server may have applied it |
| Event published outside transaction | Call publisher with no transaction | Listener does not run when `fallbackExecution = false` (default) |
| Self-invocation bypassing proxy | Call `@Transactional` method internally | Observe no transaction as expected |
| Different thread | Offload work to an executor | No originating transaction context by default |
| App stops after SQL commit | Interrupt before LDAP processing | Outbox remains `PENDING` and is recovered by worker |
| Two rapid rename events | Deliver older event after newer event | Worker checks version/order and does not overwrite the newer value |

### How to Verify After Commit

1. Seed a valid LDAP entry and an SQL employee record with the same `uid`.
2. Call the rename service **through the Spring bean proxy** and let SQL commit.
3. After the listener or worker finishes, re-read both the database and LDAP via **independent connections** to compare.
4. Repeat with an error before commit; ensure no corresponding LDAP request is issued.
5. Repeat with a rejected or timed-out LDAP Modify; verify database state, outbox/retry state, and logs reflect reality.
6. If using LDAP replicas, explicitly note which endpoint is queried (writer vs. replica) and observation timing; results may differ due to replication lag.

**Note on `@Transactional` tests:** If the test method itself is wrapped in a transaction that the test framework automatically rolls back at the end, `AFTER_COMMIT` callbacks **will not execute** as they do when a service commits in production. To test post-commit callbacks, explicitly end and commit the test transaction with the appropriate test utility or invoke the service from a test without an outer rolled-back transaction.

### Verifying Callback Registration

You can write a unit/integration test inside a transaction with synchronization enabled to check:

```java
assertTrue(TransactionSynchronizationManager.isSynchronizationActive());
assertTrue(TransactionSynchronizationManager.isActualTransactionActive());
```

These two assertions must run **inside a real transaction**, not arbitrarily anywhere in the test suite. To confirm application behavior, also assert post-commit/post-rollback side effects; those two flags alone do not prove callbacks executed.

## 12. Security and Operations When Synchronizing LDAP

Transaction synchronization mainly addresses **timing** of updates; it does not replace secure LDAP access design:

- **DNs:** Build DNs with `LdapNameBuilder` or an API with proper escaping; never concatenate user input directly into DNs or LDAP filters. For searches, prefer the corresponding filter builders/parameterization.
- **Schema and ACLs:** Confirm the entry exists, its object class permits the attributes being written, and the service account has appropriate permissions.
- **Connections:** Use LDAPS or StartTLS with server certificate verification; configure timeouts and connection pooling suited to your LDAP library and transaction requirements.
- **Sensitive data:** Never put passwords, credentials, secrets, or unnecessary personal data into event payloads, outbox tables, or logs.
- **Permission consistency:** If LDAP membership governs access control, never grant access by default before synchronization is confirmed. Provide `PENDING`/`FAILED` states and fail-closed denial rules per business requirements.
- **Observability:** Monitor pending outbox counts, sync latency, retry counts, LDAP errors by result code, and SQL–LDAP state drift.
- **Recovery:** On timeouts, never assume a lost response means the operation was not applied. Re-read LDAP and compare against desired values before retrying.

## 13. Common Misconceptions

**"Transaction synchronization is a distributed transaction manager."** False. It only coordinates callbacks bound to the lifecycle of a Spring-managed transaction.

**"`AFTER_COMMIT` means LDAP and SQL committed together."** False. SQL committed first; LDAP can still fail when the callback runs.

**"Publishing an event inside `@Transactional` makes the event durably stored."** False. Standard Spring application events are processed in memory; an ill-timed restart can lose them. Only an outbox stores sync intent alongside SQL.

**"`AFTER_ROLLBACK` can undo all emitted side effects."** False. A callback can perform compensating actions, yet reverse operations can still fail and cannot retract every external side effect.

**"`isSynchronizationActive()` proves an SQL transaction is active."** False. It indicates synchronization registration is enabled; it does not replace checking the manager and actual transaction status.

**"An `@Async` listener still shares the old transaction context."** False under standard thread-bound mechanics. Context does not automatically propagate to the new thread.

## 14. Hands-On Exercise

Build a mini-service managing employee display names with a database and a test LDAP server:

1. Create an employee table and a matching LDAP entry under `ou=people,dc=example,dc=org`.
2. Write a JPA `@Transactional` method that updates the display name and publishes `EmployeeNameChanged`.
3. Write an `@TransactionalEventListener(phase = AFTER_COMMIT)` using `LdapTemplate` to send **one** `ModifyRequest` for `displayName`.
4. Test both cases: when commit succeeds, LDAP is updated; when SQL rolls back, LDAP does not receive this event.
5. Intentionally force an LDAP timeout after SQL commit; document the divergence and explain why SQL cannot be rolled back.
6. Add an outbox table in the same SQL transaction, a retry worker, and event ordering checks. Simulate a restart to verify unsynchronized events survive.
7. Try switching the listener to `@Async` and compare observability, thread context, and execution timing against the synchronous listener.
8. Write a conclusion summarizing what synchronization solves versus what requires retries, reconciliation, or compensation.

**Completion criteria:** tests re-read both SQL and LDAP after each scenario; clearly distinguish "callback invoked," "LDAP accepted the change," and "both systems are consistent"; network errors do not cause blind retries or unintended access grants.

## 15. Key Takeaways

**Transaction synchronization with Spring** lets you tie work to commit/rollback milestones of a properly selected and managed transaction. In Spring LDAP applications, `TransactionSynchronization` and `@TransactionalEventListener` are especially useful when you want to send LDAP changes **only after SQL commits successfully**. Even so, callbacks cannot guarantee atomic commits across both systems and do not durably persist events on their own.

For critical LDAP updates, combine **a transactional outbox, idempotency, state re-verification, and reconciliation**. If you also use Spring LDAP's compensating transactions, treat LDAP rollback as reverse operations that can fail, independent of the SQL lifecycle.

### References

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and `TransactionPhase`.
- [Spring Framework API — TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html): before/after commit and afterCompletion callbacks.
- [Spring Framework API — TransactionSynchronizationManager](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronizationManager.html): managing thread-bound synchronization and transaction context.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, rollback rules, and AOP proxies.
- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/docs/3.1.4/reference/#transaction-support): LDAP compensating transaction mechanism and JDBC limitations.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511) and [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805): LDAP operation semantics and server-side transaction extension.
