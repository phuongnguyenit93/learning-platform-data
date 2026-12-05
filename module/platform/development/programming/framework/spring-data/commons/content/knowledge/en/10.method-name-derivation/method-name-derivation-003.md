# count, exists, delete, and remove

Not every repository method needs to return entities. When business logic only needs to know how many records exist, whether a record exists, or needs to delete data based on conditions, Spring Data provides corresponding subjects in derived method names: `count`, `exists`, `delete`, and `remove`.

In the **Method Name Derivation** chapter of **SPRING_DATA_COMMONS**, this lesson explains how to read those subjects, design appropriate signatures, and distinguish the general meaning from how individual data stores execute them. In particular, the name `deleteBy...` is not a guarantee that the framework will issue a single bulk delete statement.

## 1. The Subject Decides the Operation Kind, the Predicate Decides the Condition

The typical structure of a derived method name is:

```text
<subject>By<predicate>

count  By TenantIdAndStatus
exists By TenantIdAndExternalCode
delete By TenantIdAndStatusAndCreatedAtBefore
remove By TenantIdAndStatusAndCreatedAtBefore
```

`By` separates the operation description from the condition part. Elements after `By` are resolved according to domain properties, keywords, and condition-combining rules supported by the storage module.

| Subject | Question or Action | Typical Synchronous Return Type |
| --- | --- | --- |
| `count…By` | How many results match the condition? | `long` |
| `exists…By` | Does at least one result match the condition? | `boolean` |
| `delete…By` | Delete results matching the condition | `void` or deleted count, if supported by the module |
| `remove…By` | Same delete operation group as `delete…By` | Depends on module capabilities; no distinct contract just from switching subject |

Spring Data Commons provides the shared parsing foundation and metadata. The data store integration module determines which operators are executed, which signatures are valid, how queries are optimized, and what transactions mean.

The naming rules here apply when the method is **actually resolved as a derived query**. Methods that already have an implementation from a base repository, a custom fragment, or a declared query must be evaluated according to the implementation/query source actually selected.

## 2. Example Model and Query Scope

Suppose the `PurchaseOrder` domain has the following Java properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Order identifier |
| `tenantId` | `String` | Organization scope owning the data |
| `externalCode` | `String` | Order code supplied by an external system |
| `status` | `OrderStatus` | Business status |
| `createdAt` | `Instant` | Creation timestamp |
| `customerEmail` | `String` | Customer email |

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

The main synchronous examples below use **Spring Data JPA**, with `PurchaseOrder` as a fully mapped entity. The property table serves as a model for reading signatures; persistence configuration, constructors, accessors, and detailed mapping are omitted. If switching to another module, use mapping metadata appropriate for that module.

`tenantId` is included in the condition so that data scoping is explicit directly on the method. In a real application, the calling layer must supply a valid scope from an established context. A `null` parameter does not universally mean "ignore filter"; the semantics of empty/null parameters depend on the operator and module.

## 3. count: Counting Results Without Requiring Entity Loading

### 3.1. Signature Example

```java
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    long countByTenantIdAndStatus(
            String tenantId,
            OrderStatus status);
}
```

The method name reads as: count orders having the matching `tenantId` **and** the matching `status`.

Call example:

```java
long paidOrders = repository.countByTenantIdAndStatus(
        "tenant-a", OrderStatus.PAID);
```

The result is the count matching the condition at the moment the query observes data under the data store's consistency and transaction mechanisms. If there are no matches, a standard count query returns `0`, not an empty list or a dummy entity.

`long` is the clear choice for a count contract. Do not choose `int` merely because current test data has few rows; real datasets can exceed that type's limit.

### 3.2. count Differs from Loading a List and Taking Its Size

```java
// Only needs a count, yet requests loading entities.
int count = repository.findByTenantIdAndStatus(tenantId, status).size();
```

The snippet above assumes another method returning a list already exists. It can cause the application to read and materialize many entities just to obtain a single number.

A `countBy...` method expresses the true intent on the repository contract and lets the module execute an appropriate count query. Even so, "not loading entities" does not mean "counting is always cheap": cost still depends on filter conditions, indexes, data distribution, and storage technology.

### 3.3. Total count Differs from Conditional count

When extending `CrudRepository`, the base `count()` method counts the entire set of entities belonging to the repository according to the implementation's semantics. It does not automatically know the current tenant or status the caller wants to inspect.

```java
long total = repository.count();
```

The line above is only available if the interface exposes or inherits that base method. An interface that only `extends Repository<PurchaseOrder, Long>` in minimal examples does not automatically include all CRUD methods.

If the requirement is to count `PAID` orders within a tenant, use a contract with the corresponding condition, such as `countByTenantIdAndStatus(...)`, instead of taking the overall total and adjusting it via inference at the caller.

### 3.4. Be Careful with countDistinct

Spring Data JPA example:

```java
long countDistinctByTenantIdAndStatus(
        String tenantId,
        OrderStatus status);
```

Do not read this name as "count distinct statuses." In cases where JPA derives a distinct count by entity identifier, a query of this form can yield the same result as counting matching entities because identifiers are inherently unique.

If the requirement is to count distinct customer emails, you must express the counted target directly. JPQL example in Spring Data JPA:

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    select count(distinct o.customerEmail)
    from PurchaseOrder o
    where o.tenantId = :tenantId
    """)
long countDistinctCustomerEmails(@Param("tenantId") String tenantId);
```

Under JPQL's value-counting semantics, `null` is not counted as a distinct email in this expression. Clearly determine whether the business logic wants to count entities, distinct values, or grouped results; do not merely add `Distinct` to the name and assume the framework guesses the right unit to count.

## 4. exists: Checking Existence Instead of Asking for a Total

### 4.1. Signature Example

```java
boolean existsByTenantIdAndExternalCode(
        String tenantId,
        String externalCode);
```

Usage example:

```java
boolean alreadyKnown = repository.existsByTenantIdAndExternalCode(
        tenantId, externalCode);
```

The result answers a binary question: whether at least one entity matches the condition. It does not give a total count, return a representative entity, or assert that the dataset has only one match.

When you only need an existence check, `existsBy...` makes intent clearer than calling `countBy... > 0` or loading a list and checking if it is empty. The module can choose an execution strategy suited for an existence check.

However, there is no guarantee that every module generates SQL `EXISTS`, that every provider stops after exactly one row, or that `existsBy...` is always faster than a count query across all datasets. Commons defines the operation's meaning, not a single execution plan.

### 4.2. exists Is Not a Duplicate-Prevention Lock

The following code pattern has a time window between checking and writing:

```java
if (!repository.existsByTenantIdAndExternalCode(tenantId, code)) {
    // Create and save an order with the same tenantId / externalCode pair.
}
```

Two requests can both observe `false` and then both attempt to create. `exists` does not enforce a uniqueness constraint and does not automatically create a cross-request lock.

If business rules require the `(tenantId, externalCode)` pair to be unique, you need an appropriate constraint in the data store or an equivalent atomic write mechanism supported by the store. Checking `exists` can support user experience or business branching, while uniqueness must be enforced where concurrency can be handled properly.

Similarly, `exists == true` does not guarantee the entity still exists on a subsequent read: a concurrent operation might delete or modify the data between two accesses.

## 5. delete and remove: Two Subjects in the Same Delete Group

### 5.1. Derived Delete Example in Spring Data JPA

```java
import java.time.Instant;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    long deleteByTenantIdAndStatusAndCreatedAtBefore(
            String tenantId,
            OrderStatus status,
            Instant cutoff);
}
```

The method name expresses deleting orders satisfying all three conditions:

```text
tenantId = passed tenantId
AND status = passed status
AND createdAt < cutoff
```

`Before` is a strict less-than condition in this time example; a record exactly at `cutoff` is not part of the set to delete. If the business rule wants to include the boundary timestamp, choose a supported operator with corresponding semantics.

A name using the `remove` subject with the same intent:

```java
long removeByTenantIdAndStatusAndCreatedAtBefore(
        String tenantId,
        OrderStatus status,
        Instant cutoff);
```

The two signatures are two illustrative options. Usually you only need to expose one consistent name in the repository to avoid two redundant synonymous APIs.

### 5.2. Do Not Infer Business Differences from delete vs. remove

In name derivation, `delete` and `remove` belong to the same delete operation group. There is no general rule stating that:

- `delete` is hard delete while `remove` is soft delete.
- `delete` runs a bulk SQL statement while `remove` deletes entity by entity.
- `remove` triggers auditing automatically while `delete` skips auditing.
- One name preserves relationships while the other cascade-deletes.

Soft delete, callbacks, cascades, transactions, and execution mechanics depend on mapping, implementation, and module. If the application wants to transition `status` or set a flag instead of deleting, implement an explicit update operation or the chosen soft-delete mechanism; changing the subject to `remove` does not produce that behavior.

### 5.3. No Matching Records Is a Normal Outcome

A derived delete returning a count typically returns `0` when no matching entities exist. That is not a sign that "no query was found."

Distinguish clearly:

- **Method cannot be resolved:** wrong property name, missing query source, or unsupported signature.
- **Valid query, but no matching data:** the operation can complete normally with a count of `0`.
- **Error during deletion:** callbacks, data constraints, transactions, or connection issues can cause the operation to fail.

## 6. Return Types of Delete Operations Must Follow the Module

Forms commonly needing distinction:

| Shape | Intent | Scope to Verify |
| --- | --- | --- |
| `void deleteBy...(...)` | No need to receive a count or entities | Check whether the module supports this signature |
| `long deleteBy...(...)` | Need the count of processed entities under the delete contract | Fits the JPA derived delete example in this lesson; do not assume across all modules |
| `List<PurchaseOrder> removeBy...(...)` | Receive entities involved in the delete operation | A capability of derived delete in Spring Data JPA, not a universal Commons contract |
| Reactive type, such as `Mono<Void>` | Represents asynchronous completion | Depends on the reactive module, supported return types, and subscription |

Spring Data JPA-specific example:

```java
import java.util.List;

List<PurchaseOrder> removeByTenantIdAndStatus(
        String tenantId,
        OrderStatus status);
```

The list contains objects associated with the delete operation in that implementation, not a universal "deleted records" type shared across all data stores. You should not continue treating them as normally persisted entities for subsequent business updates.

Choose a list only when the caller needs that data and the result set size is reasonable. Receiving additional entities can increase memory load and make the API contract heavier than needed.

Some data stores have dedicated delete-and-return APIs or only support a count result. They do not become equivalent merely because the methods all start with `removeBy`.

## 7. Derived Delete in JPA Differs from Bulk Delete

This is an important distinction because it affects callbacks, memory, and persistence context state.

### 7.1. JPA Derived Delete May Select Entities and Delete Them One by One

In Spring Data JPA, a typical derived delete queries matching entities and then deletes each entity through the JPA mechanism. This allows lifecycle callbacks such as `@PreRemove` to be invoked per entity lifecycle.

Consequences to understand:

- Do not treat `long deleteBy...` as a single `DELETE WHERE ...` statement merely because the return value is a count.
- Matching entities may be loaded into memory and held in the persistence context for the duration of the transaction.
- Cascade remove and associations are handled according to mapping and provider mechanisms.
- A large deletion set can do far more work than looking at the method signature suggests.

This is the behavior of the JPA module in the described scenario, not a mandatory deletion algorithm for MongoDB, JDBC, R2DBC, or other stores.

### 7.2. JPA Bulk Delete Is Declared Explicitly

Example of a bulk JPQL method, no longer a derived delete:

```java
import java.time.Instant;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Modifying
@Query("""
    delete from PurchaseOrder o
    where o.tenantId = :tenantId
      and o.status = :status
      and o.createdAt < :cutoff
    """)
int deleteExpiredInBulk(
        @Param("tenantId") String tenantId,
        @Param("status") OrderStatus status,
        @Param("cutoff") Instant cutoff);
```

`@Modifying` belongs to Spring Data JPA and indicates that a declared query like the one above is a data-modifying operation. Derived delete does not need `@Modifying` just for the parser to understand the `delete` subject.

For JPA bulk update/delete, supported return types follow the modifying query contract; this example uses `int`. Do not copy `long` from derived delete to every `@Modifying` method and assume it is valid.

### 7.3. Behavior Comparison

| Aspect | Derived Delete in the JPA Example | Bulk JPQL Delete |
| --- | --- | --- |
| Query description source | Method name | Declared JPQL string |
| Typical processing | Find entities then delete via entity lifecycle | Send bulk operation to provider/database |
| `@PreRemove` per entity | Can run via entity delete mechanism | Does not go through per-entity remove callbacks in that way |
| JPA lifecycle-style cascade | Follows entity delete mapping | Does not automatically behave the same as calling remove per entity |
| Memory for matching entities | Can be significant when the result set is large | Does not need to load every target entity just to run the bulk statement |
| Entities already in persistence context | Participate in lifecycle management | May become out of sync with data after bulk execution |

Bulk delete does not automatically make managed entities in the persistence context disappear or update their state properly. You must design transaction boundaries, flushing, and clearing/refreshing where appropriate. If using `@Modifying` auto-clear/flush options, you must understand their impact on the entire associated persistence context, not just the entities the caller happens to be looking at.

The database may still have foreign-key cascades or triggers. Those are different mechanisms from JPA cascades and callbacks; do not use the returned count to infer the total number of secondary rows affected by triggers or cascades.

### 7.4. Top or First Is Not a Batch-Delete Limit Guarantee

Do not extrapolate from `findTop100By...` to conclude that `deleteTop100By...` will delete at most 100 entities across every module. Limit support for delete operations and ordering semantics must be verified separately.

If you need to clean up large datasets in batches, design an algorithm and API suited to the data store: determine a bounded set of identifiers, handle concurrency, transactions, and how to resume across batches. That is an implementation design decision, not something automatically provided by a subject in the name.

## 8. Transactions and When Changes Take Effect

**Spring Data JPA** example, where the service layer sets the transaction boundary for a derived delete:

```java
import java.time.Instant;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCleanupService {
    private final PurchaseOrderRepository repository;

    public OrderCleanupService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public long deleteOldCancelledOrders(String tenantId, Instant cutoff) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        Objects.requireNonNull(cutoff, "cutoff is required");

        return repository.deleteByTenantIdAndStatusAndCreatedAtBefore(
                tenantId, OrderStatus.CANCELLED, cutoff);
    }
}
```

The example assumes the call goes through a Spring-managed service bean so transaction advice takes effect. Transaction manager and JPA infrastructure must be properly configured.

Application-declared query methods should not be assumed to already carry the right transaction just because base CRUD methods have their own transaction configuration in their implementation. For JPA delete operations, ensure a write transaction is active; this can be placed on the service as above or on an appropriate repository scope per design.

Do not place a delete operation inside a transaction designed to be read-only and expect every environment to still handle it as a write transaction. `readOnly` hints and exact execution behavior also depend on the transaction manager/provider.

### 8.1. Returned Count Is Not Independent Proof of Commit

A delete method may process a set of entities and return a count while the enclosing transaction is still running. If subsequent work triggers a rollback or commit fails, the final state in the data store differs from "permanently deleted that many rows."

Therefore, read the count according to the operation's contract within the current transaction. Do not treat it as sole proof to emit an external notification requiring committed data while ignoring the application's transaction boundary.

### 8.2. Do Not Count Beforehand to Predict the Exact Delete Count

```java
long before = repository.countByTenantIdAndStatus(tenantId, status);
// A concurrent operation may change data here.
long removed = repository.deleteByTenantIdAndStatusAndCreatedAtBefore(
        tenantId, status, cutoff);
```

Even in this example, the two predicates already differ because the count does not filter `createdAt`. Yet even if the predicates were identical, concurrent changes and transaction isolation levels can cause the two numbers to differ.

If you need the count of the delete operation itself, use the operation's result per the module contract rather than treating an earlier count as a guaranteed outcome.

## 9. Distinguishing Derived Subjects from Base CRUD Methods

When extending `CrudRepository`, methods such as `count()`, `existsById(ID)`, `deleteById(ID)`, and `deleteAll()` already have base semantics. Do not re-parse them as arbitrary application-defined names.

| Method | How to Read |
| --- | --- |
| `count()` | Base count operation, no business predicate in the name |
| `existsById(id)` | Check by entity identifier |
| `deleteById(id)` | Delete by entity identifier |
| `deleteAll()` | Delete all entities according to the base repository contract |
| `countByTenantIdAndStatus(...)` | Derived method with a specific predicate |
| `deleteByTenantIdAndStatus(...)` | Derived method with a specific scope |

The names `existsById` and `deleteById` are special base names. If the real identifier property is named `pk` while the domain also has a regular property named `id`, the base methods still target the real identifier, and do not switch to the regular property merely because it is named `id`.

To query a property whose name could be confused with a base method name, design an unambiguous method name and check the module's resolution mechanism. You also need to verify whether that method overrides a base method or has an implementation supplied by a fragment.

A name starting with `delete` also does not override the contents of a declared query. For instance, with Spring Data JPA, if you want a `@Query` to be a bulk delete, the JPQL string itself must be a delete statement with appropriate modifying configuration; a Java name alone does not turn a `select` string into a delete operation.

## 10. Reactive Forms Require Their Own Contract

With a reactive module that supports the corresponding derivations, signature shapes might look like:

```java
Mono<Long> countByTenantIdAndStatus(
        String tenantId, OrderStatus status);

Mono<Boolean> existsByTenantIdAndExternalCode(
        String tenantId, String externalCode);

Mono<Void> deleteByTenantIdAndStatus(
        String tenantId, OrderStatus status);
```

These illustrate how asynchronous results are represented; cross-check with your actual module to choose supported delete return types, especially if you want to receive the deleted count or entities. These signatures cannot be placed into a synchronous JPA repository and assumed to have reactive support.

`Mono<Void>` represents completion or error without emitting a count value. It cannot be read like `Mono<Long>` containing the deleted count.

Moreover, with common cold publishers, merely creating the publisher does not mean the operation has executed:

```java
Mono<Void> deletion = repository.deleteByTenantIdAndStatus(
        tenantId, OrderStatus.CANCELLED);
```

The application layer must integrate the publisher into a processing pipeline subscribed to and consumed by the framework. Do not add a detached `subscribe()` call just to "make sure it deletes," as that can detach errors, lifecycle, and transactions from the business flow that needs management.

A bad name may be caught at repository startup, whereas data access errors may arrive only upon subscription. Returning a publisher type does not remove the need to check query metadata and behavior.

## 11. Choosing the Subject Based on the Caller's Real Need

| Need | Starting Choice | What to Avoid |
| --- | --- | --- |
| Display order count by status | `countBy...` | Loading all entities just to take the size |
| Know if an external code already appeared | `existsBy...` | Treating an existence check as a uniqueness constraint |
| Delete matching data, no result needed | Derived delete with `void` return supported by module | Assuming every module automatically uses the same transaction |
| Delete and need count | Delete count signature supported by module | Using a prior count as a substitute for the delete result |
| JPA delete needing per-entity callbacks | Consider derived delete or suitable entity remove mechanism | Replacing with bulk delete without evaluating lifecycle changes |
| Large JPA bulk delete via single statement | Dedicated modifying query | Assuming `deleteBy...` is already bulk |
| Transition order to inactive status | Appropriate business update operation | Changing `delete` to `remove` expecting soft delete |

If the caller needs a page of data together with the total count, the `Page<T>` contract may already supply total information via the module's mechanism. Do not call an additional `countBy...` with different conditions and display that total as page metadata.

If you only need a projection, do not choose a count or existence check and expect to receive extra data fields. Subject, return type, and projection mapping are decisions that must align.

## 12. Common Mistakes and What to Check

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Cannot create count/delete query | Wrong property name or unsupported operator | Compare against Java model and module capabilities |
| Counts wrong scope | Missing tenant, status, or time condition | Cross-check predicate against business requirements |
| `exists` returns `true` but subsequent read finds nothing | Data changed between the two operations | Review consistency needs instead of treating it as a parser bug |
| Duplicate data still occurs despite `exists` check | Race condition between check and write | Check unique constraints or atomic write operations |
| JPA derived delete uses lots of memory | Large matching entity set, loading and managing entities | Evaluate volume, transactions, and suitable deletion strategy |
| Callbacks do not run after bulk delete | Bulk bypasses per-entity remove lifecycle | Re-check callback requirements against execution strategy |
| Delete signature returning `long` is invalid | Using a query type/module with a different return contract | Distinguish derived delete, modifying query, and specific module |
| Delete succeeds yet in-memory entities remain stale | Bulk modifies directly while context holds old state | Check flush/clear/refresh boundaries and transactions |
| Delete publisher created yet data unchanged | No subscription or pipeline not executed | Check reactive lifecycle and signal consumption |

When an error occurs, identify whether the method is executed by a base repository, derived query, declared annotation, or fragment. Looking only at the subject is never enough to know the actual query source and execution algorithm.

## 13. Practice Exercises

### Exercise 1: Choose Signatures Matching Requirements

Write signatures for three requirements on the given domain:

1. Count `PAID` orders of a tenant.
2. Check whether an external code already exists in that tenant.
3. Delete `CANCELLED` orders before a timestamp, receiving the count under the JPA derived delete contract.

Hint:

```java
long countByTenantIdAndStatus(String tenantId, OrderStatus status);

boolean existsByTenantIdAndExternalCode(String tenantId, String externalCode);

long deleteByTenantIdAndStatusAndCreatedAtBefore(
        String tenantId, OrderStatus status, Instant cutoff);
```

The first two methods do not hard-code the status in the name; the caller passes the appropriate enum. The third method must be used within an appropriate write transaction boundary when implemented with JPA.

### Exercise 2: Determine Results and Time Boundaries

In `tenant-a`, there are two `CANCELLED` orders before `cutoff` and one order exactly at `cutoff`. In `tenant-b`, there is one more `CANCELLED` order before that timestamp.

When deleting by `tenant-a`, status `CANCELLED`, and `CreatedAtBefore`:

- The target set is the two orders of `tenant-a` strictly before the timestamp.
- The order exactly at the timestamp is kept because the condition is `<`.
- The order of `tenant-b` is outside the scope.
- With the JPA derived delete example returning a count, the expected result is `2` if the operation and transaction complete as expected.

In integration tests, verify data state and transaction boundaries, not just asserting the returned count.

### Exercise 3: Choose Derived Delete or JPA Bulk Delete

A job needs to delete a large volume of old orders. The mapping has a `@PreRemove` callback that performs a mandatory business step.

**Analysis:** you cannot replace derived delete with bulk JPQL solely to reduce statement count and assume the callback still runs. You need to decide whether to keep entity-based processing, reorganize into batches, or redesign the business step to be compatible with bulk deletion. You must also evaluate cascades and the persistence context.

### Exercise 4: Spot the Flaw in Reasoning About exists

Two requests concurrently run `existsByTenantIdAndExternalCode(...)`, both receive `false`, and then both write data.

**Analysis:** both checks may themselves have been accurate at the moment they ran. The flaw lies in treating the check result as an exclusivity guarantee for the subsequent write. You need a uniqueness constraint or equivalent atomic mechanism at the data store and handle concurrent write conflicts according to business rules.

## 14. Key Takeaways

- `count` expresses counting, `exists` expresses existence checking, and `delete` and `remove` belong to the same delete operation group in name derivation.
- What follows `By` still relies on domain properties and module operator capabilities; the subject does not replace filter conditions.
- `exists` does not enforce uniqueness, a prior count does not guarantee the count of a subsequent delete, and a deleted count is not independent proof of commit.
- JPA derived delete and bulk delete differ in entity lifecycle, callbacks, memory, and persistence context.
- Return types, transactions, reactive execution, and the ability to return deleted entities must be confirmed per module; Commons does not impose a single algorithm across all data stores.
