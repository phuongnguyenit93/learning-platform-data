# Meaning of `save` and the Effect of New State or Version Fields

In **SPRING_DATA_COUCHBASE**, `CouchbaseRepository`'s `save(entity)` method is a common entry point for writing documents. However, the actual effect of this call depends on the **entity state** detected by Spring Data, the **document key**, and whether the entity has **versioning managed via `@Version`**. Confusing these factors can cause a "create" operation to accidentally overwrite existing data, or an "update" operation to be rejected due to a CAS conflict.

This lesson belongs to the **Repository** chapter and explains this mechanism from the perspective of the Spring Data Couchbase data access layer, while connecting it to document mapping, `CouchbaseTemplate`, bucket/scope/collection, TTL, SQL++ indexes, transactions, and choosing reactive APIs when needed.

## 1. Learning Objectives

After this lesson, you can:

- Explain why `save` is not a business guarantee to "always insert new" or "always update an existing document".
- Distinguish **new/existing state in Spring Data** from **actual key existence in Couchbase**.
- Identify the roles of `@Id`, `@Version`, the `Long` type, and the `isNew` strategy for write operations.
- Use CAS-based optimistic locking to detect concurrent updates.
- Choose insert-only, conditional replace, upsert, or read–modify–save for each business requirement.
- Handle duplicate key errors, optimistic locking conflicts, and timeout or TTL-expired document scenarios.

## 2. Distinguishing ID, New State, and Version

Couchbase identifies a document by a **unique document key within a collection**. Spring Data maps the entity's `@Id` property to that key.

Example:

```text
Bucket:       appdata
Scope:        sales
Collection:   customers
Document key: customer::tenant-a::C102
```

Illustrative JSON content:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh"
}
```

In Java, there are three distinct concepts:

| Concept | Question it answers | Example |
| --- | --- | --- |
| `@Id` | **Which document** to write/read? | `customer::tenant-a::C102` |
| New entity state (`isNew`) | Should Spring Data **treat the entity as saved for the first time** or as an already-persisted entity? | `version == null` can indicate a new entity |
| `@Version`/CAS | Is the data being written still the **valid version**? | CAS from the most recent read |

**The "new" state is application-side metadata.** It is not equivalent to querying Couchbase to verify that the key does not exist yet. For example, an entity with a pre-assigned ID and `version == null` may be treated as new even if a document with that key already exists; an insert-only operation must then report a conflict.

Conversely, an entity treated as existing does not guarantee that the corresponding document still exists on the server: another request may have deleted it, or TTL may have expired the document.

## 3. Illustrative Entity with `@Id` and `@Version`

The following example uses a customer with a stable ID stored in the `sales.customers` collection. Assume the application has already configured Couchbase, and bucket `appdata`, scope, and collection have already been created.

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String customerCode;

    @Field
    private String displayName;

    @Version
    private Long version;

    public Customer() {
    }

    public Customer(String id, String tenantId,
                    String customerCode, String displayName) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

Repository definition:

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {
}
```

`Customer.id` is `String`, so the repository's ID type parameter is also `String`. `@Version Long version` is metadata used for concurrency control; do not include it in the document key and do not treat it as a business sequence number.

Couchbase provides the **CAS (Compare-And-Swap)** mechanism: whenever a document changes, its CAS token can change. In Spring Data Couchbase, the `@Version` property integrates with CAS to implement optimistic locking. **Do not assume `version` values increment sequentially as 1, 2, 3** like an independent counter; treat it as a version value managed by the storage layer.

## 4. What Does `save` Do?

Common call:

```java
Customer saved = repository.save(customer);
```

This involves two separate aspects:

1. Spring Data uses mapping metadata and entity state to determine how to handle the save.
2. Couchbase executes the write operation for the **key** and, when applicable, the CAS/version condition.

You cannot infer from the name `save` that the operation is always a SQL++ `INSERT`, or that it will reject an existing key. It is a general-purpose entity persistence operation.

At the Couchbase level, basic write strategies have distinct semantics:

| Strategy | Document does not exist | Document already exists |
| --- | --- | --- |
| **Insert-only** | Creates document | Reports duplicate key error; does not overwrite |
| **Upsert** | Creates document | Writes/replaces by key, does not automatically check CAS unless a separate condition is applied |
| **Replace** | Reports not found | Replaces document content |
| **Replace with CAS** | Reports not found | Replaces only if the CAS token still matches |
| **`repository.save(entity)`** | Behavior chosen by Spring Data based on mapping/state | May be affected by `@Version` and the save strategy |

**Design consequence:** if the business requirement is "must never overwrite", choose an explicit atomic insert-only operation; if the requirement is "update the exact copy that was read", use a CAS/optimistic locking condition. Do not turn `save` into a stronger promise than what the current configuration guarantees.

### `save` Returns the Entity After Saving

You should use the returned value:

```java
Customer stored = repository.save(customer);
Long currentVersion = stored.getVersion();
```

The returned value may contain information updated by Spring Data, such as new metadata/version. For subsequent operations, **keep the returned entity** instead of continuing to rely on the old copy lacking the current version. Do not manually assign `@Version` from the client to simulate a successful update.

## 5. How Does Spring Data Detect a New Entity?

Spring Data Commons provides the *entity state detection* mechanism. Understand the default rules in priority order:

1. **Has a reference-type `@Version` property** such as `Long`: a `null` value indicates a new entity, and a non-`null` value indicates an entity with persisted state.
2. **Has a primitive `@Version` property** such as `long`: the default value `0` is used to identify a new entity.
3. **No version property:** checks the ID; a `null` ID is typically treated as new, and a non-`null` ID is typically treated as existing.
4. Some models use `Persistable` or a custom `EntityInformation` configuration to control `isNew`; in that case, make sure you understand the write and mapping rules of the repository in use.

These rules describe state detection within Spring Data. The exact write execution path of Spring Data Couchbase also depends on the framework version and API used. Do not use them as a substitute for atomic existence checks on the server.

### Comparison with Entities Having a Pre-Assigned ID

```java
Customer customer = new Customer(
        "customer::tenant-a::C102",
        "tenant-a",
        "C102",
        "Lan Anh");

// version is not assigned yet, i.e., null:
System.out.println(customer.getVersion()); // null

Customer stored = repository.save(customer);
```

In a model with `@Version Long`, `version == null` signals a new entity, **even though `id` is already non-`null`**. This is why using a `String` ID with business semantics does not prevent Spring Data from recognizing a new entity.

If you omit `@Version` completely and continue creating entities with pre-assigned IDs, Spring Data may consider the entity "not new" even before the first save. With Couchbase, the actual behavior when `save` encounters an existing or missing key is still determined by the underlying write mechanism. Therefore, **do not rely on `id != null` to conclude that a document already exists**.

### Illustrative State Table

| Entity characteristic | `id` | `version` | Default newness detection |
| --- | --- | --- | --- |
| Has `@Version Long` | Assigned | `null` | New |
| Has `@Version Long` | Assigned | Non-`null` CAS | Not new |
| Has `@Version long` | Assigned | `0` | New |
| Has `@Version long` | Assigned | Non-`0` | Not new |
| No `@Version` | `null` | None | New |
| No `@Version` | Assigned | None | Not new |

Prefer nullable `Long` when using optimistic locking, because the **never persisted yet** state becomes explicit. Do not assign `version = 0L` to a `Long` and expect it to be treated identically to `null`; for a reference type, `0L` is still a **non-null** value.

## 6. `@Version`, CAS, and Concurrent Updates

Optimistic locking is useful when conflicts are infrequent but the consequences of overwriting data are significant. It allows reading data without holding long-lived locks and then validating the version at write time.

Suppose document `customer::tenant-a::C102` currently has CAS token `cas-A`.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Couchbase
    A->>DB: findById(key)
    DB-->>A: Customer, version=cas-A
    B->>DB: findById(key)
    DB-->>B: Customer, version=cas-A
    B->>DB: save(Customer, cas-A)
    DB-->>B: OK, version=cas-B
    A->>DB: save(Customer, cas-A)
    DB-->>A: CAS mismatch / optimistic locking conflict
```

Both A and B read the same copy. B writes first, so the CAS changes to `cas-B`. If A still sends the stale version condition `cas-A`, Couchbase rejects the write. Spring Data translates the conflict into a data access layer exception (typically in the `OptimisticLockingFailureException` hierarchy).

Without `@Version` or an equivalent CAS control mechanism, the application risks falling into **last write wins**: a later update overwrites an earlier update.

### Proper Update Example

```java
public Customer updateDisplayName(
        CustomerRepository repository,
        String id,
        String displayName) {

    Customer current = repository.findById(id)
            .orElseThrow(() ->
                    new IllegalArgumentException(
                            "Document not found"));

    current.setDisplayName(displayName);
    return repository.save(current);
}
```

What matters is updating **the entity that was read along with its current version**, not constructing a new entity containing only `id` and `displayName` and calling `save`.

### Handling a Stale Version

```java
import org.springframework.dao.OptimisticLockingFailureException;

try {
    Customer updated = updateDisplayName(
            repository,
            "customer::tenant-a::C102",
            "Lan Anh Nguyen");

    System.out.println(updated.getVersion());

} catch (OptimisticLockingFailureException ex) {
    // Example at the application layer:
    // report a conflict error so the user reloads the data,
    // or re-read and recompute the change again.
    throw ex;
}
```

You can map the conflict error to HTTP `409 Conflict` or an appropriate business handling rule. Do not automatically retry the same entity carrying the stale version: without re-reading and recomputing the change from fresh data, the retry will either conflict again or risk accidentally overwriting data.

**Especially:** for edit UIs, decide whether to enforce the version the user previously read. If the service always calls `findById` again when receiving the request and writes immediately, it guards against conflicts **between that read and that save**, but it will not automatically detect conflicts against a form that has been open for a long time. To detect edits based on a stale UI version, pass and validate the expected version according to business policy.

## 7. Same `save` Call, Different Scenarios

### Case A: Document Does Not Exist Yet, Entity Has `null` Version

```java
Customer first = new Customer(
        "customer::tenant-a::C102",
        "tenant-a", "C102", "Lan Anh");

// first.getVersion() == null
Customer result = repository.save(first);
```

With `@Version Long`, the entity is detected as new. After saving succeeds, `result` carries the corresponding version/CAS. Use `result` as the current state.

### Case B: Reusing a Key While Creating a New Object with `null` Version

```java
Customer another = new Customer(
        "customer::tenant-a::C102",
        "tenant-a", "C102", "Another name");

// another.getVersion() is still null.
repository.save(another);
```

In metadata terms, `another` still looks like a **new** entity, not a managed copy carrying the existing document's version. On an insert-only write path, it will be rejected for duplicate key. Do not use this construction pattern as a shortcut to "quickly update" an existing document.

If the requirement is truly to replace data, read the existing copy, edit the required fields, and save with CAS metadata. If the requirement is to create new, use insert-only so duplicate keys are caught explicitly.

### Case C: Updating with a Stale Copy

```java
Customer copyA = repository.findById(id).orElseThrow();
Customer copyB = repository.findById(id).orElseThrow();

copyA.setDisplayName("Name from A");
repository.save(copyA);

copyB.setDisplayName("Name from B");
repository.save(copyB); // May report a version/CAS conflict.
```

When `@Version` is active, `copyB` carries the CAS from before A's update. That is precisely the scenario optimistic locking is meant to catch.

### Case D: Document Deleted or Expired After Reading

An entity read earlier had a valid version at read time. If the document is deleted or expires via TTL before saving, an operation with an existence/CAS condition must be treated as a **state conflict**, not automatically recreated as a new document.

Depending on the API and how Spring Data executes the write, the error may be not found or an optimistic locking conflict. The service layer should classify the result cleanly according to business semantics instead of blindly translating every error into "not found".

## 8. Choosing `save` or Explicit Write Operations?

For business logic requiring strict create/update semantics, `CouchbaseTemplate` provides key-based write methods such as `insertById`, `replaceById`, or `upsertById` in versions supporting the fluent API. The Couchbase SDK also has corresponding `insert`, `replace`, and `upsert` operations.

### 8.1. Create: Insert New, Do Not Overwrite

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Customer createCustomer(
        CouchbaseTemplate template,
        Customer customer) {

    return template
            .insertById(Customer.class)
            .one(customer);
}
```

`insertById` expresses the intent **create only if the key does not exist**. When two requests create the same key concurrently, duplicate-key checking happens at the write operation; only one request creates the document. This is more reliable than the "`existsById` then `save`" pattern because two separate steps do not form an atomic condition.

### 8.2. Update: Load the Current Copy and Save with Version

```java
public Customer renameCustomer(
        CustomerRepository repository,
        String id,
        String newName) {

    Customer current = repository.findById(id)
            .orElseThrow(() ->
                    new IllegalArgumentException(
                            "Customer does not exist"));

    current.setDisplayName(newName);
    return repository.save(current);
}
```

Combined with `@Version`, this approach fits updates that require conflict detection. The version check takes place at the write operation, unlike calling `existsById` as a pre-check step.

### 8.3. Upsert: Create or Overwrite When Intentionally Allowed

Upsert is suitable for data where business logic **permits** both creation and overwriting, such as rewriting a configuration derived entirely from an authoritative source. However, if multiple requests edit different fields concurrently, upsert without a CAS condition can easily lose data.

Do not use upsert merely because it is "convenient" when the real requirement is:
- Create a unique order and reject duplicate keys.
- Edit only when the document is still the version the customer viewed.
- Do not resurrect a document deleted by another request.

### Decision Comparison

| Business requirement | Approach | Condition to preserve |
| --- | --- | --- |
| Create new only | Atomic insert-only (`insertById`/SDK `insert`) | Key does not exist yet |
| Update a previously read copy | Read current + `save` with `@Version` | CAS still matches |
| Write full content, allowed to create or replace | Explicit upsert | Overwrite accepted by design |
| Replace document only if already present | Conditional replace | Document exists; add CAS if preventing lost updates |
| Modify multiple documents as a single unit | Transaction or equivalent consistency strategy | Fits Couchbase transaction limits |
| Very small update, avoid sending the entire document | SDK sub-document mutation, when suitable | Clearly define concurrency and version rules |

## 9. `Persistable` and Custom New-Entity Detection

In some models, IDs are always business-generated and a version field does not fully capture the entity lifecycle. Spring Data Commons lets you customize "new" detection via the `Persistable<ID>` interface and `isNew()`.

Conceptual example:

```java
import org.springframework.data.domain.Persistable;

public class ExternalIdEntity implements Persistable<String> {

    private String id;
    private boolean newEntity = true;

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markPersisted() {
        newEntity = false;
    }
}
```

This is **mechanism-illustrative code**, not a complete Couchbase entity. In real implementations, you must decide how to attach `@Document`, `@Id`, transient/non-mapped fields, and how to update the flag after loading or saving. A `newEntity` flag accidentally saved into JSON or not transitioned after reading can cause misdetection.

With Spring Data Couchbase, only use a custom strategy after verifying that the repository/template in your framework version honors `isNew` as expected. **Do not use `Persistable.isNew()` as a way to "bypass CAS"** or force overwrites; duplicate-key prevention and lost-update prevention should still be enforced by the appropriate Couchbase write operation.

For most standard application entities, using a nullable `@Version Long` and letting Spring Data manage it is simpler and easier to verify than a hand-rolled state flag.

## 10. Limitations Easy to Overlook

### 10.1. Entity State Is Not a Guarantee of Existence

There is no absolute equivalence between:

```text
entity treated by Spring Data as NEW
                 and
document key does not yet exist on Couchbase
```

Nor is there an absolute equivalence between:

```text
entity treated by Spring Data as EXISTING
                 and
document key still exists on Couchbase
```

Entity cloning, manual version initialization, TTL, concurrent deletes, retries after timeouts, or collection changes can all cause the two sides to diverge.

### 10.2. Fixed ID, Changing Version

Keep `@Id` unchanged when updating a document; only the data and version/CAS change. If you change `@Id` and call `save`, the application is targeting a different key, not renaming the old key.

### 10.3. TTL Affects Document Lifecycle

A document with TTL may expire between a read and a write. Additionally, a write operation may affect the expiration time depending on the API and expiration options. Therefore, explicitly define the TTL policy for each document type instead of assuming `save` always preserves the previous TTL.

### 10.4. Bucket/Scope/Collection Is Part of the Write Target

A document key is only unique **within a collection**. The same `customer::tenant-a::C102` in `sales.customers` and `sales.archived` can be two distinct documents. If a repository or template writes to the wrong collection, `save` may still succeed while the result is not where another application reads.

### 10.5. No Implicit Transaction Across the Entire Flow

`findById` → business computation → `save` is multiple steps. `@Version` helps detect conflicts on a document at write time, but it does not automatically create an atomic multi-document transaction, update related references, or replace Couchbase transactions if business rules require them.

### 10.6. SQL++ Queries and Indexes Do Not Replace CAS

`findById` accesses by document key; a repository method like `findByCustomerCode` typically executes via SQL++ and requires an appropriate index. SQL++ queries may be subject to scan consistency after writes. However, regardless of whether a document was read via KV or SQL++, preventing overwrites still requires checking CAS/version at **write time**.

### 10.7. Reactive Changes Execution, Not Principles

When using `ReactiveCouchbaseRepository`, calling `save` returns a publisher such as `Mono<Customer>`, and the operation executes in the reactive stream upon proper subscription. Example:

```java
import reactor.core.publisher.Mono;

Mono<Customer> saved =
        reactiveCustomerRepository.save(customer);
```

Version/CAS and distinguishing create-only, update, and upsert still need to be enforced. Never call `block()` arbitrarily in a reactive request pipeline; handle conflicts inside the `Mono`/`Flux` stream and only retry after recomputing from the valid state.

### 10.8. Timeout Does Not Mean Write Failure

After a timeout, the server may have completed the write while the application missed the response. Retrying an insert-only operation with the same key may encounter a duplicate key; retrying an update with a stale CAS may encounter a conflict. Business-level tracing/idempotency is needed to distinguish an already-succeeded write from a genuine conflict.

## 11. Practice: Verifying `save` and Version Behavior

Run the following scenarios on a Couchbase test environment with a repository, bucket/scope/collection configuration, and `@Version Long version` as in the example. Do not run against real customer data.

| Step | Operation | Result to observe |
| --- | --- | --- |
| 1 | Create `Customer` with a new key, `version == null`, call `save` | Document is saved; returned entity has a system-managed version/CAS |
| 2 | `findById(key)` and inspect `getVersion()` | Reads the document and its current version |
| 3 | Change `displayName` on the read copy, call `save` | Updates the same key, version changes |
| 4 | Read two copies A/B of the same key, save A first then save B | Rejected by optimistic locking when versioning is configured properly |
| 5 | Create a new entity with the same key but `version == null` | Note the exact write-path behavior; with insert-only it must report duplicate key |
| 6 | Call `insertById` twice on the same key | Second call reports key already exists, does not overwrite the first |
| 7 | Delete or let TTL expire a read document, then try saving the old copy | Observe the API's existence/version error and handle it as an appropriate business conflict |
| 8 | Try without `@Version` in a separate model | Compare lost-update detection capability against the versioned model |

A meaningful integration test must check **final data**, **error codes/exception types**, **key**, and **version** after each scenario; do not merely assert that `save` returns a non-`null` value.

### Self-Check Questions

1. Why is a non-null `@Id` insufficient to conclude that a document already exists?
2. With `@Version Long`, how does `null` differ from `0L` when detecting a new entity?
3. When should you use insert-only instead of `repository.save`?
4. Why does `existsById` before `save` fail to guarantee "create exactly once" in a multi-request environment?
5. Request A reads a document when CAS is A, and another request writes so CAS becomes B: what should the first request do?
6. If a user edits a stale form, does simply re-reading the latest record right before `save` always detect conflicts against that form?

## 12. Key Takeaways

`save` is the entity write method at the repository layer. To understand it, examine **`@Id` identifying the key**, **entity newness**, **`@Version`/CAS**, and **the intended write policy** together. A new entity in Spring Data does not prove the key is absent on Couchbase; an existing entity does not prove the document is still there.

When the requirement is **do not overwrite an existing document**, use atomic insert-only. When the requirement is **do not lose concurrent updates**, use optimistic locking/CAS and handle conflicts. When **create or replace is allowed**, consider explicit upsert. These same rules continue to apply when implementing via `CouchbaseTemplate`, switching to reactive, or combining TTL and transactions in Spring Data Couchbase.
