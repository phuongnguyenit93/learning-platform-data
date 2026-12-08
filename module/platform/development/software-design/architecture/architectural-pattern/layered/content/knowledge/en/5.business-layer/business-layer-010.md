# Keeping Business Logic Independent of HTTP, ORM, and Table Structure; Not Forcing DDD

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Business Layer** chapter. The module teaches how to organize software using layered architecture, where each part has clear responsibilities and collaborates across intentional boundaries. The focus here is keeping business rules understandable and testable without being dictated by HTTP protocols, ORM libraries, or how data is split into tables.

Keeping business logic independent does not mean building a massive domain model, adopting full Domain-Driven Design (DDD), or stripping every library from the project. The practical goal is placing business decisions in the right spot so changes to APIs or databases do not automatically force changes to business rules.

## 1. What is the business layer responsible for?

The business layer expresses the rules and concepts that decide what the software must do in the problem domain. Examples in a sales system:

- An order cannot be confirmed without valid order lines.
- Ordered quantity must be greater than zero and not exceed allowed limits.
- Customers in a certain tier may qualify for a discount policy.
- A shipped order must not revert to awaiting confirmation.
- Total amount must be calculated using agreed rounding and currency rules.

These rules remain true whether users submit requests via REST, a command-line interface, a scheduled job, or a message consumer. They also do not change just because the development team migrates from PostgreSQL to another DBMS, renames tables, or replaces Hibernate with another data access approach.

In a layered architecture, responsibilities can be distinguished as follows:

| Part | Primary Responsibility | Example |
|---|---|---|
| Presentation | Receive and return data per external protocol | Spring MVC controller, HTTP request/response |
| Application | Orchestrate a use case and define transaction boundaries | Handle order placement request, invoke business logic, save outcome |
| Business/domain | Business rules, policies, and states | Calculate discounts, confirm orders |
| Data access/infrastructure | Read/write data and technical integrations | Spring Data JPA, JDBC, HTTP client |

In a small application, application and business may sit in the same package or a few service classes. The table above describes logical responsibilities; it does not prescribe how many packages, modules, or processes must exist.

A useful test is to ask: "If tomorrow we change the HTTP interface or storage mechanism, would this rule stay the same?" If the answer is yes, that rule usually belongs in the business part.

## 2. Independence from HTTP: protocols do not dictate rules

HTTP is a detail of how the system communicates with clients. Controllers should know about URLs, methods, headers, status codes, JSON formats, and translating errors into responses. The business layer should know about orders, customers, amounts, states, and policies.

For example, a request might have this structure:

```java
public record CreateOrderRequest(
        String customerId,
        List<OrderLineRequest> lines
) {}

public record OrderLineRequest(
        String productCode,
        int quantity
) {}
```

This is a DTO for the HTTP contract. It can change because the API needs to rename fields, support a new version, or add UI-only info. Business rules should not depend directly on this request class.

The controller converts protocol data into inputs the use case understands:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderService placeOrder;

    OrderController(PlaceOrderService placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        var command = new PlaceOrderCommand(
                request.customerId(),
                request.lines().stream()
                        .map(line -> new PlaceOrderLine(
                                line.productCode(),
                                line.quantity()))
                        .toList());

        var result = placeOrder.handle(command);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new OrderResponse(result.orderId()));
    }
}
```

This abbreviated example shows the controller converting data and choosing the HTTP response. The decision of whether the order can be placed resides in the use case and business logic. If the same action is invoked from a background job, that job can construct the same command type and call the same use case without simulating an HTTP request.

Signs that business logic is coupled to HTTP:

- Business classes accept `HttpServletRequest`, return `ResponseEntity`, or use HTTP status codes to decide outcomes.
- Order-placement rules are checked only via controller annotations or validation, allowing another call flow to bypass rules.
- Business exceptions directly extend or depend on Spring MVC exception types.
- Business models contain field names chosen solely for how clients send JSON.

Validation at the HTTP boundary is still necessary—for example, checking JSON types, required field presence, or string formats. Yet critical invariants such as positive quantity, requiring at least one order line, or whether current state allows confirmation must be protected where business rules execute. Boundary checks provide early, friendly feedback; business checks protect rules across all call paths.

Errors also need translation at the boundary. Business logic may represent situations like `OrderCannotBeConfirmed` or `InsufficientInventory`. The controller or an exception handler decides whether that maps to HTTP 409, 422, or another response per the API contract. Do not let the domain choose HTTP status codes.

## 3. Independence from ORM: business model is not a copy of persistence entity

An ORM like Hibernate/JPA maps Java objects to relational data. It provides annotations, relationships, fetch strategies, lifecycle callbacks, and change tracking. Those capabilities serve persistence; they are not necessarily the best way to express business rules.

A JPA entity might look like this:

```java
@Entity
@Table(name = "sales_order")
class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "customer_code", nullable = false)
    private String customerCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
    private List<OrderLineJpaEntity> lines = new ArrayList<>();

    protected OrderJpaEntity() {
        // Constructor for JPA
    }
}
```

This entity carries details needed for the ORM: table name, column names, relationships, and a constructor matching how the framework instantiates objects. Those details may change when the schema or storage strategy changes.

The business model can express the same concept using plain Java types:

```java
public final class Order {
    private final UUID id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(UUID id, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "Order must have at least one line");
        }
        this.id = id;
        this.lines = new ArrayList<>(lines);
        this.status = OrderStatus.DRAFT;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft orders can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public UUID id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }
}
```

The `Order` class focuses on states and behaviors with business meaning. It does not need to know the table name, which column is a foreign key, which strategy Hibernate uses to load collections, or how data is saved via SQL.

When the two models serve different purposes, an adapter or mapper at the persistence boundary converts between them. Example:

```java
@Repository
class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;
    private final OrderPersistenceMapper mapper;

    JpaOrderStore(
            SpringDataOrderRepository repository,
            OrderPersistenceMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(UUID id) {
        return repository.findById(id).map(mapper::toDomain);
    }
}
```

`OrderStore` is the contract callers use; `JpaOrderStore` is one implementation using Spring Data JPA. Where the interface sits depends on module organization and the application's dependency direction. In structures isolating business logic, interfaces usually live on the application or business side, while JPA adapters sit in infrastructure. In a simpler application, data-layer repositories can be used directly in application services while still keeping business rules free of JPA entity dependencies.

Not every project needs two model classes for every table. If an object is simple CRUD data without significant behavior or rules, and the API lifecycle closely mirrors the schema, using JPA entities in application services can be an acceptable choice. When doing so, recognize that ORM or schema changes may ripple more broadly.

Signs to consider separating models:

- Entities have so many ORM annotations and relationships that reading business rules becomes difficult.
- Renaming a column or changing table structure forces edits in places unrelated to rules.
- APIs accidentally return entities directly, exposing internal fields or lazy relationships.
- Creating a valid business object requires valid state, whereas the entity can be instantiated in an incomplete state.
- The same business logic is used by multiple adapters, such as a REST API and a message consumer.

Be mindful that calling getters on lazy relationships during conversion can trigger extra queries or fail when the session is closed. Mappers should operate on data already loaded appropriately for the use case; do not accidentally turn mapping into an uncontrolled chain of queries.

## 4. Independence from table structure: storage is a data representation

Relational models are designed around storage requirements such as primary keys, foreign keys, indexes, normalization, query performance, and data integrity. Business models are designed around domain concepts and rules. The two models may resemble each other, yet they do not have to be identical.

For example, the business may view a shipping address as a single value comprising street, ward, city, and postal code. The database might store the address in a separate table, as columns on the orders table, or inside a JSON structure. Choosing how to store it is a technical decision. The rule "a shipping address must have enough details for delivery" belongs to the business.

Storage changes that should not alter rules:

- Renaming tables or columns to align conventions.
- Splitting one large table into multiple tables or merging several tables.
- Adding indexes, foreign keys, or query-support columns.
- Changing a column from string to numeric or date type in the schema once adapted properly.
- Migrating from one relational database to another storage engine.

In practice, schema changes can still affect how data is queried, transactions, or synchronization. Independence does not mean avoiding updates to adapters, migrations, or integration tests. It means technical changes are handled in the persistence-owning layer, while business rules change only when business requirements change.

Likewise, do not turn the domain into a mechanical mirror of the relational schema. One table can be split into multiple objects serving different rules; conversely, one business concept can be persisted across multiple tables. The relationship between model and schema is a mapping decision, not a mandatory one-to-one correspondence.

## 5. DDD can be helpful, yet it is not a prerequisite for a business layer

Domain-Driven Design is a set of concepts and techniques helping teams understand a domain deeply, align language, and model complex rules. Common concepts include:

- **Ubiquitous language:** a shared language used by both domain experts and developers.
- **Entity:** an object with identity and lifecycle.
- **Value object:** an object defined by its values, usually immutable.
- **Aggregate:** a consistency boundary for a group of objects and their changes.
- **Domain service:** a place for business rules that do not naturally belong to a specific entity or value object.
- **Repository:** a contract for accessing and reconstituting business objects.

These techniques help when a domain has many rules, states, and exceptions; when multiple teams must share exact meanings; or when workflows change often while strict invariants must hold. DDD does not mean creating lots of classes, interfaces, and repositories for every table.

An application can still have an effective business layer without adopting full DDD. Choose an appropriate level:

| Situation | Potentially Suitable Organization |
|---|---|
| Small CRUD, few rules, simple data | Coordinating service with DTO/entity; check necessary rules |
| Moderate business logic, shared policies | Coordinating application service and plain Java business classes for policies |
| Complex business logic, many states and invariants | Behavior-rich domain model; selective entities, value objects, aggregates, and domain services |
| Multiple business domains or independent teams | Consider bounded contexts and clear module boundaries |

Do not introduce aggregates, domain events, or repository abstractions simply because an architecture book mentions them. Every added concept carries a cost: it must be understood, implemented, tested, and maintained. Use them only when they solve a real problem.

Conversely, not needing DDD does not mean letting business logic leak into controllers or repositories. An ordinary service class can still hold clear, well-named, independently testable business rules. What matters is separating business decisions from protocol and storage details to the appropriate degree.

## 6. Example: discount policy independent of Spring or JPA

Suppose a store applies the rule: member customers receive a 5% discount; orders totaling 500,000 VND or more receive an additional 2% discount. This is an illustrative example, not a universal policy for every system.

The policy can be written in plain Java:

```java
public enum CustomerType {
    REGULAR,
    MEMBER
}

public final class DiscountPolicy {
    private static final BigDecimal MEMBER_RATE =
            new BigDecimal("0.05");
    private static final BigDecimal LARGE_ORDER_RATE =
            new BigDecimal("0.02");
    private static final BigDecimal LARGE_ORDER_THRESHOLD =
            new BigDecimal("500000");

    public BigDecimal payableAmount(
            BigDecimal subtotal,
            CustomerType customerType) {

        Objects.requireNonNull(subtotal, "subtotal");
        Objects.requireNonNull(customerType, "customerType");

        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException(
                    "Order subtotal cannot be negative");
        }

        BigDecimal rate = BigDecimal.ZERO;

        if (customerType == CustomerType.MEMBER) {
            rate = rate.add(MEMBER_RATE);
        }

        if (subtotal.compareTo(LARGE_ORDER_THRESHOLD) >= 0) {
            rate = rate.add(LARGE_ORDER_RATE);
        }

        return subtotal
                .multiply(BigDecimal.ONE.subtract(rate))
                .setScale(0, RoundingMode.HALF_UP);
    }
}
```

This class accepts no HTTP requests, returns no HTTP responses, calls no repositories, and carries no JPA annotations. It takes business-meaningful inputs and returns a result per policy. The team can test it with JUnit without booting Spring or connecting to a database.

An application service can orchestrate using the policy:

```java
public final class CalculateQuoteService {
    private final DiscountPolicy discountPolicy;
    private final ProductCatalog productCatalog;

    public CalculateQuoteService(
            DiscountPolicy discountPolicy,
            ProductCatalog productCatalog) {
        this.discountPolicy = discountPolicy;
        this.productCatalog = productCatalog;
    }

    public QuoteResult calculate(QuoteCommand command) {
        var products = productCatalog.findAll(command.productCodes());

        BigDecimal subtotal = calculateSubtotal(
                command.lines(), products);

        BigDecimal payable = discountPolicy.payableAmount(
                subtotal, command.customerType());

        return new QuoteResult(subtotal, payable);
    }

    // Subtotal calculation omitted to focus on boundaries.
}
```

Here the application service gathers required data and invokes the policy. `ProductCatalog` can be an abstraction implemented by a data adapter. If the application has only one simple workflow, the policy and orchestration can live in a single service class; there is no need to split classes just to add extra layers.

An HTTP controller converts requests into `QuoteCommand`. A persistence adapter may load product prices via JPA. If tomorrow prices come from another service, the discount calculation stays intact as long as inputs retain the same meaning.

## 7. Testing boundaries and rules

Keeping business logic independent allows many tests to run quickly without infrastructure:

- **Business unit tests:** verify rules, invariants, boundary values, and valid states.
- **Application service tests:** verify orchestration, handling results from abstractions, and required step ordering.
- **Web-layer/contract tests:** verify JSON, validation, HTTP status codes, and how business errors translate into responses.
- **Adapter integration tests:** verify ORM mapping, queries, transactions, and migrations against an appropriate database.

Example unit test for the policy:

```java
class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void memberWithLargeOrderGetsBothDiscounts() {
        var payable = policy.payableAmount(
                new BigDecimal("600000"),
                CustomerType.MEMBER);

        assertEquals(new BigDecimal("558000"), payable);
    }

    @Test
    void regularCustomerBelowThresholdGetsNoDiscount() {
        var payable = policy.payableAmount(
                new BigDecimal("200000"),
                CustomerType.REGULAR);

        assertEquals(new BigDecimal("200000"), payable);
    }
}
```

The first test verifies stacked discounts in the example: 7% off 600,000 VND. The second checks a case ineligible for discounts. These tests do not depend on HTTP or databases, so they quickly catch rule regressions.

However, unit tests do not replace integration tests. A mapper might map customer types incorrectly; a repository might miss data in a query; a transaction might fail to roll back as expected. Those details must be tested separately at their proper boundaries.

## 8. Practices that easily make the business layer dependent

| Practice | Consequence | Appropriate Adjustment |
|---|---|---|
| Returning JPA entities directly from controllers | API becomes tied to schema and ORM relationships | Use response DTOs when API contract needs independence |
| Placing rules only in controllers | Other call flows can bypass rules | Protect invariants in business logic; controllers still check protocol input |
| Domain returning `ResponseEntity` or throwing HTTP errors | Business logic depends on Spring MVC | Use business outcomes/errors and translate in HTTP adapter |
| Domain carrying `@Entity`, `@Column` annotations on every field | Business model gets dominated by ORM | Separate persistence model when isolation benefits outweigh cost |
| Creating interfaces for every class even with no boundary to protect | Increases type count and navigation overhead | Create abstractions only when replacement, testing, or dependency direction requires it |
| Separating DTO, command, domain object, and entity even when identical | Increases mappers and risk of drift | Share models when semantics and lifecycles truly match |
| Putting all logic in one giant service | Hard to understand responsibilities and test | Split by meaningful policies or business behaviors |

Some framework dependencies in the application layer can be pragmatic choices. For example, using `@Transactional` on an application service in a Spring app defines the use case's transaction boundary. That does not force business rules inside to depend on Spring. If you need application logic to run across multiple runtimes, transaction management can be placed in a separate adapter; that decision should rest on real needs.

Similarly, using Jakarta Validation on DTOs or using a currency library does not automatically break architecture. Distinguish stable utility libraries from protocol or storage details leaking into business decisions.

## 9. How to decide the degree of separation

Before splitting a model or adding an abstraction, consider:

1. Would this rule still hold if HTTP were replaced by messages or background jobs?
2. Would this rule still hold if tables/columns were renamed or the ORM changed?
3. Do multiple call paths need to share the same rule?
4. Does the storage model require a different shape from how the business expresses concepts?
5. Does separation reduce coupling or contain change scope enough to justify mapper and test costs?
6. Does current complexity call for specific DDD techniques, or are a service class and a few plain Java objects sufficient?

If the application is mostly CRUD, start simple and add boundaries when real problems emerge. If there are complex rules, multiple call paths, or multiple data sources, protect business logic with appropriate models and contracts. There is no fixed number of layers, model types, or DDD techniques mandatory for every system.

## 10. Takeaways

- The business layer holds domain rules and decisions; HTTP, ORM, and table structures are communication or storage mechanisms.
- Controllers handle protocol details and request/response conversion. Critical rules must be protected in business logic so every call path obeys them.
- JPA entities can reflect schema and ORM needs; business models should reflect required concepts, behaviors, and states.
- Schema changes may require updating migrations and adapters, but should not automatically alter business policies.
- DDD is a useful toolkit for complex domains, not a requirement for organizing a business layer.
- Separate models and abstractions when they protect an independently changing contract or decision; keep structures simple when added overhead exceeds benefits.
- Test business rules independently, alongside integration tests at HTTP and storage boundaries.
