# A Proxy Represents an Uninitialized Reference

## 1. An Entity Reference Does Not Mean Entity Data Has Been Loaded

In Hibernate, an association attribute can point to a **proxy** representing an entity whose data has not yet been read from the database. A proxy holds enough information to identify the object, usually its identifier, and knows how to ask Hibernate to load the real state when the application needs to access the data.

Suppose an article references an author:

```text
Database
  articles
    id=42, title="Lazy loading", author_id=7
  authors
    id=7, name="Lan", biography="..."

When loading Article #42:
  Article #42 [MANAGED]
      ├── title = "Lazy loading"       loaded
      └── author = Author proxy #7     state not loaded
                  ├── id = 7           known
                  └── name             not loaded

When code needs author.getName():
  Proxy asks Session to load Author #7
                  │
                  ▼
             SELECT authors ...
                  │
                  ▼
           Proxy is initialized
```

The key point: an association can be represented by a reference before Hibernate reads the entire related row. Because of this, a query fetching an Article does not necessarily have to join and materialize every Author, Category, Publisher, or other relationship.

A proxy is not a full data copy, nor is it a different entity with its own identity. It is a lazy representation for the target entity, tied to Hibernate's management mechanism. Once initialized, the proxy provides the state of the entity it represents.

## 2. What Problem Does a Proxy Solve?

An application might load thousands of Orders to display the order number and creation date. Each Order references Customer, Address, Payments, and OrderLines. If every relationship were loaded immediately, a screen that only needs two columns could pull in a large amount of SQL, Java objects, and unused data.

Lazy proxies allow Hibernate to defer loading a related entity until the moment the application actually needs its state.

```java
Order order = em.find(Order.class, 100L);

System.out.println(order.getId());
System.out.println(order.getOrderNumber());

// Only when customer information is needed:
String customerName = order.getCustomer().getName();
```

If `Order.customer` is mapped as lazy and the proxy is not yet initialized, Hibernate can load only the Order row first. The `getName()` call triggers the SELECT for Customer.

Benefits:

- Avoids loading unused relationship data.
- Reduces the amount of data transferred from the database during the initial query.
- Reduces the number of entities materialized in the persistence context.
- Allows an object model with rich relationships without forcing every association to be eager.

However, lazy loading does not automatically mean faster. If the application accesses an association for each row in a list, it can generate N+1 queries. To use proxies effectively, you need to design a fetch plan suited to each use case.

## 3. Entity Proxy and Collection Wrapper Are Two Different Mechanisms

Hibernate uses several forms of lazy representation:

| Component | Example | Represents | When does it load? |
|---|---|---|---|
| Entity proxy | `Order.customer` | An entity with a specific identifier | When accessing state of the entity that needs to be loaded |
| Persistent collection | `Order.lines` | A collection of related elements | When an operation needs the collection's contents |
| Enhanced lazy attribute | An entity attribute supported by bytecode enhancement | The state of a specific attribute | When the lazy attribute is accessed |

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
```

`customer` is typically represented by an entity proxy. `lines` is typically represented by Hibernate's persistent collection wrapper. A collection wrapper can remain in an "uninitialized" state and knows how to load its elements when the application iterates over it or invokes an operation that needs its contents.

Therefore, when speaking of a "proxy" in this lesson, the focus is on **a proxy representing an uninitialized entity reference**. Do not call every collection wrapper an entity proxy; the ways Hibernate tracks and initializes them are related, but not completely identical.

## 4. What Does a Proxy Typically Hold?

An entity proxy typically has:

- **Identifier:** the identity key of the target entity, sufficient to know which row the proxy represents.
- **Initialization information:** the internal mechanism to load the real entity when needed.
- **Link to the Session/Persistence Context:** while still attached to an open session, the proxy can ask Hibernate to query the database.
- **Initialized/uninitialized state:** indicates whether the entity data has been loaded yet.

```text
Customer proxy
  identifier = 7
  initialized = false
  session = Session A
  lazy initializer
       │
       ├── getIdentifier() → 7
       │
       └── needs getName()
                │
                ▼
          Session A.load(7)
                │
                ▼
          Database SELECT
                │
                ▼
          initialized = true
          name = "Lan"
```

This is an explanatory model, not a public class structure that an application should construct directly. Proxy and initializer details are internal to Hibernate and may change across versions.

## 5. Creating a Proxy with EntityManager.getReference()

Jakarta Persistence provides:

```java
Customer customer = em.getReference(Customer.class, 7L);
```

In Hibernate, if the entity is not yet in the persistence context and the mapping allows proxies, this call typically returns a proxy representing Customer #7 without immediately reading the entire Customer state.

Compare:

```java
Customer loaded = em.find(Customer.class, 7L);
Customer reference = em.getReference(Customer.class, 7L);
```

| API | Purpose | Typical behavior |
|---|---|---|
| `em.find(Customer.class, id)` | Find and retrieve entity state | Executes SELECT to read the entity if not already in the appropriate PC/cache |
| `em.getReference(Customer.class, id)` | Obtain a reference to the entity by ID | May return an uninitialized proxy, deferring SELECT |

JPA defines `getReference()` as a way to obtain a reference; the provider may defer checking whether the entity exists until its state is accessed. Exact SQL behavior depends on the provider and the state of the persistence context. Do not treat calling `getReference()` as proof that the row definitely exists.

### 5.1. Using getReference to Establish an Association

A common scenario is creating an OrderLine when knowing the Order ID from a command:

```java
@Transactional
public void addLine(Long orderId, String sku, int quantity) {
    Order order = em.getReference(Order.class, orderId);
    OrderLine line = new OrderLine(order, sku, quantity);
    em.persist(line);
}
```

If the constructor only assigns the reference and the code does not read the Order's state, Hibernate can use the proxy's identifier to write the FK without loading the entire Order. This is useful when only a reference to an entity with a known ID is needed.

However:

- If the ID does not exist, an error may surface when the proxy is initialized or when the database checks the FK during flush/commit.
- If the domain must verify that the Order exists, is still in DRAFT status, and belongs to the right user, simply obtaining a reference is not enough; you must query/load the state that needs to be checked.
- If the persistence context already holds a managed Order, `getReference()` may return the existing instance instead of creating a new proxy.
- If the association has cascade or special mapping, SQL and data loading may differ from the simple example.

### 5.2. Do Not Use getReference to Bypass Business Checks

A proxy only provides a reference by ID; it does not prove that every invariant holds. If business rules require the Customer to be active, authorized to purchase, and belonging to the current tenant, the code must check those conditions using the appropriate data within the transaction.

## 6. Proxy Initialization: When Is SELECT Executed?

A proxy is initialized when the application accesses data that requires the real state of the entity. For example:

```java
Customer customer = em.getReference(Customer.class, 7L);

// Reading the identifier usually does not require initializing the proxy in Hibernate:
Long customerId = customer.getId();

// Accessing an attribute that needs state:
String name = customer.getName();
```

In Hibernate, reading the identifier via its corresponding getter usually does not need to initialize the proxy because the identifier is already inside the proxy. However, this is a detail to verify against the specific mapping/access strategy and version; do not build correctness logic assuming every ID getter is always free.

When calling a getter for another field, Hibernate needs the Customer state. If the proxy is still attached to an open Session, it loads the corresponding row and transitions to initialized.

### 6.1. A Proxy Can Be Initialized in Many Ways

It is not only getters that can trigger loading:

- Calling a business method on the entity that accesses an unloaded field.
- Accessing another lazy attribute.
- Traversing a nested association inside the proxy after the proxy is initialized.
- Calling a Hibernate API that requires obtaining the real/unproxied entity.
- A serializer, debugger, or logging inadvertently calling a getter/`toString()`.

A simple log statement can trigger SQL if `toString()` reads a lazy field. Restrict logged content to safe scalar fields.

### 6.2. Checking Proxy State

Hibernate provides a utility:

```java
import org.hibernate.Hibernate;

Customer customer = em.getReference(Customer.class, 7L);

boolean initializedBefore = Hibernate.isInitialized(customer);

String name = customer.getName();

boolean initializedAfter = Hibernate.isInitialized(customer);
```

If the proxy was initially uninitialized and the getter operation succeeds inside the session, the latter value is usually true.

For applications preferring Jakarta Persistence, load state can be checked via:

```java
PersistenceUnitUtil util =
        em.getEntityManagerFactory().getPersistenceUnitUtil();

boolean loaded = util.isLoaded(customer);
boolean nameLoaded = util.isLoaded(customer, "name");
```

These APIs are for observing load state and should not be turned into business conditions like "if not loaded, treat the customer as nonexistent."

## 7. Proxies and Persistence Context Identity

Within a persistence context, Hibernate maintains entity identity by type and identifier. When a managed instance for Customer #7 already exists, a subsequent load/reference typically uses the corresponding managed instance:

```java
Customer first = em.getReference(Customer.class, 7L);
Customer second = em.find(Customer.class, 7L);

// The same persistence context can return the same managed reference.
System.out.println(first == second);
```

The exact result depends on loading order, PC state, and how the proxy is initialized, but the identity map principle remains important: do not create multiple independent managed copies for the same entity identity within the same PC.

A proxy is not a second entity in the database. It is how Hibernate implements a lazy reference in memory. Once initialized, it represents the same entity ID and does not create a new row.

## 8. LazyInitializationException and Session Boundaries

Hibernate typically throws `LazyInitializationException` when an application attempts to initialize a lazy proxy/collection without an appropriate open Session.

```java
Order order;

try (Session session = sessionFactory.openSession()) {
    order = session.get(Order.class, 100L);
}

// Session closed before accessing the Customer proxy.
String customerName = order.getCustomer().getName();
```

The error does not mean the Order does not exist. The Order has already been loaded, but the Customer proxy has no state yet and there is no longer a Session to load it.

### 8.1. The Right Solution: Load Data Within the Transaction/Service Boundary

If the use case needs the customer's name, query/fetch the right data while the transaction is still open:

```java
@Transactional(readOnly = true)
public OrderSummary getOrder(Long id) {
    Order order = em.createQuery(
            "select o from Order o " +
            "join fetch o.customer " +
            "where o.id = :id",
            Order.class)
            .setParameter("id", id)
            .getSingleResult();

    return new OrderSummary(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getName());
}
```

The example assumes `OrderSummary` is an appropriate DTO and the transaction interceptor is active. The join fetch query loads Customer alongside Order so the method retrieves all needed data before the persistence context ends.

Another option is constructor projection:

```java
public record OrderSummary(
        Long id, String orderNumber, String customerName) {}
```

```java
List<OrderSummary> rows = em.createQuery(
        "select new com.example.read.OrderSummary(" +
        "  o.id, o.orderNumber, c.name" +
        ") from Order o join o.customer c " +
        "where o.id = :id",
        OrderSummary.class)
        .setParameter("id", id)
        .getResultList();
```

A DTO projection does not carry entity proxies in the response and is often a clean choice for API read models.

### 8.2. Do Not Keep the Session Open Full-Time Just to Hide Errors

Open Session in View keeps the persistence context open into the web/view layer, so some lazy accesses outside the service can succeed. However, it can mask N+1 queries, cause serializers to emit SQL on their own, and scatter database access outside business transactions.

Prefer determining the needed data and loading it at the service/query boundary. Use Open Session in View only when the architecture intentionally accepts its semantics and cost.

## 9. How a Proxy Differs from Calling find()

`find()` is typically used when the application needs the entity state immediately:

```java
Customer customer = em.find(Customer.class, customerId);
String name = customer.getName();
```

`getReference()` is typically used when only a reference by ID is needed:

```java
Customer customer = em.getReference(Customer.class, customerId);
order.setCustomer(customer);
```

| Need | Typically appropriate API |
|---|---|
| Display Customer name/email/fields | `find()` or query projection |
| Check Customer status/tenant/permissions | Load required state with an appropriate query |
| Set FK to a Customer with a known ID without reading fields | `getReference()` |
| Only pass the identifier across the API layer | Use the ID in a command/DTO; no proxy needed |
| Need to be certain the entity exists immediately and handle not-found | `find()` and null check |
| Want to defer existence check until state is needed | `getReference()` per provider semantics |

### 9.1. Nonexistent Entity

With:

```java
Customer customer = em.getReference(Customer.class, 999999L);
```

Hibernate can return a proxy first without executing a SELECT. When code accesses a field that needs loading, the provider may throw `EntityNotFoundException` if the row is not found. If code only assigns the proxy to an association and flushes, the database FK constraint may detect the nonexistent reference.

Therefore, if business logic requires a not-found response at the start of the request, do not merely create a proxy and assume the data has been verified. Use `find()` or an explicit verification query.

## 10. Proxies in JPA Associations

### 10.1. @ManyToOne

JPA defaults `@ManyToOne` to EAGER. To defer loading, declare:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

In Hibernate, this relationship typically fits an entity proxy: the Order row has the `customer_id` FK; Hibernate knows the Customer ID and can create a proxy instead of loading Customer immediately.

This is why you should explicitly declare LAZY on many to-one associations if use cases do not always need the related data. However, `FetchType.LAZY` in JPA is a hint; providers may have limitations and behavior depends on the mapping.

### 10.2. @OneToOne

Lazy one-to-one is more complex, especially when the FK is on the inverse side or the relationship is optional. Hibernate may need to know whether the association exists in order to decide whether to return null or a proxy; some cases require bytecode enhancement for lazy loading to work as desired.

```java
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "profile_id")
private Profile profile;
```

Do not assume every `@OneToOne(fetch=LAZY)` creates a proxy and emits no SQL when loading the owner. Check the SQL on your actual Hibernate version and mapping.

### 10.3. @OneToMany and @ManyToMany

Collection relationships are typically represented by a persistent collection wrapper, not a single entity proxy:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();

@ManyToMany(fetch = FetchType.LAZY)
private Set<Tag> tags = new HashSet<>();
```

When calling `order.getLines().size()` or iterating the collection, Hibernate can load the elements. Each OrderLine may in turn contain a proxy to Product or Order. Thus, a graph can combine a collection wrapper and multiple entity proxies.

### 10.4. @ElementCollection

For collections of values such as tag text or phone numbers:

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
        name = "account_phone_numbers",
        joinColumns = @JoinColumn(name = "account_id"))
@Column(name = "phone_number")
private Set<String> phoneNumbers = new HashSet<>();
```

Hibernate manages a collection wrapper to load values from the collection table. String elements are not entity proxies and do not have their own identity.

## 11. Proxies and Bytecode Enhancement

Entity proxies are one way Hibernate implements lazy references, typically based on a subclass/proxy mechanism. Hibernate also supports **bytecode enhancement** to add lazy loading/interception logic directly into entity classes.

The two mechanisms are related but not identical:

| Proxy-based lazy loading | Bytecode-enhanced lazy loading |
|---|---|
| Represents an entity with a proxy object | Adds interception into entity bytecode |
| Typically generates a proxy subclass for an entity reference | Can defer loading of individual attributes/attribute groups |
| Has limitations related to classes/methods that can be overridden | Requires enhancement to be configured and run properly |
| Suited for many to-one references | Supports lazy attribute loading and some trickier mappings |

```text
Proxy-based:
  Order.customer → CustomerProxy(id=7)
  call getName() → initialize Customer

Enhanced attribute loading:
  Document instance is created with an interceptor
  document.getLargeBody()
      → interceptor loads the body attribute when needed
```

Bytecode enhancement does not automatically turn every field lazy; you must declare appropriate mappings/fetch groups and enable enhancement according to the build/runtime instructions of the Hibernate version in use.

### 11.1. Enhancement Is Not Needed to Understand All Proxies

The `getReference()` and `@ManyToOne(fetch=LAZY)` examples in this lesson describe entity proxies in the common way. When enhancement is used, some class/reference details may differ. Business code should rely on supported JPA/Hibernate APIs such as `Hibernate.isInitialized()`, `Hibernate.initialize()`, or persistence utilities rather than casting and manipulating internal proxy classes directly.

## 12. Proxy Limitations and Entity Classes

A proxy subclass must be able to extend and intercept the appropriate methods. Therefore, certain Java constructs can cause restrictions:

- A `final` entity class cannot be subclass-proxied in the usual way.
- A `final` method cannot be overridden/intercepted by a proxy subclass.
- Constructors and access strategies must be compatible with JPA/Hibernate entity requirements.
- Methods not open to proxy interception may prevent lazy behavior from working as expected.

Example:

```java
public final class Customer {
    // A final entity can interfere with subclass proxies.
}
```

Or:

```java
public class Customer {
    public final String getName() {
        return name;
    }
}
```

A final method can prevent the proxy from overriding the getter to trigger initialization. Exact details also depend on enhancement, access strategy, and Hibernate version; when designing entities, follow the provider's proxy/enhancement requirements.

### 12.1. Do Not Use the Proxy Class as a Business Type

A proxy may be a subclass generated by Hibernate. Thus, `customer.getClass() == Customer.class` may return false even though the object represents a Customer. Do not use direct class equality checks as a way to determine entity type when proxies are present.

Hibernate has the API:

```java
Class<?> entityType = Hibernate.getClass(customer);
```

This API returns the actual entity class; depending on the proxy and mapping, determining it may initialize the proxy. Do not call it in a large loop without understanding the SQL/initialization cost.

## 13. Proxies and equals()/hashCode()

Entity proxies make object comparison more complex. A carelessly written `equals()` method can:

- Call a lazy getter and inadvertently initialize a proxy.
- Compare `getClass()` and treat the proxy and entity class as two different types.
- Use a generated ID absent on a transient entity, causing the hash code to change after persist.
- Access associations in `equals()/hashCode()`, causing N+1 or LazyInitializationException.

Bad example:

```java
@Override
public boolean equals(Object other) {
    if (other == null || getClass() != other.getClass()) {
        return false;
    }
    Customer that = (Customer) other;
    return Objects.equals(this.getId(), that.getId())
            && Objects.equals(
                    this.getCompany().getName(),
                    that.getCompany().getName());
}
```

This code can hit both the proxy class issue and lazy association loading. A pragmatic set of rules:

- Do not include lazy associations in equals/hashCode.
- Choose an equality strategy consistent with the entity's lifecycle and identifier.
- If using a natural key, the key must be stable and unique within the domain.
- If using a generated ID, properly handle transient entities without IDs and hash collections after persist.
- If comparing proxy/entity classes is needed, use a proxy/provider-compatible strategy; do not apply one generic equals snippet to every domain without defining semantics.

There is no single equals/hashCode formula suited for every entity. What matters is not letting equality methods inadvertently load the graph or break equality between a proxy and an entity representing the same identity.

### 13.1. Be Careful with toString() as Well

Lombok `@Data` or default `@ToString` can include associations in the string. Logging an entity can access proxies/collections and generate many SELECTs. For JPA entities, limit `toString()` to safe scalar fields, typically the ID and a few simple values already present.

## 14. Proxies and Entity Inheritance

When an entity uses `@Inheritance`, a proxy may represent an entity type in the hierarchy. Determining the concrete subtype may require discriminator information or a query, especially when code wants to know the exact runtime class.

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type")
public abstract class Payment {
    @Id
    private Long id;
}

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    private String lastFourDigits;
}
```

An association declared with type `Payment` can be represented by Hibernate as a proxy until subtype state needs to be determined/loaded. Do not use `payment.getClass()` to make business decisions before understanding proxies and inheritance mapping.

If business logic needs subtype data, query with an appropriate fetch plan or JPQL, for example using `TREAT()` when filtering by subtype. Do not blindly cast a proxy to a concrete subclass without knowing the actual type.

## 15. Hibernate Utilities for Controlling Proxies

### 15.1. Checking Initialized State

```java
boolean initialized = Hibernate.isInitialized(customer);
```

For a collection:

```java
boolean linesLoaded = Hibernate.isInitialized(order.getLines());
```

This utility is useful in infrastructure code, logging, or integration tests. Business logic should not change its outcome just because an association happened to be loaded earlier.

### 15.2. Proactive Initialization

```java
Hibernate.initialize(order.getCustomer());
Hibernate.initialize(order.getLines());
```

Call while the Session is still open. For collections, initialize typically loads the collection state; it does not automatically guarantee every association inside each element is also initialized.

```java
Hibernate.initialize(order.getLines());

for (OrderLine line : order.getLines()) {
    // Product on each line may still be a proxy.
    Hibernate.initialize(line.getProduct());
}
```

Do not recursively initialize the entire graph mechanically. With large collections, loading everything can cause memory and query overhead. Choose an appropriate fetch plan.

### 15.3. Unproxy

Hibernate has a utility to obtain the underlying object that is no longer a proxy wrapper:

```java
Customer actual = Hibernate.unproxy(customer, Customer.class);
```

Unproxy generally requires the proxy to be initialized in order to retrieve the real entity. If the Session is already closed and the proxy is uninitialized, this operation cannot load the state as desired. Use unproxy only when a concrete class/instance is genuinely needed; most code only needs to call normal entity methods and does not need to know a proxy exists.

### 15.4. Do Not Cast to HibernateProxy for Internal Access Unless Necessary

Hibernate has types such as `org.hibernate.proxy.HibernateProxy` and lazy initializers, but these are provider-specific details. Business code should use JPA APIs or published Hibernate utilities. Accessing internal initializers tightly couples the application to the implementation and can break on version upgrades.

## 16. Proxies and N+1 Queries

Proxies defer loading associations, but if code accesses an association for each row, it can produce N+1:

```java
List<Order> orders = em.createQuery(
        "select o from Order o order by o.id",
        Order.class)
        .getResultList();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

This can produce:

1. One SELECT fetching N Orders.
2. N separate SELECTs to initialize Customer proxies (if each order references a customer not yet loaded).

If multiple Orders share the same Customer, the identity map can avoid repeatedly loading the same entity within the same PC, yet the query count can still be large depending on the data.

### 16.1. Join Fetch

If the screen always needs Customer:

```java
List<Order> orders = em.createQuery(
        "select o from Order o " +
        "join fetch o.customer " +
        "order by o.id",
        Order.class)
        .getResultList();
```

Hibernate loads Order and Customer in a single join query (depending on SQL dialect and mapping). Do not arbitrarily join fetch multiple large collections; the join result can multiply row counts and produce duplicate root rows. Certain combinations of collection fetch with pagination are poorly supported or cause in-memory pagination.

### 16.2. Entity Graph

JPA EntityGraph expresses a fetch plan:

```java
EntityGraph<Order> graph = em.createEntityGraph(Order.class);
graph.addAttributeNodes("customer");

Order order = em.find(
        Order.class,
        orderId,
        Map.of("jakarta.persistence.fetchgraph", graph));
```

A fetch graph specifies the associations to load for a use case. The actual SQL strategy depends on the provider; inspect the SQL to understand query count and data volume.

### 16.3. Batch Fetching

Hibernate can batch initialize multiple proxies at once to reduce N+1. Annotation example:

```java
import org.hibernate.annotations.BatchSize;

@ManyToOne(fetch = FetchType.LAZY)
@BatchSize(size = 20)
private Customer customer;
```

Or configure the default batch fetch size on the SessionFactory. When one proxy needs initialization, Hibernate can load additional pending proxies of the same type in the batch using a query with multiple IDs. Batch fetching reduces round trips but does not replace a fetch plan; it does not guarantee every case becomes a single query.

## 17. Proxies, Serialization, and the API Boundary

Entity proxies should not be serialized directly to JSON by default. A proxy can:

- Contain initializer/session references that are not API data.
- Have getters invoked by the serializer, triggering lazy loading.
- Create circular references in bidirectional object graphs.
- Cause LazyInitializationException after the transaction closes.
- Couple the API to the entity structure and ORM mapping.

Instead, map to a DTO within the transaction:

```java
public record CustomerView(Long id, String name) {}
public record OrderView(Long id, String number, CustomerView customer) {}
```

```java
@Transactional(readOnly = true)
public OrderView getOrderView(Long id) {
    Order order = em.createQuery(
            "select o from Order o " +
            "join fetch o.customer where o.id = :id",
            Order.class)
            .setParameter("id", id)
            .getSingleResult();

    Customer customer = order.getCustomer();
    return new OrderView(
            order.getId(),
            order.getOrderNumber(),
            new CustomerView(customer.getId(), customer.getName()));
}
```

The DTO contains the needed data and carries no proxy/session. If a large list is needed, use a projection query directly to avoid materializing an unnecessary entity graph.

## 18. Proxies in equals, Logging, and the Debugger

Seemingly harmless operations can initialize a proxy:

| Operation | Risk |
|---|---|
| Calling a non-ID field getter | SELECT to initialize |
| Calling `toString()` containing associations | Unexpectedly loads proxies/collections |
| Calling `equals()/hashCode()` that accesses relationships | N+1 or errors outside Session |
| JSON serialization | Serializer traverses the graph and invokes getters |
| IDE debugger inspecting the object | May invoke getters depending on debugger settings |
| Logging the entire entity | May initialize proxies and collections |
| Using `getClass()` to compare entities | Receives the proxy class instead of the entity class |

When investigating unexplained SQL generation, inspect the stack trace and enable controlled SQL logging. A getter invoked from a serializer or debugger is sometimes the source of the query.

## 19. Proxies Do Not Replace Validation and Foreign Keys

A proxy by ID does not verify all business conditions. For example:

```java
Product product = em.getReference(Product.class, productId);
line.setProduct(product);
em.persist(line);
```

If the Product does not exist, the FK may cause flush to fail. If the Product exists but is discontinued, soft-deleted, or does not belong to the tenant, the proxy does not automatically check those rules.

Distinguish between:

- **Existence:** whether the row exists or not.
- **Authorization:** whether the current user is allowed to reference that entity.
- **Business validity:** whether the entity is in a state valid for the operation.
- **Referential integrity:** whether the database enforces that the FK points to an existing row.

A proxy only solves lazy reference representation; it does not replace these other verification layers.

## 20. A Complete Example: Creating an Order Without Loading Customer State

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected Order() {}

    public Order(String orderNumber, Customer customer) {
        this.orderNumber = orderNumber;
        this.customer = Objects.requireNonNull(customer);
    }

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public Customer getCustomer() { return customer; }
}
```

Service:

```java
@Transactional
public Long createOrder(String number, Long customerId) {
    Customer customer = em.getReference(Customer.class, customerId);
    Order order = new Order(number, customer);
    em.persist(order);
    return order.getId();
}
```

When the mapping/generator allows and no code accesses Customer fields, Hibernate can write the `customer_id` FK without SELECTing the entire Customer. However, with an IDENTITY-style generated ID, Hibernate may INSERT early to obtain the Order ID. If you need to check whether the Customer is still active, load its state or execute a conditional query instead of only using a reference.

Illustrative SQL may simply be:

```sql
INSERT INTO orders(order_number, customer_id)
VALUES ('ORD-2026-0042', 7);
```

If the foreign key points to a nonexistent Customer #7, the database rejects the INSERT at execution time. If FKs are deferred or the mapping has another mechanism, the error timing may differ; the transaction must roll back on error.

## 21. When Should You Use a Proxy Reference?

| Scenario | Appropriate usage |
|---|---|
| Only need to set an association with a known ID | `getReference()` can avoid an unnecessary SELECT |
| Need to read attributes of the target entity | Load via `find()` or a query with a fetch plan |
| Need to check status/authorization | Query the required state inside the transaction |
| Need to return an API response | DTO/projection; do not return proxies |
| Need to iterate a large collection | Separate paginated query; do not initialize the entire collection |
| Need to guarantee existence immediately | `find()` and null check |
| Only need the identifier in a command | Pass the ID; create the reference at the persistence boundary |
| Entity will be used after the Session closes | Load all needed data and map to DTO before leaving the transaction |

Proxies are best suited when the application has a valid reference by identity but does not yet need the target entity's state.

## 22. Common Pitfalls and How to Handle Them

| Symptom | Cause | Resolution |
|---|---|---|
| `LazyInitializationException` when calling a getter | Proxy is uninitialized and the Session is closed | Fetch inside the service transaction or use a DTO |
| Calling `getReference()` shows no SELECT | Normal if the proxy does not yet need state | Do not treat as an error; access state while the Session is open |
| Proxy references a nonexistent ID | Existence is checked late or FK detects it at flush | Use find/query if early confirmation is needed; handle FK errors |
| Initial query is small, loop generates many SELECTs | N+1 from initializing proxies per entity | Join fetch, entity graph, batch fetching, or projection |
| `getClass()` does not equal the entity class | Object is a proxy subclass | Use proxy-compatible type handling; consider Hibernate.getClass() |
| `equals()` queries the database | Equality accesses lazy fields/associations | Use stable identity/natural keys without accessing associations |
| Logging the object causes SQL | `toString()` traverses lazy fields | Limit fields in toString / log DTOs |
| Serializer causes LazyInitializationException | Serializing entities outside the Session | Map to DTOs before the transaction ends |
| One-to-one LAZY still emits SQL early | Optional/inverse mapping or provider limitation | Check enhancement and actual SQL |
| Using proxy to skip authorization | Reference by ID does not verify permissions | Check tenant/permission/business state |
| Casting proxy to subtype fails | Runtime subtype unknown or proxy class differs | Query subtype/fetch state according to mapping |
| Collection still unloaded after initializing another proxy | Initialization is not recursive across the graph | Load the exact needed associations via a fetch plan |

## 23. How to Observe Proxies in Practice

```java
import org.hibernate.Hibernate;
import org.hibernate.Session;

try (Session session = sessionFactory.openSession()) {
    Customer customer = session.getReference(Customer.class, 7L);

    System.out.println(
            "initialized=" + Hibernate.isInitialized(customer));

    // Reading only the identifier usually does not require initializing the proxy.
    System.out.println("id=" + customer.getId());

    System.out.println(
            "initialized=" + Hibernate.isInitialized(customer));

    // Accessing a field that needs the entity state loaded.
    System.out.println("name=" + customer.getName());

    System.out.println(
            "initialized=" + Hibernate.isInitialized(customer));
}
```

With SQL logging enabled, observe when the Customer SELECT appears. Do not use this test to assert that every ID getter in every access strategy is free; verify the behavior with your application's mapping and Hibernate version.

A test for associations:

```java
try (Session session = sessionFactory.openSession()) {
    Order order = session.get(Order.class, 100L);

    System.out.println(
            Hibernate.isInitialized(order.getCustomer()));
    System.out.println(
            Hibernate.isInitialized(order.getLines()));

    String customerName = order.getCustomer().getName();
    System.out.println(customerName);
}
```

The test shows that the Customer proxy and the OrderLines collection can have independent initialization states. Initializing Customer does not mean the lines collection is also loaded.

## 24. Decision Diagram When Working with Proxies

```text
                 Association to another entity exists
                              │
                    Need target entity state?
                       ┌──────┴──────┐
                      NO            YES
                       │             │
                       ▼             ▼
                Only need reference  Load state inside Session?
                by ID?                   │
                  │               ┌──────┴──────┐
             ┌────┴────┐         YES           NO
            YES       NO          │             │
             │         │          ▼             ▼
             ▼         ▼       find()/     Open a new
       getReference() Pass ID   fetch    transaction then query
             │                    │
             ▼                    ▼
      Proxy may be            Use DTO if
      uninitialized           leaving ORM layer
             │
             ▼
      Access state?
        ┌────┴─────┐
       Session    Session
       still open closed
         │          │
         ▼          ▼
      SELECT and  LazyInitialization
      initialize  Exception may occur
```

## 25. Key Principles to Remember

A proxy is a lazy representation for an entity by identifier. It allows Hibernate to defer a SELECT until the application needs the entity's actual state. `getReference()` generally creates an opportunity to obtain a reference without loading immediately, whereas `find()` generally retrieves the entity state when needed.

A proxy remains tied to the persistence context and Session. If the Session closes while the proxy is uninitialized, accessing state can cause `LazyInitializationException`. An entity proxy is different from a persistent collection wrapper; each type has its own state and initialization mechanism. Bytecode enhancement can support attribute-level lazy loading, but should not be confused with all proxy mechanisms.

Do not let `equals()`, `hashCode()`, `toString()`, a debugger, or a JSON serializer inadvertently access lazy associations. Load data tailored to each use case using join fetch, entity graph, batch fetching, or projection. When you only need an ID to assign a relationship, `getReference()` can save a SELECT; when you need to check existence, authorization, or business state, query the necessary data.

**A proxy is not an entity "without data" in the sense of lacking identity; it is a reference with identity whose state has not yet been loaded.** Understanding that boundary helps the application leverage lazy loading while keeping SQL, Session lifecycle, and business correctness under control.
