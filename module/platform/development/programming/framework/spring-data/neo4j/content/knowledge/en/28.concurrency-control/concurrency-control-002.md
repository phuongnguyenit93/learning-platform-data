# Optimistic Locking with @Version on an Entity

In a Spring Data Neo4j application, multiple requests can read the same node and update it almost simultaneously. For example, two staff members open the details of a product; both see 10 units available. The first person reserves 4 units and saves successfully. If the second person still saves the stale data without detecting the earlier change, the new quantity can overwrite the first person's result.

**Optimistic locking** solves this scenario by attaching a version number to the entity. On each successful update, Spring Data Neo4j increments the version. When a stale entity is saved with a version that no longer matches the database, the operation is rejected and an `OptimisticLockingFailureException` is thrown. The application can reload the fresh data, recompute the business logic, and ask the user to retry when appropriate.

## 1. How Does Optimistic Locking Work?

Optimistic locking assumes conflicts do not happen frequently. Multiple transactions can read the same version without holding locks throughout the time the user is processing. Conflicts are checked only at write time.

Suppose node `InventoryItem` has `version = 5`:

1. Transaction A reads the product and receives version `5`.
2. Transaction B also reads the product and receives version `5`.
3. A updates the quantity and saves successfully. The version in the database increases to `6`.
4. B attempts to save the entity still carrying version `5`.
5. Spring Data Neo4j detects that B's version is no longer current and throws `OptimisticLockingFailureException`.

```text
Database: version = 5
       /                 \
      /                   \
Transaction A          Transaction B
read version 5         read version 5
update                  update
save version 5          save version 5
      |                      |
      v                      v
success                 conflict
database version = 6   OptimisticLockingFailureException
```

As a result, A's change is not silently overwritten by B. B must re-read the current state before deciding whether the business operation can proceed.

## 2. Declaring @Version on an Entity

Spring Data Neo4j uses the `@Version` annotation from Spring Data Commons:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("InventoryItem")
public class InventoryItem {

    @Id
    private String sku;

    @Version
    private Long version;

    private long available;

    protected InventoryItem() {
    }

    public InventoryItem(String sku, long available) {
        this.sku = sku;
        this.available = available;
    }

    public String getSku() {
        return sku;
    }

    public Long getVersion() {
        return version;
    }

    public long getAvailable() {
        return available;
    }

    public void reserve(long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
        if (available < quantity) {
            throw new IllegalStateException("Insufficient stock in inventory");
        }
        available -= quantity;
    }
}
```

Points to remember:

- `@Version` is imported from `org.springframework.data.annotation.Version`.
- In Spring Data Neo4j, the version field must have type `Long`.
- SDN manages the version value; do not manually increment, decrement, or reassign the version in services.
- The initial version is `0` and is automatically incremented after each successful update.
- An entity should have only one managed version field.

In the example above, `sku` is an application-assigned business ID. For entities using a business ID, `@Version` also helps SDN distinguish a new entity from an existing entity. Leave the version unset before the first save; SDN initializes the version when persisting. Do not manually assign `0L` to a new entity or copy the version from another object.

## 3. Using a Repository to Update a Versioned Entity

The repository does not need any special method declaration for optimistic locking:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface InventoryItemRepository
        extends Neo4jRepository<InventoryItem, String> {
}
```

The service reads the entity, applies the business change, and saves:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    private final InventoryItemRepository repository;

    public InventoryService(InventoryItemRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public InventoryItem reserve(String sku, long quantity) {
        InventoryItem item = repository.findById(sku)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        item.reserve(quantity);

        return repository.save(item);
    }
}
```

When `save(item)` updates an entity with `@Version`, SDN checks the version carried by the entity. If the version still matches, the update is written and the version increments. If the version has changed due to another transaction, the operation fails with `OptimisticLockingFailureException`.

The transaction in the service keeps the read, validation, and write within the same business unit of work. However, optimistic locking is still necessary: a transaction does not mean that two requests reading the same data automatically know the other request has updated it.

## 4. Version Lifecycle

For a new entity using a business ID, the initial version has no value yet. After the first save, SDN initializes the version in the database to `0`. On each subsequent successful update, the version increases by one.

| Point in Time | Version in Entity/Database |
|---|---|
| New entity before saving | `null` in the new object |
| After the first save | `0` |
| After the first update | `1` |
| After the second update | `2` |
| A stale entity read at version `1` while database is already `2` | Save is rejected |

Do not use the version as a user edit count, event sequence, or timestamp. It is technical metadata for detecting concurrent updates. If you need a change history, store audit events or dedicated auditing fields.

## 5. What Happens When Two Requests Update Concurrently?

Suppose the initial quantity is 10 and the version is 3. Two requests read the entity concurrently:

| Step | Request A | Request B | Database |
|---|---|---|---|
| 1 | Read `available=10`, `version=3` | | `10`, version `3` |
| 2 | | Read `available=10`, `version=3` | `10`, version `3` |
| 3 | Reserve 4, save succeeds | | `6`, version `4` |
| 4 | | Reserve 7 on stale object | `6`, version `4` |
| 5 | | Save with version `3`, rejected | `6`, version `4` |

Request B is not allowed to write quantity `3` based on the stale read. After receiving the conflict, the application must reload the product. At this point only 6 units remain, so the request to reserve 7 will be rejected due to insufficient stock.

Optimistic locking therefore protects both data consistency and the opportunity to re-validate business rules against the latest state.

## 6. Handling OptimisticLockingFailureException

`OptimisticLockingFailureException` belongs to Spring's DAO exception hierarchy. It represents an update conflict, not a Cypher syntax error or a database connection error.

Typically, the service should let the exception escape the current transaction so the transaction rolls back. The API layer can translate the conflict into an appropriate response, usually HTTP `409 Conflict`, to inform the client that the data was changed by someone else.

Example handling at the web layer:

```java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OptimisticLockingFailureException.class)
    public ResponseEntity<String> handleOptimisticLockingFailure(
            OptimisticLockingFailureException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body("Data was updated by another operation. Please reload and try again.");
    }
}
```

Do not return stack traces or internal database details to the client.

Do not catch the exception inside the service and continue reusing the same old entity. That object already carries a stale version. If you want automatic retries, you need to:

1. End the failed transaction.
2. Open a new transaction.
3. Re-read the entity to obtain the current version.
4. Reapply the business command on the fresh data.
5. Re-check conditions such as quantity, status, or limits.
6. Only retry a bounded number of times and when the operation can be executed safely.

Retrying does not mean resending the exact same old object. You must re-read and recompute the change; if business rules are no longer satisfied, return a conflict to the caller.

## 7. Why Should You Not Manually Modify Version?

The version field is owned and managed by Spring Data Neo4j. If the service manually increments the version before calling `save`, the submitted value may no longer match the version read from the database. Do not accept a version from a request and assign it directly onto the entity. If a client sends a version to guard an update operation, use it as a business precondition in the API/service layer, compare it against the current version, or design a dedicated update DTO. SDN must remain the component that manages the version field on the entity.

Similarly, do not reuse the same version field for other purposes such as a business sequence number, document revision, or timestamp. Those concepts need separate properties.

## 8. Business IDs and the Role of @Version

When using an application-assigned ID, such as `sku`, `customerId`, or `orderNumber`, the ID already has a value as soon as the object is created. Looking at the ID alone, SDN cannot tell whether the object is new or has already been saved before.

`@Version` provides the information needed to distinguish this state. Therefore, for entities using a business ID, a version field is required according to Spring Data Neo4j guidelines. Declare a nullable `Long` and let SDN manage its value.

If using an auto-generated ID with `@GeneratedValue`, SDN can recognize a new entity by its unassigned ID. Even so, you can still add `@Version` to protect concurrent updates.

## 9. Protection Scope of @Version

Optimistic locking is tied to the entity having the `@Version` field and write operations performed through Spring Data Neo4j's mapping mechanism. Do not assume that placing a version on one node automatically protects changes on every node or relationship across the entire graph.

When designing aggregates:

- Identify which entity is the primary update point and carries the version.
- Ensure all business write flows go through the SDN mechanism that checks the version.
- If multiple aggregates can be updated independently, define a separate version/concurrency policy for each aggregate.
- Explicitly test the behavior when saving entities with relationship properties, especially when multiple requests modify the same relationship.

`@Version` also does not automatically apply to arbitrary custom Cypher queries. A `@Query`, `Neo4jClient`, or direct Neo4j Driver operation can update properties without checking the version unless the query explicitly includes a version condition.

If optimistic locking is needed in direct Cypher, you must implement compare-and-set yourself in the same statement. For example:

```cypher
MATCH (item:InventoryItem {sku: $sku})
WHERE item.version = $expectedVersion
  AND item.available >= $quantity
SET item.available = item.available - $quantity,
    item.version = item.version + 1
RETURN item.sku AS sku,
       item.available AS available,
       item.version AS version
```

If the query returns no rows, it may be because the product does not exist, the version no longer matches, or the quantity is insufficient. The application needs to distinguish these cases with appropriate queries/checks. When using direct Cypher, the application itself is responsible for incrementing the version and handling conflicts; SDN does not automatically inject the `@Version` mechanism into that statement.

## 10. How Does Optimistic Locking Differ from Pessimistic Locking?

| Criterion | Optimistic Locking | Pessimistic Locking |
|---|---|---|
| Approach | Allows multiple transactions to read; checks version on write | Attempts to lock the resource before modifying |
| Conflict | Detected at update time and rejects writers with stale versions | Other writers may have to wait or fail to acquire the lock |
| Cost | Low when conflicts are rare | Can incur lock-holding and waiting overhead |
| Best suited for | Read-heavy data, infrequent concurrent updates | Scenarios requiring strict access coordination with an appropriate locking strategy |
| Mechanism in this lesson | `@Version` on the entity | Database- and application-specific locking/coordination mechanisms |

`@Version` does not lock the node for the entire time the user has the screen open. It only detects that the state changed before the update was written. Therefore, it suits many applications with high read volume and low to moderate write contention.

## 11. Testing Optimistic Locking

Integration tests should simulate two entity instances read from the same version. Basic scenario:

1. Create and save an `InventoryItem`; verify the initial version is `0`.
2. Read the same product into two independent objects, `firstCopy` and `secondCopy`.
3. Modify `firstCopy`, save successfully, and verify the version increments to `1`.
4. Modify `secondCopy` without re-reading from the database.
5. Call `save(secondCopy)` and verify `OptimisticLockingFailureException` is thrown.
6. Re-read the product in a new transaction and verify the value from the first update remains intact.
7. Perform a new update based on the freshly read entity and verify saving succeeds.

To test a real race condition between two transactions, run two independent threads and coordinate so that both read the same version before either writes. Do not share a single transaction or a single Java object across both threads, as that does not simulate two independent writers.

Tests should verify both the exception and the final state in the database. Checking only the version on the in-memory object is not enough to prove changes were properly committed or rolled back.

## 12. Common Mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Business-ID entity is always treated as new | Missing `@Version` field for SDN to recognize persisted state | Add a `Long` `@Version` field for entities using business IDs. |
| Saving a stale entity causes a conflict | Another transaction already incremented the version | Re-read the entity and recompute business logic on the new state. |
| Version increments incorrectly or save fails | Service manually sets or increments the version field | Let SDN manage the version; do not modify it in domain/service code. |
| Using a primitive type for version | Primitives cannot represent the unversioned state | Use `Long` as required by SDN. |
| Custom Cypher overwrites data without conflict | Direct Cypher queries do not automatically apply `@Version` | Add a version condition and increment the version in the same statement, or use the SDN-managed save flow. |
| Continuous retries still fail | Retrying with the stale entity or unlimited retry attempts | Each attempt must re-read, re-check business rules, and bound retries. |
| Assuming root node version protects all related nodes | Version scope is assumed broader than the managed entity | Define aggregate boundaries and concurrency policies for each piece of data. |

## 13. Workflow for Applying @Version

1. Identify which entities may be updated concurrently by multiple requests.
2. Add a `Long` `@Version` field and import the annotation from Spring Data Commons.
3. For business IDs, keep the version null on new entities so SDN recognizes the unpersisted state.
4. Do not manually modify the version in services, controllers, or request DTOs.
5. Perform reading, business validation, and saving within a service transaction.
6. Catch or translate `OptimisticLockingFailureException` at the appropriate boundary; typically return HTTP `409 Conflict`.
7. If retrying, open a new transaction, read the fresh entity, and reapply the command instead of saving the old object.
8. Audit write paths using custom Cypher/Driver because they are not automatically protected by the annotation.
9. Write integration tests with two entity instances at the same version and verify the second writer is rejected.

## 14. Key Takeaways

`@Version` enables Spring Data Neo4j to detect concurrent updates when saving an entity. The version field has type `Long`, is initialized at `0`, and increments automatically after each successful update. If two transactions both read version `x`, the first writer can save and increment the version to `x + 1`; the other writer using the stale version will receive `OptimisticLockingFailureException`.

Do not modify the version manually. When a conflict occurs, roll back the current transaction, re-read the entity in a new transaction, and re-evaluate business logic before proceeding. With business IDs, `@Version` also helps SDN tell whether an entity is new or existing. Direct Cypher statements must manually check and increment the version if the same behavior is desired. Properly define the scope of protected entities and test with two independent entity copies to avoid overwriting data when multiple requests update concurrently.

## References

- [Spring Data Neo4j – Metadata-based Mapping: Optimistic locking with @Version](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html#mapping-ids)
- [Spring Data Neo4j – Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/mapping-ids.html)
- [Spring Data Commons – Optimistic Locking](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html)
