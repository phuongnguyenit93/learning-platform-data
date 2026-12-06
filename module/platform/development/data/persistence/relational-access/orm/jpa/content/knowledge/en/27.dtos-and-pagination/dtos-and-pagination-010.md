# Avoiding Returning Entity Graphs Directly Across the Application Communication Layer

When building applications with **JPA**, an entity is not merely a plain data container. It is tied to core ORM mechanisms: the **persistence context**, **lazy loading**, **identity map**, **dirty checking**, **bidirectional relationships**, **fetch strategies**, and **transactions**. By contrast, the application communication boundary—such as REST APIs, GraphQL, gRPC, or message events—requires a **clear, bounded, and controlled data contract**.

Therefore, a key architectural principle is:

> **Do not return raw JPA entities or entire entity graphs from services/repositories to APIs by default. Create use-case-specific DTOs (Data Transfer Objects), load only the data each DTO needs beforehand, and expose only authorized fields.**

A controller may look remarkably concise:

```java
@GetMapping("/orders/{id}")
public SalesOrder getOrder(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
```

yet it can trigger a cascade of problems:

- The serializer accesses a `@OneToMany(fetch = LAZY)` association after the persistence context closes → `LazyInitializationException` or an equivalent error.
- If the persistence context stays open, the serializer triggers **N+1 queries**, potentially loading thousands of unexpected rows.
- `SalesOrder` has a back-reference `OrderItem.order` → infinite JSON recursion.
- `Customer` contains email, phone number, or internal fields that the endpoint has no permission to expose.
- Returning a large entity graph slows responses, increases memory consumption, and breaks the API contract whenever entity mappings change.
- Accepting an entity as a request body for `save`/`merge` opens the door to **mass assignment/over-posting**.

This lesson explains the root causes of those risks and establishes an architecture with **entities in the persistence layer, DTOs at communication boundaries, use-case-driven queries/projections, controlled pagination, and mapping inside transactions**, along with testing practices to safeguard correctness, security, and performance. The context is the **DTOs and Pagination** chapter in the **Data Persistence Relational Access ORM JPA** module.

## 1. How Does an Entity Graph Differ from an API Response?

An **entity graph** in domain/ORM terms is a network of entities and related associations:

```text
SalesOrder
 ├── Customer
 │    ├── Address
 │    └── Account
 ├── OrderItem [0..N]
 │    └── Product
 │         └── Supplier
 ├── Payment [0..N]
 ├── Shipment [0..N]
 └── AuditRecord [0..N]
```

In JPA, some associations are loaded eagerly while others are proxies or lazy collections. **The Java object graph topology does not mean all data is already in RAM**, and calling a getter can cause the provider to query the database.

An **API response** is the information the application deliberately exposes to a caller:

```json
{
  "id": 101,
  "orderNumber": "SO-101",
  "status": "PAID",
  "createdAt": "2026-10-01T09:00:00Z",
  "customer": {
    "id": 7,
    "displayName": "Minh Tran"
  },
  "itemCount": 3
}
```

This response does not need:

- Detailed customer addresses.
- Tokens, internal flags, support notes, or audit history.
- All products, suppliers, or other orders of the customer.
- Every payment, line item, or shipment of the order.
- Internal ORM proxies or metadata.

An entity graph models **navigation paths from object to object**; a response DTO specifies **what data the caller is permitted to receive for a given operation**.

### 1.1. Architectural Boundary Diagram

```mermaid
flowchart LR
    C["Client / HTTP / Message consumer"]
    A["Controller / Transport adapter"]
    S["Application service"]
    R["Repository / JPA query"]
    D[("Database")]
    M["DTO mapper / projection"]

    C -->|"Request DTO"| A
    A --> S
    S --> R --> D
    R -->|"Entity / projection"| S
    S --> M
    M -->|"Response DTO"| A
    A -->|"JSON / message"| C
```

Properties to preserve:

1. **Entities** stay managed inside the persistence/application boundary.
2. **DTOs** are constructed at a clear point before leaving the application boundary.
3. DTO data is fetched intentionally through projections or explicit fetch plans.
4. Access rights and tenant scope are enforced **before** data is returned.
5. Serialization reads pre-built DTOs and is never used as a query execution layer.

## 2. An Entity Model Prone to Trouble

Consider a sales domain where `SalesOrder` references customer, items, and payments.

### 2.1. `SalesOrder`

```java
package example.sales.domain;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "sales_orders")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<Payment> payments = new ArrayList<>();

    @Version
    private long version;

    protected SalesOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderItem> getItems() { return items; }
    public List<Payment> getPayments() { return payments; }
    public long getVersion() { return version; }

    public void changeStatus(OrderStatus next) {
        // A real system must validate legal state transitions.
        this.status = next;
    }
}
```

Enum:

```java
package example.sales.domain;

public enum OrderStatus {
    DRAFT, PAID, SHIPPED, CANCELLED
}
```

### 2.2. `Customer` with Fields That Should Not Be Exposed

```java
package example.sales.domain;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    private String displayName;
    private String email;

    @Column(name = "internal_risk_score")
    private Integer internalRiskScore;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<SalesOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
    public String getEmail() { return email; }
    public Integer getInternalRiskScore() {
        return internalRiskScore;
    }
    public List<SalesOrder> getOrders() { return orders; }
}
```

`internalRiskScore` exists for internal administration and risk assessment. A buyer-facing API must not automatically expose it merely because the entity has a public getter.

### 2.3. `OrderItem` and `Payment`

```java
package example.sales.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_items")
public class OrderItem {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    private String productSku;
    private int quantity;
    private BigDecimal unitPrice;

    protected OrderItem() {}

    public Long getId() { return id; }
    public SalesOrder getOrder() { return order; }
    public String getProductSku() { return productSku; }
    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

```java
package example.sales.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "payments")
public class Payment {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    private BigDecimal amount;
    private String method;
    private String providerReference;

    protected Payment() {}

    public Long getId() { return id; }
    public SalesOrder getOrder() { return order; }
    public BigDecimal getAmount() { return amount; }
    public String getMethod() { return method; }
    public String getProviderReference() {
        return providerReference;
    }
}
```

This model is completely normal for JPA persistence. Problems emerge when you **try to serialize these entities directly** into JSON responses.

## 3. Anti-Pattern: Controller Returning `@Entity`

Example:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final SalesOrderRepository repository;

    public OrderController(SalesOrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public SalesOrder get(@PathVariable Long id) {
        return repository.findById(id)
            .orElseThrow();
    }
}
```

This controller exposes `SalesOrder` and its getters to the JSON serializer:

```text
getCustomer()
getItems()
getPayments()
getVersion()
...
```

A serializer (such as Jackson in Spring MVC) can traverse them via bean/property introspection depending on configuration:

```text
SalesOrder.getCustomer()
  -> Customer.getOrders()
     -> SalesOrder.getCustomer()
        -> ...
```

Or:

```text
SalesOrder.getItems()
  -> Hibernate lazy collection initialization
     -> SQL SELECT ...
```

Or:

```text
SalesOrder.getCustomer()
  -> Customer.getInternalRiskScore()
     -> internal field leaks into response
```

Never assume Hibernate proxies or Jackson automatically understand **business intent and authorization rules**. Jackson inspects Java properties; it does not know this endpoint “only wants the order and customer name.”

### 3.1. Equally Flawed on the Request Input Side

A controller like:

```java
@PutMapping("/{id}")
public SalesOrder update(
        @PathVariable Long id,
        @RequestBody SalesOrder request) {
    return repository.save(request);
}
```

is even more hazardous:

- The caller can submit fields they are not allowed to modify.
- `tenantId`, `status`, `customer`, `version`, or `id` can be manipulated unintentionally.
- JPA `save`/`merge` is not an authorization guard and does not enforce valid business state transitions.
- Nested collections in the request can trigger cascading, replacement, or detached-state bugs.

Both **request** and **response** directions require dedicated DTOs; both “returning entities directly” and “accepting entities directly” tightly couple the persistence model to the API contract.

## 4. Risk 1: Lazy Loading During Serialization

JPA associations are commonly configured as:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderItem> items;
```

When the service fetches `SalesOrder`, `items` is typically uninitialized. Once the transaction/persistence context closes:

```text
Controller receives SalesOrder
     |
     v
HTTP framework begins JSON serialization
     |
     v
Jackson calls order.getItems()
     |
     v
Hibernate needs to query DB to initialize collection
     |
     v
No active Session / Persistence Context
     |
     v
LazyInitializationException
```

Typical Hibernate error:

```text
org.hibernate.LazyInitializationException:
failed to lazily initialize a collection of role:
example.sales.domain.SalesOrder.items
could not initialize proxy - no Session
```

Exact messages vary across Hibernate versions and proxy/collection types. This exception is Hibernate-specific; other JPA providers behave differently.

### 4.1. The Root Cause Is Not “JPA Is Broken”

An entity with lazy associations needs an active persistence context/Session to initialize them. If the communication layer asks for more data **after the unit of work ends**, the architecture is letting serialization dictate the fetch plan too late.

### 4.2. Do Not Fix This by Making All Associations EAGER

Reacting with:

```java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderItem> items;
```

may hide a lazy error in one spot while spawning unwanted queries or large JOINs across every unrelated use case. In particular, multiple `EAGER` to-many collections cause SQL row multiplication or provider limits such as Hibernate's multiple-bag restriction.

**Better approach:** Decide which fields the DTO requires, load those fields inside the service boundary, and return a DTO containing zero lazy proxies.

## 5. Open EntityManager in View Is Not an API Design Solution

Some Spring Web applications enable **Open EntityManager in View** (OEIV/OSIV). It keeps the persistence context bound to the HTTP request past the service transaction, allowing lazy loading while views or serializers traverse associations.

As a result, an entity-returning endpoint might behave as:

```text
On machine A:
    JSON succeeds (OSIV enabled)

On machine B:
    LazyInitializationException (OSIV disabled)
```

That **does not mean machine A's endpoint is well designed**. With OSIV active:

- Serializers emit SQL queries that neither controllers nor services intentionally designed.
- Nested associations trigger N+1 queries and pull unexpectedly wide graphs.
- Data reads can occur outside the completed business transaction, hurting consistency guarantees.
- Requests hold onto persistence resources longer per configuration behavior.
- JSON output can implicitly change whenever new getters or relations are added.

In Spring Boot, applications often configure:

```properties
spring.jpa.open-in-view=false
```

This is an architectural choice to avoid relying on lazy SQL in the web layer rather than a mandatory setting for every system. Even if OSIV remains enabled for other reasons, **services should return fully populated DTOs** so serializers never touch entities.

### 5.1. Do Not Put `@Transactional` on Controllers Just to Serialize Entities

`@Transactional` on a controller does not guarantee that response body serialization runs inside the transaction, because HTTP frameworks typically serialize the return value after the controller method exits. Proxy/AOP mechanics, filters, and request lifecycles vary across frameworks.

Instead of stretching transactions over HTTP rendering:

```text
Service transaction:
    query + authorization + DTO mapping
    -> close transaction

Controller:
    return DTO

HTTP serializer:
    serialize plain Java data only
```

## 6. Risk 2: JSON Infinite Loops from Bidirectional Relationships

Given:

```java
class SalesOrder {
    @OneToMany(mappedBy = "order")
    List<OrderItem> items;
}

class OrderItem {
    @ManyToOne
    SalesOrder order;
}
```

The object graph contains cycles:

```text
Order#101
  -> items[0]
     -> order #101
        -> items[0]
           -> order #101
              -> ...
```

When a serializer follows every relation, it recurses until failing with `StackOverflowError`, cycle-detection mapping errors, or huge JSON payloads depending on serializer configuration.

### 6.1. Why Does the Domain Have Bidirectional Relationships?

In persistence/domain code, bidirectional mappings can be handy:

- Navigate from order to its items.
- Navigate from an item to its owning order.
- Synchronize both sides when setting foreign keys.

However, **an API response does not need to mirror every edge of the object graph**. A detail JSON payload can return items with just ID, SKU, and quantity without embedding the parent order back inside each item.

### 6.2. DTOs Turn the Graph Into a Bounded-Depth Tree

```json
{
  "id": 101,
  "orderNumber": "SO-101",
  "items": [
    {"id": 8001, "sku": "KB-10", "quantity": 2},
    {"id": 8002, "sku": "MS-20", "quantity": 1}
  ]
}
```

`items` entries hold only what the viewer needs. With no `item.order` reference pointing back to the parent, unintended recursion disappears.

## 7. Risk 3: Over-Fetching and N+1 Queries

Suppose an endpoint returns 50 orders:

```java
@GetMapping
public List<SalesOrder> list() {
    return repository.findAll();
}
```

If the JSON serializer accesses:

```text
order.customer.displayName
order.items
order.payments
```

then with lazy associations the provider can execute:

```text
1 SELECT orders
50 SELECT customers   (fewer if customers repeat or hit cache)
50 SELECT items
50 SELECT payments
```

Totaling up to **151 SQL statements** instead of a deliberate query plan. Exact counts depend on caches, batch fetching, entity graphs, provider behavior, and persistence context state.

### 7.1. Putting Both Collections Into JOIN FETCH Isn't Great Either

```sql
select distinct o
from SalesOrder o
left join fetch o.items
left join fetch o.payments
```

If each order has 10 items and 6 payments, the query can generate:

\[
50 \times 10 \times 6 = 3000
\]

SQL rows, even though the list only needs 50 root orders. On Hibernate, multiple bag-semantic collections can also throw `MultipleBagFetchException`.

### 7.2. Do Not Force the Serializer to Be Your Fetch Planner

When a serializer can freely traverse any association, adding a single getter on an entity can drastically change an endpoint's SQL behavior without touching controller code—causing **unpredictable performance**.

DTOs declare data contracts upfront:

```text
Order list API:
    id, orderNumber, status, createdAt, customerName

Order detail API:
    id, orderNumber, status, customer brief,
    bounded items preview or dedicated endpoint
```

Every field has an explicit query/fetch plan source; serialization triggers zero SQL.

## 8. Risk 4: Data Leakage and Broken Access Control

If the `Customer` entity has:

```java
private String email;
private Integer internalRiskScore;
private String supportNote;
```

returning `SalesOrder.customer` exposes all readable properties whenever getters/field visibility allow. Being permitted to view an order does not imply permission to read **every** attribute of the customer.

A routine persistence change:

```java
// Added by a developer for internal support workflows.
private String investigationMemo;

public String getInvestigationMemo() {
    return investigationMemo;
}
```

accidentally alters the **public API** if the entity is serialized directly.

### 8.1. Allowlist-Based DTOs

Instead of hiding fields with a denylist:

```java
@JsonIgnore
private String internalRiskScore;
```

explicitly declare **only the fields permitted to be exposed**:

```java
public record CustomerBriefResponse(
    Long id,
    String displayName
) {}
```

Now even if `internalRiskScore` or `investigationMemo` is added to the entity later, `CustomerBriefResponse` **never leaks them into JSON**.

### 8.2. DTOs Do Not Replace Authorization

A DTO containing only `id` and `status` still leaks data if the query returns orders belonging to another tenant. **DTOs control field shape; authorization controls who may access which rows.**

Repository queries must filter properly:

```java
select o
from SalesOrder o
where o.id = :id
  and o.tenantId = :tenantId
```

where `tenantId` comes from the authenticated context/authorized scope, never blindly from a request parameter.

### 8.3. Role-Specific Responses

Support staff may view payment references while buyers only see order status and totals. Define role-appropriate DTOs:

```java
public record CustomerOrderResponse(
    Long id,
    String orderNumber,
    OrderStatus status
) {}

public record StaffOrderResponse(
    Long id,
    String orderNumber,
    OrderStatus status,
    String supportReference
) {}
```

Do not share one entity across every role hoping the serializer guesses permissions per endpoint.

## 9. Risk 5: Locking the API Contract to the Database Model

Entities evolve frequently due to:

- Adding or moving relationships.
- Renaming persistent attributes.
- Refactoring inheritance or embedded value objects.
- Splitting one table into several.
- Adding caching, auditing, or technical metadata.
- Switching JPA providers or bytecode-enhancement strategies.

When HTTP responses serialize entities directly, those persistence changes alter public field names, nested structures, or null/lazy values even though **API requirements never changed**.

### 9.1. DTOs Act as an Anti-Corruption Layer

The entity may use:

```java
private String orderNumber;
```

while the API specifies:

```json
{
  "orderCode": "SO-101"
}
```

A DTO defines the API contract:

```java
public record OrderPublicResponse(
    Long id,
    String orderCode
) {}
```

Mapping:

```java
new OrderPublicResponse(
    entity.getId(),
    entity.getOrderNumber());
```

Later, renaming `orderNumber` to `externalReference` only updates the mapper or query, **without breaking the JSON contract**.

### 9.2. DTOs Need Not Be 1:1 with Database Tables

A response can combine:

- Columns from multiple entities.
- Computed aggregates like `itemCount`.
- Client-oriented formatting.
- Links/IDs referencing related resources.
- Status derived from multiple fields.

It represents a use-case contract, not “the entity minus annotations.”

## 10. What Is a DTO? Distinguishing Three Common Roles

A **Data Transfer Object (DTO)** is a data carrier used to transfer information across layers or systems under a defined contract. It typically carries no JPA mapping annotations and is not managed by an `EntityManager`.

In application design, distinguish:

| Type | Purpose | Examples |
|---|---|---|
| **Request DTO** | Accepts strictly the fields callers may supply | `CreateOrderRequest`, `UpdateOrderStatusRequest` |
| **Response DTO** | Exposes exact data clients need | `OrderListResponse`, `OrderDetailResponse` |
| **Query Projection DTO** | Receives selected columns directly from JPQL/Criteria/SQL | `OrderSummaryRow`, `ItemCountRow` |

A single class can occasionally serve as both projection and response, though that is not always ideal. When query/domain models and public APIs evolve at different speeds, separating internal projections from response contracts prevents coupling.

### 10.1. Java `record` Fits Immutable DTOs Well

With Java 17+:

```java
package example.sales.api;

import java.time.Instant;
import example.sales.domain.OrderStatus;

public record OrderListResponse(
    Long id,
    String orderNumber,
    OrderStatus status,
    Instant createdAt,
    String customerName
) {}
```

A `record` provides a canonical constructor and accessors representing a data snapshot. It needs no `@Entity` annotation and carries no persistence context.

**Caveat:** records are shallowly immutable. If a record holds a mutable `List`, callers can still mutate list contents through that reference. Use `List.copyOf(...)` in constructors or mappers when strict snapshot immutability is needed.

### 10.2. DTOs Do Not Guarantee Security Automatically

A record like:

```java
public record UnsafeCustomerResponse(
    String email,
    String internalRiskScore
) {}
```

still exposes sensitive data if a developer deliberately adds those fields. DTOs **enable allowlist design and code review**, rather than replacing security policies, reviews, or authorization.

## 11. Designing Separate Responses for List vs Detail

A list endpoint rarely needs every detail.

### 11.1. Compact List Response

```java
public record OrderListResponse(
    Long id,
    String orderNumber,
    OrderStatus status,
    Instant createdAt,
    String customerName
) {}
```

Example JSON:

```json
{
  "id": 101,
  "orderNumber": "SO-101",
  "status": "PAID",
  "createdAt": "2026-10-01T09:00:00Z",
  "customerName": "Minh Tran"
}
```

No items or payments are included. The list API can return dozens of records with a small, predictable payload.

### 11.2. Bounded Detail Response

```java
import java.time.Instant;
import java.math.BigDecimal;
import java.util.List;

public record CustomerBriefResponse(
    Long id,
    String displayName
) {}

public record OrderItemResponse(
    Long id,
    String productSku,
    int quantity,
    BigDecimal unitPrice
) {}

public record PaymentBriefResponse(
    Long id,
    BigDecimal amount,
    String method
) {}

public record OrderDetailResponse(
    Long id,
    String orderNumber,
    OrderStatus status,
    Instant createdAt,
    CustomerBriefResponse customer,
    List<OrderItemResponse> itemPreview,
    long totalItemCount,
    boolean hasMoreItems,
    long version
) {}
```

These records are grouped together to illustrate structure; in real Java projects, multiple `public` top-level types go in separate source files or adjust visibility appropriately.

Key details:

- `customer` contains only ID and `displayName`.
- `itemPreview` is **explicitly bounded**, never mistaken for all items.
- `totalItemCount`/`hasMoreItems` inform the client whether more records exist.
- `version` supports optimistic locking on subsequent write requests if the API requires it.
- Do not embed raw `Payment` entities or all payments into the default detail response; payment details can live under a separate endpoint/role check.

### 11.3. Never Name a Field “items” If Only a Subset Is Returned Without Clarifying

If the server returns 20 out of 50 items labeled as:

```json
{"items":[{"id":1}, {"id": 2}]}
```

clients may assume the order has only 2 items. Naming it `itemPreview` or wrapping with pagination metadata makes the contract explicit:

```json
{
  "itemPreview": [{"id": 1}, {"id": 2}],
  "totalItemCount": 50,
  "hasMoreItems": true
}
```

Where no preview is needed, returning just `itemCount` and a link to `/orders/{id}/items` is also clean.

## 12. Why Never Embed Unbounded Collections by Default?

Suppose a customer has 40,000 orders, each with 20 items and 5 payments. Returning:

```text
Customer
  -> all Orders
     -> all Items
     -> all Payments
```

spans millions of records before even counting products. A single “get customer” endpoint turns into a massive export job.

### 12.1. Bound Every Level

A well-bounded contract:

```text
GET /customers/7
    -> CustomerBriefResponse + orderCount

GET /customers/7/orders?page=0&size=20
    -> Page<OrderListResponse>

GET /orders/101
    -> OrderDetailResponse + itemPreview (max 10)

GET /orders/101/items?page=0&size=50
    -> Page<OrderItemResponse>
```

**Graph depth must be bounded.** This is not merely a serialization concern; it is fundamental to API scalability and stability.

### 12.2. Child Collections Can Have Extreme Skew

Never assume “each order has at most 5 items” based on test fixtures. Inspect p95/p99/max cardinalities, impose bounds, or paginate child resources. A few outlier records can trigger OutOfMemoryErrors even when average size looks tiny.

### 12.3. When Is Embedding a Collection Reasonable?

Embedding a small collection with a **hard business-enforced upper bound** can be more convenient than an extra endpoint—for example, a strictly capped delivery address list or an enum-like list under 10 items. Still, let the business contract drive that choice rather than just following an existing entity association.

## 13. Approach 1: Direct Projection from JPQL to DTO

For list pages, the cleanest approach is usually **not loading `SalesOrder` entities at all**, instead `SELECT`ing strictly the response columns.

JPQL constructor projection:

```java
List<OrderListResponse> result = em.createQuery(
        "select new example.sales.api.OrderListResponse(" +
        "o.id, o.orderNumber, o.status, " +
        "o.createdAt, c.displayName) " +
        "from SalesOrder o " +
        "join o.customer c " +
        "where o.tenantId = :tenantId " +
        "order by o.createdAt desc, o.id desc",
        OrderListResponse.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(20)
    .getResultList();
```

Explanation:

1. `select new ...OrderListResponse(...)` constructs DTOs directly.
2. `join o.customer c` is a **to-one join**, avoiding to-many multiplication caused by joining items or payments.
3. `WHERE` enforces tenant filtering **at the database level**.
4. `ORDER BY` includes an `id` tie-breaker for deterministic ordering.
5. `setMaxResults(20)` bounds parent list rows; no to-many collection is fetched.
6. The result is a DTO, not a managed `SalesOrder`, so serializers cannot secretly call `getItems()` on an entity.

### 13.1. Why Are Projections Typically Cheaper Than Entity Fetches?

An entity query:

```java
select o from SalesOrder o
```

reads all mapped columns and registers managed entities in the persistence context. A projection:

```java
select new ...OrderListResponse(
    o.id, o.orderNumber, o.status, o.createdAt, c.displayName)
```

requests only the needed values, reducing:

- Bytes transferred from the database.
- Managed entity count and dirty-checking overhead.
- Risk of accidental association serialization.
- Loading unused columns.

**Do not assume every DTO projection SELECT is automatically faster:** query plans, joins, indexes, and data volume still govern speed. The clear win is explicit, predictable shape.

### 13.2. Limitations of Constructor Projections

JPQL `select new` requires:

- Matching class name and constructor.
- Matching argument order and types.
- Valid persistent attributes/expressions.

Compilers do not always validate JPQL strings against DTO constructors at compile time. Refactoring constructor signatures, field types, or switching providers can cause runtime query errors; cover them with integration tests.

### 13.3. Avoid Returning Arbitrary `Map<String, Object>` When a Contract Exists

Tuple/map projections are flexible yet weakly typed and fragile during refactoring. For stable APIs, dedicated record/class DTOs make API docs, tests, and client SDK generation far more reliable.

## 14. Approach 2: Entity-to-DTO Mapping at the Service Boundary

When a use case executes domain logic on managed entities or reads a small, known graph, load entities and map them into DTOs within the transaction.

Manual mapper:

```java
public final class OrderMapper {
    private OrderMapper() {}

    public static CustomerBriefResponse toBrief(
            Customer customer) {
        return new CustomerBriefResponse(
            customer.getId(),
            customer.getDisplayName());
    }

    public static OrderItemResponse toItem(
            OrderItem item) {
        return new OrderItemResponse(
            item.getId(),
            item.getProductSku(),
            item.getQuantity(),
            item.getUnitPrice());
    }
}
```

### 14.1. Mappers Do Not Control the Fetch Plan

Code like:

```java
entity.getCustomer().getDisplayName()
```

triggers lazy loading if `customer` was not fetched. Likewise:

```java
entity.getItems().stream().map(...)
```

can load tens of thousands of items unexpectedly.

Hence **manual mapping does not eliminate N+1 automatically**. Design the query so everything the mapper touches is already fetched, or use a direct projection.

### 14.2. Keep Mapping Inside the Transaction / Unit of Work

```java
@Service
public class OrderQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public CustomerBriefResponse loadCustomer(Long customerId) {
        Customer customer = em.find(Customer.class, customerId);
        if (customer == null) {
            throw new ResourceNotFoundException();
        }
        return OrderMapper.toBrief(customer);
    }
}
```

This is an architectural illustration: `ResourceNotFoundException` is an application exception mapped to HTTP 404 per policy. In multi-tenant systems, queries must also filter by tenant/ownership rather than doing global ID lookups via `find`.

The DTO is constructed **before the service method exits**. Afterward the controller serializes a scalar record with no open `EntityManager` required.

### 14.3. When to Prefer Mapping Over Direct Projections?

- The use case invokes domain methods on managed entities.
- The entity graph is small, fixed, and well-controlled.
- The query already fetches the required associations without heavy row multiplication.
- Business validations run before returning data.

For read-only lists or reporting, direct DTO projections are generally simpler and more efficient.

## 15. Approach 3: Using a Mapping Library Such as MapStruct

With many DTOs, hand-written mappers can get repetitive. Libraries like **MapStruct** generate mapping code at compile time from annotations.

Conceptual example:

```java
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;

@Mapper(componentModel = "spring")
public interface OrderSummaryMapper {

    @Mapping(
        target = "customerName",
        source = "customer.displayName"
    )
    OrderListResponse toListResponse(SalesOrder order);
}
```

MapStruct requires configuring dependencies and annotation processors per project version; it is **not a standard JPA API**.

### 15.1. Mapping Libraries Do Not Fix Fetch Bugs

`source = "customer.displayName"` simply emits a getter call on lazy `Customer`. Running that mapper across 100 `SalesOrder` entities with unfetched customers still causes N+1.

Similarly:

```java
@Mapping(target = "items", source = "items")
```

is not automatically safe if `items` can be huge. Mapping annotations never replace deciding **which DTO fields are allowed and which queries fetch the data**.

### 15.2. Review Generated Mappers

When mapping entity-to-DTO:

- Avoid auto-mapping every matching property name into public responses if security demands an allowlist.
- Map only needed nested fields.
- Never accidentally touch uninitialized collections.
- Check null handling, enum mapping, and cyclic paths.
- Verify exact JSON output via tests.

Mapping libraries reduce boilerplate; they do not make raw entities API-safe automatically.

## 16. Designing Detail Queries Without Returning Full Collection Graphs

Suppose `GET /orders/{id}` wants:

- Order metadata.
- Customer name.
- Preview of at most 10 items.
- Total item count.

Split into a few **explicit, bounded** queries returning a single DTO.

### 16.1. Query Root + To-One

```java
SalesOrder order = em.createQuery(
        "select o from SalesOrder o " +
        "join fetch o.customer " +
        "where o.id = :id " +
        "and o.tenantId = :tenantId",
        SalesOrder.class)
    .setParameter("id", orderId)
    .setParameter("tenantId", tenantId)
    .getSingleResult();
```

Since `customer` is to-one, a `JOIN FETCH` here avoids collection row multiplication. If no row matches, `getSingleResult()` throws `NoResultException`, which the service translates into 404 or access denial per security policy.

### 16.2. Query Preview Items via DTO

```java
List<OrderItemResponse> itemPreview = em.createQuery(
        "select new example.sales.api.OrderItemResponse(" +
        "i.id, i.productSku, i.quantity, i.unitPrice) " +
        "from OrderItem i " +
        "where i.order.id = :orderId " +
        "order by i.id asc",
        OrderItemResponse.class)
    .setParameter("orderId", orderId)
    .setMaxResults(10)
    .getResultList();
```

This fetches only the first 10 items, **never calling `order.getItems()` to materialize the entire collection and slice in Java**.

### 16.3. Query Count

```java
long totalItemCount = em.createQuery(
        "select count(i) from OrderItem i " +
        "where i.order.id = :orderId",
        Long.class)
    .setParameter("orderId", orderId)
    .getSingleResult();
```

`COUNT` runs only after the order's tenant/ownership was verified. If child IDs are global and this query might be called independently from another service, include a tenant/ownership predicate on the child query or enforce service-level authorization.

### 16.4. Assemble the Response Cleanly

```java
return new OrderDetailResponse(
    order.getId(),
    order.getOrderNumber(),
    order.getStatus(),
    order.getCreatedAt(),
    new CustomerBriefResponse(
        order.getCustomer().getId(),
        order.getCustomer().getDisplayName()),
    List.copyOf(itemPreview),
    totalItemCount,
    totalItemCount > itemPreview.size(),
    order.getVersion()
);
```

Strengths:

- Serializes no Hibernate proxies.
- Selects only authorized customer fields.
- Item preview is bounded in SQL.
- JSON contains no `OrderItem.order` back-reference.
- Never loads `payments` when the endpoint does not use them.

### 16.5. Separate Service Transactions from JSON Serialization

Service:

```java
@Transactional(readOnly = true)
public OrderDetailResponse getOrderDetail(
        String tenantId, Long orderId) {
    // Query root + customer.
    // Query item preview and count.
    // Return response DTO.
}
```

Controller:

```java
@GetMapping("/{id}")
public OrderDetailResponse get(
        @PathVariable Long id) {
    String tenantId = authenticatedTenant();
    return queryService.getOrderDetail(tenantId, id);
}
```

`authenticatedTenant()` illustrates an application abstraction retrieving the verified tenant from the security context, not a built-in Spring method. Production code hooks into your authentication/authorization infrastructure.

## 17. Structuring Related APIs by Resource and ID

Not every association belongs as a nested JSON object. In REST designs, responses often return **reference IDs** and links to dedicated endpoints:

```json
{
  "id": 101,
  "orderNumber": "SO-101",
  "customerId": 7,
  "itemCount": 125,
  "links": {
    "items": "/api/orders/101/items",
    "customer": "/api/customers/7"
  }
}
```

This is an illustrative API shape; exposing customer links must still obey authorization policies. Benefits:

- Order details avoid dumping every item.
- Items paginate independently.
- The Customer resource maintains its own contract and permissions.
- JSON depth does not explode as domain relationships grow.
- Clients fetch only the related resources they actually need.

### 17.1. Avoid Unbounded JSON Depth

Avoid designing:

```text
Order -> Customer -> Orders -> Customers -> ...
```

Even if the serializer resolves cycles via object identity, payloads become awkward, unstable, and expensive to query.

### 17.2. ID References Alone Aren't Always Enough

Sometimes a list needs the customer's name so clients do not make N follow-up requests. **Denormalize selectively in the response DTO**:

```java
public record OrderListResponse(
    Long id,
    String orderNumber,
    String customerName
) {}
```

This is a lightweight to-one projection, not embedding the full `Customer` entity.

### 17.3. Event/Message Contracts Need Dedicated DTOs Too

This principle extends beyond REST. When publishing events:

```json
{
  "eventType": "OrderPaid",
  "eventVersion": 1,
  "orderId": 101,
  "tenantId": "TENANT_A",
  "occurredAt": "2026-10-01T09:00:00Z"
}
```

A dedicated domain event payload provides a far more stable schema than serializing raw `SalesOrder` entities. Still, when publishing to a broker, handle transactional outbox guarantees and data classification—DTOs govern payload shape, not delivery consistency.

## 18. Pagination Is Part of the API Contract

Beyond avoiding full entity graphs, applications must avoid returning **unbounded numbers of root entities**. An endpoint like:

```java
@GetMapping("/orders")
public List<SalesOrder> list() {
    return repository.findAll();
}
```

both leaks entities and lacks pagination bounds. As data grows from 1,000 to 10 million rows, latency spikes, heap usage balloons, gateways time out, and connection pools starve.

Switch to:

```text
GET /api/orders?page=0&size=20
```

returning only chosen fields:

```json
{
  "content": [
    {
      "id": 101,
      "orderNumber": "SO-101",
      "status": "PAID",
      "createdAt": "2026-10-01T09:00:00Z",
      "customerName": "Minh Tran"
    }
  ],
  "page": 0,
  "size": 20,
  "totalElements": 1042,
  "totalPages": 53,
  "hasNext": true
}
```

This page contains **DTOs**, never `Page<SalesOrder>` directly.

### 18.1. Interpreting Page Metadata Accurately

| Field | Meaning |
|---|---|
| `page` | Zero-based page index, standard in Spring Data |
| `size` | Maximum items per page |
| `content` | List of DTOs on the current page |
| `totalElements` | Total matching roots as of the count query |
| `totalPages` | Total pages given total rows and page size |
| `hasNext` | Whether a subsequent page exists under the active pagination strategy |

Not every API needs `totalElements`. When `COUNT` is costly or data mutates continuously, prefer `Slice` or cursor/keyset pagination over `Page`.

### 18.2. Input Validation Limits Are Mandatory

Enforce:

```text
page >= 0
1 <= size <= 100
sort restricted to an API allowlist
```

Never let clients request `size=100000000` or sort by sensitive fields or large to-many associations.

## 19. Spring Data JPA: Returning `Page<DTO>` Instead of `Page<Entity>`

Repository example using JPQL constructor projection:

```java
package example.sales.persistence;

import example.sales.api.OrderListResponse;
import example.sales.domain.SalesOrder;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface SalesOrderRepository
        extends JpaRepository<SalesOrder, Long> {

    @Query(
        value = """
            select new example.sales.api.OrderListResponse(
                o.id, o.orderNumber, o.status,
                o.createdAt, c.displayName)
            from SalesOrder o
            join o.customer c
            where o.tenantId = :tenantId
            order by o.createdAt desc, o.id desc
            """,
        countQuery = """
            select count(o)
            from SalesOrder o
            where o.tenantId = :tenantId
            """
    )
    Page<OrderListResponse> findList(
        @Param("tenantId") String tenantId,
        Pageable pageable
    );
}
```

Key properties:

- The data query returns strictly `OrderListResponse` fields.
- The count query is independent and fetches no collections.
- `join o.customer c` is to-one, safe given required `customer`.
- `ORDER BY` includes `o.id` as tie-breaker.
- `Pageable` controls offset/limit over root orders.

**Version note:** this uses Spring Data JPA rather than pure Jakarta Persistence. `@Query` handling can vary slightly across Spring Data versions; integration tests should verify constructor projections, `countQuery`, and real pagination behavior.

### 19.1. Do Not Expose Framework `Page` Directly in Public JSON

Define a controlled public wrapper:

```java
package example.sales.api;

import java.util.List;

public record PageResponse<T>(
    List<T> content,
    int page,
    int size,
    long totalElements,
    int totalPages,
    boolean hasNext
) {
    public PageResponse {
        content = List.copyOf(content);
    }
}
```

Service:

```java
@Transactional(readOnly = true)
public PageResponse<OrderListResponse> listOrders(
        String tenantId, int page, int size) {

    if (page < 0 || size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid pagination");
    }

    Page<OrderListResponse> result =
        repository.findList(
            tenantId,
            PageRequest.of(page, size));

    return new PageResponse<>(
        result.getContent(),
        result.getNumber(),
        result.getSize(),
        result.getTotalElements(),
        result.getTotalPages(),
        result.hasNext());
}
```

Corresponding Spring Data imports are `Page` and `PageRequest`; `@Transactional` is `org.springframework.transaction.annotation.Transactional`.

Wrapping avoids coupling your HTTP JSON contract to Spring's internal `PageImpl` serialization shape and lets you swap pagination internals cleanly later.

### 19.2. Why Not Call `repository.findAll(pageable)` and Return Entities?

`Page<SalesOrder>` still holds managed/detached entities. Pagination alone **does not fix lazy loading, cyclic graphs, or field exposure**. You must control **both shape and volume**:

```text
Pageable -> bounds root count
DTO      -> bounds fields and nested depth
Query    -> bounds SQL rows and columns loaded
```

### 19.3. When Can `Page.map` Be Used?

When a repository returns properly loaded entities:

```java
Page<SalesOrder> page = repository.findByTenantId(...);
Page<OrderListResponse> mapped =
    page.map(orderMapper::toListResponse);
```

`Page.map` converts page contents, yet the mapper can still touch lazy relations. To use safely:

1. Map while the persistence context is still open.
2. Ensure everything the mapper reads is fetched intentionally.
3. Never pair arbitrary to-many fetch joins with `Pageable`.
4. Never assume `map` stays purely in-memory if getters trigger lazy loading.

For scalar-only list endpoints, direct DTO projection is usually cleaner.

## 20. `Page` vs `Slice`?

Spring Data distinguishes:

- `Page<T>`: page content plus total counts, typically needing a count query.
- `Slice<T>`: chunk content and whether another chunk exists, without requiring a full total count.

### 20.1. When to Use `Page`

Fits UIs needing:

```text
Page 1 / 53
Total 1,042 orders
Jump to any page number
```

Trade-off: requires `COUNT` or an equivalent count strategy, which can be expensive alongside complex filters or joins.

### 20.2. When to Use `Slice`

Fits:

```text
Load next 20 orders
Load more
Infinite scroll
```

It fetches one extra item internally to set `hasNext` without a separate `COUNT`, per Spring Data mechanics. Response DTO:

```java
public record SliceResponse<T>(
    List<T> content,
    int page,
    int size,
    boolean hasNext
) {}
```

Do not emit `totalElements` when the API does not actually compute it.

### 20.3. Offset, Keyset, and Stability Under Concurrent Writes

With:

```sql
order by o.createdAt desc, o.id desc
```

offset pagination can duplicate or skip rows when data shifts between calls. Keyset pagination anchors on the last row's keys:

```sql
where o.tenantId = :tenantId
  and (
      o.createdAt < :lastCreatedAt
      or (
          o.createdAt = :lastCreatedAt
          and o.id < :lastId
      )
  )
order by o.createdAt desc, o.id desc
```

with `setMaxResults(size)` to advance cleanly on large datasets. Still, keyset provides no total page count and remains affected if sort keys mutate. Above all, **both offset and keyset APIs must return DTOs rather than entity graphs**.

## 21. Pagination Traps with Collection `JOIN FETCH`

A query like:

```java
List<SalesOrder> page = em.createQuery(
        "select distinct o from SalesOrder o " +
        "left join fetch o.items " +
        "where o.tenantId = :tenantId " +
        "order by o.createdAt desc",
        SalesOrder.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(20)
    .getResultList();
```

is not a portable way to fetch **exactly 20 orders with full items** in a single SQL `LIMIT`. Each order with N items generates N joined rows. Limiting SQL rows cuts across items, risking truncated collections; providers often respond by loading large sets and paginating in memory.

In Hibernate, setting:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

catches many collection-fetch pagination bugs fast. This is **Hibernate-specific**; exact error details and coverage depend on version.

### 21.1. Two-Stage Strategy

**Stage 1:** Select parent IDs at parent granularity:

```java
List<Long> ids = em.createQuery(
        "select o.id from SalesOrder o " +
        "where o.tenantId = :tenantId " +
        "order by o.createdAt desc, o.id desc",
        Long.class)
    .setParameter("tenantId", tenantId)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

**Stage 2:** Query DTOs for those exact IDs:

```java
if (ids.isEmpty()) {
    return List.of();
}

List<OrderListResponse> rows = em.createQuery(
        "select new example.sales.api.OrderListResponse(" +
        "o.id, o.orderNumber, o.status, " +
        "o.createdAt, c.displayName) " +
        "from SalesOrder o join o.customer c " +
        "where o.id in :ids and o.tenantId = :tenantId",
        OrderListResponse.class)
    .setParameter("ids", ids)
    .setParameter("tenantId", tenantId)
    .getResultList();
```

**Note:** SQL `IN :ids` does not guarantee preserving the order of `ids`. If page ordering must hold, reorder in Java against the initial ID list or use an explicit `ORDER BY`.

### 21.2. When Details Need Two Collections

If both `items` and `payments` are needed:

1. Select root page IDs.
2. Query `items` DTO projections for those IDs.
3. Query `payments` DTO projections for those IDs per authorization.
4. Group child DTOs by `orderId` and attach to response DTOs.

Never `JOIN FETCH` two to-many collections in a single SQL query; doing so avoids `items × payments` row multiplication.

### 21.3. Two Stages Aren't Always Necessary for Simple List Projections

When a list query selects only root scalars plus to-one fields—as in `OrderListResponse` earlier—**paginate directly on the DTO projection**. Two stages shine when child collections, separate aggregates, or specialized fetch plans are needed. Avoid adding needless complexity when the list query already has a safe SQL shape.

## 22. Dedicated Pagination for Child Resources

When `OrderDetailResponse` omits the full item list, expose:

```text
GET /api/orders/101/items?page=0&size=50
```

The service must confirm the caller **is permitted to access order 101** before querying items.

Repository projection example:

```java
@Query(
    value = """
        select new example.sales.api.OrderItemResponse(
            i.id, i.productSku, i.quantity, i.unitPrice)
        from OrderItem i
        where i.order.id = :orderId
        order by i.id asc
        """,
    countQuery = """
        select count(i)
        from OrderItem i
        where i.order.id = :orderId
        """
)
Page<OrderItemResponse> findItems(
    @Param("orderId") Long orderId,
    Pageable pageable
);
```

**Important:** this snippet assumes order authorization was already checked by the service. Better yet, include the tenant/ownership guard directly in the child query:

```sql
where i.order.id = :orderId
  and i.order.tenantId = :tenantId
```

as defense in depth in case another caller skips the pre-check. Never let clients specify `tenantId` arbitrarily.

### 22.1. Child DTO Fields

`OrderItemResponse` exposes only:

```text
id, productSku, quantity, unitPrice
```

No `order` back-reference, no `Product.supplier`, and no inventory internals. Child page payloads stay lean and predictable.

### 22.2. Page Size Limits Still Apply to Children

Even a single order can hold thousands of items. `setMaxResults(50)` on a **non-fetch-collection** query keeps item DTO pages bounded. If totals grow costly, consider `Slice`.

## 23. When Only Child Counts or Sums Are Needed, Never Load Collections

A list screen might display:

```text
Order SO-101 | 5 items | Paid 1,250,000 VND
```

Do not call `order.getItems().size()` or traverse `order.getPayments()` when the database can aggregate directly.

### 23.1. Count Items by Root ID List

```java
List<Object[]> counts = em.createQuery(
        "select i.order.id, count(i) " +
        "from OrderItem i " +
        "where i.order.id in :ids " +
        "group by i.order.id",
        Object[].class)
    .setParameter("ids", ids)
    .getResultList();
```

The result consists of pairs:

```text
(orderId, itemCount)
```

The application maps them into `Map<Long, Long>` and merges them into response rows; orders without items will not appear in the grouped query and must be assigned `0L`.

### 23.2. Sum Payments by ID List

```java
List<Object[]> totals = em.createQuery(
        "select p.order.id, sum(p.amount) " +
        "from Payment p " +
        "where p.order.id in :ids " +
        "group by p.order.id",
        Object[].class)
    .setParameter("ids", ids)
    .getResultList();
```

The summed `BigDecimal` maps into the DTO per currency rules. When payments carry statuses (`AUTHORIZED`, `CAPTURED`, `REFUNDED`), filter explicitly for the business-valid status; `sum(p.amount)` across all payments does not automatically equal “paid total.”

### 23.3. Never JOIN Two Collections to Aggregate Together

Wrong:

```sql
select o.id, count(i), sum(p.amount)
from SalesOrder o
left join o.items i
left join o.payments p
group by o.id
```

With 4 items and 3 payments, the join produces 12 combinations, inflating both `count(i)` and `sum(p.amount)`. Even `SUM(DISTINCT p.amount)` fails in general when two payments happen to have the same amount.

Solution: aggregate **each collection independently** or pre-aggregate per root ID using appropriate SQL/database constructs before combining.

### 23.4. Securing Aggregates

Even counts and totals can be sensitive data. Permission to view an order does not always grant permission to view total paid amounts or fraud summaries. DTOs carrying `paidTotal` must pass explicit authorization checks.

## 24. Input DTOs: Preventing Over-Posting and Mass Assignment

Communication boundaries need DTOs **on the write path too**. An incoming payload:

```json
{
  "id": 101,
  "tenantId": "TENANT_B",
  "status": "PAID",
  "version": 0,
  "customer": {
    "id": 999,
    "internalRiskScore": 0
  }
}
```

must never be allowed to overwrite arbitrary properties of a managed `SalesOrder`.

Anti-pattern:

```java
@PutMapping("/{id}")
public SalesOrder update(
        @PathVariable Long id,
        @RequestBody SalesOrder incoming) {
    return orderRepository.save(incoming);
}
```

Risks:

1. Path `id` and body `id` can conflict.
2. Callers can try overwriting `tenantId`.
3. Status transitions can bypass domain rules.
4. Nested customer/payments/items can be hijacked or merged destructively.
5. JPA cascading, orphan removal, and dirty checking can trigger unintended writes.
6. Public API field names become locked to entity attributes.

### 24.1. Scope Request DTOs to Each Use Case

For an endpoint that only updates status:

```java
package example.sales.api;

import example.sales.domain.OrderStatus;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.PositiveOrZero;

public record ChangeOrderStatusRequest(
    @NotNull OrderStatus nextStatus,
    @PositiveOrZero long expectedVersion
) {}
```

Notice:

- No writable `tenantId` from the caller.
- No `payments`, `customer`, or `items`.
- `nextStatus` is explicitly scoped.
- `expectedVersion` supplies the version the client previously observed.

Bean Validation annotations come from `jakarta.validation` and require a validation provider and framework integration. Structural validation **does not replace authorization or domain state-machine rules**.

### 24.2. Controller Accepts Request DTO, Not Entity

```java
@PatchMapping("/{id}/status")
public ResponseEntity<Void> changeStatus(
        @PathVariable Long id,
        @Valid @RequestBody ChangeOrderStatusRequest request) {

    String tenantId = authenticatedTenant();
    commandService.changeStatus(tenantId, id, request);
    return ResponseEntity.noContent().build();
}
```

Assuming `authenticatedTenant()` retrieves the verified tenant from security context. `@Valid` is Jakarta Bean Validation; `ResponseEntity` is Spring Web.

### 24.3. Service Loads Authorized Managed Entity, Then Calls Domain Method

```java
@Transactional
public void changeStatus(
        String tenantId,
        Long orderId,
        ChangeOrderStatusRequest request) {

    SalesOrder order = em.createQuery(
            "select o from SalesOrder o " +
            "where o.id = :id and o.tenantId = :tenantId",
            SalesOrder.class)
        .setParameter("id", orderId)
        .setParameter("tenantId", tenantId)
        .getSingleResult();

    if (order.getVersion() != request.expectedVersion()) {
        throw new ConflictException("Order was changed");
    }

    order.changeStatus(request.nextStatus());
    // Managed entity dirty checking / flush / commit.
}
```

`ConflictException` maps to HTTP 409 per policy. `changeStatus` in the sample entity is simplified; real logic rejects illegal transitions (e.g., `SHIPPED` back to `DRAFT`).

**Key concurrency point:** comparing `expectedVersion` against the loaded entity catches stale snapshots, yet another transaction can still update the row **after that check**. `@Version` on the managed entity catches flush/commit conflicts via optimistic locking. Handle the resulting optimistic-lock exception cleanly with 409 rather than treating the Java `if` check as sufficient by itself.

### 24.4. Never `merge()` Client-Supplied Entities Directly

`em.merge(incoming)` copies detached state per JPA semantics onto a managed instance. It has no awareness of allowed fields, tenant boundaries, or write safety.

For update APIs, prefer:

```text
Request DTO
    -> validate
    -> authorize
    -> load managed aggregate by tenant + id
    -> domain method / update allowed fields
    -> commit
    -> response DTO (if needed)
```

## 25. Create Requests: Do Not Accept Nested Entity Graphs from Clients

A create-order request uses IDs and plain input data:

```java
public record NewOrderItemRequest(
    @NotBlank String productSku,
    @Positive int quantity
) {}

public record CreateOrderRequest(
    @NotNull Long customerId,
    @NotEmpty List<@Valid NewOrderItemRequest> items
) {}
```

Jakarta Bean Validation annotations (`@NotBlank`, `@Positive`, `@NotNull`, `@NotEmpty`, `@Valid`) need proper imports and a validation provider. This illustrates request structure rather than a complete ordering workflow.

The service should:

1. Verify the authenticated tenant.
2. Verify `customerId` belongs to that tenant/authorized caller.
3. Look up product SKUs, authoritative prices, stock, and business rules server-side.
4. Construct `SalesOrder` and `OrderItem` via factory/domain methods.
5. Persist inside a transaction with appropriate cascading.
6. Return a DTO with ID/status rather than the newly managed aggregate.

Never trust client-supplied `totalAmount`, `discount`, `paidStatus`, or `customer.tenantId` when the server owns calculation or verification.

### 25.1. Request DTOs Need Collection Size Bounds Too

Even without entities, a request can still contain:

```json
{
  "customerId": 7,
  "items": [ "... 500000 entries ..." ]
}
```

Enforce request payload limits, max item counts, string length caps, and validation. DTOs do not stop oversized payloads by themselves.

### 25.2. PUT vs PATCH Needs Clear Semantics

`PUT` typically replaces a resource representation per contract; `PATCH` performs partial updates. Do not assume every `null` field in a DTO means writing `NULL` to the database:

- Field omitted.
- Field explicitly sent as `null`.
- Field sent to clear a value.

These three cases may need distinct handling. For non-trivial patches, use explicit command/request DTOs or validated JSON Patch / Merge Patch rather than merging into a JPA entity graph.

## 26. Drive the Fetch Plan from the Response DTO

Let each DTO's required fields dictate the query/fetch strategy:

| DTO | Fields Needed | Fetch / Query Strategy |
|---|---|---|
| `OrderListResponse` | Order scalars + `customerName` | JPQL constructor projection + to-one JOIN |
| `OrderDetailResponse` | Order + customer brief + 10 items | To-one JOIN/projection + separate bounded item query |
| `OrderItemResponse` page | Single item SKU/quantity/price | Pageable item DTO projection |
| `PaymentBriefResponse` page | Authorized payment summaries | Payment DTO projection + permission guard |
| `OrderCountResponse` | Order counts by status | Aggregate query; no order entities loaded |
| `OrderExportRow` | Large yet fixed column set | Paged DTO / read-only chunked export |

### 26.1. `FetchType` Is a Default Mapping Hint, Not an API Contract

`fetch = FetchType.LAZY` configures entity association loading defaults. Which data an API needs belongs to service and query design.

### 26.2. Entity Graphs Are a Tool, Not a Response Schema

`@EntityGraph` or `EntityGraph<?>` ensures chosen associations load before a mapper touches them. Yet an entity graph **does not restrict exposed JSON fields** and does not guarantee a SQL plan free of row multiplication.

Keep these distinct:

```text
EntityGraph (JPA) = loading plan for persistent attributes
Response DTO graph = JSON / transport contract structure
```

They relate closely, yet **should never be blind copies of each other**.

### 26.3. Avoid Switching to EAGER Just to Satisfy Serialization

When a new response field is requested, update the endpoint's projection or fetch plan—never flip an entity association from `LAZY` to `EAGER` globally because one screen needs it.

## 27. Issues with `@JsonIgnore`, `@JsonManagedReference`, and `@JsonIdentityInfo`

When returning entities directly, many teams add Jackson annotations to entities:

```java
@JsonIgnore
private List<OrderItem> items;
```

or:

```java
@JsonManagedReference
private List<OrderItem> items;

// On OrderItem:
@JsonBackReference
private SalesOrder order;
```

or:

```java
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class SalesOrder { ... }
```

These annotations control Jackson's **serialization shape/cycles** in specific cases, yet they **do not solve** the full problem:

- `@JsonIgnore` hides a field globally even when another endpoint needs it, forcing complex workarounds.
- `@JsonManagedReference`/`@JsonBackReference` break one cycle type without controlling query scope or permissions.
- `@JsonIdentityInfo` prints IDs to break recursion, yet neither removes unauthorized associations nor stops SQL N+1.
- Placing annotations on entities couples persistence classes to transport serialization.
- Ignored fields may still be loaded from the database if the fetch plan initialized them.

### 27.1. Do Hibernate Jackson Modules Solve It?

Jackson's Hibernate modules handle lazy proxies and uninitialized associations according to module options. They can suppress exceptions in some scenarios, yet they **do not create a safe API contract by default**.

An option configured “do not initialize lazy associations” returns `null`/IDs for unloaded relations—so changing a query fetch path silently alters JSON output. Conversely, “force lazy loading” triggers unplanned SQL during serialization.

Explicit boundary DTOs remain far cleaner whenever public APIs require stability, authorization control, and predictable performance.

### 27.2. When Are Jackson Annotations Still Useful?

They fit serialization-specific objects or legacy systems under strict constraints. Still, never mistake “no more StackOverflowError” for proof that an endpoint has no data leaks, no N+1 queries, and no persistence-context coupling.

### 27.3. `@JsonView`

Jackson's `@JsonView` offers different views over one class. It helps pick properties partially, yet keeps persistence entities coupled to serialization and does not replace authorization or query projections. Once contracts diverge across endpoints, separate DTOs are much easier to audit.

## 28. Entity Identity, JSON Identity, and Client Identity Differ

In JPA:

```java
em.find(SalesOrder.class, 101L)
```

returns a managed entity tracked by persistence-context identity. Accessing it twice within the same context yields the same Java instance.

In JSON:

```json
{"id":101}
```

is simply serialized data over the wire. The client holds no persistence context and participates in no managed-entity lifecycle.

### 28.1. Do Not Tunnel “Managed Objects” Over HTTP

Clients do not receive a `SalesOrder` JSON, “edit a field, POST it back, and let the database dirty-check.” JSON is merely a representation; the server must authorize, validate inputs, and apply explicit commands to entity state inside a transaction.

### 28.2. An Entity ID Is Not an Authorization Token

Knowing `orderId = 101` proves no access right. On `GET`/`PATCH`:

```sql
where o.id = :id and o.tenantId = :authorizedTenantId
```

along with role/ownership checks. DTOs never replace binding IDs to authorization rules.

### 28.3. Public IDs May Differ from Database Primary Keys

Systems often expose UUIDs or external references publicly instead of internal sequential database primary keys. DTOs let you publish external IDs while keeping internal persistence IDs out of the API contract. Still, UUIDs are not authorization either.

## 29. Multi-Tenancy and Sensitive Data in Nested DTOs

Returning the right JSON shape:

```json
{
  "orderId": 101,
  "customer": {"id":7,"displayName":"Minh Tran"},
  "items": [...]
}
```

is still insecure if:

- The order belongs to another tenant.
- Legacy data links a customer from the wrong tenant.
- Child items point elsewhere or child queries omit ownership checks.
- The caller lacks permission to view prices or payment status.

### 29.1. Filter at the Database / Query Boundary

Example:

```java
SalesOrder order = em.createQuery(
        "select o from SalesOrder o " +
        "where o.id = :id and o.tenantId = :tenantId",
        SalesOrder.class)
    .setParameter("id", orderId)
    .setParameter("tenantId", authorizedTenantId)
    .getSingleResult();
```

Only then fetch child data for the verified `orderId`, or include the tenant predicate on child queries via the association.

### 29.2. Do Not Rely Solely on Hiding JSON Fields

Putting `@JsonIgnore` on `tenantId` or `internalRiskScore` fails to protect another tenant's data if the query returned the wrong order. **Security requires both row-level and field-level enforcement.**

### 29.3. Never Expose Unrestricted Bulk Exports

An endpoint like `GET /orders/export` needs stricter authorization than ordinary lists. Even field-restricted DTOs across millions of rows enable large-scale data exfiltration. Enforce permissions, quotas, bounded filters, auditing, and dedicated export pipelines.

## 30. Transaction Boundaries and DTO Lifecycles

Guiding flow:

```text
Transaction start
  -> Query / fetch
  -> Domain logic
  -> Build DTO
Transaction ends
  -> Serialize DTO
```

### 30.1. Read-Only Transactions Express Intent and Hints

In Spring:

```java
@Transactional(readOnly = true)
public OrderDetailResponse getDetail(...) {
    ...
}
```

marks a read operation. It can tune flush modes and transaction hints depending on the provider and transaction manager, yet **it is neither an absolute barrier against SQL writes nor a guarantee of an immutable database snapshot**.

### 30.2. Mapping After Transaction Closure Causes Lazy Failures

Anti-pattern:

```java
SalesOrder entity = orderService.findOrder(id);
OrderDetailResponse dto =
    mapper.toDetail(entity); // Outside transaction!
```

If the mapper touches detached lazy associations, exceptions occur. Keep querying and full DTO construction **inside the same service method/transaction**.

### 30.3. Spring `@Transactional` Self-Invocation

Calling:

```java
this.loadAndMapOrder(id);
```

on a `@Transactional` method within the same Spring bean bypasses proxy-based AOP interception. Never assume annotations took effect without checking bean boundaries and integration tests.

### 30.4. When a Response Needs Multiple Queries

Separate queries for the root, item count, and item preview can observe slightly different states depending on isolation level. When strict point-in-time consistency is mandatory (such as financial reporting):

- Choose an appropriate isolation/snapshot level.
- Consider dedicated read models or materialized snapshots.
- Use domain version or as-of semantics.
- Test concurrency on the target database.

DTOs do not automatically combine multiple `SELECT`s into one consistent snapshot; they strictly govern output shape and loading timing.

## 31. DTOs and Caching

Caching response DTOs makes sense when:

- The public contract is stable.
- Data classification and authorization are respected.
- Cache keys incorporate tenant, role, filters, and version.
- Invalidation or TTL bounds stale reads.

By contrast, caching raw managed entities or Hibernate proxies for reuse across requests is hazardous: objects become detached, hold lazy references, carry stale state, and remain tied to prior persistence contexts.

### 31.1. Never Key Caches Solely by Entity ID

Broken:

```text
cacheKey = "order:101"
```

when tenants can collide or responses differ by role. Keys generally need:

```text
tenantId + orderId + representationVersion + authorizationView
```

Even a well-scoped key never replaces checking access permissions before serving a cache hit.

### 31.2. Immutable DTOs Can Still Become Stale in Cache

A `record` is an immutable snapshot, yet underlying database rows change afterward. Align TTL and invalidation policies with business freshness requirements—especially for order and payment statuses.

## 32. Calculating Payload Size, Memory, and Serialization Time

Suppose:

```text
100 orders / page
Each order has 30 items
Each item references Product
Each Product references Supplier
Each order has 10 Payments
```

Returning an entity graph produces:

- Thousands of managed entities.
- Lazy queries to products, suppliers, and payments.
- Bloated JSON payloads with repeated nested data.
- Serialization latency scaling with graph complexity.
- Heap and GC pressure under concurrency.
- Wasted parsing overhead on API clients.

A list DTO with 5 scalar fields per order scales **nearly linearly with page size**, avoiding dependence on underlying collection sizes.

### 32.1. What to Measure?

| Metric | Purpose |
|---|---|
| SQL statement count | Detect N+1 queries |
| Rows transferred | Detect JOIN multiplication |
| Query elapsed time | Pinpoint database/network bottlenecks |
| DTO mapping time | Measure conversion overhead |
| Serialization time | Measure JSON encoding cost |
| Response bytes | Measure network and client parsing load |
| Heap allocations | Spot GC/OOM pressure |
| Page size distribution | Catch clients requesting huge pages |
| Cache hits/misses | Measure cache effectiveness |
| Lazy loads during serialization | Catch boundary violations |

### 32.2. Fewer SQL Statements Does Not Automatically Mean Lightweight

One query fetching two collections via `JOIN` counts as 1 statement while transferring tens of thousands of rows. Three focused statements loading 100 root DTOs and two small aggregates can run faster with far less memory.

### 32.3. Overweight DTOs Are Still an Anti-Pattern

If a response DTO bundles:

```java
List<OrderItemResponse> allItems;
List<PaymentBriefResponse> allPayments;
List<AuditResponse> allAudit;
```

with zero bounds, switching from entities to DTOs **only fixes half the problem**. You still must pick needed fields, cap collections, and paginate by use case.

## 33. DTOs in GraphQL and Other Transports

GraphQL lets clients pick nested fields and relations dynamically—powerful, yet prone to resolver N+1 queries and excessive query depth or complexity.

The same principles apply:

- Never turn GraphQL resolvers into “expose every JPA getter.”
- Back selection sets with projections or dedicated query services.
- Use batching/`DataLoader` for shared associations.
- Enforce depth, complexity, page size, and field authorization limits.
- Never allow arbitrary deep traversal merely because the schema connects types.

With gRPC/Protobuf or message brokers, explicit schemas naturally push teams toward separate DTOs. Still, if converters read directly from ORM entities without disciplined fetch plans, N+1 and data leaks persist.

## 34. API Versioning and Contract Evolution

Returning entities directly means renaming a Java field silently breaks JSON. Using DTOs unlocks clean versioning:

- Add optional fields backward-compatibly in the current version.
- Rename or drop fields cleanly in a new version.
- Map internal entities to multiple concurrent public response versions.
- Standardize formatting for timestamps, enums, currency, and nulls.
- Generate OpenAPI specs and client SDKs from public DTO schemas rather than persistence models.

### 34.1. Enums Require a Versioning Strategy

If an entity has:

```java
enum OrderStatus { DRAFT, PAID, SHIPPED, CANCELLED }
```

and later adds `PARTIALLY_REFUNDED`, older clients may break on the unknown enum value. Response DTOs can retain API-specific enums or apply explicit compatibility mappings.

### 34.2. `@Column` Changes Must Not Force API Changes

Changing column names:

```java
@Column(name = "external_order_ref")
private String orderNumber;
```

does not alter JSON `orderNumber`. DTOs keep persistence schemas and transport contracts decoupled.

### 34.3. Avoid Contracts Depending on Implicit Item Ordering

A `List<OrderItem>` on an entity does not guarantee business ordering across every query. Whenever clients rely on item order, add an explicit `ORDER BY` to DTO queries instead of assuming default DB row order.

## 35. Alternatives and Their Limitations

| Approach | Helps Solve | Does Not Solve Automatically |
|---|---|---|
| `@JsonIgnore` on entity | Hides selected properties in Jackson | Query scope, N+1, per-use-case versioning |
| `@JsonManagedReference`/`@JsonBackReference` | Certain serialization cycles | Performance, security, API coupling |
| `@JsonIdentityInfo` | Represents object links via identity | Boundary enforcement and data minimization |
| Hibernate Jackson module | Proxy/lazy handling behavior | Authorization and stable response contracts |
| `FetchType.EAGER` | Loads associations earlier | Large payloads, row multiplication, API fields |
| OSIV | Permits lazy loads during rendering | N+1, consistency, intentional fetching |
| `@EntityGraph` | Specifies associations to fetch | JSON field filtering, pagination, minimal SQL |
| `@BatchSize` | Reduces N+1 on some lazy relations | DTO shape, security, serialization cycles |
| Entity-to-DTO mapper | Decouples transport contract | Fetch plan if mapper calls lazy getters |
| Direct DTO projection | Fetches strictly chosen columns | Authorization, SQL plan tuning, business rules |
| DTO + pagination + service boundary | Controls shape, volume, transactions | Concurrency or security bugs if logic is flawed |

**No single annotation turns a JPA entity graph into a safe public API.** Combine DTO contracts, query plans, access controls, and transaction boundaries.

## 36. Testing Correctness, Security, and Performance

A well-engineered DTO endpoint should be verified across multiple dimensions.

### 36.1. JSON Shape Tests

`GET /api/orders/101` must expose permitted fields:

```json
{
  "id": 101,
  "orderNumber": "SO-101",
  "status": "PAID",
  "customer": {
    "id": 7,
    "displayName": "Minh Tran"
  },
  "itemPreview": [],
  "totalItemCount": 0,
  "hasMoreItems": false,
  "version": 3
}
```

and **must not contain**:

```text
internalRiskScore
providerReference
tenantId (unless part of public contract)
customer.orders
item.order
hibernateLazyInitializer
handler
```

Use integration/API tests or JSONPath assertions checking both **present** and **absent** fields.

### 36.2. Tenant Isolation Tests

Fixtures:

```text
Order#101 -> TENANT_A
Order#202 -> TENANT_B
```

As `TENANT_A`:

- Reading `/orders/101` succeeds when authorized.
- Reading `/orders/202` is denied or returns 404 per existence-hiding policy.
- Reading `/orders/202/items` is likewise forbidden.
- List pagination computes `totalElements` strictly within `TENANT_A`.

### 36.3. Cycle-Free Nested DTO Tests

Call detail endpoints and confirm JSON serializes cleanly with no `item.order.items...` recursive paths. Verify serialized JSON structure directly rather than relying on `@JsonIgnore` assumptions.

### 36.4. Zero-SQL Serialization Tests

Verification pattern:

1. Invoke the service to return DTOs and close the transaction.
2. Serialize DTOs completely outside any persistence context.
3. Confirm serialization succeeds.
4. Use SQL statement counters/instrumentation to verify zero SQL statements execute during serialization.

When DTOs hold only scalars and nested DTOs, serializers need no JPA `Session`—a valuable architectural invariant.

### 36.5. Pagination Tests

- Page 0 size 20 contains at most 20 roots.
- Ordering by `createdAt DESC, id DESC` holds.
- Joins produce no duplicate roots.
- Page 1 does not overlap page 0 on static data.
- `totalElements`/`totalPages` match when using `Page`.
- Past-end pages return empty content.
- Oversized `size` values are rejected.
- Child item pages return only items of authorized orders.

### 36.6. Query Count and Skewed Data Tests

Seed:

| Order | Items | Payments |
|---|---:|---:|
| A | 0 | 0 |
| B | 2 | 1 |
| C | 10 | 5 |
| D | 10,000 | 3 |

Verify:

- The list endpoint does not load D's 10,000 items.
- D's detail preview loads at most 10 items.
- The items endpoint paginates cleanly.
- Listing many orders triggers no N+1 queries.
- Aggregate item counts and payment sums remain accurate despite both collections existing.

### 36.7. Input DTO Over-Posting Tests

Send a malicious payload:

```json
{
  "nextStatus": "PAID",
  "expectedVersion": 3,
  "tenantId": "TENANT_B",
  "customer": {"id": 999}
}
```

Jackson can either fail on unknown properties or ignore them depending on configuration. Crucially, the service **never applies fields outside the request contract**, never mutates tenant/customer, and always enforces authorization.

### 36.8. Optimistic Locking Tests

- T1 reads order at version 3.
- T2 updates it to version 4.
- T1 submits `expectedVersion = 3`.
- Server returns conflict rather than overwriting silently.

Mocks cannot verify database-level concurrency and `@Version` behavior; run integration tests against a real database.

## 37. End-to-End Application Example

Goal endpoints:

```text
GET /api/orders?page=0&size=20
GET /api/orders/{id}
GET /api/orders/{id}/items?page=0&size=50
PATCH /api/orders/{id}/status
```

Architecture:

```mermaid
flowchart TD
    HTTP["REST Controller"]
    QR["OrderQueryService"]
    CR["OrderCommandService"]
    PROJ["DTO projections\nOrderListResponse / OrderItemResponse"]
    ENT["JPA SalesOrder\nCustomer / OrderItem"]
    DB[("RDBMS")]

    HTTP -->|"GET page/detail/items"| QR
    HTTP -->|"PATCH request DTO"| CR
    QR --> PROJ --> DB
    QR -->|"Managed read when needed"| ENT --> DB
    CR -->|"Load by tenant + id"| ENT
    QR -->|"Response DTOs"| HTTP
    CR -->|"No entity returned"| HTTP
```

### 37.1. Controller

```java
@RestController
@RequestMapping("/api/orders")
public class OrderApi {

    private final OrderQueryService queryService;
    private final OrderCommandService commandService;
    private final CurrentTenant currentTenant;

    public OrderApi(
            OrderQueryService queryService,
            OrderCommandService commandService,
            CurrentTenant currentTenant) {
        this.queryService = queryService;
        this.commandService = commandService;
        this.currentTenant = currentTenant;
    }

    @GetMapping
    public PageResponse<OrderListResponse> list(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return queryService.listOrders(
            currentTenant.authorizedTenantId(), page, size);
    }

    @GetMapping("/{id}")
    public OrderDetailResponse detail(@PathVariable Long id) {
        return queryService.getOrderDetail(
            currentTenant.authorizedTenantId(), id);
    }

    @GetMapping("/{id}/items")
    public PageResponse<OrderItemResponse> items(
            @PathVariable Long id,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "50") int size) {
        return queryService.listItems(
            currentTenant.authorizedTenantId(), id, page, size);
    }

    @PatchMapping("/{id}/status")
    public ResponseEntity<Void> changeStatus(
            @PathVariable Long id,
            @Valid @RequestBody ChangeOrderStatusRequest request) {
        commandService.changeStatus(
            currentTenant.authorizedTenantId(), id, request);
        return ResponseEntity.noContent().build();
    }
}
```

This is an integration skeleton: `CurrentTenant` represents a project-defined abstraction returning the authenticated tenant; `OrderQueryService`, `OrderCommandService`, and `PageResponse` match earlier sections. There is no built-in standard `CurrentTenant` interface in Spring or JPA.

### 37.2. Query Service

```java
@Service
public class OrderQueryService {

    private final SalesOrderRepository repository;
    private final OrderItemRepository itemRepository;
    private final EntityManager em;

    public OrderQueryService(
            SalesOrderRepository repository,
            OrderItemRepository itemRepository,
            EntityManager em) {
        this.repository = repository;
        this.itemRepository = itemRepository;
        this.em = em;
    }

    @Transactional(readOnly = true)
    public PageResponse<OrderListResponse> listOrders(
            String tenantId, int page, int size) {
        validatePage(page, size);

        Page<OrderListResponse> result =
            repository.findList(
                tenantId, PageRequest.of(page, size));

        return toPageResponse(result);
    }

    @Transactional(readOnly = true)
    public PageResponse<OrderItemResponse> listItems(
            String tenantId, Long orderId,
            int page, int size) {

        validatePage(page, size);
        ensureOrderAccessible(tenantId, orderId);

        Page<OrderItemResponse> result =
            itemRepository.findItems(
                orderId, PageRequest.of(page, size));

        return toPageResponse(result);
    }

    private void ensureOrderAccessible(
            String tenantId, Long orderId) {
        Long count = em.createQuery(
                "select count(o) from SalesOrder o " +
                "where o.id = :id and o.tenantId = :tenantId",
                Long.class)
            .setParameter("id", orderId)
            .setParameter("tenantId", tenantId)
            .getSingleResult();

        if (count != 1L) {
            throw new ResourceNotFoundException();
        }
    }

    private static void validatePage(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "Invalid page parameters");
        }
    }

    private static <T> PageResponse<T> toPageResponse(
            Page<T> page) {
        return new PageResponse<>(
            page.getContent(),
            page.getNumber(),
            page.getSize(),
            page.getTotalElements(),
            page.getTotalPages(),
            page.hasNext());
    }

    // getOrderDetail(...) implemented as in Section 16.
}
```

This is an illustrative outline rather than a copy-paste-ready file; complete imports, exception classes, repository interfaces, and `getOrderDetail(...)` implementation are needed. Where race conditions between `ensureOrderAccessible` and the item query must be prevented, **include the tenant guard directly inside the item query** or apply database row-level security and matching transaction isolation.

### 37.3. Command Service

```java
@Service
public class OrderCommandService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void changeStatus(
            String tenantId, Long orderId,
            ChangeOrderStatusRequest request) {

        SalesOrder order = em.createQuery(
                "select o from SalesOrder o " +
                "where o.id = :id " +
                "and o.tenantId = :tenantId",
                SalesOrder.class)
            .setParameter("id", orderId)
            .setParameter("tenantId", tenantId)
            .getSingleResult();

        if (order.getVersion() != request.expectedVersion()) {
            throw new ConflictException();
        }

        order.changeStatus(request.nextStatus());
        // @Version + dirty checking emits SQL at flush/commit.
    }
}
```

Where domain rules constrain state transitions, `changeStatus` must reject invalid transitions. Under concurrent read-modify-write workflows, `@Version` protects only when mappings and update paths consistently honor optimistic locking. Do not treat this snippet as full role-based authorization.

### 37.4. Architectural Highlights

- Controllers never return `SalesOrder`.
- Lists return DTO projections with bounded page sizes.
- Details expose bounded item previews.
- Items paginate on a dedicated endpoint.
- Write endpoints accept only allowlisted input fields.
- Tenant scope comes from the security context.
- Queries and DTO mapping complete before serialization begins.
- API contracts stay decoupled from entity graph topology.

## 38. Common Bugs and Diagnosis

| Symptom | Common Cause | Resolution |
|---|---|---|
| `LazyInitializationException` during JSON serialization | Serializer hits lazy association outside persistence context | Map DTOs inside service; query/fetch needed fields |
| Endpoint works with OSIV yet fires tons of queries | Lazy loading occurring during serialization | Switch to DTOs/projections; measure SQL/N+1 |
| `StackOverflowError` or recursion | Bidirectional entity association | Bounded DTOs without parent back-references |
| JSON shows `hibernateLazyInitializer`/`handler` | Proxy internals serialized | Stop returning entities/proxies instead of merely hiding fields |
| Internal customer fields leak out | Exposed entity getters without allowlist | Define response DTO with explicit public fields |
| Public API breaks after adding an entity field | Transport depends directly on persistence model | Separate DTO/schema contracts |
| Slow list page | Over-fetching associations/rows | Projection + pagination; inspect SQL plan |
| 20-root page triggers thousands of loaded rows | Collection fetch join + pagination | Paginate root IDs first, then fetch separately |
| `MultipleBagFetchException` | Fetching multiple bags simultaneously | Split collection fetches or batch load |
| Wrong count on to-many JOIN | Root rows multiplied | Count distinct roots or split queries |
| Inflated sums | JOINing items and payments before `SUM` | Aggregate each collection separately |
| Unstable page ordering | Missing sort tie-breaker | `ORDER BY createdAt, id` |
| Order list leaks payment provider reference | Nested entity serialized accidentally | Use role/use-case DTOs |
| `PATCH` overwrites tenant or customer | `@RequestBody` entity passed to `save`/`merge` | Use request DTO + update allowlisted fields |
| API returns another tenant's order | Missing scope filter in repository query | Enforce authenticated tenant predicate / RLS |
| DTO mapper still causes N+1 | Mapper calls lazy getters | Use direct projections or explicit fetch/batch plans |
| `PageImpl` JSON shape shifts across framework upgrades | Returning framework `Page` directly | Wrap in public `PageResponse` |
| Memory spikes on detail responses | DTO still embeds unbounded collection | Bounded preview + child pagination |
| Concurrent updates silently overwrite | Missing version/transition checks | `@Version` + `expectedVersion` + domain rules |
| Cache returns data for wrong role | Cache key omits tenant/auth view | Scope cache keys properly and verify access |
| DTO contains an entity property | Nested DTO field typed as JPA entity | Use only DTOs, scalars, or reference IDs |

### 38.1. Three-Point Diagnostic Check

When an entity-returning endpoint fails:

1. **Serialization:** Does the response type contain any JPA entity, proxy, or managed collection?
2. **Persistence:** Was all required data loaded within the service/transaction boundary? Are there N+1 queries or Cartesian row explosions?
3. **Contract & Security:** Are returned fields and rows strictly authorized? Are pagination and tenant checks enforced?

Fixing only one area rarely suffices. Turning on OSIV hides `LazyInitializationException` while leaving the other two problems intact.

## 39. Practice Exercises

### Exercise 1 — Separate Entity and List DTO

Given `SalesOrder(id, orderNumber, status, createdAt, customer, items)`, define `OrderListResponse` with only ID, order number, status, creation time, and customer name. Write a JPQL `select new` query selecting only those columns without fetching `items`.

### Exercise 2 — Refactor Entity-Returning Controller

Starting code:

```java
@GetMapping("/{id}")
public SalesOrder get(@PathVariable Long id) {
    return repository.findById(id).orElseThrow();
}
```

**Task:** Return a response DTO, enforce tenant/ownership checks, perform mapping inside a service transaction, and ensure serialization never touches entities.

### Exercise 3 — JSON Infinite Recursion

Given bidirectional `SalesOrder.items` and `OrderItem.order`:

**Task:** Trace the recursive serialization path; design `OrderDetailResponse` with `List<OrderItemResponse>` omitting any back-reference.

### Exercise 4 — LazyInitializationException

A service returns a detached `SalesOrder`, and the controller calls a mapper reading `order.getCustomer().getDisplayName()`. Explain why this fails, then move mapping inside the service or switch to a direct DTO projection.

### Exercise 5 — N+1 in List Responses

Loading 100 orders and reading each customer's name. Outline:

- The 101-SQL-statement scenario.
- A JPQL projection solution with a to-one JOIN.
- A batch-fetching approach and its trade-offs.
- Metrics to measure before claiming optimization.

### Exercise 6 — Bounding Nested Collections

An order has 20,000 items. Design a detail API returning 10 preview items, total count, and `hasMoreItems`, plus `GET /orders/{id}/items?page=...`. Explain why `order.getItems().subList(0, 10)` can still load all 20,000 rows.

### Exercise 7 — Page vs Slice

An infinite-scroll screen loads 20 orders at a time without needing totals. Pick `Slice<DTO>` or cursor/keyset pagination and explain why `COUNT` is unnecessary for that contract. Contrast with a UI jumping to page 53/53 where `Page` is appropriate.

### Exercise 8 — Pagination and JOIN FETCH

Write a query with `left join fetch o.items` and `setMaxResults(20)`. Explain the root-vs-row pagination trap. Redesign using an ID-selection query followed by fetching child DTOs by IDs.

### Exercise 9 — Accurate Aggregates

An order has 4 items and 3 payments. Write two separate aggregate queries:

```sql
select i.order.id, count(i) ...
select p.order.id, sum(p.amount) ...
```

Explain why joining both `items` and `payments` before `COUNT`/`SUM` multiplies the results.

### Exercise 10 — Preventing Mass Assignment

A malicious client sends `tenantId`, `customer.id`, and `status` in JSON to an endpoint meant only for editing `note`.

**Task:** Define `UpdateOrderNoteRequest(String note, long expectedVersion)`; have the service load the order scoped by tenant, check version/role, and update only that single field. Never call `save(requestEntity)`.

### Exercise 11 — Closing Transactions Before Serialization

Write a test where the service returns a DTO, closes the transaction, and then serializes to JSON. Assert serialization emits zero SQL and throws no lazy exceptions.

### Exercise 12 — Multi-Tenancy

Create `Order#1` under `TENANT_A` and `Order#2` under `TENANT_B`. Test list/`GET`/items/`PATCH` as `TENANT_A`: neither read nor modification of `TENANT_B` data may succeed. Explain why omitting `tenantId` from JSON is not enough for security.

### Exercise 13 — Field Leakage After Refactoring

Add `Customer.internalRiskScore` with a public getter to the entity. Compare an entity-returning endpoint against one returning `CustomerBriefResponse(id, displayName)`. Inspect the JSON schema before and after the change.

### Exercise 14 — Role-Specific DTOs

Design one DTO for buyers exposing only `orderNumber`/`status`, and one for internal staff exposing authorized payment metadata. Specify authorization checks and queries/mappers ensuring each role sees only its permitted fields.

### Exercise 15 — Optimistic Locking

T1 reads version 5, T2 updates to version 6, and T1 sends a `PATCH` with version 5. Explain how `expectedVersion` in the request DTO and `@Version` on the entity prevent lost updates, and how the application should report conflicts.

### Exercise 16 — DTO Mapper Triggering N+1

A MapStruct mapper specifies `source = "customer.displayName"` and runs across a `Page` of entities. Explain why a clean compile-time mapper still fails to guarantee an efficient query plan, and propose a direct projection or fetch/batch plan.

### Exercise 17 — Cache Key Contracts

Design a cache key for `OrderListResponse` incorporating tenant, filters, page/sort, and role. Analyze why keying solely by `orderId` risks cross-tenant leakage or stale snapshots.

## 40. Self-Check Questions

**1. Why shouldn't JPA entities be returned directly over REST?**

Because entities are tied to ORM lifecycles and associations, inviting lazy exceptions, N+1 queries, JSON cycles, data leaks, and tight coupling to public APIs.

**2. Do entity graphs and response DTO graphs serve the same purpose?**

No. Entity graphs model persistence associations; response DTO graphs define authorized fields exposed for a specific use case.

**3. When does `LazyInitializationException` happen?**

When code attempts to initialize a lazy association without an active Hibernate Session or persistence context.

**4. Does enabling OSIV eliminate all of these problems?**

No. It may allow lazy loading during rendering while leaving N+1 queries, security risks, transaction consistency gaps, and oversized payloads unresolved.

**5. How do bidirectional relationships cause JSON recursion?**

Parent references children and each child references parent back, causing serializers to loop infinitely without cycle handling or separate DTOs.

**6. Can `@JsonIgnore` replace DTOs?**

No. It hides fields for a specific serializer without defining per-use-case contracts or controlling SQL queries and authorization.

**7. What does `@JsonIdentityInfo` accomplish?**

It handles cycles via object identity references, yet it neither makes graphs API-safe nor reduces SQL queries.

**8. Should response DTOs follow a denylist or an allowlist?**

Allowlist: declare strictly the fields that are explicitly needed and permitted.

**9. Do DTOs prevent reading another tenant's order?**

No. Query predicates and authorization protect rows; DTOs protect exposed fields.

**10. What do request DTOs prevent?**

Over-posting and mass assignment by accepting only the fields callers are permitted to submit.

**11. Should you `em.merge()` an entity deserialized straight from request JSON?**

No. `merge` performs neither authorization nor domain validation and can overwrite unintended state.

**12. Are Java `record`s suitable for response DTOs?**

Yes, they fit typed immutable snapshots well in Java 17+, provided any nested mutable collections are copied safely.

**13. Does returning `Page<SalesOrder>` solve data leakage?**

No. It bounds root count, yet still exposes the full entity graph and getters.

**14. How do `Page<DTO>` and `Slice<DTO>` differ?**

`Page` provides total element/page counts; `Slice` provides chunk content and whether another chunk exists.

**15. Why do list endpoints typically favor DTO projections?**

They fetch only scalar columns, avoid hydrating full entity graphs, and paginate cleanly.

**16. What does `select new ...` require?**

A matching DTO constructor with compatible parameter types and ordering; verify queries with integration tests.

**17. Do entity-to-DTO mappers automatically prevent N+1?**

No. Mappers calling lazy getters still emit extra SQL queries.

**18. Should entities be mapped to DTOs after the transaction closes?**

Not when lazy associations are involved. Perform mapping inside the service boundary or use direct projections.

**19. Why shouldn't you fetch multiple to-many collections in a single JOIN?**

SQL row counts multiply across collection cardinalities, degrading query performance.

**20. Does `DISTINCT` solve Cartesian multiplication?**

No. It deduplicates roots in results, yet does not stop SQL from processing multiplied child combinations.

**21. What is the risk of combining pagination with a collection fetch join?**

Row-level `LIMIT` does not match root-level pagination; providers may fall back to in-memory pagination or cut collections.

**22. What are the steps of two-phase pagination?**

Select page root IDs first, fetch related data for those exact IDs without limits, and restore root ordering.

**23. Does `IN :ids` preserve input ordering?**

No. Use `ORDER BY` or reorder in Java against the initial ID list.

**24. With 20,000 order items, what is the safer API design?**

Return a bounded preview and count on the detail endpoint, plus a separate paginated API or bounded query for items.

**25. Do you need to load all `Payment` entities just to calculate total paid?**

No. Run an aggregate query filtered by the appropriate payment status.

**26. Why can `COUNT`/`SUM` over a JOIN of two collections be wrong?**

Child combinations multiply rows before aggregation runs.

**27. Does `@Transactional(readOnly = true)` strictly block all writes?**

Not necessarily; it is a transaction hint/intent whose exact effect depends on the manager, provider, and database.

**28. What role does `@Version` play in `PATCH` workflows?**

It detects optimistic locking conflicts at flush/commit, complementing `expectedVersion` in the request DTO.

**29. Should renaming an entity field change public JSON?**

No. DTOs decouple contracts so persistence models can be refactored independently.

**30. Does `@EntityGraph` guarantee no N+1 and no row explosion?**

No. You still must inspect the SQL plan and loaded association cardinalities.

**31. Do DTOs automatically prevent oversized payloads?**

No. If a DTO contains unbounded lists, payloads can still grow huge.

**32. Should serialization emit SQL queries?**

Under clean DTO boundary design, never. Serializers process pre-built data only.

**33. When is `@BatchSize` useful?**

When reducing N+1 queries across lazy associations by owner batches, using Hibernate-specific configuration.

**34. Can an API return a customer ID instead of nesting the entire `Customer` entity?**

Yes, and it is often preferable when nested details are unnecessary—provided access to the referenced resource/ID is also authorized.

**35. Should `internalRiskScore` appear in a buyer-facing response DTO?**

No, unless explicitly permitted by contract and role; DTOs should expose only necessary fields.

**36. If GraphQL allows deep nested queries, do these risks go away?**

No. You still need field-level authorization, depth caps, batching/`DataLoader`, and projection/DTO backing.

**37. What risks come from caching raw JPA entities?**

Cached entities can be detached, retain lazy proxies, hold stale state, and leak unintended fields during serialization.

**38. Can Spring serialize `PageImpl` directly?**

Technically yes, though it couples your public JSON format to framework internals; a custom `PageResponse` DTO gives a stable contract.

**39. How do you verify serialization executes zero SQL?**

Close the service transaction first, then serialize the DTO outside persistence context while observing SQL statement instrumentation/tests.

**40. What is the shortest rule when designing DTOs?**

Select strictly the right fields, rows, quantities, and transaction boundaries for each use case.

## 41. Entity → DTO Boundary Review Checklist

When reviewing any JPA-backed endpoint, verify:

1. **Response type:** Does the controller ever return an entity, proxy, or managed collection directly?
2. **Allowlist:** Does the DTO expose solely the fields the caller is authorized to see?
3. **Tenant & authorization:** Are both root and child queries scoped to the authenticated caller?
4. **Depth:** Is the nested DTO graph finite and easy to reason about?
5. **Cardinality:** Are collections bounded or paginated via dedicated endpoints?
6. **Projection:** Can lists `SELECT` DTOs directly instead of hydrating entities?
7. **Fetch plan:** Does the mapper trigger lazy associations? How are needed associations loaded?
8. **N+1:** Have SQL statement counts been measured when returning multiple rows?
9. **Row multiplication:** Do queries join multiple to-many collections or aggregate across multiplied joins?
10. **Pagination:** Are parent-level page sizes, stable sorting, and `Page`/`Slice`/keyset semantics clear?
11. **Transaction:** Does DTO mapping finish inside the unit of work prior to serialization?
12. **OSIV:** Does the endpoint work cleanly without relying on lazy loading during serialization?
13. **Input DTO:** Do create/update requests accept only permitted fields?
14. **Write path:** Does the service load the managed entity by tenant and apply domain methods / allowlisted updates rather than merging client payloads?
15. **Concurrency:** Are `@Version`/`expectedVersion` and conflict handling in place?
16. **Serialization tests:** Is JSON free of ORM internals, back-references, and private fields?
17. **Contract evolution:** Can entities be refactored without altering public JSON?
18. **Performance:** Are response size, mapping time, SQL row counts, and heap allocations within budget?
19. **Caching:** Do cache keys include tenant/role/filter/version and invalidation?
20. **Events/exports:** Are raw entity graphs kept out of published messages and bulk exports?

These are practical design checks for JPA applications; pass/fail verification according to project standards belongs in dedicated testing and QA steps.

## 42. Summary

JPA entities are built for **persistence and domain behavior**, not as ready-made contracts for HTTP, GraphQL, or messaging transports. Entity graphs carry lazy proxies, bidirectional links, potentially thousands of child objects, and internal fields clients must never receive.

Core principles:

1. **Never return raw `@Entity` types from public APIs just for brevity.** Doing so invites lazy exceptions, recursion, N+1 queries, data leaks, and API coupling.
2. **Design response DTOs per use case:** compact list DTOs, bounded detail DTOs, and separate paginated endpoints for child resources.
3. **Keep request DTOs separate from entities** to prevent mass assignment and enforce authorization and domain validation before altering managed state.
4. **Prefer direct DTO projections for read-only lists:** `SELECT` only needed columns, use to-one joins safely, and avoid unnecessary to-many fetches.
5. **When mapping entities to DTOs, complete mapping inside the service transaction** with a planned fetch strategy. Mapping libraries do not eliminate N+1.
6. **Never confuse entity graphs with response graphs.** `@EntityGraph`, `EAGER`, Jackson annotations, and OSIV do not replace explicit DTO contracts.
7. **Bound both roots and children.** `Page`, `Slice`, and keyset each have specific roles; avoid combining collection fetch joins with root pagination.
8. **Measure SQL, not just returned Java objects.** One query joining multiple collections can multiply rows, distort aggregates, and spike memory usage.
9. **Enforce access control at both row and field levels.** DTOs govern field visibility, while tenant and authorization filters protect accessible rows.
10. **Test serialization outside the persistence context** and verify JSON shapes, SQL counts, pagination, concurrency, security, and API compatibility.

A clean request lifecycle follows:

```text
HTTP request / command
    -> validate & authorize
    -> query/projection or load managed entity
    -> domain logic in transaction (if needed)
    -> build use-case-bounded DTO
    -> end transaction
    -> serialize DTO
    -> HTTP response
```

Keeping this boundary sharp lets **JPA optimize persistence internally** while allowing **APIs to evolve cleanly, securely, and with predictable performance**, independent of how the ORM loads entity graphs.
