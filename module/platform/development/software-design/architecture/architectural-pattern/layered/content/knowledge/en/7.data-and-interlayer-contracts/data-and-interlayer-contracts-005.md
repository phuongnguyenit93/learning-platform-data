# Preventing ORM entities and lazy-loading state from leaking to the presentation layer

In the module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** (Learning how to organize software using layered architecture), this lesson focuses on the data contract between the persistence layer and the presentation layer. We use an order lookup API to examine why ORM entities should not be returned directly as JSON, how lazy loading can cause errors or unexpected queries, and how to design appropriate DTOs.

An ORM entity describes how the application stores and links data. A response DTO describes the data the client is permitted to receive. Both models may share some similar fields, yet they serve different purposes. When an entity is used as the response, the database structure unintentionally becomes the API contract; changing relationships or fetch strategies can alter endpoint behavior.

## 1. ORM entities and DTOs have different responsibilities

ORM (Object-Relational Mapping) maps Java objects to database tables and relationships. With JPA/Hibernate, an entity can contain primary keys, associations to other entities, state managed by a persistence context, and properties loaded on demand.

A DTO (Data Transfer Object) is a data type used to exchange data across a boundary. In this lesson, a response DTO represents data returned to the client over HTTP. It should contain only the information required for the use case and API contract.

| Criterion | ORM Entity | Response DTO |
|---|---|---|
| Purpose | Represents data managed and persisted by the ORM | Represents data allowed to be returned to the client |
| Relationships | May hold associations to other entities | Typically contains simple values, lists of DTOs, or needed IDs |
| Lifecycle | May be tied to a persistence context and transaction | Independent of the ORM session once created |
| Structure | Reflects the storage model and relationships | Reflects the endpoint's needs |
| Change | May change when schema or mapping changes | Should change based on API versioning and needs |
| Data | May hold internal information and persistence-related properties | Contains only fields intentionally exposed |

For example, `OrderEntity` may hold associations to `CustomerEntity`, `OrderLineEntity`, shipping address, and internal processing fields. An order listing page might only need the order ID, creation date, status, and total amount. Returning the entire entity for a listing page sends redundant data and couples the endpoint to ORM relationships.

Nor does a DTO have to be a single shared type across every layer. Request DTOs belong to the API input contract; command/input models belong to the use case contract; entities belong to persistence; response DTOs belong to the output contract. A small application may reuse types when purposes truly coincide, but one class should not represent everything by default.

## 2. Why does returning ORM entities directly to the interface easily cause bugs?

### 2.1. Exposing storage structure and unnecessary data

Suppose a controller returns an entity:

```java
@GetMapping("/{id}")
public OrderEntity getOrder(@PathVariable UUID id) {
    return orderRepository.findById(id).orElseThrow();
}
```

Jackson typically uses getters to serialize objects into JSON. If the entity has fields such as `internalNote`, `paymentProviderPayload`, `createdBy`, or an association to the customer, those fields can be exposed unintentionally without restrictive configuration.

This creates several risks:

- Clients receive internal information the endpoint did not intend to provide.
- Changing JPA relationships can change the JSON structure.
- Clients depend on entity field names and structure, making persistence refactoring harder.
- A read endpoint may accidentally expose personal information or sensitive data.
- When clients send back a modified entity, the server might inadvertently allow updates to fields users are not authorized to modify.

Response DTOs force the development team to explicitly choose which fields are exposed. Separate request DTOs also prevent binding JSON directly into entities and reduce mass assignment risks.

### 2.2. Lazy loading can trigger queries during serialization

Lazy loading is a mechanism that defers loading an association until the application actually accesses it. For instance, when loading an order, Hibernate may not have loaded the line items list or the associated customer yet. The entity holds a proxy or collection wrapper representing unloaded data.

A simple mapping might look like this:

```java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY)
    private CustomerEntity customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines = new ArrayList<>();

    private BigDecimal total;
}
```

When the controller returns `OrderEntity`, serialization may invoke `getCustomer()`, `getLines()`, and related getters. If the persistence context is still open, Hibernate may fire queries to load the associations. If the persistence context has closed, accessing an unloaded association can throw a `LazyInitializationException`.

As a result, an endpoint might work in development but fail when the transaction ends before serialization, or succeed while issuing many unexpected queries when the session stays open.

### 2.3. Circular references between entities

Bidirectional relationships often form cycles:

- `OrderEntity` has a list of `OrderLineEntity`.
- Each `OrderLineEntity` has an `order` property pointing back to `OrderEntity`.

When Jackson serializes the order, it can traverse from the order to the line item and back to the order, looping continuously. The outcome can be a cycle detection error, overly deep JSON, or a massive payload.

Annotations like `@JsonManagedReference`, `@JsonBackReference`, and `@JsonIgnore` can alter serialization behavior, but they do not solve the architectural boundary between entities and the API. Nor do they prevent all lazy-loading queries or eliminate the API contract's dependency on entity structure.

### 2.4. N+1 queries and unpredictable performance

Suppose an endpoint returns 50 orders, each with a lazy customer. As the serializer accesses the customer name for each order, the ORM may run one query to fetch the orders list plus many queries to fetch each customer. This is a form of the N+1 query problem.

The situation worsens when each order has a list of order lines and each line has a product. An operation that looks like it simply returns JSON can generate dozens or hundreds of queries.

### 2.5. API depending on ORM session state

If an endpoint only works when the ORM session stays open during Jackson serialization, the API contract is coupled to the persistence context lifecycle. Changing transaction configuration, switching to asynchronous processing, or changing web deployment can break the endpoint.

The API should return data deliberately prepared before leaving the application boundary. Clients should not depend on proxies, sessions, or how the ORM loads associations.

## 3. How does lazy loading work?

In JPA, fetch type specifies whether an association is loaded eagerly or lazily:

- `FetchType.LAZY`: the association is loaded when accessed, subject to the provider's capabilities and implementation.
- `FetchType.EAGER`: the provider must supply the association as required by the mapping, though this does not guarantee a single SQL query in all cases.

JPA defaults are typically `EAGER` for `@ManyToOne` and `@OneToOne`, whereas `@OneToMany` and `@ManyToMany` default to `LAZY`. Fetch behavior should be declared intentionally on relationships, especially when the application uses Hibernate. For to-one relationships, Hibernate can use proxies to support lazy loading; the exact behavior also depends on mappings and bytecode enhancement configuration.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private CustomerEntity customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLineEntity> lines;
```

When running:

```java
OrderEntity order = orderRepository.findById(id).orElseThrow();
```

The ORM may load only the order record. Upon accessing:

```java
String customerName = order.getCustomer().getDisplayName();
int lineCount = order.getLines().size();
```

Hibernate may fire additional queries to load the customer and order lines. If these queries occur within a transaction and are anticipated, that behavior can be valid. Problems arise when data access is triggered implicitly during serialization or repeated across many records.

Do not solve every problem by changing all relationships to `EAGER`. That can load excessive data in use cases that do not need it, produce complex joins, or still result in multiple queries depending on how the ORM executes them. Fetch plans should be decided per use case.

## 4. Building response DTOs before leaving the application boundary

A common approach is having the application service query the required data, map it to a DTO while the persistence context is still available, and return the DTO to the controller.

### Response DTO

```java
public record OrderDetailResponse(
    UUID id,
    String status,
    String customerName,
    BigDecimal total,
    List<OrderLineResponse> lines
) {}

public record OrderLineResponse(
    UUID productId,
    String productName,
    int quantity,
    BigDecimal unitPrice,
    BigDecimal subtotal
) {}
```

The DTO does not contain `CustomerEntity`, `OrderLineEntity`, or Hibernate proxies. It holds the values needed by the interface.

### Explicitly querying required data

`@EntityGraph` can be used to specify associations to load for a use case:

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    @EntityGraph(attributePaths = {
        "customer",
        "lines",
        "lines.product"
    })
    @Query("select distinct o from OrderEntity o where o.id = :id")
    Optional<OrderEntity> findDetailById(@Param("id") UUID id);
}
```

This query requests customer data, order lines, and each line's product according to the fetch plan for the detail page. How the provider generates SQL may vary; inspect the actual queries when optimizing.

### Mapping inside the application service

```java
@Service
@RequiredArgsConstructor
public class GetOrderDetailService {
    private final SpringDataOrderRepository orderRepository;

    @Transactional(readOnly = true)
    public OrderDetailResponse handle(UUID orderId) {
        var order = orderRepository.findDetailById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        var lines = order.getLines().stream()
            .map(line -> new OrderLineResponse(
                line.getProduct().getId(),
                line.getProduct().getName(),
                line.getQuantity(),
                line.getUnitPrice(),
                line.getSubtotal()
            ))
            .toList();

        return new OrderDetailResponse(
            order.getId(),
            order.getStatus().name(),
            order.getCustomer().getDisplayName(),
            order.getTotal(),
            lines
        );
    }
}
```

The controller receives a complete DTO:

```java
@RestController
@RequestMapping("/api/orders")
@RequiredArgsConstructor
public class OrderQueryController {
    private final GetOrderDetailService getOrderDetail;

    @GetMapping("/{id}")
    public OrderDetailResponse get(@PathVariable UUID id) {
        return getOrderDetail.handle(id);
    }
}
```

Once the service returns, the response no longer depends on entities or the ORM session. Jackson merely serializes the DTO fields. `@Transactional(readOnly = true)` indicates a read use case; it does not automatically ensure associations are loaded. Fetch plans and mapping must still be explicit.

The entity and repository types in the example are illustrative. Actual field names, mapping strategies, and transaction management will depend on the real application's structure.

## 5. Using projections for listing screens

Listing pages typically need only a small subset of data. There is no need to load the entire entity and its associations only to discard most fields when building a DTO.

Spring Data JPA supports projections to query only the needed columns:

```java
public interface OrderSummaryView {
    UUID getId();
    OrderStatus getStatus();
    String getCustomerName();
    BigDecimal getTotal();
}
```

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    @Query("""
        select o.id as id,
               o.status as status,
               c.displayName as customerName,
               o.total as total
        from OrderEntity o
        join o.customer c
        where c.id = :customerId
        order by o.createdAt desc
        """)
    Page<OrderSummaryView> findSummaries(
        @Param("customerId") UUID customerId,
        Pageable pageable
    );
}
```

The application can convert the projection into a stable response DTO:

```java
public record OrderSummaryResponse(
    UUID id,
    String status,
    String customerName,
    BigDecimal total
) {}
```

```java
@Transactional(readOnly = true)
public Page<OrderSummaryResponse> listOrders(
        UUID customerId, Pageable pageable) {
    return repository.findSummaries(customerId, pageable)
        .map(row -> new OrderSummaryResponse(
            row.getId(),
            row.getStatus().name(),
            row.getCustomerName(),
            row.getTotal()
        ));
}
```

Projections fit read queries needing few fields, especially paginated lists. They avoid loading an entire object graph and reduce the chance of triggering lazy loading during serialization. If the API needs aggregated data or complex calculations, JPQL constructor projections, native queries, or a dedicated read model can be used.

When paginating, watch out for collection fetch joins. Joining collections can multiply rows, breaking pagination accuracy or forcing the ORM to paginate in memory. For listing pages, projections or two-step queries are usually easier to control.

## 6. Why shouldn't you enable EAGER or Open Session in View to mask the problem?

### Don't switch every relationship to EAGER

If every association is `EAGER`, each use case can load data it does not need. This increases query overhead, memory usage, and SQL complexity. An endpoint needing only the order ID might pull in customer, order lines, products, and addresses.

Select data according to use case needs using entity graphs, fetch joins, projections, or dedicated queries. `EAGER` is not a general cure for lazy loading errors.

### Understanding Open Session in View (OSIV) properly

In web applications, Open Session in View keeps the persistence context open throughout request processing, potentially including view rendering or response serialization. This can allow lazy associations to continue loading after the application service finishes its transaction.

However, it also allows queries to fire during the presentation stage. Controllers or serializers do not clearly see when the database is accessed; N+1 queries become harder to detect. Keeping sessions open longer also makes transaction boundaries and data loading timing less predictable.

OSIV can be disabled in Spring Boot via configuration:

```properties
spring.jpa.open-in-view=false
```

When disabled, the application must ensure the application service loads sufficient data and constructs DTOs within the appropriate transaction boundary. This exposes places silently relying on lazy loading, encouraging more intentional fetch plan design. Exact settings should be verified against your Spring Boot version and application setup.

### Don't rely on Hibernate.initialize() for every case

`Hibernate.initialize(collection)` can load a collection while the session is open, but calling it per association is no substitute for query design. Looping over many orders and initializing each collection can still trigger N+1 queries. Prefer queries that explicitly describe the data needed.

## 7. Keeping the API contract independent of entities

DTOs help give the API a client-friendly structure that is less affected by persistence changes.

For example, an entity might store `firstName` and `lastName`, while the API only needs `customerDisplayName`. The entity might store an `OrderStatus` enum, while the API publishes stable, documented status codes. A public API might require an ISO 8601 `createdAt` field, even if the entity stores timestamps differently or includes extra auditing columns.

Principles for designing DTOs:

- Return only fields the client needs and is authorized to view.
- Do not include entities or ORM collection proxies in DTOs.
- Do not return deep object graphs dictated by ORM relationships.
- Use simple types, enums, or public data types with clear semantics.
- Name fields in the language of the API rather than database column or association names.
- Clearly define nullability, date/time formats, currencies, and field meanings.
- Maintain compatibility when changing the API; consider versioning for breaking changes.
- Use separate DTOs per purpose when requests, responses, commands, and persistence have different lifecycles.

You do not need a separate DTO for every class if contracts genuinely match. The goal is maintaining meaningful boundaries, not inflating class count.

## 8. Do not bind requests directly to entities

The risk of returning entities outward has a reverse counterpart: receiving JSON and binding it directly into an entity.

Example to avoid:

```java
@PostMapping
public OrderEntity update(@RequestBody OrderEntity order) {
    return orderRepository.save(order);
}
```

Clients can send extra fields the endpoint never intended to allow changing, such as `status`, `total`, `customerId`, or `paymentReference`. If the entity is merged or saved directly, untrusted data can alter sensitive states or attributes.

Define request DTOs containing only fields the client is allowed to send:

```java
public record ChangeShippingAddressRequest(
    @NotBlank String recipientName,
    @NotBlank String street,
    @NotBlank String city,
    @NotBlank String postalCode
) {}
```

The use case receives the command and checks permissions, order state, and shipping address policies before updating the entity. The owner's ID should come from the authenticated context or be verified in the use case rather than trusting client-supplied values by default.

## 9. Common DTO mapping approaches

| Approach | When suitable | Notes |
|---|---|---|
| Manual mapping | Small DTOs, few fields, need clear visibility into exposed data | Easy to control but can become repetitive with many mappings |
| MapStruct | Many DTOs and repetitive mappings, compile-time code generation desired | Review mappings to avoid accidentally exposing fields |
| Spring Data projections | Read queries needing only a subset of fields | Optimizes queried data; map to API DTOs if a stable contract is needed |
| JPQL constructor projections | Need aggregated data or deliberate joins | Query explicitly describes output, though coupled to query structure |
| Dedicated read model | Complex read screens or read needs differing from write model | Adds synchronization and data management overhead |

With manual mapping, place conversion logic in the application service or a mapper invoked at the appropriate boundary. Avoid writing generic mappers using reflection to traverse all associations automatically, as this can trigger unintended lazy loading and make exposed data hard to control.

If using MapStruct, source and target fields can be declared explicitly. However, MapStruct does not solve fetch plans on its own. A mapper invoking getters on lazy associations can still cause Hibernate to fire queries or throw an exception if the session is closed.

## 10. Testing to detect entity leakage and lazy loading

Tests must verify the API contract and query behavior, not just that a controller method returns HTTP 200.

| Scope | What to verify |
|---|---|
| Controller/web test | JSON contains only expected DTO fields; no internal attributes or entity structure leaked |
| Application test | Use case constructs the right DTO and handles missing data cases |
| Repository integration test | Entity graphs, projections, and queries return all required data |
| Serialization test | DTO serializes after the transaction ends without an ORM session |
| Query/performance test | Query count does not grow linearly and unexpectedly with record count |

Example JSON test verifying exposed fields:

```java
@WebMvcTest(OrderQueryController.class)
class OrderQueryControllerTest {
    @Autowired MockMvc mvc;
    @MockBean GetOrderDetailService service;

    @Test
    void returnsOnlyTheOrderResponseContract() throws Exception {
        var response = new OrderDetailResponse(
            UUID.fromString("11111111-1111-1111-1111-111111111111"),
            "PAID",
            "Nguyen An",
            new BigDecimal("250000"),
            List.of()
        );

        given(service.handle(any())).willReturn(response);

        mvc.perform(get("/api/orders/11111111-1111-1111-1111-111111111111"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.customerName").value("Nguyen An"))
            .andExpect(jsonPath("$.total").value(250000))
            .andExpect(jsonPath("$.internalNote").doesNotExist())
            .andExpect(jsonPath("$.customer").doesNotExist());
    }
}
```

This test illustrates the JSON contract. For persistence tests, use an appropriate test database to verify associations are loaded and mappers do not emit unexpected queries. You can enable Hibernate statistics or log SQL in tests to observe query counts; avoid setting brittle hardcoded query thresholds if database/provider configurations change.

A useful test is calling the application service, receiving the DTO, ending the transaction, and then serializing the DTO. If serializing the DTO still requires an ORM session, the DTO may contain an entity, proxy, or persistence-coupled type.

## 11. Common mistakes and how to address them

**Returning an entity and adding `@JsonIgnore` on sensitive fields.** This may hide a few fields, yet the API still depends on entity structure and associations. Use response DTOs with an explicitly selected list of fields.

**Changing all relationships to `EAGER`.** This can cause many use cases to load redundant data and still does not guarantee a single query. Choose fetch plans per use case.

**Disabling OSIV while still mapping entities after the transaction.** When associations are unloaded, mappers can throw `LazyInitializationException`. Load sufficient data and map DTOs within the appropriate transaction, or use projections.

**Using a DTO that still holds an entity inside.** For example, `OrderResponse(CustomerEntity customer)` still leaks proxies and ORM boundaries outward. The DTO should hold `customerName`, `customerId`, or a `CustomerResponse` built from loaded data.

**Using automatic mappers across the entire object graph.** Mappers can traverse deep associations, causing N+1 queries or cycles. Configure mappings explicitly and limit depth.

**Using collection fetch joins on every paginated page.** Collection joins can duplicate rows and distort page limits. For listings, projections are usually better; for detail pages, fetch graphs can be a good option.

**Returning internal data for frontend convenience.** Every exposed field becomes part of the contract. Verify UI needs and access permissions before adding fields.

## 12. How to review a read endpoint

When reviewing an endpoint that returns data, ask:

1. Is the return type a controlled DTO or projection?
2. Does the DTO contain any entities, Hibernate proxies, or ORM collections?
3. Which fields does the client actually need, and is the user authorized to view them?
4. Which associations are accessed during mapping, and by what fetch plan are they loaded?
5. If OSIV is disabled or the transaction ends before serialization, does the endpoint still work?
6. Could queries trigger N+1 behavior as the number of records grows?
7. If entity relationships change, will the API contract change unintentionally?
8. Does the request bind directly to an entity and allow modifying sensitive fields?
9. Are there appropriate tests for JSON contracts, lazy loading, and query performance?

When the presentation layer receives only deliberately prepared DTOs, clients do not need to know how entities are stored or when associations are loaded. The persistence layer can change mappings and fetch strategies as needed, while the API contract retains stability and clear control over exposed data.
