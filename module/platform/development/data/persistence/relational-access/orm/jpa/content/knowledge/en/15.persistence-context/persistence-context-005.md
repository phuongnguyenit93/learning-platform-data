# Obtaining a Reference with getReference and When Data Access Is Required in JPA

In a JPA application, sometimes you **only need to know what ID an entity has** to establish a relationship, while other times you must **read the entity's actual data** to validate business rules or return results. These two needs look similar because both start from an ID, yet persistence context usage and when SQL is generated can differ greatly.

For example, when creating an order for customer ID 42, the operation actually needs to write `purchase_orders.customer_id = 42`. If there is no need to read the customer's name, status, or credit limit, querying the entire customer before writing can be unnecessary work. JPA provides:

```java
Customer customer = entityManager.getReference(Customer.class, 42L);
```

to obtain a **reference to an entity by ID**, without necessarily loading all state from the database immediately. Conversely:

```java
Customer customer = entityManager.find(Customer.class, 42L);
```

is normally used when you genuinely need to find and read the entity, or need to know whether the entity exists at query time.

However, **`getReference()` does not mean "never SELECT", does not guarantee the ID is valid, and is not a way to check existence**. When data is loaded depends on the persistence context, provider, mapping, proxy/bytecode enhancement, subsequent operations, and transaction boundaries.

This lesson moves from persistence context mechanics to SQL examples, `@ManyToOne` relationships, Spring Data JPA, and error scenarios, to answer precisely: **when is only a reference needed, when must entity state be read, and when can a query occur?**

## 1. What Is the Persistence Context in This Problem?

A persistence context is the scope within which JPA tracks managed entities: mapping each entity identity to a corresponding managed representation, recording state, and synchronizing changes upon flush.

Simplifying a persistence context:

```text
Persistence Context
│
├── Customer, id=42  → managed Customer or representative reference
├── Customer, id=73  → managed Customer or representative reference
└── PurchaseOrder, id=9001 → managed PurchaseOrder
```

Identity is usually understood as **entity type + ID value**, not merely an integer. `Customer(42)` and `Product(42)` are two different entities.

Relevant characteristics:

1. An already managed entity can be retrieved from the persistence context without a new SQL `SELECT`.
2. A persistence context maintains *identity* within its scope: the same entity type and ID are normally represented by one consistent managed identity.
3. When an entity is retrieved by reference, the provider can use a proxy or another technique to defer loading attributes.
4. Every call to `find()` or `getReference()` must be understood alongside **the state currently in the persistence context**; you cannot deduce a query solely from the method name.
5. When the entity is detached or the persistence context closes, interaction with lazy loading changes significantly.

In Hibernate, a proxy or wrapper often makes a developer see a Java object "looking like an entity" even though the target entity's state is not yet fully loaded. This is a common implementation mechanism; the JPA specification mainly describes the API contract rather than forcing every provider to use the same proxy type.

## 2. Two Foundational Methods: `find()` and `getReference()`

JPA API:

```java
Customer customer = entityManager.find(Customer.class, 42L);

Customer reference =
    entityManager.getReference(Customer.class, 42L);
```

### `find()`: Finding an Entity to Work with Its State

`find(EntityClass.class, id)` returns a managed entity if found, or `null` if no matching row exists under normal call conditions.

When the entity is not yet in the persistence context and not satisfied from cache per configuration, the provider usually needs to query the database:

```sql
SELECT id, full_name, status
FROM customers
WHERE id = 42;
```

After receiving the entity, code can read loaded attributes without triggering an initial entity lookup at that point. Other lazy associations of the entity may still remain unloaded.

If the entity is already present in the persistence context, `find()` can immediately use the managed state without a new `SELECT`. Thus **you cannot say every `find()` definitely emits SQL**.

### `getReference()`: Obtaining a Reference by Identity

`getReference(EntityClass.class, id)` returns a provider-managed reference representing "an entity of this type with this ID". The provider **is permitted to defer** fetching state until code actually accesses it.

In Hibernate, the case of an unloaded entity is often illustrated as a proxy:

```text
Customer proxy
  - entity type: Customer
  - identifier: 42
  - entity state: not yet fully loaded
```

When code needs a data attribute, the proxy can be initialized:

```java
Customer ref = entityManager.getReference(Customer.class, 42L);

// Depending on provider, there may be no SELECT here yet.
String name = ref.getFullName();
// At this point a SELECT may be needed to load Customer state.
```

The JPA specification allows providers to report a nonexistent entity immediately at the `getReference()` call or defer the error until state is accessed. **Do not assume getReference always returns a proxy successfully without touching the database.**

### Comparison Table

| Aspect | `find()` | `getReference()` |
|---|---|---|
| Common purpose | Retrieve entity to read/validate/work with state | Have an entity reference by ID without necessarily loading state yet |
| If already managed in context | Can retrieve from context | Can reuse already managed representation |
| Guarantees `SELECT`? | No; context/cache exist | No; provider may defer or need to load |
| Nonexistent ID | Normally returns `null` | May throw `EntityNotFoundException` immediately or upon accessing state |
| Suitable for checking existence? | Suitable when needing to fetch entity and check `null` | **Should not** be used as an existence check |
| Assignable to `@ManyToOne`? | Yes | Yes, when only a reference with an identity is needed |
| Reading non-ID fields | State is usually already loaded on main entity | May trigger loading if it is an uninitialized reference |
| Managed status | Result is a managed entity | Reference participates in the persistence context's management mechanism |
| Behavior after detach/context close | Loaded data can still be used; remaining lazy associations may fail | Uninitialized reference may no longer be loadable |

Choose based on **what data actually needs to be used**, not the notion that "one method is always faster than the other".

## 3. Running Model: Customer and PurchaseOrder

An order always belongs to a customer.

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(50) NOT NULL,
    CONSTRAINT fk_purchase_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

Customer entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public String getStatus() { return status; }
}
```

Order entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, length = 50)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderCode, Customer customer) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("Order code required");
        }
        if (customer == null) {
            throw new IllegalArgumentException("Customer required");
        }
        this.orderCode = orderCode;
        this.customer = customer;
    }

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public Customer getCustomer() { return customer; }
}
```

When persisting an order, the value needed for the foreign key is **the Customer's ID**, not all name/status attributes. That is the foundation for the `getReference()` use case.

## 4. Typical Use Case: Creating a Relationship Only by ID

A request sends:

```json
{
  "customerId": 42,
  "orderCode": "PO-9001"
}
```

If the business requirement is only "attach a new order to a Customer whose ID has already been accepted", the service can write:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void createOrder(Long customerId, String orderCode) {
        if (customerId == null) {
            throw new IllegalArgumentException("Customer ID required");
        }

        Customer customer =
            em.getReference(Customer.class, customerId);

        PurchaseOrder order =
            new PurchaseOrder(orderCode, customer);

        em.persist(order);
    }
}
```

Where Hibernate can use an uninitialized reference, the SQL may consist solely of:

```sql
INSERT INTO purchase_orders (order_code, customer_id)
VALUES ('PO-9001', 42);
```

The optimization goal is **not loading the full Customer just to extract its ID for the FK**. Keep in mind, however:

- Not every provider is guaranteed to skip `SELECT` at the `getReference()` call.
- If Customer 42 is already managed, the reference can be served from the persistence context.
- If the order ID generation mechanism or flush requires it, `INSERT` may execute earlier than commit.
- If Customer 42 **does not exist**, the reference does not make ID 42 valid; the foreign key will block `INSERT` in a schema with a real FK.

### Timing Flow

```mermaid
sequenceDiagram
    participant App as Service
    participant PC as Persistence Context
    participant DB as Database
    App->>PC: getReference(Customer, 42)
    PC-->>App: Customer reference
    Note over App,PC: Customer data may not be needed yet
    App->>PC: persist(PurchaseOrder(customer))
    PC->>DB: INSERT with customer_id = 42 when flush is needed
    DB-->>PC: Process PK/FK and constraints
    App->>DB: commit or rollback
```

The diagram depicts an optimizable path. The provider has the right to query early in some scenarios, so do not treat the diagram as a fixed promise on the number of SELECTs.

## 5. The Opposite Case: Needing to Read Customer State

If the business rule states "only ACTIVE customers may place orders", you **must know the actual status**:

```java
@Transactional
public void createOrderForActiveCustomer(
        Long customerId, String orderCode) {

    Customer customer = em.find(Customer.class, customerId);
    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    if (!"ACTIVE".equals(customer.getStatus())) {
        throw new IllegalStateException("Customer is not active");
    }

    em.persist(new PurchaseOrder(orderCode, customer));
}
```

Here, `find()` clearly expresses the requirements:

1. Retrieve Customer.
2. Detect non-existence from the return value.
3. Check the `status` attribute.
4. Use that same managed entity to set the relationship.

You could still call `getReference()` followed by `getStatus()`:

```java
Customer customer = em.getReference(Customer.class, customerId);
if (!"ACTIVE".equals(customer.getStatus())) {
    throw new IllegalStateException("Customer not active");
}
```

However, reading `getStatus()` can trigger loading Customer, and a nonexistent ID error may surface as an exception instead of `null`. When data needs to be inspected, this approach **loses the "no data read" benefit** of the FK-only assignment use case.

**Selection rule:** When business logic needs an entity's attributes, design an explicit read flow; do not use `getReference()` merely thinking it always avoids SQL.

## 6. What Operations Count as "Accessing Data"?

After obtaining a reference:

```java
Customer ref = em.getReference(Customer.class, 42L);
```

Distinguish two kinds of operations.

**Working with the reference as an ID-bearing link:**

```java
PurchaseOrder order = new PurchaseOrder("PO-9001", ref);
em.persist(order);
```

The provider can usually save the foreign key from the ID without reading all Customer columns.

**Reading the Customer's contents:**

```java
String name = ref.getFullName();
String status = ref.getStatus();
```

If the reference is uninitialized, these calls typically trigger entity loading:

```sql
SELECT id, full_name, status
FROM customers
WHERE id = 42;
```

Other operations such as `toString()`, `equals()`, `hashCode()`, loggers, JSON serialization, debuggers, or automatic mappers **can access attributes** and trigger unintentional loading, depending on your code and the provider's implementation.

Simply "not directly calling a getter in the service" does not guarantee data is not read; downstream libraries can also traverse the object graph.

### Common Impact Matrix

| Operation on Reference | Needs to Load Customer State? |
|---|---|
| Assigning to `@ManyToOne` relationship to write FK | Usually no need to load full state in Hibernate, if mapping and situation allow |
| Calling `getId()` | Many Hibernate proxies can return the ID without initializing; **not a general JPA guarantee** |
| Calling `getFullName()` | May need to load state if uninitialized |
| Calling `getStatus()` | May need to load state if uninitialized |
| Calling `toString()` | Depends on implementation and provider; may initialize |
| Serializing entity to full JSON | Usually invokes multiple getters, can trigger SELECT or lazy errors |
| Comparing `==` with another object | Does not read state just from the operator, though not how to compare identity across contexts |
| Calling `em.contains(ref)` | Asks managed status; does not aim to read entity contents |
| Calling `em.lock(ref, ...)` | Depends on lock mode/provider, may require database interaction |

Do not design logic relying on exact predictions of "which method is guaranteed not to emit SELECT" if that prediction holds only for one specific Hibernate version.

## 7. An Easily Misunderstood Detail: Calling `getId()` on a Proxy

Many Hibernate examples describe:

```java
Customer ref = em.getReference(Customer.class, 42L);
Long id = ref.getId(); // May not initialize the proxy.
```

This is often true for typical Hibernate proxies: the proxy already knows its ID so it can return the ID without database data. Yet several factors make this conclusion less absolute:

- Providers may use strategies other than standard proxy subclasses.
- Mappings using field access/property access or composite IDs can introduce differences.
- Bytecode enhancement or getter implementations can affect initialization.
- The JPA specification does not promise every ID getter call on a reference has identical SQL behavior.
- If code also calls `equals`, `toString`, or another getter while logging the ID, those can load data.

If the application **already has `customerId`**, there is no need to call `ref.getId()` to re-read a value the input already provided. Keeping scalar IDs for responses/DTOs where possible also reduces reliance on proxy details.

## 8. When the Entity Already Exists in the Persistence Context

Consider:

```java
Customer a = em.find(Customer.class, 42L);
Customer b = em.getReference(Customer.class, 42L);
```

If `a` is a managed entity in the same persistence context, the provider typically reuses the existing managed representation and does not need to reload all attributes from the database just to supply a reference.

Similarly:

```java
Customer a = em.getReference(Customer.class, 42L);
Customer b = em.find(Customer.class, 42L);
```

`find()` must fulfill entity lookup semantics; if `a` is an uninitialized proxy, the provider may initialize it to satisfy the state-reading request. However, **exact SELECT ordering and count depend on implementation**, not "calling two methods means two SELECTs".

Design-level takeaways:

- The persistence context manages **entity identity**.
- `getReference()` and `find()` do not create two different database rows.
- When the same entity is already managed, the provider can share state and references.
- Do not use `==` between two objects obtained in **two different persistence contexts** to conclude whether they share the same business identity.

In Hibernate, the identity map and proxies also have special rules when using inheritance or enhancement. Do not write business logic depending on a specific proxy class.

## 9. What If the ID Does Not Exist?

This is the difference with the biggest impact on application correctness.

### With `find()`

```java
Customer customer = em.find(Customer.class, 9999L);

if (customer == null) {
    // No Customer found for this ID.
}
```

Normally the result is `null` if the entity does not exist. It fits flows needing a "customer not found" response very well.

### With `getReference()`

```java
Customer ref = em.getReference(Customer.class, 9999L);
```

The provider can create a reference without verifying the ID in the database yet. Under the JPA contract, if the entity does not exist, `EntityNotFoundException` may appear **when accessing the reference's state**, and providers are also allowed to detect/report the error immediately in `getReference()`.

For example:

```java
Customer ref = em.getReference(Customer.class, 9999L);
String name = ref.getFullName(); // May throw EntityNotFoundException.
```

Conversely, if only assigned to a relationship:

```java
Customer ref = em.getReference(Customer.class, 9999L);
em.persist(new PurchaseOrder("PO-X", ref));
```

then the error can occur when inserting the order due to a **FOREIGN KEY violation** in the database, rather than at the `getReference` call.

### A Common Mistake

```java
Customer customer = em.getReference(Customer.class, customerId);

if (customer != null) {
    // DOES NOT prove Customer exists.
}
```

A non-`null` reference **is not proof that the database row exists**. Do not build business logic requiring target verification on this condition.

### Database Constraints Are the Final Safeguard

With a real foreign key:

```sql
FOREIGN KEY (customer_id) REFERENCES customers(id)
```

even if the application only uses a reference by ID, the database still blocks an invalid `customer_id`. Without an FK, orphaned data can be written even though the Java object looks like a valid reference.

**`getReference` does not replace foreign keys, and `FOREIGN KEY` does not replace clear business error messages.** They solve different goals.

## 10. When Should Existence Be Checked Before Saving?

There are two classes of needs.

**Case A: the goal is quickly writing a trusted link, with the database enforcing the FK.**

For example, in an internal workflow where the ID has already been validated by a reliable upstream process, the application can take a reference and let the database constraint act as the final line of defense.

```java
Customer customer = em.getReference(Customer.class, customerId);
em.persist(new PurchaseOrder(orderCode, customer));
```

If the ID is invalid, the transaction can fail at flush/commit. There should be a mechanism mapping database exceptions into an appropriate message/response rather than letting errors leak cryptically.

**Case B: need to check existence or status to make business decisions.**

```java
Customer customer = em.find(Customer.class, customerId);

if (customer == null) {
    throw new CustomerNotFoundException(customerId);
}

if (!customer.isAllowedToOrder()) {
    throw new CustomerCannotOrderException(customerId);
}
```

The snippet assumes the entity has an `isAllowedToOrder()` method and application-defined business exceptions. The real need here is **reading state**, so `find()` makes more sense.

### Should You Call `existsById()` Then `getReferenceById()`?

A sequence like:

```java
if (!customerRepository.existsById(customerId)) {
    throw new CustomerNotFoundException(customerId);
}

Customer customer = customerRepository.getReferenceById(customerId);
```

can be useful if you only need to verify existence without loading state, yet it incurs query work and still has a race condition:

1. Request A checks Customer exists.
2. Request B deletes Customer in another transaction.
3. Request A inserts an order referencing the just-deleted Customer.

Thus, checking existence beforehand **cannot replace the FK**. If detailed state is needed to check rules, calling `findById()` once is usually clearer. For complex concurrency, examine isolation, locking, and parent deletion rules.

## 11. Why Should `getReference()` Not Be Used for "Read for Display" Code?

Unnecessary example:

```java
@Transactional(readOnly = true)
public String getCustomerName(Long id) {
    return em.getReference(Customer.class, id).getFullName();
}
```

This snippet can run, yet semantically the requirement is **reading the customer's name**. `getReference()` does not avoid reading data; the `getFullName()` getter can trigger a query.

Clearer:

```java
@Transactional(readOnly = true)
public String getCustomerName(Long id) {
    Customer customer = em.find(Customer.class, id);

    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }
    return customer.getFullName();
}
```

If only one field is needed, a JPQL projection can be used:

```java
List<String> names = em.createQuery(
    "select c.fullName from Customer c where c.id = :id",
    String.class
)
.setParameter("id", id)
.getResultList();
```

Choosing between `find` and projection also depends on caching, number of fields needed, DTOs, and query plans. Yet both express **the intent to read data**, rather than hiding it behind a lazy reference.

## 12. Are `getReference()` and `LAZY @ManyToOne` the Same?

The two concepts are related but not synonymous.

**Obtaining a reference explicitly:**

```java
Customer ref = em.getReference(Customer.class, 42L);
```

You know the ID and ask JPA to provide a reference to Customer.

**Loading an entity with a lazy relationship:**

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

When reading a PurchaseOrder, the provider knows `customer_id` from the order table and can create a proxy/reference for the corresponding Customer without loading the entire Customer yet.

For example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
Customer customer = order.getCustomer();
```

In Hibernate, `customer` may be an uninitialized reference. When reading:

```java
String name = customer.getFullName();
```

the provider can query the `customers` table.

Distinguish:

- `getReference()` is **a direct API call by ID**.
- `FetchType.LAZY` is **a relationship fetching strategy** in mapping/queries.
- Both can use proxies or lazy-loading mechanisms.
- Obtaining a reference does not automatically turn every association of another entity into LAZY.
- JPA describes LAZY for certain associations as a **hint**; the provider has the right to fetch eagerly when necessary.

### `@ManyToOne` Defaults to EAGER

Per JPA, `@ManyToOne` defaults to `fetch = FetchType.EAGER`. Applications often explicitly declare:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

to reduce unnecessary target loading. However, fetch mode does not replace understanding `getReference()`. If a service reads `order.getCustomer().getFullName()` in a loop, N+1 SELECTs can still occur.

## 13. Closed Persistence Context: Why Can a Reference Become Unreadable?

Suppose code runs in a service:

```java
public Customer loadReference(Long id) {
    return em.getReference(Customer.class, id);
}
```

If the method ends and the persistence context actually closes, an uninitialized reference may no longer have a path to query the database for attributes:

```java
Customer ref = service.loadReference(42L);
String name = ref.getFullName(); // May fail with lazy initialization error.
```

With Hibernate, the common error is `LazyInitializationException`. This is a Hibernate-specific exception, not a mandatory standard error name across every JPA provider.

### Three Situations to Distinguish

| Situation | Ability to Read State When Calling Getter |
|---|---|
| Reference still attached to a persistence context able to query | Provider can initialize/load state |
| Reference already fully initialized before detachment | Loaded fields can be read from the object |
| Reference uninitialized and context closed/detached | Cannot initialize, causing a lazy-loading exception |

Not **every** exit from a `@Transactional` method equals "EntityManager has closed" in every Spring configuration; for example, with Open Session in View or longer-lived transactions/contexts, closing timing can differ. However, relying on such configuration for implicit loading from the web layer often makes SQL hard to control.

A cleaner design fetches the exact data needed **within the transaction and service boundary**, then returns a DTO.

## 14. What Is Wrong with Returning an Entity Reference from an API?

Example:

```java
@GetMapping("/customers/{id}")
public Customer getCustomer(@PathVariable Long id) {
    return entityManager.getReference(Customer.class, id);
}
```

The illustrative snippet omits specific controller/service requirements, yet reveals the problems:

1. The JSON serializer may call `fullName`, `status` getters and trigger SELECTs while building the response.
2. When the persistence context is closed, an uninitialized reference can throw a lazy error.
3. If the entity does not exist, the error can surface late during serialization instead of in the controller.
4. If the entity has bidirectional relationships, the serializer can traverse cycles and load many more entities.
5. The API accidentally exposes the entire internal entity instead of an explicit data contract.

A DTO is usually more appropriate:

```java
public record CustomerResponse(
    Long id,
    String fullName,
    String status
) {}
```

Service:

```java
@Transactional(readOnly = true)
public CustomerResponse getCustomerResponse(Long customerId) {
    Customer customer = em.find(Customer.class, customerId);

    if (customer == null) {
        throw new IllegalArgumentException("Customer not found");
    }

    return new CustomerResponse(
        customer.getId(),
        customer.getFullName(),
        customer.getStatus()
    );
}
```

Because the goal is returning full data, reading state inside the service is justified. There is no reason to keep a lazy reference for the presentation layer if that layer will read its attributes.

## 15. Spring Data JPA: `getReferenceById()` and `findById()`

If the project uses Spring Data JPA:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {}
```

There are two common calls:

```java
Optional<Customer> customer =
    customerRepository.findById(42L);

Customer reference =
    customerRepository.getReferenceById(42L);
```

Core differences:

- `findById(id)`: contract returns `Optional<Customer>`, suitable when needing to know whether found and needing data.
- `getReferenceById(id)`: returns a reference by ID with JPA `getReference` semantics; not an existence verification check.
- Errors for nonexistent references can happen late on access or be detected early by the provider.
- Should be used inside a transaction with an active persistence context if state will subsequently be accessed.

Example creating an order with Spring Data:

```java
@Service
public class CheckoutService {

    private final CustomerRepository customers;
    private final PurchaseOrderRepository orders;

    public CheckoutService(
            CustomerRepository customers,
            PurchaseOrderRepository orders) {
        this.customers = customers;
        this.orders = orders;
    }

    @Transactional
    public void createOrder(Long customerId, String code) {
        Customer customer =
            customers.getReferenceById(customerId);

        PurchaseOrder order = new PurchaseOrder(code, customer);
        orders.save(order);
    }
}
```

The example assumes `PurchaseOrderRepository extends JpaRepository<PurchaseOrder, Long>` and mappings as before.

### `getOne()` / `getById()` in Legacy Code

In many older Spring Data JPA versions, you may encounter `getOne(id)` or `getById(id)`. These APIs have been deprecated in favor of `getReferenceById(id)` in newer Spring Data JPA versions. When upgrading applications, consult the documentation for the exact framework version and use the current API name.

**Do not equate `getReferenceById` with `getById` from other custom repository APIs** just because the names look similar. Meaning is determined by the framework and actual method contract.

## 16. Can a Reference Be Used to Delete an Entity?

A case worth considering:

```java
@Transactional
public void deleteCustomer(Long id) {
    Customer ref = em.getReference(Customer.class, id);
    em.remove(ref);
}
```

The intent is deleting a Customer by ID without reading all attributes. In some mappings/providers, obtaining a reference then removing can be optimized, yet **zero SELECTs is not guaranteed**:

- The provider may need to check whether the entity exists.
- Callbacks like `@PreRemove` or data-dependent logic may exist.
- Cascade remove and associations may need resolution.
- Optimistic locking/version or constraints may require reading state.
- When no row exists, error timing can differ across providers.

If the goal is deleting a row by ID with a JPQL bulk delete:

```java
int affected = em.createQuery(
    "delete from Customer c where c.id = :id"
)
.setParameter("id", id)
.executeUpdate();
```

it can avoid loading the entity, yet there is a crucial difference: **bulk JPQL delete does not apply entity lifecycle and JPA cascades like normal `em.remove`**, and the existing persistence context can go out of sync with the database. Also, foreign keys can still block deletion.

Therefore, do not choose bulk delete or `getReference + remove` just thinking "fewer SQL statements" while bypassing business rules, audit callbacks, and cascades.

## 17. A Reference Does Not Create a New Target Entity

This line:

```java
Customer ref = em.getReference(Customer.class, 42L);
```

**does not create a Customer 42 row in the database**. It only represents a reference by ID. If Customer 42 does not exist yet, `persist(order)` linked to `ref` does not automatically insert Customer.

To create a new Customer, create a new entity and persist per the lifecycle:

```java
Customer customer = new Customer(/* valid data */);
em.persist(customer);
```

The snippet above is pseudocode in intent because the Customer class in Section 3 only had a JPA constructor; provide a valid constructor/factory in actual implementation.

Similarly, when an association has `PERSIST` cascade, do not rely on cascade to "turn a reference of a nonexistent ID into a real entity". Cascade processes entity objects according to state and relationships, not as a mechanism to materialize a target record from a hypothetical proxy.

### A Reference and an Object with a Manually Assigned ID Are Not Equivalent

Do not do:

```java
Customer fake = new Customer();
fake.setId(42L); // Hypothetical API; not a good way to set FK.
order.setCustomer(fake);
```

An application-constructed Java object with ID 42 is not necessarily considered a valid managed entity by JPA. Transient/detached state and cascades can lead to errors. When only needing to link by a known ID, `getReference()` expresses intent more accurately.

## 18. Accessing a Reference Outside a Transaction and Open Session in View

A common architectural mistake:

```java
Customer reference = orderService.getCustomerReference(42L);
String name = reference.getFullName();
```

If the service ends its transaction and the context closes, the getter can fail. Some Spring web apps enable **Open Session in View (OSIV)** to keep the session/persistence context open for presentation; this can allow the getter to still load data when rendering the response. However:

- Queries can fire in controllers, templates, or JSON serialization.
- The business transaction may have already ended when data is loaded.
- N+1 queries and connection usage timing become hard to control.
- Working with OSIV enabled does not guarantee the same behavior in batch jobs, message consumers, or when OSIV is disabled.

A more reliable design returns DTOs or explicitly defined data from the service. If entity state is needed, read it where an appropriate transaction/persistence context is active.

## 19. Proxies and Issues with `getClass()`, `equals()`, `hashCode()`

In Hibernate, a reference may be a proxy subclass of the entity. Therefore:

```java
Customer ref = em.getReference(Customer.class, 42L);
Class<?> actual = ref.getClass();
```

may return a proxy class instead of `Customer.class`. Using `ref.getClass() == Customer.class` for business decisions can fail in proxy environments.

Similarly, an entity's `equals` or `hashCode` may be invoked by `HashSet`, `Map`, logging, or frameworks. If they:

- read lazy associations,
- recurse through bidirectional relationship collections,
- use mutable fields,
- rely strictly on `getClass()` in a proxy-incompatible way,

they can cause unexpected data loading, recursion, or identity bugs.

There is no single equality formula valid for every entity, especially when IDs are generated after persist. Design according to actual identity and lifecycle. Some Hibernate utilities help query the underlying class of a proxy or initialization state, yet those are **provider-specific APIs**, not portable JPA APIs.

### Avoid Using `toString()` to Dump the Entire Entity

A method:

```java
@Override
public String toString() {
    return "Customer{name='" + getFullName() + "'}";
}
```

can trigger loading Customer when logging a reference. If logs only need the ID, log the ID already available from parameters or use a controlled representation rather than traversing the entire object graph automatically.

## 20. Checking Whether State Is Loaded

JPA has an API for checking entity/attribute load status via `PersistenceUnitUtil`:

```java
PersistenceUnitUtil util =
    entityManager.getEntityManagerFactory()
                 .getPersistenceUnitUtil();

Customer ref = entityManager.getReference(Customer.class, 42L);

boolean loaded = util.isLoaded(ref);
```

This API can help inspect load status in specific use cases. However, the answer must be interpreted per the JPA/provider contract and managed state; it does not mean "the getReference call definitely executed zero SQL beforehand".

Hibernate also has utilities such as:

```java
org.hibernate.Hibernate.isInitialized(ref);
```

yet this is a Hibernate-specific API. If the application needs portability across JPA providers, prefer standard APIs and do not depend on proxy class types.

### `EntityManager.contains()` Is Not an Existence Check

```java
boolean managed = em.contains(ref);
```

`contains` answers whether the object is a managed entity in the current persistence context. It is **not** confirmation that the corresponding row currently exists in the database and remains valid at inspection time.

A reference can belong to the context while the target remains unverified because state has not yet needed loading.

## 21. References and First-Level / Second-Level Cache

### First-Level Cache: Persistence Context

Each persistence context has an identity map of managed entities. If Customer 42 has already been loaded, calling `find(Customer.class, 42L)` again in the same context usually needs no extra database query to fetch that same state.

With `getReference()`, the provider can return the existing managed representation. Therefore, choosing between find and getReference cannot be benchmarked by a single statement when the context is already warm.

### Second-Level Cache

If a second-level cache is configured, some data can be retrieved from cache instead of a SQL SELECT. However, second-level cache:

- is not a feature every JPA application enables,
- has specific cache regions and consistency policies,
- does not turn `getReference` into an existence check,
- does not eliminate the need for transaction management and database constraints.

You must also distinguish an object managed inside the context from entity state retrieved from the second-level cache. The two concepts are not completely identical.

### Why Are Benchmarks Easily Misleading?

If you test:

```java
em.find(Customer.class, 42L);
em.getReference(Customer.class, 42L);
```

and conclude `getReference` emits no SELECT, it may simply be because Customer was already loaded by the first call. To understand behavior, specify persistence context state, caching, flush mode, and subsequent operations.

## 22. Using References in a Loop: Optimizing When Only FKs Are Needed

Suppose importing hundreds of orders, each containing only `customerId` and order data:

```java
@Transactional
public void importOrders(List<CreateOrderCommand> commands) {
    for (CreateOrderCommand command : commands) {
        Customer customer = em.getReference(
            Customer.class, command.customerId());

        PurchaseOrder order = new PurchaseOrder(
            command.orderCode(), customer);

        em.persist(order);
    }
}
```

`CreateOrderCommand` is a DTO having `customerId()` and `orderCode()`. If each order only needs an FK, using references can avoid many unnecessary Customer SELECTs.

However, note:

- IDs may repeat across commands; the persistence context can reuse representations.
- If one ID does not exist, a database FK can fail the entire transaction.
- If `@ManyToOne` or cascades/callbacks cause the provider to read data, SELECT counts can differ from expectations.
- If the order entity uses `IDENTITY`, insert batching may be limited in some providers/strategies.
- If importing a very large volume, the persistence context can retain many managed entities; a controlled batching, flush/clear strategy is needed, yet **do not clear while still needing to use managed references without understanding their state**.

When business rules must be checked for every Customer (e.g., ACTIVE status), do not optimize by "reading no Customers at all". You can use a batch query fetching needed IDs and statuses, or a validation strategy, then assign relationships appropriately.

## 23. `getReference()` with Composite Primary Keys

If an entity has a composite key:

```java
@Embeddable
public class ProductStockId implements Serializable {
    private Long warehouseId;
    private String sku;

    protected ProductStockId() {}

    public ProductStockId(Long warehouseId, String sku) {
        this.warehouseId = warehouseId;
        this.sku = sku;
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof ProductStockId that)) return false;
        return Objects.equals(warehouseId, that.warehouseId)
            && Objects.equals(sku, that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(warehouseId, sku);
    }
}
```

and:

```java
@Entity
public class ProductStock {
    @EmbeddedId
    private ProductStockId id;
}
```

then the call:

```java
ProductStockId key = new ProductStockId(7L, "SKU-123");

ProductStock ref =
    em.getReference(ProductStock.class, key);
```

still means obtaining a reference to an entity by ID; here the ID is **a composite key object**. If the reference is only used to create an association, the provider may not need to load ProductStock state immediately, yet it needs all key components to write the corresponding FK.

The ID object must satisfy JPA rules for composite IDs, including `Serializable`, proper equality/hashing, and appropriate constructors. Do not mutate ID components once an entity has a persistent identity.

The code snippet omits imports and unrelated entity members; before use, declare full types, getters, equals, and table/column mappings matching the actual schema.

## 24. getReference Does Not Lock Data and Does Not Solve Concurrency

When calling:

```java
Customer ref = em.getReference(Customer.class, 42L);
```

do not assume that:

- Customer 42 definitely exists.
- Customer 42 cannot be deleted afterward.
- The provider has acquired a database row lock.
- Customer 42 cannot change status before the order is written.
- The current transaction has verified Customer's version.

`getReference()` does not by default request a pessimistic lock or optimistic lock. If locking, status verification, or concurrent change detection is required, use an appropriate transaction/locking strategy.

Example flow:

1. Transaction A creates a reference to Customer 42.
2. Transaction B deletes Customer 42 (if constraints/ordering permit).
3. Transaction A inserts an order with `customer_id = 42`.

If the database has a foreign key, locking and isolation mechanisms resolve the conflict per database rules; the insert may be rejected. A reference does not replace an FK.

If business logic needs to check `status = ACTIVE` at order placement time and maintain an invariant against race conditions, simply checking ACTIVE beforehand may be insufficient; review transaction design, locking, or conditional updates. Do not misuse `getReference` as a "read without checking" shortcut for data-integrity rules.

## 25. `getReference()` and `merge()` Are Two Different Things

JPA beginners sometimes confuse:

- `getReference`: "creates an entity with an ID to save".
- `merge`: "turns any object into managed in place".

Neither is true in that sense.

```java
Customer ref = em.getReference(Customer.class, 42L);
```

obtains a reference by identity in the context. It does not create a new Customer and does not automatically read state.

```java
Customer managed = em.merge(detachedCustomer);
```

copies the detached object's state per `merge` semantics into a managed representation and returns the managed instance. The detached object itself **does not automatically become managed**.

Do not use `merge` just to "attach an FK by ID". If you only have a Customer ID, using a reference expresses intent more clearly, and avoids passing a Customer object missing most attributes into `merge` and accidentally overwriting state with null values.

### Difference from `persist`

```java
em.persist(newCustomer);
```

is meant for a new entity under the JPA lifecycle. If you only want an association to an existing Customer, never `persist` a dummy entity with the same ID as the target.

## 26. Common Errors and When They Surface

| Situation | Cause | Handling |
|---|---|---|
| `getReference` returns an object, then `getName()` throws `EntityNotFoundException` | ID does not exist; provider deferred checking | Use `find` if verification is needed; keep database FK |
| Reference assigned to order, error surfaces on `flush` | `customer_id` does not exist in target table or other constraint violated | Check FK, source ID, transaction, and data |
| Reference returned to controller, getter throws lazy error | Reference uninitialized and context closed | Read state in service or return DTO |
| Assumed `getReference` never runs SELECT | Provider/callback/accessor needed load or entity had different state | Observe SQL in specific case; do not rely on a zero-query promise |
| Called `ref.getId()` and claimed zero SELECT across all providers | Proxy behavior is implementation-specific | Keep input ID when only ID is needed; test in specific environment |
| `ref != null` treated as existence | Non-null reference does not verify DB row | Use `find`/appropriate query or rely on FK for writes |
| `findById` returns empty while `getReferenceById` does not fail immediately | The two APIs have different contracts | Pick API based on existence vs reference need |
| Attaching self-created Java object with ID to order causes state errors | Object is not a valid managed reference | Use `getReference` or `find` |
| Calling `equals`/`toString` triggers unexpected SQL | Methods read lazy attributes or relationships | Design equality/logging to be proxy-safe |
| Serializing entity causes N+1 | Mapper/serializer traverses lazy references | Intentional DTOs, projections, fetch plans |
| `em.contains(ref) == true` yet ID actually does not exist | `contains` only checks managed status | Do not use `contains` to check existence |
| Deleting via reference still runs SELECT | Cascades, callbacks, version/provider needs | Evaluate remove semantics, do not expect absolute optimization |
| After `clear()`, reference cannot load state as before | Entity detached from persistence context | Organize context boundaries, avoid using reference as managed after clear |
| Checked existence beforehand yet insert still fails FK | Race condition between check and insert | Keep FK constraint and handle transaction/exceptions |
| Attaching reference to relation with `cascade = ALL` causes strange behavior | Cascade unsuitable for shared target entity | Choose cascade based on lifecycle ownership, do not use indiscriminately |

## 27. Observing SQL Properly When Learning `getReference()`

To understand the method in a specific Hibernate environment, separate **when obtaining the reference** from **when accessing state**.

A simple scenario in a fresh transaction and persistence context:

```java
@Transactional
public void observe(Long customerId) {
    Customer ref = em.getReference(Customer.class, customerId);

    // Observe SELECT count up to here.

    String name = ref.getFullName();

    // Observe SELECT count after accessing a non-ID field.
    System.out.println(name);
}
```

In Spring Boot with Hibernate 6, you can configure SQL logging for development:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Do not enable bind logging broadly in production, as bound values may contain sensitive data. What to observe:

1. Is there a `SELECT` when calling `getReference`?
2. Is there a `SELECT` when calling `getFullName()`?
3. Was Customer already managed earlier?
4. Is second-level cache enabled?
5. Are the transaction/persistence context still active?
6. What SQL is sent on `persist(order)` and `flush`?
7. What happens with a nonexistent ID?
8. Are any callbacks, cascades, eager associations, or serializers triggering unexpected data reads?

**Observing SQL is a way to learn about your provider, not a replacement for the JPA API contract.** Do not extrapolate from one run that every call to getReference always executes exactly zero SELECTs.

## 28. Exercises Comparing Both Approaches to Setting Relationships

### Exercise A: Creating an Order When Only Customer ID Is Known

Requirement: Customer ID 42 has been confirmed by an upstream system. The order only needs to store the order code and FK.

Appropriate approach:

```java
Customer ref = em.getReference(Customer.class, 42L);
em.persist(new PurchaseOrder("PO-A", ref));
```

Reason: the service only needs a reference by ID. Still, the database FK is needed to validate integrity if the upstream ID is stale.

### Exercise B: Allowing Only ACTIVE Customers to Purchase

Requirement: must inspect Customer status.

Appropriate approach:

```java
Customer customer = em.find(Customer.class, 42L);
if (customer == null) {
    throw new IllegalArgumentException("Missing customer");
}
if (!"ACTIVE".equals(customer.getStatus())) {
    throw new IllegalStateException("Inactive customer");
}
em.persist(new PurchaseOrder("PO-B", customer));
```

Reason: state needs to be read, so a lazy reference does not eliminate the need for SELECT. Under strict concurrency, appropriate locking/transactions are also needed.

### Exercise C: Displaying Customer Name

Requirement: GET API returns `fullName`.

Prefer `find` or a DTO projection to read state explicitly, rather than taking a reference and letting the serializer initialize it implicitly.

### Exercise D: Changing an Order's Customer

If business logic allows reassigning an order to another Customer:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
Customer target = em.getReference(Customer.class, targetCustomerId);

order.changeCustomer(target); // Appropriately defined domain method.
```

This can lead to `UPDATE purchase_orders SET customer_id = ?`; there is no need to read the Customer's name if only changing the FK. However, you must verify business rules allow customer reassignment, check permissions, and handle FK errors if the target does not exist.

### Exercise E: Deleting a Customer That Still Has Orders

Using `getReference + remove` does not solve deletion policy. A database FK may reject it. Determine whether to protect order history, cascade, or soft-delete before choosing the delete operation.

## 29. Decision Tree: Choosing `getReference()` vs. `find()`

```mermaid
flowchart TD
    A[Have entity ID] --> B{Need to read state or check existence?}
    B -->|Yes| C[find or query/projection]
    B -->|No| D{Only need to assign association by ID?}
    D -->|Yes| E[getReference may be suitable]
    D -->|No| F[Choose API per specific operation]
    E --> G[Keep FK constraint and handle invalid ID]
    C --> H[Check null/state then perform business logic]
    G --> I[Flush and commit within transaction]
    H --> I
    F --> I
```

To make a sharper decision, ask yourself:

- Where was the ID verified, and do you need to report "not found" immediately?
- Are target entity attributes needed for business checks?
- Does state need to be read after the transaction ends?
- Are you taking a reference only to set an FK, or will the object be serialized to an API?
- How do the current provider's proxies/enhancement and caching behave?
- Is there a real foreign key in the database sufficient to reject invalid IDs?
- When loading many objects, does the use case face N+1 or need projections?
- Are there access permissions or status rules that must be checked separately on the target?

For complex read queries, `find` is not the only option: JPQL/Criteria queries, fetch joins, entity graphs, and DTO projections may be more suitable.

## 30. Rules to Remember

1. **`getReference()` obtains a reference by ID and is not tasked with loading full state immediately.** Providers can defer loading, yet are permitted to query or detect errors early.
2. **`find()` is appropriate when reading an entity or checking non-existence.** Results can come from the persistence context/cache without necessarily issuing SELECT every time.
3. **Accessing non-ID fields on a lazy reference can trigger a SELECT.** Reading the ID of a proxy often has a specific optimization in Hibernate, yet should not be treated as a portable JPA guarantee.
4. **A reference does not confirm the target row exists.** With a bad ID, you may hit `EntityNotFoundException` when reading state or a foreign key error on flush.
5. **Assigning a reference to `@ManyToOne` is the canonical use case.** Providers typically need only the ID to write the FK, yet the database must still protect referential integrity.
6. **Do not return an unloaded reference outside persistence context boundaries expecting getters to always work.** Read needed data inside the service and use DTOs for APIs.
7. **Do not use `getReference` to replace business validation, locking, or transactions.** It does not verify ACTIVE status, permissions, or existence at all times.
8. **Spring Data JPA `getReferenceById()` carries semantics similar to `EntityManager.getReference()`**, while `findById()` fits flows needing an `Optional` result.
9. **Observe actual SQL per provider, caching, and persistence context**, while distinguishing `persist`, `flush`, and `commit`.

The key takeaway is **choosing when data must be read according to actual business needs**. When only a reference for an FK is needed, `getReference()` expresses intent clearly and can avoid redundant loads. When state must be read or verified, use `find()` or an appropriate query. Understanding those two paths in the persistence context keeps ORM/JPA applications clear in intent, avoids unnecessary SELECTs, preserves data integrity, and maintains predictable transaction behavior.
