# Limitations of Auto-Generated `equals`, `hashCode`, or `toString` on Associations in Hibernate

In Java, IDEs, Lombok, and several code-generation tools can create `equals()`, `hashCode()`, or `toString()` with a single action or a few annotations. This is often convenient for **DTOs** or **value objects**. Yet for Hibernate/JPA entities, auto-generating those methods based on **all fields**—especially association fields—can cause logic bugs, unintended data loading, or infinite recursion.

The reason lies in the nature of ORM entities:

- An entity has **persistent identity**, tied to its database primary key and lifecycle state.
- An association may be represented by an unloaded **proxy** or **persistent collection**.
- The graph can have **bidirectional edges**: `Customer.orders` points to `PurchaseOrder`s, and each `PurchaseOrder.customer` points back to `Customer`.
- Entities are tracked and mutated across transactions; a database-generated key may not exist yet when the object is instantiated.
- Seemingly harmless getters can cause Hibernate to execute SQL if they touch a lazy association.

Therefore, **you should not automatically include associations in an entity's `equals`, `hashCode`, or `toString`**. This article explains why, demonstrates common anti-patterns with Lombok, and shows how to build safer methods aligned with your domain's identity policy.

## 1. Distinguishing the Three Methods and Their Responsibilities

First, understand that each method answers a distinct question.

| Method | Java Meaning | Special Consideration for Hibernate Entities |
|---|---|---|
| `equals(Object)` | Are two objects considered logically equal? | Does it accurately reflect entity identity across Sessions and proxies? |
| `hashCode()` | Distributes objects into hash structures like `HashSet`, `HashMap` | Does it stay stable as the entity transitions from transient to persistent? |
| `toString()` | Produces a textual representation for logging/debugging | Does it accidentally traverse associations, trigger SQL, loop, or leak data? |

A core Java rule: **if two objects are equal under `equals`, they must have the same `hashCode`**. In addition, the hash code of an object used as a `HashSet` element or `HashMap` key should stay stable while the object remains in that structure. `toString` does not participate in equality rules, yet it is frequently called during logging, debugging, or error formatting, making its side effects hard to predict.

For Hibernate entities, all three methods interact with the object graph, yet **should never treat the entire graph as part of identity**.

## 2. Example of a Bidirectional Relationship Graph

Consider two simple entities:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public List<PurchaseOrder> getOrders() { return orders; }
}

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer, String orderCode) {
        this.customer = customer;
        this.orderCode = orderCode;
    }

    public Long getId() { return id; }
    public Customer getCustomer() { return customer; }
    public String getOrderCode() { return orderCode; }
}
```

The bidirectional relationship looks like:

```mermaid
flowchart LR
    C["Customer #42"] -->|"orders: @OneToMany"| O1["PurchaseOrder #101"]
    C -->|"orders: @OneToMany"| O2["PurchaseOrder #102"]
    O1 -->|"customer: @ManyToOne"| C
    O2 -->|"customer: @ManyToOne"| C
```

In SQL, the `purchase_order` table has `customer_id` pointing to `customer.id`. In Java, however, the object graph has **outgoing and incoming** edges. That is the root of many bugs when using auto-generated methods.

If `Customer.equals()` compares `orders`, and then `PurchaseOrder.equals()` compares `customer`, the comparison loops back to the starting object. If `toString()` prints all fields of both classes, printing loops in the exact same way.

This is not a Hibernate-specific flaw; reference cycles are an inherent property of Java graphs. Hibernate amplifies the risk because associations can be lazy, loaded via SQL, and contain huge numbers of elements.

## 3. Why Is Lombok's `@Data` Dangerous on Entities?

Lombok `@Data` is a convenient annotation that typically bundles the behavior of:

- `@Getter` and `@Setter` for eligible fields.
- `@ToString`.
- `@EqualsAndHashCode`.
- `@RequiredArgsConstructor` per Lombok rules.

A seemingly concise example:

```java
import lombok.Data;
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Data
@Entity
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();
}
```

The problem is not that Lombok "doesn't know Hibernate." The problem is that **a generic method-generation policy over Java fields is insufficient to decide entity identity semantics and fetch behavior**.

If fields like `orders` are included in auto-generated methods, the following can occur:

1. `toString()` accesses the lazy collection just to write a log entry.
2. `equals()` traverses the entire collection and related entities.
3. `hashCode()` depends on the count/contents of orders; adding an order changes the hash.
4. Bidirectional relationships cause endless recursion back and forth across both sides.
5. Comparing or hashing entities can trigger a cascade of queries and throw `LazyInitializationException` outside a Session.
6. Mutable fields like `name` or `status` change, making equality/hashes unstable.

**Default recommendation:** avoid `@Data` on JPA entities. Choose only the specific methods/annotations you need, while deliberately writing equality rules and log representations.

`@Data` can still be useful for flat DTOs not tied to a persistence context, such as request/response objects holding plain values.

## 4. First Risk: `toString` Creates Reference Cycles

Suppose both entities use Lombok:

```java
@Data
@Entity
public class Customer {
    @Id
    private Long id;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();
}

@Data
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne
    private Customer customer;
}
```

The application logs:

```java
log.debug("Loaded customer: {}", customer);
```

If the auto-generated `toString` prints all association fields, the call chain can become:

```text
Customer.toString()
  -> Customer.orders.toString()
     -> PurchaseOrder.toString()
        -> PurchaseOrder.customer.toString()
           -> Customer.toString()
              -> Customer.orders.toString()
                 -> ...
```

The result can be a `StackOverflowError` or an extraordinarily expensive object rendering. Even when the collection was initially unloaded, trying to print the collection can trigger a query right before entering the cycle.

### 4.1. Not Limited to `@OneToMany`

The same risk arises with:

- Bidirectional `@OneToOne`: `User.profile` and `Profile.user`.
- Bidirectional `@ManyToMany`: `Student.courses` and `Course.students`.
- Tree relationships: `Category.parent` and `Category.children`.
- Graphs with many nodes and cycles, even without direct inverse mappings.

An acyclic graph can still be massive. Printing the entire `Customer.orders.lines.product.tags` chain creates huge strings and wastes CPU/memory even without infinite recursion.

### 4.2. What Should a Safe `toString` Print?

For an entity, a minimal log representation is usually enough:

```java
@Override
public String toString() {
    return "Customer{id=" + getId() + "}";
}
```

If more information is needed, include only basic attributes known to be safe, small, and free of sensitive data:

```java
@Override
public String toString() {
    return "PurchaseOrder{id=" + getId()
        + ", code='" + orderCode + "'}";
}
```

Do not print `customer`, `orders`, or `lines`. Nor should you default to printing full emails, phone numbers, tokens, payment details, or personal information in logs.

`toString` should be **cheap, predictable, and never alter data-loading behavior**.

## 5. Second Risk: `toString` Initializes Lazy Associations

Suppose `Customer.orders` has `fetch = FetchType.LAZY`:

```java
Customer customer = entityManager.find(Customer.class, 42L);
```

Fetching the customer does not necessarily load `orders`. Yet a `toString` like this can undo that:

```java
@Override
public String toString() {
    return "Customer{id=" + id + ", orders=" + orders + "}";
}
```

Even though `orders` was not accessed through its getter, string concatenation on the persistent collection forces the wrapper to render its elements, triggering collection initialization.

Inside an active transaction, consequences can include:

- An extra query reading hundreds or thousands of orders.
- From each order, `toString` continues accessing customer, order lines, or products.
- Performance suddenly degrades simply because logging was set to DEBUG.
- N+1 queries and unnecessary data loading just to emit diagnostic text.

Outside a Session, accessing an uninitialized lazy collection can throw:

```text
org.hibernate.LazyInitializationException
```

Thus, an error surfacing on a `log.debug(...)` line does not necessarily mean the preceding business query was wrong; the culprit can be `toString` loading the association itself.

### 5.1. Logging With Placeholders Does Not Guarantee Avoiding `toString`

```java
log.info("Customer = {}", customer);
```

In most logging frameworks, formatting the argument still calls `customer.toString()` when the message is actually built. Placeholders avoid manual string concatenation in some disabled-level cases, yet **do not make a dangerous `toString` safe**.

A clearer approach:

```java
log.info("Customer loaded, id={}", customer.getId());
```

When using Hibernate proxies, accessing the identifier is often supported without initializing the entire entity in common configurations; however, exact behavior depends on proxy type and access strategy. If logging must strictly avoid touching ORM state, take the ID from a DTO or a previously extracted primitive.

### 5.2. Debuggers Can Also Call `toString`

IDEs can display objects by evaluating `toString()`. If this method accesses associations, simply expanding a variable in the debugger can also:

- Emit SQL.
- Change when an association gets initialized.
- Throw errors because the Session is already closed.
- Cause observed behavior under debugging to differ from normal execution.

Thus, both loggers and debuggers are reasons to keep `toString` simple.

## 6. Third Risk: Auto-Generated `equals` Compares the Whole Graph

A commonly seen Lombok snippet:

```java
@EqualsAndHashCode
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    private String status;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
```

If Lombok uses those fields in equality, calling:

```java
orderA.equals(orderB);
```

does not compare only `id`. It can also compare:

- `status`: an attribute that changes with business state.
- `customer`: an association that may be a proxy or an entity from a different session.
- For other entities, `customer`'s related collections.

As a result, two objects representing **the same `purchase_order` row** loaded at two different times can be treated as unequal merely because `status` changed; or the comparison can hit the database to compare `customer`.

### 6.1. Entity Identity Differs From Value Equality

A DTO like:

```java
public record OrderSummary(
    Long orderId,
    String status,
    String customerName
) {}
```

is normally compared by **all values** of its three components; that semantics makes sense for a record.

The `PurchaseOrder` entity, however, represents **an identified record**. If order `#101` changes status from `CREATED` to `PAID`, it is still the same order by identity.

Therefore, `status` should generally not be part of entity `equals/hashCode`. Similarly, line item lists or associated customers should not automatically participate in determining order identity.

### 6.2. `equals` Traversing Associations Can Be Resource-Intensive

Example:

```java
boolean equal = customerA.equals(customerB);
```

If comparison automatically checks `orders`, Hibernate may have to load both collections and compare them using `List.equals` or `Set.equals`. With 10,000 orders, a simple equality check becomes a massive operation, even spawning nested queries.

Do not measure "are these two customers the same?" by comparing the entire object graph when the domain already has a stable identifier.

## 7. Fourth Risk: `hashCode` Mutates Inside `HashSet` or `HashMap`

Java hash structures place elements into buckets using `hashCode`. If the hash value changes while the element remains in a `HashSet`, a subsequent lookup may no longer find the element in its original bucket.

### 7.1. Problem When Hashing on a Mutable Attribute

```java
Customer customer = new Customer("Lan");
Set<Customer> set = new HashSet<>();

set.add(customer);

// If hashCode depends on name:
customer.rename("Lan Nguyen");

boolean found = set.contains(customer); // May be false.
```

The snippet illustrates a domain `rename` method; what matters is that the value used to compute the hash changed after `add`.

### 7.2. Problem When Hashing on a Key Generated After `persist`

Even if you select only the `id` field, an entity using `@GeneratedValue` typically has `id == null` when newly created:

```java
Customer customer = new Customer("Lan"); // id == null

Set<Customer> set = new HashSet<>();
set.add(customer);

// Persist may cause Hibernate to assign id.
entityManager.persist(customer);
entityManager.flush();

// If hashCode uses id, the hash may have changed.
boolean found = set.contains(customer);
```

If `hashCode` initially computed from `null` and later from `42L`, `HashSet` may fail to find the object even though that exact object sits inside the set.

When Hibernate assigns the ID depends on the key-generation strategy and transaction; some generators produce an ID immediately on `persist`, while others require early SQL or a flush. Either way, **the risk of the hash changing when the ID is assigned** must be accounted for.

### 7.3. Hashing on a Collection Is Even Riskier

```java
@EqualsAndHashCode
@Entity
public class Customer {
    @Id
    private Long id;

    @OneToMany(mappedBy = "customer")
    private Set<PurchaseOrder> orders = new HashSet<>();
}
```

If `hashCode` includes `orders`:

1. Calling `customer.hashCode()` can load a lazy collection.
2. Adding an order changes the customer's hash.
3. Computing the hash of each `PurchaseOrder` element can traverse back to `customer`.
4. Bidirectional relationships can cause recursive hashing until `StackOverflowError`.

For ORM entities, **never include multi-valued associations in `hashCode`**, whether `List` or `Set`.

## 8. Special Warning: Lombok `@EqualsAndHashCode(onlyExplicitlyIncluded = true)` on ID Alone May Still Fall Short

A commonly considered fix:

```java
@EqualsAndHashCode(onlyExplicitlyIncluded = true)
@Entity
public class Customer {

    @Id
    @GeneratedValue
    @EqualsAndHashCode.Include
    private Long id;
}
```

This keeps associations out of equality, yet **two problems** remain.

**Problem 1 — Unassigned ID.** Depending on the generated Lombok code, two newly instantiated entities both with `id == null` can be treated as equal if all compared fields are null:

```java
Customer a = new Customer();
Customer b = new Customer();

// We do not want two new objects, with no DB identity yet,
// to be considered the same customer.
```

**Problem 2 — Hash changes when ID is assigned.** If the hash code depends on `id`'s value, it can change after `persist`/`flush`, breaking `HashSet`/`HashMap` behavior as in Section 7.

Furthermore, an entity with a Hibernate proxy can have a different `getClass()` between the real object and the proxy; auto-generated equality methods must be evaluated against both proxy type and inheritance rules.

Hence, **"use only ID" is the right direction for identity, yet it does not mean a single Lombok annotation makes every lifecycle state safe**.

## 9. Entities Pass Through Lifecycle States

An entity can exist in several primary states:

| State | Description | Implication for Equality |
|---|---|---|
| Transient/new | New Java object, unmanaged; generated ID may be null | No established persistent identity yet |
| Managed/persistent | Tracked inside a persistence context, usually has an ID | Same PK in one persistence context usually yields the same Java object |
| Detached | Already has an ID, no longer managed by a Session | One row can have multiple Java instances across different Sessions |
| Removed | Marked for deletion in a unit of work | Java object still exists and ID usually remains; equality policy must stay clear |

Within a single persistence context, Hibernate usually ensures one entity identity maps to one managed instance. Yet two different sessions can produce two Java objects representing the same row:

```java
Customer first;
Customer second;

try (Session session1 = sessionFactory.openSession()) {
    first = session1.find(Customer.class, 42L);
}

try (Session session2 = sessionFactory.openSession()) {
    second = session2.find(Customer.class, 42L);
}

// first == second is usually false:
// two objects loaded from two different Sessions.
```

If the domain needs to recognize "these two objects are the same customer in the database," Java reference equality alone (default `Object.equals`) cannot do that. Yet overriding equality must also account for transient state and proxies.

There is no single `equals/hashCode` implementation optimal for **every entity type** and every domain; what is needed is defining a **consistent policy** for the entity being written.

## 10. Generated-ID Entity Approach: Equal Only When a Valid ID Exists

For an entity with a database-generated surrogate ID, a common policy is:

1. If it is the **same Java object**, `equals` returns `true`.
2. Two different objects both **without IDs yet** are never automatically considered equal.
3. If both have the same real entity type and **non-null, equal IDs**, they can be treated as representing the same persistent identity.
4. `hashCode` remains stable as the ID transitions from null to a value.
5. Never touch association fields, collections, names, or business status.

### 10.1. Example Implementation Accounting for Hibernate Proxies

The example below shows a Hibernate-specific policy (without claiming to be a mandatory template for every entity). It uses `HibernateProxy` to recognize the real entity class rather than relying directly on the proxy's `getClass()`:

```java
import jakarta.persistence.*;
import org.hibernate.proxy.HibernateProxy;
import java.util.Objects;

@Entity
@Table(name = "customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    protected Customer() {}

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    private static Class<?> persistentClass(Object value) {
        if (value instanceof HibernateProxy proxy) {
            return proxy.getHibernateLazyInitializer()
                        .getPersistentClass();
        }
        return value.getClass();
    }

    @Override
    public final boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (other == null) {
            return false;
        }
        if (persistentClass(this) != persistentClass(other)) {
            return false;
        }

        Customer that = (Customer) other;
        return getId() != null
            && Objects.equals(getId(), that.getId());
    }

    @Override
    public final int hashCode() {
        return persistentClass(this).hashCode();
    }

    @Override
    public String toString() {
        return "Customer{id=" + getId() + "}";
    }
}
```

Key points:

- `this == other` ensures an object always equals itself, even when ID is still null.
- `getId() != null` prevents two transient instances with null IDs from comparing equal.
- Comparing the real entity class avoids the common bug when one side is a proxy subclass.
- `hashCode()` is based on the **stable entity class**, not the newly generated ID, so it does not change merely due to `persist`.
- `orders` or other associations never appear in equality, hashing, or log output.
- `getId()` is used instead of reading the `id` field directly inside `equals`; on Hibernate proxies, the identifier getter often has dedicated handling.

`persistentClass` uses an internal/vendor Hibernate API, so it is **not portable to another JPA provider**. Marking equality methods `final` affects how proxies/bytecode enhancement interact, so in practice test with your exact proxy strategy, Hibernate version, and inheritance mapping. The example's goal is to make the policy explicit without hiding proxy complexity.

### 10.2. Trade-Off of Class-Based Hashing

Every `Customer` shares the same hash code because they share the same class. Under Java's contract, this is valid: **unequal objects are allowed to share hash codes**. However, a `HashSet` holding very many customers can experience frequent collisions, degrading lookup performance.

This is a deliberate trade-off to keep hashes stable from before to after ID assignment. If the application needs a very large hashed structure, consider:

- Using `Map<Long, Customer>` keyed by an existing, stable ID.
- Adding entities to `HashSet` only after identity has been assigned and no longer changes, if choosing a different policy.
- Using a genuinely immutable business key, if the domain has one.

Never choose a hash implementation just because it "produces fewer collisions" at the expense of correctness when an object changes its ID.

### 10.3. Should You Always Override `equals/hashCode` on Entities?

Not every JPA entity must override these two methods. If the application only compares references inside one persistence context and does not use entities as keys in collections needing cross-Session semantics, `Object`'s default may suffice.

However, when entities are placed into `Set`s, used in domain logic, or compared across persistence contexts, decide equality explicitly. Never let an IDE or Lombok pick an implicit policy in place of architectural intent.

## 11. Hibernate Proxies and the Limits of `getClass()` and `instanceof`

Hibernate frequently uses proxies to defer loading an association. An object may be an instance of a proxy subclass rather than the original entity class:

```text
Customer (entity class)
└── Customer$HibernateProxy$... (runtime proxy subtype)
```

Thus, a direct check:

```java
if (getClass() != other.getClass()) {
    return false;
}
```

can return false between a real `Customer` object and a proxy representing the same row, if the proxy is a generated subclass.

Conversely, using only:

```java
if (!(other instanceof Customer)) {
    return false;
}
```

usually lets proxies pass the type check, yet with **entity inheritance**, it can over-broaden equality across different child entity types if uncontrolled.

### 11.1. `Hibernate.getClass` and Proxy Initialization

Hibernate provides APIs to resolve the real class associated with a proxy. Some ways of calling `Hibernate.getClass(proxy)` can initialize the proxy depending on version/API; do not drop a call into `equals/hashCode` without understanding its data-loading behavior and assuming it is always cheap.

In the Section 10 example, `HibernateProxy.getHibernateLazyInitializer().getPersistentClass()` is used to obtain class metadata from the lazy initializer. Projects should verify behavior on their running Hibernate version and actual proxy/enhancement setup.

### 11.2. Inheritance Makes Equality Policy Harder

If `PremiumCustomer extends Customer` and both are entities in an inheritance hierarchy, the question "should same ID but different class be treated as equal?" depends on how Hibernate organizes identity and domain semantics.

Comparing the actual persistent class is a conservative choice. With inheritance models, define the identity scope and verify `equals` is **symmetric** and **transitive**:

- If `a.equals(b)` then `b.equals(a)` must also be true.
- If `a.equals(b)` and `b.equals(c)` then `a.equals(c)` must be true.

Do not put one implementation in the superclass and arbitrarily extend field equality in a subclass, as doing so easily breaks the contract.

## 12. Immutable Business-Key Equality: Another Option

Some entities have a business key that exists **before persisting** and is guaranteed unique and immutable throughout their lifetime. For example, `Country` identified by a domain-mandated ISO code:

```java
@Entity
@Table(name = "country")
public class Country {

    @Id
    @GeneratedValue
    private Long id;

    @org.hibernate.annotations.NaturalId
    @Column(name = "iso_code",
            nullable = false,
            unique = true,
            updatable = false,
            length = 2)
    private String isoCode;

    protected Country() {}

    public Country(String isoCode) {
        this.isoCode = Objects.requireNonNull(isoCode);
    }

    public String getIsoCode() {
        return isoCode;
    }
}
```

If every `Country` has a normalized, immutable ISO code protected by `UNIQUE` in the database, equality can be built around that code. Before doing so, ask:

1. Is the code **truly unique** and enforced by the DB?
2. Is the code assigned **before** the object enters a `HashSet`?
3. Can the code ever change due to business changes, rebranding, or migrations?
4. Do Java case-comparison rules match the DB?
5. Do child entities/inheritance require additional identity components?

`@NaturalId` is useful Hibernate metadata, yet it does not generate an `equals/hashCode` policy by itself. In particular, `@NaturalId(mutable = true)` is not a signal that the key is safe to hash. If a business key is mutable, hashing on it still risks changing.

### 12.1. Do Not Compare by Display Name

`Customer.name`, `Product.title`, or `User.displayName` are typically:

- Not unique.
- Mutable.
- Dependent on language/formatting.
- Not the true identifier of the record.

Avoid putting these fields into entity equality just because they "look like identity" to users.

### 12.2. Entities Differ From Value Objects

A `Money` with `amount` and `currency` naturally suits value-based equality:

```java
public record Money(BigDecimal amount, String currency) {}
```

Yet an `Invoice` with the exact same `amount` and `currency` as another invoice can still be **two separate invoices**, so they should never be treated as equal based on those two fields.

Lombok/record generation is very convenient for value objects; applying that same policy verbatim to entities confuses **value equality** with **record identity**.

## 13. With `@EmbeddedId` or `@IdClass`, Where Do Rules Differ?

Composite keys introduce two kinds of objects to distinguish:

1. **The key class** such as `OrderLineId`: a value object holding the identifying components.
2. **The entity** such as `OrderLine`: has a persistent lifecycle and uses the key class as its identifier.

The key class suits `equals/hashCode` over **all key components**:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    private Long orderId;
    private Long lineNo;

    protected OrderLineId() {}

    public OrderLineId(Long orderId, Long lineNo) {
        this.orderId = Objects.requireNonNull(orderId);
        this.lineNo = Objects.requireNonNull(lineNo);
    }

    public Long getOrderId() { return orderId; }
    public Long getLineNo() { return lineNo; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId)) return false;
        OrderLineId that = (OrderLineId) other;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNo);
    }
}
```

In the key class:

- `orderId` and `lineNo` are the very components of identity.
- These components should be treated as **business-immutable** after creation.
- There is no need to put the `PurchaseOrder` entity or `lines` collection into the key's `equals/hashCode`.
- Value equality is required so two key instances holding the same ID pair represent the same logical key.

The `OrderLine` entity using `@EmbeddedId` can choose an equality policy based on a valid `id`. However, if the embedded key has not been constructed yet or fields inside it are null, define the behavior for transient entities. Hashing on a mutating key object still risks breaking if the key is assigned or edited after the entity enters a `HashSet`.

For `@IdClass`, the key class also needs equality/hashing over its ID components, while the entity has its own rule depending on the domain.

**Do not infer that you can generate an entity's `equals/hashCode` by comparing all associations just because the entity's key is composite.** The key class and the entity do not play the same role.

## 14. `Set` Collection Associations Expose Equality Mistakes Faster

With `@ManyToMany`:

```java
@Entity
public class Student {

    @Id
    private Long id;

    @ManyToMany
    private Set<Course> courses = new HashSet<>();
}
```

A `Set` relies on elements' `equals/hashCode` to prevent duplicates and support `contains/remove`. If `Course.hashCode` depends on `Course.students`, adding a student to a course changes its hash and causes abnormal collection behavior.

Example dependency cycle:

```text
Student.hashCode()
 -> courses.hashCode()
    -> Course.hashCode()
       -> students.hashCode()
          -> Student.hashCode()
             -> ...
```

For Hibernate-managed collections, such mutations can also disrupt how the framework detects added/removed elements, especially with hash-backed collections. Never use collection associations as components of entity equality.

### 14.1. Bidirectional Helpers Must Also Be Careful

Example helper:

```java
public void enroll(Course course) {
    courses.add(course);
    course.getStudents().add(this);
}
```

If `courses` and `students` are `Set`s, calling `add` may need to compute hashes of `Course`/`Student`. If hashing traverses the related Sets, relationship management already recurses even before flushing.

What needs fixing is the **entity equality policy**, not blindly changing `Set` to `List` to hide the bug. Pick the collection type for business semantics, and design stable equality to support the chosen collection type.

### 14.2. Removing an Entity From a `Set` After ID Generation

If an object is added to a Set while its ID is null, and persisting assigns the ID, an ID-based hash can change and `remove` can fail. This is a pure Java collection problem, requiring no SQL or Hibernate bug to reproduce.

A pragmatic strategy is avoiding mutable managed entities as keys of long-lived collections; use identifiers or key value objects when possible. For domain collections that must hold entities in a `Set`, design and test equality/hashing across all lifecycle states.

## 15. Specific Capabilities and Limits of Lombok Annotations

Lombok can still be used with entities when its scope is controlled.

### 15.1. `@Getter`, `@Setter`: Relatively Independent of Equality

```java
@Getter
@Setter
@Entity
public class Customer {
    @Id
    private Long id;

    private String name;
}
```

Generating getters/setters does not auto-generate `equals/hashCode/toString`. Yet evaluate **setters for identifiers** and associations: not every field should be freely mutable. Many projects use only `@Getter` and explicit domain methods for valid state transitions.

### 15.2. `@ToString.Exclude` to Omit Associations

```java
import lombok.ToString;

@ToString
@Entity
public class Customer {

    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    @ToString.Exclude
    private List<PurchaseOrder> orders;
}
```

`@ToString.Exclude` excludes `orders` from `toString`. However, if someone later adds a new association and forgets to exclude it, the risk returns. In addition, a basic field holding sensitive data can still be printed.

**A better-controlled solution:** explicitly whitelist which fields are allowed in the string representation.

### 15.3. `@ToString(onlyExplicitlyIncluded = true)`

```java
import lombok.ToString;

@ToString(onlyExplicitlyIncluded = true)
@Entity
public class PurchaseOrder {

    @Id
    @ToString.Include
    private Long id;

    @Column(name = "order_code")
    @ToString.Include
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
```

Only `id` and `orderCode` are printed; the two associations are omitted from `toString` under this configuration.

Note that Lombok may invoke getters when generating methods depending on configuration. If the getter of an included field has complex or lazy logic, printing still has side effects. Therefore **include only safe basic fields** and know how code generation works in practice.

### 15.4. `@EqualsAndHashCode.Exclude` Does Not Solve the ID Lifecycle

```java
@EqualsAndHashCode
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    private String status;

    @EqualsAndHashCode.Exclude
    @ManyToOne
    private Customer customer;
}
```

Excluding `customer` avoids one hazard, yet `status` can still be included in equality/hashing, and `id` can still transition from null to a value. Thus **excluding associations is necessary but not sufficient** for sound entity equality.

### 15.5. `@NoArgsConstructor` for JPA

JPA typically requires a no-arg constructor with appropriate visibility (usually `public` or `protected`). With Lombok:

```java
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@Entity
public class Customer {
    // ...
}
```

Constructor annotations do not solve equality or lazy-loading issues. Do not use `@Data` just to get constructors/getters; pick individual annotations per actual need.

### 15.6. `@Builder` Can Create Entities With Unsynchronized Graphs

Builders do not directly generate `equals/hashCode/toString`, yet if combined with `@Data` or association collections, ensure the builder initializes default values and does not create bidirectional graphs with missing inverse links. Domain constructors/factories are usually clearer places to enforce invariants.

## 16. IDE Code Generation Carries the Same Risks

Even without Lombok, an IDE's **Generate equals()/hashCode()** or **Generate toString()** wizard may let you select all fields.

If you accidentally select `orders`, `customer`, `lines`, the generated Java code can still load associations or recurse. Example:

```java
@Override
public int hashCode() {
    return Objects.hash(id, name, orders);
}
```

This is an anti-pattern because:

- `name` can change.
- `orders` may be lazy or mutated.
- `orders.hashCode()` can invoke `PurchaseOrder.hashCode()`.
- Bidirectional cycles can lead to recursion or unexpected data loading.

Automated code generation does not replace design decisions. Only after defining your identity/logging policy should you pick fields and tooling.

## 17. `toString` Is Not a DTO or JSON Serialization Method

An approach to avoid:

```java
String responseBody = customer.toString();
```

`toString` is a representation for humans/debugging, **not an API data contract**. Do not use it to:

- Return HTTP responses with JSON or structured fixed text.
- Build cache keys or message queue keys.
- Serve as audit data required to be stable.
- Serialize object graphs across application versions.
- Log secrets or personal data.

If JSON is needed, build a DTO/record tailored to the requirement:

```java
public record CustomerSummary(
    Long id,
    String name,
    long orderCount
) {}
```

Then retrieve `orderCount` via a `COUNT` query or projection instead of calling `customer.getOrders().size()` just to assemble the DTO. This simultaneously avoids expanding the entity graph and avoids relying on `toString`.

### 17.1. JSON Serialization and `toString` Are Two Different Mechanisms

Jackson or similar serializers typically access fields/getters to build JSON; they do not use the entity's `toString` for every object by default. However, both share the risk of **traversing associations**:

- Printing full bidirectional relationships can cause cycles.
- Accessing lazy fields can trigger SQL.
- Produces huge output or leaks data.

Do not equate adding `@ToString.Exclude` with having controlled JSON serialization. Design dedicated DTOs or configure serialization separately.

## 18. Equality and Dirty Checking Are Two Different Responsibilities

Hibernate tracks entity changes via the persistence context and dirty checking. That **does not mean** Hibernate uses entity `equals()` to detect every field change.

Example:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class, 101L);

order.changeStatus("PAID");
```

If the entity is managed inside an appropriate transaction, Hibernate can inspect its snapshot and synchronize the `status` change on flush. You do not need to put `status` into entity `equals/hashCode` for Hibernate to know it changed.

With collections like `Set`, the Java equality/hash mechanics of **elements** can affect adding/removing and how the framework tracks collections. That is why proper entity equality matters especially for collection-valued associations—not a reason to put entire collections into entity equality.

### 18.1. Do Not Use `equals` to Check "Does Current Data Match the DB Snapshot?"

Two entities with the same `@Id` can have `equals() == true` even when one in-memory copy has unflushed changes. That is **correct if equality is defined by identity**, yet it says nothing about all field contents matching.

If you need to compare business content, define a dedicated method or snapshot DTO/value object:

```java
public boolean sameBusinessContent(OrderSnapshot other) {
    // Compare only the required business fields.
}
```

Separating this from `equals` avoids conflict between "same entity" and "same current contents."

## 19. Necessary Test Cases for Equality/Hashing

A policy is meaningful only when it holds across key JPA/Hibernate scenarios. For example, for an entity with a generated ID and persistent-identity `equals`:

| Scenario | Expected Behavior |
|---|---|
| A transient entity compared to itself | `true` |
| Two different transient entities, both with `id == null` | `false` |
| Two managed references with the same identity in one Session | `true` |
| A detached entity and a reloaded entity with same PK, same entity type | `true` under ID-based policy |
| Two entities with different PKs | `false` |
| Real entity and proxy representing the same row | Symmetric result matching the policy |
| `hashCode` before/after ID generation | Does not break `HashSet` if object spans that transition |
| Equality/hash on an entity with uninitialized LAZY associations | Does not proactively load collections just to compare |
| `toString` on an entity with a bidirectional graph | No recursion, does not load associations |
| Subtype comparison in inheritance | Does not violate symmetry/transitivity |

### 19.1. Testing Two Transient Entities

Illustrative JUnit example:

```java
@Test
void twoNewCustomersMustNotBeEqualByNullId() {
    Customer first = new Customer("Lan");
    Customer second = new Customer("Lan");

    assertNotEquals(first, second);
    assertEquals(first, first);
}
```

This case catches auto-generated equality bugs where two null keys are treated as equal.

### 19.2. Testing Hash Stability Across Persist

```java
@Test
void setMustStillContainEntityAfterIdIsAssigned() {
    Customer customer = new Customer("Lan");
    Set<Customer> set = new HashSet<>();

    set.add(customer);

    entityManager.persist(customer);
    entityManager.flush();

    assertTrue(set.contains(customer));
}
```

This test must run within a transaction/test infrastructure suitable for `EntityManager`. If `hashCode` depends on a generated ID, this test can catch hash changes breaking `contains`.

### 19.3. Testing `toString` Does Not Initialize Lazy Collections

In an integration test with real Hibernate, you can use the API:

```java
Customer customer = entityManager.find(Customer.class, id);

boolean before = Hibernate.isInitialized(customer.getOrders());
String debugText = customer.toString();
boolean after = Hibernate.isInitialized(customer.getOrders());

assertFalse(before);
assertFalse(after);
assertTrue(debugText.contains("Customer"));
```

This assumes the collection starts uninitialized in the test. `Hibernate.isInitialized` belongs to `org.hibernate.Hibernate` and serves to inspect lazy state; do not turn it into a business condition in application logic.

With a safe `toString` printing only ID/basic fields, this test catches regressions if someone accidentally adds an association to the method during a future refactor.

### 19.4. Testing Proxies Across Different Persistence Contexts

An integration test can:

1. Fetch `Customer` with `find` in one persistence context.
2. Fetch a reference or proxy with the same ID in another context.
3. Verify `a.equals(b)` and `b.equals(a)` yield the same result.
4. Observe whether the test unexpectedly initializes the proxy or throws `LazyInitializationException`.

Never claim an `equals` implementation works with proxies solely from a unit test calling `new Customer()`. This must be tested against the real Hibernate runtime if your policy involves proxies.

## 20. Practical Design Pattern: Separating Domain Identity, Value Objects, and Logs

A maintainable model clearly separates responsibilities:

```text
PurchaseOrder (@Entity)
  - id: Long                         # persistent identity
  - status: OrderStatus              # mutable state
  - customer: Customer               # association, excluded from equality
  - lines: List<OrderLine>           # collection, excluded from equality

OrderLineId (@Embeddable)
  - orderId: Long                     # identity component
  - lineNo: Integer                   # identity component
  - equals/hashCode over both values

OrderSummary (DTO/record)
  - id: Long
  - status: String
  - customerName: String
  - equals/hashCode over all DTO values if needed

Log:
  "orderId=101, status=PAID"          # selective info
```

Under this model:

- Entities use an identity policy independent of associations.
- Embeddable keys and value objects use value-based equality.
- DTOs can use records or Lombok `@Value` when appropriate.
- An entity's `toString` is not a place to expand the graph.
- The query layer decides which associations to load; logging never does.

### 20.1. Example Entity Using Lombok Selectively

```java
import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.ToString;
import java.util.ArrayList;
import java.util.List;

@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@ToString(onlyExplicitlyIncluded = true)
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @ToString.Include
    private Long id;

    @Column(name = "order_code", nullable = false)
    @ToString.Include
    private String orderCode;

    @Column(name = "status", nullable = false)
    private String status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    public void changeStatus(String nextStatus) {
        this.status = nextStatus;
    }

    // equals/hashCode decided separately per the project's
    // identity policy; not auto-generated over all fields.
}
```

This pattern reduces the risk of printing associations. Leaving equality un-overridden is **an independent decision**: using `Object`'s identity until the domain requires another rule. If the domain needs cross-Session comparison, add an appropriate manual implementation instead of turning on `@Data` for the whole entity.

### 20.2. Managing Associations Does Not Mean Putting Them in Identity

When the domain needs to link an order to a customer, it can expose a method:

```java
public void assignCustomer(Customer customer) {
    this.customer = Objects.requireNonNull(customer);
}
```

A helper updating a bidirectional association can keep `Customer.orders` and `PurchaseOrder.customer` consistent in memory, yet even when the association changes, the order's ID-based identity stays unchanged.

Never use `equals/hashCode` as a mechanism for bidirectional association synchronization. That is the job of domain methods and owning/inverse-side mapping.

## 21. Diagnosing Bugs From Auto-Generated Methods

| Symptom | Possible Cause | How to Check/Fix |
|---|---|---|
| `StackOverflowError` when logging an entity | `toString` traverses bidirectional associations | Remove associations from `toString`; use ID/basic fields |
| `StackOverflowError` when adding to a `Set` | `hashCode` loops through bidirectional `Set` associations | Define hashing independently of associations |
| `LazyInitializationException` in logging | `toString`/`equals`/`hashCode` reads lazy collections after Session close | Do not touch associations in these methods; log selectively |
| N+1 queries appear only when DEBUG is enabled | Logger or debugger formats the entire entity | Inspect `toString` and included fields |
| Two new entities are treated as equal | Generated equality compares null IDs | Handle transient identity; do not equate all null IDs |
| `HashSet.contains` returns false after `persist` | Hash based on ID assigned after adding to Set | Use a stable hash or change collection design |
| Hash changes when renaming/changing status | `equals/hashCode` includes mutable fields | Remove mutable state from entity identity |
| An entity and its proxy are unequal | Class comparison via raw `getClass()` | Design a proxy-aware policy and test it |
| `equals(a,b)` differs from `equals(b,a)` | Asymmetric inheritance/proxy/type checks | Fix equality policy and test both directions |
| Comparing two entities runs very slow queries | Equality checks associations or large collections | Compare only appropriate identity components |
| Logs contain sensitive data | `toString` prints all fields | Whitelist safe fields, mask data, and use DTO logging |
| `Set` in `@ManyToMany` behaves strangely | Entity equality/hash mutates with associations | Review identity policy and when elements are added |

### 21.1. How to Spot Lombok-Generated Code

If a stack trace contains frames like:

```text
Customer.toString(...)
PurchaseOrder.toString(...)
Customer.toString(...)
PurchaseOrder.toString(...)
...
```

inspect `@ToString`/`@Data` annotations and the relationships between entities.

If a stack trace contains:

```text
Customer.hashCode(...)
HashSet.add(...)
PurchaseOrder.hashCode(...)
Customer.hashCode(...)
...
```

inspect `@EqualsAndHashCode` and collection fields. You can view the *delomboked* code or use IDE/build-tool support to inspect Lombok-generated code and see exactly which fields are used. Not every project with different Lombok versions/configs generates methods identically when inheritance and custom methods are involved.

Do not fix it by deleting `@OneToMany` or changing fetch to EAGER: the root cause is usually **utility methods traversing associations they never should have inspected**.

## 22. Practice Exercise: Making a Lombok `@Data` Entity Safe

Given two initial entities:

```java
@Data
@Entity
public class BlogPost {

    @Id
    @GeneratedValue
    private Long id;

    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private Author author;

    @OneToMany(mappedBy = "post", fetch = FetchType.LAZY)
    private List<Comment> comments = new ArrayList<>();
}

@Data
@Entity
public class Author {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;

    @OneToMany(mappedBy = "author", fetch = FetchType.LAZY)
    private List<BlogPost> posts = new ArrayList<>();
}
```

### Tasks

1. Identify two paths that can cause infinite loops if `toString` prints all associations.
2. Explain why `title` should not be included in `BlogPost`'s `equals/hashCode` if the title can be edited.
3. Explain why including only `id` with Lombok does not necessarily solve the issue of two transient objects with `id == null`.
4. Propose a safe `toString` for `BlogPost`.
5. If using `HashSet<BlogPost>` before/after `persist`, what must be checked?
6. If an API needs to return the author's name and comment count, how should data be fetched without serializing the entire graph?

### 22.1. Suggested Answers

**Question 1.** Typical cycles:

```text
Author.toString()
  -> posts.toString()
     -> BlogPost.toString()
        -> author.toString()
           -> ...

BlogPost.toString()
  -> comments.toString()
     -> Comment.toString()
        -> post.toString()
           -> ...
```

The second cycle assumes `Comment` also has a `post` association and an auto-generated method printing that field.

**Question 2.** `title` is mutable business data. Two instances of the same blog post must still be the same entity by identity after editing the title, if the equality policy is persistent identity.

**Question 3.** Two new entities both with `id == null` can be misjudged by generated-ID equality; an ID-based hash can also change when the ID is assigned.

**Question 4.** Example:

```java
@Override
public String toString() {
    return "BlogPost{id=" + getId() + "}";
}
```

Or use `@ToString(onlyExplicitlyIncluded = true)` and include only `id`, after verifying how getters/proxies work in the project. Do not include `author` or `comments`.

**Question 5.** Check `set.contains(post)` after `persist`/`flush`, `hashCode` stability, equality of two objects with the same ID across two Sessions, and proxies. Do not blindly put mutable entities into a `HashSet` without defining a policy.

**Question 6.** Create a DTO:

```java
public record BlogPostSummary(
    Long postId,
    String title,
    String authorName,
    long commentCount
) {}
```

Use a projection/query selecting the needed columns and `COUNT` of comments or an appropriate aggregate query. Do not call `post.getComments().size()` across large sets or pass `post.getAuthor()` and `post.getComments()` straight into a serializer.

## 23. Knowledge Check Questions

**Question 1.** An `Invoice` entity has ID `42` and its `status` changes from `DRAFT` to `PAID`. If the equality policy is identity-based, what should `equals` between the invoice before and after the change reflect?

**Answer:** `Invoice` is still the same entity; changing status does not alter its identity.

**Question 2.** Why is `@ToString.Exclude` on an `orders` field insufficient if the entity also has a `paymentDetails` field containing sensitive information?

**Answer:** Excluding only handles `orders`; default generated `toString` can still print other fields. It is safer to whitelist fields allowed in logs.

**Question 3.** A Hibernate proxy and a real entity both represent PK `42`, yet `getClass()` differs. Does that prove they are two different records?

**Answer:** No. The proxy can be a runtime subclass. Equality must distinguish real type and identity per project policy.

**Question 4.** Should you add `@EqualsAndHashCode.Exclude` to all associations and keep all remaining scalar fields?

**Answer:** Not necessarily. Mutable scalars, late-generated IDs, or non-unique fields can still break equality/hashing. An overall identity policy is needed.

**Question 5.** Why does `OrderLineId`'s `equals` usually compare the entire key pair, whereas `OrderLine`'s `equals` should not compare the `product.tags` collection?

**Answer:** `OrderLineId` is an identifying value object composed of key components; `OrderLine` is an entity with a lifecycle, where associations do not constitute identity and can be lazy/mutable.

## 24. Principles to Remember

1. **Hibernate entities are not DTOs or value objects.** Do not automatically apply all-field equality.
2. **Avoid `@Data` on entities.** Use Lombok annotations selectively; do not let tools decide identity automatically.
3. **Do not include associations in `equals/hashCode/toString`** without a special, tightly controlled domain reason; especially dangerous with bidirectional relationships.
4. **`toString` must be short, safe, and never load the graph.** Print only ID or explicitly permitted basic fields; never print sensitive data.
5. **`equals` must reflect a clear identity policy.** Account for two transient objects, managed/detached objects, inheritance, and Hibernate proxies.
6. **`hashCode` must align with `equals` and stay stable while the object sits in hash structures.** Generated IDs and mutable state are the two biggest sources of risk.
7. **Composite keys/value objects can use component-value equality**, yet entities still need their own identity policy.
8. **Do not tweak lazy loading or fetch types to hide utility-method bugs.** Fix the methods that needlessly traverse associations.
9. **Test with real Sessions/proxies/`HashSet`s** if functionality relies on equality across transactions.
10. **Use DTOs/projections for APIs and reports**, rather than entity `toString` or serializing whole graphs.

Whenever a code-generation tool offers to put every field into `equals`, `hashCode`, or `toString`, ask: **does that field truly identify the entity, can it change during the lifecycle, and could accessing it load a Hibernate association?** If you cannot answer all three cleanly, exclude that field from these methods. Doing so keeps entity identity stable, prevents unexpected query costs, and keeps bidirectional object graphs safe.
