# Defining `CouchbaseRepository` and Entity Key Types

In the **SPRING_DATA_COUCHBASE** module, Spring Data Couchbase serves as the data access layer between a Java application and Couchbase. To use repositories properly, you need to distinguish between the **Java ID type**, the **document key in Couchbase**, and **properties inside the JSON content**. This forms the foundation for document mapping, SQL++ queries, bucket/scope/collection selection, consistency control with CAS, and synchronous or reactive APIs.

## 1. Lesson Objectives

After this lesson, you can:

- Declare an entity using `@Document`, mark its key using `@Id`, and define a repository using `CouchbaseRepository<Entity, ID>`.
- Explain why `ID` in the repository must match the type of the `@Id` property and why `String` is usually the clearest choice for a Couchbase document key.
- Design stable, unique keys prefixed by document type and business context.
- Distinguish operations by document key from queries by JSON properties; recognize errors related to duplicate keys, changing keys, and confusing IDs with business fields.

## 2. What Is `CouchbaseRepository`?

`CouchbaseRepository<T, ID>` is the repository interface of Spring Data Couchbase. The application defines an interface extending it; Spring Data generates the implementation at runtime and provides familiar data operations such as:

| Method | Meaning | Target identified by |
| --- | --- | --- |
| `save(entity)` | Saves a document from an entity, while handling the case where a document with the key already exists according to the write rules and version in use. | The `@Id` value of the entity |
| `findById(id)` | Finds a single document by key; returns `Optional<T>`. | Document key |
| `existsById(id)` | Checks whether the key exists. | Document key |
| `deleteById(id)` | Deletes the document with the corresponding key. | Document key |
| `findAll()` | Retrieves multiple documents belonging to the repository; query cost and indexes must be considered. | Document set query |

General syntax:

```java
public interface TenRepository
        extends CouchbaseRepository<LoaiEntity, KieuId> {
}
```

- `LoaiEntity` is the Java type mapped to a document.
- `KieuId` is the Java type of the property annotated with `@Id`.
- Custom-declared methods such as `findByTenantId(...)` have their names parsed by Spring Data to generate queries. This is a different access pattern from reading directly with `findById(...)`.

**Key point:** `findById("customer::tenant-a::C102")` accesses by **document key**. It does not mean searching for a JSON field named `id` or finding all documents with `customerCode = "C102"`.

## 3. How Does a Document Key Differ from JSON Properties?

In Couchbase, each document has a **unique key within a collection** and a **value** part containing JSON data. The key is the identifier Couchbase uses for key-value (KV) operations.

For example, a document stored in bucket `appdata`, scope `sales`, collection `customers`:

```text
Document key:
customer::tenant-a::C102
```

Illustrative JSON content (omitting metadata fields that the framework may add):

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh"
}
```

In this example:

- `customer::tenant-a::C102` is the **document key**, mapped from the `@Id` property.
- `tenantId`, `customerCode`, and `displayName` are **content fields** for filtering, display, or business processing.
- A key is not implicitly a regular JSON field. If you need to search by `customerCode`, store and index that business field; do not assume Couchbase will query the key via a JSON `id` property.
- Key uniqueness is scoped to the **collection**. The same key string can exist in different collections.

A customer can change `displayName` while keeping the same key. Conversely, changing the `@Id` value makes the Java object point to **a different key**; saving that object does not automatically rename the old document.

## 4. Declaring an Entity with a `String` `@Id`

The example below uses Spring Data Couchbase in the modern Spring Boot model. Assume bucket `appdata` is already configured, and scope `sales` and collection `customers` already exist on Couchbase.

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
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
}
```

Role of each annotation:

| Annotation | Role |
| --- | --- |
| `@Document` | Marks the class as managed by Spring Data Couchbase as a document. |
| `@Id` | Indicates the property that holds the document key. Use `org.springframework.data.annotation.Id`, not JPA's `jakarta.persistence.Id`. |
| `@Field` | Marks properties mapped into the document data payload. |
| `@Scope("sales")` | Specifies the target scope of the entity. |
| `@Collection("customers")` | Specifies the target collection of the entity. |

When a specific scope/collection is not declared, the application's default configuration determines the storage target. Annotations only describe the mapping: they **do not replace** creating the bucket, scope, collection, and granting access permissions on the server.

### Why Is `String` Commonly Used for Keys?

A Couchbase document key is inherently a string. Using `String` for the `@Id` property accurately represents the key sent over the API and avoids relying on implicit type conversion.

| Requirement | Design approach to consider | Reason |
| --- | --- | --- |
| Key has business semantics and must be stable | `String id = "customer::tenant-a::C102"` | Easy to generate, read, and look up by key |
| Customer code is numeric `102` | `String id = "customer::102"`; can keep `Long customerNumber` separately | Separates document identifier from business data type |
| Need a random ID | `String id = "customer::" + UUID.randomUUID()` | Unique key without depending on customer code |
| Want framework-generated ID | Configure an ID generation strategy supported by Spring Data Couchbase, instead of leaving `id = null` and assuming a key will exist | Avoids assuming entities are always assigned a key automatically |

Other ID conversion mechanisms may exist depending on the version and configured converters, but a project should choose **one consistent convention**. When using `String` in the entity, use `String` in the repository and in all `findById` / `deleteById` calls.

## 5. Defining `CustomerRepository`

```java
package com.example.customer;

import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByTenantId(String tenantId);

    Optional<Customer> findByTenantIdAndCustomerCode(
            String tenantId, String customerCode);
}
```

How to read `CouchbaseRepository<Customer, String>`:

- `Customer`: the entity the repository operates on.
- `String`: the type of `Customer.id` annotated with `@Id`.
- `CustomerRepository`: the interface provided by the application; no need to write basic CRUD implementations manually.

In a Spring Boot application with Spring Data Couchbase installed, connection configured, and the repository placed in a package scanned by Spring, a repository bean will be created automatically. For custom setups or multiple data sources, explicit repository scanning configuration may be required.

Both `findByTenantId` and `findByTenantIdAndCustomerCode` read by **content properties**, so they normally require a SQL++ query along with an appropriate index for the collection. They do not have direct key-read characteristics like `findById`. Do not assume every repository method uses KV or has the same access cost.

### ID Type Mismatch Error

```java
// INCORRECT when Customer.id is String:
public interface WrongCustomerRepository
        extends CouchbaseRepository<Customer, Long> {
}
```

Here the inherited `findById` method accepts `Long`, while the entity declares `@Id String id`. The mismatch may surface at runtime through mapping or ID conversion; do not rely on the compiler always catching it.

Rule:

```text
Entity:      @Id private String id;
Repository:  CouchbaseRepository<Customer, String>
Call site:   repository.findById("customer::tenant-a::C102");
```

## 6. Designing Maintainable Document Keys

A useful key convention for multi-tenant systems is:

```text
<entity-type>::<tenant-id>::<business-id>
customer::tenant-a::C102
customer::tenant-b::C102
```

This convention makes key names readable, reduces collision risk across document types, and separates customers with the same business code belonging to different tenants. However, the prefix in a key is **not** an authorization mechanism: the backend must still verify the caller's tenant before reading or writing a document.

When constructing keys, ensure:

1. **Unique within the collection:** two entities must not accidentally share the same key.
2. **Stable:** do not use display names, emails, or frequently changing properties unless that change is intended to create a new document.
3. **Normalized convention:** clearly define casing, whitespace, and delimiter characters. If using `::` as a delimiter, forbid or encode `::` in each component to avoid ambiguous keys.
4. **No unnecessary sensitive data:** keys may appear in logs, monitoring metrics, or operational tools.
5. **Short enough and valid:** verify the document key constraints of the deployed Couchbase version.

If a business has an unstable customer code, use an immutable ID (e.g., a UUID represented as a string) as the document key, and store the customer code as an indexed JSON property.

## 7. Using the Repository in a Service

The service below uses **the same key-builder function** for saving, reading, and deleting to avoid constructing keys differently in different places.

```java
package com.example.customer;

import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final CustomerRepository customers;

    public CustomerService(CustomerRepository customers) {
        this.customers = customers;
    }

    public Customer saveCustomer(
            String tenantId,
            String customerCode,
            String displayName) {

        String id = documentKey(tenantId, customerCode);
        Customer entity =
                new Customer(id, tenantId, customerCode, displayName);

        return customers.save(entity);
    }

    public Optional<Customer> getCustomer(
            String tenantId, String customerCode) {

        return customers.findById(documentKey(tenantId, customerCode));
    }

    public boolean customerExists(
            String tenantId, String customerCode) {

        return customers.existsById(documentKey(tenantId, customerCode));
    }

    public void deleteCustomer(
            String tenantId, String customerCode) {

        customers.deleteById(documentKey(tenantId, customerCode));
    }

    private String documentKey(String tenantId, String customerCode) {
        if (tenantId == null || tenantId.isBlank()
                || customerCode == null || customerCode.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and customerCode must not be blank");
        }

        if (tenantId.contains("::") || customerCode.contains("::")) {
            throw new IllegalArgumentException(
                    "Key component must not contain '::'");
        }

        return "customer::" + tenantId + "::" + customerCode;
    }
}
```

Suppose you call:

```java
service.saveCustomer("tenant-a", "C102", "Lan Anh");

Optional<Customer> result =
        service.getCustomer("tenant-a", "C102");
```

The value passed to `findById` is `"customer::tenant-a::C102"`. If the document does not exist, `result` is `Optional.empty()`. There is no need to write SQL++ just to read by document key.

**Write note:** `save(...)` is the general-purpose save operation; for the same key, it may overwrite an existing document depending on mapping and version behavior. If the business rule requires "create new and fail when the key already exists", use the appropriate **atomic insert-only** operation of Couchbase/Spring Data Couchbase. The `existsById(...)` then `save(...)` pattern does **not** guarantee uniqueness under concurrent requests, because a document can be created between the two calls.

## 8. ID, CAS, and Consistency Are Separate Concepts

The document key tells **which document** is being accessed. CAS (Compare-And-Swap) checks **which version of the data** is being updated. Do not use CAS as a document key.

In Spring Data Couchbase, you can use `@Version` to participate in optimistic locking:

```java
import org.springframework.data.annotation.Version;

// Add to Customer if optimistic locking is needed:
@Version
private Long version;
```

When an entity carries the appropriate version information, Spring Data can detect that the document was modified by another thread before saving and raise an optimistic locking error. Exact configuration/testing depends on the framework version and write path. The design rules remain:

- `@Id`: stable identifier of the document.
- `@Version`: concurrency control metadata (tied to CAS), not a business ID.
- TTL: document expiration policy, independent of the repository's `ID` generic type.

For critical read–modify–write operations, actively choose an appropriate CAS/optimistic locking strategy or transaction instead of assuming `save` prevents all conflicts on its own.

## 9. Distinguishing Common Operations and Errors

| Scenario | Correct understanding / how to handle |
| --- | --- |
| `repository.findById("C102")` does not find the customer | The actual document key is `customer::tenant-a::C102`. You must pass the **full key**. |
| Changing `customerCode` in JSON while keeping `id` unchanged | The document remains under the old key. You need a rule to synchronize the key/property if they both represent the business code. |
| Changing `id` from `customer::tenant-a::C102` to `customer::tenant-a::C103` and calling `save` | This is a different key; the old document is not automatically deleted or renamed. Migrating a document requires a separate process. |
| Two tenants use `customerCode = "C102"` | Use a key that includes the tenant or a global ID; verify tenant authorization independently of key naming. |
| Declaring `@Id String id` but repository is `CouchbaseRepository<Customer, Long>` | ID type mismatch; fix the generic parameter to `String` or intentionally redesign the mapping. |
| `findByTenantId(...)` runs slowly or reports a missing index | This is usually a SQL++ query based on a JSON field. Review the index, scope/collection, and execution plan. |
| Calling `findAll()` on a large collection to find one customer | Read by key with `findById`, or use a SQL++ query with conditions/indexes when searching by other fields. |
| Duplicate key when adding a customer | Distinguish upsert from insert-only; use an atomic write operation when business logic requires no overwriting. |

## 10. Deployment Verification

After configuring the connection, bucket, and access permissions, verify in order:

1. Create `Customer("customer::tenant-a::C102", "tenant-a", "C102", "Lan Anh")`, then call `repository.save(customer)`.
2. Call `repository.findById("customer::tenant-a::C102")` and check the returned business fields.
3. Call `repository.findById("customer::tenant-a::C999")` to confirm non-existence is represented by `Optional.empty()`.
4. Use `repository.existsById(...)` and `deleteById(...)` to verify the effect of deleting the exact key in a test environment.
5. If calling `findByTenantId("tenant-a")`, create and inspect the index serving the SQL++ query on the right collection; inspect the execution plan instead of assuming it is a KV lookup.
6. Test the same `customerCode` across two tenants with **two different keys** and verify they do not overwrite each other.

These checks are practical guidelines; results are only meaningful when run against a real Couchbase instance or an appropriate integration environment.

## Key Takeaways

For `CouchbaseRepository<Customer, String>`, the `String` parameter must align with `@Id String id` in `Customer`. `@Id` maps the **document key**, while fields like `customerCode` or `tenantId` belong to the JSON payload and may require SQL++ indexes for searching. Choosing a stable and unique key from the start makes repositories easier to use, reduces unintended overwrites, and prepares well for upcoming topics on queries, CAS, TTL, and transactions in Spring Data Couchbase.
