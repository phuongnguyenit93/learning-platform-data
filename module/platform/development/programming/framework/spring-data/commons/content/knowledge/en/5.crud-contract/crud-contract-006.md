# delete, deleteById, deleteAllById, and deleteAll

The deletion methods on `CrudRepository<T, ID>` differ first and foremost in **how the target objects to delete are specified**: by a single entity, a single ID, multiple IDs, multiple entities, or the entire repository scope.

A method name does not tell you how many statements are executed, whether data is loaded beforehand, or whether the operation skips version checking. To use them properly, you must read both the Spring Data Commons contract and how the storage module implements that contract.

This lesson belongs to the **CRUD Contract** chapter of the **SPRING_DATA_COMMONS** module. We examine the synchronous repository API, focusing on deletion targets, valid inputs, missing-target cases, and limitations you need to understand before using them in business logic.

## 1. Map of Deletion Methods

This method group has the signatures:

```java
void delete(T entity);

void deleteById(ID id);

void deleteAllById(Iterable<? extends ID> ids);

void deleteAll(Iterable<? extends T> entities);

void deleteAll();
```

This is the part of the contract to distinguish clearly. `deleteAll` has **two overloads**, not one method with an optional parameter.

| Method | Input identifying the target | Requested scope |
| --- | --- | --- |
| `delete(entity)` | One domain object | The provided object |
| `deleteById(id)` | One identifier | The object matching the ID |
| `deleteAllById(ids)` | Collection of identifiers | Objects matching the provided IDs |
| `deleteAll(entities)` | Collection of domain objects | The provided objects |
| `deleteAll()` | No arguments | All objects within the repository's operational scope |

All of them return `void`. Therefore, callers do not directly receive the count of deleted objects from these signatures.

`ListCrudRepository` inherits this deletion method group without changing them to return `List` or a record count. The return-type difference between `CrudRepository` and `ListCrudRepository` lies in certain collection save/read methods, not in the delete methods.

## 2. Placing the Commons Contract in a Concrete Execution Environment

Repository example:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {
}
```

In this contract, `Product` is the domain type and `Long` is the identifier type. To actually delete data, the application still needs a storage module and suitable configuration.

The JPA example in this lesson assumes:

- The application already has Spring Data JPA and a JPA provider.
- `Product` is validly mapped.
- The repository is discovered and registered by JPA infrastructure.
- A data connection and matching transaction configuration exist.

Other modules may execute the same contract differently. In particular, do not infer SQL statement counts, cascades, or a persistence context across all kinds of data stores.

You can picture three layers of responsibility:

```mermaid
flowchart TD
    A["Use case: is deletion allowed, and what should be deleted?"]
    B["Commons contract: entity, ID, multiple targets, or all"]
    C["Storage module: mapping, execution, lifecycle, versioning"]
    D["Data store: constraints and write results"]

    A --> B
    B --> C
    C --> D
```

Deletion APIs address data-access needs. They do not decide which products are still sellable, who has permission to delete, or which data must be retained for auditing or reconciliation.

## 3. delete(entity): Providing an Object to Delete

Example:

```java
Product product = productRepository.findById(productId)
    .orElseThrow(() ->
        new IllegalArgumentException("Product not found")
    );

productRepository.delete(product);
```

This snippet sits inside a method that has the repository injected and a valid `productId`. The caller already loaded the entity, so it can inspect state before deleting.

### 3.1. When Is an Entity Input Useful?

The object can carry:

- Mapped identifier information.
- State needed for business validation.
- Version metadata when optimistic locking is used.
- Information supporting lifecycle mechanisms or domain events where applicable.

That does not mean the implementation always uses every field of the object as deletion criteria. How the entity is identified and how version checks work depend on the specific contract and module.

Nor should you construct an object with only an ID and assume it is equivalent to a loaded entity carrying the current version. New, detached, or metadata-missing states may be handled differently.

### 3.2. Nonexistent Entity and Version Mismatch

Do not infer that `delete(entity)` always succeeds if the object is no longer in the data store.

The contract allows optimistic locking errors in situations such as a version mismatch or an entity assumed to exist that is no longer found when the operation executes. Verification details must be read for your module and mapping.

For an entity with a version property, an earlier loaded copy can become stale after another process updates the data.

### 3.3. Holding an Entity Does Not Mean Concurrency Is Controlled

Reading an entity before deleting allows business checks, yet does not automatically lock the data until deletion.

If a concurrent change could invalidate the check result, the application needs an appropriate strategy: version checks, supported locking, or conditional operations. Transaction boundaries and isolation levels must also be evaluated for the data store.

## 4. deleteById(id): Providing an Identifier

Example:

```java
productRepository.deleteById(productId);
```

The caller provides only the ID. The contract does not require the caller to load `Product` beforehand.

### 4.1. A Nonexistent ID Is Not Like a Null ID

In the modern API contract, `deleteById` describes the case where the object is not found in the data store as **ignored**.

This must be distinguished from:

```java
productRepository.deleteById(null);
```

A null ID is an invalid input, not a way to represent a valid ID that does not exist.

When working with a system on an older version or a custom implementation, check the contract of that version. Do not mechanically apply habits from another version.

### 4.2. Ignoring Missing Targets Does Not Mean Ignoring All Errors

The operation can still fail due to:

- Foreign-key or other data constraints.
- Version conflicts depending on the execution path.
- Connection failures.
- Transaction failures.
- Mapping or configuration errors.

Do not catch every exception and treat the outcome as "deleted or already absent." That erases the distinction between a satisfied request and an operation that failed to execute.

### 4.3. Do Not Assume One ID Equals One DELETE Statement

An implementation may load the entity before deleting to handle lifecycle callbacks, mapping, or other requirements.

Therefore, `deleteById` does not promise:

- Only a single round-trip to the data store.
- No read query.
- Skipping version checks.
- Skipping cascades or constraints.

The ID is how the caller identifies the target. It is not a mandatory instruction on the execution plan.

## 5. deleteAllById(ids): Deleting by a Set of Identifiers

Example:

```java
import java.util.List;

// firstId and secondId come from actually persisted data.
productRepository.deleteAllById(
    List.of(firstId, secondId)
);
```

The input is `Iterable<? extends ID>`. You can pass any suitable collection; the contract does not force the input to be a `List`.

In the modern API contract, objects not found for the supplied IDs are ignored. The input is not a guarantee that all IDs currently exist.

### 5.1. No Count Result

The call does not return:

- A list of deleted IDs.
- A list of missing IDs.
- The number of affected records.

If business logic requires "every target must be found and allowed to be deleted," calling `deleteAllById` alone is not enough to express that requirement.

The application must design appropriate verification and execution steps. Pre-checks must also account for concurrent modifications; do not treat an earlier read as an absolute guarantee for the later delete.

### 5.2. No Guarantee of Ordering or a Single Statement

Do not rely on the input ID order to infer actual deletion order. If targets have special relationships or constraints, design according to mapping and data-store capabilities.

Having multiple IDs in the input does not mean the implementation must use an `IN` query. It may execute multiple operations, load data, or process in its own way.

Similarly, do not infer duplicate-ID handling regarding query counts or event emission counts merely from the `Iterable` type. If clear semantics are needed for the target set, the application should intentionally normalize the input.

## 6. deleteAll(entities): Deleting by Provided Objects

Example:

```java
import java.util.List;

productRepository.deleteAll(
    List.of(firstProduct, secondProduct)
);
```

Here, `firstProduct` and `secondProduct` are appropriate domain objects. This method does not take the same kind of input as `deleteAllById`.

| Call | Data provided by caller |
| --- | --- |
| `deleteAllById(ids)` | Identifiers |
| `deleteAll(entities)` | Domain objects |

If entities were already loaded for business validation, passing them can preserve state or version information needed by the corresponding execution path. Do not convert them into IDs and assume all semantics remain identical.

For versioned objects, optimistic locking errors can occur if at least one target no longer matches the assumed state.

### Deleting Multiple Entities Does Not Default to Bypassing Lifecycle

The name `deleteAll` in this overload does not assert that it is a bulk delete bypassing individual entities.

An implementation may process each object individually to satisfy lifecycle mechanisms or module requirements. If you need a dedicated bulk mechanism, read the contract of that bulk API rather than inferring from the word "All."

## 7. deleteAll(): Deleting the Entire Repository Scope

Example:

```java
productRepository.deleteAll();
```

There is no parameter selecting targets. For a typical product repository, the operation requests deleting all products within the scope managed by the implementation.

It does not mean:

- Deleting only the current page.
- Deleting only the products read in the previous call.
- Deleting only the products displayed on the UI.
- Deleting every table in the database.
- Automatically filtering by the current user or tenant.

Tenant scoping, filters, and mapping, if any, must be determined from the concrete implementation and configuration. The generics `Product, Long` do not automatically create caller-based protection conditions.

### 7.1. Both `deleteAll` Overloads Must Be Read Clearly

```java
productRepository.deleteAll(selectedProducts);
```

differs from:

```java
productRepository.deleteAll();
```

The first call takes a target collection. The second takes no target collection.

Do not design a wrapper that treats a null input as a signal to switch to `deleteAll()`. Null is invalid data or a case to handle under the application contract, not a default for "delete everything."

### 7.2. Do Not Assume This Is the Fastest Delete Command

An implementation may load entities and delete them to preserve required behaviors. With large datasets, this can generate many operations and consume significant memory.

Do not treat `deleteAll()` as a synonym for `TRUNCATE`, a single SQL statement, or a lifecycle-free operation.

## 8. Valid Inputs and the Meaning of `void`

### 8.1. Checking Inputs by Method Kind

| Input | How to interpret |
| --- | --- |
| Null entity for `delete` | Invalid |
| Null ID for `deleteById` | Invalid |
| Null Iterable | Invalid |
| Iterable containing a null element | Not a valid target set under the contract |
| Valid ID that does not exist | Consider the missing-target behavior of the method and version |
| Empty target set | No targets specified; application may short-circuit per its contract |

For inputs coming from external APIs, validate types, sizes, and permitted data scopes before calling the repository. That is part of translating an application request into an explicit target set.

### 8.2. `void` Does Not Confirm Deleted Count

The base methods do not return affected counts. Thus, you cannot conclude "exactly three records were deleted" solely from calling `deleteAllById` with three IDs.

Calling `count()` before and after also does not produce an exact measurement in a system with concurrent updates.

If business logic needs the exact count or list of affected targets, design an appropriate contract and choose an execution mechanism supported by the module. A custom delete query returning a count is a different contract that must be evaluated alongside its lifecycle, versioning, and transaction limits.

### 8.3. Returning from the Call Does Not Mean the Transaction Committed

Inside a larger transaction, the actual delete or constraint checks may run at flush/commit time. Therefore, passing a line of code does not mean the entire use case committed successfully.

How and when errors are reported depend on technology. Do not emit external success notifications based solely on an assumption about when every implementation deletes.

## 9. Business Example: Deleting Only Archived Products

Suppose an application rule states that a product must be marked archived before deletion. JPA model example:

```java
package example.deletion.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    private String name;

    private boolean archived;

    protected Product() {
    }

    public Product(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank"
            );
        }

        this.name = name.trim();
    }

    public void archive() {
        this.archived = true;
    }

    public void requireDeletionAllowed() {
        if (!archived) {
            throw new IllegalStateException(
                "Only archived products may be deleted"
            );
        }
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

`@Version` here is a Jakarta Persistence annotation. It enables version control in a JPA environment; not every data store uses this same annotation and mechanism.

Repository:

```java
package example.deletion.data;

import example.deletion.domain.Product;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {
}
```

Use case:

```java
package example.deletion.application;

import example.deletion.data.ProductRepository;
import example.deletion.domain.Product;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductDeletionService {

    private final ProductRepository products;

    public ProductDeletionService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void deleteArchivedProduct(Long productId) {
        Product product = products.findById(productId)
            .orElseThrow(() ->
                new IllegalArgumentException(
                    "Product not found"
                )
            );

        product.requireDeletionAllowed();

        products.delete(product);
    }
}
```

The example assumes the request has already passed required authentication and authorization checks; the method above focuses on state rules and persistence. If tenants or owners exist, restrict and verify access scope appropriately.

### Why Choose `delete(entity)` in This Use Case?

The use case needs to read state to determine whether the product may be deleted. It may also need the entity's version information. Calling `deleteById` up front does not express that verification step.

`@Transactional` belongs to Spring and requires transaction infrastructure and appropriate application wiring. In a JPA environment with version control, conflicts can be detected during execution, flush, or commit.

The example does not prove that every conflict is prevented by a single annotation. Cross-aggregate constraints, deletion policies, and external side effects still require design matched to real requirements.

## 10. Transactions, Errors, and Deleting Multiple Targets

Suppose a request wants to delete three products, but one product is referenced by other data.

Questions that must be answered:

1. Must the request succeed as a whole or fail as a whole?
2. Do the data store and transaction manager support that boundary?
3. Are operations executed before the failure rolled back?
4. Does the error occur during the repository call or at commit?
5. Are there side effects outside the transaction that need handling?

In a JPA environment, base repository methods usually carry the implementation's transaction configuration. However, a sequence of "read multiple targets, validate, then delete" needs an explicit use-case boundary if those steps are to participate in the same transaction properly.

Do not infer atomicity of the entire workflow solely from a shared `deleteAllById` or `deleteAll` call across every module.

Constraint errors may be translated by Spring into an appropriate data-access exception, such as `DataIntegrityViolationException`, depending on technology and where they arise. The application must distinguish data errors, conflicts, and infrastructure errors instead of lumping them into "not found."

### Do Not Use `existsById` as a Lock

The following pattern does not guarantee state remains unchanged between the two operations:

```java
if (productRepository.existsById(productId)) {
    productRepository.deleteById(productId);
}
```

Another process can alter the data after the check step. If all you need is the final state where no object exists for that ID, checking existence beforehand can be an unnecessary round-trip.

If a custom error policy or business validation is required, load and handle under the use-case contract, and design matching concurrency control.

## 11. Lifecycle, Domain Events, and Bulk Deletes Are Separate Concerns

### 11.1. Do Not Collapse All Event Types into One

When deleting data, different mechanisms may be involved:

| Mechanism | Where behavior is decided |
| --- | --- |
| Entity lifecycle callbacks | Persistence model and provider |
| Cascades or referential constraints | Mapping and database |
| Aggregate domain events | Domain model and event publication integration |
| Business audit logging | Application design |
| Database triggers | Data store configuration |

One mechanism working does not prove the remaining mechanisms work as well.

With Spring Data's domain event mechanism, carefully distinguish methods taking an aggregate from methods taking only an ID. Do not rely on `deleteById` as a guarantee of publishing events held on an aggregate on the caller's side.

If a business event like "product removed from catalog" is needed, specify clearly where the event is created, published, and recorded. Success of a delete command also does not guarantee exactly-once delivery to an external system.

### 11.2. Bulk APIs Have Their Own Contract

A bulk delete API or custom delete query may be designed to reduce entity loading. In return, it might not go through the same lifecycle path, might not synchronize the persistence context the same way, or might not check versions per entity.

These must be read according to the actual API and module.

Do not replace `deleteAll(entities)` with a bulk query merely because both names mean "delete many" if business logic depends on per-entity behavior.

### 11.3. Soft Delete Does Not Come Automatically from CrudRepository

If the requirement is marking `deleted`, retaining history, or allowing recovery, an explicit soft-delete mechanism must be designed.

The shared contract does not automatically add fields, read filters, or history retention policies. A custom implementation or mapping can alter how deletion works, but that is an added capability of the system, not a default guarantee of the method name.

## 12. Repeated Deletions and Idempotency Meaning

For an ID-based operation with an ignore-when-missing policy, calling it again can preserve the same final state: the object no longer exists.

However, distinguish among:

- Final stored state.
- Error codes or responses chosen by the use case.
- Business logs.
- Events or notifications emitted.
- Side effects outside the data store.

An operation yielding the same final state does not prove all side effects occur only once.

If the system retries, define what is allowed to retry and how duplicate requests are identified. Do not catch every error and retry unconditionally, especially when partial side effects have already occurred.

For a multi-ID group, also decide whether missing targets may be skipped or must fail the entire request. That is a business contract choice, distinct from the repository's base behavior.

## 13. Selection Table by Need

| Practical need | Method or direction to choose |
| --- | --- |
| Only need to delete one target by ID and accept it may already be gone | `deleteById`, with appropriate error handling |
| Need to check entity state before deleting | Load, validate, and `delete(entity)` within a suitable boundary |
| Have a set of IDs and accept skipping nonexistent IDs | `deleteAllById` |
| Already have entities and need the corresponding execution path | `deleteAll(entities)` |
| Intentionally delete the entire repository scope | `deleteAll()` |
| Need to know the actual affected count | Dedicated query/operation contract supported by the module |
| Need to delete very large data with specific performance requirements | Evaluate bulk APIs, batch processing, or dedicated mechanisms with trade-offs |
| Need to retain data for recovery or reconciliation | Design archiving/history or soft delete appropriately |

Do not choose a method solely because you happen to hold an ID variable or an entity variable. Consider business conditions, metadata to preserve, and desired execution semantics.

## 14. Self-Check Scenarios

Suppose there are two products with IDs `idA` and `idB`; `missingId` is a valid ID that does not exist. Each scenario below is independent, uses its own initial state, and assumes no constraint or conflict errors.

### Scenario A: deleteById(missingId)

Under the modern contract, the not-found case is ignored. Do not equate this with passing a null ID.

### Scenario B: deleteAllById with idA and missingId

The requested scope includes two IDs. Object A is requested to be deleted; the nonexistent ID is ignored. The method does not return a count to report "one object was deleted."

### Scenario C: deleteAll with a list containing only entity B

The target scope is B, not the entire repository. Entity state and version may still affect how execution runs.

### Scenario D: calling deleteAll right after reading a page

The page just read does not become a condition on `deleteAll()`. The zero-argument call still requests deleting the repository's entire operational scope.

### Scenario E: delete(entity) with an entity carrying a stale version

This cannot be treated as guaranteed to be ignored or succeed. Version control can cause the operation to fail; handle according to the module's contract and application policy.

## 15. Points to Remember

Distinguish deletion methods by input and scope: one entity, one ID, multiple IDs, multiple entities, or the entire repository. Read the two overloads of `deleteAll` carefully and remember that this group returns `void`, reporting no deleted count.

After choosing the right contract, still account for authorization, business rules, versioning, transactions, lifecycle, and data-store constraints. Spring Data Commons unifies how you call them; the executing module and application design determine real behavior.
