# Distinguishing a New Entity from a Persisted Entity

## 1. Two Easily Confused Questions

Before saving an entity, Spring Data needs to know whether to treat that object as **new** or **no longer new**. This decision is called *entity state detection*, often represented by the question `isNew(entity)`.

However, there are two different questions:

1. **According to the current state and metadata, does the framework consider the entity new?**
2. **At this moment, does the datastore actually contain the corresponding record?**

The first question is usually answered using the ID, version, or a strategy provided by the entity/module. The second question relates to the actual state in the datastore and may require a read operation.

An entity having an ID does not by itself prove that the record exists. Nor does an entity read earlier prove that the record still exists after another transaction deletes it.

In **SPRING_DATA_COMMONS**, this distinction helps you properly understand the repository abstraction, the `save` flow, domain metadata, and the limits of shared rules. Storage modules apply the classification result in their own way; there is no rule that every `save` is the same kind of write command.

## 2. "New" Is a State with Respect to Persistence

### 2.1. A New Java Object Is Not Necessarily a New Entity According to the Framework

The `new` operator only creates a Java instance:

```java
Customer customer = new Customer(101L, "an@example.com");
```

If the active strategy only checks the ID and treats a non-null ID as not new, the object above is classified as not new right from the start. That is consistent with the classification rule even though the application has never saved this object.

Conversely, two different Java objects can represent the same stored entity:

```text
C1: id = 101L, email = "an@example.com"
C2: id = 101L, email = "an.new@example.com"
```

They may be two snapshots of the same customer. Comparing references with `C1 == C2` does not help determine whether to insert or update.

### 2.2. An Entity Classified as Not New Does Not Necessarily Exist

An object may carry an ID because:

- It was read from the datastore.
- It is the result of a previous save.
- The application assigned the ID itself before saving.
- The client sent the ID in the request.
- A builder or mapper assigned the ID when constructing the object.

These sources do not carry the same level of guarantee regarding record existence. Metadata-based state detection does not automatically distinguish all of that history.

### 2.3. Using the Term "Persisted" Conditionally

At the application layer, you may know an entity has been persisted because you received the result of a successful save operation in a committed transaction. At the state detection layer, "not new" is usually just the result of a state-checking rule.

In this article:

- **New:** the current strategy returns a new result.
- **Not new:** the current strategy returns a not-new result.
- **Persisted (already saved):** there is information about an actual save operation or read, not merely inferred from the ID value.

This distinction helps avoid writing code that treats `isNew() == false` as an existence check or a confirmation that a transaction has completed.

## 3. Where Does State Detection Sit in the Repository Flow?

A conceptual model:

```mermaid
flowchart TD
    A[Application calls save with an entity] --> B[EntityInformation or module strategy]
    B --> C[Classify as new or not new]
    C --> D[Module chooses the appropriate write path]
    D --> E[Datastore checks constraints and executes operation]
    E --> F[Repository returns resulting entity]
```

In the repository infrastructure, the `EntityInformation` abstraction has an operation to determine whether an entity is new. Persistent entity metadata and related strategies can participate in making that decision. How these components are created or customized depends on the module.

An application repository extending `CrudRepository` does not thereby expose a public `isNew(entity)` method. This is usually the responsibility of the underlying infrastructure, not a query that you invoke across every repository.

The key point is that the classification step may only read object state in memory. You should not imagine that every call to `save` starts with `existsById` before choosing the write operation.

This also does not assert that `save` as a whole never reads the database. A specific module, provider, or write operation may perform additional work; the `isNew` decision alone is not synonymous with an existence query.

## 4. Basic Strategy: Checking the Identifier

### 4.1. Rules When There Is No Version or Alternative Strategy

With a standard ID-checking strategy, an entity is considered new when:

- A reference-type identifier has the value `null`.
- A primitive numeric identifier has the value `0`.

When the value differs from the conditions above, the entity is considered not new.

The following table assumes the module applies this ID rule, the entity does not have a prioritized version, and does not use `Persistable` or a custom strategy:

| ID Type | Value | Classification |
|---|---|---|
| `Long` | `null` | New |
| `Long` | `101L` | Not new |
| `Long` | `0L` | Not new because the wrapper is still non-null |
| `long` | `0L` | New according to the primitive numeric rule |
| `long` | `101L` | Not new |
| `String` | `null` | New |
| `String` | `""` | Not new under a plain null check |
| `UUID` | A generated UUID | Not new |

Identifier validity rules in the datastore still apply. For instance, an empty string being classified as not new does not mean the datastore allows using it as a key.

### 4.2. Why Do Wrapper IDs Usually Express Initial State More Clearly?

```java
private Long id;
```

`null` clearly expresses that the entity does not yet have an identifier. Meanwhile:

```java
private long id;
```

always has a numeric value, initially `0` in Java. The strategy needs to understand which value signals that no ID is present yet.

Choosing `Long` can make the model easier to read when the datastore assigns the ID after insert. However, choosing this type does not automatically create a sequence, identity column, or ID generator. **ID detection and ID generation are two distinct responsibilities.**

### 4.3. Do Not Apply the ID Rule Outside Its Assumptions

If there is a version, `Persistable`, or custom `EntityInformation`, the ID may not be the sole deciding factor. Seeing a non-null ID and immediately concluding the entity is not new is a reading that overlooks metadata.

## 5. Simple Entity Example with a Datastore-Assigned ID

### 5.1. Illustrative Domain

```java
package com.example.customers;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

public class Customer {

    @Id
    private Long id;

    private String email;

    @PersistenceCreator
    public Customer(Long id, String email) {
        this.id = id;
        changeEmail(email);
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public void changeEmail(String email) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("email must not be blank");
        }
        this.email = email;
    }
}
```

This is an example using Spring Data annotations for a module that supports the corresponding mapping. The application needs to configure the datastore, creator parameter name metadata, and an appropriate ID assignment mechanism. Do not copy this class verbatim and assume it is a fully configured JPA entity.

The repository uses the common abstraction:

```java
package com.example.customers;

import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

The interface needs a concrete storage module to create the implementation. Commons does not provide a database or decide the ID generation type for this repository on its own.

### 5.2. Normal Creation Flow

```java
Customer draft = new Customer(null, "an@example.com");
Customer saved = customerRepository.save(draft);
```

In the simple model under consideration:

1. Draft has a `null` ID.
2. The ID strategy classifies draft as new.
3. The module executes the corresponding write path.
4. If the datastore and module are configured to generate/return an ID, the save result contains the identifier.
5. The application continues using `saved`.

You must keep the entity returned by `save`. The module may replace the instance or populate state into a copy, especially with immutable entities.

Do not rely on the assumption that the input object is always mutated in place. This directly affects the next classification if the old variable still holds a `null` ID.

### 5.3. Read-Then-Modify Flow

```java
Customer current = customerRepository.findById(101L)
        .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

current.changeEmail("an.new@example.com");
Customer saved = customerRepository.save(current);
```

A loaded entity typically has an ID and appropriate state metadata. The subsequent save classifies it according to those values.

The snippet illustrates preserving the loaded entity and metadata. It does not by itself guarantee protection against all concurrent writes; transactions and optimistic locking need to be designed per module if business requirements demand it.

## 6. When Version Takes Precedence Over ID

### 6.1. Version as a State Signal

In Commons metadata strategies that support version checking, the version property takes precedence when present. With a reference-type version, `null` can indicate a new entity; a non-null value indicates not new. If no suitable version is present, the strategy falls back to checking the ID.

Example of an entity with an application-assigned ID:

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;

public class VersionedCustomer {

    @Id
    private UUID id;

    @Version
    private Long version;

    private String email;

    public VersionedCustomer(UUID id, Long version, String email) {
        this.id = id;
        this.version = version;
        this.email = email;
    }

    public UUID getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getEmail() {
        return email;
    }
}
```

An object created as follows has a non-null ID but a `null` version:

```java
VersionedCustomer draft = new VersionedCustomer(
        UUID.randomUUID(), null, "an@example.com");
```

If the module applies the corresponding version-first strategy, draft is considered new. This is a clear example of why you cannot look only at the ID.

### 6.2. Distinguishing Wrapper and Primitive

With a Commons strategy that uses a primitive numeric version, the value `0` can be used to identify a new entity. With a wrapper version such as `Long`, the check is for `null`; a non-null value `0L` is not equivalent to `null`.

| Applicable Metadata | ID | Version | Classification Under the Described Strategy |
|---|---|---|---|
| `@Version Long` | Non-null | `null` | New |
| `@Version Long` | Non-null | `0L` | Not new |
| `@Version Long` | Non-null | `4L` | Not new |
| `@Version Long` | `null` | `4L` | May be classified as not new even though the ID state is invalid for the subsequent operation |
| Primitive numeric version | Non-null | `0` | New if the module uses this primitive rule |

The row with a `null` ID but non-null version shows that state detection is not a complete validation suite. A classification result can lead to an error in the subsequent write step.

### 6.3. JPA Has an Important Difference

Spring Data JPA typically prioritizes a **non-primitive** version property when determining state. A primitive version is not suitable as a newness signal in that way, because the value `0` can be a valid initial version in JPA. When there is no suitable reference version, it falls back to checking the identifier.

Therefore, do not take a Commons strategy's primitive version rule and apply it unchanged to a JPA repository.

Mapping annotations must also match the module: for example, a JPA entity uses the corresponding JPA metadata such as `jakarta.persistence.Id` and `jakarta.persistence.Version`, rather than assuming identically named Commons annotations serve as JPA configuration.

### 6.4. Do Not Mutate Version to Force an Operation

Version also serves optimistic locking in modules that support it. Manually setting version to `null` to force an entity to be treated as new can corrupt concurrency information or choose the wrong write path.

If the application receives an update DTO that does not carry a version, constructing a new entity with a `null` version can cause it to be treated as new even though the ID is already present. Design the update flow to preserve the necessary metadata, or load the existing entity and apply changes according to business requirements.

## 7. Entity Self-Determination via `Persistable`

### 7.1. When Inferring from ID Is Not Enough

A typical case is when the identifier is assigned by the application at creation time. The ID is non-null, yet the entity has not been saved. In modules that support this mechanism, the entity can implement `Persistable` to provide the `isNew()` result.

Two key methods of the contract, written concisely for illustration:

```java
ID getId();
boolean isNew();
```

When the module's infrastructure delegates to `Persistable.isNew()`, the entity itself supplies the new/not-new result. This is a different strategy, not the framework still checking the ID anyway and ignoring the value you return.

If you implement `isNew()` simply as `id == null`, an entity with a pre-assigned ID still runs into the exact original problem.

### 7.2. The New Flag Must Be Managed Across the Lifecycle

A design can use an in-memory flag indicating it has not yet been saved. But to be correct, it must fully address:

- A newly created entity must have the appropriate flag.
- An entity loaded from the datastore must be marked as not new.
- After a save operation, the state must transition at the right time according to the module's lifecycle.
- If a rollback occurs, an in-memory flag must not be mistaken for proof that data was committed.
- When creating an immutable copy or reconstructing from a DTO, the flag must not accidentally revert to the wrong default value.

Specific callbacks and extension points differ across modules. There is no single Commons callback annotation that handles the entire lifecycle for every datastore.

If property access is used, properties serving `Persistable` may be detected as mapped properties. You must exclude this supporting state from persistence using the module's appropriate transient mechanism; do not accidentally persist the flag or `isNew` property as business data.

### 7.3. This Is a Mechanism Requiring Responsibility, Not a Trick to Force Insert

Always returning `true` can send every save down the path meant for new entities. Always returning `false` can cause the very first creation to be handled as a not-new entity. Neither accurately expresses the lifecycle.

Only use a self-managed strategy when there is a clear lifecycle convention and a way to verify it in the actual module.

## 8. The Classification Result Does Not Determine a Single Common SQL Statement

### 8.1. Example with a Typical JPA Repository

A typical JPA implementation uses the `isNew` result to choose between `EntityManager.persist` and `EntityManager.merge`.

Do not equate these two calls with "guaranteed to immediately emit a single INSERT statement" and "guaranteed to immediately emit a single UPDATE statement." The persistence provider also handles the persistence context, cascades, flushing, and entity state.

In particular, calling `merge` is not an API that confirms a record previously existed. Behavior when data no longer exists also depends on the provider, metadata, and locking mechanism.

### 8.2. Other Datastores Have Different Semantics

Another module may choose an insert/update path, document replacement, upsert, or an aggregate save process. How a not-new entity with a missing record is handled is not uniform across all repositories.

Therefore, in the Commons module, it is best to keep two layers of knowledge separate:

| Responsibility Layer | Question |
|---|---|
| State classification | Is the entity currently considered new or not? |
| Module write execution | From that result, what operation is executed and how are conflicts handled? |

Do not infer that any arbitrary repository has upsert semantics just because it has a method named `save`. Likewise, do not infer that every not-new entity with a missing record will produce the same exception.

### 8.3. Custom Infrastructure Strategies Are Possible

Some modules allow customizing `EntityInformation` or the repository factory to change how metadata and state detection are provided. This is an infrastructure extension point, not a universal configuration method identical across all stores.

For most applications, you should first understand the ID/version rules and `Persistable` that the module uses. There is no need to replace the factory just to account for a non-null ID produced by a DTO mapper.

## 9. Why Doesn't `existsById` Solve the Whole Problem?

### 9.1. An Existence Result Does Not Automatically Fix Object State

```java
boolean exists = customerRepository.existsById(101L);
Customer candidate = new Customer(null, "an@example.com");
```

Even though `exists` is `true`, candidate still has a `null` ID. The next `save(candidate)` call is still classified based on candidate and its metadata, unless the application applies other logic.

The `exists` variable does not automatically become part of the state detection strategy.

### 9.2. Reading First and Writing Later Has a Concurrency Gap

One thread can check that a record exists, and then another thread deletes or modifies the record before the write operation occurs. The reverse can also happen: checking that it does not exist, and then another transaction creates a record with the same key.

Thus, the "`existsById` then `save`" pattern does not by itself create an atomic guarantee. It must be combined with datastore constraints, transactions, locking, or specific write APIs if business requirements demand it.

For example, a unique email requirement needs to be protected by an appropriate constraint in the datastore; a pre-check query is not enough to prevent two concurrent creation requests.

### 9.3. Choosing the API Based on Business Intent

| Intent | Design Approach to Consider |
|---|---|
| Create new | Create a new domain object with the appropriate ID/state policy; handle key conflicts |
| Update existing entity only | Read/check per business rules and use a write mechanism that ensures the required semantics |
| Upsert | Choose an API/module that genuinely supports those semantics |
| Prevent overwriting stale snapshots | Use a version or corresponding concurrency mechanism |

`save` is a useful abstraction, but the application still must clearly define create/update intent and expected outcomes when data changes concurrently.

## 10. Lifecycles That Can Distort State Signals

### 10.1. Update DTO Turned into a New Entity

Suppose a request has an ID and email but no version. The mapper creates a `VersionedCustomer` with a non-null ID and a `null` version.

If the strategy prioritizes version, the entity may be treated as new. The issue is not that the framework fails to see the ID; it is applying the exact version signal provided by the model.

You need to inspect how the request is converted into the domain object and the concurrency policy. Do not just tweak the ID annotation and hope the update flow fixes itself.

### 10.2. A Builder Generating IDs Removes the Newness Signal

A builder might automatically generate a UUID for every object. If the entity has no version or alternative strategy and the module uses the ID rule, the newly created object is already treated as not new.

An application-assigned ID is a valid design, but it must be paired with appropriate state detection. Do not confuse "unique ID" with "the framework automatically knows it has not been saved."

### 10.3. Discarding the Result of `save` with Immutable Entities

```java
customerRepository.save(draft);
customerRepository.save(draft);
```

If the first call returns a copy with an ID while draft still has a `null` ID, the second call may continue to be classified as new. Depending on the datastore, the result could be an extra record, a constraint error, or other behavior.

The correct flow must pass along the latest state:

```java
Customer saved = customerRepository.save(draft);
```

With immutable entities, subsequent updates must also be derived from `saved`, not from the old draft.

### 10.4. Rollback Does Not Automatically Clear an In-Memory ID

Depending on the ID generation mechanism and module, the entity may have already received an ID before the transaction commits. If the transaction rolls back, the object in memory may still carry an identifier that does not correspond to any committed record.

From then on, the next classification may be not new, even though no record exists. Do not use this local signal as a substitute for transaction completion state.

### 10.5. A Loaded Entity Can Become a Stale Snapshot

An entity loaded with a complete ID and version is not new according to metadata. If another transaction modifies or deletes the record afterward, the object still retains the old values.

State detection answers how to classify the object. Optimistic locking and datastore operation results are what help detect the relevant conflicts. These are two related responsibilities, not substitutes for each other.

## 11. Relationship with Other Commons Abstractions

### 11.1. Derived Queries Do Not Determine the State of Arbitrary Objects

A query like `findByEmail` can return an entity with an ID/version mapped from the datastore. However, the framework does not use that query method name to classify another object you instantiate later.

State detection still relies on the entity passed into the write operation itself and the module's strategy.

### 11.2. Projections Do Not Automatically Carry Enough Metadata to Update

A projection that only has an email or display name may not contain an ID/version. Converting it into an entity and calling `save` does not automatically restore missing metadata.

If an update is needed, clearly determine where the ID, version, and state come from. A projection is a read contract, not automatically a complete entity ready to be saved back.

### 11.3. Query by Example Is Not State Detection

The probe in Query by Example is used to describe matching criteria. It may have many `null` properties for search purposes.

Do not interpret a probe with a `null` ID as an entity that needs to be inserted. The two abstractions use objects for two different goals.

### 11.4. Auditing and Timestamps Do Not Replace Version or ID

Having a value in `createdAt` does not automatically make an entity not new, unless the application actively builds a strategy based on it. Similarly, a `null` timestamp is not a universal newness signal across all repositories.

Default state detection should not be inferred from business property names. Inspect the ID/version metadata, `Persistable`, and the strategy actually in effect.

## 12. How to Diagnose an Entity Classified Differently Than Expected

Follow these steps in order to avoid fixing the wrong layer:

1. **Identify the module creating the repository.** JPA, another relational module, or a document datastore may have different write semantics.
2. **Identify the state detection strategy.** Does the entity implement `Persistable`? Does the infrastructure customize `EntityInformation`?
3. **Inspect ID and version metadata.** Which package are the annotations from, are the properties recognized, and are the types wrappers or primitives?
4. **Record values right before `save`.** Use the exact entity being passed in, rather than looking at another snapshot in the debugger.
5. **Trace where the object was created.** Did a constructor, builder, DTO mapper, or wither lose the ID/version/lifecycle flag?
6. **Keep the save result.** Check whether the returned entity replaced the instance or populated metadata.
7. **Cross-check with the datastore and transaction.** Distinguish classification errors from unique key violations, missing data, or version conflicts.

Common symptoms table:

| Symptom | What to Check First |
|---|---|
| Object created with `new` does not take the creation path | ID was already assigned or the `isNew` strategy returns false |
| Non-null ID is still treated as new | `null` version, `Persistable`, or custom strategy |
| Wrapper ID `0L` is not treated as new | Confusing wrapper with primitive |
| Already saved, yet still treated as new next time | Discarded save result or lifecycle flag did not transition |
| Loaded from datastore then saved again takes the wrong path | Mapper/copy lost metadata or `Persistable` flag is wrong |
| Existence/locking error despite `isNew` matching expectations | Check write semantics and actual datastore state |
| JPA does not follow the learned primitive version rule | JPA does not use primitive version as a newness signal equivalent to a wrapper |

Do not fix this by arbitrarily clearing the ID or resetting the version before every save. That alters input data without addressing the required lifecycle.

## 13. Two-Level Verification

### 13.1. Verifying the Classification Rules

Build a table for the application's actual model, including:

- `null` and non-null IDs.
- The value `0` if using numeric primitives or wrappers.
- `null` and non-null versions if present.
- The result of `Persistable.isNew()` if used.
- Newly created objects, freshly loaded objects, and objects after saving.

If testing the strategy or metadata directly, use the exact component that the module actually applies. A hand-written function that just returns `id == null` does not prove the real repository uses the same strategy.

### 13.2. Verifying Integrated Save Behavior

With an appropriate test datastore, separately verify:

1. Saving a new entity with the application's ID policy.
2. Keeping the resulting entity and confirming ID/version are returned as expected.
3. Modifying from that entity and saving again.
4. Checking the record count and business state, not just looking at a single logged statement.
5. Testing the scenario where the ID is assigned by the application before the first save.
6. If business logic requires it, testing conflicts when the record is modified/deleted between two steps.

Mock repositories can help verify that a service passes the right object and uses the returned result. They do not verify how the module chooses persist/merge, insert/update, or receives generated keys.

There is no need to assume a single common exception type across all stores. Correct criteria must align with the module contract and chosen business intent.

## 14. Case Studies

### Scenario A: UUID Generated Before Saving

An entity has no version, does not implement `Persistable`, and uses the ID strategy. The constructor generates a UUID as soon as the object is built.

**Analysis:** The ID is non-null, so it is classified as not new despite having no save history. You need to design a newness detection mechanism suited to pre-assigned IDs and the module's semantics.

### Scenario B: ID Has a Value, Wrapper Version Is Not Set

An entity has a non-null ID, `@Version Long version = null`, and the module applies a version-first strategy.

**Analysis:** The entity is considered new. This is not a contradiction with having an ID; the version is the prioritized signal.

### Scenario C: Wrapper ID Equals Zero

An entity has `Long id = 0L`, no version, and uses the standard ID strategy.

**Analysis:** The wrapper is non-null, so it is not new. Do not apply the primitive `long` rule to deduce this case.

### Scenario D: The Record Has Been Deleted

The application holds an entity with ID/version from a successful read. Later, another transaction deletes the record.

**Analysis:** The object in memory may still be classified as not new. The outcome of the next write depends on the module, locking, and datastore state; `isNew` does not query on its own to detect the deletion.

### Scenario E: `existsById` Returns True but the Entity Has a Null ID

The application checks that ID `101L` exists, then creates another candidate with a `null` ID and calls `save`.

**Analysis:** The `existsById` result does not automatically attach an ID to the candidate. The ID strategy still treats the candidate as new.

### Scenario F: Saving an Immutable Entity but Keeping the Draft

The repository returns a copy with an ID, while the code keeps calling `save` with the null-ID draft.

**Analysis:** The draft still carries the newness signal. You must pass the resulting entity into subsequent steps, while also preserving version/lifecycle flags if present.

## 15. Key Takeaways

- "New entity according to the framework" and "record already exists" are two different questions.
- `new` in Java does not determine persistence state; the entity's values and metadata determine what the active strategy decides.
- The standard ID rule treats reference `null` or numeric primitive `0` as new; numeric wrapper `0` is still non-null.
- Version can take precedence, but you must distinguish Commons rules from how modules like JPA use version.
- `Persistable` lets an entity supply the `isNew` result, accompanied by the responsibility of managing its lifecycle.
- `save` does not share identical insert/update/upsert semantics across all datastores.
- Always use the entity returned by the save operation to retain the latest ID, version, and snapshot.
- Existence checks, transactions, and optimistic locking address questions that local state detection does not solve on its own.