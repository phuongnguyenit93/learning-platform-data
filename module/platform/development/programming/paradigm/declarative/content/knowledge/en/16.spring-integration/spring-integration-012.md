# Separating Business Rules from Framework-Managed Integration Mechanisms

Spring provides many mechanisms to connect an application to its environment: dependency injection, HTTP routing, persistence, transactions, security, caching, messaging, scheduling, and observability. These mechanisms solve important technical problems, yet they should not dictate business rules themselves.

For instance, the rule "an order can be confirmed only if it has at least one line item and a total greater than 0" belongs to the sales domain. Receiving HTTP requests, opening transactions, reading data from a database, checking tokens, logging, or sending messages are integration mechanisms. Mixing all of them into one controller or one deeply Spring-coupled class makes business rules hard to test, hard to reuse, and hard to follow when framework details change.

An approach aligned with declarative thinking is expressing rules and use cases in the application core, while letting Spring manage component wiring at the boundaries. **The domain decides what is valid; the application layer orchestrates use cases; infrastructure handles communication with external systems.**

Separation does not mean banning every Spring annotation across the entire codebase. The goal is keeping business-meaningful rules independent of HTTP, databases, brokers, and frameworks, while placing technical decisions in the layers responsible for them.

## 1. Why Separate Business Rules from Integration?

A Spring application often starts with a single service:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }

    @Transactional
    public void placeOrder(OrderRequest request) {
        if (request.items() == null || request.items().isEmpty()) {
            throw new IllegalArgumentException("Order is empty");
        }

        // Load data, calculate price, check policy,
        // call payment provider, save order and send notification.
    }
}
~~~

This style is convenient early on. However, as the class grows, it can simultaneously:

- Accept data from HTTP DTOs.
- Validate request structure.
- Apply pricing and discount rules.
- Check order state transitions.
- Call repositories and payment providers.
- Manage transactions.
- Send events or notifications.
- Translate technical errors into API errors.

Those responsibilities change for different reasons. Discount policies can change without altering the API. The database can move from JPA to another data store without rewriting order placement rules. Payment protocols can change without modifying the logic that decides whether an order is valid.

When responsibilities are tangled, a change in the integration layer easily leaks into business logic. Business tests end up spinning up a Spring context, database, or excessive mocks just to verify a simple rule.

### 1.1. Classifying Decisions

| Decision | Which Layer? | Example |
|---|---|---|
| An order must have at least one line | Domain | `Order` invariant |
| Eligible customers receive a 10% discount | Domain/policy | `PricingPolicy` |
| Use case must save order and emit an event | Application | `PlaceOrder` |
| `POST /orders` maps to the use case | Inbound adapter | Spring MVC controller |
| Which table stores `Order` | Outbound adapter | JPA repository adapter |
| Opening a transaction for persistence | Integration boundary | Spring transaction infrastructure |
| Reading bearer tokens | Security adapter | Spring Security |
| Sending events via Kafka | Messaging adapter | Kafka producer |
| Caching list queries | Infrastructure/query adapter | Spring Cache |

One decision may require coordinating multiple layers. For example, the rule "users may cancel only their own orders" has business meaning, while validating a JWT and extracting the principal is an integration mechanism. The use case can receive the authenticated user ID and call a business policy to check permissions on the order.

### 1.2. Separation Keeps Changes Well-Scoped

When rules reside in the domain:

- They can be tested in plain Java.
- They can be reused from HTTP, batch jobs, message consumers, or CLI.
- No Spring context is needed to check invariants.
- Databases or transports can be swapped without rewriting rules.
- Business changes can be reviewed with minimal framework noise.

When integration resides in adapters:

- HTTP can be swapped for messaging.
- JPA can be swapped for JDBC or an external API.
- Brokers can change without altering domain events.
- Retries, timeouts, and transactions can be configured per technology.

## 2. Layering: Domain, Application, and Infrastructure

A common organization splits an application into three areas of responsibility.

~~~text
        HTTP / REST / Messaging / Batch
                     |
                     v
            Inbound adapters
                     |
                     v
              Application
             use cases / ports
                     |
                     v
                 Domain
          entities / value objects
             policies / rules
                     |
             outbound ports
                     |
                     v
           Infrastructure adapters
          JPA / HTTP client / Kafka
          filesystem / cache / clock
~~~

Arrows depict high-level runtime call flow. Source-code dependencies should point inward toward the core: domain and application do not need to import Spring MVC classes, JPA providers, Kafka clients, or HTTP SDKs.

### 2.1. Domain: Business Rules and Model

The domain holds concepts and rules meaningful to the business:

- Entities and aggregates.
- Value objects.
- Domain services or policies.
- Domain events.
- Invariants and valid states.
- Business calculations and decisions.

The domain does not need to know whether data arrived via HTTP or Kafka. Nor does it need to know whether orders are stored using JPA or a document database.

Example:

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private final Money total;
    private OrderStatus status;

    private Order(
            OrderId id,
            List<OrderLine> lines,
            Money total) {
        if (lines.isEmpty()) {
            throw new DomainRuleViolation(
                "An order must have at least one line item"
            );
        }

        if (!total.isPositive()) {
            throw new DomainRuleViolation(
                "Order total must be greater than 0"
            );
        }

        this.id = id;
        this.lines = List.copyOf(lines);
        this.total = total;
        this.status = OrderStatus.DRAFT;
    }

    public static Order create(
            OrderId id,
            List<OrderLine> lines,
            Money total) {
        return new Order(id, lines, total);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new DomainRuleViolation(
                "Only draft orders can be confirmed"
            );
        }

        status = OrderStatus.CONFIRMED;
    }
}
~~~

This example assumes `Money`, `OrderId`, `OrderLine`, `OrderStatus`, and `DomainRuleViolation` are defined domain types. Crucially, the constructor and `confirm` enforce invariants without Spring.

### 2.2. Application: Orchestrating Use Cases

The application layer describes an action a user or system wants to perform:

- Place an order.
- Cancel an order.
- Approve a request.
- Generate a report.
- Synchronize a catalog.
- Process a business message.

A use case coordinates domain objects and ports. It should not contain HTTP request details, SQL, Kafka records, or response structures.

~~~java
public record PlaceOrderCommand(
    String customerId,
    List<RequestedLine> lines
) {
}
~~~

~~~java
public interface OrderRepository {
    void save(Order order);
}

public interface OrderIdGenerator {
    OrderId nextId();
}

public interface OrderEventOutbox {
    void append(OrderPlaced event);
}
~~~

These interfaces are ports: they describe capabilities the application requires from its environment. The application does not need to know whether the implementation uses Spring Data JPA or another adapter.

### 2.3. Infrastructure: Technical Details

Infrastructure holds adapters implementing ports or accepting inputs:

- Spring MVC controllers.
- JPA entities and Spring Data repositories.
- HTTP clients to external services.
- Kafka listeners and producers.
- Cache implementations.
- Clocks, file storage, and email providers.
- Transaction managers and Spring configuration.

Adapters translate between external models and application/domain models.

## 3. Dependency Inversion: The Core Does Not Depend on Details

The Dependency Inversion Principle states that high-level modules should not depend directly on low-level modules; both should depend on suitable abstractions.

In a Spring application:

- The use case needs to save orders.
- Application defines the `OrderRepository` port.
- A JPA adapter implements that port.
- Spring injects the implementation at application startup.

~~~text
Application use case
        |
        | depends on
        v
OrderRepository (port)
        ^
        | implements
        |
JpaOrderRepositoryAdapter
        |
        v
Spring Data JPA / Database
~~~

Example:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Adapter:

~~~java
@Repository
public class JpaOrderRepositoryAdapter
        implements OrderRepository {

    private final SpringDataOrderRepository jpaRepository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository jpaRepository,
            OrderMapper mapper) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpaRepository.save(mapper.toEntity(order));
    }
}
~~~

The application knows only `OrderRepository`. The adapter knows Spring Data JPA and how to translate persistence models.

### 3.1. Ports Are Contracts Expressed in the Core's Language

Ports should speak the language of the core rather than mirroring external library APIs.

For example, a port might look like:

~~~java
public interface PaymentAuthorization {
    AuthorizationResult authorize(
        CustomerId customer,
        Money amount,
        PaymentReference reference
    );
}
~~~

It expresses a business/application need. The adapter can call a REST API, a bank SDK, or an internal service.

Avoid returning `ResponseEntity`, `JpaRepository`, `KafkaTemplate`, or vendor response types from ports. If the application depends directly on those types, the abstraction no longer hides integration details.

### 3.2. Do Not Create an Interface for Every Class

Dependency inversion does not mean every class needs its own interface. Ports are valuable when defining an external boundary, a swappable capability, or a dependency needing control in tests.

A pure calculation helper such as `calculateDiscount` may only need a plain Java class or function. Creating interfaces for every helper complicates structure without adding value.

## 4. End-to-End Example: Placing an Order

Suppose an order-placement use case has these requirements:

1. The customer must exist and currently be allowed to purchase.
2. The order must have at least one line.
3. Each line's quantity must be positive.
4. Prices and discounts follow current policy.
5. The order is created in `DRAFT` status.
6. Upon successful save, the system records an `OrderPlaced` event.
7. A separate worker publishes the event to a broker for other systems to process.

We can split responsibilities as follows:

| Part | Responsibility |
|---|---|
| Domain | `Order`, `OrderLine`, `Money`, `PricingPolicy`, invariants |
| Application | `PlaceOrder` use case, commands, ports |
| Inbound adapter | REST controller or message handler |
| Outbound adapter | JPA repository, outbox writer |
| Framework infrastructure | Spring DI, transactions, validation, Kafka publisher |

### 4.1. Pricing Rules Live in the Domain

~~~java
public final class PricingPolicy {
    public Money calculateTotal(
            List<OrderLine> lines,
            CustomerTier tier) {

        if (lines.isEmpty()) {
            throw new DomainRuleViolation(
                "Cannot calculate price for an empty order"
            );
        }

        Money subtotal = lines.stream()
            .map(OrderLine::lineTotal)
            .reduce(Money.zero(), Money::add);

        Money discount = switch (tier) {
            case STANDARD -> Money.zero();
            case GOLD -> subtotal.percentage(5);
            case PLATINUM -> subtotal.percentage(10);
        };

        return subtotal.subtract(discount);
    }
}
~~~

`GOLD` and `PLATINUM` policies are illustrative examples. The domain can test this policy without Spring, a database, or a broker.

If a policy depends on a configuration table editable by administrators, the application can retrieve policy data through a port and pass that data into the domain policy. Fetching configuration is integration; computing the outcome remains a business rule.

### 4.2. The Orchestrating Use Case

~~~java
public final class PlaceOrder {
    private final CustomerReader customers;
    private final OrderRepository orders;
    private final OrderIdGenerator ids;
    private final PricingPolicy pricing;
    private final OrderEventOutbox outbox;

    public PlaceOrder(
            CustomerReader customers,
            OrderRepository orders,
            OrderIdGenerator ids,
            PricingPolicy pricing,
            OrderEventOutbox outbox) {
        this.customers = customers;
        this.orders = orders;
        this.ids = ids;
        this.pricing = pricing;
        this.outbox = outbox;
    }

    public OrderId handle(PlaceOrderCommand command) {
        Customer customer = customers
            .findRequired(new CustomerId(command.customerId()));

        if (!customer.canPlaceOrder()) {
            throw new DomainRuleViolation(
                "Customer is currently not permitted to place orders"
            );
        }

        List<OrderLine> lines = command.lines().stream()
            .map(OrderLine::from)
            .toList();

        Money total = pricing.calculateTotal(
            lines,
            customer.tier()
        );

        Order order = Order.create(
            ids.nextId(),
            lines,
            total
        );

        orders.save(order);
        outbox.append(OrderPlaced.from(order));

        return order.id();
    }
}
~~~

This is a plain Java application service. It coordinates ports and domain policies. It knows nothing about HTTP status codes, JPA entities, Kafka topics, or transaction annotations.

### 4.3. Spring Wires the Implementations

A configuration class can instantiate the use case:

~~~java
@Configuration
public class OrderUseCaseConfiguration {

    @Bean
    PlaceOrder placeOrder(
            CustomerReader customers,
            OrderRepository orders,
            OrderIdGenerator ids,
            PricingPolicy pricing,
            OrderEventOutbox outbox) {
        return new PlaceOrder(
            customers, orders, ids, pricing, outbox
        );
    }
}
~~~

Adapters are registered as Spring beans:

~~~java
@Repository
public class JpaOrderRepositoryAdapter
        implements OrderRepository {
    // Persistence implementation
}
~~~

Spring manages the object graph and injects implementations. The domain and use case never need to look up beans from `ApplicationContext`.

## 5. Inbound Adapters: HTTP Is Not the Domain Model

A REST controller is an inbound adapter. It speaks HTTP, validates request structure, converts DTOs to commands, and invokes the use case.

~~~java
public record PlaceOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {
}

public record OrderLineRequest(
    @NotBlank String productId,
    @Positive int quantity
) {
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrder placeOrder;

    public OrderController(PlaceOrder placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> place(
            @Valid @RequestBody PlaceOrderRequest request) {

        PlaceOrderCommand command = new PlaceOrderCommand(
            request.customerId(),
            request.lines().stream()
                .map(line -> new RequestedLine(
                    line.productId(),
                    line.quantity()
                ))
                .toList()
        );

        OrderId id = placeOrder.handle(command);

        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(new PlaceOrderResponse(id.value()));
    }
}
~~~

The controller handles HTTP concerns:

- Route and HTTP method.
- Parsing request body.
- Transport-level validation.
- Translating DTO to command.
- Translating result to HTTP response.

It should not compute discounts or decide order status itself. Those rules belong in domain/application so all adapters share them.

### 5.1. Request Validation vs. Domain Invariants

Bean Validation such as `@NotBlank`, `@Positive`, and `@NotEmpty` is useful for catching structurally invalid requests. Yet the domain still must guard its own invariants.

Reasons:

- Use cases can be invoked from message consumers or batch jobs without passing through a controller.
- DTO validation does not guarantee every caller uses the same DTO.
- Stored database records could be stale or invalid.
- Rules may depend on multiple objects or current state.

For example, a request has a positive quantity, yet the customer account is suspended. That condition must be checked against business state, not solely by DTO annotations.

### 5.2. DTOs and Domain Objects Have Different Lifecycles

Request DTOs are designed for API contracts. Domain objects are designed to protect rules and business models. Persistence entities are designed for storage.

All three may share similar field names, yet they do not automatically belong in a single class. Using a JPA entity as request/response DTO tightly couples database schema, API contract, and domain model together.

## 6. Outbound Adapters: Databases and Persistence

The domain should not depend directly on JPA entities or Spring Data repositories. Adapters handle translating between domain models and persistence models.

Example JPA entity:

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private String id;

    @Column(nullable = false)
    private String status;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal total;

    protected OrderJpaEntity() {
    }

    // Persistence mapping methods
}
~~~

Spring Data repository:

~~~java
interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, String> {
}
~~~

Translating adapter:

~~~java
@Repository
public class JpaOrderRepositoryAdapter
        implements OrderRepository {

    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository repository,
            OrderMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }
}
~~~

This separation lets you change mappings or storage technology without forcing the domain to know about `@Entity`, `@Column`, or `JpaRepository`.

### 6.1. Separating Persistence Entities Is Not Always Required

For small applications, simple CRUD, and domains with minimal rules, sharing a class as both JPA entity and model can be a pragmatic choice. However, when a class holds invariants, domain behavior, or is used outside persistence, coupling can become a significant cost.

Decide whether to split based on domain complexity and rate of change, not a mechanical rule requiring two classes for every table.

## 7. Transactions Are an Integration Mechanism, Not a Business Rule

Transactions protect a group of persistence operations from partial updates within the scope managed by the transaction manager. The rule "an order must have at least one line" belongs to the domain; the rule "insert order and outbox row in the same database transaction" is a technical consistency requirement of application/infrastructure.

One way to place transactions is using a Spring facade at the boundary:

~~~java
@Service
public class TransactionalPlaceOrder {
    private final PlaceOrder useCase;

    public TransactionalPlaceOrder(PlaceOrder useCase) {
        this.useCase = useCase;
    }

    @Transactional
    public OrderId execute(PlaceOrderCommand command) {
        return useCase.handle(command);
    }
}
~~~

This facade uses Spring to open a transaction around the use case. `PlaceOrder` still avoids importing Spring.

Another option is placing `@Transactional` directly on the application service when the project accepts application-layer coupling to Spring. This is a pragmatic trade-off: transaction boundaries are immediately visible, though use cases are slightly less framework-independent. The domain model should still avoid transaction annotations.

### 7.1. Transaction Boundaries Must Encompass the Right Operations

In the order placement example, saving the order and outbox record belongs in the same database transaction:

~~~text
BEGIN
  INSERT order
  INSERT outbox_event
COMMIT
~~~

If inserting the order succeeds yet inserting the outbox row fails, the transaction rolls back both. If a publisher sent messages directly before commit, consumers could receive events for an order that later rolled back.

An outbox persists the intent to publish alongside business data, and a separate publisher dispatches events after commit.

### 7.2. Calling External Services Inside Database Transactions Requires Caution

A database transaction does not span HTTP calls to payment providers or brokers. Holding a database transaction open while calling an external service can cause problems:

- Transactions can hold locks for too long.
- External requests can time out after being processed remotely.
- The database can roll back even though the external service already completed payment.
- Retries can cause duplicate effects if external APIs lack idempotency.

For multi-system workflows, consider outboxes, idempotency keys, and sagas/process managers instead of assuming `@Transactional` gives cross-network atomicity.

### 7.3. Spring Proxies and Self-Invocation

In proxy-based transaction management, method calls must pass through a Spring proxy for interceptors to apply transactions. If one method on the same object directly calls another `@Transactional` method, that internal call normally bypasses the proxy and the annotation on the target method may not execute as expected.

Example:

~~~java
@Service
public class ImportService {

    public void importAll() {
        importOne(); // self-invocation
    }

    @Transactional
    public void importOne() {
        // database work
    }
}
~~~

If `importAll` is invoked via proxy, a transaction can apply to `importAll` if annotated; however, `@Transactional` on `importOne` is not triggered automatically across self-invocation in default proxy mode. Extract a separate bean, put the transaction on an appropriate outer method, or use another explicit mechanism.

### 7.4. Rollback Rules Must Be Understood

Under Spring's common transaction defaults, `RuntimeException` and `Error` roll back; checked exceptions do not automatically roll back unless matching rollback rules are configured. When use cases throw checked exceptions for business or integration errors, explicitly configure `rollbackFor`/`noRollbackFor` and transaction boundaries.

Do not catch and swallow exceptions inside a transaction when rollback is expected. Final behavior depends on the transaction manager and actual configuration.

## 8. Security: Separating Authentication from Business Authorization Rules

Spring Security manages many integration mechanisms:

- Reading credentials or bearer tokens.
- Authenticating identities.
- Creating `SecurityContext`.
- Applying filter chains.
- Controlling access at endpoints or methods.

Yet business rules may still need to know whether an actor is allowed to perform an action on a specific object.

Examples:

- User is logged in: authentication question.
- User has role `ORDER_MANAGER`: coarse access policy.
- User may cancel only orders they created, unless they are a manager: object-level business authorization rule.

Spring Security can authenticate in the inbound adapter and pass the actor ID into the command:

~~~java
public record CancelOrderCommand(
    String orderId,
    String actorId
) {
}
~~~

The use case enforces permissions via a domain/application policy:

~~~java
public void cancel(CancelOrderCommand command) {
    Order order = orders.findRequired(
        new OrderId(command.orderId())
    );

    CustomerId actor = new CustomerId(command.actorId());

    cancellationPolicy.ensureCanCancel(actor, order);
    order.cancel();

    orders.save(order);
}
~~~

The controller or security adapter obtains a trustworthy `actorId` from the security context. The policy decides whether the actor may cancel the order under business rules.

Do not merely hide a UI button or trust an arbitrary `actorId` sent in the request payload. The server must determine the actor from the authenticated identity and verify permissions authoritatively.

## 9. Caching: Access Optimization Must Not Replace the Source of Truth

Spring Cache provides abstractions like `@Cacheable`, `@CachePut`, and `@CacheEvict`. These annotations describe how the framework caches method results by key and configured conditions.

Caching is a technical mechanism. Business rules should not depend on whether a cache entry exists.

Example:

~~~java
@Service
public class ProductQueryService {
    private final ProductReader products;

    public ProductQueryService(ProductReader products) {
        this.products = products;
    }

    @Cacheable(cacheNames = "products", key = "#productId")
    public ProductView find(String productId) {
        return products.findView(productId);
    }
}
~~~

This is a query service relying on Spring Cache. On cache miss, the method runs; on cache hit, the framework can return the stored result.

### 9.1. Cache Invalidation Is Part of the Operational Contract

When product prices change or items are discontinued, caches must be updated or invalidated with proper scope. Otherwise, UIs can display stale prices.

Specify:

- Key and scope.
- TTL or freshness policy.
- Which events trigger invalidation.
- Multi-instance handling.
- Behavior when the cache is unavailable.
- Which data must never rely on caches as authoritative.

Final checkout pricing must still be verified against the authoritative source. Caches accelerate reads, but do not replace critical business validation.

## 10. Events and Messaging: Domain Events Differ from Broker Messages

A domain event represents an occurrence meaningful inside the domain, such as `OrderPlaced` or `OrderCancelled`. It need not carry Kafka, RabbitMQ, or Spring `ApplicationEvent` formats.

~~~java
public record OrderPlaced(
    OrderId orderId,
    CustomerId customerId,
    Money total
) {
}
~~~

The application can append events to an outbox port. An adapter uses the database to store events in the same transaction. A publisher reads the outbox and dispatches events over the chosen protocol.

~~~text
PlaceOrder use case
       |
       v
Save Order + Outbox row
       |
       v
Database commit
       |
       v
Outbox publisher
       |
       v
Kafka / RabbitMQ / HTTP
       |
       v
Consumer adapter
       |
       v
Another application use case
~~~

### 10.1. Consumers Translate Messages into Commands

A Kafka listener is an inbound adapter:

~~~java
@Component
public class OrderMessageListener {
    private final HandleOrderCommand useCase;

    public OrderMessageListener(HandleOrderCommand useCase) {
        this.useCase = useCase;
    }

    @KafkaListener(topics = "order-commands")
    public void receive(OrderCommandMessage message) {
        useCase.handle(
            new PlaceOrderCommand(
                message.customerId(),
                message.lines().stream()
                    .map(this::toRequestedLine)
                    .toList()
            )
        );
    }
}
~~~

The listener handles Kafka records and translates them into application commands. It should not contain pricing calculation or order status rules.

### 10.2. Duplicate Delivery and Idempotency

Message brokers can redeliver messages when a consumer finishes processing without acknowledging, or during network drops. Consumers must handle duplicates safely.

Use stable event IDs or command IDs and record processed markers in the same transaction as business updates. When consumers invoke external services, idempotency on those services or reconciliation processes are needed.

Do not assume `@KafkaListener` or a transaction annotation automatically guarantees end-to-end exactly-once semantics across all involved systems.

## 11. Retries, Timeouts, and Circuit Breakers Are Integration Policies

The Spring ecosystem offers retries, timeouts, circuit breakers, or bulkheads through libraries and configuration.

These mechanisms govern how an application reacts to infrastructure faults, and should not implicitly alter business semantics.

For instance, retrying a read request is usually safer than retrying a payment charge. If a payment request was processed remotely before the response dropped, retrying without an idempotency key can double-charge.

Distinguish:

- Transient errors eligible for retry.
- Validation errors that should not retry indefinitely.
- Timeouts that can yield unknown outcomes.
- Circuit breakers halting calls while a dependency is failing.
- Fallbacks with clear business meaning rather than pretending an action succeeded.

Retry policies should be configured in adapters or the integration layer with explicit attempt counts, backoff, timeouts, and exception lists. The domain should not know retry annotation names or specific HTTP client libraries.

## 12. Scheduling and Background Jobs

`@Scheduled` or other schedulers can trigger use cases on a schedule:

~~~java
@Component
public class ExpiredOrderJob {
    private final ExpireOrders useCase;

    public ExpiredOrderJob(ExpireOrders useCase) {
        this.useCase = useCase;
    }

    @Scheduled(cron = "0 */10 * * * *")
    public void run() {
        useCase.expireDueOrders();
    }
}
~~~

The scheduler is an inbound adapter: it provides the trigger. The use case decides which orders qualify for expiration and transitions states according to business rules.

When multiple instances run the job, control work distribution, locking, or idempotency. Do not assume `@Scheduled` runs only once across a cluster; each application instance can run its own scheduler unless coordinated.

## 13. Observability and Logging Are Not Domain Rules

Logging, metrics, and tracing help understand system behavior. They generally belong to integration or application instrumentation.

Examples:

- Trace IDs following requests.
- Metrics recording processing duration.
- Logs capturing database connection errors.
- Audit records capturing which actor performed a business action.

Distinguish technical telemetry from business auditing. Logging "HTTP 500" does not substitute for a business audit event "OrderCancelled by actor X". Business audits may need durable storage with clear access and retention policies.

Do not make the domain depend on loggers or tracing APIs just to evaluate rules. When the domain must emit a significant occurrence, express it as a domain event or use case outcome; adapters decide how to log, record metrics, or emit telemetry.

## 14. Error Handling Across Boundaries

Each layer should report errors in terminology matching its responsibility.

| Layer | Error Form | Example |
|---|---|---|
| Domain | Rule violation | Cancelled order cannot be confirmed |
| Application | Not found or unable to execute use case | Order not found |
| Adapter | Communication failure | HTTP timeout, broker unavailable |
| Persistence | Storage error | Unique constraint violation |
| API boundary | Client-facing representation | HTTP 400, 403, 404, 409, 500 |

The domain should not throw `ResponseStatusException`, which is an HTTP concept. Adapters translate business errors into appropriate responses.

Example:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(DomainRuleViolation.class)
    ResponseEntity<ApiError> handleDomainRule(
            DomainRuleViolation exception) {
        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(new ApiError("BUSINESS_RULE", exception.getMessage()));
    }
}
~~~

This is merely an illustrative mapping. Not every `DomainRuleViolation` should become HTTP 409; classify errors and define an explicit API contract.

Technical errors such as database unavailability normally require 5xx responses with appropriate logging/tracing. Do not convert every error into 400, which misrepresents the failure and misleads client handling.

## 15. Spring Configuration as the Composition Root

The composition root is where the application wires implementations to abstractions. In Spring, `ApplicationContext` and configuration classes typically serve this role.

~~~java
@Configuration
public class ApplicationConfiguration {

    @Bean
    PricingPolicy pricingPolicy() {
        return new PricingPolicy();
    }

    @Bean
    PlaceOrder placeOrder(
            CustomerReader customers,
            OrderRepository orders,
            OrderIdGenerator ids,
            PricingPolicy pricing,
            OrderEventOutbox outbox) {
        return new PlaceOrder(
            customers, orders, ids, pricing, outbox
        );
    }
}
~~~

Spring knows which implementations are injected. The domain never queries `ApplicationContext`, looks up beans manually, or uses a service locator.

### 15.1. Constructor Injection Makes Dependencies Visible

~~~java
@Service
public class OrderQueryService {
    private final OrderReader orders;

    public OrderQueryService(OrderReader orders) {
        this.orders = orders;
    }
}
~~~

Constructor injection makes dependencies explicit, supports immutable objects, and lets unit tests instantiate classes directly. Avoid field injection if you want dependencies visible in the class's construction API.

### 15.2. Avoid Having the Domain Fetch Beans Itself

A domain object should never call `ApplicationContextProvider.getBean(PaymentGateway.class)`. This creates hidden dependencies, couples the domain to the container, and complicates test setup.

Pass dependencies via use case or domain service constructors if genuinely needed.

## 16. Testing by Boundary

Separating rules from integration helps select the right test type.

### 16.1. Domain Unit Tests

Test the domain in plain Java:

~~~java
@Test
void cannotConfirmEmptyOrder() {
    assertThrows(
        DomainRuleViolation.class,
        () -> Order.create(
            new OrderId("O-1"),
            List.of(),
            Money.zero()
        )
    );
}
~~~

This test needs no Spring context, database, or mock HTTP client. It verifies domain invariants.

### 16.2. Application Use Case Tests

Provide fakes or stubs for ports:

- `CustomerReader` returns a valid or blocked customer.
- `OrderRepository` records saved orders.
- `OrderEventOutbox` records appended events.
- `OrderIdGenerator` supplies deterministic IDs.

Verify that the use case orchestrates steps in the right order and calls the right ports. These tests validate application behavior without testing JPA mappings or HTTP.

### 16.3. Adapter Integration Tests

Test technical details separately:

- JPA adapters map domain objects to entities and back.
- HTTP clients serialize requests and handle status codes.
- Kafka adapters convert events into schema-compliant messages.
- Cache invalidation works properly.
- Spring Security filter chains authenticate and authorize.
- Transaction rollbacks follow configuration.

Use appropriate test slices or integration tests instead of booting the entire application for every test.

### 16.4. End-to-End Tests

Some critical flows should be verified across multiple layers:

1. HTTP request arrives at controller.
2. DTO is validated and translated into command.
3. Use case invokes domain policy.
4. Adapter saves order and outbox row.
5. Transaction commits.
6. Publisher sends event.
7. Consumer processes event and updates target system.

Do not write every test as end-to-end. Keep most rules in small tests, and use a focused set of integration tests to prove wiring across components.

### 16.5. Test Selection Table

| Question | Appropriate Test Type |
|---|---|
| Are discounts calculated correctly? | Domain unit test |
| Does the use case save valid orders? | Application test with fake ports |
| Is the JPA mapping accurate? | Persistence integration test |
| Does `@Transactional` roll back properly? | Spring transaction integration test |
| Does the endpoint return expected statuses? | MVC slice/integration test |
| Are Kafka messages deserialized properly? | Messaging adapter test |
| Does the full HTTP-to-event flow work? | Select end-to-end tests |

## 17. Common Coupling Patterns and How to Untangle Them

### 17.1. Controllers Containing Business Rules

Symptom: controllers calculate prices, verify state transitions, update entities, and decide permissions.

Improvement: move behavior into use cases/domain policies; controllers only translate protocols.

### 17.2. Domain Importing Spring/JPA Annotations

Symptom: domain entities carry `@Entity`, `@OneToMany`, `@Transactional`, or `@Autowired` purely for framework operation.

Improvement: separate persistence models or use adapters/configuration to wire dependencies. If a small project intentionally shares a class, understand the trade-off and keep invariants independent of framework lifecycle.

### 17.3. Application Calling External SDKs Directly

Symptom: use cases depend directly on `KafkaTemplate`, `RestClient`, `WebClient`, `EntityManager`, or payment SDKs.

Improvement: define ports shaped around application needs and implement adapters in infrastructure.

### 17.4. Service Locator Hiding Dependencies

Symptom: classes pull beans from a static context or container.

Improvement: constructor injection at the composition root, passing dependencies explicitly.

### 17.5. Using Framework Events as Domain Events

Symptom: the domain imports Spring `ApplicationEvent` or Kafka classes to publish occurrences.

Improvement: the domain creates plain Java events; adapters translate them into Spring events or broker messages.

### 17.6. Using Annotations to House All Business Logic

Symptom: classes carry many annotations with overlapping semantics, obscuring which component executes and in what order.

Improvement: reserve annotations for metadata and integration concerns; place important rules into directly callable, testable domain policies.

### 17.7. Splitting Too Many Unnecessary Layers

Symptom: simple CRUD operations have numerous interfaces, mappers, wrappers, and adapters providing no meaningful boundary.

Improvement: separate layers only when warranted by differing responsibilities, substitutability, testing needs, or complexity. Architecture manages change; creating many files is not the goal.

## 18. Roadmap for Incrementally Separating an Existing Spring Application

You do not need to rewrite an entire application to improve boundaries.

1. **Pick one use case with clear rules.** For instance, placing or cancelling an order.
2. **List business decisions.** Separate invariants, policies, and valid states from HTTP/database mechanics.
3. **Create plain Java domain objects or policies.** Move rules into methods named in domain language.
4. **Create application commands and use cases.** Consolidate orchestration in a class with explicit dependencies.
5. **Define ports for external systems.** Create abstractions only at boundaries needing substitution or control.
6. **Write adapters over existing implementations.** Wrap Spring Data, HTTP clients, or brokers without immediately replacing infrastructure.
7. **Set transaction boundaries.** Choose where Spring manages transactions and verify rollbacks, proxies, and outboxes.
8. **Keep controllers thin.** Convert requests into commands and map outcomes/errors.
9. **Write tests by layer.** Domain unit tests, application tests, and adapter integration tests.
10. **Migrate one use case at a time.** Monitor coupling and delete old paths once callers are gone.

You can start by extracting one plain Java policy from a large service. Only after boundaries are clear do you need to decide whether to split physical modules or packages.

## 19. When Should Spring Annotations Be Used Directly?

There is no need to strip Spring out of every class dogmatically. Sensible places to use annotations include:

- `@RestController` on inbound adapters.
- `@Repository` on persistence adapters.
- `@Component` or `@Service` to register adapters/services.
- `@Transactional` at transaction boundaries.
- `@Cacheable` on query adapters/services.
- `@KafkaListener` on message adapters.
- `@Scheduled` on scheduler adapters.
- `@Validated` or Bean Validation on transport DTOs.
- `@PreAuthorize` at access boundaries when the policy fits.

What matters is whether the annotation describes a technical mechanism or hides a core business rule. If a rule lives solely inside SpEL expressions, controller annotations, or framework config without a clear domain/application model, it becomes hard to reuse and test outside the framework.

For some applications, placing `@Transactional` on application services is a sensible pragmatic choice. For systems needing a framework-agnostic core, use boundary facades/decorators. Choose according to the project's rate of change and testability requirements.

## 20. Key Principles to Remember

Spring is invaluable for managing object graphs, transactions, HTTP, persistence, security, caching, messaging, and scheduling. However, the framework should not be the sole home for business rules.

The domain describes what is valid and which states are allowed. The application layer orchestrates use cases across ports. Adapters translate between external protocols or technologies and internal models. Spring wires implementations and applies technical mechanisms at the composition root or integration boundaries.

**Keep business rules in the core; let Spring manage how the application talks to the outside world.** Separating concerns this way isolates policies from technology changes, speeds up testing, and clarifies ownership whenever a decision goes wrong or an integration fails.
