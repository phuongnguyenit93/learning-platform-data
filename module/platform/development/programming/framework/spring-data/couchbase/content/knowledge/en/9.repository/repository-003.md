# Creating, Reading, Updating, and Deleting Documents by Identifier

In **SPRING_DATA_COUCHBASE**, applications often need to operate on a specific document based on its **document key**: creating a customer, viewing details, updating a name, and deleting the customer. Spring Data Couchbase provides these operations through `CouchbaseRepository`; when strict insert-only control, CAS, TTL, or transactions are needed, it can be combined with `CouchbaseTemplate` or the appropriate SDK APIs.

This lesson belongs to the **Repository** chapter and focuses on the CRUD (*Create, Read, Update, Delete*) flow **by identifier**. These operations differ from searching by JSON properties with SQL++. Understanding that difference helps you design a data access layer that is performant, consistent, and operable in systems using buckets, scopes, and collections.

## 1. Objectives

After this lesson, you can:

- Create an entity and repository to perform `save`, `findById`, `existsById`, and `deleteById` with a document key.
- Distinguish **insert**, **overwrite/upsert**, and **update**; avoid treating a single `save` call as a guarantee to "create only if absent".
- Write a CRUD service that enforces key formatting and handles missing documents.
- Identify concurrent update conflicts via `@Version`/CAS, as well as the limitations of a read–modify–write sequence.
- Explain how TTL, collections, and access permissions affect CRUD outcomes.

## 2. The Document Key Is the Input for Identifier-Based CRUD

Couchbase stores documents in bucket → scope → collection. Within **each collection**, a document is identified by a **unique key**, for example:

```text
Bucket:      appdata
Scope:       sales
Collection:  customers

Document key: customer::tenant-a::C102
```

The JSON body of the document might be:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh"
}
```

The document key is stored as the document identifier; it **does not necessarily appear as a JSON `id` field**. In Java, Spring Data maps the property annotated with `@Id` to that key.

When calling:

```java
repository.findById("customer::tenant-a::C102");
```

the repository accesses **the document with that exact key** in the collection configured for the entity. It does not automatically search for documents with JSON field `customerCode = "C102"`.

| Intent | Commonly used API | Access mechanism |
| --- | --- | --- |
| Read a document with a known key | `findById(id)` | Key-value (KV) access by key |
| Check whether a key exists | `existsById(id)` | Check by key |
| Save an entity with a defined `@Id` | `save(entity)` | Write by key, depending on mapping/version |
| Delete a document by key | `deleteById(id)` | Delete by key |
| Search by `tenantId` or `customerCode` | Repository query method | Usually SQL++, requires a suitable index |

**Benefit:** with key-based CRUD, you do not need to create a SQL++ index just to locate that document. This does not mean every repository method uses KV; `findAll` and property-based queries have their own cost and indexing requirements.

## 3. Creating the Entity and Repository

The example uses Spring Data Couchbase with a `sales.customers` collection. Assume the connection, bucket `appdata`, scope `sales`, and collection `customers` already exist and the application has been granted the necessary permissions.

### 3.1. The `Customer` Entity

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

    public Customer(
            String id,
            String tenantId,
            String customerCode,
            String displayName) {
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

Two properties to distinguish:

- `@Id private String id` holds the **document key**, such as `customer::tenant-a::C102`.
- `@Version private Long version` supports optimistic locking based on version/CAS metadata; this is **not** part of the key. Let Spring Data manage it automatically rather than assigning arbitrary version numbers manually.

Depending on the Spring Data Couchbase version and converter configuration, mapping metadata may add an internal field to the JSON. That does not alter the role of the document key.

### 3.2. Repository

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {
}
```

`Customer` is the entity type; `String` is the type of `Customer.id` marked with `@Id`. Do not declare `Long` for the repository when the entity uses `String`, even when the customer code is numeric.

Spring Data generates the repository implementation when the application is configured with Couchbase and appropriate component scanning/repository scanning.

## 4. Key-Based CRUD Lifecycle

```mermaid
flowchart TD
    A["Normalize tenantId and customerCode"] --> B["Build document key"]
    B --> C{"Operation"}
    C -->|Create| D["Insert new by key"]
    C -->|Read| E["findById(key)"]
    C -->|Update| F["findById → modify entity → save"]
    C -->|Delete| G["deleteById(key)"]
    D --> H["Success or key conflict"]
    E --> I["Optional<Customer>"]
    F --> J["Success or CAS conflict"]
    G --> K["Key is no longer accessible"]
```

The diagram shows the business flow. Strict creation and conditional updates require choosing the right API and concurrency strategy; not every branch behaves identically under contention.

### 4.1. Create: Creating a Document

For an entity with a defined ID, the concise write call is:

```java
String id = "customer::tenant-a::C102";

Customer customer = new Customer(
        id, "tenant-a", "C102", "Lan Anh");

Customer saved = repository.save(customer);
```

If the document does not exist yet, the data is written to the collection. However, the method name `save` is **not sufficient to guarantee** that the operation rejects every existing document: Spring Data chooses the write path based on entity state, the new-entity detection strategy, and `@Version`. If mapping does not enforce version checks, the write path may behave as an upsert.

For business rules that require **creating only when the key does not already exist**, use an atomic *insert-only* operation in Couchbase, such as the `insertById` API provided by `CouchbaseTemplate` in versions supporting fluent operations, or the Couchbase SDK's `insert`. When the key already exists, the operation must fail rather than overwrite.

```java
// Illustrative example with CouchbaseTemplate:
couchbaseTemplate
        .insertById(Customer.class)
        .one(customer);
```

**Do not use** `if (!repository.existsById(id)) repository.save(entity)` as a sole uniqueness guard. Two requests can both observe that the key does not exist before both write; this is a *time-of-check to time-of-use* bug.

### 4.2. Read: Reading by Key

```java
Optional<Customer> customer =
        repository.findById("customer::tenant-a::C102");

if (customer.isPresent()) {
    System.out.println(customer.get().getDisplayName());
} else {
    System.out.println("Customer not found");
}
```

`findById` returns `Optional<Customer>` to represent the case where the key does not exist, avoiding `null` as a missing-record signal.

If you only need to check existence:

```java
boolean found =
        repository.existsById("customer::tenant-a::C102");
```

`existsById` is only a snapshot at the moment of the check. Another thread can create or delete the document right afterward, so this result provides no guarantee for a subsequent write.

### 4.3. Update: Reading, Modifying, and Saving

When modifying a property of an existing document:

```java
String id = "customer::tenant-a::C102";

Customer existing = repository.findById(id)
        .orElseThrow(() ->
                new IllegalArgumentException("Customer does not exist"));

existing.setDisplayName("Lan Anh Nguyen");

Customer updated = repository.save(existing);
```

This is the **read–modify–write** pattern: read the entity, modify the required fields, then save. If the entity has `@Version` and is mapped properly, Spring Data Couchbase can use CAS to reject updates based on a stale version.

Conflict example:

1. Request A reads the customer at version `v1`.
2. Request B also reads the customer at `v1`.
3. B updates and saves successfully; the document moves to version `v2`.
4. A attempts to write from `v1`; optimistic locking can detect the conflict and raise an error.

If `@Version` is omitted and no other concurrency control is used, the later write can overwrite the earlier change. Saving the entire entity can also overwrite fields that the request did not intend to edit, so do not construct a partial entity with missing fields and call `save` to "patch" a single field.

**Do not change the ID to update a document:**

```java
existing.setId("customer::tenant-a::C103");
repository.save(existing);
```

This snippet targets **a different key**; it does not rename the old document. If you need to change a key, design a workflow to copy/create the new document, update references, and delete the old document with appropriate conflict control.

### 4.4. Delete: Deleting by Key

```java
repository.deleteById("customer::tenant-a::C102");
```

The delete command targets the document with the supplied key. Exact behavior when the key does not exist (returning, ignoring, or throwing an exception) may vary by version and repository implementation; verify in your project environment if business logic must distinguish `404` from repeated deletes.

For REST APIs, you may choose an **idempotent** delete policy: after processing, the resource no longer exists, and repeated delete requests are considered valid. However, decide this policy intentionally at the service/controller layer; do not infer it solely from the name `deleteById`.

A key-based delete call **does not automatically clean up business references** in other documents. If multiple documents must be updated together, consider transactions or an appropriate consistency design.

## 5. Writing a CRUD Service with Clear Boundaries

The service centralizes the key-building rule in one place so controllers do not concatenate strings differently. The example below uses `CouchbaseTemplate` for insert-only creation and the repository for read, update, and delete. Assume a `CouchbaseTemplate` bean is already configured by the application's Spring Data Couchbase setup.

```java
package com.example.customer;

import java.util.Optional;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository repository;
    private final CouchbaseTemplate template;

    public CustomerService(
            CustomerRepository repository,
            CouchbaseTemplate template) {
        this.repository = repository;
        this.template = template;
    }

    // Create: fails if the key already exists.
    public Customer create(
            String tenantId,
            String customerCode,
            String displayName) {
        String id = keyOf(tenantId, customerCode);
        Customer customer =
                new Customer(id, tenantId, customerCode, displayName);
        return template.insertById(Customer.class).one(customer);
    }

    // Read: not found is represented by Optional.empty().
    public Optional<Customer> read(
            String tenantId, String customerCode) {
        return repository.findById(keyOf(tenantId, customerCode));
    }

    // Update: load current version and keep ID unchanged.
    public Customer rename(
            String tenantId,
            String customerCode,
            String newDisplayName) {
        Customer customer = repository
                .findById(keyOf(tenantId, customerCode))
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Customer not found"));

        customer.setDisplayName(newDisplayName);
        return repository.save(customer);
    }

    // Delete: delete exact document key.
    public void delete(
            String tenantId, String customerCode) {
        repository.deleteById(keyOf(tenantId, customerCode));
    }

    private static String keyOf(String tenantId, String customerCode) {
        if (tenantId == null || tenantId.isBlank()
                || customerCode == null || customerCode.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and customerCode must have a value");
        }
        if (tenantId.contains("::") || customerCode.contains("::")) {
            throw new IllegalArgumentException(
                    "Key component must not contain '::'");
        }
        return "customer::" + tenantId + "::" + customerCode;
    }
}
```

**Error policy needed at the application layer:**

| Scenario | Handling in service/API |
| --- | --- |
| Create encounters an existing key | Report a business conflict, typically mapped to HTTP `409 Conflict`. |
| Read not found | Return `Optional.empty()` or translate to `404 Not Found` at the HTTP layer. |
| Update not found | Report not found; do not call `save` on a new entity and accidentally create a document. |
| Update encounters a CAS conflict | Report a conflict; re-read and retry **only if** business logic allows, never retry blindly. |
| Delete not found | Decide the API semantics upfront (e.g., repeated delete succeeds or returns `404`) and apply consistently. |
| Connection error, timeout, missing permissions | Classify as infrastructure error; do not lump together with "not found". |

In a multi-tenant system, the `tenant-a` prefix in the key is only an identifier convention. The controller/service must still verify that the user is authorized for the corresponding tenant before reading, modifying, or deleting data.

## 6. Choosing an Update Strategy by Consistency Level

| Situation | Suitable mechanism | Things to watch |
| --- | --- | --- |
| Read a document with a known key | `repository.findById(id)` | Fast and direct, no SQL++ index needed to locate the key |
| Create a new document, forbid duplicate keys | `CouchbaseTemplate.insertById(...).one(...)` or SDK insert | Prevents duplicate keys via an atomic write |
| Write content where either insert or replace is valid | `save(...)` under current mapping | Understand new-entity detection and `@Version` behavior |
| Edit important data with concurrent writers | Read then save with `@Version`/CAS | Handle optimistic locking conflicts |
| Update multiple documents as one unit | Appropriate transaction, when supported/configured | Check transaction limits and retry rules |
| Edit one property with low transfer cost | Selective update API such as sub-document, if suitable | Do not assume identical behavior to saving the full entity |
| Need non-blocking flow | `ReactiveCouchbaseRepository` and reactive service | Never call `block()` on a reactive flow |

Do not think of optimistic locking or transactions as a property of the **ID type**. The ID identifies the document; CAS/version governs the write condition; transactions support consistency across a set of operations.

## 7. Scenarios That Affect CRUD Results

### 7.1. TTL: Documents Can Expire Automatically

If a document is assigned a **TTL**, after its lifetime expires, `findById(id)` can no longer find it, even though the application never called `deleteById`.

Whether rewriting a document preserves, resets, or alters the TTL depends on the operation and expiration options used. Do not assume `save` always preserves the old TTL; establish an explicit TTL policy and test on the exact Couchbase/Spring Data version.

### 7.2. Scope and Collection Define the Key Space

Two documents with the same key:

```text
sales.customers  → customer::tenant-a::C102
sales.archived   → customer::tenant-a::C102
```

are still **two separate documents** because they reside in different collections. If a repository points to the wrong collection, `findById` may return not found even though the key appears in an admin tool under another collection.

### 7.3. KV Operations and SQL++ Queries Have Different Characteristics

Key reads typically use the KV path; searches by JSON fields typically go through SQL++ and indexes. After a write–read sequence, the consistency behavior of a SQL++ query may depend on scan consistency, whereas KV reads by key follow a different mechanism. Therefore, when immediately verifying a newly created document, prefer `findById` if the key is known; do not use a field-based query result as sole proof of a successful write without considering the consistency mode.

### 7.4. Retries Can Change Business Semantics

After a timeout on a create operation, you cannot conclude from the timeout alone that the document was not written. Before retrying, determine whether the operation is safe to repeat, or read-check the document and use an appropriate key/write condition.

In particular, if a write succeeded but the response was lost, calling insert-only again may report a duplicate key. That may be the outcome of the first write rather than a business conflict from another request.

### 7.5. Concurrent Delete and Update

If one thread reads a document, another thread deletes the key, and then the first thread calls `save`, the outcome depends on the write path, version, and existence condition. For business updates that must ensure the document still exists, use optimistic locking or conditional writes instead of relying on an earlier successful read.

## 8. Self-Verifiable Practice Exercise

Use a dedicated Couchbase test environment with `appdata.sales.customers` created and Spring Boot connection configured.

| Step | Operation | Result to verify |
| --- | --- | --- |
| 1 | `create("tenant-a", "C102", "Lan Anh")` | Document with key `customer::tenant-a::C102` is created |
| 2 | `read("tenant-a", "C102")` | `Optional` has value, `displayName = "Lan Anh"` |
| 3 | Call create again with the same tenant/key | Insert-only reports a conflict; the old document is not overwritten |
| 4 | `rename("tenant-a", "C102", "Lan Anh Nguyen")` | Re-reading the same key shows the new name |
| 5 | `read("tenant-a", "C999")` | `Optional.empty()` |
| 6 | `delete("tenant-a", "C102")` then read again | Key is no longer found |
| 7 | Create the same `customerCode = "C102"` for `tenant-a` and `tenant-b` | Both exist independently because their keys differ |

**Extended CAS exercise:** create two `Customer` instances via two reads of the same key, edit the name in both, save the first one, and then try saving the second. With `@Version` working properly, the second save must be detected as updating stale data. Check the specific exception and handling policy in your framework version.

## 9. Common Errors and How to Recognize Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `findById("C102")` finds no data | Actual key has entity-type and tenant prefixes | Use a consistent key-builder function |
| Create accidentally overwrites an existing customer | Using save/upsert instead of insert-only | Choose an operation that inserts only when absent |
| Update creates a strange extra document | Entity `@Id` was changed or updated using a new object missing context | Keep ID stable; read and modify the existing entity |
| Second writer overwrites the first writer's changes | Missing CAS/version or unhandled conflicts | Enable `@Version` and handle optimistic locking errors |
| Key exists in Couchbase but repository reports not found | Pointing to wrong bucket/scope/collection or key differs in characters/casing | Verify mapping target and exact key |
| Document "disappears" after some time | TTL expired | Check expiration settings and retention requirements |
| Searching by JSON field is slow even though `findById` is fast | SQL++ query lacks a suitable index | Separate key lookups from search queries |
| Cannot delete or access error occurs | Account permissions, connectivity, CAS, or environment issue | Classify errors; do not collapse everything into `404` |

## 10. Key Takeaways

With Spring Data Couchbase, **identifier-based** CRUD starts from the document key: declare `@Id String id`, define `CouchbaseRepository<Customer, String>`, use `findById`/`existsById`/`deleteById`, and pick the write mechanism that matches business rules.

- **Create** requires duplicate-key protection: use an atomic *insert-only* operation when overwrites are forbidden.
- **Read** by key returns `Optional`; do not confuse the key with a JSON data field.
- **Update** should keep the ID unchanged, read current data, and use `@Version`/CAS when concurrent updates must be guarded.
- **Delete** targets a specific key; define the behavior for missing keys and related data explicitly.
- **Operations** must account for scope/collection, TTL, permissions, timeout errors, and the difference between KV and SQL++ queries.

This provides the foundation for continuing to repository queries, `CouchbaseTemplate`, indexes, transactions, and reactive APIs while preserving data consistency.
