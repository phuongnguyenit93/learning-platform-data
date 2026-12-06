# No-Argument Constructor and Entity Instantiation

In ordinary Java, we often construct objects with a parameterized constructor to guarantee valid data from the start:

```java
Customer customer = new Customer("Nguyễn An", "an@example.com");
```

However, when retrieving data from a database, the application normally does not call that constructor directly:

```java
Customer customer = entityManager.find(Customer.class, 42L);
```

In the second statement, **the JPA provider must be able to create an instance of `Customer`** and then restore its state from the columns of the data row. That is why a JPA entity needs a **no-argument constructor** (*no-arg constructor*, often called *no-args constructor*).

This lesson focuses on the constructor requirement in the Java Persistence API architecture (JPA, now standardized as **Jakarta Persistence**), how providers instantiate entities, and how to design entities that remain JPA-compatible while preserving business rules.

## 1. Why Does JPA Need to Instantiate Entities Itself?

Consider the `customers` table:

| id | full_name | email |
| ---: | --- | --- |
| 42 | Nguyễn An | an@example.com |
| 73 | Trần Bình | binh@example.com |

We want each row to be represented by a Java object of class `Customer`.

When writing:

```java
Customer customer = entityManager.find(Customer.class, 42L);
```

The JPA provider must coordinate several tasks:

1. Identify the entity to load by class `Customer` and primary key `42`.
2. Check the persistence context to see whether an entity with this identity is already managed.
3. If a query is needed, fetch data from the database and create a corresponding instance.
4. Populate the row values into the mapped attributes.
5. Track the instance in the persistence context and invoke any appropriate callbacks.

Expressed conceptually:

```text
Application
  │
  │ entityManager.find(Customer.class, 42L)
  ▼
JPA provider
  │
  ├── Check persistence context
  │      └── Already managed? → return existing managed instance
  │
  └── Need to load from DB
         │
         ├── SELECT ... FROM customers WHERE id = 42
         ├── Create Customer instance
         ├── Restore id, fullName, email
         └── Put into managed state
                    │
                    ▼
             Customer object
```

The diagram above is a mental model and does not prescribe the exact order of every internal operation. A provider may use reflection, bytecode enhancement, proxies, or other optimizations. **The key contract** is that the entity class must provide a valid instantiation path under the specification; the application should not depend on the specific instantiation algorithm of one provider.

If a class only has a constructor requiring `fullName` and `email`, the provider has no general, standardized way to know which arguments to pass to that constructor. A no-argument constructor solves this problem.

## 2. Standard JPA Requirements for Constructors

For an **entity class**, the standard rule in the JPA/Jakarta Persistence specification is:

> An entity must have a no-argument constructor with **`public` or `protected`** access; the entity is still allowed to declare additional constructors.

Compliant example:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String fullName;

    protected Customer() {
        // Constructor for JPA.
    }

    public Customer(String fullName) {
        this.fullName = fullName;
    }
}
```

In this example:

- `protected Customer()` allows the JPA provider to instantiate the entity as required by the specification.
- `public Customer(String fullName)` allows the application to create customers through a controlled business API.
- `@Id` identifies the entity's identifier field; it does not replace the constructor requirement.
- JPA does not require all persistent fields to be passed into a constructor.

### Why Prefer `protected`?

A `public` no-args constructor is still valid:

```java
public Customer() {}
```

However, it allows any code anywhere to write:

```java
Customer customer = new Customer();
```

Right afterward, `fullName` may remain unset, leaving the object in an invalid business state. If business rules require creating a customer only when a name is provided, keeping the no-argument constructor `protected` is usually the more practical choice.

`protected` does not make the constructor completely unreachable from all application code: classes in the same package and subclasses can still call it under Java rules. Nonetheless, it makes the entity's public creation API clearer.

### Is `private` Allowed?

The following snippet **does not meet the portable requirement of the JPA standard**:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private Customer() {}
}
```

Some versions/configurations of Hibernate can instantiate objects via proprietary mechanisms even when the constructor is `private`. That **does not mean every JPA provider must support it**, and it can also interfere with proxy mechanisms.

To design entities based on the Jakarta Persistence contract and keep them easy to migrate across providers, use `protected` or `public`.

| Constructor | Has Parameters? | Meets Standard JPA No-Args Requirement? | Notes |
| --- | --- | --- | --- |
| `public Customer()` | No | Yes | Public to all application code |
| `protected Customer()` | No | Yes | Usually preferred |
| `Customer()` (package-private) | No | Not per standard contract | Some providers may support outside the standard |
| `private Customer()` | No | Not per standard contract | Provider-dependent; may affect proxies |
| `public Customer(String name)` | Yes | No, if alone | May exist **in addition** to the no-args constructor |

## 3. Java's Automatic Constructor Rule: A Common Source of Bugs

Java has an easily misunderstood behavior: **the compiler automatically generates a default no-argument constructor only if the class declares no constructors at all**.

### Case A: No Constructor Written Yet

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String fullName;
}
```

The class has a default constructor supplied by Java. Since `Customer` is a `public` class declaring no constructors, the default constructor also has appropriate visibility. In this example, the no-args requirement is satisfied without writing one manually.

However, to express intent clearly and avoid errors when parameterized constructors are added later, many teams proactively declare:

```java
protected Customer() {}
```

### Case B: Adding a Parameterized Constructor

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String fullName;

    public Customer(String fullName) {
        this.fullName = fullName;
    }
}
```

As soon as `Customer(String fullName)` is declared, the compiler **no longer generates** `Customer()`. The class above lacks a no-argument constructor. The fix is to explicitly add it:

```java
protected Customer() {}

public Customer(String fullName) {
    this.fullName = fullName;
}
```

Do not confuse **not declaring a constructor** with **having no no-args constructor**: before adding a parameterized constructor, the class had a default constructor; afterward, it no longer does.

### Case C: Using `this(...)` or `super(...)`

The no-argument constructor may call another constructor via `this(...)` if appropriate, but avoid forcing JPA through logic meant only for creating new objects:

```java
protected Customer() {
    this("UNKNOWN"); // May cause confusing state during hydration.
}
```

The provider may overwrite `fullName` with database values after the constructor runs. If the constructor writes audit logs, emits domain events, generates new codes, or calls services, those side effects are not intended during entity loading.

**Common practice:** keep the no-args constructor empty or perform only truly safe internal state initialization.

## 4. Designing an Entity with a No-Arg Constructor While Protecting Business Rules

A well-designed entity often has **two initialization paths serving two purposes**:

- The JPA provider uses the no-args constructor to obtain an instance and restore state from the database.
- Business code uses a constructor/factory accepting required data to create a valid new entity.

A fuller example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    @Column(name = "email", nullable = false, length = 240)
    private String email;

    protected Customer() {
        // Used by JPA to instantiate when loading the entity.
    }

    public Customer(String fullName, String email) {
        this.fullName = requireText(fullName, "fullName");
        this.email = requireText(email, "email");
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must not be blank"
            );
        }
        return value.trim();
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public void changeEmail(String newEmail) {
        this.email = requireText(newEmail, "email");
    }
}
```

Key highlights:

1. **Do not make `id` a creation parameter.** In this example, the primary key is database-generated via `GenerationType.IDENTITY`; JPA coordinates fetching the ID upon saving.
2. **Provide `protected Customer()`** so the provider satisfies the instance-creation requirement.
3. **The public constructor validates inputs**, preventing new customers from being created with blank names or emails through the business API.
4. **Do not expose setters for every field.** The `changeEmail()` method clearly expresses the business operation and validation point.
5. **Mapped fields are not declared `final`** to avoid violating portable entity model constraints and to allow the provider to restore state.

In the example, `@Column(nullable = false)` describes mapping/schema metadata. An actual `NOT NULL` constraint is needed in the database, and Jakarta Bean Validation can be combined as needed to guarantee integrity. Constructor validation should not be treated as the sole line of defense for all data write paths.

### Business Constructors Do Not Have to Be `public`

When you want factory methods that express domain intent, you can use:

```java
@Entity
public class Account {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String ownerName;

    protected Account() {}

    private Account(String ownerName) {
        if (ownerName == null || ownerName.isBlank()) {
            throw new IllegalArgumentException("ownerName");
        }
        this.ownerName = ownerName.trim();
    }

    public static Account openFor(String ownerName) {
        return new Account(ownerName);
    }
}
```

Call site:

```java
Account account = Account.openFor("Nguyễn An");
entityManager.persist(account);
```

The application can use a factory with a domain-meaningful name; JPA still has the required no-argument constructor. Deciding between a public constructor and a static factory is a domain design choice, not a mandatory JPA rule.

## 5. When Is an Entity Created, and What Is Its State?

An entity object can come into existence in several ways:

| How It Appears | Who Requests Creation? | Initial / Subsequent Persistence State |
| --- | --- | --- |
| `new Customer(...)` | Application code | **New/transient**, not yet managed |
| `Account.openFor(...)` | Application factory | **New/transient**, not yet managed |
| `entityManager.persist(entity)` | Application code asks JPA to manage an existing object | Becomes **managed** per JPA rules |
| `entityManager.find(Customer.class, id)` | Provider returns an instance by ID | Returns a managed entity or `null` if not found |
| JPQL returning an entity | Provider processes query | Entities in results are typically managed in the persistence context |
| `entityManager.getReference(Customer.class, id)` | Application requests an entity reference | Provider may return a reference/proxy without querying all data yet |
| `entityManager.merge(detached)` | Application requests state merging | Returns a managed instance; the passed object may remain detached |

Key distinction: **the no-args constructor is the mechanism that enables creating an instance; it does not determine whether the entity is managed by JPA**.

Example:

```java
Customer a = new Customer("Nguyễn An", "an@example.com");
// a is an ordinary Java object, not yet in the persistence context.

entityManager.persist(a);
// a becomes managed in the appropriate persistence context.
```

Calling `new` does not automatically trigger an `INSERT`. Conversely, calling `find()` does not necessarily instantiate a new object if an entity with the same identity already exists in the persistence context.

### Creation Flow and Loading Flow Have Different Purposes

```text
Business creation:
new Customer(name, email)
          │
          ├── Validate input data
          └── persist() → managed → flush/commit → INSERT

Loading from database:
entityManager.find(Customer.class, id)
          │
          ├── Provider checks for existing managed instance
          └── Or reads DB, creates/restores entity → managed
```

Because these two flows differ, never use the no-argument constructor to generate a new order code, send a welcome email, check status from an external service, or perform business logic meant exclusively for **new creation**.

## 6. Does JPA Call the Business Constructor When Loading an Entity?

Suppose:

```java
public Customer(String fullName, String email) {
    this.fullName = requireText(fullName, "fullName");
    this.email = requireText(email, "email");
}
```

When loading a row from the DB, JPA **has no contract requiring it to call this constructor with the corresponding columns**. Preparing a loaded entity is different from the application calling a parameterized constructor.

Conceptual model:

```text
[1] Instantiate via a mechanism supported by the provider
                │
                ▼
[2] Instance has Java fields in default state
                │
                ▼
[3] Restore mapped state from database data
                │
                ▼
[4] Trigger lifecycle callbacks per specification
                │
                ▼
[5] Application uses the loaded managed entity
```

Do not write logic expecting that "the parameterized constructor will run again every time the entity is read from the DB". If the business constructor contains important validation rules, ensure those rules are also enforced by database constraints, state-mutating operations, and appropriate validation mechanisms.

### Do Not Rely on Internal Instantiation Order or Behavior

A JPA provider may use reflection, subclass proxies, or bytecode enhancement. How many times a particular constructor runs is not a standard metric for counting entity loads. On a `find()` call, the provider may return an existing managed instance without creating a new object.

Misguided example:

```java
protected Customer() {
    System.out.println("Loaded a Customer!");
}
```

That log statement is not a standard event for "just loaded a row from the DB". It relates to instance creation and may not happen on every query.

## 7. Field Access and Property Access Affect State Restoration

JPA has two common state access strategies:

- **Field access:** mapping annotations are placed on fields; the provider reads/writes fields directly.
- **Property access:** mapping annotations are placed on JavaBeans getters; the provider reads/writes via properties.

### 7.1. Field Access

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String fullName;

    protected Customer() {}

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public String getFullName() {
        return fullName;
    }
}
```

`@Id` is on the **field**, so by default the entity's mapping uses field access. The provider can restore `fullName` via the field without calling any business setter.

If we add:

```java
public void rename(String newName) {
    if (newName == null || newName.isBlank()) {
        throw new IllegalArgumentException("newName");
    }
    this.fullName = newName.trim();
}
```

then `rename()` only runs when application code calls it, not as a default callback when the database loads the entity.

### 7.2. Property Access

```java
@Entity
@Access(AccessType.PROPERTY)
public class Customer {
    private Long id;
    private String fullName;

    protected Customer() {}

    @Id
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    protected void setFullName(String fullName) {
        this.fullName = fullName;
    }
}
```

Under property access, the provider uses the corresponding accessors to access persistent properties. Setters must therefore be suitable for data restoration. Avoid placing side effects such as sending emails, calling APIs, issuing tokens, or publishing domain events inside mapped setters.

**A no-argument constructor is still required for both field access and property access.** Choosing the access strategy only determines how persistent state is read and written; it does not replace the instance-creation requirement.

`@Access` can be used to specify the access type explicitly; when mixing field/property mappings, follow JPA's explicit rules rather than moving annotations arbitrarily.

## 8. Role of Lifecycle Callbacks: `@PostLoad`, `@PrePersist`

When lifecycle processing is needed for an entity, JPA provides dedicated callbacks. They help separate **Java object instantiation** from **persistence management events**.

Example:

```java
import jakarta.persistence.*;

@Entity
public class Product {
    @Id
    private Long id;

    @Column(nullable = false)
    private String displayName;

    @Transient
    private String normalizedName;

    protected Product() {}

    public Product(String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("displayName");
        }
        this.displayName = displayName.trim();
        updateNormalizedName();
    }

    @PostLoad
    private void afterLoad() {
        updateNormalizedName();
    }

    private void updateNormalizedName() {
        normalizedName = displayName == null
            ? null
            : displayName.trim().toLowerCase(java.util.Locale.ROOT);
    }

    public String getNormalizedName() {
        return normalizedName;
    }
}
```

`@Transient` in the example tells JPA that `normalizedName` **is not mapped as persistent data**. `@PostLoad` allows recomputing the auxiliary value after persistent state has been restored from the DB.

Notes:

- `@PostLoad` is not a constructor and does not replace the no-args constructor.
- Callbacks should not perform heavy I/O, issue arbitrary queries, or cause uncontrolled side effects.
- If `displayName` can change while the entity is managed, `normalizedName` must be updated in the mutating method or computed at access time.
- Callbacks such as `@PrePersist` or `@PreUpdate` serve different purposes from `@PostLoad`: they relate to events occurring before their respective persistence operations.

If you use a constructor to initialize a transient field based on a persistent field, the transient value computed before hydration may no longer be accurate. `@PostLoad` or on-demand computation is usually more appropriate.

## 9. No-Argument Constructors in Inheritance

The constructor requirement is also subject to Java inheritance rules. When a subclass is instantiated, the superclass constructor is invoked up the chain.

Example:

```java
import jakarta.persistence.*;

@MappedSuperclass
public abstract class BaseEntity {
    @Id
    @GeneratedValue
    private Long id;

    protected BaseEntity() {
        // Allows entity subclasses to initialize.
    }

    public Long getId() {
        return id;
    }
}
```

Inheriting entity:

```java
@Entity
public class Category extends BaseEntity {
    @Column(nullable = false)
    private String name;

    protected Category() {
        super();
    }

    public Category(String name) {
        super();
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name");
        }
        this.name = name.trim();
    }

    public String getName() {
        return name;
    }
}
```

Here:

- `BaseEntity` is annotated with `@MappedSuperclass` to share the `id` mapping; by itself it is not an entity that can be queried directly.
- `BaseEntity` has a `protected` no-args constructor for subclasses to invoke.
- `Category` also has a no-args constructor for JPA.
- The `Category(String)` constructor supports creating new objects with name validation rules.

### What If the Superclass Has No No-Argument Constructor?

```java
public abstract class AuditedObject {
    protected AuditedObject(String source) {
        // ...
    }
}

@Entity
public class Order extends AuditedObject {
    @Id
    private Long id;

    protected Order() {
        // Java tries to call super(), but the superclass has no such constructor.
    }
}
```

This is a **Java compilation error**: the `Order()` constructor implicitly calls `super()`, whereas the superclass only provides `AuditedObject(String)`.

It can be fixed by adjusting the superclass design or having the subclass call an appropriate constructor:

```java
protected Order() {
    super("JPA");
}
```

However, passing a dummy value just to satisfy a superclass constructor can make domain data confusing. In an entity hierarchy, the better approach is usually to design the superclass with a suitable no-argument constructor and let business code set required attributes via public constructors or factories.

**Simply having a no-args constructor on the superclass is not enough:** the concrete entity itself must still have a valid no-argument initialization path. Whenever a class declares parameterized constructors, proactively add a no-args constructor for that entity.

## 10. Constructors and Lazy Proxy Mechanisms

Some JPA providers use **proxies** or bytecode enhancement to support lazy loading. For example, an association declared as:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

When loading `Order`, the provider may represent `customer` with an object capable of deferring reading the full state until the application accesses it.

One way to implement a proxy is to generate a subclass of the entity and intercept method calls to trigger loading. Therefore, beyond the standard constructor requirement, a provider may impose practical requirements on visibility, subclassability, and overridable methods.

Points to remember:

- A `protected` constructor allows a subclass to call the parent constructor under Java rules.
- A `private` no-args constructor can interfere with subclass proxy strategies, in addition to failing JPA's portable requirement.
- A `final` entity, `final` methods, or `final` persistent fields conflict with traditional portable entity constraints and can cause issues for proxies/enhancement.
- Do not assume all providers generate the same kind of proxy or issue SQL at the exact same moment.
- Do not inspect an entity's `getClass()` assuming it is always the original class rather than a proxy subclass; when checking types and identity, consider approaches compatible with your provider.

The no-argument constructor addresses object creation; **lazy loading remains a separate mechanism** with persistence context and query boundaries that must be understood thoroughly.

## 11. Lombok and Annotations That Can Easily Strip an Entity's Valid Constructor

Lombok reduces boilerplate, but it alters constructors at compile time. Because JPA has specific constructor requirements, you must recognize which annotations generate or suppress the default constructor.

### 11.1. `@AllArgsConstructor` Can Remove the Default No-Args Constructor

```java
import lombok.AllArgsConstructor;

@Entity
@AllArgsConstructor
public class Customer {
    @Id
    private Long id;

    private String fullName;
}
```

When Lombok generates a constructor taking all fields, the class can no longer rely on Java's automatically generated default no-args constructor. To keep the entity portable, add a no-args constructor:

```java
import lombok.AccessLevel;
import lombok.NoArgsConstructor;

@Entity
@NoArgsConstructor(access = AccessLevel.PROTECTED)
public class Customer {
    @Id
    private Long id;

    private String fullName;

    public Customer(String fullName) {
        this.fullName = fullName;
    }
}
```

In the second example, Lombok generates a `protected` no-argument constructor. The parameterized constructor is written manually to express and validate business data.

### 11.2. `@Builder` Does Not Automatically Satisfy JPA Requirements

Builders are useful for certain data types, but `@Builder` is not a JPA annotation and should not be treated as a guarantee of a no-args constructor. If a Lombok builder is applied in a way that generates a parameterized constructor, the entity may lose its default constructor.

Additionally, a builder can allow constructing objects missing required fields if proper validation/factories are not in place. "Being able to build an object" should not be mistaken for guaranteeing domain invariants.

### 11.3. Be Careful with `@NoArgsConstructor(force = true)`

Lombok's `force = true` option can forcibly initialize `final` fields with default values when no compatible constructor exists. This does not make an entity model with `final` persistent fields portable, nor does it guarantee that JPA will manage them properly.

For JPA entities, design fields and mappings according to JPA's requirements rather than using a forced constructor to patch an incompatible immutable design.

### 11.4. `@Data` and `@Value` Are Not Safe Default Choices

`@Data` generates methods such as `equals()`, `hashCode()`, `toString()`, and setters based on fields according to Lombok's rules. For JPA entities, this can cause issues because:

- `equals()` and `hashCode()` may depend on IDs generated after `persist` or on mutable collections.
- `toString()` may access lazy relationships, causing unintended SQL or infinite recursion across bidirectional associations.
- Setters are exposed more broadly than business intent allows.

`@Value` typically generates an immutable class/fields with `final`, which is unsuitable for portable entity representation. Entities and immutable DTOs serve different purposes; do not apply the same Lombok annotation set to both without considering persistence lifecycle.

## 12. Java Record, DTO, and Entity: Do Not Equate Them

Java records are very well suited for representing output data:

```java
public record CustomerSummary(
    Long id,
    String fullName
) {}
```

A record has a constructor matching its components and is commonly used as a DTO, such as in JPQL constructor projections:

```java
List<CustomerSummary> summaries = entityManager.createQuery(
    "SELECT NEW com.example.CustomerSummary(c.id, c.fullName) " +
    "FROM Customer c",
    CustomerSummary.class
).getResultList();
```

However, **a Java record is not a portable choice for an ordinary JPA entity**, because a record is `final`, its component fields are immutable, and its constructor model does not match entity requirements.

Key distinctions:

| Object Kind | Needs a JPA Entity No-Args Constructor? | Appropriate Initialization |
| --- | --- | --- |
| `@Entity Customer` | Yes | `protected`/`public` no-args and business constructor/factory |
| Java record DTO | Not per entity requirements | Record's canonical constructor |
| Projection DTO class | Not per entity requirements | Constructor matching query projection data |
| Java service | No | Constructor for dependency injection |
| `@Embeddable` | Separate mapping rules per Jakarta Persistence version | Check the exact specification and provider in use |

Do not modify a well-working DTO just to add a no-argument constructor if the DTO is not managed by JPA as an entity.

### Note on Kotlin

Kotlin classes are `final` by default and primary constructors take parameters; this differs from traditional Java entity classes. When using Kotlin with JPA, projects commonly use compiler plugins like `kotlin-jpa` (to help generate no-args constructors) and `all-open` configuration if needed for subclass/proxy mechanisms. These are language/build-level helpers and do not alter JPA's contract. Compatibility must be verified against the Kotlin version, provider, and build setup.

## 13. Do Not Put Side-Effect Logic in the No-Args Constructor

A dangerous mistake is assuming the constructor runs only when creating a new record.

Unsuitable example:

```java
@Entity
public class Order {
    @Id
    private Long id;

    private String referenceCode;

    protected Order() {
        referenceCode = java.util.UUID.randomUUID().toString();
        System.out.println("Create a new order event");
    }
}
```

When the provider restores an existing entity, the constructor may generate a new `referenceCode` only for the provider to overwrite it with the value from the DB. In that case, the new code is just a wasted side effect. If it emits events, sends notifications, or accesses external resources, the side effects are even more serious.

If `referenceCode` must be generated **when creating a new order**, put it in the business constructor or factory:

```java
@Entity
public class Order {
    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "reference_code", nullable = false, unique = true)
    private String referenceCode;

    protected Order() {}

    private Order(String referenceCode) {
        this.referenceCode = referenceCode;
    }

    public static Order createNew() {
        return new Order(java.util.UUID.randomUUID().toString());
    }
}
```

When calling:

```java
Order order = Order.createNew();
entityManager.persist(order);
```

code generation happens in the creation use case. When `Order` is loaded from the database, the saved code is restored; the no-args constructor does not generate a new code.

If the requirement is an audit timestamp on initial insert, consider consistent mechanisms such as `@PrePersist`, database defaults, or controlled service logic. If multiple write paths exist, database constraints and centralized write mechanisms remain crucial.

## 14. How to Initialize Collections Safely

An entity with a one-to-many association often wants its collection not to be `null` when creating a new object:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(Long id) {
        this.id = id;
    }

    public void addLine(OrderLine line) {
        if (line == null) {
            throw new IllegalArgumentException("line");
        }
        lines.add(line);
        line.attachTo(this);
    }

    public List<OrderLine> getLines() {
        return java.util.Collections.unmodifiableList(lines);
    }
}
```

In `OrderLine`, the `attachTo(PurchaseOrder)` method needs to update the side holding the foreign key:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private PurchaseOrder order;

void attachTo(PurchaseOrder order) {
    this.order = order;
}
```

The field initializer `new ArrayList<>()` is helpful when the application calls `new PurchaseOrder(...)` and is safe with respect to side effects. However, when the entity is loaded, the provider may replace the collection with its own wrapper structure to support lazy loading or dirty checking.

Therefore:

- Declare with an interface type such as `List<OrderLine>` rather than forcing code to depend on concrete `ArrayList`.
- Do not assume the collection will always be the exact `ArrayList` instance created by the field initializer.
- For bidirectional associations, update both the collection and the foreign-key owning side according to mapping rules.
- Distinguish initializing an empty collection from **loading the collection's data** from the database: the two operations are not equivalent.

## 15. Hands-On Example: Persisting and Reloading an Entity with a No-Args Constructor

Suppose we have the `Customer` entity from section 4 and an `EntityManager` configured to connect to a database.

The example below uses a resource-local transaction, suitable for Java SE demonstrations. In Spring/Jakarta EE, transaction management is typically handled by the framework or container.

```java
EntityManager em = entityManagerFactory.createEntityManager();

try {
    em.getTransaction().begin();

    Customer created =
        new Customer("Nguyễn An", "an@example.com");

    em.persist(created);
    em.flush();

    Long id = created.getId();

    // Detaches managed entities from the persistence context,
    // without deleting the row from the database.
    em.clear();

    Customer loaded = em.find(Customer.class, id);

    System.out.println(loaded.getId());
    System.out.println(loaded.getFullName());
    System.out.println(loaded.getEmail());

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Meaning of this sequence:

1. `new Customer(...)` uses the **business constructor**.
2. `persist(created)` asks the provider to manage the newly created object.
3. `flush()` synchronizes state to the database within the transaction, enabling retrieval of the generated ID under the appropriate strategy.
4. `clear()` detaches managed instances from the persistence context; this is **not** a `DELETE` or `ROLLBACK`.
5. `find(Customer.class, id)` asks JPA to load the identity again rather than returning the previous managed instance.
6. `loaded` holds the state restored per mapping; the application does not have to call `new Customer()` itself.
7. `commit()` commits the transaction.

This example also shows that **the parameterized constructor is not a requirement for JPA to look up an entity**. The key design requirements are a specification-compliant instantiation path, valid mappings, and matching database data.

Under different ID-generation strategies, the moment the ID becomes available may vary; in the example, `flush()` proactively synchronizes before reading `id`. Production code should not rely on internal details beyond the contract/provider in use.

### A Common Mistake When Omitting `clear()` in Demonstrations

If `find()` is called immediately after `persist()` in the **same persistence context**, JPA may return the already-present `created` managed object. In that case, the test **fails to demonstrate** that the provider must instantiate and hydrate an instance from the database. `clear()` is included to make that boundary explicit.

Similarly, if the database or persistence context uses caching, physical execution may vary, yet mapping requirements and the ability to reconstruct the entity must still be satisfied.

## 16. Error Messages and Root-Cause Identification

When an entity lacks a no-args constructor or the constructor is inaccessible, errors can appear when starting the persistence unit, creating a proxy, or querying when an entity needs instantiation. Exception names and log messages depend on the provider and version.

Some common messages by meaning:

- `No default constructor for entity`.
- `Could not instantiate entity`.
- `InstantiationException` or `PersistenceException` caused by the constructor.
- Messages related to proxy/subclass creation if the constructor or class is unsuitable.

### Case 1: Only a Parameterized Constructor Exists

```java
@Entity
public class Department {
    @Id
    private Long id;

    private String name;

    public Department(String name) {
        this.name = name;
    }
}
```

**Cause:** Adding `Department(String)` stopped Java from generating the default constructor.

**Fix:** Add `protected Department() {}`.

### Case 2: The No-Args Constructor Is `private`

```java
@Entity
public class Department {
    @Id
    private Long id;

    private Department() {}
}
```

**Cause:** Visibility does not meet JPA's portable contract.

**Fix:** Replace with `protected Department() {}` or `public Department() {}`.

### Case 3: Subclass Has No-Args, but Superclass Does Not Support It

```java
class BaseModel {
    BaseModel(String metadata) {}
}

@Entity
class Department extends BaseModel {
    @Id
    private Long id;

    protected Department() {} // Does not compile: missing matching super().
}
```

**Cause:** Java's constructor chaining rule, before even reaching JPA runtime.

**Fix:** Adjust the superclass or the `super(...)` call according to the design.

### Case 4: Lombok Generates a Constructor Without a No-Args Constructor

```java
@Entity
@AllArgsConstructor
class Department {
    @Id
    private Long id;
    private String name;
}
```

**Cause:** Relying on the Lombok-generated constructor leaves no suitable default constructor.

**Fix:** Add `@NoArgsConstructor(access = AccessLevel.PROTECTED)` or write the no-args constructor manually.

### Case 5: Entity Is a Class Kind That Cannot Be Instantiated per Standard

A **non-static inner class** holds an implicit reference to the outer instance and thus lacks the standard instantiation path of a regular top-level entity. Portable entities should be top-level classes or valid static nested classes per specification. A `final` class also causes issues with entity requirements and implementation mechanisms.

**Fix:** Move the entity to a top-level class or redesign the nested class structure; avoid class kinds that the provider cannot instantiate according to contract.

When encountering an error, read the **root cause** line and inspect the constructor signatures after annotation processors/Lombok have run. Do not simply spot "Hibernate" in a stack trace and conclude the database is broken.

## 17. What a No-Argument Constructor Does NOT Solve

A no-args constructor is a necessary condition for a portable entity, but it does not guarantee everything else is valid.

| Issue | Why No-Args Is Not Enough | What Else to Check |
| --- | --- | --- |
| Entity has no identifier | JPA needs to identify the entity | `@Id`, `@EmbeddedId`, ID mapping |
| Wrong/missing primary key | Constructor cannot fix schema | Primary key, strategy, data in DB |
| One-to-many relation not saved properly | Owning-side mapping is inaccurate | `@JoinColumn`, `mappedBy`, cascade |
| `null` values violating constraints | DB-loading constructor does not necessarily run business constructor validation | Validation, `NOT NULL`, constraints |
| N+1 queries | Ability to instantiate differs from association fetch plan | Fetch plan, JPQL `JOIN FETCH`, entity graph |
| Lazy access after closing context | Constructor does not keep the persistence context open | Transaction boundaries, queries/projections |
| Update conflicts | Constructor does not coordinate concurrency | `@Version`, locking, transactions |
| Database-incompatible SQL | Constructor cannot produce valid SQL if dialect/schema mismatches | Provider, driver, mappings, schema |
| Creating a strictly immutable entity | ORM still needs to restore persistent state | Entity design vs immutable value/DTO |

For example, an entity with a no-args constructor but without `@Id` is still not a valid entity mapping. Likewise, `@Column(nullable = false)` does not cause the constructor to throw automatically when the DB returns `NULL`; integrity must be enforced at the database and data boundaries.

## 18. Practice Exercises

Examine the three classes below:

### Example A

```java
@Entity
public class Book {
    @Id
    private Long id;

    private String title;

    public Book(String title) {
        this.title = title;
    }
}
```

**Question:** Why might this class fail when JPA loads the entity? Add a constructor to satisfy JPA while still requiring the application to create new `Book` instances with a title.

**Suggested Answer:**

```java
protected Book() {}

public Book(String title) {
    if (title == null || title.isBlank()) {
        throw new IllegalArgumentException("title");
    }
    this.title = title.trim();
}
```

### Example B

```java
@Entity
public class Author {
    @Id
    private Long id;

    private String name;
}
```

**Question:** Is it strictly mandatory for the class to explicitly add `Author()`?

**Explanation:** Since no constructor is declared, Java automatically generates a default constructor matching the visibility of this `public` class. Writing `protected Author() {}` explicitly is still useful to prevent future changes from accidentally removing the default constructor when parameterized constructors are added.

### Example C

```java
@Entity
public class Invoice {
    @Id
    private Long id;

    private String invoiceNumber;

    protected Invoice() {
        invoiceNumber = "INV-" + System.nanoTime();
    }
}
```

**Question:** If `entityManager.find(Invoice.class, id)` is used to load an existing invoice, is generating the invoice number inside the no-args constructor reliable?

**Explanation:** Do not rely on it. Number-generation logic belongs only to the new-invoice creation use case, whereas JPA may invoke the no-args constructor when loading old data and overwrite `invoiceNumber` from the DB. Move number generation into a business constructor/factory or dedicated generator component, and protect uniqueness with a database constraint.

### Further Reasoning

If an entity has `@Id`, a `protected` no-argument constructor, and a `public` constructor taking full data, yet still fails to load under Hibernate, what directions should you investigate?

The answer should cover: mapping configuration, whether the class/proxy can be instantiated, field types, table/column names, schema, database constraints, and the exception root cause. **Do not assume every instantiation error is caused by a missing no-args constructor.**

## 19. Design Principles You Can Apply Immediately

When writing entities for an ORM/JPA application, choose a consistent convention:

1. **Entities have a `protected` no-args constructor** (or `public` if justified), even when parameterized constructors exist.
2. **Business constructors/factories take required data** and validate invariants for new creation.
3. **The no-args constructor contains no side effects**, queries, or logic meant only for record creation.
4. **Do not use `final` persistent fields or `final` entity classes** if portable JPA and proxy compatibility is desired.
5. **Separate instantiation from state restoration**: business constructors, field/property mappings, and lifecycle callbacks each have distinct roles.
6. **Be mindful of Lombok, records, Kotlin, and inheritance**, since each tool/language generates constructors differently.
7. **Check transaction boundaries and managed/detached states** when testing creation, persistence, and reloading of entities.

These principles support the broader goal of the *Entities and Identity* chapter: an entity is an object with identity managed by JPA, not merely a Java class with a few annotations. For the provider to reconstruct that identity from relational data, the entity must satisfy initialization, mapping, and lifecycle rules.

## Conclusion

**A no-argument constructor is a critical part of the contract between an entity class and the JPA provider.** For portable entities, that constructor must have `public` or `protected` visibility. If a class declares parameterized constructors, Java stops generating the default constructor, so a no-args constructor must be added intentionally.

The no-argument constructor serves **entity instantiation so the provider can manage it and restore state**; parameterized constructors/factories serve **creating new entities according to business rules**. Separating these two roles keeps Java code clear, avoids side effects on load, reduces errors with Lombok or inheritance, and keeps entities compatible with the standard JPA contract.

When encountering an entity that cannot be loaded from the database, start by asking: **"Can the provider instantiate this class through a JPA-permitted initialization path?"** Only then proceed to inspect mappings, identity, associations, and transactions to pinpoint the root cause.
