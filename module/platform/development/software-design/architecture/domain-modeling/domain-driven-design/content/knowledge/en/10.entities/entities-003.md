# Creating and Assigning Identifiers Before or After Persistence

An Entity in Domain-Driven Design (DDD) is identified by a **stable identifier**, not merely by its current set of attributes. Two objects with the same name, address, or status can still be two different entities; one entity remains itself as its attributes change. Therefore, when designing an entity, the team needs to decide when the identifier is created and who is responsible for issuing it.

There are two common approaches. The application or domain creates the identifier as soon as the entity is instantiated, before persistence. Or the storage system assigns the identifier during the write of the entity, after which the repository returns the assigned identifier to the application. Each approach has advantages, limitations, and effects on the object lifecycle, testing, integration, and how events are published.

There is no single choice suited to every system. What matters is distinguishing **the entity's identity**, **when the entity is persisted**, and **when the transaction is committed**. These three moments are related, yet not identical.

In the `DOMAIN_DRIVEN_DESIGN` module, entity is a tactical design concept alongside value object, aggregate, repository, and domain event. This lesson focuses on choosing when to generate an entity's identifier, how to implement it with Java and an ORM, and the consequences to verify in the domain model.

## 1. What Does an Identifier Mean to an Entity?

### 1.1. Identifiers Distinguish Entities with Identical Attributes

An Entity is an object with a lifecycle and is identified through an identifier. For example, two customers can share the same name and address and still be two different customers. One customer can change their address or phone number while keeping the same identifier.

```text
Customer
  id: CustomerId
  name: "Nguyễn An"
  address: "12 Nguyễn Huệ"

Customer
  id: CustomerId
  name: "Nguyễn An"
  address: "12 Nguyễn Huệ"
```

Two records have identical attributes, yet if `CustomerId` differs, they represent two different entities. Conversely, if they share the same `CustomerId`, they are two representations or two states of the same entity at different points in time.

### 1.2. Identity Differs from Business Attributes

An attribute that looks unique is not necessarily a good identifier. Email, phone number, employee code, or an external customer code can change, be reused, or have an unclear uniqueness scope.

Make sure to distinguish:

- **Entity identifier:** identifies which entity is being referred to within the model's scope.
- **Business key:** a code meaningful to the business or users, such as a display order number, SKU code, or contract number.
- **Persistence key:** a key used in the database to locate a record. It may match the domain identifier, though it does not have to.
- **External reference:** an identifier issued by another system, meaningful within that system.

For example, an order may have a stable internal `OrderId` and a readable `OrderNumber` for staff to discuss with customers. If the order number has an issuance rule per store, year, or sales channel, it can remain a separate business key. Do not replace the entity identifier with a field that merely happens to be unique at the moment.

### 1.3. Identifiers Need a Clear Scope

An ID value is only unique within a certain scope. The question to clarify is whether it is unique within:

- An aggregate or the entire bounded context?
- A tenant, store, or organization?
- A single database or across distributed systems?
- An external provider or the entire ecosystem?

For example, `CustomerId = 123` can be valid in two different tenants if the identifier scope is the tenant. When exchanging data across multiple tenants, the system needs to include the tenant ID or use an identifier with a broader scope.

An identifier also has meaning within a specific bounded context. Two contexts can represent the same real-world customer using two separate identifiers, because each context manages a different model and lifecycle. When linking is required, use an explicit contract or mapping table instead of assuming every place shares one `CustomerId`.

## 2. Two Common Moments for Generating Identifiers

### 2.1. Creating the Identifier Before Persistence

In this approach, the application, factory, or domain service creates the ID when the entity is instantiated. The entity has an identifier from the moment it exists in memory, before the repository writes it to the database.

```text
Receive request to create entity
        |
        v
Generate identifier
        |
        v
Instantiate entity with ID
        |
        v
Repository persists entity
        |
        v
Transaction commits
```

For example, the application creates an `OrderId` using a UUID and then instantiates `Order`. If saving fails, the entity already had an ID in memory, yet that does not mean an order durably exists in the system.

### 2.2. Assigning the Identifier During Persistence

In this approach, the entity is created first without a database-assigned ID. When the repository saves the entity, the database or persistence provider generates the key and assigns it back to the object or returns the generated value.

```text
Receive request to create entity
        |
        v
Instantiate entity without storage ID
        |
        v
Repository requests save
        |
        v
Database assigns ID and writes record
        |
        v
Repository returns entity/assigned ID
        |
        v
Transaction commits
```

A common example is an auto-incrementing numeric key with `IDENTITY`. The database assigns the ID when executing the insert statement and returns the generated key to the persistence provider. With other mechanisms such as a database sequence, the value may be fetched before the insert. Therefore, "database-generated" does not always mean the ID only appears after writing the record.

### 2.3. ID Generation, Persistence, and Commit Are Three Different Steps

This is an easy point of confusion:

1. **ID generation:** having a value to identify the entity.
2. **Save/persist:** the persistence layer performs or schedules writing the entity to the store.
3. **Commit:** the transaction completes and changes become durable as guaranteed by the database management system.

An ID generated before saving does not prove the save succeeded. An ID assigned by the database during insert also does not guarantee the entire transaction will commit; the transaction can still roll back. Even after an ID has been assigned, the record may not exist after a rollback.

With sequences or auto-increment, gaps after a rollback are normal. Do not assume the ID sequence must be contiguous or use gaps to infer the number of completed transactions.

## 3. Creating Identifiers Before Persistence

### 3.1. Implementation

A common choice is to use a strongly typed ID wrapping a UUID or another value type. This helps avoid passing IDs of two entity types by mistake.

```java
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        if (value == null) {
            throw new IllegalArgumentException("OrderId is required");
        }
    }

    public static OrderId newId() {
        return new OrderId(UUID.randomUUID());
    }
}
```

A factory or controlled constructor creates the entity with an ID right from the start:

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    private Order(OrderId id) {
        this.id = id;
        this.status = OrderStatus.DRAFT;
    }

    public static Order create() {
        return new Order(OrderId.newId());
    }

    public OrderId id() {
        return id;
    }
}
```

The repository persists the entity that already has an identifier:

```java
Order order = Order.create();
OrderId orderId = order.id();

orderRepository.save(order);
```

`orderId` can be used for logging, linking objects within the same use case, or placing into internal messages before saving. However, only after the save operation and transaction succeed can the order be confirmed as durably persisted.

### 3.2. Advantages

**The entity always has an identifier as soon as it is created.** This aligns with the view that an entity has identity throughout its lifecycle, even when it only exists in memory.

**Easy to establish relationships between objects before saving.** An aggregate or child objects can hold references to a related object's ID without waiting for the database to return a key.

**Supports distributed workflows and offline work.** Multiple nodes can generate IDs independently before connecting to the central data store, provided the ID algorithm and scope are chosen appropriately.

**Convenient for domain events and correlation.** The ID is available when creating domain events, logging, or passing information across steps of a use case. Publishing events still needs to be tied properly to the transaction/outbox; having an ID beforehand does not mean messages should be published before data commits.

**Simple testing.** Unit tests can instantiate entities without needing a database just to obtain a valid ID. Fixed IDs can be used in fixtures to make test results easy to read.

### 3.3. Limitations and Costs

- Random IDs are usually longer than sequential numeric keys, which can enlarge indexes and affect the locality of certain index structures.
- An ID generated for an entity that is never saved can leave gaps or traces in logs; this is not a bug, yet it must be understood properly.
- If IDs are issued by a central service, that service can become a dependency or bottleneck.
- Some ID types with a time or ordering component can reveal approximate creation times. IDs should not be treated as secrets or an authorization mechanism.
- UUIDs have a very low collision probability, yet the system should still enforce a unique constraint at the persistence layer to protect integrity.

### 3.4. Common ID Generation Algorithms

| ID Type | Characteristics | When to Consider |
|---|---|---|
| UUID v4 | Random value, can be generated independently | Need application-side ID generation, multiple nodes, or no database dependency |
| UUID v7 | Contains time component and approximate ordering | Want distributed IDs that roughly sort by time; consider exposed timing information |
| ULID | Compact representation with time component and random part | Need IDs roughly sortable by time and convenient in logs/URLs |
| Database sequence | Number issued by a database sequence | Need compact numbers, allocation order within the sequence scope, and database dependency is acceptable |
| Business key | Code with business meaning | When that code is truly stable, unique, and has clear lifecycle rules |

No algorithm on its own solves access control, business integrity, or tamper resistance. Even if an ID is hard to guess, APIs must still verify the caller's permissions for the corresponding entity.

## 4. Assigning Identifiers During Persistence

### 4.1. Implementation with Database-Generated Keys

A simple persistence model can use an auto-incrementing numeric key:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class OrderRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String status;

    protected OrderRecord() {
    }

    public OrderRecord(String status) {
        this.status = status;
    }

    public Long id() {
        return id;
    }
}
```

After the persistence provider executes the insert and receives the database-assigned key, the application can read the ID from the managed entity:

```java
OrderRecord record = new OrderRecord("DRAFT");
entityManager.persist(record);

// With IDENTITY, the provider typically has to insert to obtain the key.
Long generatedId = record.id();
```

The exact moment the ID appears depends on the key generation strategy, provider, and flushing. With `IDENTITY`, the insert usually must run for the database to return the key. With `SEQUENCE`, the provider can fetch numbers before inserting. Do not assume every `@GeneratedValue` assigns an ID at the same time.

### 4.2. Advantages

**The database acts as the centralized key issuer.** This is useful when a system uses one authoritative database and wants to rely on its managed key allocation mechanism.

**Numeric keys are typically compact.** A `BIGINT` value is small, readable, and works well with traditional relational indexes.

**No need to implement an ID generation algorithm in the application.** The team reduces part of its responsibility for key generation algorithms and configuration.

**Can fit CRUD applications or centralized systems.** If an entity is only created within a single persistence transaction and does not need an ID beforehand, database-generated keys can be a simple choice.

### 4.3. Limitations and Consequences for the Domain Model

- A new entity may lack a storage ID until persistence executes the insert or allocates from a sequence.
- If a domain entity requires an ID right in its constructor, waiting for the database to assign a key creates a design conflict.
- Needing the ID before saving to create events or link objects may force changing the workflow or separating the persistence model from the domain model.
- ID generation depends on the database or persistence provider, making unit testing and offline entity creation harder if the domain model is tightly coupled to the ORM.
- Sequential keys can leak record counts or creation rates if exposed directly in public APIs.
- Sequences/identities can have gaps after rollbacks or when a provider pre-allocates batches of values.

### 4.4. Sequence Is Not the Same as Identity

These two strategies are often lumped together:

| Strategy | Allocation Method | When the ID Can Appear |
|---|---|---|
| `IDENTITY` | Database generates the key during the insert operation | Usually when the insert is executed |
| `SEQUENCE` | Application/provider fetches values from a sequence | Potentially before the insert |
| `TABLE` | Provider uses a table to manage number allocation | Depends on provider and fetch timing |
| `AUTO` | Provider selects a suitable strategy | Depends on provider and configuration |

Therefore, when a requirement says "identifier after saving", clarify whether it means after calling the repository, after insert, after flush, or after commit. These moments can differ.

## 5. Comparing the Two Approaches

| Criterion | Generate ID Before Persistence | Database Assigns ID During Persistence |
|---|---|---|
| New entity | Has an ID right at instantiation | May lack an ID until persistence assigns it |
| Database coupling | Lower | Higher |
| Creating entities in unit tests | Easy, no database needed | May require persistence tests or mocking mechanisms |
| Linking objects before saving | Convenient | Harder if the ID has not been assigned yet |
| Distributed/offline integration | More favorable | Usually requires connecting to the ID issuer |
| ID size | UUID/ULID are usually larger | Numeric keys are usually compact |
| Time sortability | Depends on algorithm | Sequence increases by allocation order, not commit order |
| Information disclosure risk | Random UUIDs expose little order; time-based IDs may reveal timestamps | Sequential keys may expose record creation rate |
| Operations | Requires managing algorithm and unique constraints | Relies on database key generation mechanism |
| Typical fit | DDD, multiple nodes, events and aggregates needing IDs from creation | Centralized apps, CRUD, ID only needed after save |

This is a comparison of tendencies, not absolute rules. UUIDs can be used with a centralized database; sequence keys can also be used in multi-service systems if there is an appropriate allocator. Choose based on domain requirements and deployment architecture.

## 6. Choosing in the Context of DDD

### 6.1. Why Does DDD Often Favor Pre-Generated IDs?

In a behavior-rich domain model, entities and aggregates often need to be identified as soon as they are created. An aggregate may raise domain events, reference related objects, record actions, or participate in a use case before the repository saves it.

For example, when a customer places an order, a domain factory can create `OrderId`, instantiate `Order`, and record an `OrderPlaced` event. The application service then saves the aggregate and event in the same transaction or via a transactional outbox. Having the ID ready allows the event to reference the right order without waiting for the database to issue a key.

```java
public static Order place(OrderRequest request, Clock clock) {
    Order order = new Order(
        OrderId.newId(),
        request.lines(),
        OrderStatus.DRAFT,
        clock.instant()
    );
    order.recordEvent(new OrderPlaced(order.id(), clock.instant()));
    return order;
}
```

This snippet is illustrative only. Event names and recording timing must accurately reflect the business language: if the new object is merely an unapproved draft, `OrderDraftCreated` may be more accurate than `OrderPlaced`.

### 6.2. Repositories Do Not Necessarily Have to Generate IDs

A repository in DDD provides access to and storage for aggregates. If the ID is already created by a domain factory, the repository simply saves and ensures retrieval by ID. Responsibility for issuing IDs can live in a factory, an `IdGenerator` abstraction, or an appropriate domain service.

If the database assigns the ID, the repository can accept a new entity and return the result with an ID. However, in that case, the pre-save and post-save states must be designed clearly and avoid directly coupling the domain model to ORM details.

A repository interface can express saving and returning the aggregate:

```java
public interface OrderRepository {
    Order save(Order order);
    Optional<Order> findById(OrderId id);
}
```

When IDs are pre-generated, `save` usually returns the same identifier. When persistence assigns IDs, the repository contract must clarify when the ID is ready and whether the result still depends on transaction commit. Do not mislead callers into thinking a successful `save` equals a committed transaction if transactions are managed externally.

### 6.3. Separating Domain Model and Persistence Model Is Possible

In some systems, a domain entity needs an ID from creation, yet a legacy schema only issues numeric keys on insert. A separate persistence class can be used for mapping:

```text
Domain Order
  OrderId: UUID
  Status
  Lines

Persistence OrderRecord
  DatabaseId: Long
  OrderId: UUID (unique)
  Status
  Serialized/relational fields
```

In that setup, `OrderId` is the pre-generated domain identifier; `DatabaseId` is the internal key serving storage. This approach incurs mapping overhead and an extra column, yet frees the domain model from waiting on database keys. Use it only when the benefits of separation genuinely outweigh the cost.

### 6.4. Avoid Letting the ORM Dictate Domain Semantics

Annotations like `@GeneratedValue` are persistence details. If a domain entity directly contains annotations, a no-arg constructor, and a null ID state just to satisfy an ORM, the model can become dominated by storage technology.

That does not mean you must always split the two models. A small application can share a class between domain and persistence if that approach is simple, clear, and does not break business rules. Evaluate whether the ORM forces the entity to accept states that the business does not want.

## 7. How Identity Affects Entity Equality and Lifecycle

### 7.1. Comparing Entities by Identity

For entities that already have an identifier, two instances represent the same entity if they have the same entity type and the same ID within the same model scope. Other attributes may differ because they reflect two different points in time.

```text
Order A: id=ORD-42, status=Draft
Order B: id=ORD-42, status=Confirmed

=> The same Order Entity in two different states.
```

Conversely, two orders with identical line items and status but different IDs are two different entities.

### 7.2. Entities Without an ID Create an Equality Problem

If an ID is only assigned on save, two newly created entities can both have `id = null`. You must not treat all null-ID entities as equal simply because their ID values match.

Options to consider:

- Generate IDs on the application side so entities have identity from the start.
- Use object reference equality for transient entities before persistence, then apply identity equality once an ID exists; this option requires extra care with `hashCode`.
- Use a separate temporary identifier for the instance before a storage key exists.
- Design a separate persistence class so the database key does not dictate domain entity equality.

Avoid placing an entity without an ID into a `HashSet` or using it as a key in a `HashMap` if `hashCode` can change after the ID is assigned. Changing a hash code after an object is already inside a hash collection can prevent the collection from finding the element properly.

### 7.3. Do Not Use All Attributes to Compare Entities

Comparing by all attributes causes an entity to change identity whenever its state or data changes. That approach fits certain immutable value objects, not entities with a lifecycle.

For entities, equality needs to reflect the identity defined within the domain scope. If a business key is genuinely the true, immutable identity, it can be used; however, uniqueness, immutability, and non-reuse must be proven.

## 8. Choosing an Identifier Type Based on Needs

### 8.1. Use UUIDs When Independent Generation Is Needed

UUID v4 fits when multiple applications or nodes need to generate IDs on their own without calling a central service. It integrates easily in Java via `UUID.randomUUID()`.

UUID v7 includes a time component in its structure, making IDs tend to sort approximately by creation time and potentially improving locality for certain indexes compared to random UUIDs. In return, it exposes approximate timing information and requires appropriate library or runtime support.

### 8.2. Use Sequences When the Database Is the Authoritative Key Issuer

Sequences suit centralized applications or systems with existing numeric key conventions. They can allocate values before insert, support batch allocation, and avoid some limitations of `IDENTITY` in ORMs.

Sequences do not guarantee contiguous numbers, nor do they guarantee that ID order reflects commit order. Nodes can fetch numbers beforehand and commit in a different order.

### 8.3. Use a Business Key When the Business Genuinely Requires It

Some codes can serve as domain identifiers, such as an SKU code if the organization commits that the code will not change or be reused within a defined scope. Yet many other codes are merely attributes or display codes.

Before using a business key as an entity ID, ask:

- Can the code change when the organization changes its rules?
- Can the code be reused after the entity ends?
- Is it unique system-wide or only within one store/tenant?
- Does it depend on an external system?
- Does it contain personal or sensitive information that should not appear in URLs/logs?

If the answers indicate the code is unstable, keep it as a business attribute and use a separate ID.

### 8.4. Do Not Use IDs as a Security Mechanism

Sequential IDs can be easy to guess; random UUIDs are harder to guess, yet can still leak via logs, URLs, emails, or messages. Access permissions must be checked based on user identity, roles, and resource ownership. "Unguessable IDs" do not replace authorization.

## 9. Scenarios Requiring Careful Handling

### 9.1. Creating an Entity That Fails to Save

With pre-generated IDs, the entity has an ID, yet the repository may fail or the transaction may roll back. The application must not treat that ID as proof that the entity was saved. It can log the failed operation status, yet must not publish a "created" event to consumers as if the transaction had completed.

### 9.2. Publishing Domain Events Before Commit

If an event is sent to a broker before the transaction saving the aggregate commits, consumers may receive an event for an entity that does not durably exist. A transactional outbox mechanism or an equivalent synchronization strategy writes both data and message in the same transaction, then publishes the message when safe.

Having an ID ready before saving helps construct the payload, yet does not solve commit-and-publish ordering. Clearly separate recording domain events in memory, saving to the outbox, and dispatching messages externally.

### 9.3. Two Nodes Generate the Same ID

With UUIDs, collision probability is very low, yet not absolute zero. The database should still have a unique constraint on the ID. If a uniqueness violation is detected, the application must handle it as an ID generation error or data error, never overwrite an existing entity.

With IDs issued by a central service, account for availability, timeouts, and retry behavior. Avoid calling an ID service on every entity creation if a local algorithm satisfies requirements.

### 9.4. Importing Data from Another System

When importing, an external ID might collide with internal IDs or only be unique within the source system. Store `SourceSystem` and `ExternalId` as a scoped reference pair, then map to an internal ID. Do not assume an external ID is the entity ID of the current context.

### 9.5. Creating Multiple Entities Inside One Aggregate

The aggregate root has its own identifier. A child entity can have its own identity if its lifecycle and referencing needs require it; if it is merely a dependent component without an independent lifecycle, it can be identified via the aggregate root and its position/value.

For example, `OrderLine` can have an `OrderLineId` if individual lines are referenced separately across edits, shipments, or returns. If a line item only exists as part of the Order and is never referenced independently, a separate global ID may not be needed. Do not create IDs for every object out of habit.

## 10. Decision Workflow for ID Generation Timing

The following workflow can be used when designing a new entity:

```mermaid
flowchart TD
    A[Does the entity need identity from instantiation?] -->|Yes| B[Generate ID before persistence]
    A -->|Not yet| C[Is the entity only identified after persistence assigns ID?]
    C -->|Yes| D[Consider database-assigned ID]
    C -->|Unclear| E[Clarify lifecycle and use cases]
    E --> A
    B --> F[Choose UUID, ULID, sequence, or suitable generator]
    D --> G[Determine when ID is ready: persist, insert, flush]
    F --> H[Check equality, unique constraint, and event publishing]
    G --> H
    H --> I[Test rollback, retry, and retrieval]
```

Decision questions:

1. Does the entity need to be referenced before saving?
2. Do links between multiple entities need to be created before writing to the database?
3. Do events or commands containing the ID need to be created as soon as the entity is created?
4. Does the system have multiple nodes, offline operation, or multiple independent databases?
5. Is the database the sole ID issuer and accessible at creation time?
6. How are transient entities compared and stored in collections?
7. Will the ID be exposed via URLs, logs, or APIs?
8. What is the uniqueness scope, and is there a unique constraint at the persistence layer?

## 11. Design Examples for Both Options

### 11.1. Option A: UUID Generated in a Domain Factory

```java
public record CustomerId(UUID value) {
    public static CustomerId newId() {
        return new CustomerId(UUID.randomUUID());
    }
}

public final class Customer {
    private final CustomerId id;
    private String displayName;

    private Customer(CustomerId id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public static Customer register(String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Display name is required");
        }
        return new Customer(CustomerId.newId(), displayName);
    }

    public CustomerId id() {
        return id;
    }
}
```

The advantage is that `Customer` always has an ID. Unit tests can verify the entity immediately without a database. The repository only needs to save and retrieve by `CustomerId`.

### 11.2. Option B: Database Assigns a Numeric Key

```java
@Entity
public class CustomerRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String displayName;

    protected CustomerRecord() {
    }

    public CustomerRecord(String displayName) {
        this.displayName = displayName;
    }

    public Long id() {
        return id;
    }
}
```

The application needs to persist the entity before reading the key when using `IDENTITY`. If the business needs a stable identifier right at registration, consider using an application-generated ID or keeping a separate domain ID alongside the database key.

### 11.3. Comparing Both Options on the Same Use Case

| Question | Option A: UUID Before Save | Option B: IDENTITY on Insert |
|---|---|---|
| Has ID before `repository.save`? | Yes | Usually no |
| Can put ID into an in-memory domain event? | Yes | Must wait for ID assignment or use another identifier |
| Can create entity while offline? | Yes | Cannot issue keys from an unreachable database |
| Needs database to unit test entity behavior? | No | A separated domain model may still not need it; persistence mapping needs integration tests |
| Can use short numeric keys? | No with this UUID approach | Yes |
| What needs attention? | Index size, uniqueness, ID algorithm | Insert timing, transient entities, equality, and rollback |

## 12. Entity Identifier Design Checklist

Before finalizing an ID generation strategy, check:

- [ ] Distinguished entity identity from business keys and persistence keys.
- [ ] Defined the uniqueness scope of the ID.
- [ ] Decided whether the ID is created before or during persistence with clear rationale.
- [ ] Understood the difference between ID issuance, persist, flush, and commit.
- [ ] The entity has a valid identity across all necessary lifecycle stages.
- [ ] Equality and hash code do not change in a way that breaks collections.
- [ ] The repository has a clear contract for saving and returning IDs.
- [ ] The database has appropriate unique constraints.
- [ ] Domain events are not published before data durability can be guaranteed.
- [ ] Considered rollback, retry, data import, and multiple nodes.
- [ ] Public IDs are not used in place of authorization.
- [ ] Child entities only have separate IDs when lifecycle or referencing needs require them.

## 13. Self-Check Questions

1. Are two entities with identical attributes but different IDs the same entity? Why?
2. Does generating a UUID before saving prove the entity exists in the database?
3. Why does `GenerationType.IDENTITY` usually require an insert to obtain an ID, whereas a sequence can provide a value before insert?
4. An entity without an ID is added to a `HashSet`, then an ID is assigned and `hashCode` changes. What problem can occur?
5. Why does an unguessable UUID not replace access permission checks?
6. When a bounded context imports customers from an external system, why should the external ID be stored as a source-scoped pair instead of defaulting to the internal `CustomerId`?
7. Why is having an ID ready before saving still not sufficient to safely publish a domain event?

**Suggested Answers:**

- Question 1: No. Different identifiers denote two different entities; attributes may match, yet identities do not match.
- Question 2: No. An ID is only an identifying value. The repository can fail and the transaction can roll back; saving and commit must be confirmed.
- Question 3: `IDENTITY` obtains the key from the database insert result; a sequence can issue a value independently before inserting the record.
- Question 4: The element may remain in the old bucket of the hash collection and fail to be found properly. Avoid changing hash codes after placing an object into a collection.
- Question 5: IDs can leak, and being hard to guess does not prove the caller has permission for the resource. Authorization must be checked separately.
- Question 6: An external ID is only unique within its source system and may change or collide in another source. The pair `(SourceSystem, ExternalId)` preserves the reference scope clearly.
- Question 7: An event published before commit can reach consumers even if the transaction saving the entity rolls back. A synchronization mechanism such as transactional outbox or equivalent guarantee is needed.

## Conclusion

Generating identifiers before persistence gives entities identity right from instantiation, benefiting domain modeling, testing, and distributed systems. Letting the database assign identifiers during persistence fits centralized applications where storage is the key-issuing authority, yet requires understanding when the ID appears and handling transient entities carefully. Decide based on the entity's lifecycle, referencing needs, coordination across bounded contexts, persistence requirements, and event publishing mechanism. Whichever approach is chosen, the identifier still needs a clear scope, stability, and separation from the entity's durable storage state.
