# merge and the Difference Between the Passed-In Object and the Managed Result

In Hibernate/JPA, `merge()` is one of the most easily misunderstood APIs of the entity lifecycle. Many people see the snippet:

~~~java
entityManager.merge(customer);
~~~

and conclude that `customer` has been "reattached" to the `EntityManager` and that Hibernate will track all subsequent modifications on that exact variable. **That conclusion is incorrect for a detached entity.**

The core meaning of `merge()` is: **copy persistent state from the source object into a corresponding managed object in the persistence context, and then return that managed object**. The object passed in **does not itself become managed** simply because `merge()` was called on it.

The difference between **the passed-in object** and **the returned object** directly affects data updates, optimistic locking, cascades, transactions, relationships, and repository usage. This lesson presents the complete operation flow, specific scenarios, and how to avoid unintended data overwrites.

## 1. Reviewing Entity States

A JPA entity can go through the following states:

| State | Meaning | Does Hibernate Track Changes? |
| --- | --- | --- |
| **New/transient** | Newly created Java object without a managed persistent identity | Not yet |
| **Managed/persistent** | Object present in the current `EntityManager`'s persistence context | Yes, per mapping and dirty checking mechanics |
| **Detached** | Previously belonged to a persistence context, but is no longer managed there | No, with respect to the detached context |
| **Removed** | Object marked for deletion within the persistence context | In the process of deletion at flush/commit |

An object having `id != null` **is not enough to prove** it is managed. The ID is only part of persistent identity; managed state also depends on **a specific persistence context**.

Example:

~~~java
Customer customer = entityManager.find(Customer.class, 42L);
// customer is managed in the current EntityManager.

entityManager.detach(customer);
// customer still has id, name, version..., but is now detached.

customer.setName("Renamed outside context");
// Hibernate does not automatically track this modification through the detached context.
~~~

You can use `entityManager.contains(customer)` to check whether an object is currently managed **by this EntityManager**:

~~~java
boolean isManaged = entityManager.contains(customer);
~~~

`contains()` does not answer whether a corresponding row exists in the database; it answers a question about **the Java object and the current persistence context**.

### 1.1. Why Do Detached Objects Commonly Occur?

Detached state is not an abnormal error. It arises naturally when:

- A transaction/persistence context ends and the entity is retained for later use.
- The `EntityManager` is closed.
- `entityManager.detach(entity)` or `entityManager.clear()` is called.
- An entity is sent through the UI layer, across a request, and brought back in another request.
- An object is deserialized or reconstructed from an external source carrying an identity corresponding to an existing record.

It is essential to distinguish **an existing Java object** from **an object currently managed by Hibernate in the current context**.

## 2. What Does merge() Actually Do?

Standard JPA method:

~~~java
<T> T EntityManager.merge(T entity);
~~~

When passing a detached entity into `merge()`, JPA/Hibernate conceptually:

1. Determines the entity type and persistent identity of the source object.
2. Finds a **corresponding managed object** in the persistence context; if not present, it may need to load from the database or create an appropriate managed instance.
3. Copies allowed persistent state from the source object onto the managed instance.
4. Processes associations configured with cascade `MERGE`/`ALL` per JPA rules.
5. Returns the managed instance.
6. Synchronizes changes of the managed instance to the database at flush/commit within a valid transaction.

**Not all of these steps amount to an immediate UPDATE at the `merge()` call.** Hibernate may need a SELECT, may reuse an already-managed object, and may defer SQL UPDATE until flush. If persistent state has not changed, there might not even be an UPDATE.

~~~mermaid
flowchart TD
    A["detachedCustomer<br/>source object, unmanaged"] -->|"em.merge(detachedCustomer)"| B{"Managed instance<br/>already in context?"}
    B -->|"Yes"| C["Retrieve existing managed instance"]
    B -->|"No"| D["Load/create appropriate managed instance"]
    D --> C
    C -->|"Copy persistent state"| E["managedCustomer<br/>resulting object"]
    E -->|"dirty checking + flush/commit"| F[("Database")]
    A -. "Remains detached, not reattached" .-> A
~~~

### 2.1. Passed-In Object vs. Returned Result

For a typical detached entity:

~~~java
Customer managedCustomer = entityManager.merge(detachedCustomer);
~~~

we have:

- `detachedCustomer`: the **source of state**, which continues to be a detached object.
- `managedCustomer`: the corresponding **managed object** returned by `merge()`.
- The two variables typically reference **two different Java objects**.
- Hibernate tracks modifications on `managedCustomer`, **not** subsequent modifications on `detachedCustomer`.
- Both objects can have the same persistent identity (same ID and entity type), while having different **Java object identities** (memory references).

This is why you should **always use the return value** when you genuinely need to continue working with the managed entity after merge.

## 3. Complete Example with Customer

Suppose table `customers` has `id`, `name`, `email`, and `version`. Entity:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String name;

    @Column(nullable = false, length = 200)
    private String email;

    @Version
    private long version;

    protected Customer() {
        // Constructor for JPA.
    }

    public Customer(String name, String email) {
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String value) {
        this.name = value;
    }

    public void changeEmail(String value) {
        this.email = value;
    }
}
~~~

The following snippets assume `EntityManager em` is open, has a valid transaction, and the schema matches the mapping.

### 3.1. Creating an Entity and Detaching It

~~~java
Customer original = new Customer(
    "An",
    "an@example.test"
);

em.persist(original);
em.flush();          // Record is synchronized to the DB.
Long id = original.getId();

System.out.println(em.contains(original)); // true

em.detach(original);

System.out.println(em.contains(original)); // false
~~~

`original` is still a Java object with an ID, name, and email. However, it is no longer tracked by Hibernate in the current persistence context.

The following modification occurs **only on the detached object**:

~~~java
original.rename("An Nguyen");
~~~

Without another appropriate save operation, this change alone **does not automatically generate an UPDATE** in the detached context.

### 3.2. Merging and Checking Object Identity

~~~java
Customer merged = em.merge(original);

System.out.println(em.contains(original)); // false
System.out.println(em.contains(merged));   // true

System.out.println(original == merged);    // false when original is detached
System.out.println(original.getId().equals(merged.getId())); // true
~~~

At this point, `original` and `merged` can have the same copied persistent data, yet they are not the same object.

If modified further:

~~~java
original.rename("Name modified only on detached");
merged.changeEmail("new-an@example.test");

em.flush();
~~~

Hibernate tracks `merged`. Therefore, the new email on `merged` is managed state; meanwhile, the extra name change on `original` **after the merge** is not automatically copied over to `merged`.

If you need the latest name from `original`, you must perform an intentional operation to bring that change into managed state, such as updating `merged` or re-merging under appropriate conditions. The cleaner approach is usually to **stop modifying the detached object after merge and use only the managed result**.

### 3.3. Why Call flush to Observe?

In JPA, `merge()` does not guarantee a SQL UPDATE executes right at the call line. Hibernate can write at flush, before certain queries, or at commit. This depends on entity state, flush mode, and transaction.

~~~java
Customer managed = em.merge(original);

// The managed object already has the copied state.
System.out.println(managed.getName());

// SQL can be sent here:
em.flush();
~~~

Do not conclude merge is broken just because you do not see SQL immediately. Nor should you conclude the database is durably updated merely because you called `flush()`: **committing the transaction** determines whether changes are confirmed after the transaction.

## 4. When the EntityManager Already Holds a Managed Instance with the Same ID

A persistence context should have only **one managed entity instance for a given persistent identity** at a time. Suppose:

~~~java
Customer managed = em.find(Customer.class, customerId);
Customer detached = loadDetachedCopyFromPreviousRequest();

Customer result = em.merge(detached);
~~~

Here `loadDetachedCopyFromPreviousRequest()` is an illustrative method returning a detached object representing the same record.

If `managed` already exists in the persistence context for the same identity, `merge()` copies the state of `detached` onto that managed instance and returns the managed reference:

~~~java
System.out.println(result == managed); // Usually true.
System.out.println(result == detached); // No, if truly detached.
~~~

This is a dangerous scenario when the detached object carries **stale or incomplete** data:

~~~java
Customer managed = em.find(Customer.class, id);
managed.changeEmail("new@example.test");

// An old detached object still holds the previous email.
Customer result = em.merge(detachedOldCustomer);
~~~

If `email` is part of the merged persistent state, this operation can **overwrite the managed object's new email with the old value** from the detached source. `merge()` is not an algorithm that "updates only fields edited on the client"; it copies state per the mapping without knowing what "field omitted by user" means.

You must consider versions, validation, and data coordination mechanisms to prevent lost updates.

## 5. What States Can the Passed-In Object Be In?

`merge()` does not accept only detached entities. More completely:

| Source State | Conceptual Merge Behavior | Returned Object |
| --- | --- | --- |
| **Detached** | Copies state into a corresponding managed entity | Managed instance; passed-in object remains detached |
| **New/transient** | Creates a managed copy, with an insert scheduled as appropriate | Managed copy; source does not itself become managed |
| **Managed** | Source is already managed; state is tracked by context, cascade merge may run | Corresponding managed entity, typically the source itself |
| **Removed** | Not a valid state to merge as a normal entity | May throw `IllegalArgumentException` per JPA rules |

For a new entity, whether `merge()` decides to insert or load depends on ID, mapping, unsaved-value/version, and how Hibernate classifies the object. **Do not arbitrarily assign an ID and expect merge to always INSERT or always UPDATE.** In newer Hibernate releases, cases where an object is clearly identified as detached yet the database row has disappeared may raise an optimistic locking/stale state error instead of silently re-INSERTing.

### 5.1. New Entity: Prefer persist() When Creating New Records

~~~java
Customer source = new Customer(
    "Binh",
    "binh@example.test"
);

Customer managed = em.merge(source);
~~~

`managed` is the object managed by Hibernate; `source` still does not become managed. With generated IDs like IDENTITY, ID values may not be synchronized on `source` as callers expect at every step of insertion. Use the returned object whenever you need the generated ID/values of the managed copy.

If the task is simply creating a new entity:

~~~java
Customer created = new Customer(
    "Binh",
    "binh@example.test"
);

em.persist(created);
// created itself is the managed instance.
~~~

`persist()` states intent more clearly and avoids creating two variables with the same logical identity but different object identities as `merge(new entity)` does.

### 5.2. Managed Entity: Usually No Need to merge

~~~java
Customer customer = em.find(Customer.class, id);
customer.rename("New name");

// No need for em.merge(customer) just to save changes.
~~~

Inside a transaction with a managed entity, dirty checking handles persistent changes at flush/commit. Calling merge unnecessarily clutters code and can trigger unwanted cascades.

### 5.3. Removed Entity: Do Not Use merge to "Restore"

~~~java
Customer customer = em.find(Customer.class, id);
em.remove(customer);
// em.merge(customer); // Not a proper restore mechanism.
~~~

A removed entity has a different lifecycle. If business logic requires restoring a soft delete, design a dedicated restore command or matching soft-delete mechanism; do not assume `merge()` reverses `remove()`.

## 6. How Do persist() and merge() Differ?

| Criterion | `persist(entity)` | `merge(entity)` |
| --- | --- | --- |
| Primary purpose | Brings a new entity into persistence context to insert | Copies persistent state into a corresponding managed entity |
| Return value | `void` | Managed entity reference |
| Passed-in object | For new entities, this exact object becomes managed | For detached/new sources, passed-in object does not become managed |
| On a detached entity | Not the proper operation; may throw an error | Primary use case |
| On a managed entity | Not needed to continue tracking | Usually redundant |
| Immediate SQL? | No guarantee of immediate INSERT, unless required by generation/flush | No guarantee of immediate SELECT/UPDATE as callers might assume |
| Cascade | `CascadeType.PERSIST` / `ALL` | `CascadeType.MERGE` / `ALL` |
| Continuing edits | Edit the persisted object while still managed | Edit **the returned object** while still managed |

"Having an ID" does not always mean you should merge, nor does "null ID" always mean you should persist. The decision also involves ID generation, versions, entity state, business rules, and repository-layer frameworks.

### 6.1. Do Not Confuse with Legacy Hibernate Session.update()

Native Hibernate APIs have had reattachment mechanisms such as `Session.update()` in certain API generations, with different semantics from `merge()`. They should not be treated as equivalent, and availability of these APIs varies across Hibernate versions.

The safe phrasing when learning JPA is:

- `persist()`: manages the new object itself.
- `merge()`: copies state from the passed-in object into the returned managed object.
- For a managed object loaded via `find()`, usually just modify its properties inside a transaction.

## 7. Direct Confusions About Input Variable vs. Return Variable

Look at this code snippet:

~~~java
Customer detached = getCustomerFromSomewhere();

em.merge(detached);

detached.rename("Final name");

em.flush();
~~~

The change after the merge call may **not be saved**, because `detached` was not reattached. This is an easy mistake when ignoring the return value.

Instead, write:

~~~java
Customer managed = em.merge(detached);
managed.rename("Final name");

em.flush();
~~~

Or if you only need to apply changes from a DTO:

~~~java
Customer managed = em.find(Customer.class, dto.id());
managed.rename(dto.name());
managed.changeEmail(dto.email());
~~~

The second approach is usually safer and easier to control because you decide exactly which fields are permitted to change.

### 7.1. After the Transaction Ends, Does the Managed Result Stay Managed Forever?

No. `merge()` returns an object managed **within the current persistence context**.

When the context closes or the entity is detached/cleared, that returned object **also becomes detached**:

~~~java
Customer managed = em.merge(detached);
em.flush();

em.clear();

System.out.println(em.contains(managed)); // false
~~~

Thus, "use the return variable after merge" must be understood in the right scope: **use the return variable while still inside the context/transaction where it is managed**, rather than holding that object across requests and expecting Hibernate to track it forever.

## 8. What State Does merge() Copy?

`merge()` targets **persistent state** per mapping, not blindly the entire memory contents of a Java object.

Consider the entity:

~~~java
@Entity
public class Profile {

    @Id
    private Long id;

    private String displayName;

    @Transient
    private String uiMessage;

    private transient String temporaryNote;

    // Getters/setters...
}
~~~

With field access, `uiMessage` and `temporaryNote` are not part of persistent state. Merging has no responsibility to save them to the database; do not rely on merge to transfer non-persistent values from source to managed target.

Similarly, properties mapped with `updatable = false`, generated fields, or converter-backed properties have their own semantics. You cannot conclude every Java field is copied verbatim and then generates a matching UPDATE.

### 8.1. State from a Detached Entity Can Be Stale

A detached object does not stay synchronized with the database while outside the context. If kept in a web session or client and submitted minutes later, values may have been modified by another transaction.

On merge, stale values can be copied onto the managed instance. Evaluate:

- Is there a `@Version` to detect conflicts?
- Did the client send the whole entity or only editable fields?
- Will omitted fields deserialize as `null` and accidentally overwrite data?
- Are there sensitive fields the client must not be authorized to change?
- Are there relationships/cascades the client should not control?

**Merge is not an HTTP patch mechanism.** For PATCH requests or forms updating only a few properties, it is better to load the managed entity and apply validated changes against an allowlist.

### 8.2. Unloaded Lazy Attributes

A detached entity can have uninitialized lazy attributes. Under JPA semantics, the provider must respect the unfetched state of lazy attributes and must not treat them as known values to arbitrarily overwrite during merge.

That is **different** from a client building a new Java object with `null` in a field and calling merge; that `null` can be treated as real persistent state to copy. Do not equate "an unloaded lazy attribute of a JPA-provided detached entity" with "a missing field in a JSON request".

For partial updates, avoid constructing an entity from JSON and merging it straight into the database.

## 9. Cascade MERGE and Entity Graphs

For a relationship with cascade:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.MERGE
)
private List<OrderLine> lines = new ArrayList<>();
~~~

when merging `Order`, Hibernate can cascade merge to associated `OrderLine` instances. However, `cascade = MERGE` **does not change the owning side of the FK** and **does not automatically make a domain graph business-valid**.

Key points:

1. Hibernate finds/creates **managed copies** of child entities by identity.
2. State from detached children can be copied onto managed children.
3. Bidirectional relationships must still have proper owning-side mapping.
4. Collections may have differing orphan removal, ordered list, bag, or set semantics.
5. New children and existing children within the same graph must have valid identities.
6. An overly broad object graph can trigger many unexpected SELECT, INSERT, and UPDATE statements.

### 9.1. Do Not Assume the Source Graph Becomes Managed

Example:

~~~java
Order detachedOrder = loadDetachedOrder();

Order managedOrder = em.merge(detachedOrder);
~~~

If merge cascades, elements inside `managedOrder.getLines()` are managed references or corresponding values managed by Hibernate. Objects inside `detachedOrder.getLines()` **do not automatically get "reattached"** as managed just by cascade merge.

Therefore, after merge, do not keep modifying `detachedOrder` or its detached children expecting SQL to appear automatically.

### 9.2. Collection Missing Elements: Can Trigger Child Deletion

A major danger when combining:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

If an application constructs a detached Order with an incomplete collection and merges it, the copied collection state can be interpreted as removing children no longer present in the collection. With orphan removal, this **can delete children** that the client never asked to delete.

Do not let a client send a JSON payload missing `lines`, map it to an entity with an empty collection, and merge the whole aggregate. Load the managed Order, verify permissions, and invoke business methods like `addLine()`, `changeQuantity()`, `removeLine()` matching **explicit commands**.

### 9.3. Duplicate Identities in Detached Copies

A graph can contain two distinct detached Java objects sharing the same persistent identity (for example, two `Customer` objects with the same ID placed in two branches). Hibernate has mechanisms for handling **multiple representations of the same entity** during merge, which may detect and throw errors or handle them depending on configuration and version.

Do not count on Hibernate to always guess which object is right when two copies carry conflicting state. Keep a single consistent identity in the domain graph or update via a loaded managed reference.

## 10. @Version and Optimistic Locking During merge

If an entity has:

~~~java
@Version
private long version;
~~~

Hibernate can compare the version of the detached source against the entity/database state to detect concurrent transactions. Scenario:

1. Transaction A loads Customer version 3, then detaches object A.
2. Transaction B loads the same Customer version 3, changes email, and commits, incrementing version to 4.
3. Transaction A calls `merge(detachedA)` with version 3.
4. Hibernate can detect the version mismatch and raise `OptimisticLockException` or a corresponding Hibernate exception, at merge, flush, or commit depending on the case.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    A->>DB: Read Customer version=3
    B->>DB: Read Customer version=3
    B->>DB: UPDATE ... WHERE version=3
    DB-->>B: Success, version=4
    A->>DB: Merge/flush state version=3
    DB-->>A: Version conflict
~~~

`@Version` helps prevent some forms of **lost update**, yet does not replace authorization, validation, and user intent checks. When encountering an optimistic lock conflict, the application should roll back the transaction, surface conflict details, and decide how to retry/merge data per business rules; do not automatically drop the version or overwrite newer data.

### 10.1. Merge Does Not Guarantee "Last Write Wins" or "Auto-Resolve Conflicts"

Without `@Version`, merging stale data onto a managed instance can overwrite someone else's changes on commit. With `@Version`, Hibernate has a conflict detection mechanism, but **does not know which field matters more** or which version is "correct" for business needs.

### 10.2. Conflicts Can Be Detected Late

An error may appear only at `flush()` or transaction commit, not necessarily right at `merge()`. Therefore:

~~~java
Customer managed = em.merge(detached);
// Seeing no error here does not guarantee the transaction will commit successfully.
~~~

The application must handle exceptions and transaction boundaries properly. In Spring, JPA exceptions are typically translated into appropriate data/optimistic locking exceptions at the repository or transaction manager layer.

## 11. In Spring Data JPA: repository.save() Can Call merge

Spring Data JPA provides:

~~~java
Customer saved = customerRepository.save(customer);
~~~

Many developers call `save()` and then keep modifying `customer`, thinking the repository "reattached" the object. This can be the exact same bug as ignoring the return value of `EntityManager.merge()`.

Conceptually, Spring Data JPA typically decides:

- If the entity is considered **new**, call `EntityManager.persist()`.
- If the entity is considered **existing**, call `EntityManager.merge()`.

How "new" is determined depends on ID mapping, version, `Persistable` implementation, and Spring Data configuration/version. **Do not infer that `save()` is always INSERT or always UPDATE solely from the method name.**

### 11.1. Why Use the Return Value of save()?

~~~java
Customer saved = customerRepository.save(customer);
~~~

If the repository calls merge, `saved` is the managed instance returned in the associated context; `customer` may remain detached. Thus, when you need updated values or generated IDs, use `saved` instead of assuming both variables point to the same object.

However, in Spring, the transaction/persistence context may already end right after a repository call if there is no enclosing service transaction. In that case, `saved` can also become detached in the calling code. **Keeping the returned reference does not extend its managed lifetime.**

### 11.2. Safe Service Pattern: Load and Update Selectively

Instead of:

~~~java
@Transactional
public Customer updateFromRequest(Customer payload) {
    return customerRepository.save(payload);
}
~~~

consider a DTO allowing only authorized fields to change:

~~~java
public record UpdateCustomerRequest(
    String name,
    String email
) {}
~~~

~~~java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public void updateCustomer(Long customerId,
                               UpdateCustomerRequest request) {
        Customer customer = customerRepository.findById(customerId)
            .orElseThrow(() ->
                new IllegalArgumentException("Customer not found"));

        customer.rename(request.name());
        customer.changeEmail(request.email());

        // customer is managed; dirty checking will handle changes.
    }
}
~~~

This clearly separates **HTTP request DTO** from **persistent entity**, making validation, field-edit permissions, and transaction behavior easy to verify. You do not necessarily need to call `save()` on an already-managed entity inside the same transaction for dirty checking to work.

## 12. merge() and Detached State Created by APIs/Clients

A classic mistake:

~~~java
// Controller receives JSON:
Customer customerFromJson = objectMapper.readValue(
    body,
    Customer.class
);

// Then service calls:
em.merge(customerFromJson);
~~~

An object constructed from JSON **is not necessarily** a valid detached entity in the sense of having once been managed by Hibernate. It may just be a brand-new object carrying a client-supplied ID, missing version, missing fields, and empty collections.

Risks:

- Client supplies arbitrary IDs to modify unauthorized rows.
- Omitted fields are treated as `null` and overwrite existing data.
- Relationships to other entities are changed unintentionally.
- Cascade MERGE traverses a client-controlled object graph.
- Missing version weakens conflict detection.
- Entities with generated fields or internal invariants are overwritten improperly.

Therefore, do not equate "JSON with an id" with "a detached entity safe to merge". Using request DTOs, service validation, authorization, and applying changes onto a managed entity is usually much easier to secure.

### 12.1. PUT and PATCH Examples

With `PUT`, an API may intentionally replace an entire client-managed representation. Still, that **does not mean** the representation contains every persistent field of the entity. The server still owns fields like `createdAt`, `internalStatus`, `ownerId`, `version`, and audit values.

With `PATCH`, only a subset of fields is sent. Calling `merge()` on an object holding only a few fields easily loses data on omitted fields. For PATCH, you should almost always load the managed entity and update only the specified fields explicitly.

## 13. Complete Transaction Flow with a Detached Entity

Suppose request 1 reads a customer, returns data externally, and request 2 sends modifications. Lifecycle model:

~~~text
Transaction 1:
  em.find(Customer.class, 42)
      ↓
  Customer managed
      ↓ transaction/context ends
  Customer detached / DTO sent to client

Time between the two requests:
  DB data may have been changed by someone else

Transaction 2:
  receives update from client
      ↓
  Approach A: em.merge(detached)
      ↓
  receive managed result, handle optimistic lock, and commit

  Approach B: em.find(id) → check authorization/version
      ↓
  apply permitted fields onto managed entity
      ↓
  commit (dirty checking)
~~~

Approach A fits when you have a **trusted detached entity graph** fully controlled by the application that needs resynchronization. Approach B fits better when receiving client input or performing partial entity updates.

### 13.1. Do Not Use EntityManager Out of Scope

A managed object is meaningful only within an open persistence context. Do not store an `EntityManager` or managed entities in global variables to reuse across threads/requests. In Spring, `@PersistenceContext` usually injects a proxy binding `EntityManager` to the active transaction/context.

`EntityManager` itself is not thread-safe; a manually created instance must never be shared concurrently across multiple threads.

### 13.2. Flush and Commit

A workflow might look like:

~~~java
@Transactional
public Long mergeCustomer(Customer detached) {
    Customer managed = entityManager.merge(detached);
    entityManager.flush();
    return managed.getId();
}
~~~

`flush()` can catch SQL/constraint/optimistic locking errors earlier in the transaction, yet **does not commit**. If the transaction rolls back afterward, data is not confirmed. In most services, manual flush is unnecessary just to "make it save" if transaction commit will flush appropriately.

## 14. When the Entity Was Already Deleted in the Database

Suppose a detached object has ID 42, but row ID 42 was deleted by another transaction. Calling:

~~~java
Customer managed = em.merge(detached);
~~~

does not have a single universal outcome across every mapping/version:

- The provider may detect that the detached entity no longer exists and report optimistic locking/stale state.
- For mappings lacking sufficient info to distinguish new from detached, the provider may behave differently depending on version and ID strategy.
- Newer Hibernate versions have tightened several detached-entity detection cases to avoid silently re-INSERTing deleted rows.

Therefore, **do not use merge as a "default upsert"**. If the business needs create-or-update depending on existence, design an explicit upsert workflow with transactions, unique constraints, versions, and race-condition handling.

## 15. Why merge Can Generate More SQL Than Expected

For a detached entity, Hibernate typically needs to locate the corresponding managed instance or obtain a snapshot to know the database state. That can trigger a `SELECT` before issuing an `UPDATE`. When cascading into a large graph, additional queries can follow.

For example, an `Order` graph with hundreds of `OrderLine`, `Product`, `Address`, and other relationships:

~~~java
Order managed = em.merge(detachedOrder);
~~~

What looks like a one-line call can:

- Load the existing Order.
- Traverse associations configured with cascade MERGE.
- Load/create managed counterparts of child entities.
- Compare state and process collection snapshots.
- INSERT/UPDATE/DELETE rows on flush.
- Validate versions and constraints.

This is why you should not carelessly call merge on an entire object graph in every simple update API. A purposeful update command typically yields much more predictable SQL.

### 15.1. Merge Is Not a "Free Batch Update"

If tens of thousands of records need updating, looping over detached entities and calling `merge()` can consume heavy memory, SELECTs, and dirty checking. Consider controlled batching or JPQL/native bulk UPDATE where appropriate, while handling persistence context boundaries, versions, and callbacks explicitly.

### 15.2. Bulk Updates Do Not Synchronize Managed Objects

JPQL bulk UPDATE/DELETE has different semantics from merge:

~~~java
em.createQuery("""
    UPDATE Customer c
    SET c.name = :name
    WHERE c.id = :id
    """)
    .setParameter("name", "New name")
    .setParameter("id", id)
    .executeUpdate();
~~~

Bulk DML operates directly on the database and does not update every managed entity the way object modification does. When combining write approaches within one transaction, appropriate `flush()`, `clear()`, or `refresh()` calls may be required.

## 16. equals(), hashCode(), and Two Objects with the Same ID

After merge, the detached source and managed result can be two distinct objects:

~~~java
Customer detached = ...;
Customer managed = em.merge(detached);

System.out.println(detached == managed); // false if truly detached
~~~

However, they can represent **the exact same database row**. If an application defines `equals()` based on persistent identity, `detached.equals(managed)` can be `true` even though `==` is `false`.

Notes:

- Do not use `==` in place of every business identity check in object graphs containing detached entities.
- Do not casually use an unpopulated generated ID in `hashCode()` for an entity placed into a `HashSet` before persist, changing its ID after persist; this can break hash collection contracts.
- Design `equals`/`hashCode` consistently with Hibernate proxies, inheritance, and ID generation.
- Even when two objects are considered equal, **only the managed object is tracked by the context**.

The rule "keep the managed return value" exists not because the ID differs, but because **the management state differs**.

## 17. Common Misconceptions

| Misconception | Real Problem | Correct Usage |
| --- | --- | --- |
| "`merge(detached)` turns `detached` itself into managed." | Detached source remains untracked by the context | Use the object returned by `merge()` |
| "No need to save the return variable." | Modifying source after merge can lose updates | Assign `managed = em.merge(source)` |
| "`merge()` always runs UPDATE immediately." | SQL may wait until flush/commit or omit UPDATE | Understand dirty checking and transactions |
| "`merge()` updates only fields sent by the client." | Persistent null/stale values can overwrite data | Use DTO + load managed + selective update |
| "An entity with an ID is definitely managed." | Detached entities retain their IDs | Check scope and `em.contains()` |
| "`merge()` is a safe upsert." | New/detached/stale identities have specific semantics | Design explicit upsert logic |
| "Cascade MERGE turns the entire source graph into managed." | Managed copies are found/created; source graph stays detached | Use the resulting graph, limit cascades |
| "If a collection omits children, the ORM ignores them." | Orphan removal can delete children missing from the copy | Do not merge incomplete graphs |
| "`@Version` automatically resolves conflicts." | Version detects conflicts; it does not pick a winner | Handle conflicts per business rules |
| "`save(entity)` in Spring always manages that exact entity." | Merge branch can return a different managed object | Use return value and understand transactions |
| "After merge, the resulting object stays managed forever." | When the context ends, it detaches too | Do not keep managed entities across requests |
| "A detached copy with the same ID as managed is the same object." | Persistent identity differs from Java reference identity | Distinguish `==`, `equals()`, and managed state |

## 18. Decision Workflow: When Should You Use merge?

**Case A — Brand-New Entity**

You create new data inside a transaction with no requirement to synchronize a detached graph:

~~~java
Customer customer = new Customer("Chi", "chi@example.test");
em.persist(customer);
~~~

Prefer `persist()`: clear intent, and the exact object becomes managed.

**Case B — Already Loaded a Managed Entity to Edit**

~~~java
Customer customer = em.find(Customer.class, id);
customer.rename("Chi Nguyen");
~~~

No `merge()` needed; let dirty checking handle it.

**Case C — Trusted Detached Entity Available**

~~~java
Customer managed = em.merge(detachedCustomer);
managed.changeEmail("updated@example.test");
~~~

Use merge when state copying is needed and you understand every field/cascade affected. Always use the managed result.

**Case D — API Receives a Partial Update Request**

~~~java
Customer managed = em.find(Customer.class, request.id());
managed.rename(request.name());
~~~

Prefer DTOs and selective updates; do not construct a new entity from JSON and merge the whole object.

**Case E — Bulk Updates**

Evaluate batching or purposeful bulk DML; do not assume merging thousands of entities is optimal.

## 19. Practice Exercises

### Exercise 1 — Which Object Is Tracked?

Given this transactional snippet:

~~~java
Customer a = em.find(Customer.class, id);
em.detach(a);
a.rename("A");

Customer b = em.merge(a);
a.rename("B");
b.changeEmail("b@example.test");

em.flush();
~~~

Determine: do `a` and `b` share the same ID, do they share the same Java reference, which object is managed, and why renaming to `"B"` may not be saved.

### Exercise 2 — When the Context Already Has a Managed Instance

~~~java
Customer managed = em.find(Customer.class, id);
managed.changeEmail("fresh@example.test");

Customer oldDetached = ...; // Same ID, old email.
Customer merged = em.merge(oldDetached);
~~~

Explain why the fresh data just edited on `managed` can be overwritten and how to avoid this using request DTOs, versions, and restricting modifiable fields.

### Exercise 3 — Persist or Merge?

Classify the appropriate handling:

1. Creating a new Customer with IDENTITY.
2. Loading Customer via `find()` and renaming it.
3. Receiving a detached Customer from an old persistence context needing full synchronization of validated state.
4. Receiving a JSON PATCH containing only the `email` field.
5. Receiving an object with a client-assigned ID when it is unknown whether the row exists.

### Exercise 4 — Collections and orphanRemoval

`Order` has `@OneToMany(cascade = ALL, orphanRemoval = true)`. A client sends a payload with an empty `lines` collection because the form only edits the order name. Why can directly merging the payload as an Order be dangerous? Describe a safer update operation.

### Exercise 5 — Optimistic Locking

Request A holds a detached Customer at version 5. Request B has updated the row and committed version 6. Request A merges version 5. What can Hibernate do? Must the error appear right at the `merge` line?

### Exercise 6 — Spring Data JPA

Given:

~~~java
Customer saved = repository.save(customer);
customer.rename("Name after save");
~~~

Explain why renaming `customer` is not guaranteed to be saved after `save()`, and why even `saved` can become detached once the repository call finishes.

### Hints

- **Exercise 1:** `a` and `b` share persistent identity yet are different Java objects; `b` is managed, `a` is detached; change `"B"` on `a` after merge is not copied automatically.
- **Exercise 2:** Merge copies persistent state from the stale source onto the managed target; load the entity and update specific fields, using `@Version` to detect conflicts.
- **Exercise 3:** (1) `persist`; (2) just modify managed; (3) can merge and use the result; (4) DTO + find managed + apply email; (5) do not guess new/detached, clarify state and business rules explicitly.
- **Exercise 4:** An incomplete graph can cause orphanRemoval to delete children; update only requested properties on the managed root.
- **Exercise 5:** Version mismatch can trigger an optimistic locking exception at merge, flush, or commit.
- **Exercise 6:** `save()` may call merge and return a different managed copy; when the transaction/context ends, the returned object may also be detached.

---

**Key takeaway:** `EntityManager.merge(source)` **does not reattach `source` itself** when it is detached. Hibernate copies persistent state into a corresponding managed entity and **returns that managed instance**. To continue editing data in the same persistence context, use the returned object; to perform a partial update from a request, usually load the managed entity and apply intentional changes. Always consider transactions, cascades, optimistic locking, and detached state before using merge.
