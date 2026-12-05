# Strategy for Checking the @Id Property

In the **State Detection** chapter of **SPRING_DATA_COMMONS**, this article focuses on using an identifier value to infer whether an object should be treated as new. This is an input into how a repository persists data, not a query confirming that a record exists in the store.

The goal is to properly understand unassigned IDs, zero IDs, application-assigned IDs, and IDs reconstructed from persisted data. These cases look almost identical in Java code, yet can lead to different persistence branches.

## 1. What Does "New" Mean Here?

There are at least three independent questions:

| Question | Source of Truth |
| --- | --- |
| Was the Java object just created with `new` or did it already exist? | Application execution flow |
| Does the persistence infrastructure treat the object as new or not new? | State detection strategy |
| Is there currently a record with this ID in the store? | Actual state of the datastore |

An object just created with `new` can still be treated as **not new** if it already carries an ID. Conversely, an object with an unassigned ID can be treated as **new** without needing to read from the datastore.

In this article, `isNew = true` means "the active strategy classifies the object as new." It does not automatically carry any of the following meanings:

- Checked the database and found no record.
- The ID is valid according to business rules.
- The save operation is guaranteed to succeed.
- Every module will emit the same kind of write command.

This distinction is especially important when using generic repositories or reusing the same domain design across different types of datastores.

## 2. Default ID Checking Rules

When the ID-based strategy is applied:

- An ID of a reference type with value `null`: the object is considered new.
- An ID of a primitive numeric type with value `0`: the object is considered new.
- All remaining cases: the object is considered not new.

This rule is described in [Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html).

The example table below assumes no other strategy overrides the ID check:

| ID Property Type | Value | Result by ID |
| --- | --- | --- |
| `Long` | `null` | New |
| `Long` | `0L` | Not new |
| `Long` | `42L` | Not new |
| `long` | `0L` | New |
| `long` | `42L` | Not new |
| `Integer` | `null` | New |
| `Integer` | `0` | Not new |
| `int` | `0` | New |
| `String` | `null` | New |
| `String` | `""` | Not new |
| `String` | `"ORDER-42"` | Not new |
| `UUID` | `null` | New |
| `UUID` | An assigned UUID | Not new |

The point to watch is the **declared type of the property**. `Long` and `long` do not share the same value for representing "no ID yet."

At the abstraction layer, `AbstractEntityInformation` also describes classification based on a null ID or zero primitive ID. See [AbstractEntityInformation API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/AbstractEntityInformation.html).

## 3. @Id Marks the Identifier, It Does Not Generate It

The Commons annotation is:

~~~java
import org.springframework.data.annotation.Id;
~~~

Declaration example:

~~~java
@Id
private Long id;
~~~

`@Id` identifies the member that serves as the identifier. The annotation itself does not dictate that the ID must be an auto-increment number, UUID, random string, or a value obtained from a sequence. See [Id API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Id.html).

Responsibilities can be separated as follows:

| Responsibility | Example |
| --- | --- |
| Identifying the identifier property | `@Id` metadata |
| Detecting new state | Checking the ID value per the active strategy |
| Assigning the ID value | Database, module, callback, or application |
| Checking existence | An appropriate read operation |
| Ensuring no duplicate keys | Datastore constraints and behavior |

If an application only adds `@Id` to a field and expects every store to auto-generate a value of the right type, the design is missing an ID assignment policy.

With JPA, the identifier annotation belongs to the `jakarta.persistence.Id` namespace, and key generation strategies under JPA are a separate concern. Do not swap annotations between Commons and JPA just because they share the same short name.

## 4. Why Is a Nullable Long Usually Clearer Than long for IDs Assigned on Save?

With a primitive type:

~~~java
@Id
private long id;
~~~

An instance with an unassigned field has `id = 0`. This zero value is used as the "no identifier yet" signal under the corresponding primitive strategy.

With a wrapper:

~~~java
@Id
private Long id;
~~~

An instance with an unassigned field has `id = null`. The state of not having a key assigned yet can be represented distinctly from an actual numeric value.

A common mistake is:

~~~java
@Id
private Long id = 0L;
~~~

The application switched from primitive to wrapper yet still used zero as the "not yet saved" signal. Under the ID check, this field is non-null, so the object is considered not new.

Similarly, if a constructor or request mapper replaces `null` with `0L`, the persistence state can change even though the author only wanted to "avoid null."

Conventions need to be consistent across every object creation path:

- Creation factories.
- Constructors or builders.
- Conversion from DTOs.
- Data hydration/restoration.
- Copying and modifying immutable objects.

Do not use a generic function like `id == null || id == 0` for all ID types and treat it as Spring Data's rule. That function erases the distinction between `Long` and `long`.

## 5. Spring Data JDBC Example: Key Assigned on Insert

This section uses Spring Data JDBC to illustrate a concrete lifecycle. It is not a guarantee that every storage module works identically to JDBC.

### 5.1. Domain Model

~~~java
package com.acme.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("catalog_item")
public final class CatalogItem {

    @Id
    private final Long id;

    private final String sku;

    public CatalogItem(Long id, String sku) {
        this.id = id;
        this.sku = sku;
    }

    public static CatalogItem newItem(String sku) {
        return new CatalogItem(null, sku);
    }

    public CatalogItem withId(Long id) {
        return new CatalogItem(id, this.sku);
    }

    public CatalogItem withSku(String sku) {
        return new CatalogItem(this.id, sku);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
~~~

The model has no version property and does not implement `Persistable`. Therefore, the example focuses on ID checking.

The constructor needs appropriate parameter name metadata to hydrate the object. `withId` and the full constructor provide a way to create an instance containing the identifier once the key is assigned. Copy methods must preserve unchanged values.

### 5.2. Repository

~~~java
package com.acme.catalog;

import org.springframework.data.repository.CrudRepository;

public interface CatalogItemRepository
        extends CrudRepository<CatalogItem, Long> {
}
~~~

The example assumes the application has already configured Spring Data JDBC, a datasource, a transaction manager, and repository scanning scope. If multiple repository modules are present together, clearly distinguish which module a repository belongs to.

A corresponding table in PostgreSQL syntax might be:

~~~sql
CREATE TABLE catalog_item (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL
);
~~~

The DDL only illustrates the key assignment policy in the database. When using a different database engine, use the corresponding syntax and configuration.

### 5.3. Create Then Update

~~~java
CatalogItem candidate = CatalogItem.newItem("BOOK-01");

CatalogItem saved = repository.save(candidate);

CatalogItem changed = saved.withSku("BOOK-02");

CatalogItem updated = repository.save(changed);
~~~

The `repository` variable is assumed to be injected as type `CatalogItemRepository`.

Meaning of each step:

| Moment | ID in the Instance Under Consideration | Classification by ID |
| --- | --- | --- |
| After `newItem` | `null` | New |
| After successful save and receiving the returned instance | Assigned key value | Not new |
| After `withSku` on the saved instance | Retains assigned key | Not new |

Spring Data JDBC uses the new state to choose insert for a new aggregate and the update path for a not-new aggregate. With an appropriately configured auto-increment column, the returned key is populated into the object after insert. See [Spring Data JDBC Persisting Entities](https://docs.spring.io/spring-data/relational/reference/jdbc/entity-persistence.html).

Do not assume the original `candidate` was mutated in place. The model in the example is immutable, so the application must continue from the `saved` result.

The `CrudRepository.save` contract requires using the returned instance for further operations because the instance may be replaced. See [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

## 6. A New Java Object Can Still Be a Not-New Entity

Consider a persisted record with ID `42`. The application receives data from elsewhere and reconstructs the object:

~~~java
CatalogItem reconstructed = new CatalogItem(42L, "BOOK-03");
~~~

`reconstructed` is a newly allocated Java instance, but its ID is non-null, so the ID strategy treats it as not new.

This makes sense if the application is restoring an existing identifier. However, it does not prove that:

- Record 42 currently still exists.
- The SKU data being used is the latest version.
- The caller has permission to modify the record.
- Other fields were not lost during object reconstruction.

Also do not use `equals`, `hashCode`, or reference comparison to infer the state detection branch. A different object reference holding the same ID can still represent the same persistence identifier.

For business update operations that need to verify existence, a clear flow is usually to load the object by ID, handle the not-found case, apply changes, and then save the result. That flow supplies data to the business logic; it does not turn the ID check into an existence query.

## 7. Application-Assigned IDs: An Important Limitation of the Strategy

Example of an order assigned a UUID directly in the application:

~~~java
package com.acme.orders;

import java.util.UUID;

import org.springframework.data.annotation.Id;

public final class AssignedOrder {

    @Id
    private final UUID id;

    private final String description;

    public AssignedOrder(UUID id, String description) {
        this.id = id;
        this.description = description;
    }

    public static AssignedOrder create(String description) {
        return new AssignedOrder(UUID.randomUUID(), description);
    }

    public UUID getId() {
        return id;
    }

    public String getDescription() {
        return description;
    }
}
~~~

Call:

~~~java
AssignedOrder order = AssignedOrder.create("First order");
~~~

The object was just created to be saved for the first time, yet the UUID is already non-null. If only the ID is checked, the result is not new.

The conflict lies between two different conventions:

~~~text
Business logic:
    Never saved before → wants to create a new record

ID strategy:
    ID already has a value → not new
~~~

The ID strategy cannot tell on its own whether the UUID was just allocated in memory or just read from the store. Both situations have a non-null UUID value.

The same thing happens with:

- Customer codes like `"CUS-100"`.
- Key numbers fetched in advance from a numbering service.
- IDs from a source system during data import.
- Business keys determined before writing.

### Appropriate Design Directions

| Need | Direction to Consider |
| --- | --- |
| Key assigned by the store on first write | Keep an appropriate unassigned state before saving |
| Pre-assigned ID requiring new-lifecycle tracking | `Persistable` strategy or custom metadata supported by the module |
| Model genuinely needs optimistic locking | Check the role of the version property per module |
| Use case requires explicit insert | Module's insert API if available |
| Use case requires upsert | Upsert API and store support conditions |

Do not add a version just as a trick to bypass the ID problem. Version carries concurrency-update semantics and requires a proper lifecycle.

With `Persistable`, the application must manage the new state after saving and after reloading; callbacks or state-transition mechanisms must belong to the right module. Do not copy a JPA callback into a JDBC model and assume it will be executed.

Spring Data JDBC provides `JdbcAggregateTemplate.insert` and `update` to choose the operation explicitly, bypassing the newness classification step of `save`. This is a module-specific option described in the [Spring Data JDBC Template API](https://docs.spring.io/spring-data/relational/reference/jdbc/entity-persistence.html).

## 8. Empty and Invalid Values Are Not Treated as Null

Example:

~~~java
@Id
private String id = "";
~~~

An empty string is a non-null String object. The ID-checking strategy does not treat it by default as having no key.

Similarly:

~~~java
@Id
private Long id = -1L;
~~~

`-1L` is still a non-null value. The application having a convention that negative numbers are "temporary" does not make Spring Data automatically understand that convention.

You need to distinguish:

| Rule | Question |
| --- | --- |
| State detection | Does the value match the strategy's "no ID yet" signal? |
| Validation | Does the ID match the allowed format or value domain? |
| Mapping | Can the ID be converted to the store's type? |
| Storage constraints | Is the value accepted by the store and is it duplicate? |

For example, a non-null String might be classified as not new yet still be rejected by the application for not matching the order code pattern. The two results do not contradict each other because they serve two different purposes.

Do not trim, change case, or alter the ID value independently across multiple layers. If the system normalizes keys, a consistent policy is needed so lookup, save, and comparison operations all interpret the same identifier.

## 9. Not New Does Not Determine the Final Write Statement

Commons provides the shared abstraction; the storage module decides how to use the detection result.

| Module or API | What to Understand |
| --- | --- |
| Spring Data JDBC repository `save` | New and not-new states drive the aggregate insert or update path |
| Spring Data JPA repository `save` | Chooses between `EntityManager.persist` and `EntityManager.merge` based on state metadata |
| MongoTemplate `save` | Has save behavior that can create a document if the object is not yet in the store |

Spring Data JPA describes choosing `persist` or `merge` in [Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html). Do not equate `merge` with a promise of "only one SQL UPDATE," because the JPA provider also handles persistence state and lifecycle.

MongoDB describes the difference between insert and save in [Saving, Updating, and Removing Documents](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html). In particular, you must also consider version, update conditions, and the specific API before inferring the outcome.

Practical consequence: an object with a self-assigned ID might pass through the `save` API successfully in one module without proving that state detection design is suitable when switching to another module.

Do not use a test result on one store to assert that `save` is always an upsert across all of Spring Data.

Likewise, do not infer that `isNew = true` can bypass key constraints. If an insert operation uses an ID that already exists, the store can still reject it due to a duplicate identifier.

## 10. Checking Existence First Does Not Fix the ID Strategy

Consider the illustrative snippet for the JDBC model in Section 5:

~~~java
Long chosenId = 900L;

if (!repository.existsById(chosenId)) {
    CatalogItem candidate = new CatalogItem(chosenId, "BOOK-09");
    repository.save(candidate);
}
~~~

Even though `existsById` returns false, `candidate` still has a non-null ID. No assignment in the snippet makes the ID strategy switch its result to new.

An existence read and a newness classification are two different operations. Adding a preceding read does not automatically alter the object's metadata or state.

The snippet also has a time gap between checking and writing:

~~~text
Thread A: checks that the ID does not exist
Thread B: creates a record with that ID
Thread A: executes the write operation
~~~

Therefore, checking beforehand can be useful for business feedback, but it does not replace the store's constraints and concurrency-handling mechanisms.

If the requirement is "create if not present," you must define the exact semantics: insert and handle duplicate keys, conditional upsert, or another mechanism supported by the module. Do not rename a service method to `create` and treat that as a guarantee of repository behavior.

## 11. Scope Limits: When Is ID Checking Replaced?

The tables at the beginning of this article describe the **ID strategy in effect**, not every entity regardless of configuration.

Two situations to recognize:

- A version property can be used to infer state before falling back to the ID.
- For an entity implementing `Persistable`, the infrastructure can delegate the decision to `isNew()`.

The options are described at [Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html).

Therefore, if an object has a non-null ID yet is still detected as new, before concluding there is a bug, check whether it has a version or implements `Persistable`.

Specific rules still need to be read per module. For example, Spring Data JPA prioritizes a non-primitive version property; a primitive version is not used to detect newness under the same convention as other modules. This difference is explained in the [Spring Data JPA state detection strategy](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html).

Business annotations or fields such as `createdAt`, `status = DRAFT`, or `wasSaved` do not automatically play a state detection role without a corresponding integration mechanism.

Similarly, an object returned from a derived query, Query by Example, or a page of results usually has an ID provided by mapping, but the query method type is not a newness detection criterion.

## 12. Preserving the Correct Identifier Across Creation and Copy Paths

In real-world applications, bugs often appear outside the repository:

| Path | Error That Can Occur |
| --- | --- |
| Creation DTO to entity | Assigning `Long` to `0` instead of `null` |
| Update DTO to entity | Dropping the ID so the object is treated as new |
| Copy factory | Keeping the old ID when the actual goal is creating another entity |
| Wither or immutable mapper | Forgetting to carry over the assigned ID |
| Data import | Assigning source IDs while still relying on the null-ID rule to insert |
| Continuing to use the old object after save | The old object still has a `null` ID, so the next save is treated as new again |

Do not reset the ID to null as a way to force an update to become an insert without clarifying the business intent. That operation can create a different entity instead of modifying the current one.

If the business logic genuinely needs cloning, have an explicit factory or clone flow: choose which properties to copy, assign a new identifier per policy, and handle related associations.

For an update API, distinguish the identifier of the object being edited from the mutable data. Do not let request mapping accidentally lose or alter the identifier and leave the repository inferring a different intent.

For auditing, whether a record is created or updated can also affect creator, modifier, and timestamp fields. When encountering unexpected audit data, inspect both state detection and the specific auditing mechanism, not just timestamp assignment logic in the service.

## 13. Diagnosis Approach and Verification Plan

When a save takes an unexpected branch, inspect in order:

1. Identify which module the repository or template belongs to.
2. Identify which identifier property the metadata actually uses.
3. Check the declared type: `Long` or `long`, `String` or `UUID`.
4. Record the ID value right before the save operation.
5. Check version, `Persistable`, or custom metadata.
6. Verify the data on the returned instance after saving.
7. Observe the save operation and stored data via the actual API.

Do not diagnose merely by saying "I just `new`ed the object." Also do not assume the ID in the request matches the ID of the final instance passed to the repository.

The table below is a verification plan for learners, not test results included with the article:

| Scenario | Outcome to Confirm |
| --- | --- |
| `Long` ID is null, ID-only strategy | Treated as new |
| `Long` ID equals 0, ID-only strategy | Treated as not new |
| `long` ID equals 0 | Treated as new per primitive rule |
| Empty `String` ID | Not treated as null |
| UUID assigned in factory | Not new under plain ID check |
| Object reconstructed with existing ID | New Java allocation does not change classification |
| Successful save with generated key | Returned instance has the key and is no longer new by ID |
| Record deleted after loading | ID does not automatically change to reflect the missing record |
| Checking `existsById` before save | Does not automatically fix candidate classification |
| Adding version or `Persistable` | Re-identify which strategy is actually in effect |

A test that re-implements the `id == null` formula only tests the test code's formula. To verify application behavior, use the metadata or save path of the actual module.

For integration tests, verify before/after IDs, persisted data, and the expected failure type if a record does not exist or a key collides. Avoid merely asserting that the `save` method was called.

## 14. Practice Exercise: Two Ways to Assign Identifiers

Design two independent models:

1. `CatalogItem` using a nullable `Long`, with keys assigned by the database.
2. `ExternalOrder` using a `String` code assigned upfront in the application.

For each model, describe:

- The ID value before the first save.
- The detection result if only the ID is checked.
- The save API suited to create-new or update intent.
- The value and instance to continue using after saving.
- Expected behavior when the ID collides or the record being updated has been deleted.

Specifically for `ExternalOrder`, clearly resolve the gap between "already has a code" and "already persisted." Choose an appropriate state mechanism or module save operation, rather than replacing the ID with an empty string or adding an `existsById` call and assuming the issue is solved.