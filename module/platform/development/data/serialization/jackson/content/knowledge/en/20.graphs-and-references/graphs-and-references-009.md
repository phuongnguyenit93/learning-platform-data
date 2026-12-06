# Evaluating ORM Objects with Lazy-Loaded Data and Closed Resources

When Jackson serializes a JPA/Hibernate entity, it does not merely read fields already resident in the object. Typically, Jackson invokes getters to obtain property values. If a getter returns a Hibernate proxy or a lazy-loaded collection, serialization can trigger SQL queries. If the persistence context is already closed, accessing lazy data can fail with `LazyInitializationException`. If a property represents a resource such as `Blob`, `Clob`, `InputStream`, or a stream obtained from JDBC, reading it after the resource has closed can also fail or yield an incomplete payload.

Therefore, serializing ORM entities should be viewed as a boundary between persistence and the API. The application must decide which data is loaded, when it is loaded, which data is allowed to be exposed, and which resources remain valid while Jackson reads them. The safe approach is usually fetching data according to an explicit fetch plan and mapping to DTOs within a transaction; Jackson then serializes the DTO afterward without touching the persistence context.

## 1. Why is an ORM entity not like a regular Java object?

A Hibernate entity can hold attributes that have not yet been loaded from the database. Hibernate uses proxies and collection wrappers to defer querying until the application actually accesses the data.

Entity example:

```java
@Entity
public class Order {
    @Id
    private Long id;

    private String orderNumber;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();

    // getters/setters
}
```

When querying `Order`, Hibernate may load `id` and `orderNumber` first without loading `customer` or `items`. Instead, it holds a proxy or a persistent collection that knows how to load the data when needed.

Conceptual state:

```text
Order entity
  |
  +-- id, orderNumber       already in memory
  +-- customer              proxy, possibly uninitialized
  +-- items                 PersistentCollection, possibly uninitialized
```

This avoids forcing the application to load every entity relationship immediately upon querying. However, it also means the entity may require an open `Session` or `EntityManager` to complete reading data.

## 2. Jackson can trigger lazy loading during serialization

Jackson typically introspects properties and calls getters to fetch values. When a getter returns a lazy association, subsequent reading of values can trigger Hibernate.

Example:

```java
Order order = orderRepository.findById(orderId).orElseThrow();

String json = objectMapper.writeValueAsString(order);
```

If the mapper sees `getCustomer()` and `getItems()`, it may access both properties during serialization. With uninitialized associations and an open session, Hibernate can issue SQL statements to load them.

This produces several consequences:

- Serialization can execute database queries without the caller of the mapper realizing it.
- A deep object graph can pull in many queries.
- Large collections may be loaded in full simply because an API returns an entity.
- Bidirectional relationships can create reference cycles as Jackson traverses from parent to child and back to parent.
- If the session is closed, the getter can throw `LazyInitializationException`.

Jackson does not know on its own which associations are needed by the API. It simply sees properties serializable under its configuration. Fetch plans and output contracts must be decided by the application.

## 3. Session, persistence context, and detached state

In JPA, `EntityManager` manages the persistence context. In Hibernate, `Session` is the corresponding unit of work. An entity managed within a persistence context can use lazy loading when associations have not yet been fetched.

When an entity leaves the persistence context, it becomes detached. Fields already loaded can still be read like ordinary Java objects. However, uninitialized lazy associations no longer have an environment to execute queries.

A common flow in web applications:

```text
Controller calls service
       |
       v
Service opens transaction / persistence context
       |
       v
Repository loads entity and partial relationships
       |
       v
Service returns entity outward
       |
       v
Transaction / persistence context ends
       |
       v
Jackson serializes response
       |
       v
Getter touches unloaded lazy association
       |
       v
LazyInitializationException
```

Not every transaction completion immediately closes the session: some applications use Open Session in View or a wider-scoped persistence context. Still, you should not rely on the session happening to stay open for the API to work. The service contract should ensure data needed for serialization is prepared before the entity leaves the persistence layer.

## 4. What is LazyInitializationException?

`LazyInitializationException` is a common Hibernate error thrown when the application attempts to access lazy data without a valid open session/persistence context to load it.

Example:

```java
Order order;

try (Session session = sessionFactory.openSession()) {
    order = session.find(Order.class, orderId);
}

// Session is closed. If items were not loaded, access may fail.
int itemCount = order.getItems().size();
```

If `items` was initialized within the session, `size()` works because the data is already in memory. If not, Hibernate needs the session to execute SQL and throws an error.

During Jackson serialization, the stack trace may point to the entity's getter or collection wrapper. That does not mean Jackson broke the entity; Jackson is simply the first component to touch the lazy property after the persistence context closed.

## 5. Why can Open Session in View mask the problem?

Some web applications keep the `EntityManager`/Hibernate session open throughout the entire request lifecycle, including the response-rendering phase. This pattern is commonly called Open Session in View (OSIV).

When OSIV is active, Jackson can access lazy associations after the service transaction has finished while Hibernate still has a session to fetch data. Consequently, the endpoint may not throw `LazyInitializationException`, yet SQL queries still fire during response serialization.

Risks:

- Database queries are hidden inside the JSON-writing phase.
- A single endpoint can generate N+1 queries.
- Connections/sessions may be held open longer than expected.
- Payloads inadvertently expand whenever a new getter or annotation is added.
- Performance becomes dependent on how Jackson accesses properties.

OSIV can be an architectural decision for an application, but it should not be used as a default fix for entity serialization. Even when the session stays open, APIs still need explicit fetch plans and DTOs to control query counts and exposed data.

## 6. N+1 queries as Jackson traverses lazy relationships

Suppose an endpoint returns a list of 50 orders. The initial query fetches 50 `Order` records, while each order's `customer` is not yet loaded. As Jackson serializes each order and calls `getCustomer()`, Hibernate may run an additional query per order.

```text
1 query: load 50 Orders
50 queries: load Customer for each Order
-----------------------------------------
51 queries total (illustrative model)
```

If each order also has `items`, `product`, or other relationships, the query count grows further. This is the N+1 query problem.

N+1 can happen even if the endpoint never calls a repository in a loop. Jackson calling getters can trigger queries too. That is why SQL should be inspected during serialization—or better yet, never let entity serialization drive the fetch plan.

## 7. Preferred approach: map entities to DTOs inside the transaction

A DTO (Data Transfer Object) contains only the data the API needs to emit. The service queries entities, loads needed relationships, and maps them to DTOs while the persistence context is open.

DTO example:

```java
public record OrderItemDto(
        Long productId,
        String productName,
        int quantity
) {
}

public record OrderDto(
        Long id,
        String orderNumber,
        String customerName,
        List<OrderItemDto> items
) {
}
```

Service performing mapping inside the transaction:

```java
@Service
public class OrderQueryService {
    private final OrderRepository orderRepository;

    public OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    public OrderDto getOrder(Long orderId) {
        Order order = orderRepository.findDetailedById(orderId)
                .orElseThrow(() -> new EntityNotFoundException("Order not found"));

        List<OrderItemDto> items = order.getItems().stream()
                .map(item -> new OrderItemDto(
                        item.getProduct().getId(),
                        item.getProduct().getName(),
                        item.getQuantity()
                ))
                .toList();

        return new OrderDto(
                order.getId(),
                order.getOrderNumber(),
                order.getCustomer().getName(),
                items
        );
    }
}
```

Controller returns only the DTO:

```java
@GetMapping("/orders/{id}")
public OrderDto getOrder(@PathVariable Long id) {
    return orderQueryService.getOrder(id);
}
```

Jackson now serializes `OrderDto`, without calling getters on Hibernate entities. The DTO holds values already extracted inside the transaction, so the response lifecycle does not depend on the ORM session.

Mapping DTOs inside a transaction does not automatically eliminate N+1. Fetch plans still need to be designed so getters invoked in the mapper do not issue one query per entity.

## 8. Loading exact data with fetch joins

With JPQL, you can use `JOIN FETCH` to load required associations in the same query:

```java
@Query("""
       select o
       from Order o
       join fetch o.customer
       left join fetch o.items i
       left join fetch i.product
       where o.id = :id
       """)
Optional<Order> findDetailedById(@Param("id") Long id);
```

This query loads the customer, items, and each item's product when fetching the order. The service can map the needed values to DTOs within the transaction.

Notes when using fetch joins:

- Collection fetch joins can multiply SQL rows by collection element count; Hibernate merges results into the entity graph.
- Avoid fetch-joining multiple collections in parallel if it causes a large Cartesian product or hits Hibernate bag limitations.
- Collection fetch joins combined with pagination can cause unintended behavior or force Hibernate to paginate in memory depending on version/configuration. For large lists, paginate root entities first and then fetch required associations via an appropriate strategy.
- Fetch only relationships needed for the current use case; do not load the entire object graph just to avoid lazy exceptions.

For a single order, fetch-joining one collection is usually straightforward to control. For a paginated list of orders, a two-step approach works well: query page IDs/roots first, then query required associations for that ID set.

## 9. Using JPA EntityGraph

JPA `EntityGraph` describes which associations to load for a query. With Spring Data JPA, you can declare:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @EntityGraph(attributePaths = {"customer", "items", "items.product"})
    @Query("select o from Order o where o.id = :id")
    Optional<Order> findDetailedById(@Param("id") Long id);
}
```

`EntityGraph` separates the fetch plan from the JPQL query and clearly expresses needed relationships. The provider may execute it via joins or additional queries depending on mappings and implementation. Observe actual SQL to know the query count rather than assuming `EntityGraph` always issues exactly one SQL statement.

`EntityGraph` should also be tied to a specific use case. A graph for a detail screen differs from a graph for a list screen. Avoid creating one giant graph shared across all endpoints.

## 10. Batch fetching and other options

If all associations cannot be loaded in one fetch join, Hibernate can group lazy loads into batches. You can configure `@BatchSize` or batch fetch size in Hibernate settings:

```java
@BatchSize(size = 25)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderItem> items;
```

Batch fetching can reduce query counts compared to N+1, but it does not replace defining the data the API needs. If serializing an entity graph without control, Jackson can still touch more associations than expected.

Common fetch options:

| Mechanism | Purpose | Notes |
|---|---|---|
| `JOIN FETCH` | Loads associations within query | Watch out for row multiplication and pagination |
| `@EntityGraph` | Declares fetch plan per use case | Inspect provider-executed SQL |
| `@BatchSize` / batch fetch | Groups multiple lazy loads into batches | Reduces N+1 but still fires queries on access |
| DTO projection | Queries only columns to emit | Reduces unnecessary entities/proxies and mapping |
| Explicit initialization | Explicitly initializes associations in session | Can cause N+1 or over-fetching |

## 11. DTO projections to avoid creating unnecessary entity graphs

If an endpoint only needs a few fields, you can query directly into a DTO instead of loading entities and converting them:

```java
public record OrderSummaryDto(
        Long id,
        String orderNumber,
        String customerName
) {
}
```

JPQL constructor projection:

```java
@Query("""
       select new com.example.api.OrderSummaryDto(
           o.id,
           o.orderNumber,
           c.name
       )
       from Order o
       join o.customer c
       where o.status = :status
       """)
List<OrderSummaryDto> findSummaries(@Param("status") OrderStatus status);
```

The query returns DTOs already containing the needed data. There is no need to instantiate `Order` entities and `customer` proxies just for Jackson to read three fields. For list screens or reports, projections are usually efficient and easy to control.

## 12. Using the Jackson Hibernate module when entity serialization is genuinely required

Jackson provides integration modules for Hibernate to recognize proxies and persistent collections. Choose the artifact matching your major Hibernate version—such as Hibernate 5, 6, or 7. Exact module/package names depend on the corresponding version; do not register a Hibernate 5 module in a Hibernate 6 application just because both use Jackson.

Example with Hibernate 6:

```java
import com.fasterxml.jackson.datatype.hibernate6.Hibernate6Module;
import com.fasterxml.jackson.databind.ObjectMapper;

Hibernate6Module hibernateModule = new Hibernate6Module();

ObjectMapper mapper = new ObjectMapper()
        .registerModule(hibernateModule);
```

For Hibernate 5 or 7, use the matching module and a version compatible with the project's Hibernate/Jackson versions. Let a BOM manage Jackson artifacts across the same version line.

The Hibernate module helps Jackson handle Hibernate proxies and collections according to the module's features. It can avoid directly serializing internal proxy properties or explicitly control behavior for uninitialized associations.

However, the module does not replace fetch plans, DTOs, or API contracts. It does not decide which associations should be loaded for a use case, nor does it make every object graph safe to emit.

### 12.1. Do not force lazy loading during serialization

An option that should usually be considered is keeping `FORCE_LAZY_LOADING` disabled:

```java
Hibernate6Module hibernateModule = new Hibernate6Module();
hibernateModule.disable(Hibernate6Module.Feature.FORCE_LAZY_LOADING);
```

When lazy loading is not forced, the module avoids actively initializing unloaded proxies/collections just because Jackson is serializing. The exact representation of an uninitialized association depends on other features, proxy/collection types, and the module version. It may be null or an identifier representation if the corresponding feature is enabled; check the output of the exact version in use.

If `FORCE_LAZY_LOADING` is enabled, Jackson can cause Hibernate to query the database during serialization. This can recreate N+1 queries, load oversized graphs, or still fail if the session has closed. Enable it only when the application intentionally allows lazy access during serialization and has transactions, queries, and payloads under control.

### 12.2. Serializing only identifiers of uninitialized proxies

Some Hibernate modules have the `SERIALIZE_IDENTIFIER_FOR_LAZY_NOT_LOADED_OBJECTS` feature. When enabled, an uninitialized proxy can be represented as an object containing only its identifier rather than forcing the entity to load:

```java
hibernateModule.enable(
        Hibernate6Module.Feature.SERIALIZE_IDENTIFIER_FOR_LAZY_NOT_LOADED_OBJECTS
);
```

The exact JSON shape depends on identifier-wrapping configuration and the module's ability to determine the ID property name. This is not a substitute for DTOs: an API might receive an ID-only object when consumers expect full data. Use it only if the contract explicitly defines unloaded associations as represented by identifiers.

### 12.3. Hibernate module features must be chosen intentionally

Module versions may offer features such as:

- `FORCE_LAZY_LOADING`: whether to force initialization of unloaded proxies/collections.
- `SERIALIZE_IDENTIFIER_FOR_LAZY_NOT_LOADED_OBJECTS`: represent unloaded proxies by identifier.
- `REPLACE_PERSISTENT_COLLECTIONS`: replace persistent collections with standard Java collections in some cases.
- `USE_TRANSIENT_ANNOTATION`: handle `@Transient` per module rules.
- `REQUIRE_EXPLICIT_LAZY_LOADING_MARKER`: control recognition of certain lazy collections by metadata.

Feature names and behaviors can differ across major versions. Consult the Javadoc for the exact module/version used by your project. Do not turn on all features from online snippets without understanding the output and API impact.

## 13. @JsonIgnore can prevent Jackson from entering an association

If an association must not be emitted in the API, it can be excluded from serialization:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JsonIgnore
private Customer customer;
```

Or place `@JsonIgnore` on the getter according to how Jackson detects properties. This can stop Jackson from accessing that property and avoid lazy initialization along that serialization path.

However, `@JsonIgnore` is a JSON policy on the entity. It does not replace DTOs when each endpoint needs a different set of fields. Also, consider the annotation's impact on deserialization if the entity is used as an input model. For public APIs, dedicated DTOs are usually clearer than placing endpoint-specific annotations on persistence entities.

Do not apply `@JsonIgnore` mechanically to every bidirectional relationship without defining the contract. Use DTOs to produce cycle-free response structures emitting only genuinely needed fields.

## 14. Reference cycles in entity graphs

Common bidirectional relationship in ORM:

```java
@Entity
public class Order {
    @OneToMany(mappedBy = "order")
    private List<OrderItem> items;
}

@Entity
public class OrderItem {
    @ManyToOne
    private Order order;
}
```

If Jackson serializes `Order`, it traverses into `items`, then from each `OrderItem` into `order`, and back to the `items` list. This can create an infinite loop or a `JsonMappingException` regarding self-references.

Jackson has `@JsonManagedReference` and `@JsonBackReference` for some parent-child relationship models:

```java
public class Order {
    @JsonManagedReference
    private List<OrderItem> items;
}

public class OrderItem {
    @JsonBackReference
    private Order order;
}
```

`@JsonManagedReference` marks the side serialized from parent to child; `@JsonBackReference` marks the reverse side not serialized as a regular property. These annotations can solve some circular references, but they do not address lazy loading, N+1 queries, or unintended exposure of persistence data.

`@JsonIdentityInfo` is another option when the contract wants to express object identity and ID references. However, it changes the JSON shape and consumers must understand identity rules. For standard REST APIs, flat DTOs or well-structured nested DTOs are usually easier to consume.

## 15. Lazy LOBs and closed JDBC resources

Entity associations are not the only things that can be lazy-loaded. Some mappings use lazy basic attributes or large objects (LOBs), such as `Blob`, `Clob`, `byte[]`, large `String`, or provider-managed wrapper types.

Example:

```java
@Entity
public class Document {
    @Id
    private Long id;

    private String fileName;

    @Lob
    @Basic(fetch = FetchType.LAZY)
    private Blob content;
}
```

A `Blob` can depend on a JDBC connection or resource managed by the provider. If Jackson calls the getter after the session/connection has closed, reading the content can fail. If the serializer tries to turn a `Blob` or wrapper into an unintended JSON structure, the output can also be inappropriate.

Note that `FetchType.LAZY` on a basic attribute is a JPA hint/request; the ability to defer loading basic fields such as LOBs depends on the provider and configuration, and Hibernate typically requires bytecode enhancement to lazy-load basic attributes effectively. Verify the actual mapping rather than assuming the annotation guarantees the field is unloaded.

Similar resources requiring care:

- `Blob` and `Clob`.
- `InputStream` or `Reader` obtained from JDBC/LOB.
- Streams from files or object storage.
- Transaction-dependent cursors/iterators.
- Lazy basic fields that the provider loads only upon access.

Never pass resource handles directly into DTOs or let Jackson decide how to serialize them. Decide whether the API needs metadata, byte/string content, or a dedicated file-download endpoint.

## 16. Converting LOBs to DTOs while resources are open

If content is small and bounded, you can read the data inside the transaction/resource scope and convert it into an independent Java type:

```java
@Transactional(readOnly = true)
public DocumentDto getDocument(Long id) throws SQLException, IOException {
    Document document = documentRepository.findById(id)
            .orElseThrow();

    Blob blob = document.getContent();
    byte[] content;

    try (InputStream input = blob.getBinaryStream()) {
        content = input.readAllBytes();
    }

    return new DocumentDto(
            document.getId(),
            document.getFileName(),
            content
    );
}
```

DTO:

```java
public record DocumentDto(
        Long id,
        String fileName,
        byte[] content
) {
}
```

Jackson can serialize `byte[]` according to Databind's binary rules (usually as a Base64 string in JSON). Clearly decide whether the API wants Base64 inside JSON or a file-download endpoint with `application/octet-stream`.

Do not use `readAllBytes()` for unbounded LOBs or very large files because it allocates a huge byte array on the heap. For large data, stream the content directly to the HTTP response or object storage while the transaction/connection and source stream remain open, with explicit resource management. A separate download endpoint is usually preferable to embedding large files in JSON.

## 17. Do not serialize Stream or JDBC resources after closing

A design flaw is creating a DTO containing an `InputStream` and returning that DTO outside the transaction:

```java
public record UnsafeDocumentDto(
        Long id,
        InputStream content
) {
}
```

If the stream is obtained from a `Blob` inside the transaction yet only read by Jackson after the transaction ends, the stream may already be closed or the connection invalid. Even if the stream stays open, letting the serializer consume the stream couples I/O lifecycle to the moment Jackson writes the response.

Better:

- For small data: read into `byte[]` or `String` inside the resource scope and return a DTO.
- For large data: use an intentional streaming endpoint where the transaction and resources stay open throughout copying, then close cleanly.
- For metadata: return only ID, filename, content type, size, and a separate download URL; do not return resource handles.

Never retain `ResultSet`, `Blob`, `Clob`, `InputStream`, or JDBC connections in a response object awaiting serialization.

## 18. Checking lazy state before access

When diagnosing or implementing specialized logic, Hibernate provides `Hibernate.isInitialized(...)` to check whether a proxy/collection is initialized:

```java
if (Hibernate.isInitialized(order.getItems())) {
    int count = order.getItems().size();
}
```

JPA provides `PersistenceUnitUtil.isLoaded(...)` to check load state per entity/attribute:

```java
PersistenceUnitUtil util = entityManagerFactory
        .getPersistenceUnitUtil();

boolean itemsLoaded = util.isLoaded(order, "items");
```

These checks are useful for diagnostics or deliberate processing flows. They do not load data themselves and do not replace fetch plans. If code only serializes a property when loaded, responses may vary depending on how the entity was queried, leading to an unstable API.

Do not call `Hibernate.initialize(...)` on every association merely to avoid exceptions:

```java
Hibernate.initialize(order.getItems());
```

This call requires an open session and can load the entire collection. If iterated over many orders, it can create N+1 queries. Initialize explicitly only when data volume and scope are controlled; fetch joins, `EntityGraph`, or DTO projections usually express intent better.

## 19. Inspecting SQL generated during serialization

To uncover hidden lazy loading, observe SQL statements and query counts during an actual request or integration test.

Common inspection methods:

- Enable Hibernate SQL logging in dev/test environments.
- Enable Hibernate statistics to observe prepared statement counts and entity/collection fetches.
- Use a datasource proxy or APM to record queries per request.
- Write integration tests asserting query counts for endpoints returning entity lists.
- Capture query logs before and after changing DTOs/fetch plans.

A test can separate two phases:

1. Call the service to obtain the DTO inside a transaction.
2. Serialize the DTO after the transaction has ended.

If DTO serialization still triggers ORM queries, the DTO may be holding entities/proxies or streams instead of independent values. DTOs should contain scalars, DTO collections, or data structures already materialized per the contract.

## 20. Common errors and resolutions

| Symptom | Common cause | Resolution |
|---|---|---|
| `LazyInitializationException` while writing JSON | Jackson calls lazy getter after session closes | Fetch data and map DTO inside transaction |
| Unusually slow serialization | Getters trigger many queries | Inspect SQL, use fetch plans/projections |
| N+1 queries | Serializing each entity initializes associations individually | Fetch join, `EntityGraph`, batch fetching, or DTO query |
| JSON contains excessive data | Jackson traverses deep into the entity graph | Allowlist DTO fields per endpoint |
| Serialization loop | Bidirectional parent/child relationship | DTO, managed/back references, or identity per contract |
| Proxy written as strange object | Jackson not handling Hibernate proxy properly | Use DTOs or compatible Hibernate module |
| Unloaded association becomes null/ID | Hibernate module configured not to force lazy loading | Define output contract; load needed data before serializing |
| Error reading LOB | `Blob`/`Clob`/stream tied to closed connection | Materialize bounded data or stream within resource scope |
| Output varies with OSIV/session | Lazy property loaded depending on serialization timing | Do not rely on OSIV; control fetch plan and DTOs |

## 21. Workflow for designing responses with lazy-loaded ORM data

When an endpoint must return data from entities with lazy associations, follow these steps:

1. Determine the exact fields belonging to the endpoint's JSON contract.
2. Check which fields are loaded scalars, proxies, persistent collections, lazy basic fields, or LOBs.
3. Choose a fetch plan for the use case: DTO projection, fetch join, `EntityGraph`, or batch fetch.
4. Load and map data to DTOs while the transaction/persistence context is open.
5. Never put entities, proxies, `PersistentCollection`, `Blob`, `Clob`, or JDBC-backed streams into response DTOs.
6. If large files are needed, use a dedicated streaming endpoint with clear transaction/resource lifecycles.
7. Serialize the DTO after the persistence context may have closed.
8. Observe SQL/query counts to ensure serialization triggers no ORM queries.
9. Test empty associations, unrequested associations, closed sessions, and closed LOBs.

If the system has a reason to serialize entities directly, explicitly define the compatible Hibernate module, lazy-loading features, circular references, fetch plans, and output for uninitialized associations. Test with the exact Hibernate/Jackson versions and do not treat the module as a substitute for API design.

## 22. Summary notes

ORM entities can contain proxies, persistent collections, and lazy attributes that can only be loaded while the persistence context is open. Jackson invokes getters during serialization, so it can trigger SQL, cause N+1 queries, or throw `LazyInitializationException` when entities are detached. OSIV can hide the exception while still letting queries fire during response writing.

Prefer querying with explicit fetch plans and mapping to DTOs inside transactions. Use fetch joins, `EntityGraph`, DTO projections, or batch fetching suited to the use case; inspect actual SQL. The Jackson Hibernate module can assist with proxies/collections, but requires choosing the right major version and features and does not replace DTOs or API data governance.

For LOBs and JDBC resources, never let Jackson read `Blob`, `Clob`, `InputStream`, or cursors after the connection/session closes. Materialize small data within the resource scope, stream large data via dedicated endpoints, and do not place resource handles into objects awaiting serialization.