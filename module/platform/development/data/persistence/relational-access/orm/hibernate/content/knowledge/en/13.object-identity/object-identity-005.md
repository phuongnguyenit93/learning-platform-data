# Proxies, Inheritance, and the Risk of Incorrect Entity Type Comparisons in Hibernate

In Hibernate ORM, **object identity** and **the type of the object you are holding** are two related yet distinct issues. An entity can be represented by Hibernate using a **proxy** to defer SQL queries. A proxy carries the same ORM identifier as the real record, yet **the proxy's Java runtime class is not necessarily the entity class stored in the database**. This distinction becomes especially important when an entity has **inheritance** (`SINGLE_TABLE`, `JOINED`, `TABLE_PER_CLASS`) and application code uses `getClass()`, `instanceof`, `equals()`, or casting.

If handled incorrectly, the application may reject a valid entity, falsely conclude two entities are different, execute the wrong business branch, produce inconsistent keys in `HashSet`/`HashMap`, or trigger SQL outside a transaction and hit `LazyInitializationException`.

This article uses the terminology and APIs of **Jakarta Persistence** and **Hibernate ORM 6.x**, with Hibernate 6.6 examples. Proxies, bytecode enhancement, and how Hibernate resolves subtypes can vary by version and configuration. Do not turn a behavior observed in a single run into a universal guarantee for every way of fetching entities.

## 1. Four Concepts to Distinguish Before Comparing Entities

| Concept | Meaning | Example |
| --- | --- | --- |
| **Java reference identity** | Do two variables point to the **exact same object** on the heap? Checked with `==`. | `a == b`. |
| **Persistence identity** | An entity identified by **entity identity/mapping and ID** within the persistence model scope. | `Payment` with ID 42 in a persistence unit. |
| **Java runtime class** | The class seen by the JVM at runtime via `obj.getClass()`. | `Payment$HibernateProxy$...`. |
| **Concrete persistent entity type** | The actual entity type represented by the database/mapping when fully loaded. | `CardPayment`, even though the initial variable has type `Payment`. |

A persistence context (first-level cache) maintains an **identity map**: within the same `Session`/`EntityManager`, an entity with the same persistent identity is usually tied to a single corresponding managed object. When querying the same ID through multiple paths, Hibernate tries to preserve identity consistency within that context.

However:

- **Two different sessions** can load the same row into **two different Java objects**. Thus `==` cannot serve as a cross-session entity identification criterion.
- **A proxy** can represent an uninitialized entity. `getClass()` on the proxy reflects the Hibernate-generated proxy class, not necessarily the subclass type stored in the DB.
- **Equal IDs** do not guarantee the same entity if the two IDs belong to two unrelated entity types or two different persistence units/tenants.
- **Inheritance** means determining "same entity type" requires understanding both the *Java class* and the *root of the entity hierarchy*.

Example:

~~~text
Session A                         Session B
  CardPayment#42 (managed)         CardPayment#42 (managed)
         |                                |
   Java object A                     Java object B
         |                                |
         +------ same database row -------+
~~~

`objectA == objectB` can be `false`. Yet if they share the same database, tenant, mapping, and ID, both objects can represent **the same entity from a persistence standpoint**.

## 2. What Is a Proxy and Why Does Hibernate Create Proxies?

Suppose an order has a relationship to a payment:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class Order {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "payment_id")
    private Payment payment;

    protected Order() {}

    public Payment getPayment() {
        return payment;
    }
}
~~~

When loading `Order`, Hibernate can know `payment_id = 42` from the `orders` row without querying the payments table yet. It can create a placeholder object:

~~~text
Order (managed)
   payment ----> Payment proxy (id = 42, Payment data not yet read)
                       |
                       +---- when needed: SELECT ... FROM payments ...
~~~

Proxies are usually created via subclass generation/interception. A proxy object holds information such as entity name, identifier, and a link to the persistence context to **initialize the actual entity when an operation needs its state**. A proxy should not be treated as a complete copy of the entity.

Common benefits:

1. Avoids eagerly loading every association when unnecessary.
2. Allows Hibernate to represent a reference to an entity by ID, for instance via `getReference()`.
3. Supports lazy association chains according to a fetch plan and reduces redundant queries when the application is properly designed.

However, **`LAZY` does not guarantee every operation always uses a subclass proxy**. Hibernate has multiple data-loading mechanisms, including proxies, bytecode enhancement, other fetch strategies, and cases where the provider must load eagerly. Implementation details can vary by mapping and version.

### 2.1. Creating a Reference via `getReference()`

~~~java
Payment reference =
        entityManager.getReference(Payment.class, 42L);
~~~

`getReference()` typically creates a reference to ID 42 **without immediately issuing a query to confirm the row exists**. Therefore:

- Do not treat `getReference()` as an existence check.
- When accessing state that must be loaded, Hibernate may query the database and throw `EntityNotFoundException` if the record does not exist.
- If the `EntityManager`/`Session` closes before the proxy is initialized, accessing lazy attributes can lead to `LazyInitializationException`.
- If the persistence context already holds a matching managed entity, the provider may return that object instead of creating a new proxy.

An example demonstrating class observation:

~~~java
Payment reference =
        entityManager.getReference(Payment.class, paymentId);

System.out.println(reference.getClass().getName());
~~~

The output **may** be a Hibernate-generated proxy class name, for example containing `HibernateProxy`. This is not a stable API for parsing class names or determining subclasses; the exact naming is not guaranteed.

### 2.2. A Proxy Does Not Necessarily Mean the Entity Is Absent From Memory

If the entity is already loaded and managed in the session, Hibernate can reuse that instance for a reference with the same persistent identity. If not yet loaded, a proxy can be held in the persistence context and initialized later. Thus a test run when the entity is already in the first-level cache can behave differently from a test run in a clean session.

If you want to observe lazy loading in action, test in **a fresh persistence context** with proper SQL logging rather than checking `getClass()` once and concluding Hibernate always creates a proxy.

## 3. Core Problem: Parent-Class Proxy vs. Actual Subclass

Consider an entity hierarchy:

~~~mermaid
flowchart TD
    P["Payment (@Entity, abstract)"]
    C["CardPayment (@Entity)"]
    B["BankTransferPayment (@Entity)"]
    P -->|"extends"| C
    P -->|"extends"| B
~~~

Example entities (unrelated constructors/getters omitted):

~~~java
import jakarta.persistence.*;

@Entity
@Inheritance(strategy = InheritanceType.JOINED)
@Table(name = "payments")
public abstract class Payment {
    @Id
    private Long id;

    public Long getId() {
        return id;
    }
}

@Entity
@Table(name = "card_payments")
public class CardPayment extends Payment {
    private String cardLast4;

    public String getCardLast4() {
        return cardLast4;
    }
}

@Entity
@Table(name = "bank_transfer_payments")
public class BankTransferPayment extends Payment {
    private String bankReference;
}
~~~

In `JOINED`, the row `payments.id = 42` may belong to `CardPayment`, determined by a matching row in `card_payments`. Yet when a code path asks for:

~~~java
Payment reference =
        entityManager.getReference(Payment.class, 42L);
~~~

Hibernate was only asked to create a **reference to `Payment` by ID**. Before inspecting subclass data, a proxy created for the parent class **has no reliable basis to impersonate `CardPayment` up front**.

~~~text
Database:
  payments(id = 42)
  card_payments(payment_id = 42)   → concrete entity CardPayment

Java:
  Payment reference = getReference(Payment.class, 42)
                     └── may be a proxy extending Payment
                         rather than extending CardPayment
~~~

### 3.1. `getClass()` May Point to the Proxy Class

~~~java
Payment reference =
        entityManager.getReference(Payment.class, 42L);

boolean exactType = reference.getClass() == CardPayment.class;
~~~

`exactType` can be `false` even though row 42 is a `CardPayment`. In the case of a proxy subclass of `Payment`, `reference.getClass()` is the **runtime proxy class**, not `CardPayment.class`.

Even with a specifically typed reference:

~~~java
CardPayment reference =
        entityManager.getReference(CardPayment.class, 42L);
~~~

`reference.getClass() == CardPayment.class` can still be `false` because the proxy subclass of `CardPayment` has a different runtime class.

**Rule:** do not use `entity.getClass() == SomeEntity.class` to check business type when the entity can be a Hibernate proxy.

### 3.2. `instanceof` Also Has Limits When Loaded via the Parent Class

~~~java
Payment reference =
        entityManager.getReference(Payment.class, 42L);

if (reference instanceof CardPayment) {
    // Not guaranteed to run even if the DB holds CardPayment#42.
}
~~~

If the Hibernate-generated proxy **extends `Payment`**, the JVM knows the object is a `Payment`, yet cannot treat it as a `CardPayment` if the proxy class does not extend `CardPayment`. The `instanceof CardPayment` check can return `false`.

In particular, **initializing the data inside a proxy does not change the proxy object's Java runtime class into another subclass**. The JVM never changes the superclass of an existing object. So do not assume that merely calling a getter to initialize the proxy will make `instanceof CardPayment` on that same proxy variable turn `true`.

Conversely, if Hibernate returns the actual entity directly (already loaded or via another enhancement mechanism), `instanceof CardPayment` may be `true`. Inconsistent behavior across fetch paths is precisely why business logic should not rely on the runtime type of an unresolved reference.

### 3.3. `instanceof Payment` Can Be True Without Knowing the Subtype

With a proxy extending `Payment`:

~~~java
boolean isPayment = reference instanceof Payment;      // Usually true.
boolean isCard = reference instanceof CardPayment;     // Unreliable for finding subtype.
~~~

This is not a contradiction: Java's `instanceof` checks **JVM inheritance relationships**, not discriminator columns or joined tables to determine the **concrete persistent entity type**.

### 3.4. Inheritance and "Knowing the Type" Across Mapping Strategies

| Inheritance strategy | Where can Hibernate find the subtype? | Proxy notes |
| --- | --- | --- |
| `SINGLE_TABLE` | Discriminator column or corresponding distinction mechanism on one table | A root proxy reference may be created before reading the discriminator. |
| `JOINED` | Discriminator if configured, or existence of subclass row/join combination | If only the root ID is known, a query may be needed to determine the actual subtype. |
| `TABLE_PER_CLASS` | Specific subclass table, polymorphic query plan, ID generation mechanism | Subclass identification and ID uniqueness across the hierarchy must match mapping/DB. |
| `@MappedSuperclass` | Not a polymorphically queryable root entity | Do not use a mapped superclass as an entity proxy root. |

There is no rule that "every `JOINED` always creates a root-class proxy" or "every `SINGLE_TABLE` knows the subtype before querying." What decides is **which entity type the API was asked for**, the persistence context state, the fetch strategy, and how Hibernate initializes references.

## 4. When You Need the Concrete Persistent Type: Hibernate Tools

Hibernate provides specialized APIs for working with proxies. Pick the right tool for the goal, and note query side effects.

### 4.1. `Hibernate.getClass(entity)`

~~~java
import org.hibernate.Hibernate;

Payment reference =
        entityManager.getReference(Payment.class, paymentId);

Class<?> actualEntityClass = Hibernate.getClass(reference);

if (actualEntityClass == CardPayment.class) {
    // Determined the concrete entity type via Hibernate.
}
~~~

`Hibernate.getClass(entity)` resolves the proxy class issue and returns the actual entity class. However, **for a proxy, this method can force proxy initialization**, leading to a SQL query. Hibernate ORM 6.x documentation describes this initialization side effect.

Consequences:

- Requires an active persistence context if the proxy is not yet initialized.
- If the transaction/session is already closed, the operation can throw `LazyInitializationException`.
- Can increase query count, especially if called for hundreds of entities in a collection.
- Should not be called inside `hashCode()` or `toString()` logging unless lazy loading is intentionally accepted.

The name `getClass` closely resembles `Object.getClass()` yet **is not synonymous**: one reads the JVM object's class, while the other resolves the actual entity type through Hibernate.

### 4.2. `Hibernate.unproxy(entity)`

When you need to use subtype-specific behavior rather than just knowing the class name, you can unwrap the implementation from a proxy:

~~~java
Payment paymentRef =
        entityManager.getReference(Payment.class, paymentId);

Payment actual = (Payment) Hibernate.unproxy(paymentRef);

if (actual instanceof CardPayment card) {
    System.out.println(card.getCardLast4());
} else if (actual instanceof BankTransferPayment bank) {
    System.out.println(bank.getBankReference());
}
~~~

`Hibernate.unproxy` may have to initialize the proxy to return the real entity object. Therefore execute it **within a transaction or an open session** and according to an intentional fetch plan. After unproxying, `instanceof` on the unproxied object reflects the actual Java subclass per the active mapping.

There is also a typed overload:

~~~java
CardPayment card =
        Hibernate.unproxy(paymentRef, CardPayment.class);
~~~

Use this overload when you **already know for certain** the entity is a `CardPayment` or have verified the type. If the real object is incompatible with the requested type, the conversion fails per the API contract. If the proxy points to a non-existent ID, initialization can throw an entity retrieval exception. Do not use `unproxy` as a way to "force" any `Payment` into a `CardPayment`.

### 4.3. `Hibernate.isInitialized(entity)` and `initialize(entity)`

~~~java
import org.hibernate.Hibernate;

boolean loaded = Hibernate.isInitialized(paymentRef);

if (!loaded) {
    Hibernate.initialize(paymentRef);
}
~~~

`isInitialized` lets you ask whether a proxy/collection has been initialized according to Hibernate. `initialize` requests initialization, and can execute SQL or fail if no suitable session remains. **Initialization** and **changing a proxy's Java runtime class** are two different things; after `initialize`, do not rely on `reference instanceof CardPayment` as a reliable subtype check in all cases.

If you need the actual subtype, use `Hibernate.getClass` to identify it or `Hibernate.unproxy` before `instanceof`.

### 4.4. `HibernateProxy` and `LazyInitializer`: Do Not Mistake the Declared Class

Some applications check:

~~~java
import org.hibernate.proxy.HibernateProxy;

if (paymentRef instanceof HibernateProxy proxy) {
    Class<?> mappedType =
            proxy.getHibernateLazyInitializer().getPersistentClass();
}
~~~

This accesses proxy metadata at a Hibernate-specific level. **`getPersistentClass()` can reflect the entity class the proxy was created for**, such as `Payment`, rather than necessarily the concrete subclass `CardPayment` stored in the DB. In a hierarchy, if Hibernate has not read the data distinguishing the subclass yet, proxy metadata has no magic way to confirm the subclass.

The snippet above can be useful when working with proxy metadata without wanting to trigger initialization, yet it **does not replace `Hibernate.getClass`/`unproxy` when determining the concrete subtype**. It also binds the application to Hibernate-specific APIs instead of pure Jakarta Persistence.

### 4.5. When You Do Not Need the Subtype, Do Not Initialize Just to Classify

If the business logic only needs the ID, the root reference kind, or needs to emit an event containing the ID, querying the subtype can be avoided:

~~~java
public record PaymentReference(Long paymentId) {}

PaymentReference referenceDto =
        new PaymentReference(order.getPayment().getId());
~~~

With many default Hibernate proxy mappings, the identifier accessor can often be handled without loading the full entity; **do not treat that as a guarantee across every mapping/JPA proxy compliance configuration and getter method**. When you only want the identifier of an entity/reference, Jakarta Persistence also offers `PersistenceUnitUtil.getIdentifier(entity)`; whether the entity belongs to the persistence unit and how the provider handles proxies must be considered.

More importantly, a DTO holding an ID is not responsible for determining the subtype. If the subtype is needed to perform business behavior, resolve it in the service layer within a transaction and return the appropriate result.

## 5. Real-World Incident: Using `getClass()` to Branch Business Logic

The following code can fail when `payment` is a proxy:

~~~java
public String describe(Payment payment) {
    if (payment.getClass() == CardPayment.class) {
        return "Thanh toán thẻ";
    }
    if (payment.getClass() == BankTransferPayment.class) {
        return "Chuyển khoản";
    }
    return "Không nhận diện được phương thức thanh toán";
}
~~~

A valid `CardPayment` can fall into the "unrecognized" branch if the reference received by the service is a `Payment` proxy.

An intentional version when the service runs inside a transaction:

~~~java
import org.hibernate.Hibernate;

public String describe(Payment payment) {
    Payment actual = (Payment) Hibernate.unproxy(payment);

    if (actual instanceof CardPayment) {
        return "Thanh toán thẻ";
    }
    if (actual instanceof BankTransferPayment) {
        return "Chuyển khoản";
    }
    return "Loại thanh toán khác";
}
~~~

This approach **may run SQL**; use it only when subtype distinction is genuinely needed in the ORM domain. If subtype handling is behavior naturally belonging to the entity, consider **polymorphism via method override**:

~~~java
// In Payment:
public abstract String getPaymentKind();

// In CardPayment:
@Override
public String getPaymentKind() {
    return "CARD";
}

// In BankTransferPayment:
@Override
public String getPaymentKind() {
    return "BANK";
}
~~~

When a method requiring entity state/behavior is called on a proxy, Hibernate can initialize it before delegating to the implementation. This design keeps application code from writing class-based `if`s everywhere, yet **does not eliminate lazy loading issues**. If called after the session closes, the data still must already be appropriately loaded.

In API systems, a practical choice is usually building a **DTO with a type field** directly inside the transactional service:

~~~java
public record PaymentView(
        Long id,
        String kind,
        long amountMinor
) {}
~~~

Once `kind` is determined inside the transaction, controllers/serializers never need to touch an entity proxy to handle the type.

## 6. `equals()`, `hashCode()`, and Proxies: Why Is It Easier to Get Wrong Than `instanceof`?

Java applications commonly use `equals` to compare "are two values equal?" With Hibernate entities, you must decide **equality by object reference, by database identity, or by business key**. There is no single `equals()/hashCode()` template right for every domain, ID generator, and inheritance hierarchy.

### 6.1. First Mistake: Comparing Strict Java Runtime Classes

A common implementation:

~~~java
@Override
public boolean equals(Object obj) {
    if (this == obj) return true;
    if (obj == null || getClass() != obj.getClass()) {
        return false;
    }
    Payment other = (Payment) obj;
    return id != null && id.equals(other.id);
}
~~~

Problems when proxies exist:

- `getClass()` on the real entity returns `CardPayment.class`.
- `getClass()` on the proxy may return the runtime proxy class.
- Two references with the same persistent identity are evaluated as **different types** despite representing the same record.

Furthermore, accessing the **`id` field directly** on an uninitialized proxy may not reflect the identifier as expected. The proxy may store the ID in `LazyInitializer` and use accessors/interception; do not write comparisons based on directly reading a proxy's private field.

### 6.2. Second Mistake: Using `instanceof` Too Broadly

Some change it to:

~~~java
if (!(obj instanceof Payment)) {
    return false;
}
~~~

This accepts both `CardPayment` and `BankTransferPayment` within the same hierarchy. That **can be right if the root ID is always unique and equality is defined as root `Payment` identity**; however, if the business domain requires distinguishing subtypes, or if the ID generation strategy allows subtype tables to share overlapping IDs without a unified root identity, it may treat two different entity types as equal.

Also watch out for subclasses **overriding `equals`** with different rules:

~~~text
Payment.equals(CardPayment)       → true
CardPayment.equals(Payment)       → false
~~~

This violates the **symmetry** requirement of the `equals` contract. If a subclass adds mutable fields to the comparison while the parent compares only ID, it can also introduce transitivity and hash-consistency bugs.

**Define one unified identity rule across the entire hierarchy, and avoid letting each subclass alter it independently.**

### 6.3. Third Mistake: Post-Persist Generated ID and Changing Hash Code

Example to avoid when the ID is generated after `persist`:

~~~java
@Override
public int hashCode() {
    return id == null ? 0 : id.hashCode();
}
~~~

Sequence that breaks:

~~~java
Set<Payment> payments = new HashSet<>();

Payment p = new CardPayment(...); // id == null
payments.add(p);                  // Uses current hashCode.

entityManager.persist(p);        // DB/Hibernate assigns ID to p.

// hashCode may have changed → HashSet structure no longer
// looks up p in its original bucket consistently.
boolean present = payments.contains(p);
~~~

`HashSet` requires an element's hash **not to change while it is a member of the set**. If the hash depends on an ID assigned after persist, the object can sit in a bucket that no longer matches. This pattern may throw no exception yet produce baffling behavior.

### 6.4. Fourth Mistake: Comparing Lazy Associations in `equals`

Code like Lombok `@Data` or `@EqualsAndHashCode` generated from **all fields** can trigger:

~~~text
Order.equals(...)
    → compares customer
        → initializes customer proxy
            → emits SELECT or LazyInitializationException
    → compares orderItems
        → initializes collection
            → runs more queries and can enter graph cycles
~~~

If bidirectional associations are included in `equals/hashCode/toString`, recursion, cascading extra queries, or closed-session errors can occur. On JPA entities, do not let Lombok compare all fields by default; explicitly identify which fields represent identity.

## 7. An ID-Based Equality Pattern for a `JOINED` Hierarchy With Unified Root Identity

For a `Payment` hierarchy sharing **one unique root ID**, you can choose the definition:

> Two `Payment`s represent the same entity when they belong to **the same root hierarchy** and have **the same non-null ID**. Subtype is not part of equality because the root ID uniquely identifies the entity.

This is a **specific domain choice**, suitable for `JOINED`/`SINGLE_TABLE` when IDs are assigned uniformly through the root table. It is not a universal formula for every entity or `TABLE_PER_CLASS`.

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    protected Payment() {}

    public Long getId() {
        return id;
    }

    @Override
    public final boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Payment that)) {
            return false;
        }

        Long myId = getId();
        return myId != null && myId.equals(that.getId());
    }

    @Override
    public final int hashCode() {
        return Payment.class.hashCode();
    }
}
~~~

Explanation:

1. **`this == other`** ensures an object always equals itself, even before an ID is assigned.
2. **`instanceof Payment`** accepts proxies whose class extends root `Payment` without requiring strict runtime class equality.
3. **`getId()`** uses the accessor instead of directly reading `that`'s field; ID access behavior on a proxy can depend on mapping/provider, yet this approach is more compatible with proxy getters.
4. **`myId != null`** avoids treating two newly created, unpersisted entities as the same entity merely because both IDs are null.
5. **Stable `hashCode`** across before and after ID assignment. Equal objects are guaranteed to have equal hashes per contract.
6. **`final equals/hashCode`** on the root prevents subclasses from altering equality rules with their own fields, which would break symmetry/transitivity in the hierarchy.

**Conditions of this pattern:** the root identity namespace must be unified, no two different entities can share the same root ID within the comparison scope, and fake/temporary IDs must not be reused arbitrarily. Marking methods `final` can affect how subclass proxies/interceptors operate; keep logic inside accessors with clear contracts and understand possible lazy initialization. In particular, an `equals` method based solely on ID avoids forcing Hibernate to load full state if the proxy API supports reading the ID without initialization under that configuration; identical handling across all providers/settings is not guaranteed.

### 7.1. Trade-Off of a Constant Hash Code

A shared hash code for all `Payment`s puts elements into the same bucket in `HashMap`/`HashSet`, which can degrade performance if collections are very large. It is a trade-off for **stability when the ID transitions from null to a generated value**. If the application keeps hundreds of thousands of entities in hash collections, choose another design such as comparing by an immutable business key assigned at creation, or managing collections by ID key after persisting.

### 7.2. Do Not Put Subclass Type in Hash If `equals` Does Not Distinguish Types

A hash-contract asymmetry bug:

~~~java
// Contract bug if equals depends only on root ID:
@Override
public int hashCode() {
    return getClass().hashCode();
}
~~~

If `equals` treats a proxy and an entity with the same root ID as equal, yet `hashCode` depends on the runtime proxy vs. real entity class, two equal objects can have different hashes. Violating Java's contract causes `HashSet` and `HashMap` to return inconsistent results.

### 7.3. When Equality by Concrete Subclass Is Required

Some domains require **each concrete entity type to have its own identity namespace**. In that case, the entity type must participate in `equals` and `hashCode` via a **consistent way of determining type**. Do not use `Object.getClass()` directly with proxies. `Hibernate.getClass` can be considered, though it can initialize proxies and cause queries/exceptions when no session remains.

If equality must run on detached entities or in cross-session collections, consider a **stable key value object** holding the exact type and ID created by the application at the transaction boundary, instead of having entity `equals` execute SQL just to determine the subtype.

Example:

~~~java
public record EntityKey(String entityKind, Long id) {
    public EntityKey {
        if (entityKind == null || entityKind.isBlank()) {
            throw new IllegalArgumentException("entityKind required");
        }
        if (id == null) {
            throw new IllegalArgumentException("Persisted id required");
        }
    }
}

// Create key once type and ID are known in the transactional service:
EntityKey key = new EntityKey("CARD_PAYMENT", 42L);
~~~

Here `entityKind` is an explicitly designed **stable domain code**, not a proxy class name `getClass().getName()`. A Java record has stable value equality and needs no Session to compare.

## 8. Comparing Entities in Practice: Choose Criteria by Context

| Task | Should Use | Avoid |
| --- | --- | --- |
| Checking whether two references in **the same persistence context** are truly the same object | `==` when checking reference identity is the actual goal | Generalizing `==` as cross-session equality |
| Comparing two managed/detached entities representing the same DB row | Well-defined persistent-identity equality rules, or a key value object | Comparing all fields directly, lazy associations |
| Distinguishing subtypes for business logic | Resolve concrete type inside a transaction via `Hibernate.getClass` or `Hibernate.unproxy` when needed | `getClass() == Subclass.class` on proxies |
| Distinguishing entities under the same root when ID is already unique | Root identity + non-null ID under a unified model | Differing subclass `equals` causing asymmetry |
| Distinguishing types by ID across multiple services/DBs | Key containing namespace/tenant/type/ID per contract | Comparing only numeric IDs |
| Long-lived keys in caches/events/DTOs | Normalized immutable keys | Holding mutable proxy/detached entities as keys |
| Logging | ID, normalized entity name/domain kind, correlation ID | `toString` traversing lazy associations |
| Existence checks | Query/`find` inside transaction, combined with DB constraints | Treating `getReference` as confirmation an entity exists |

### 8.1. Tenant and Persistence-Unit Identity

A `Payment(id = 42)` of tenant A is not necessarily the same business entity as a `Payment(id = 42)` of tenant B. If a multi-tenant application compares entities/DTOs outside a single persistence context, the key must include the **tenant scope** when IDs are not globally unique. Similarly, two independent databases both having `id = 42` do not create a shared identity.

Within a tenant-bound Hibernate session, the runtime manages identity in the configured context; **cross-tenant business equality** must be defined by the application, not by copying simple ID-only logic into every context.

## 9. Cases That Commonly Cause `LazyInitializationException`

A proxy can only load state when an appropriate Hibernate context is present. Example:

~~~java
Payment reference;
try (Session session = sessionFactory.openSession()) {
    reference = session.getReference(Payment.class, 42L);
} // Session is now closed.

Class<?> type = Hibernate.getClass(reference); // May require initialization.
~~~

If the proxy is uninitialized, the last line can throw `LazyInitializationException`. Besides `Hibernate.getClass`, the following operations can also fail if they require querying:

- `Hibernate.unproxy(reference)`.
- Calling a getter for an unloaded field.
- Calling a domain method requiring subclass state.
- `equals`/`hashCode`/`toString` if they traverse associations or require the real class.

A common reaction is extending the Session all the way to the controller/view to "stop lazy errors." That approach can introduce hidden SQL in the presentation layer and N+1 queries. Instead, resolve the **needed data and subtype inside the transaction**, then map to a DTO.

~~~mermaid
sequenceDiagram
    participant UI as Controller
    participant S as Transactional service
    participant H as Hibernate Session
    participant DB as Database
    UI->>S: Get PaymentView(id)
    S->>H: find/load Payment by ID
    H->>DB: SQL to determine entity/subtype
    DB-->>H: Payment and subtype
    S->>H: unproxy/determine type if needed
    S-->>UI: PaymentView(id, kind, amount)
    Note over UI: No proxy needed after service returns
~~~

### 9.1. Do Not Treat Eager Fetch as a Cure-All for Subtype Bugs

Switching every association from `LAZY` to `EAGER` may help one code path receive a loaded entity, yet it usually increases SQL count and loaded data while still failing to prevent other proxy cases like `getReference`. Choose a fetch plan suited to the use case: entity graphs, fetch joins, projection queries, or explicit loading inside the transaction.

### 9.2. Handle `EntityNotFoundException` for What It Actually Is

`getReference(Payment.class, missingId)` can create a proxy even when the record does not exist. When initialized to discover the subtype, Hibernate detects no row exists and throws an exception. Do not return "unsupported payment type" for a non-existent ID; distinguish:

- **Entity does not exist**: handle with 404/appropriate business error type.
- **Entity exists, wrong subtype**: handle with 400/409/contract-defined response type.
- **Inconsistent inheritance data across tables**: integrity error needing investigation, not mere re-casting.

## 10. Common Wrong Entity-Type Comparison Scenarios

### 10.1. Service Receives a Root Proxy and Immediately Checks `instanceof`

~~~java
public boolean canRefund(Payment payment) {
    return payment instanceof CardPayment;
}
~~~

If `payment` is a `Payment` proxy, the method may return `false` for a real card payment. Fix: determine the type inside the transaction and apply domain policy, or construct a `PaymentView` with `kind`/`refundable` computed in the service. Do not "fix" it by directly casting `(CardPayment) payment` because the proxy may not extend `CardPayment`.

### 10.2. Using `getClass()` to Route Handlers

~~~java
Map<Class<?>, PaymentHandler> handlers = ...;
PaymentHandler handler = handlers.get(payment.getClass());
~~~

If the registered key is `CardPayment.class` while the runtime object is a proxy class, `handlers.get(...)` returns `null`. Resolve the entity type via Hibernate APIs while a session is active, or key by a normalized business type code. Never register handlers by auto-generated proxy class names.

### 10.3. Using Lombok `@Data` on Inherited Entities

`@Data` can generate field-based `equals`/`hashCode` and `toString`; for JPA entities with lazy associations and inheritance, risks include cycles, extra SQL, and equality depending on mutable state. Design these methods deliberately; if using Lombok, strictly limit participating fields per the identity contract and avoid associations/lazy data.

### 10.4. Comparing Entities Before and After `persist` Using `HashSet`

When IDs are DB-generated, newly created entities have no ID yet; after `persist`, the ID changes. An ID-based hash can make elements unfindable in the set. Solutions include a stable hash per root class/strategy, placing entities into collections after IDs exist, or using an immutable business key if the domain has one.

### 10.5. Tests Running Only With Initialized Entities

A unit test calls `em.find(CardPayment.class, id)`, observes `getClass() == CardPayment.class`, and concludes class comparison is safe. Yet production code fetching an association or calling `getReference(Payment.class, id)` can produce a proxy. Test both loaded paths and uninitialized proxies, with open and closed sessions, to understand API boundaries; test scope depends on the project and test phase.

## 11. Proper Checking in a Service: A Complete Example

Suppose an API returns card payment details. Requirements:

1. Payment ID must exist.
2. That Payment ID must be a `CardPayment`.
3. Fetch only needed data within the transaction.
4. Controller receives a DTO and holds no proxies.

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.hibernate.Hibernate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentQueryService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public CardPaymentView getCardPayment(long id) {
        Payment payment = entityManager.find(Payment.class, id);

        if (payment == null) {
            throw new PaymentNotFoundException(id);
        }

        Payment actual = (Payment) Hibernate.unproxy(payment);

        if (!(actual instanceof CardPayment card)) {
            throw new WrongPaymentTypeException(id);
        }

        return new CardPaymentView(
                card.getId(),
                card.getCardLast4(),
                card.getAmountMinor()
        );
    }
}

public record CardPaymentView(
        Long id,
        String cardLast4,
        long amountMinor
) {}
~~~

`PaymentNotFoundException` and `WrongPaymentTypeException` are hypothetical domain exceptions. The example also assumes the entity has the corresponding getters. Spring manages transactions and the `EntityManager` proxy per typical JPA integration. `readOnly = true` is a hint to the transaction manager/provider, not a replacement for permission checks or an absolute database write lock.

If the application already knows the exact type and only accepts `CardPayment`, it can query the **subtype directly**:

~~~java
CardPayment card =
        entityManager.find(CardPayment.class, id);

if (card == null) {
    // No CardPayment with this ID under the active mapping.
}
~~~

This is usually clearer when the requirement is "find a card payment," but remember: if the root ID exists under another subtype, `find(CardPayment.class, id)` can return `null`. To distinguish "no Payment" from "Payment exists with a different type," check the root if the API contract requires two distinct errors.

### 11.1. Why Does the Method Return a DTO?

Once the transaction ends, `CardPaymentView` holds plain values with no session dependency. Controllers can serialize, compare, pass across threads, or send messages without accidentally triggering SQL. If entity type is needed, the view can carry a domain-defined type code `"CARD"` rather than a runtime `Class<?>`.

### 11.2. Do Not Rely on `toString()` and Logs to "Verify Class"

Some IDEs, debuggers, or loggers automatically call getters/`toString` to display objects. This can accidentally initialize proxies. Hence the phenomenon "when debugging it shows the right subtype, in normal runs it fails" is not rare. Observe via SQL logs and explicit proxy state rather than how a debugger renders the entity.

## 12. Proxies, Bytecode Enhancement, and Class Design Constraints

Hibernate typically needs to generate proxy subclasses for lazy entities. Therefore the following Java elements can affect proxy-based lazy loading:

- **`final` entity classes** cannot be subclassed under class-inheritance proxying.
- `final` methods may not be intercepted by a subclass proxy the way overridable methods are.
- Entities should have a no-arg constructor with visibility suitable for JPA/Hibernate.
- Entities that cannot be extended via proxies may require another mechanism or exhibit different fetch behavior.
- Hibernate bytecode enhancement provides lazy-loading mechanisms via interception on enhanced classes and does not always use the same subclass-proxy objects.

Do not infer that "every entity is a subclass proxy" or "every lazy association must work identically." Examples in this article primarily illustrate the common **runtime proxy subclass mechanism** and the equality/type-check risks encountered with it.

**Entity equality should be a clear business contract, independent of whether a specific mapping today uses subclass proxies.**

## 13. Specific Notes When Using `JOINED`, `SINGLE_TABLE`, and `TABLE_PER_CLASS`

### 13.1. `JOINED`

Subclasses share the root's primary key. A `Payment(id=42)` may actually be a `CardPayment` even though the initial reference is a root proxy. To determine the subtype, Hibernate may have to inspect child tables/discriminators. Root-ID comparison logic can fit because the root ID identifies the entity in the hierarchy; checking subtype via `instanceof` on a root proxy is unreliable.

### 13.2. `SINGLE_TABLE`

Subtypes reside in one table and usually have a discriminator. Discriminator data tells Hibernate the subclass once the row has been read, yet `getReference(Payment.class, id)` may not have read that row yet. Thus the same risk applies when comparing strict Java classes or calling `instanceof` directly on a root proxy.

### 13.3. `TABLE_PER_CLASS`

Each concrete entity has its own table, and polymorphic root HQL queries may use multiple sources/`UNION` depending on the dialect. ID generation must guarantee identity fitting the hierarchy. Do not apply a "unique root ID" `equals` rule from `JOINED` straight over if table ID designs can collide; the equality contract must account for entity type/namespace when needed.

### 13.4. Multi-Level Inheritance

~~~text
Payment
  └── OnlinePayment
        └── CardPayment
~~~

`getReference(OnlinePayment.class, id)` can create a proxy with base class `OnlinePayment` while the real entity is `CardPayment`. `instanceof OnlinePayment` may be true while `instanceof CardPayment` is not guaranteed true. Understand **which class the proxy was requested as**, rather than relying on the ID having a deeper subtype row to infer Java `instanceof` results.

## 14. References and Application Rules

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): sections on fetching, proxies, entity identity, and inheritance in Hibernate ORM.
- [Hibernate ORM `Hibernate` API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Hibernate.html): `getClass`, `unproxy`, `isInitialized`, and `initialize`.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `EntityManager.getReference`, `find`, entity identity, persistence context, and inheritance mapping.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): choose the right user guide/migration guide when upgrading from Hibernate 5 to 6 or changing bytecode enhancement.

When working with inherited entities, **do not equate "the class of the object you hold" with "the entity type stored in the database."** `Object.getClass()` and `instanceof` only know Java runtime structure; a proxy may be a class representing the hierarchy root. If you need the actual subtype, resolve it inside a transaction using the appropriate Hibernate API or query the subtype directly; if you only need entity identification, pick a stable identity rule by root/type/ID/tenant. This keeps equality compliant with the Java contract while avoiding hidden queries and lazy-loading errors in places that should work only with plain values.
