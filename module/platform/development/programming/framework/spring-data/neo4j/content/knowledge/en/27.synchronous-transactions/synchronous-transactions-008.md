# Propagation, Timeout, and Isolation Within Neo4j's Support Limits

Spring's `@Transactional` provides numerous options for propagation, timeout, and isolation. However, the Spring Data Neo4j (SDN) transaction manager cannot map all of those options to corresponding capabilities in Neo4j. With `Neo4jTransactionManager`, the two supported propagation modes are `REQUIRED` and `REQUIRES_NEW`; isolation must be left at `DEFAULT`; and timeout is translated into a Neo4j transaction timeout. Understanding these limits helps avoid configurations that look valid on paper but fail when opening a transaction or behave differently from expectations.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building a graph data layer using node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, `ACTED_IN`, and `AuditEvent` to explain how to nest services in synchronous transactions, when an independent transaction is needed, how to set time limits, and how to handle data contention using Neo4j's locking mechanism.

## 1. Three Attributes Controlling Three Different Aspects

The attributes of `@Transactional` do not substitute for one another:

| Attribute | Question Answered | Example |
|---|---|---|
| `propagation` | Does the current call join an existing transaction or need its own transaction? | `REQUIRED`, `REQUIRES_NEW` |
| `timeout` | How long is the transaction allowed to run at most before the database terminates it? | `timeout = 5` seconds |
| `isolation` | Under what rules do concurrent transactions see and lock each other's data? | Neo4j default `READ_COMMITTED` |

Propagation governs transaction coordination between methods. Timeout sets a time limit for the transaction. Isolation relates to how Neo4j protects data against concurrent operations. Changing one attribute does not automatically change the other two.

## 2. Practical Limits of Neo4jTransactionManager

`Neo4jTransactionManager` implements Spring's `PlatformTransactionManager` and opens native transactions through the Neo4j Java Driver. SDN maps Spring's `TransactionDefinition` to the Driver's transaction configuration.

In current SDN, the transaction definition conversion only accepts:

- `Propagation.REQUIRED`.
- `Propagation.REQUIRES_NEW`.
- `Isolation.DEFAULT`.
- A positive timeout, if declared or configured as the default timeout.

Other propagation modes such as `SUPPORTS`, `MANDATORY`, `NOT_SUPPORTED`, `NEVER`, and `NESTED` are not part of the transaction manager's supported contract. Isolation levels other than `DEFAULT`, even when explicitly set to `Isolation.READ_COMMITTED`, are not mapped by `Neo4jTransactionUtils` when opening a new physical transaction.

| Spring Configuration | Supported by Neo4jTransactionManager | Outcome to Understand |
|---|---|---|
| `REQUIRED` | Yes | Joins the current transaction or opens a new one |
| `REQUIRES_NEW` | Yes | Suspends the current transaction and opens an independent Neo4j transaction |
| `SUPPORTS` | Not part of SDN contract | Do not rely on optional join/non-transactional execution |
| `MANDATORY` | Not part of SDN contract | Do not use to require a pre-existing transaction |
| `NOT_SUPPORTED` | Not part of SDN contract | Do not use to suspend a transaction and run non-transactionally |
| `NEVER` | Not part of SDN contract | Do not use to forbid an existing transaction |
| `NESTED` | No | Neo4j does not provide savepoints to partially roll back a transaction |
| `Isolation.DEFAULT` | Yes | Uses Neo4j's default isolation |
| `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE` explicitly declared | Not mapped when opening a new transaction | When joining an outer transaction, Spring uses the outer transaction's characteristics by default |

These are limits of SDN's transaction manager, not the full list of propagation/isolation options supported by Spring Framework across all database types. If migrating an application from JPA/JDBC to SDN, do not copy old transaction annotations verbatim without checking compatibility.

## 3. REQUIRED: Joining the Current Transaction

`Propagation.REQUIRED` is the default value of `@Transactional`. If no transaction exists, Spring opens a new Neo4j transaction. If a transaction opened by an outer service already exists, the called method joins that transaction.

```java
@Service
public class PersonService {

    private final PersonRepository personRepository;
    private final AuditService auditService;

    public PersonService(
            PersonRepository personRepository,
            AuditService auditService) {
        this.personRepository = personRepository;
        this.auditService = auditService;
    }

    @Transactional
    public Person renameAndAudit(String personId, String newName) {
        Person person = personRepository.findByPersonId(personId)
            .orElseThrow();

        person.setName(newName);
        Person saved = personRepository.save(person);

        auditService.recordRename(personId, newName);
        return saved;
    }
}
```

The `recordRename()` method can also be annotated with `@Transactional` with the default `REQUIRED`:

```java
@Service
public class AuditService {

    private final AuditRepository auditRepository;

    public AuditService(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional
    public void recordRename(String personId, String newName) {
        auditRepository.save(new AuditEvent(
            "PERSON_RENAMED",
            personId,
            newName
        ));
    }
}
```

Both methods create two logical transaction scopes at the Spring layer while sharing one physical Neo4j transaction. If writing the audit fails and the transaction is marked rollback-only, the person's name change is rolled back as well.

If the inner method fails, the exception is caught in the outer method, and the outer method still attempts to commit, the application can receive `UnexpectedRollbackException`. This is how Spring informs the caller that the physical transaction rolled back even though the outer method reached the end normally.

## 4. REQUIRES_NEW: Opening an Independent Transaction

`Propagation.REQUIRES_NEW` instructs Spring to suspend the current transaction and open a new physical transaction for the inner method. SDN accomplishes this by unbinding the current resource holder from the thread, creating a new Neo4j session/transaction, and restoring the old resource once the inner transaction ends.

Example of independent audit logging:

```java
@Service
public class AuditService {

    private final AuditRepository auditRepository;

    public AuditService(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String personId, String action) {
        auditRepository.save(new AuditEvent(
            action,
            personId,
            "ATTEMPTED"
        ));
    }
}
```

If `recordAttempt()` commits successfully, the audit record persists even if the outer transaction subsequently rolls back. If the inner transaction rolls back, the outer transaction can still continue according to its own logic.

```mermaid
sequenceDiagram
    participant S as PersonService
    participant T1 as Outer Transaction
    participant A as AuditService
    participant T2 as REQUIRES_NEW Transaction
    S->>T1: Start transaction
    S->>T1: Update Person
    S->>A: recordAttempt()
    Note over T1: Suspend T1
    A->>T2: Open new transaction
    A->>T2: Save AuditEvent
    T2-->>A: Commit independently
    Note over T1: Resume T1
    S->>T1: Throw error
    T1-->>S: Rollback
    Note over T2: AuditEvent is preserved
```

Only use `REQUIRES_NEW` when the business logic truly wants the inner write to have an independent outcome—for example, auditing an attempt even if the main business operation fails. If the audit record must only exist when the main business update succeeds, use `REQUIRED` so both commit/roll back together.

### 4.1. REQUIRES_NEW Is Not NESTED

`REQUIRES_NEW` creates an independent transaction that can commit on its own. `NESTED` in Spring's model typically uses a savepoint within the same physical transaction, allowing a partial rollback followed by continuing the outer transaction. Neo4j does not provide an equivalent transaction savepoint, and SDN does not support `Propagation.NESTED`.

Do not mechanically replace `NESTED` with `REQUIRES_NEW`. The two options have different semantics: the new transaction can commit permanently even if the outer transaction fails.

### 4.2. Resources and Locks When Using REQUIRES_NEW

While the outer transaction is suspended, its session and any locks it holds remain active until that transaction ends. The `REQUIRES_NEW` transaction needs its own session/connection. Therefore:

- Sufficient connection/session pool capacity is needed for both the outer and inner transactions to coexist.
- If the inner transaction needs to write to a node or relationship currently locked by the outer transaction, it may have to wait.
- If the outer transaction is waiting for the inner method to finish while the inner transaction is waiting on a lock held by the outer transaction, execution can block until a lock or transaction timeout occurs.
- Writing independently to a separate audit node typically causes less contention than modifying the same node held by the outer transaction.

Do not use `REQUIRES_NEW` for every repository call. Keep `REQUIRED` as the default and only split transactions when an independent commit requirement genuinely exists.

## 5. Other Propagations Are Rejected

The following configurations are valid in Spring Framework generally, but are not among the propagation modes supported by `Neo4jTransactionManager`:

```java
@Transactional(propagation = Propagation.NESTED)
public void updatePartOfGraph() {
    // Not supported by Neo4jTransactionManager.
}
```

These propagations are outside the set supported by `Neo4jTransactionManager`. When SDN translates an unsupported transaction definition to open a new transaction, `Neo4jTransactionUtils` throws `IllegalTransactionStateException`. Specifically, `NESTED` within an existing transaction also requires savepoints; the transaction manager does not provide that mechanism, so Spring rejects the nested scope.

If optional logic needs to be callable from multiple contexts, structure service boundaries so callers always invoke a method with a `REQUIRED` transaction, or separate non-Neo4j logic out of the transaction. When an independent transaction is needed, use `REQUIRES_NEW` and explicitly confirm the independent commit semantics.

Do not place an unsupported propagation at the class level and assume only methods called in certain situations will fail. Class-level annotations apply to affected methods; configure the appropriate setting on each method as needed.

## 6. Timeout on @Transactional

Spring's `timeout` attribute is measured in seconds and must be a positive integer if declared:

```java
@Transactional(timeout = 5)
public void importPersonGraph() {
    // Neo4j operations in this transaction.
}
```

With SDN, the timeout is passed to the Neo4j Java Driver's `TransactionConfig.withTimeout(Duration.ofSeconds(...))`. When a transaction runs past the allowed duration, Neo4j can terminate it. Uncommitted changes will not be retained.

This timeout applies to the database transaction, not as a general timer for the entire HTTP request or all CPU work in the service. If the service calls external APIs, processes files, or waits for user input, configure separate timeouts for those systems.

### 6.1. Timeout When Joining a Transaction

With `REQUIRED`, if an inner method joins a transaction already opened by an outer method, the outer transaction's attributes apply. By default, a timeout declared on the inner method does not change the timeout already chosen for the active transaction.

```java
@Transactional(timeout = 20)
public void processOrder() {
    auditService.writeStep();
}

@Transactional(timeout = 3)
public void writeStep() {
    // Joins outer transaction: effective timeout remains 20 seconds.
}
```

If `writeStep()` uses `REQUIRES_NEW`, the new transaction gets its own 3-second timeout:

```java
@Transactional(propagation = Propagation.REQUIRES_NEW, timeout = 3)
public void writeStep() {
    // Independent transaction, 3-second timeout.
}
```

This matches Spring's propagation rules: a joined transaction inherits the outer transaction's characteristics; an independent transaction can have its own timeout.

### 6.2. Default Timeouts in Spring and Neo4j

If no timeout is set on the method, SDN uses the transaction manager's default timeout if configured. If the transaction manager has no custom timeout, the Driver uses Neo4j's server-side default timeout configuration.

Neo4j provides the server setting `db.transaction.timeout`. The default value `0` disables the default transaction timeout. You can set, for example, `10s` so the database terminates transactions exceeding that default limit.

```properties
# Configuration on the Neo4j server, not Spring Boot application.properties.
db.transaction.timeout=10s
```

If the application sends a custom timeout through the Java Driver, the per-transaction configuration overrides the server's default timeout according to the rules of the running Neo4j version. Check server/driver version behavior when relying on a custom timeout larger than the database-side default.

### 6.3. Transaction Timeout and Lock Acquisition Timeout Are Different

Neo4j also has `db.lock.acquisition.timeout`, which limits how long a transaction waits to acquire a lock. This is a different setting from `db.transaction.timeout`:

| Configuration | Meaning |
|---|---|
| `@Transactional(timeout = 5)` | Time limit for the Spring-opened transaction, passed to the Neo4j Driver |
| `db.transaction.timeout` | Database-side default timeout if the transaction does not specify its own timeout |
| `db.lock.acquisition.timeout` | Limit on how long to wait for a lock currently held by another transaction |

A transaction can be terminated for exceeding the transaction timeout or fail because it could not acquire a lock within the allowed time. These two errors have different causes and resolutions.

## 7. Configuring Timeout with TransactionTemplate

When programmatic transaction control is needed, `TransactionTemplate` can be used:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ImportService {

    private final TransactionTemplate transactionTemplate;

    public ImportService(PlatformTransactionManager transactionManager) {
        this.transactionTemplate = new TransactionTemplate(transactionManager);
        this.transactionTemplate.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRED
        );
        this.transactionTemplate.setTimeout(10);
    }

    public void importGraph() {
        transactionTemplate.execute(status -> {
            // Save nodes and relationships using repository/Neo4jTemplate.
            return null;
        });
    }
}
```

If the application has multiple `PlatformTransactionManager` beans, inject the right `Neo4jTransactionManager` bean. Only configure propagations supported by SDN: `PROPAGATION_REQUIRED` or `PROPAGATION_REQUIRES_NEW`. Do not set `PROPAGATION_NESTED` in `TransactionTemplate` with Neo4j.

## 8. Neo4j's Default Isolation

Neo4j uses `READ_COMMITTED` as its default isolation level. A transaction reading a node or relationship does not automatically block another transaction from writing to that data before the reading transaction ends. Therefore, the same transaction can re-read a property and observe a different value if another transaction committed a change in between.

Neo4j uses node- and relationship-level write locks when performing applicable write operations. Locks are held until the transaction commits or rolls back. This mechanism protects write changes and graph structure, but does not turn every read into an immutable snapshot for the duration of the transaction.

Do not declare custom isolation in `@Transactional`:

```java
// Invalid with Neo4jTransactionManager: SDN rejects isolation levels other than DEFAULT.
@Transactional(isolation = Isolation.SERIALIZABLE)
public void updateGraph() {
}
```

Even if you want to spell out `Isolation.READ_COMMITTED`, that explicit setting differs from `ISOLATION_DEFAULT`. If the method needs to open a new physical transaction, SDN rejects non-default isolation with `InvalidIsolationLevelException`. If a `REQUIRED` method joins an outer transaction, Spring ignores local isolation by default and uses the outer transaction's characteristics. Omit the `isolation` attribute to use Neo4j's default isolation.

## 9. Neo4j Does Not Expose JDBC Isolation Levels via Spring

Spring defines constants `READ_UNCOMMITTED`, `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE`. These levels cannot be requested directly through `Neo4jTransactionManager` via `@Transactional(isolation = ...)`.

| Spring Isolation | Usage with SDN |
|---|---|
| `DEFAULT` | Supported; uses Neo4j's default isolation |
| `READ_UNCOMMITTED` | Rejected |
| `READ_COMMITTED` | Rejected if declared explicitly; this is Neo4j's native default isolation |
| `REPEATABLE_READ` | Rejected |
| `SERIALIZABLE` | Rejected |

Neo4j can achieve serializable-like effects for certain operations by acquiring explicit write locks on shared nodes or relationships. That is a graph-level concurrency control technique, not changing the isolation level of the entire transaction via Spring.

## 10. Handling Lost Updates with Atomic Write Operations

For counter-increment operations, let Cypher perform both the read and write in the same expression:

```cypher
MATCH (counter:Counter {name: $name})
SET counter.value = counter.value + 1
RETURN counter.value AS value;
```

Because the right-hand expression depends directly on the property being updated, Neo4j automatically acquires a write lock before reading the property in this case. That avoids lost updates for this direct increment pattern.

A more error-prone pattern is reading the value in an earlier step, computing in the application, and then writing an absolute value:

```text
Transaction A reads value = 10
Transaction B reads value = 10
Transaction A writes value = 11
Transaction B writes value = 11
```

The final result is 11 despite two increments. To avoid this situation:

- Perform value-dependent updates in a single atomic Cypher statement.
- Use `@Version`/optimistic locking when updating an entity from previously read state and stale versions must be detected.
- Use uniqueness constraints and appropriate update conditions for critical data rules.
- Use explicit locking only when business logic requires serializing complex operations.

`@Version` detects certain stale-entity updates; it does not replace serializable isolation for full graph traversals or arbitrary reads.

## 11. Acquiring Explicit Write Locks for Complex Rules

Cypher has no general `LOCK` clause to lock arbitrary nodes. Neo4j documentation describes a workaround: temporarily set a property on the node to acquire a write lock, remove that property right after the lock is taken, and only then read and compute the data to update.

```cypher
MATCH (counter:Counter {name: $name})
SET counter.__lock__ = true
REMOVE counter.__lock__
WITH counter, counter.value AS currentValue
SET counter.value = currentValue + $delta
RETURN counter.value AS value;
```

The write lock is held until the transaction commits or rolls back even though the temporary property was removed in the same transaction. This approach can be used to serialize operations on the same node when calculation logic is more complex than a single direct update expression.

Use this technique only after understanding its impacts:

- The temporary property name must be reserved so it does not conflict with business data.
- The lock only protects the locked resource; other nodes are not automatically protected.
- Other transactions updating the same node will have to wait, increasing lock contention.
- Keep transactions short so locks are released quickly.
- Test for deadlocks and lock timeouts under multi-transaction workloads.

If the logic can be expressed as an atomic update, prefer that approach because it is simpler and generally lower-overhead.

## 12. How Do Propagation, Timeout, and Isolation Work Together?

The three attributes can be combined, while each still obeys its own limits:

```java
@Transactional(
    propagation = Propagation.REQUIRES_NEW,
    timeout = 5
)
public void writeIndependentAudit() {
    // Neo4j default isolation.
}
```

This example is valid because:

- `REQUIRES_NEW` belongs to the propagation modes supported by SDN.
- `timeout = 5` is converted to a 5-second transaction timeout.
- No `isolation` is declared, so Neo4j uses its default isolation.

The following example is invalid:

```java
@Transactional(
    propagation = Propagation.NESTED,
    isolation = Isolation.SERIALIZABLE,
    timeout = 5
)
public void updatePartOfGraph() {
}
```

`NESTED` is unsupported and `SERIALIZABLE` isolation is also rejected. Adding a timeout does not make the two unsupported attributes valid.

## 13. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Using `Propagation.NESTED` | Neo4j lacks the transaction savepoints SDN requires | Use `REQUIRED` or design an independent `REQUIRES_NEW` transaction if business-appropriate |
| Using `SUPPORTS`, `NOT_SUPPORTED`, `MANDATORY`, or `NEVER` | `Neo4jTransactionManager` only accepts `REQUIRED` and `REQUIRES_NEW` | Reorganize service boundaries around supported propagations |
| Declaring `Isolation.SERIALIZABLE` | SDN does not map custom isolation levels | Omit the isolation attribute; use Cypher locking when genuinely needed |
| Explicitly declaring `Isolation.READ_COMMITTED` | SDN does not map this isolation when opening a new transaction; when joining an outer transaction, Spring uses the outer config by default | Omit isolation to use the native default |
| Treating `REQUIRES_NEW` as a nested savepoint | The inner transaction can commit independently | Only use when inner results are acceptable even if the outer transaction rolls back |
| Using `REQUIRES_NEW` to write to the same node locked by the outer transaction | Inner transaction waits on a lock held by the outer transaction | Avoid writing to overlapping resources; shorten the outer transaction or adjust the design |
| Setting a small timeout on an inner `REQUIRED` method | Method joins the outer transaction, so local timeout is ignored by default | Set timeout on the outer opening transaction or use `REQUIRES_NEW` when independence is needed |
| Confusing transaction timeout with lock timeout | The two settings control two different kinds of waits | Distinguish `db.transaction.timeout` and `db.lock.acquisition.timeout` |
| Using multi-step read-modify-write | Vulnerable to lost updates under read committed | Use atomic Cypher updates, optimistic locking, or explicit locks |
| Holding transactions open too long | Locks and resources are held longer, increasing contention | Reduce work inside transactions and use reasonable batch sizes |

## 14. Pre-Declaration Transaction Checklist

- Determine whether the method should join an outer transaction or commit independently.
- Use `REQUIRED` as the default for general business flows.
- Only use `REQUIRES_NEW` when the inner transaction is allowed to commit/roll back independently.
- Do not use `NESTED`, `SUPPORTS`, `MANDATORY`, `NOT_SUPPORTED`, or `NEVER` with `Neo4jTransactionManager`.
- Leave `isolation` at `DEFAULT`; do not declare JDBC isolation levels.
- Set `timeout` on the method that actually opens the transaction, specified in seconds.
- Distinguish transaction timeout from lock acquisition timeout.
- Use atomic Cypher updates to avoid lost updates whenever possible.
- Use `@Version` when stale-entity updates must be detected.
- Acquire explicit write locks only when business rules demand it and lock contention has been evaluated.
- Keep transactions short and avoid calling external services while holding Neo4j locks.
- Test commit, rollback, timeout, deadlock, and behavior when an inner transaction uses `REQUIRES_NEW`.

## 15. Practice Exercises

1. Write two service methods using `REQUIRED`; verify changes in the inner method roll back with the outer transaction.
2. Change the audit-writing method to `REQUIRES_NEW`; intentionally roll back the outer transaction and verify the audit record is preserved.
3. Try declaring `NESTED`, `SUPPORTS`, and `NOT_SUPPORTED`; observe the corresponding transaction errors. Test `NESTED` inside an active transaction to observe the savepoint limitation.
4. Try `@Transactional(isolation = Isolation.READ_COMMITTED)` and `SERIALIZABLE`; observe `InvalidIsolationLevelException`.
5. Set a 3-second timeout on a transaction and run a query whose execution exceeds the limit; verify the transaction is terminated.
6. Configure `db.transaction.timeout` on the server and compare it with a custom timeout from the annotation.
7. Write two concurrent transactions incrementing a property; compare application-side read-modify-write against `SET n.value = n.value + 1`.
8. Test the dummy-property workaround to lock a node before reading its value; verify other transactions must wait until the first transaction finishes.
9. Create a scenario where `REQUIRES_NEW` updates the same node locked by the outer transaction; observe the lock wait and re-evaluate the design.

Upon completion, you should know that `Neo4jTransactionManager` only supports `REQUIRED` and `REQUIRES_NEW`, uses Neo4j's default isolation, and translates Spring timeouts into Driver transaction timeouts. For stricter concurrency requirements, address them at Neo4j's query and locking level rather than declaring an isolation level unsupported by SDN.

## References

- [Spring Data Neo4j — Neo4jTransactionManager API 8.1.2](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionManager.html)
- [Spring Data Neo4j — Neo4jTransactionUtils source](https://github.com/spring-projects/spring-data-neo4j/blob/bb97a751d7384b8b00764ac71d0023f469508fc4/src/main/java/org/springframework/data/neo4j/core/transaction/Neo4jTransactionUtils.java)
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)
- [Neo4j Operations Manual — Concurrent data access and isolation](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Neo4j Operations Manual — Transaction timeout](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/)
- [Neo4j Java Driver — TransactionConfig](https://neo4j.com/docs/api/java-driver/current/org.neo4j.driver/org/neo4j/driver/TransactionConfig.html)
