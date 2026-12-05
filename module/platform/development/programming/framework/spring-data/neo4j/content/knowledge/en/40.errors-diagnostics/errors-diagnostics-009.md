# Optimistic Locking, Constraint Violations, and Deadlocks

When multiple requests update a Neo4j graph concurrently, an application can encounter three distinct failure categories: **optimistic locking conflicts**, **constraint violations**, and **deadlocks**. All three can cause a write operation to fail, yet their causes and resolutions differ.

Spring Data Neo4j (SDN) supports optimistic locking via `@Version`. Neo4j enforces uniqueness and other constraints at the database level. The transaction engine detects deadlocks when transactions hold locks in conflicting orders and aborts one transaction to break the circular wait. Accurate diagnosis requires identifying the error category before deciding whether to reload data, return a conflict to the client, or retry the transaction.

## 1. Distinguishing the Three Error Categories

| Error category | Cause | Example | Common handling |
|---|---|---|---|
| Optimistic locking conflict | Entity was updated by another transaction after the current request read it | Two users concurrently edit the same `Person` with the same version | Reload data, merge changes, or return a conflict for user resolution |
| Constraint violation | Written data violates a Neo4j schema rule | Two `Person` nodes share an email declared as unique | Validate input data, return a business error; do not retry the same payload |
| Deadlock | Concurrent transactions hold locks and wait for each other's resources in opposing orders | Transaction A updates node X then Y; Transaction B updates Y then X | Let one transaction fail, reduce contention, and consider bounded full-transaction retries |

Do not lump every write failure into "database busy." Optimistic locking indicates data changed since it was read; constraint violations indicate schema-invalid data; deadlocks represent concurrent lock-acquisition conflicts.

## 2. Why Is Concurrent Update Control Needed?

Suppose two requests concurrently read the same `Person` node:

```text
Request A                         Request B
---------                         ---------
Read name = "An"                  Read name = "An"
Read version = 4                  Read version = 4
Change name to "Anh"              Change name to "Annie"
Write succeeds, version = 5
                                  Attempts write based on version = 4
                                  Detects data has changed
```

Without conflict detection, Request B would overwrite A's change even though B was built from stale data. This is a lost update.

Optimistic locking assumes conflicts are infrequent. It permits concurrent reads and validates the version at write time. If the version has changed, the write is rejected instead of silently overwriting.

## 3. Enabling Optimistic Locking with @Version

SDN uses `org.springframework.data.annotation.Version` on node entities:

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

    public void rename(String newName) {
        this.name = newName;
    }
}
```

For entities with application-assigned IDs, `Long version` starts as `null` on a new object. SDN uses version to detect a new entity and then manages the version value upon saving. Use the `Long` wrapper so the unversioned state is represented as `null`; primitive `long` always defaults to `0` and cannot represent this state the same way. Do not increment version manually in the service.

When reading an existing entity, SDN hydrates the version as well. When saving changes, SDN checks whether the read version still matches the database state. If another transaction updated the node, a write based on the stale version cannot succeed as a normal update.

`@Version` is not a uniqueness constraint. It controls concurrent updates on an entity; constraints like `IS UNIQUE` enforce data rules across every client writing to Neo4j.

## 4. Updating Entities Through a Repository

Repositories can use `save` like standard operations:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

The service loads the entity, mutates properties, and saves it back:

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
    public Person rename(String personId, String newName) {
        Person person = repository.findById(personId)
            .orElseThrow(() -> new PersonNotFoundException(personId));

        person.rename(newName);
        return repository.save(person);
    }
}
```

`PersonNotFoundException` is an application-defined business exception. SDN manages version during mapping and persistence; the service does not need to write version-increment statements for standard repository operations.

## 5. What Happens When the Version Is Stale?

Suppose both transactions read the entity at version `4`:

1. Transaction A renames and saves successfully. Version increments to `5`.
2. Transaction B still holds the object with version `4`.
3. When B saves, SDN detects the database version is no longer `4`.
4. SDN reports an optimistic locking failure instead of overwriting A's data.

At the Spring Data layer, this error is typically represented by `OptimisticLockingFailureException` in `org.springframework.dao`. It belongs to the `ConcurrencyFailureException` hierarchy.

Example handling at the API boundary:

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OptimisticLockingFailureException.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    public ApiError handleOptimisticLocking(OptimisticLockingFailureException exception) {
        return new ApiError(
            "CONCURRENT_UPDATE",
            "The data was updated by another operation. Please reload and try again."
        );
    }
}
```

`ApiError` is an application-defined response DTO. HTTP `409 Conflict` is appropriate when the client needs to know the operation cannot be applied to the current version of the data.

## 6. What Should Happen After an Optimistic Locking Failure?

Do not catch `OptimisticLockingFailureException` and re-save the same stale object. That object still carries the outdated version, so subsequent saves will keep failing or drop another request's changes if the application bypasses version checks.

Choose handling based on business semantics:

- **Return conflict:** Appropriate for edit forms where the user needs to view the latest data and decide how to merge.
- **Reload and reapply the command:** Appropriate for independent modifications that can be safely recomputed from the latest state.
- **Rule-based merge:** Appropriate when two requests modify disjoint fields and business rules explicitly define how to combine them.
- **Discard the operation:** Appropriate when the request is obsolete or no longer needed.

For example, if a command simply increments a counter and business rules permit accumulation, reload the latest value and apply the increment. If a command overwrites an entire user-entered name or address, never silently overwrite the latest data without a merge decision.

An optimistic locking failure does not mean the database is broken. It signals that data changed since the read the request relied upon.

## 7. Custom Cypher Does Not Automatically Apply @Version

`@Version` is applied by SDN during entity mapping and framework-managed persistence operations. Hand-written Cypher via `@Query`, `Neo4jClient`, or the Neo4j Driver does not automatically get version predicates or version increments added by SDN.

If optimistic concurrency is needed for custom Cypher, check and increment the version explicitly:

```cypher
MATCH (p:Person {personId: $personId})
WHERE p.version = $expectedVersion
SET p.name = $newName,
    p.version = p.version + 1
RETURN p;
```

If the version mismatches, the query returns no node. The application can map an empty result to a conflict. Ensure all write paths to this entity follow the same version convention; if one path updates properties without incrementing version, other optimistic-locking paths will fail to detect the change.

For multi-step queries, perform the check and update inside the same transaction. When a query returns empty, distinguish between a missing entity and an entity whose version mismatched; use an additional lookup in the same transaction or return an explicit status result.

## 8. Constraint Violations Are Schema-Level Data Errors

Constraints are enforced by Neo4j at the database level. For example, if each `Person`'s email must be unique:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;
```

When two transactions concurrently try to create or update nodes with the same email, Neo4j only allows a final state satisfying the constraint. The violating operation fails.

Constraint violations differ from optimistic locking:

- Optimistic locking checks whether an entity is still at the version the caller read.
- Uniqueness constraints check whether a property value collides with another node under the same label.
- Two requests can read two completely different entities at completely different versions and still conflict by assigning the same email.

For example, two accounts `P-101` and `P-202` have separate versions. Both could be updated to `same@example.com`; individual node versions cannot prevent duplicate emails. A uniqueness constraint is the right mechanism to enforce that rule.

## 9. Distinguishing Uniqueness, Existence, and Node Key Constraints

A uniqueness constraint does not automatically require a property to exist. If `email` must be both required and unique, select constraints compatible with your Neo4j version and edition:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;
```

Property existence constraint:

```cypher
CREATE CONSTRAINT person_email_required IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS NOT NULL;
```

A node key constraint combines existence and uniqueness across one or more properties:

```cypher
CREATE CONSTRAINT person_email_key IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.email) IS NODE KEY;
```

Property existence and node key constraints have Neo4j edition support requirements. Check your database edition/version before using them. In all cases, service-layer validation helps return user-friendly errors, but does not replace database constraints when multiple clients can write data.

## 10. Handling Errors When Creates or Updates Violate Constraints

With repositories and templates, errors from Neo4j are typically translated into Spring's data access exception hierarchy. Constraint violations may surface as `DataIntegrityViolationException` or a Spring Data/Driver exception with a corresponding cause, depending on the call path and version.

At the API boundary, a confirmed uniqueness violation can map to `409 Conflict` or `422 Unprocessable Entity`, depending on the API contract. Do not catch every `DataIntegrityViolationException` and always reply "email already exists," because the failure might come from a different constraint.

For diagnostics, record:

- The outermost Spring exception class.
- The root cause and Neo4j error code, if present.
- The constraint name or label/property mentioned in the error message.
- The running operation and correlation/request ID.

Never expose raw stack traces, internal queries, or database connection details to clients. Translate errors into clear business codes once the specific constraint is identified.

## 11. Checking Legacy Data Before Creating Constraints

If the database already holds data, creating a uniqueness constraint can fail if duplicates exist. Find duplicate emails first:

```cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
WITH p.email AS email, count(*) AS occurrences
WHERE occurrences > 1
RETURN email, occurrences
ORDER BY occurrences DESC;
```

Check for nodes missing an email:

```cypher
MATCH (p:Person)
WHERE p.email IS NULL
RETURN count(p) AS peopleWithoutEmail;
```

Resolve duplicates according to business rules before creating the constraint. Do not blindly delete duplicate nodes if they carry relationships or dependent data that must be merged.

After creating the constraint, verify the schema:

```cypher
SHOW CONSTRAINTS;
```

Manage constraint changes with versioned migrations so development, test, and production environments maintain consistent schemas.

## 12. What Is a Deadlock in Neo4j?

Neo4j uses locks to coordinate concurrent transactions updating the graph. A deadlock occurs when one transaction holds a lock needed by another, while the second transaction holds a lock the first is waiting for.

Example of two transactions updating two nodes in opposite orders:

```text
Transaction A                    Transaction B
--------------                    --------------
Acquire lock on node X            Acquire lock on node Y
Request lock on node Y            Request lock on node X
Wait for B to release Y           Wait for A to release X
             \\                  /
              \---- Deadlock ---/
```

Neo4j detects the wait cycle and aborts one transaction to break the deadlock. The remaining transaction can proceed once the required lock is released. The application must handle the aborted transaction as a failed execution.

A deadlock is not the same as a lock timeout. A deadlock is a detected cycle; a timeout occurs when a transaction waits longer than a configured limit. Both can fail a transaction, but diagnosis from error codes and logs differs.

## 13. Common Causes of Deadlocks

Several patterns easily create lock contention:

- Two transactions update the same set of nodes or relationships in different orders.
- Multiple concurrent requests transition cross-linked entities.
- Write transactions run too long, holding locks for extended periods.
- A broad business operation updates many nodes without a deterministic ordering.
- Multiple workers process batches with overlapping elements.
- `MERGE`, `SET`, `DELETE`, or relationship operations contend on the same graph region.

Multiple requests merely reading the same node do not cause deadlocks. Deadlocks involve lock-acquiring operations and lock acquisition order. Read-only transactions typically do not create the same write conflicts as two transactions mutating the graph.

## 14. Designing a Consistent Update Order

If a business operation must update multiple nodes, establish a deterministic order and use the same order across all code paths.

For example, standardize on processing nodes in ascending `personId` order:

```java
import java.util.List;
import java.util.stream.Stream;

List<String> orderedIds = Stream.of(firstPersonId, secondPersonId)
    .sorted()
    .toList();

for (String personId : orderedIds) {
    updatePersonInCurrentTransaction(personId);
}
```

This example only illustrates ordering IDs before updating; `updatePersonInCurrentTransaction` is an application-defined persistence operation that must participate in the current transaction. When paths share the same ordering, the chance of acquiring locks in opposing orders drops.

For batches, sort keys before processing and choose reasonable batch sizes. Never keep a transaction open while making HTTP calls, sending emails, or waiting on external I/O unnecessarily.

## 15. Reducing Lock Hold Duration

To lower deadlock probability and lock contention:

1. Keep transactions short, wrapping only operations that require atomicity.
2. Read and validate data before starting the write phase if business flow allows.
3. Update only nodes/relationships that actually need changes.
4. Avoid loading large graphs and rewriting everything when only one property needs to change.
5. Split large write batches into smaller batches with clear transaction boundaries.
6. Use indexes/constraints to locate root nodes efficiently, avoiding queries that scan excessive data.
7. Maintain consistent update ordering across code paths.
8. Monitor long-running transactions and queries with abnormally high DB hits.

Do not split a business operation into multiple tiny transactions if doing so breaks required atomicity. Balance transaction scope, lock count, and data correctness.

## 16. Recognizing Deadlocks via Neo4j Error Codes

The Neo4j Driver returns error codes following Neo4j's error classification. Deadlocks typically carry the code:

```text
Neo.TransientError.Transaction.DeadlockDetected
```

The `TransientError` prefix indicates the failure is potentially temporary and another execution may succeed. When SDN uses Spring's transaction abstraction, the error may be wrapped in a Spring exception; inspect the root cause and Neo4j error code instead of relying solely on the outermost class.

Distinguishing symptoms:

| Symptom | Meaning | Handling |
|---|---|---|
| `OptimisticLockingFailureException` | Entity version no longer matches | Reload/merge or return conflict |
| `Neo.TransientError.Transaction.DeadlockDetected` | Transaction aborted due to deadlock | Align lock order, shorten transactions; bounded retry if safe |
| `Neo.ClientError.Schema.ConstraintValidationFailed` | Write violated a constraint | Fix data or handle business conflict; do not retry same payload |
| Constraint violation error code | Data violates schema | Fix input or handle duplicate; do not retry same payload |
| Connection/availability error | Driver cannot reach server or cluster | Check connectivity, availability, and retry under suitable transient policy |

Logs should include request ID, transaction/business operation, relevant entity IDs, and error code. Never log passwords, tokens, or sensitive personal data.

## 17. When Should You Retry?

Retries suit transient errors likely to resolve on re-execution, such as a transaction aborted by a deadlock. Retrying is not a cure-all for write failures.

| Error type | Retry the same payload? | Reason |
|---|---|---|
| Transient deadlock | Possibly, with limits and backoff | Transaction was aborted; a fresh run may acquire locks under different timing |
| Optimistic locking conflict | Do not retry the same stale entity | Version is still stale; reload and merge or return conflict |
| Unique constraint violation | No | Identical data will violate the exact same rule again |
| Validation/business rule error | No | Input or business state needs fixing |
| Network timeout with unknown commit outcome | Only with an idempotency strategy | Client cannot tell whether the transaction already committed |

The Neo4j Java Driver provides managed transaction functions such as `executeRead` and `executeWrite` that retry certain transient errors. However, do not infer that every SDN Spring `@Transactional` method automatically retries the whole service method. If Spring-level retries are needed, configure a dedicated retry mechanism outside the transaction boundary so each attempt opens a fresh transaction.

## 18. Retry the Entire Transaction, Never Mid-Transaction

Once a transaction has deadlocked and rolled back, do not reuse transaction/session state from the failed attempt. Retries must invoke the full unit of work in a new transaction.

A clean structure places retry on a facade and the transaction on a separate bean:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonWriteTransaction {

    private final PersonRepository repository;

    public PersonWriteTransaction(PersonRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(String personId, String newName) {
        Person person = repository.findById(personId)
            .orElseThrow(() -> new PersonNotFoundException(personId));
        person.rename(newName);
        repository.save(person);
    }
}
```

The facade does not open a transaction around the retry loop:

```java
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.support.RetryTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonCommandFacade {

    private final RetryTemplate retryTemplate;
    private final PersonWriteTransaction writeTransaction;

    public PersonCommandFacade(
            RetryTemplate retryTemplate,
            PersonWriteTransaction writeTransaction) {
        this.retryTemplate = retryTemplate;
        this.writeTransaction = writeTransaction;
    }

    public void renameWithRetry(String personId, String newName) {
        retryTemplate.execute(context -> {
            writeTransaction.rename(personId, newName);
            return null;
        });
    }
}
```

This example assumes the application configured `RetryTemplate` with a small attempt count, backoff, and a retry policy matching verified transient exceptions. `PersonWriteTransaction` is a separate bean so every call passes through the transaction proxy. Do not annotate the facade with `@Transactional`, otherwise attempts would share a single outer transaction.

Basic configuration example with Spring Retry 2.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class RetryConfiguration {

    @Bean
    RetryTemplate neo4jRetryTemplate() {
        return RetryTemplate.builder()
            .maxAttempts(3)
            .exponentialBackoff(100, 2.0, 1_000)
            .retryOn(TransientDataAccessException.class)
            .build();
    }
}
```

This is an illustrative configuration for an application with the Spring Retry dependency added. In production, replace the broad retry condition with a policy inspecting the root cause/error code so only deadlocks or business-approved transient errors are retried. The attempt count in `maxAttempts` includes the initial invocation.

Do not blindly retry every `TransientDataAccessException` if that hierarchy includes unsuitable errors. In production, filter by root cause/error code, cap attempts, add exponential backoff and jitter, and log retry counts.

## 19. Retries Must Be Safe with Side Effects

A transaction may roll back while external side effects outside Neo4j have already occurred. For example, a service sends an email and then writes to the graph; if the write transaction deadlocks and retries, the email could be sent twice.

To make retries safe:

- Defer side effects until after commit via appropriate transaction events or the outbox pattern.
- Use idempotency keys for requests that may be replayed.
- Ensure commands can be reapplied without creating duplicate records or relationships.
- Do not generate a fresh ID on each retry if business rules need to recognize the same request.
- Retry only when you know the prior transaction rolled back or you have a way to verify commit outcome.

In particular, a connection timeout after sending commit can leave an unknown outcome from the client's perspective. Do not automatically resend a non-idempotent creation command without an idempotency key or state check.

## 20. Testing Optimistic Locking

Integration tests must use two independent transactions to prove a stale object cannot overwrite newer changes. Test outline:

1. Create `Person` and save to obtain the initial version.
2. In Transaction A, load the entity and retain the object with its version.
3. In Transaction B, load the same entity, update, and commit.
4. Return to A, modify the stale object, and attempt to save.
5. Verify SDN throws `OptimisticLockingFailureException`.
6. Read again in a fresh transaction and verify B's value was preserved.

Do not place the whole test inside a single transaction if the goal is simulating two competing transactions. Use two Spring-managed service beans or two independent transaction boundaries to control read/write ordering.

## 21. Testing Constraint Violations

Integration tests for uniqueness constraints should verify the database rejects duplicates:

1. Create the constraint in the test database or use the migrated schema.
2. Save a `Person` with a specific email.
3. Attempt to save another `Person` with the same email.
4. Verify the second operation fails with the corresponding constraint error.
5. Query the database and verify only one node holds that email.
6. Clean up test data by unique ID afterward.

Do not test only service-layer validation. Constraint tests must actually send write operations to Neo4j to prove the database enforces data protection.

## 22. Testing and Reproducing Deadlocks

Deadlocks are concurrency bugs, so tests need multiple transactions running concurrently on the same resources. A test scenario can:

1. Create two nodes A and B.
2. Have the first transaction update A then B.
3. Have the second transaction update B then A.
4. Use a latch/barrier to synchronize both transactions after acquiring their first lock before requesting the second lock.
5. Capture the error code and confirm one transaction is aborted.
6. Re-run the same operation with a unified lock order and observe deadlocks decrease or disappear.

Deadlock tests can depend on timing and server settings. Use an isolated integration environment, reasonable timeouts, and latches rather than relying on `Thread.sleep()` to induce race conditions. Do not run heavy stress tests against a database shared with other developers.

## 23. Quick Diagnostic Table

| Symptom | First check | Resolution |
|---|---|---|
| Saving entity reports optimistic locking failure | Does entity have `@Version`? When was the object read? | Reload, merge command, or return HTTP 409 |
| Two distinct entities without version conflict share duplicate email | Is there a uniqueness constraint on label/property? | Create constraint and validate inputs |
| Constraint creation fails on deployment | Does existing data contain duplicates or missing properties? | Query violating data and clean up before migration |
| Neo4j reports `DeadlockDetected` | Do transactions update the same nodes/relationships in different orders? | Standardize lock order, shorten transactions, bounded retry |
| Retries continue failing repeatedly | Is retry policy catching non-transient errors? Is backoff sufficient? | Filter error codes, reduce contention, cap retries |
| Duplicate data created after retry | Non-idempotent command or new ID generated per attempt | Use idempotency keys and stable business IDs |
| Custom Cypher misses stale versions | Does the query check and increment version? | Add explicit compare-and-set or use entity persistence APIs |
| Test fails to reproduce conflict | Are operations truly running in independent concurrent transactions? | Use two transactions/sessions and a synchronization barrier |

## 24. Process for Handling Optimistic Locking, Constraints, and Deadlocks

1. Record the exception class, root cause, and Neo4j error code.
2. Classify the failure as optimistic locking, constraint violation, deadlock, or another connectivity error.
3. For optimistic locking, reload the entity and decide whether to merge or return a conflict; do not re-save the stale-version object.
4. For constraint violations, identify the constraint/label/property and check input data; do not retry the same payload.
5. For deadlocks, inspect concurrent transactions writing to the same graph region and their lock acquisition order.
6. Shorten transactions, standardize update order, and size batches appropriately.
7. Retry only verified transient errors; retry the entire transaction in a fresh transaction with backoff and bounded attempts.
8. Ensure commands are idempotent and external side effects are not duplicated.
9. Test version conflicts, duplicate constraints, and deadlocks separately in a Neo4j integration environment.
10. Monitor conflict rates, constraint errors, deadlocks, and retry counts to refine design.

## 25. Key Takeaways

Spring Data Neo4j's `@Version` protects entities from lost updates via optimistic locking. When an entity has changed since it was read, SDN reports `OptimisticLockingFailureException`; the application must reload, merge, or return a conflict instead of overwriting with the stale object. Custom Cypher does not apply version checks automatically, so you must explicitly compare and increment version if you want the same guarantee.

Constraints such as `IS UNIQUE`, property existence, or node keys are enforced by Neo4j at the database level. A constraint violation is a schema data error, not a version conflict, and generally cannot be solved by retrying the exact payload. Deadlocks occur when transactions contend for locks in conflicting orders; Neo4j detects them and aborts one transaction. Keep transactions short, update resources in a deterministic order, and retry only verified transient errors in a fresh transaction with backoff, bounds, and idempotency. Classifying these three error groups properly protects concurrent data and avoids turning business errors into infinite retry loops.

## References

- [Spring Data Neo4j – Optimistic locking](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html#mapping-optimistic-locking)
- [Neo4j Operations Manual – Locking](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
- [Neo4j Operations Manual – Deadlocks](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/#deadlocks)
- [Neo4j Cypher Manual – Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
- [Neo4j Java Driver – Error handling](https://neo4j.com/docs/java-manual/current/query-simple/#_error_handling)
