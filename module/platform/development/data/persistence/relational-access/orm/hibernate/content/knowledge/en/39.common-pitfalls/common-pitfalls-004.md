# Returning Entities Directly from APIs Causes Unintended Graph Loading or Exposure

## 1. Problem: An Entity Is Not a Response Contract

In a Spring Boot application using Hibernate, a controller might return an entity directly:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder getOrder(@PathVariable Long id) {
    return orderRepository.findById(id).orElseThrow();
}
```

The code is very short, and Jackson can serialize the object into JSON. However, an entity is designed to represent persistence state and data relationships; it is not necessarily designed to serve as an HTTP contract.

When Jackson traverses the object graph, several issues can appear:

- A getter accesses a lazy association and triggers extra SQL.
- An initially small response turns into hundreds of queries (N+1).
- Serialization runs after the transaction/`Session` closes, causing `LazyInitializationException`.
- Bidirectional relationships cause infinite JSON recursion or throw self-reference errors.
- Internal fields such as moderation status, tenant ID, cost price, tokens, or personal data are exposed.
- An entity mapping refactor unintentionally alters the JSON API structure.
- Clients send JSON back and accidentally update fields users are not permitted to modify.

The issue is not only performance. It is also a **security boundary and API contract issue**. A sustainable approach is to design separate response DTOs/read models, load the exact needed data within a transaction, and serialize only selected data.

## 2. Entities, Persistence Context, and JSON Serializers Serve Different Purposes

Three components are often coupled directly:

```text
Database
   |
   v
Hibernate Entity / Persistence Context
   |
   v
Jackson ObjectMapper
   |
   v
HTTP JSON response
```

Each component has its own responsibility:

| Component | Purpose |
|---|---|
| Entity | Models data and relationships in the persistence layer |
| Hibernate Session/EntityManager | Manages identity, dirty checking, lazy loading, and unit of work |
| DTO/API response | Describes the data the client is permitted to receive |
| Jackson | Converts selected objects to JSON per serialization configuration |

If entities are returned directly, the API inadvertently depends on mappings, fetch strategies, proxy implementations, and entity getters. An internal change can alter the response unintentionally.

A response DTO creates a clear boundary:

```text
Database
   |
   v
Hibernate Entity
   |
   v
Service maps selected fields
   |
   v
OrderResponse DTO
   |
   v
Jackson
   |
   v
Stable, intentional JSON contract
```

## 3. Why Can Jackson Trigger Lazy Loading?

Suppose:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}
```

Jackson serializes an object by discovering properties (usually via getters/fields per configuration) and reading their values. When it invokes getters like `getCustomer().getName()` or `getLines().size()`, Hibernate may have to query the database to initialize the lazy proxy or collection.

Desired JSON example:

```json
{
  "id": 42,
  "customer": {
    "id": 7,
    "name": "Lan"
  },
  "lines": [
    {"productCode": "BOOK-1", "quantity": 2}
  ]
}
```

To build this JSON, the serializer can walk from `Order` to `Customer` and onward to any other relations allowed by mappings/getters. It does not understand the business limit "the response only needs the customer name and two order lines."

**Serialization can turn into a chain of object graph traversals and DB queries.** Thus, SQL count depends not only on repository queries, but also on the getters invoked by the serializer.

## 4. Lazy Loading and When the Session Is Open

A lazy association typically needs a valid persistence context to load data:

```text
Transaction begins
  |
  v
Repository loads PurchaseOrder
  |
  v
Service returns entity
  |
  v
Transaction commits / EntityManager closes
  |
  v
Jackson serializes entity
  |
  v
Getter touches uninitialized association
  |
  v
LazyInitializationException
```

Commonly seen error:

```text
org.hibernate.LazyInitializationException:
could not initialize proxy - no Session
```

Not every association is lazy, and not every serializer calls the same getters. However, when serialization relies on an unloaded association after the `Session` has closed, Hibernate no longer has a context to execute the query.

### 4.1. Why Might the Error Appear Only in Production?

- The local profile enables Open EntityManager in View so the `Session` stays open during the web request.
- Production disables OSIV or has different transaction boundaries.
- Specific production data has an uninitialized association.
- Jackson modules/configurations differ.
- A response gains a new getter after a refactor.
- A collection only contains rows on certain orders.

Do not conclude that "it works locally" means the response is safe. Verify behavior with OSIV off and realistic relational data.

## 5. Open EntityManager in View (OSIV) Can Mask Bugs

Spring Boot MVC can configure Open EntityManager in View (OSIV). When enabled, the `EntityManager` may be kept open until the end of web request processing, even after the service transaction has finished.

This can allow Jackson to access lazy associations without throwing `LazyInitializationException`. However, queries may execute during response serialization, after the business transaction:

```text
Service transaction:
  SELECT purchase_order
  COMMIT
       |
       v
Controller returns entity
       |
       v
Jackson serialization
  SELECT customer
  SELECT order_lines
  SELECT products ...
       |
       v
HTTP response
```

OSIV can let the app "work" while emitting SQL in the web layer, causing:

- Unpredictable performance.
- Blurred transaction/query boundaries.
- Hidden N+1 queries.
- DB errors occurring while the response is already being written.
- Difficulty controlling per-endpoint fetch plans.

For REST APIs, a common choice is disabling OSIV and loading required data inside the service transaction:

```properties
spring.jpa.open-in-view=false
```

With that set, out-of-transaction lazy access bugs surface early. This helps detect responses that still depend on unprepared entity graphs.

OSIV is not always wrong in every application; however, it should not be used to replace fetch plan and DTO design.

## 6. N+1 Queries Caused by Serializers Traversing Collections

A service loads a list of 50 orders:

```java
List<PurchaseOrder> orders =
    orderRepository.findAllByStatus(OrderStatus.OPEN);
return orders;
```

If each `Order` has a lazy `Customer` and Jackson calls `getCustomer().getName()`, what can happen is:

```text
1 query: load 50 orders
50 queries: load customer for each order
```

If the serializer also accesses `order.getLines()`:

```text
1 query: load orders
50 queries: load customers
50 queries: load order lines
N queries: load products referenced by lines
```

This is a form of N+1: one query fetches the root list, followed by many extra queries to initialize associations.

Not every association always causes exactly one query; first-level cache, batch fetching, join fetching, and duplicate references can change the count. Still, serializing a wide entity graph ties SQL count directly to record count and data shape.

## 7. Bidirectional Relationships Can Create JSON Cycles

Example:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;
}

@Entity
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne
    private PurchaseOrder order;
}
```

Object graph:

```text
PurchaseOrder
  |
  +-- lines[0] -> OrderLine
                    |
                    +-- order -> PurchaseOrder
                                  |
                                  +-- lines[0] -> ...
```

Jackson can follow the cycle:

```text
order -> lines -> line.order -> lines -> line.order -> ...
```

Depending on configuration, the result can be:

- Max nesting depth / stack overflow error.
- Deeply repeated JSON.
- Huge redundant payloads.
- A Jackson annotation stopping the cycle while accidentally dropping a field the client needs.

This is why bidirectional domain relationships should not be serialized directly as API graphs.

## 8. Risk of Exposing Non-API Fields

An entity:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String displayName;
    private String email;
    private String passwordHash;
    private boolean internalReviewRequired;
    private BigDecimal creditLimit;
    private String tenantId;
}
```

A customer list API only needs:

```json
{
  "id": 12,
  "displayName": "Lan"
}
```

Yet if the controller serializes the entity, Jackson can serialize getters corresponding to `email`, `passwordHash`, `creditLimit`, `tenantId`, or other internal fields unless excluded by configuration/annotations. Some data must not be exposed even to users within the same tenant.

**Do not use entity field visibility as an authorization policy.** Response DTOs allow choosing the exact fields permitted per endpoint, user role, and business state.

## 9. Mass Assignment Risk When Accepting Entities in Requests

Returning entities directly is risky; accepting request JSON and binding it straight into an entity can be even more severe:

```java
@PutMapping("/customers/{id}")
public Customer update(
        @PathVariable Long id,
        @RequestBody Customer customer) {
    customer.setId(id);
    return repository.save(customer);
}
```

A client can send unintended properties:

```json
{
  "displayName": "New name",
  "tenantId": "another-tenant",
  "creditLimit": 999999999,
  "internalReviewRequired": false
}
```

If mappings and services do not restrict fields, the request can overwrite sensitive data. This is **mass assignment/over-posting**.

Separate the request DTO:

```java
public record UpdateCustomerRequest(
    @NotBlank String displayName
) {}
```

The service loads the managed entity and calls a domain method:

```java
@Transactional
public CustomerResponse update(
        long id, UpdateCustomerRequest request) {

    Customer customer = customers.findById(id)
        .orElseThrow(CustomerNotFoundException::new);

    customer.changeDisplayName(request.displayName());
    return CustomerResponse.from(customer);
}
```

Only fields in the request contract are allowed to change. Tenant, role, ownership, version, and privileged states must be handled by separate policies.

## 10. Entities Are Not API Versioning Contracts

Suppose an entity adds a field:

```java
private String internalRiskScore;
```

If the controller serializes the entity, the JSON response may automatically start emitting the new property. Existing clients might:

- Persist an unexpected field.
- Display internal information.
- Depend on an unguaranteed property.
- Echo that field back in PUT/PATCH requests.

Conversely, renaming a Java property, adding an association, or changing how an enum is mapped can break API clients even when the database migration has no errors.

DTOs allow the API contract to be versioned and reviewed independently of the persistence model:

```java
public record CustomerResponseV1(
    Long id,
    String displayName
) {}
```

When adding a field is needed:

```java
public record CustomerResponseV2(
    Long id,
    String displayName,
    String accountStatus
) {}
```

It is not necessary to create a new DTO class for every minor change, but an intentional contract is needed instead of letting entity mappings dictate JSON.

## 11. Primary Solution: Response DTOs

A DTO contains only the data the endpoint needs:

```java
public record OrderLineResponse(
    String productCode,
    String productName,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderResponse(
    Long id,
    String orderNumber,
    String status,
    String customerName,
    List<OrderLineResponse> lines,
    BigDecimal total
) {}
```

The service converts the entity into the DTO:

```java
@Transactional(readOnly = true)
public OrderResponse getOrder(long id) {
    PurchaseOrder order = orders.findForResponse(id)
        .orElseThrow(OrderNotFoundException::new);

    List<OrderLineResponse> lines = order.getLines()
        .stream()
        .map(line -> new OrderLineResponse(
            line.getProduct().getCode(),
            line.getProduct().getName(),
            line.getQuantity(),
            line.getUnitPrice()))
        .toList();

    return new OrderResponse(
        order.getId(),
        order.getOrderNumber(),
        order.getStatus().name(),
        order.getCustomer().getDisplayName(),
        lines,
        order.getTotal());
}
```

The example assumes the repository method `findForResponse()` is configured to load the required associations. DTO mapping runs inside the transaction so needed lazy values can be read at the proper boundary.

DTOs help:

- Select only fields permitted to be returned.
- Avoid exposing unneeded associations.
- Bound graph depth and response size.
- Define an API contract independent of entities.
- Control serialization after the `Session` closes.
- Make JSON shape easy to test.

## 12. DTOs Do Not Automatically Solve N+1 If Mapping Touches Each Proxy

This snippet:

```java
orders.stream()
    .map(order -> new OrderResponse(
        order.getId(),
        order.getCustomer().getName()))
    .toList();
```

can still cause N+1 if the initial query only loaded orders and each customer is lazy-loaded individually.

A DTO is a **response boundary**, whereas a fetch plan is a **data-loading strategy**. Both must be designed:

1. Identify fields to return.
2. Identify associations/columns to load.
3. Use an appropriate projection, fetch join, entity graph, or batch fetching.
4. Map the DTO inside the transaction.
5. Verify SQL count and JSON response.

Do not swap entities for DTOs and assume query count drops automatically.

## 13. Approach 1: JPQL Constructor Projection

If a response only needs a few scalar fields, direct projection is often efficient:

```java
public record OrderSummaryResponse(
    Long id,
    String orderNumber,
    String customerName,
    BigDecimal total
) {}
```

Repository:

```java
@Query("""
    select new com.example.api.OrderSummaryResponse(
        o.id,
        o.orderNumber,
        c.displayName,
        o.total
    )
    from PurchaseOrder o
    join o.customer c
    where o.id = :id
    """)
Optional<OrderSummaryResponse> findSummaryById(
    @Param("id") Long id);
```

Hibernate executes the query to instantiate the DTO without returning an entity graph to Jackson. A JPQL constructor expression uses the fully qualified class name, and argument types/order must match the constructor/record.

If an optional relationship is needed, consider `left join` instead of `join`; an inner join can drop an `Order` when no valid target exists.

## 14. Approach 2: Spring Data Interface Projection

Example:

```java
public interface OrderSummaryProjection {
    Long getId();
    String getOrderNumber();
    String getCustomerName();
    BigDecimal getTotal();
}
```

Repository:

```java
@Query("""
    select
      o.id as id,
      o.orderNumber as orderNumber,
      c.displayName as customerName,
      o.total as total
    from PurchaseOrder o
    join o.customer c
    where o.id = :id
    """)
Optional<OrderSummaryProjection> findSummary(
    @Param("id") Long id);
```

Spring Data JPA can build projections from query aliases. Ensure aliases match getter property names and inspect actual SQL. Nested interface projections can make association traversal/fetch behavior more complex; do not assume every nested projection emits only one query.

## 15. Approach 3: EntityGraph for Use Cases Needing Entities

If the service needs entity behavior and specific associations, use `@EntityGraph` to declare a fetch plan:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {
        "customer",
        "lines",
        "lines.product"
    })
    @Query("select o from PurchaseOrder o where o.id = :id")
    Optional<PurchaseOrder> findForResponse(
        @Param("id") Long id);
}
```

Then the service maps the entity to a DTO within the transaction.

`EntityGraph` describes associations to fetch; it is not a guarantee that Hibernate always generates a single SQL statement. Collection fetches, pagination, multiple bags, and mapping shapes can change the SQL strategy.

Do not put every association into one shared graph for all endpoints. Each response should have a fetch plan suited to its use case.

## 16. Approach 4: JOIN FETCH

A JPQL query:

```java
@Query("""
    select o
    from PurchaseOrder o
    join fetch o.customer
    left join fetch o.lines line
    left join fetch line.product
    where o.id = :id
    """)
Optional<PurchaseOrder> findDetailedById(
    @Param("id") Long id);
```

`JOIN FETCH` instructs Hibernate to retrieve the association in that query. Use `left join fetch` if an association/collection may be absent; an inner `join fetch` can exclude root rows lacking a target.

### 16.1. Fetching Multiple Collections Can Multiply Rows

If an `Order` has 5 lines and 3 payments, fetch-joining both collections can produce roughly 15 result rows for a single order before Hibernate deduplicates entity references. With many orders, row counts grow quickly.

Some Hibernate mappings can throw `MultipleBagFetchException` when attempting to fetch multiple bag collections simultaneously. Changing `List` to `Set` merely to bypass the exception can alter semantics and does not fix Cartesian multiplication.

Options:

- Fetch one main collection by join and batch-fetch others.
- Run two controlled queries in the same transaction.
- Use DTO projections/aggregations.
- Split endpoints or responses by use case.

## 17. Approach 5: Batch Fetching for Lazy Associations

If you need to iterate over a list of entities and load an association, Hibernate batch fetching can reduce N+1 by loading multiple IDs in one query:

```java
@ManyToOne(fetch = FetchType.LAZY)
@BatchSize(size = 32)
private Customer customer;
```

Or configure an appropriate batch size:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

Batch fetching is a strategy to optimize lazy association loading; it does not make DTO/response contracts safer. Jackson can still trigger loading of associations that an endpoint should not return.

Batch sizes should be measured against database parameter limits, entity counts, and workload; 32 is purely illustrative.

## 18. Do Not Use EAGER to Fix Serialization Errors

A common reaction:

```java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
```

so Jackson avoids `LazyInitializationException`.

This can cause:

- Every query loading `Order` to pull in `OrderLine` even when the endpoint does not need it.
- Lists of orders pulling in many collections.
- Heavier query plans and row multiplication.
- N+1 shifting to other associations.
- APIs inadvertently exposing more of the graph.

`FetchType.EAGER` is a mapping-level fetch requirement, not an optimal fetch plan for all use cases. Generally keep associations lazy as needed and define explicit fetch plans at the query/service level.

## 19. Mapping DTOs Safely Inside a Transaction

A service:

```java
@Service
public class OrderQueryService {
    private final PurchaseOrderRepository orders;

    public OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderResponse get(long id) {
        PurchaseOrder order = orders.findForResponse(id)
            .orElseThrow(OrderNotFoundException::new);

        return OrderResponse.from(order);
    }
}
```

Factory method:

```java
public record OrderResponse(
    Long id,
    String number,
    String customerName,
    List<OrderLineResponse> lines
) {
    static OrderResponse from(PurchaseOrder order) {
        List<OrderLineResponse> lineResponses =
            order.getLines().stream()
                .map(line -> new OrderLineResponse(
                    line.getProduct().getCode(),
                    line.getQuantity()))
                .toList();

        return new OrderResponse(
            order.getId(),
            order.getOrderNumber(),
            order.getCustomer().getDisplayName(),
            lineResponses);
    }
}
```

Once the service returns, the controller receives a DTO with no dependence on Hibernate proxies:

```java
@GetMapping("/{id}")
public OrderResponse get(@PathVariable long id) {
    return queryService.get(id);
}
```

The controller is not where lazy loading is orchestrated; the service/repository is responsible for fetching data for the use case.

## 20. Why Should DTOs Be Immutable?

Java `record`s are a convenient option for responses:

```java
public record CustomerResponse(
    Long id,
    String displayName,
    String status
) {}
```

Benefits:

- No setters to mutate the response after construction.
- Constructors make required fields explicit.
- Easy to compare in tests.
- No Hibernate proxies or persistence lifecycle attached.

Immutable DTOs do not guarantee data privacy by themselves; developers must still pick the right fields. However, they reduce the chance of a downstream layer accidentally mutating a response being prepared.

## 21. Request DTOs and Response DTOs Should Be Separate

Do not use the same class as entity, request, and response when read/write permissions differ.

Example:

```java
public record CreateOrderRequest(
    @NotNull Long customerId,
    @NotEmpty List<CreateOrderLineRequest> lines
) {}

public record CreateOrderLineRequest(
    @NotBlank String productCode,
    @Positive int quantity
) {}

public record OrderResponse(
    Long id,
    String orderNumber,
    String status,
    BigDecimal total
) {}
```

Requests contain only command inputs the client is permitted to supply. Responses contain only outputs the client is permitted to view.

The entity still manages persistence state:

```text
CreateOrderRequest -> validate -> service command
                                   |
                                   v
                              Entity changes
                                   |
                                   v
                             DB transaction
                                   |
                                   v
                              OrderResponse
                                   |
                                   v
                               JSON
```

Do not bind requests into entities and call `save()` as a general update pattern.

## 22. Do Not Expose Entity IDs or Relationships Unintentionally

An entity has:

```java
@ManyToOne
private Tenant tenant;

@ManyToOne
private User createdBy;

@OneToMany
private List<AuditRecord> auditRecords;
```

Returning the entity can cause Jackson to walk `tenant`, `createdBy`, `auditRecords`, and continue walking their graphs. The response can leak:

- Internal tenant identifiers/names.
- User profile fields.
- Audit metadata.
- Relationships of other entities.

The DTO should reflect exact API needs, such as `createdByDisplayName` if the user is allowed to view it, instead of serializing the whole `User`.

If the client needs links to other resources, return deliberate IDs/URIs and enforce authorization at the target endpoint.

## 23. Jackson Annotations Can Handle Cycles, But Do Not Replace DTOs

Some annotations:

- `@JsonIgnore`: omits a property from JSON.
- `@JsonManagedReference`/`@JsonBackReference`: handles certain bidirectional relationships.
- `@JsonIdentityInfo`: serializes object identity/reference.
- `@JsonIgnoreProperties`: ignores specified properties.

Example:

```java
@OneToMany(mappedBy = "order")
@JsonManagedReference
private List<OrderLine> lines;

@ManyToOne
@JsonBackReference
private PurchaseOrder order;
```

They can prevent serialization cycles in some models. However:

- They do not address per-endpoint field permissions.
- They do not prevent lazy loads/N+1 on their own.
- They do not create a stable API contract.
- They can cause an endpoint that needs a field to lose it.
- They couple the entity to Jackson.

Use Jackson annotations when there is a clear reason at the serialization boundary; for business APIs, DTOs are usually easier to control.

## 24. Does the Jackson Hibernate Module Solve Everything?

Jackson provides Hibernate integration modules in artifacts matching the Hibernate version (e.g., modules named for Hibernate 5/6/7). They can help the serializer understand proxies/persistent collections, such as avoiding serializing uninitialized proxies or handling certain Hibernate-specific types.

However, such modules:

- Do not select fields based on user permissions.
- Do not decide an optimal fetch plan.
- Do not replace DTOs.
- Do not guarantee the absence of N+1 if configuration allows lazy loading.
- Must remain compatible with Jackson/Hibernate versions.

Do not install a Hibernate module just to "make JSON work" and ignore data exposure and query counts.

## 25. Avoid Returning Hibernate Proxies Directly

A proxy may hold an internal handler and load its target only on access. If the serializer encounters a proxy, depending on Jackson module/configuration it may:

- Serialize unwanted internal properties.
- Call getters and initialize the proxy.
- Skip uninitialized proxies.
- Throw an exception.

Do not use `Hibernate.initialize()` on every association before returning an entity as a blanket fix. It simply eagerly loads the graph, which can inflate query counts and response sizes.

Build DTOs containing scalar values loaded deliberately.

## 26. Projections for Lists and Pagination

A list endpoint usually does not need the entire aggregate:

```java
public record OrderListItem(
    Long id,
    String orderNumber,
    String customerName,
    String status,
    BigDecimal total,
    Instant createdAt
) {}
```

Query:

```java
@Query("""
    select new com.example.api.OrderListItem(
        o.id,
        o.orderNumber,
        c.displayName,
        o.status,
        o.total,
        o.createdAt
    )
    from PurchaseOrder o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """)
Page<OrderListItem> findOrderPage(
    @Param("status") OrderStatus status,
    Pageable pageable);
```

Projection selects only required columns and avoids hydrating the whole entity graph. With `Page<T>`, Spring Data may execute an additional count query; inspect actual queries and joins, especially when queries are complex.

If `customer` is optional, use `left join` and allow the DTO field to be nullable.

## 27. Pagination and Collection Fetch Joins

Do not arbitrarily combine pagination with a collection fetch join:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
```

If paginating over joined result rows, an `Order` with many lines occupies many rows. Hibernate may have to handle pagination in memory or warn/throw depending on configuration/version.

A generally better pattern:

1. Query a page of `Order` IDs/scalar summaries.
2. Query details/collections for the IDs on that page.
3. Map to DTOs while preserving page order.

Example:

```java
Page<Long> ids = repository.findOrderIds(status, pageable);

List<PurchaseOrder> details =
    repository.findDetailsByIds(ids.getContent());
```

You must preserve the page ID order because `IN (:ids)` does not guarantee the same order as the input list. Re-sort in the service or use a query with explicit ordering.

## 28. When to Choose EntityGraph vs. DTO Projection?

| Use case | Typically appropriate choice |
|---|---|
| Only a few scalar columns needed | DTO constructor/interface projection |
| Domain methods and some associations needed | `EntityGraph`/fetch query then map DTO |
| Single detail entity with a small, fixed graph | Fetch join or `EntityGraph` |
| Large list/page | DTO projection, avoid fetching multiple collections |
| Summary/group-by report | DTO projection/aggregate query |
| Large graph/many collections | Multiple controlled queries or read model |
| Client needs different fields per screen | Dedicated endpoint/projection per use case |

No single fetch strategy is optimal for every endpoint.

## 29. MapStruct Can Help Map Entities to DTOs

MapStruct generates mapping code at compile time:

```java
@Mapper(componentModel = "spring")
public interface OrderMapper {

    @Mapping(target = "customerName",
             source = "customer.displayName")
    @Mapping(target = "lineCount",
             expression = "java(order.getLines().size())")
    OrderResponse toResponse(PurchaseOrder order);
}
```

This mapper still invokes association getters. If `customer` or `lines` has not been loaded, mapping can trigger lazy queries or fail when the `Session` closes.

MapStruct eliminates conversion boilerplate; it **does not automatically ensure the data was fetched properly**. Repository queries/fetch plans must be designed first, and the mapper should be invoked inside the transaction when reading entity associations.

For expressions that call methods with side effects or queries, avoid letting mappers turn into a hidden service layer.

## 30. Direct DTO Projections Without Entities Can Be Better

A report:

```java
public record RevenueByCustomer(
    Long customerId,
    String customerName,
    BigDecimal revenue
) {}
```

Query:

```java
@Query("""
    select new com.example.api.RevenueByCustomer(
        c.id,
        c.displayName,
        sum(o.total)
    )
    from PurchaseOrder o
    join o.customer c
    where o.createdAt >= :from
      and o.createdAt < :to
    group by c.id, c.displayName
    """)
List<RevenueByCustomer> revenueByCustomer(
    @Param("from") Instant from,
    @Param("to") Instant to);
```

The query returns aggregate DTOs directly; there is no need to hydrate `Customer`/`Order` entities and then traverse the graph in Java.

When reports are large, appropriate indexes, query plans, and pagination/export strategies are still needed. DTO projections do not replace SQL tuning.

## 31. Separate Command Models from Entity Updates

Update request:

```java
public record ChangeOrderStatusRequest(
    @NotNull OrderStatus status
) {}
```

Service:

```java
@Transactional
public OrderResponse changeStatus(
        long id, ChangeOrderStatusRequest request) {

    PurchaseOrder order = orders.findById(id)
        .orElseThrow(OrderNotFoundException::new);

    order.changeStatus(request.status());
    return mapper.toResponse(order);
}
```

The domain method can validate allowed state transitions. Clients cannot arbitrarily supply `tenantId`, `total`, `createdAt`, `approvedBy`, or `version` and overwrite the entity.

If response mapping accesses lazy fields, the initial query must load them or the service must query an appropriate DTO.

## 32. PATCH Semantics Should Not Rely on Null Entity Fields

A PATCH request:

```json
{
  "displayName": "New name"
}
```

does not mean the remaining fields should become `null`. If bound into a full entity, properties omitted from JSON can default to `null` and accidentally overwrite values.

Use a patch DTO/command with explicit semantics:

- Field omitted: unchanged.
- Field present with value: update.
- Field present with `null`: clear value if allowed by the API.

You can use an appropriate wrapper/JSON Merge Patch model to distinguish missing from explicit `null`. Do not rely on default entity setters to infer PATCH semantics.

## 33. Control Sensitive Data by Role

The same entity may require two different responses:

```java
public record CustomerPublicResponse(
    Long id,
    String displayName
) {}

public record CustomerAdminResponse(
    Long id,
    String displayName,
    String email,
    String accountStatus,
    Instant createdAt
) {}
```

Do not build one DTO containing every field and rely on the client to ignore unused data. If a field is not permitted to be viewed, the server should not send it.

Authorization must be verified before querying/returning data, especially for PII and tenant data. Hiding fields via client-side CSS/JavaScript is not protection.

## 34. DTOs Must Still Avoid Unbounded Nested Graphs

A DTO can accidentally recreate the entity graph:

```java
public record CustomerResponse(
    Long id,
    List<OrderResponse> orders
) {}

public record OrderResponse(
    Long id,
    CustomerResponse customer
) {}
```

Mutually referencing DTOs can still cause cycles if the mapper constructs a circular object graph or Jackson follows references.

API responses should use a directed graph with a bounded depth:

```text
CustomerResponse
  -> recentOrders: List<OrderSummaryResponse>
       -> orderId
       -> orderNumber
       -> total

OrderDetailResponse
  -> customer: CustomerSummaryResponse
       -> customerId
       -> displayName
```

`OrderSummaryResponse` does not nest `CustomerResponse` back inside it. That is a finite, understandable DTO graph.

## 35. API Links and Identifiers Instead of Object Graphs

A response can reference another resource via ID or URI:

```json
{
  "id": 42,
  "customer": {
    "id": 7,
    "href": "/api/customers/7"
  }
}
```

This lets clients fetch details when needed without forcing every endpoint to load the whole graph.

However, an ID/URI is not access permission. The customer endpoint must still check tenant and authorization. Do not expose internal database identifiers if the API contract does not need them.

## 36. Serialization and Transaction Boundaries

A useful rule:

**All data required for the response must be read and converted into a DTO before the persistence transaction ends.**

Flow:

```text
Controller
   |
   v
Service @Transactional(readOnly = true)
   |
   +-- Repository query / projection
   +-- Load needed associations
   +-- Map to immutable DTO
   |
   v
Transaction ends
   |
   v
Controller returns DTO
   |
   v
Jackson serializes DTO (no Hibernate lazy access)
```

This boundary is easy to test and minimizes OSIV dependence. The DTO may still hold an object graph, but that graph is constructed intentionally and contains no proxies needing a Hibernate `Session`.

## 37. If You Need Large Streaming Responses

Do not load hundreds of thousands of entities and return a `List<Entity>` for Jackson to serialize:

- Memory grows with the graph.
- The persistence context holds many managed entities.
- Lazy associations can trigger query explosions.
- Transactions can hold connections too long.
- Response serialization can drag on and fail midway.

Options:

- Paginated DTO projections.
- Keyset pagination for large datasets/stable ordering.
- Asynchronous export jobs generating files.
- Streaming cursors/scrolls with an explicitly designed transaction lifecycle.
- Bounding record counts and response payloads.

If streaming from JDBC/Hibernate, manage connections/transactions until streaming completes and close resources on client disconnect. Do not hold a `Session` open arbitrarily across a long HTTP download.

## 38. When Is Using Jackson Annotations Directly Reasonable?

There are cases where a DTO is not yet necessary, such as:

- A small internal tool with a simple entity, no sensitive fields/associations.
- Serializing a value object not tied to a persistence lifecycle.
- An internal endpoint with a fixed contract and strictly controlled graph.

Even when using an entity:

- Expose only reviewed properties.
- Block unnecessary lazy associations.
- Control bidirectional cycles.
- Test JSON schemas and query counts.
- Do not reuse the same object for update requests.

Still, for public business APIs or multiple clients, DTOs are generally the clearer choice.

## 39. Do Not Serialize Hibernate PersistentCollection Directly

Hibernate collections such as `PersistentBag`, `PersistentSet`, and `PersistentList` are wrappers managing lazy state and snapshot/dirty checking. They are not ordinary DTO collections.

Jackson can iterate over them as collections, yet accessing them can trigger initialization. Returning these wrappers directly couples API behavior to the Hibernate runtime.

Map to `List<OrderLineResponse>` or `Set<TagResponse>` inside the transaction. Once mapped, collections inside the DTO are materialized data with no dependence on Hibernate collection wrappers.

## 40. Complete Example with Repository Projection

DTO:

```java
public record OrderDetailResponse(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal total
) {}
```

Repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
        select new com.example.api.OrderDetailResponse(
            o.id,
            o.orderNumber,
            c.displayName,
            o.status,
            o.total
        )
        from PurchaseOrder o
        join o.customer c
        where o.id = :id
        """)
    Optional<OrderDetailResponse> findDetailResponse(
        @Param("id") Long id);
}
```

Service:

```java
@Service
public class OrderQueryService {
    private final PurchaseOrderRepository orders;

    public OrderQueryService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderDetailResponse get(long id) {
        return orders.findDetailResponse(id)
            .orElseThrow(OrderNotFoundException::new);
    }
}
```

Controller:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderQueryService queries;

    public OrderController(OrderQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public OrderDetailResponse get(@PathVariable long id) {
        return queries.get(id);
    }
}
```

In this example, Jackson serializes a record containing only the needed values. There is no need to return the `PurchaseOrder` entity or let the serializer decide which associations to load.

## 41. Tenant Filtering and DTOs Do Not Replace Each Other

In multi-tenancy, a projection query:

```java
select new OrderDetailResponse(...)
from PurchaseOrder o
...
where o.id = :id
```

must still execute in the proper tenant context. If Hibernate discriminator mapping is configured properly, Hibernate can add tenant restrictions to corresponding ORM queries. If using native SQL, explicit tenant predicates/RLS policies must be included.

DTOs only restrict **returned fields**. They do not guarantee the user is authorized to view the row.

A response that hides `tenantId` while returning another tenant's data is still a data leak.

## 42. Common Pitfalls When Using Projections

### 42.1. Mismatched constructor expression

JPQL constructor expressions require the class name and argument types/order to match the constructor. If record fields change and the query is forgotten, the app can fail during query parsing/execution.

### 42.2. Wrong alias with interface projections

With interface projections, aliases must match getters per Spring Data mapping. If an alias is missing/wrong, the property may be `null` or fail to resolve as expected.

### 42.3. Joins dropping data

`join` is an inner join. If the association is optional, use `left join` and allow `null` in the DTO.

### 42.4. Incorrect count queries

A pageable query with joins/`group by` may need an explicit `countQuery` for accurate total counts. Inspect SQL and pagination results.

### 42.5. Projections do not solve every JSON shape automatically

Complex nested responses may require multiple queries/DTO mapping. Do not force one query into a huge graph whose query plan is hard to optimize.

## 43. Detecting N+1 Using SQL Logs

In dev/test, enable:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

With Hibernate 6.x, bind logging can use:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Logger categories vary by Hibernate version. Bind values can contain PII/credentials; enable only with synthetic/redacted data and for limited durations.

When reviewing logs, count:

- The root query for the list/detail.
- Queries repeated per entity ID.
- Queries emitted during serialization.
- Query count when increasing page size from 10 to 50.

If 10 orders produce 21 queries and 50 orders produce 101 queries, query count is growing linearly with record count.

## 44. Using Hibernate Statistics and Datasource Metrics

Statistics can be enabled in test environments:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Read counters:

```java
Statistics stats = entityManagerFactory
    .unwrap(SessionFactory.class)
    .getStatistics();

long statements = stats.getPrepareStatementCount();
long entityFetches = stats.getEntityFetchCount();
long collectionFetches = stats.getCollectionFetchCount();
long queryExecutions = stats.getQueryExecutionCount();
```

Measure before/after calling the endpoint, noting that counters may be `SessionFactory`-scoped and affected by concurrent requests. Integration tests should run isolated; production observability needs tracing/datasource metrics to correlate queries with requests.

## 45. Testing the JSON Contract

Use `MockMvc` or `WebTestClient` to verify JSON contains only allowed fields:

```java
mockMvc.perform(get("/api/orders/{id}", orderId))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId))
    .andExpect(jsonPath("$.customerName").value("Lan"))
    .andExpect(jsonPath("$.passwordHash").doesNotExist())
    .andExpect(jsonPath("$.tenantId").doesNotExist());
```

This is a Spring MVC test example; appropriate imports, fixtures, and authentication setup are needed. Verify both fields **that must not appear** and expected fields.

Response contract tests catch accidental exposure of sensitive fields or shape changes when entity mappings are edited.

## 46. Testing Lazy Loading with OSIV Off

A useful test:

1. Configure `spring.jpa.open-in-view=false`.
2. Call the real endpoint through an HTTP test client.
3. Use a dataset with customers, lines, and products.
4. Assert the response succeeds.
5. Assert the response does not depend on proxies after the transaction.
6. Measure query count to detect N+1.

If an endpoint only works when OSIV is on, the service may be returning entities or the DTO mapper is not loading enough data inside the transaction.

Do not only unit-test `mapper.toDto(entity)` with in-memory constructed entities; integration tests with a real Hibernate `Session` are needed to verify fetch behavior.

## 47. Testing Query Count as Page Size Changes

A performance-focused test can compare:

```text
Page size 10 -> query count Q10
Page size 50 -> query count Q50
```

If Q50 jumps nearly 5× compared to Q10, each row may be triggering an extra query. The goal is not always constant query count; the goal is understanding growth and avoiding unnecessary N+1.

Actual query counts depend on pagination count queries, batch size, cache state, and fetch plans. Tests should clear persistence contexts/caches when measuring so warm-cache results do not mask issues.

## 48. Testing JSON Cycles and Response Size

Create fixtures with:

- An `Order` with multiple lines.
- Lines pointing back to `Order`.
- Products related to multiple other entities.
- A `Customer` with a list of `Order`s.

Then serialize the endpoint and verify:

- No JSON cycles/errors.
- The returned graph has the expected depth.
- No parent objects are repeated.
- Payload size is reasonably bounded.
- Internal fields do not appear.

A response might not recurse infinitely yet still include 10 unnecessary levels of associations. Inspect the actual JSON, not just HTTP 200.

## 49. Testing Mass Assignment

Send a request containing extra properties the client is not allowed to edit:

```json
{
  "displayName": "New name",
  "tenantId": "another-tenant",
  "creditLimit": 999999,
  "internalReviewRequired": false,
  "role": "ADMIN"
}
```

Assert:

- The API binds only fields defined in the request DTO.
- Tenant/role/credit limit remain unchanged.
- The service checks authorization and domain rules.
- The response returns only permitted fields.

This is a more important security test than simply verifying `displayName` updated.

## 50. Entity Listeners/Callbacks Are Not the Place to Build API Responses

Do not try to add Jackson annotations or response logic inside entity lifecycle callbacks like `@PostLoad`, `@PrePersist`, or `@PostUpdate` to "prepare JSON."

Entity callbacks serve the persistence lifecycle. Depending on request role, locale, authorization, or response shape inside a callback couples the entity to the web layer and can run in batch/background jobs lacking that context.

DTO mapping belongs in the application/service/API layer, where the use case and permissions are explicit.

## 51. Avoid Serializing Lazy Collections in Logging

A subtle mistake: the service does not return the entity from the API, yet logs:

```java
log.debug("Loaded order: {}", order);
```

If `toString()` is generated by Lombok and includes associations, logging can:

- Initialize proxies/collections.
- Cause N+1.
- Cause cycles.
- Leak PII into logs.

Avoid `@Data`/generated `toString()` covering the entire JPA graph. Implement `toString()` manually with the identifier and a few safe scalar fields; exclude sensitive collections/associations from logs.

Similarly, `equals()`/`hashCode()` based on associations can trigger lazy access or recursion. Entity equality design should follow identity semantics rather than walking the entire graph.

## 52. When Entities Have Inheritance or Polymorphic Associations

If the entity graph uses inheritance:

```java
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {
    @Id
    private Long id;
}
```

returning the entity can cause the serializer to expose subclass-specific fields or trigger joins/loads the endpoint did not anticipate.

A DTO can flatten this into a clear response contract:

```java
public record PaymentResponse(
    Long id,
    String type,
    BigDecimal amount,
    String maskedReference
) {}
```

The service decides which fields are valid per subtype and role. Do not return raw payment entities if subclasses hold sensitive data like tokens/provider payloads.

## 53. Avoid Using Entities in Message/Event Payloads

Do not serialize entities directly into Kafka/RabbitMQ/outbox payloads:

```java
eventPublisher.publish(order); // Avoid.
```

Entities can carry:

- Proxies/lazy wrappers.
- Association cycles.
- Internal fields.
- State mutated after event creation.
- Unstable version/mapping details.

Create an immutable event contract:

```java
public record OrderCreatedEvent(
    UUID eventId,
    String tenantId,
    Long orderId,
    String orderNumber,
    BigDecimal total,
    Instant occurredAt
) {}
```

Event DTOs contain only data consumers need. With a transactional outbox, persist the event payload in the same transaction as the aggregate update and maintain schema/version compatibility.

## 54. Versioning DTOs and Compatibility

Entities can evolve frequently as the domain grows. API DTOs need a compatibility policy:

- Adding optional fields is often backward compatible if clients tolerate unknown fields.
- Renaming/removing fields is a breaking change.
- Changing enum values can break old clients' parsing.
- Changing nullability or number formatting can break clients.
- Replacing a nested object with a scalar ID is a breaking change.

Do not let persistence refactors alter responses implicitly. Use API version paths/headers or a contract evolution policy suitable for the product.

DTOs enable intentional change reviews and contract testing.

## 55. Common Anti-Patterns

| Anti-pattern | Consequence | Alternative |
|---|---|---|
| Controller returns entity directly | JSON coupled to mapping | Response DTO |
| Enabling OSIV to stop lazy exceptions | SQL runs during serialization | Fetch plan + map inside transaction |
| Switching all associations to EAGER | Wide graph loading, heavy queries | Query-specific fetch |
| Calling `Hibernate.initialize()` on every field | Oversized graph loaded | Select fields/DTO |
| Using `@JsonIgnore` for all relations | API fields vanish unexpectedly | Finite DTO graph |
| Returning `Page<Entity>` | Lazy/N+1 per row | `Page<Projection>` |
| Binding `@RequestBody Entity` | Mass assignment | Request DTO/command |
| Using one DTO for every role | Excess field exposure | DTO per use case/role |
| Serializing entities in logs | N+1, cycles, PII leak | Safe `toString()`/structured logging |
| Publishing entities over a broker | Unstable payload | Immutable event DTO |
| DTO mapper touching proxies arbitrarily | N+1 or lazy failures | Fetch plan before mapping |
| Fetching multiple collections at once | Cartesian rows/bag exception | Multiple queries/projection |

## 56. Read Endpoint Design Process

**Step 1 — Define the contract.** Which fields does the client need? Which roles can view them? Is pagination required?

**Step 2 — Design the response DTO.** Include only permitted fields; avoid unbounded nested associations.

**Step 3 — Choose data access.** Projection if only columns are needed; `EntityGraph`/fetch query if domain entities and associations are needed.

**Step 4 — Define the transaction.** Load and map DTOs inside the service transaction, avoiding lazy access in controllers/serializers.

**Step 5 — Inspect SQL.** Check query count, joins, indexes, pagination, and N+1.

**Step 6 — Check security.** Tenant/ownership/field-level authorization and sensitive data.

**Step 7 — Check JSON.** Contract, nullability, cycles, payload size, and enum/time/number formats.

**Step 8 — Test with OSIV off.** The endpoint must return a complete DTO without needing an open `Session` during Jackson serialization.

## 57. Write Endpoint Design Process

**Step 1 — Create a request DTO** containing only fields the client is allowed to submit.

**Step 2 — Validate inputs** at Bean Validation and business layers.

**Step 3 — Load the managed entity** inside the current transaction using an authorization-checked ID.

**Step 4 — Invoke domain methods** rather than binding raw JSON onto the entity.

**Step 5 — Check invariants** such as tenant, ownership, version, status transitions, and uniqueness.

**Step 6 — Flush/commit** and handle constraint/concurrency errors per contract.

**Step 7 — Map response DTO** if the endpoint returns a result.

Do not reuse response entities as inputs for subsequent requests expecting every field to be writable.

## 58. Decision Diagram

```text
                   Does the API need to return persistence data?
                                |
                                v
                        Return entity directly?
                                |
                                v
                    Are there lazy associations / cycles /
                     internal or sensitive fields?
                           /             \
                         YES              NO
                          |                |
                          v                v
                   Response DTO       Is the entity truly
                          |            the API contract?
                          |              /       \
                          |            NO         YES
                          |             |          |
                          |             v          v
                          |        DTO is still   Verify
                          |        a clear choice serializer,
                          |                       security & tests
                          v
                  Choose fetch strategy
                    /       |       \
                   v        v        v
               Projection EntityGraph JOIN FETCH
                   \        |        /
                    \       |       /
                     v      v      v
                Map DTO inside transaction
                            |
                            v
                   Transaction ends
                            |
                            v
                 Jackson serializes DTO
                            |
                            v
              Contract/security/query-count tests
```

## 59. Summary

Returning Hibernate entities directly from APIs couples Jackson to persistence mappings and can cause traversal of the entire object graph. Getters accessing lazy associations can emit SQL during serialization, causing N+1 or throwing `LazyInitializationException` once the `Session` closes. Bidirectional relationships can trigger JSON cycles; internal fields, PII, tenant metadata, or privileged states can be exposed. Accepting JSON into entities also introduces mass assignment vulnerabilities where clients modify fields they should not be allowed to change.

The primary solution is separating **request DTOs**, **response DTOs**, and **entities**. Use DTO projections for scalar/list/report data; use `EntityGraph` or fetch joins when entities and associations are needed; map to DTOs inside the service transaction. The controller then returns a DTO for Jackson to serialize without needing a Hibernate `Session`. Batch fetching and query tuning can reduce N+1, but do not replace a response contract.

OSIV, Jackson Hibernate modules, and annotations like `@JsonIgnore` can be helpful in specific situations, yet do not solve authorization, fetch planning, API versioning, or field exposure on their own. Test with OSIV off, realistic relational data, query counts, JSON contracts, mass assignment, and tenant isolation.

**Principle to remember:** A Hibernate entity is a persistence model; an API response is a client contract. Choose what data is loaded and exposed inside the service, and return a finite DTO instead of letting the JSON serializer decide what the application queries and reveals.
