# Controlling ORM Entities and Lazy-Loaded Relations at the JSON Boundary

In Spring applications using JPA/Hibernate, entities model persistence and data lifecycle management, whereas JSON responses define the communication contract with clients. These two models serve different purposes. If a controller returns an entity directly, Jackson may invoke getters on lazy relations, causing Hibernate to issue extra SQL during serialization, triggering N+1 queries, throwing `LazyInitializationException`, or accidentally exposing internal data.

The reliable way to control this boundary is to design DTOs for requests and responses, decide which data to load in the repository/service, map entities to DTOs inside an intentional transaction, and let Jackson serialize the DTO. DTOs alone do not automatically make queries efficient; a mapper can still trigger lazy loading if it reads unfetched relations. Therefore, three parts must be coordinated: **fetch plan**, **transaction boundary**, and **JSON contract**.

This lesson explains how Jackson interacts with ORM entities and lazy relationships in Spring, data-fetching options, how to avoid N+1 queries and circular references, the role of the Hibernate Jackson module, and how to test both JSON output and query behavior.

## 1. ORM Entities and JSON Responses Solve Different Problems

JPA entities typically represent data managed by a persistence context:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    private String displayName;

    private String email;

    private String passwordHash;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<Order> orders = new ArrayList<>();

    // Getters and setters
}
```

An entity may contain:

- Relationships to other entities.
- Collections managed by Hibernate.
- Proxies representing unfetched associations.
- Fields for persistence, auditing, or optimistic locking.
- Getters that can hit the database via the persistence context.
- Internal data not intended for clients.

A JSON response needs a clear, stable structure containing only what the endpoint exposes. For example:

```json
{
  "id": 42,
  "displayName": "Nguyen An",
  "email": "an@example.com",
  "orderCount": 3
}
```

This response does not need to serialize all orders, password hashes, Hibernate state, or inverse relationships.

Returning entities directly allows changes in entity fields, getters, ORM mappings, or Jackson configuration to alter the JSON shape. Adding a JPA relationship can unexpectedly change responses even when no API contract change was intended.

## 2. What Happens When Jackson Serializes an Entity with Lazy Relations?

Jackson Databind typically reads properties via accessors/getters or configured field visibility. On a Hibernate entity, the getter of a lazy association can return a proxy or a persistent collection.

Example:

```java
Customer customer = customerRepository.findById(id)
    .orElseThrow();

return customer;
```

Controller returning the entity:

```java
@GetMapping("/customers/{id}")
public Customer getCustomer(@PathVariable Long id) {
    return customerService.findById(id);
}
```

When Spring MVC writes the response, Jackson begins reading properties. If the serializer accesses `customer.getOrders()`, Hibernate may need to run SQL to load the collection.

Possible execution flow:

```text
Controller returns Customer entity
          │
          ▼
Spring MVC selects HttpMessageConverter
          │
          ▼
Jackson reads getters / properties
          │
          ▼
customer.getOrders()
          │
          ▼
Hibernate checks persistent collection
          │
          ├── Initialized: uses in-memory data
          │
          └── Uninitialized: must query database
                         │
                         ▼
                  SELECT orders ...
          │
          ▼
Jackson continues serializing each Order
```

At that point, serialization is no longer a pure in-memory object-to-JSON conversion. It can trigger database queries, depend on session state, and alter endpoint latency.

If the session is already closed, accessing an uninitialized proxy can throw `LazyInitializationException`. If the session remains open, queries can fire silently while the response is being written.

## 3. Lazy Loading Is Not a Bug; Loading Data at the Wrong Time Is

`FetchType.LAZY` lets the ORM defer loading an association until the application actually needs it. This is a useful mechanism to avoid loading the entire object graph every time.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

An `Order` can be loaded without loading the entire `Customer`. When a service only needs `order.getTotal()`, fetching `customer` would be wasteful.

Problems emerge when another layer touches the relationship unintentionally:

- Jackson serializes the entity and invokes getters.
- Logging calls `toString()` containing associations.
- A debugger expands collections while the session is open.
- An entity-to-DTO mapper reads unneeded relationships.
- Templates or JSON views access properties during rendering.

Consequently, lazy loading should be triggered intentionally in the application layer where queries and transactions are visible. Response serialization must never dictate which database queries run.

## 4. N+1 Queries When Serializing Collections

Suppose an endpoint returns a list of 50 customers, each with a lazy relationship to orders.

Initial query:

```sql
SELECT c.id, c.display_name, c.email
FROM customers c;
```

Jackson then calls `getOrders()` for each customer. Hibernate may issue one query per customer:

```sql
SELECT o.*
FROM orders o
WHERE o.customer_id = ?;
```

Total query count can approach:

```text
1 query fetching customers
+ 50 queries fetching orders
= 51 queries
```

This is the N+1 query problem. The endpoint may appear fast with a single customer in local testing yet degrade severely when returning larger lists.

N+1 does not happen only during Jackson serialization. Entity-to-DTO mappers, service loops, or repeated getter calls can trigger it as well. Inspect the entire fetch path rather than looking only at the controller.

### 4.1. N+1 can be masked by Open Session in View

If the persistence context remains open while the response is written, lazy loading succeeds silently so the endpoint throws no error. That makes the problem harder to spot: the JSON is accurate while SQL query counts grow linearly with entity count.

Therefore, tests verifying only status 200 and JSON body are insufficient. For endpoints with lazy relationships, assert query counts or inspect executed SQL over multi-record datasets.

## 5. Using DTOs as the JSON Boundary

A DTO defines precisely what the API returns:

```java
public record CustomerResponse(
    Long id,
    String displayName,
    String email,
    int orderCount
) {}
```

Mapper:

```java
public CustomerResponse toResponse(Customer customer) {
    return new CustomerResponse(
        customer.getId(),
        customer.getDisplayName(),
        customer.getEmail(),
        customer.getOrders().size()
    );
}
```

DTOs control the JSON shape, yet the example above still calls `getOrders()`. If the collection was not fetched, mapping can trigger a lazy query. Across a list of many customers, this mapper can still cause N+1.

**DTOs separate the JSON contract from the entity, while the fetch plan determines the required queries.** Both must be designed together.

If an endpoint needs only the order count, retrieve the count via a dedicated query or projection instead of loading the entire collection just to call `size()`.

## 6. Mapping Entities to DTOs Inside an Intentional Transaction

A common Spring pattern:

```java
@Service
@RequiredArgsConstructor
public class CustomerService {

    private final CustomerRepository customerRepository;
    private final CustomerMapper customerMapper;

    @Transactional(readOnly = true)
    public CustomerResponse getCustomer(Long id) {
        Customer customer = customerRepository.findById(id)
            .orElseThrow(CustomerNotFoundException::new);

        return customerMapper.toResponse(customer);
    }
}
```

Controller returns only the DTO:

```java
@RestController
@RequiredArgsConstructor
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService service;

    @GetMapping("/{id}")
    public CustomerResponse getCustomer(@PathVariable Long id) {
        return service.getCustomer(id);
    }
}
```

Mapping occurs inside the service transaction. Once the service returns the DTO, the transaction ends; Jackson serializes the DTO without touching lazy entity associations.

However, this is safe only when the mapper accesses data that was actually fetched. If the mapper needs `customer.getOrders()` while the repository did not fetch orders, lazy queries still fire inside the transaction. Transactions keep lazy access valid, yet they do not prevent N+1 queries.

Define exactly what data the response needs and build the matching fetch plan.

## 7. Specifying Fetch Plans with EntityGraph

Spring Data JPA supports `@EntityGraph` to declare which associations to fetch for a repository method.

Example:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @EntityGraph(attributePaths = {"orders"})
    Optional<Customer> findWithOrdersById(Long id);
}
```

Service:

```java
@Transactional(readOnly = true)
public CustomerResponse getCustomer(Long id) {
    Customer customer = customerRepository
        .findWithOrdersById(id)
        .orElseThrow(CustomerNotFoundException::new);

    return customerMapper.toResponse(customer);
}
```

`EntityGraph` makes fetch needs explicit at the query boundary. How Hibernate executes it depends on mappings, providers, and queries. Inspect the generated SQL to see whether associations are fetched via joins or secondary queries.

You can use named entity graphs when fetch plans are shared:

```java
@NamedEntityGraph(
    name = "Customer.withOrders",
    attributeNodes = @NamedAttributeNode("orders")
)
@Entity
public class Customer {
    // ...
}
```

and reference the graph in repositories as configured.

Avoid putting every relationship into a default entity graph. Each endpoint should load only what it needs; overly broad graphs cause wide joins, duplicate rows, and higher memory usage.

## 8. Using JOIN FETCH When Query Control Is Needed

JPQL `JOIN FETCH` loads associations alongside the root entity:

```java
@Query("""
    select distinct c
    from Customer c
    left join fetch c.orders
    where c.id = :id
    """)
Optional<Customer> findWithOrders(@Param("id") Long id);
```

When you need one customer along with its orders, a fetch join avoids extra queries when the mapper reads the collection.

Keep in mind:

- `left join fetch` retains the root entity even when the collection is empty.
- `distinct` may be needed to deduplicate root entities in object results.
- Joining collections multiplies SQL rows by the number of elements.
- Fetch-joining multiple collections simultaneously can create a Cartesian product or hit limits such as multiple-bag fetch errors depending on mappings/providers.
- Fetch-joining collections together with pagination may behave unexpectedly or force Hibernate to paginate in memory depending on version/configuration.

Use fetch joins intentionally and verify the SQL, row counts, and execution plans.

## 9. Be Careful When Paginating with Lazy Collections

Endpoints frequently return paginated customer lists:

```java
Page<Customer> page = customerRepository.findAll(pageable);
```

Adding a fetch join on the `orders` collection to a paginated query can cause the database to paginate across joined rows rather than customer roots. A customer with multiple orders inflates row counts and skews page results.

Common solutions:

1. Paginate customers first, then fetch required data for that page's IDs.
2. Use batch fetching to reduce query counts when reading associations.
3. Use projection queries selecting only the fields needed for the response.
4. Use separate queries for aggregates such as order counts.
5. Avoid loading large collections when an endpoint needs only summaries.

Two-step example:

```java
Page<Customer> page = customerRepository.findAll(pageable);

List<Long> ids = page.getContent().stream()
    .map(Customer::getId)
    .toList();

Map<Long, List<OrderSummary>> ordersByCustomer =
    orderRepository.findSummariesByCustomerIds(ids);
```

The mapper then combines the customer page with the batch-loaded order summaries, preserving the page's original customer ordering when assembling results.

## 10. Projections Query Only the Data Needed by the Response

If an endpoint needs only a few fields, loading full entity graphs is unnecessary.

Interface projection:

```java
public interface CustomerSummary {
    Long getId();
    String getDisplayName();
    String getEmail();
}
```

Repository:

```java
Page<CustomerSummary> findAllProjectedBy(Pageable pageable);
```

Or a DTO projection using a JPQL constructor expression:

```java
@Query("""
    select new com.example.api.CustomerResponse(
        c.id,
        c.displayName,
        c.email,
        count(o.id)
    )
    from Customer c
    left join c.orders o
    where c.id = :id
    group by c.id, c.displayName, c.email
    """)
Optional<CustomerResponse> findCustomerResponse(@Param("id") Long id);
```

Projections reduce fetched data and avoid unnecessary association proxies. With DTO projections, the query returns response data directly, eliminating entity mapping for simple read endpoints.

Not every projection is automatically optimal. Nested projections or getters touching associations can still trigger extra queries depending on how Spring Data/Hibernate implements them. Inspect SQL and prefer flat projections when precise query control is needed.

## 11. Batch Fetching Reduces N+1, Not the Need for a Fetch Plan

If an application needs to lazy-load the same association for multiple entities, batch fetching groups multiple IDs into fewer queries.

Configure per association:

```java
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<Order> orders;
```

Or via the corresponding Hibernate property in application properties:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

When multiple collections/proxies are accessed, Hibernate can load them in batches instead of one query per entity.

Batch size is a tunable parameter depending on database and driver. Batch fetching does not guarantee a single query, nor does it mean every association should be loaded. It mitigates certain lazy-loading patterns, yet DTOs and fetch plans remain necessary.

## 12. Jackson Can Trigger Queries Through Getters

One reason not to return entities is that Jackson property access is not obvious from reading controller code.

Example:

```java
public class Customer {

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<Order> orders;

    public List<Order> getOrders() {
        return orders;
    }
}
```

Seeing the getter, Jackson treats `orders` as a property to serialize. Calling that getter causes Hibernate to initialize the collection if the session is still open.

Even though application code never calls `getOrders()`, the serializer can call it. Consequently, you cannot prove an endpoint executes no extra SQL merely by reading controller/service code.

DTOs solve the contract issue. Fetch plans and SQL tests solve the query issue.

## 13. Bidirectional References Can Cause Recursive Serialization

Entity relationships are often bidirectional:

```java
@Entity
public class Customer {

    @OneToMany(mappedBy = "customer")
    private List<Order> orders;
}

@Entity
public class Order {

    @ManyToOne
    private Customer customer;
}
```

Object graph path:

```text
Customer
  └── orders[]
        └── customer
              └── orders[]
                    └── customer
                          ...
```

If Jackson serializes every getter, it traverses the cycle until hitting nesting/recursion limits or duplicating huge amounts of data.

Annotations exist to handle reference cycles:

- `@JsonManagedReference` and `@JsonBackReference`.
- `@JsonIdentityInfo`.
- `@JsonIgnore`.

Example:

```java
public class Customer {

    @JsonManagedReference
    private List<Order> orders;
}

public class Order {

    @JsonBackReference
    private Customer customer;
}
```

These annotations can help in certain JSON models, yet they still couple wire behavior to persistence entities. They do not fix lazy loading, N+1 queries, sensitive field exposure, or API drift when entities evolve.

DTOs are usually clearer: `CustomerResponse` holds a list of `OrderSummary`, while `OrderSummary` does not link back to the entire customer.

## 14. @JsonIgnore Is Not an Overall API Strategy

You can mark an association to skip serialization:

```java
@JsonIgnore
@OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
private List<Order> orders;
```

This stops Jackson from touching the association in responses. However:

- The property is hidden from JSON on every endpoint using that mapper/annotation.
- Another endpoint needing `orders` cannot cleanly re-enable it while returning the entity.
- Jackson annotations couple the entity to the serialization library.
- Other internal fields can still be serialized.
- Other relations can still lazy-load or form reference cycles.

`@JsonIgnore` can serve as a compatibility workaround in legacy code or for a specific internal field, yet it does not replace DTOs as the API boundary.

## 15. What Does the Hibernate Jackson Module Do?

Jackson provides Hibernate integration modules, usually under `jackson-datatype-hibernate*`. Artifact and module class names vary by Hibernate version—for example, Hibernate 6 pairs with its matching module and `Hibernate6Module`.

The module helps Jackson understand Hibernate proxies and persistent collections, avoiding certain issues when introspecting ORM objects. Features can:

- Preserve or handle persistent collections appropriately.
- Represent identifiers of uninitialized proxies in certain setups.
- Control whether lazy loading is forced.
- Define handling when a proxy points to a nonexistent entity.

Example registering the module in a mapper configuration:

```java
@Bean
ObjectMapper objectMapper(Jackson2ObjectMapperBuilder builder) {
    return builder
        .modulesToInstall(new Hibernate6Module())
        .build();
}
```

This example targets a compatible Hibernate 6 stack. For Hibernate 5 or Hibernate 7, use the artifact/module matching that major version. If Spring Boot already manages the mapper, integrate via the application's configuration mechanism to avoid creating a second `ObjectMapper` with conflicting behavior.

The Hibernate module is an adapter for Hibernate types; it neither designs JSON contracts nor prevents unintended queries on its own.

## 16. Avoid Enabling FORCE_LAZY_LOADING Arbitrarily

One frequently noticed feature is `FORCE_LAZY_LOADING`. When enabled, the module can instruct Hibernate to initialize lazy proxies/collections during serialization.

While that may seem to avoid uninitialized proxy errors, it can make problems worse:

- Jackson ends up driving database access.
- N+1 queries happen while writing the response.
- Payloads can balloon unexpectedly.
- Response latency scales with association count.
- Deep relationships can pull in many layers of data.
- Transaction/session boundaries become unpredictable.

If an endpoint genuinely needs an association, fetch it in the repository/service and map it into a DTO. If it does not, never let the serializer force-load it.

Some Hibernate module settings serialize only the identifier of an uninitialized proxy instead of the full object or null. That is also a wire-format decision: consumers must know whether a property is a full object or an identifier. Never toggle that feature without updating contract tests.

## 17. Open Session in View and Post-Transaction Serialization

In web applications, Open Session in View (OSIV) can keep the persistence context open for the duration of the HTTP request. Even after the service transaction completes, Jackson can still access lazy associations and trigger SQL while serializing the response.

A common flow:

```text
HTTP request
    │
    ▼
OSIV opens persistence context
    │
    ▼
Controller calls service
    │
    ▼
Service transaction loads Customer
    │
    ▼
Service returns entity
    │
    ▼
Transaction ends
    │
    ▼
Jackson serializes entity
    │
    ▼
Lazy getter fires extra SQL via OSIV
    │
    ▼
HTTP response
```

OSIV reduces `LazyInitializationException` occurrences, yet it moves query execution into a stage that is harder to observe. Endpoints can inadvertently query the database inside the serializer.

You can disable OSIV explicitly:

```properties
spring.jpa.open-in-view=false
```

Once disabled, code returning entities with uninitialized lazy associations fails if Jackson reads them after the persistence context closes. That failure exposes unclear fetch boundaries.

Disabling OSIV alone does not fix endpoints. You must move DTO mapping inside transactions and fetch required data before returning. In some applications OSIV may remain enabled by architectural choice; even so, never rely on it to define API fetch plans.

## 18. Do Not Let DTO Mappers Trigger N+1 Accidentally

Using MapStruct or manual mappers does not automatically prevent lazy loading.

Example:

```java
@Mapper(componentModel = "spring")
public interface CustomerMapper {

    CustomerResponse toResponse(Customer customer);
}
```

If the mapping includes `orders`, the generated code still invokes the corresponding getter. If the lazy collection was not fetched, Hibernate can issue queries.

With MapStruct, define only needed mappings and use endpoint-specific DTOs. One mapper can declare multiple methods:

```java
@Mapper(componentModel = "spring")
public interface CustomerMapper {

    @Mapping(target = "orderCount", ignore = true)
    CustomerSummary toSummary(Customer customer);

    @Mapping(target = "orders", source = "orders")
    CustomerDetail toDetail(Customer customer);
}
```

Summary and detail services should each use their own fetch plan. Never reuse a detail mapper for list endpoints that need only a few fields.

If a mapper calls `orders.size()`, remember that `size()` on a persistent collection can trigger a query or initialize the collection depending on mapping/provider. When only a count is needed, a `count(o)` query is usually better.

## 19. Designing Responses by Endpoint Needs

Not every endpoint needs the same object graph.

| Endpoint | Data Needed | Suitable Fetch Strategy |
|---|---|---|
| `GET /customers` | id, name, email | Projection or DTO query |
| `GET /customers/{id}` | customer details | Entity/DTO query matching fields |
| `GET /customers/{id}/orders` | paginated order list | Dedicated query on `Order` |
| `GET /customers/{id}/summary` | customer and order count | Aggregate query or projection |
| `GET /orders/{id}` | order and brief customer info | Required to-one fetch or DTO query |

A summary endpoint should not load all orders just to return an order count. A list endpoint should not serialize every relationship simply for the convenience of reusing an entity. Separating response models by purpose controls both JSON shape and SQL.

## 20. Complete Example: Detail Endpoint with an Explicit Fetch Plan

Entities:

```java
@Entity
public class Customer {

    @Id
    private Long id;

    private String displayName;

    private String email;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<Order> orders = new ArrayList<>();

    // Getters and setters
}

@Entity
public class Order {

    @Id
    private Long id;

    private BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    // Getters and setters
}
```

DTOs:

```java
public record OrderSummary(
    Long id,
    BigDecimal total
) {}

public record CustomerDetailResponse(
    Long id,
    String displayName,
    String email,
    List<OrderSummary> orders
) {}
```

Repository:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @EntityGraph(attributePaths = "orders")
    Optional<Customer> findDetailById(Long id);
}
```

Mapper:

```java
@Component
public class CustomerMapper {

    public CustomerDetailResponse toDetail(Customer customer) {
        List<OrderSummary> orders = customer.getOrders().stream()
            .map(order -> new OrderSummary(
                order.getId(),
                order.getTotal()
            ))
            .toList();

        return new CustomerDetailResponse(
            customer.getId(),
            customer.getDisplayName(),
            customer.getEmail(),
            orders
        );
    }
}
```

Service:

```java
@Service
@RequiredArgsConstructor
public class CustomerService {

    private final CustomerRepository repository;
    private final CustomerMapper mapper;

    @Transactional(readOnly = true)
    public CustomerDetailResponse getDetail(Long id) {
        Customer customer = repository.findDetailById(id)
            .orElseThrow(CustomerNotFoundException::new);

        return mapper.toDetail(customer);
    }
}
```

Controller:

```java
@RestController
@RequiredArgsConstructor
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerService service;

    @GetMapping("/{id}")
    public CustomerDetailResponse getDetail(@PathVariable Long id) {
        return service.getDetail(id);
    }
}
```

With this structure:

1. The repository declares which associations to load for the detail endpoint.
2. The service holds the transaction during reading and mapping.
3. The mapper builds only the defined DTO.
4. The controller returns the DTO, never the entity.
5. Jackson serializes the DTO without walking Hibernate's object graph.

Still verify the generated SQL: `@EntityGraph` can execute differently depending on provider and query. If the collection can grow very large, a detail response may need pagination or a dedicated endpoint rather than loading everything.

## 21. Request JSON Should Not Bind Directly to Entities Either

The problem is not limited to responses. If a controller receives JSON and binds directly to an entity, clients can submit unintended properties:

```java
@PostMapping("/customers")
public Customer create(@RequestBody Customer customer) {
    return customerRepository.save(customer);
}
```

The payload could include `id`, `role`, `passwordHash`, moderation state, or relationships to other entities. Direct binding risks mass assignment and couples the persistence model to client inputs.

Use an allowlist request DTO:

```java
public record CreateCustomerRequest(
    @NotBlank String displayName,
    @Email String email
) {}
```

The service constructs the entity and controls server-managed fields:

```java
@Transactional
public CustomerResponse create(CreateCustomerRequest request) {
    Customer customer = new Customer();
    customer.setDisplayName(request.displayName());
    customer.setEmail(request.email());

    Customer saved = customerRepository.save(customer);

    return mapper.toSummary(saved);
}
```

Request DTOs and response DTOs can differ. This keeps clear authority over what clients can send and what the server publishes.

## 22. Do Not Use toString() or Entity Logging to Inspect Responses

Entities may have `toString()` generated by Lombok or written manually. If `toString()` touches bidirectional relationships, logging can:

- Cause infinite recursion.
- Trigger lazy loading.
- Write out sensitive data.
- Produce huge log entries.
- Slow down requests during debugging.

With Lombok, be cautious with `@Data` on entities because it generates getters, setters, `equals`/`hashCode`, and `toString`. Generated methods can interact poorly with proxies and associations.

Exclude associations from `toString`, `equals`, and `hashCode` per entity design. Even better, log identifiers and necessary metadata instead of dumping entire entity graphs.

Do not call `mapper.writeValueAsString(entity)` merely for debugging if doing so invokes getters and SQL. Log DTOs or selected scalar fields.

## 23. How to Test Both JSON and Query Counts Together

An endpoint can return valid JSON while issuing far too many queries. Verify both dimensions.

### 23.1. Test the JSON contract

Use Spring MVC tests or `MockMvc` to verify public properties:

```java
@Test
void returnsCustomerSummaryWithoutInternalFields() throws Exception {
    mockMvc.perform(get("/customers/42"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(42))
        .andExpect(jsonPath("$.displayName").value("Nguyen An"))
        .andExpect(jsonPath("$.passwordHash").doesNotExist());
}
```

Tests should verify required fields, forbidden fields, and collection/nested DTO structures per contract.

### 23.2. Test query counts

You can use Hibernate statistics in integration tests when enabled for tests:

```java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.clear();

CustomerDetailResponse response = customerService.getDetail(42L);

long queryCount = statistics.getPrepareStatementCount();

assertEquals(expectedQueryCount, queryCount);
```

This is a conceptual example. Real tests must account for setup/cleanup queries, flush/clear the persistence context, and avoid counting fixture setup queries in the assertion.

You can also use a datasource proxy or SQL instrumentation to count queries and inspect SQL statements. Importantly, test with multiple customers/orders, because N+1 issues rarely show up with a single record.

### 23.3. Verify lazy collections are initialized when a mapper needs them

In integration tests, `Hibernate.isInitialized(...)` lets you observe proxy/collection state:

```java
assertTrue(Hibernate.isInitialized(customer.getOrders()));
```

Checking initialization alone does not prove queries are optimal; it only confirms the fetch plan loaded the association before mapping. You still need to inspect query counts and SQL.

## 24. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| `LazyInitializationException` when returning JSON | Jackson touches association after session closes | Map to DTO inside transaction and fetch needed data |
| 200 response yet query count scales with entities | OSIV keeps session open while Jackson lazy-loads | Measure SQL, use DTOs and explicit fetch plans |
| N+1 inside mapper | Mapper reads lazy collection per entity | `EntityGraph`, batch fetching, projections, or batch queries |
| JSON contains proxies or strange fields | Entity/proxy serialized directly | Return DTOs and use Hibernate module only for legacy needs |
| Infinite JSON or deep nesting | Bidirectional relations form cycles | DTOs without back-references or controlled graphs |
| Response changes after adding a JPA relation | Entity shape dictates JSON | Separate public DTO contracts |
| List endpoint loads thousands of child records | Serializing entire collections | Projections, summaries, or dedicated paginated endpoints |
| Disabling OSIV breaks endpoints | Mapping still relies on lazy associations outside transactions | Fetch in service and map before transaction ends |
| Enabling `FORCE_LAZY_LOADING` slows responses | Serializer drives relation loading | Disable forcing; define fetch plans in repository/service |
| MapStruct still causes N+1 | Generated mapper calls lazy getters | Design endpoint-specific DTO methods and fetch matching associations |
| `@JsonIgnore` hides fields needed by another endpoint | Entity annotations apply globally | Separate DTOs per response |
| Logging entities generates SQL | `toString()` touches associations | Log IDs/scalars or small DTOs |

## 25. Workflow for Designing Endpoints with ORM Relations

When building a Spring/JPA endpoint returning JSON:

1. Determine the exact fields and nested data the client needs.
2. Create a response DTO suited to the endpoint.
3. Identify which associations must be loaded to populate the DTO.
4. Choose queries, `EntityGraph`, fetch joins, projections, or batch fetching.
5. Keep entity loading and mapping inside an intentional transaction.
6. Never let Jackson serialize entities/proxies directly.
7. Check whether large collections need pagination or summaries.
8. Audit bidirectional relations and sensitive fields.
9. Establish an explicit OSIV policy.
10. Register the Hibernate Jackson module only when needed for compatibility; never enable `FORCE_LAZY_LOADING` arbitrarily.
11. Test JSON contracts with `MockMvc` or contract tests.
12. Test SQL query counts on multi-record datasets.
13. Test after the persistence context closes to ensure response DTOs have no lingering entity dependencies.
14. Monitor queries, latency, and payload sizes under realistic workloads.

## 26. Comprehensive Practice Exercise

Build a customer API with `Customer` and `Order` in a one-to-many relationship.

Entities:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    private String displayName;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<Order> orders = new ArrayList<>();
}

@Entity
public class Order {
    @Id
    private Long id;

    private BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;
}
```

Tasks:

1. Create an endpoint returning the `Customer` entity directly and inspect the JSON.
2. Observe which getter triggers Hibernate to load `orders`.
3. Add multiple customers to observe N+1 queries.
4. Create `CustomerSummary` and `CustomerDetailResponse`.
5. Build an entity-to-DTO mapper reading only required fields.
6. Use `@EntityGraph` or a fetch join for the detail endpoint.
7. Create a projection query for the list endpoint.
8. Use a dedicated count query when a response needs only the order count.
9. Move mapping into a `@Transactional(readOnly = true)` service.
10. Return the DTO from the controller and confirm serialization succeeds after the transaction finishes.
11. Try disabling OSIV and confirm the DTO endpoints still succeed.
12. Toggle the Hibernate Jackson module on a legacy endpoint to observe proxy behavior.
13. Avoid enabling `FORCE_LAZY_LOADING` unless proven necessary.
14. Check `Customer`–`Order` reference cycles.
15. Write `MockMvc` tests verifying permitted JSON fields and omitted internal fields.
16. Write integration tests counting SQL statements across multiple customers and orders.
17. Test pagination and verify queries do not misapply collection fetch joins.
18. Compare query count, latency, and payload size before and after introducing DTOs and fetch plans.

The exercise is complete when JSON responses have a stable structure, contain only permitted data, have no lazy-proxy dependencies after transactions close, and query counts do not grow unexpectedly with entity counts.

## 27. Key Principles to Remember

- JPA entities are persistence models; DTOs are JSON communication models.
- Jackson can invoke getters and trigger lazy loading while serializing entities.
- Lazy loading is a valid mechanism; queries firing outside fetch boundaries are what become hard to control.
- Returning entities directly risks N+1 queries, `LazyInitializationException`, circular references, and leaking internal fields.
- DTOs control JSON shape, yet mappers can still trigger lazy queries when reading unfetched associations.
- Load required data using `EntityGraph`, fetch joins, projections, or batch fetching per endpoint.
- Map entities to DTOs inside an intentional transaction; then let the controller return the DTO.
- Be cautious with collection fetch joins combined with pagination or multiple simultaneous collections.
- OSIV can allow Jackson to issue SQL while writing responses; never use it as a substitute for fetch plans.
- The Hibernate Jackson module handles proxies/collections, yet it does not replace DTOs or query optimization.
- Avoid `FORCE_LAZY_LOADING` unless you want serializers driving database access.
- `@JsonIgnore`, `@JsonManagedReference`, and `@JsonIdentityInfo` address specific JSON issues, yet they do not replace separate API models.
- Request DTOs prevent clients from binding administrative fields directly onto entities.
- Test both the JSON contract and SQL query counts; a correct response can still execute N+1 queries.
- Large collections require pagination, summaries, or dedicated endpoints.
- Logging and `toString()` can also trigger lazy loading; log only necessary fields.

Let repositories/services decide which data is loaded, let DTOs decide which data is published, and let Jackson serialize only finalized structures. When these three boundaries stay crisp, lazy-loaded ORM relations no longer dictate API latency or JSON shape silently.
