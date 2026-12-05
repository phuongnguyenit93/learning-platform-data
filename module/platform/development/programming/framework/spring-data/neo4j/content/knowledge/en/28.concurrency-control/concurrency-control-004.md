# Handling OptimisticLockingFailureException by Reloading Data

In an application using Spring Data Neo4j (SDN), multiple requests can concurrently read and update the same node. If two requests load the entity at the same version, the request that saves first updates the version in the database. The other request still holds stale data, so it must not silently overwrite the newer change. SDN signals `OptimisticLockingFailureException` so the application recognizes the conflict.

The proper way to handle this is to reload the entity in a new transaction, reapply the business intent on the latest data, and retry saving within a bounded number of attempts. Do not keep saving the old object carrying the stale version. Reloading gives the application a chance to merge changes or determine that the original request is no longer valid.

## 1. Why Does an Optimistic Locking Failure Occur?

Optimistic locking is suitable when conflicts are infrequent and the application wants to avoid locking data for the entire duration of a user's edit. SDN supports this mechanism via the `@Version` annotation on a `Long` property.

For example, two requests read the same person:

1. Request A reads the entity with `version = 4`.
2. Request B also reads the entity with `version = 4`.
3. A updates the name and saves successfully; SDN increments the version in the database to `5`.
4. B modifies the old object still having `version = 4` and calls `save`.
5. SDN detects that the version no longer matches and throws `OptimisticLockingFailureException`.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Neo4j
    A->>DB: Read Person (version 4)
    B->>DB: Read Person (version 4)
    A->>DB: Save version 4
    DB-->>A: Success, version 5
    B->>DB: Save version 4
    DB-->>B: OptimisticLockingFailureException
~~~

This error is not necessarily an infrastructure outage. It is a signal that the data has changed since the current request read it. The application needs to decide whether it can merge and retry automatically or must ask the user to resolve the conflict.

## 2. Declaring `@Version` on an Entity

For SDN to check the version on update, the entity needs a property annotated with `@Version`:

~~~java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String personKey;
    private String name;

    @Version
    private Long version;

    protected Person() {
    }

    public Person(String personKey, String name) {
        this.personKey = personKey;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getPersonKey() {
        return personKey;
    }

    public String getName() {
        return name;
    }

    public Long getVersion() {
        return version;
    }

    public void rename(String newName) {
        this.name = newName;
    }
}
~~~

`@Version` belongs to package `org.springframework.data.annotation.Version`. SDN manages this value: the version is initialized when creating a new entity and incremented automatically upon successful updates. Do not manually assign or increment the version in business code.

Repository used to load the latest entity:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, Long> {

    Optional<Person> findByPersonKey(String personKey);
}
~~~

In the example, `personKey` is a business key that should be kept unique via a Neo4j constraint. If using a business ID instead of a generated ID, SDN also requires a `@Version` field to distinguish new entities from existing ones.

## 3. Do Not Re-Save the Old Object After a Conflict

When `OptimisticLockingFailureException` is received, the object that failed to save still holds the old snapshot. Its `version` field does not represent the current version in the database. Do not:

- Repeatedly call `save` on the same stale object.
- Manually increment the version field to make the next save look valid.
- Swallow the error and report to the caller that the update succeeded.
- Use the stale data to replace the entire newly loaded entity.

Reload the entity from the repository, obtain the latest version, and reapply the business operation. If the entity has been deleted, the reload will not find it; that situation must be handled as a missing record rather than blindly retrying.

## 4. Reload and Retry Saving in a New Transaction

A save that fails with an optimistic locking failure typically causes the current transaction to fail or be marked rollback-only. Therefore, do not catch the exception inside the same transaction, reload, and keep using that transaction as if no error occurred.

A clean way to structure this is to separate the retry coordinator from the bean that performs a single update attempt:

- The coordinator bean does not hold an active transaction across the retry loop.
- Each attempt calls another bean annotated with `@Transactional`.
- If an attempt fails, the update bean's transaction rolls back before the exception is caught in the coordinator.
- The next attempt calls the update bean again, opening a new transaction and loading the fresh entity.

Bean performing a single update attempt:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class PersonUpdateAttempt {

    private final PersonRepository people;

    public PersonUpdateAttempt(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person rename(String personKey, String newName) {
        Person person = people.findByPersonKey(personKey)
            .orElseThrow(() -> new IllegalArgumentException(
                "Person not found: " + personKey
            ));

        person.rename(newName);
        return people.save(person);
    }
}
~~~

Each call to `rename` through the Spring proxy receives its own transaction for the load–modify–save operation. If `save` throws an optimistic locking failure, that transaction ends with a rollback and the exception propagates to the caller.

## 5. Bounded Retry Coordinator

The coordinator catches the exception outside the attempt's transaction and calls the update bean again. The following example limits attempts to a maximum of three and slightly increases the wait time:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private static final int MAX_ATTEMPTS = 3;

    private final PersonUpdateAttempt updateAttempt;

    public PersonService(PersonUpdateAttempt updateAttempt) {
        this.updateAttempt = updateAttempt;
    }

    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    public Person renameWithRetry(String personKey, String newName) {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                return updateAttempt.rename(personKey, newName);
            } catch (OptimisticLockingFailureException ex) {
                if (attempt == MAX_ATTEMPTS) {
                    throw ex;
                }

                try {
                    Thread.sleep(20L * attempt);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                        "Retry interrupted while updating person", interrupted
                    );
                }
            }
        }

        throw new IllegalStateException("Unreachable retry state");
    }
}
~~~

`Propagation.NOT_SUPPORTED` ensures the coordinator does not keep running inside an active transaction. If the caller has a transaction, Spring suspends that transaction during the retry loop; each call to `PersonUpdateAttempt.rename` starts its own transaction. Therefore, do not call this method if business rules require its changes to commit or roll back together with the suspended outer transaction.

Under high load, you can use exponential backoff with jitter to reduce the chance of multiple requests colliding again at the exact same moment. The retry count must be finite. If conflicts persist after the limit, return an appropriate error upstream so the user or business process can decide the next step.

## 6. Retrying Must Reload and Reapply the Business Intent

The most important part is not merely calling `save` again, but re-executing the entire cycle:

~~~mermaid
flowchart TD
    A[Start an attempt] --> B[Load latest entity]
    B --> C[Check business conditions]
    C --> D[Apply command to new entity]
    D --> E[Save]
    E -->|Success| F[Commit and return result]
    E -->|Version conflict| G[Rollback transaction]
    G --> H{Attempts remaining?}
    H -->|Yes| A
    H -->|No| I[Return conflict error]
~~~

For example, `rename` accepts `newName` as an independent command. On retry, the service loads the latest person and sets the name according to that command. This can be valid if business rules allow the latest request to win after verifying other conditions.

For operations that depend on the previous value, recompute the result on the newly loaded entity. For instance, adding 10 points must read the latest score and add 10, rather than saving an absolute score computed from the stale snapshot. Similarly, when adding a member to a collection relationship, load the latest aggregate and check whether the member is already present before adding.

## 7. Distinguishing Automatic Retries from Business Conflict Resolution

Reloading data does not automatically decide which change should win. Choose a policy based on the operation type:

| Operation Type | Handling After Reload | Notes |
|---|---|---|
| Independent update such as setting a field from a new command | Reapply the command value onto the new entity | Only suitable if policy allows the newer value to overwrite |
| Incremental update based on current value | Recompute the transformation on the latest value | Do not use a result computed from the stale snapshot |
| Adding an element to a collection | Re-check whether the element already exists before adding | Avoid creating business-duplicate relationships |
| Conditional state transition | Re-check current state and transition rules | If state is no longer valid, stop and report conflict |
| Two users editing the same field requiring user choice | Return conflict details to the API layer | Do not automatically overwrite another user's change |

For example, if user A changes the name to `Lan` and user B changes the name to `Minh`, B's retry could write `Minh` after loading the new version. That is a last-write-wins policy at the application layer. If the business domain does not accept that, compare the value the user read against the current value and require confirmation instead of auto-retrying.

## 8. When the Entity No Longer Exists or Conditions Have Changed

After a conflict, the reload may return `Optional.empty()` because another request deleted the entity. Or the entity may still exist, but its state changed such that the command is no longer valid.

Distinguish the outcomes:

- **Entity still exists and command is still valid:** you can reapply and try saving.
- **Entity was deleted:** return `NotFound` or the corresponding business result.
- **Entity still exists but business rules are no longer satisfied:** return a conflict or validation error; do not continue retrying.
- **Conflicts persist:** stop after the maximum number of attempts and report the error for the caller to handle.

Do not turn every error into a retry. Connection errors, Cypher syntax errors, permission errors, or validation errors are not solved by reloading the entity.

## 9. Be Careful with Side Effects Outside the Transaction

Retries can execute the same command multiple times. Therefore, do not send emails, invoke payment services, emit non-idempotent events, or make HTTP calls to external systems inside the retried method unless those side effects are controlled.

A safer structure:

1. Perform the graph update inside the transaction.
2. Once the transaction commits successfully, trigger side effects in a separate step.
3. If you must guarantee events are not lost between commit and publish, use a transactional outbox or an idempotent event-publishing mechanism.

If email sending is also retried, recipients could receive multiple emails even though only one graph update succeeded. Only retry operations that can be safely re-executed or already have an appropriate idempotency key.

## 10. Custom Cypher and `@Version`

SDN's automatic optimistic locking relies on entity metadata and is applied when saving entities through repositories or templates via the mapping mechanism. If you write custom Cypher to update nodes directly, do not assume the statement automatically enforces `@Version`.

With custom Cypher, if you want compare-and-set, include the expected version in the condition and increment the version in the same statement:

~~~cypher
MATCH (p:Person {personKey: $personKey})
WHERE p.version = $expectedVersion
SET p.name = $newName,
    p.version = p.version + 1
RETURN p.version AS version;
~~~

If no record is returned, either the version did not match or the node no longer exists; the application needs to distinguish both cases with an appropriate read. Do not mix manual version updates in Cypher with `repository.save` without a consistent convention, because two mechanisms managing the same version can cause unexpected conflicts.

## 11. Testing Optimistic Locking Scenarios

An integration test can simulate two entity copies at the same version:

1. Save a `Person` with `@Version`.
2. Read the entity into two separate objects `first` and `second`.
3. Modify and save `first`; verify the save succeeds and the version increments.
4. Modify `second` and call save; verify `OptimisticLockingFailureException` is thrown.
5. Reload the entity via the repository; verify the version and data reflect `first`'s change.
6. Apply `second`'s command to the fresh entity and save in a new transaction.
7. Verify the final result matches the chosen merge policy.

In addition to a successful retry, test cases where the entity is deleted between attempts, the command becomes invalid, and the conflict count exceeds the retry limit. These tests verify the application does not overwrite newer data with stale snapshots.

## 12. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Re-saving the stale object after catching the exception | Version remains outdated, so conflicts persist | Load the fresh entity in a new transaction |
| Manually incrementing the `version` field in Java | Bypasses SDN's version management and can cause inconsistencies | Let SDN manage `@Version` automatically |
| Catching the exception inside the failed transaction and continuing writes | Transaction may already be rolled back or rollback-only | Catch the error outside the attempt's transaction |
| Retrying only `save` without reloading | Still uses the stale snapshot | Retry the entire load–validate–modify–save cycle |
| Infinite retries | Increases load and may never terminate | Bound the retry count and add backoff |
| Retrying validation or connection errors too | Repeats errors that reloading cannot fix | Retry only identified optimistic locking failures |
| Reapplying a command without checking business rules | Can overwrite another user's valid change | Re-evaluate conditions and choose a conflict policy |
| Triggering side effects inside the retry block | Emails or events may be sent multiple times | Separate side effects from attempts or use outbox/idempotency |
| Using custom Cypher while ignoring version | Direct writes may not be protected by SDN's `@Version` | Implement compare-and-set yourself or use entity persistence |

## 13. Recommended Handling Workflow

1. Declare `@Version` on entities requiring optimistic locking and do not modify version manually.
2. When `save` throws `OptimisticLockingFailureException`, end and roll back the attempt's transaction.
3. Catch the error in a coordinator layer outside that transaction.
4. Open a new transaction and load the current entity from the repository.
5. Verify the entity still exists and the command is still valid.
6. Reapply the business intent onto the fresh entity, then call `save`.
7. Retry with a bounded attempt limit and appropriate backoff.
8. If conflicts persist or cannot be merged, propagate the error upstream for explicit handling.
9. Emit side effects only after the graph update commits successfully.

## 14. Self-Check

1. Why can two requests loading an entity at the same version cause one request to receive `OptimisticLockingFailureException`?
2. How does SDN manage `@Version` on a successful save?
3. Why should you not retry by calling `save` again on the stale object?
4. Why must the exception be caught outside the failed transaction?
5. What steps must a proper retry re-execute?
6. When should you auto-retry and when should you return a conflict to the user?
7. Why should you not send emails or call payment services inside a retry block?
8. When using custom Cypher to update a versioned entity, what must you ensure?

`OptimisticLockingFailureException` indicates that the snapshot being saved is stale compared to the data in Neo4j. End the failed transaction, reload the entity in a new transaction, re-check business rules, and apply the command to the latest data. Bounded retries are only appropriate when the operation can be safely repeated; if automatic merging is not possible, let the business layer handle the conflict transparently.

Reference: [Spring Data Neo4j – Metadata-based Mapping, Optimistic locking](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html).
