# Distinguishing Application Services and Domain Services

## 1. Why Distinguish Between Service Types?

In an MVC application, the Controller receives requests and coordinates interaction, while the Model holds state and domain rules. When an operation requires multiple steps or involves multiple objects, putting all processing inside the Controller causes the Controller to bloat. However, moving all code into a class named `Service` does not guarantee good boundaries either.

An application may need at least two kinds of services with different purposes:

- **Application Service:** executes an application-level use case. It orchestrates steps, calls repositories and business components, manages transaction boundaries, and returns results to adapters such as Controllers.
- **Domain Service:** represents a business rule or calculation belonging to the domain that does not naturally belong to a specific Entity or Value Object. It operates using domain concepts and protects the consistency of that rule.

Both types of services can participate in a single request. The Application Service orchestrates the use case; the Domain Service executes a specialized part of business rules. Distinguishing them properly clarifies where code should live, which dependencies are allowed, and at what level to test.

In this lesson, "business service" is used in the sense of **Domain Service** from Domain-Driven Design. Some projects use the phrase *Business Service* more broadly, even to refer to Application Services. Therefore, when reading a codebase, look at actual responsibilities and dependencies rather than relying solely on naming.

## 2. Definitions and Goals

### 2.1. Application Service

An Application Service represents an operation provided by the application, often called a *use case* or *application operation*. Examples:

- Placing an order.
- Cancelling an order.
- Registering an account.
- Approving a refund request.
- Generating a revenue report.

An Application Service receives input data already converted into appropriate types, identifies the necessary objects, invokes business logic, saves changes, and returns results. It focuses on the **process of executing a use case**.

An Application Service typically knows about repositories, integration ports, the Domain Model, and Domain Services. It may depend on transaction mechanisms or application-layer abstractions. It should not depend on HTTP requests, HTML templates, or UI framework details.

### 2.2. Domain Service

A Domain Service represents a domain behavior where no single Entity or Value Object is the natural owner of that behavior.

Examples:

- Calculating the final price based on customer, order lines, and promotions.
- Determining transfer limits based on two accounts and applicable policies.
- Allocating costs across multiple cost centers.
- Checking a business rule that spans multiple aggregates.

A Domain Service should use the language of the domain, accepting domain objects or values as inputs and returning domain results. It should not know about HTTP, Views, sessions, SQL, ORMs, or how to send emails. If a rule can naturally live inside an Entity or Value Object, prefer placing it there instead of creating a service just to forward a method call.

A Domain Service typically holds no per-request state. It can be a stateless object safely shared across calls as long as it does not store mutable data per execution.

## 3. Comparing Application Services and Domain Services

| Criterion | Application Service | Domain Service |
|---|---|---|
| Core question | Which steps must this use case coordinate? | How is this business rule calculated or executed? |
| Goal | Orchestrate application flow | Express domain behavior and rules |
| Input | Command, IDs, actor/context, and use case data | Entities, Value Objects, policies, or domain values |
| Typical work | Load objects, check use-case permissions, invoke business logic, save results | Calculate, decide, or apply business rules |
| Repository | May call repositories via abstractions | Typically does not access repositories or storage |
| Transaction | Usually defines the use case's transaction boundary | Does not manage transactions itself |
| HTTP / View | No direct dependency | No dependency |
| Example | `PlaceOrderService.placeOrder()` | `OrderPricingService.calculate()` |
| Testing focus | Orchestration order, permissions, transactions, and dependency interactions | Domain rules, edge cases, and calculations |

The difference does not lie in the class name suffix. A class named `OrderService` could be an Application Service or a Domain Service depending on its actual responsibilities. Check whether it orchestrates a use case or executes domain rules.

## 4. Position of the Two Services in MVC

In a common layered structure, the Controller calls the Application Service. The Application Service uses the Domain Model and may call a Domain Service. Repositories and infrastructure adapters provide data or external integrations.

```mermaid
flowchart TD
    U[Browser / API client] --> C[Controller]
    C --> A[Application Service / Use Case]
    A --> R[Repository]
    R --> A
    A --> E[Entity / Aggregate]
    A --> D[Domain Service]
    D --> E
    E --> A
    A --> P[Infrastructure Port]
    P --> X[External Adapter]
    A --> C
    C --> V[View or HTTP Response]
```

Typical flow:

1. The Controller receives the request, binds data, and validates at the protocol boundary.
2. The Controller calls the Application Service with a command or typed parameters.
3. The Application Service loads the necessary aggregates via repositories.
4. The Application Service invokes behaviors on Entities/Value Objects and Domain Services as required by the use case.
5. The Application Service persists changes and completes the transaction.
6. The Application Service returns a result; the Controller maps it to a View, redirect, or JSON response.

A Domain Service does not need to know who called it. It can be reused across different use cases as long as callers adhere to the same business contract.

## 5. Responsibilities of an Application Service

An Application Service typically performs the following tasks:

- Receive commands or use case input data.
- Load required aggregates or data via repositories.
- Identify the current user and coordinate permission checks on the use case or resource.
- Invoke Domain Model and Domain Service methods to execute rules.
- Coordinate integration ports when business logic requires external systems.
- Define transaction boundaries and persist changes.
- Emit or schedule events once the operation is accepted according to the system's consistency mechanism.
- Return typed results for the Controller to convert into responses.

An Application Service should keep the execution flow easy to read. It may have orchestration conditions such as "if customer is not found, stop" or "if the use case succeeds, save the aggregate." However, discount calculations, state transition rules, or order invariants should reside in the appropriate Domain Model or Domain Service.

### 5.1. What Should Not Be Placed in an Application Service

- HTML markup, template names, or display logic.
- Logic reading `HttpServletRequest`, cookies, or sessions if the needed context can be passed as explicit parameters from the adapter.
- SQL queries or detailed ORM operations instead of using a repository.
- Complex domain rules duplicated across multiple use cases.
- Business calculations enforced only in a single Controller or single call path.

## 6. When Is a Domain Service Needed?

Do not create a Domain Service for every behavior. First consider whether an Entity, Aggregate, or Value Object can own that behavior.

A Domain Service is appropriate when:

1. The rule belongs to the business domain, not technical details.
2. The rule needs to coordinate multiple domain objects and none is a natural owner.
3. The behavior has a clear name in the business language.
4. Placing the rule inside an Entity would create unnatural dependencies or force the Entity to take responsibility for unrelated concepts.

For example, `Order` should own the rule "a shipped order cannot be cancelled," because that is a direct behavior of an order. However, calculating the final price might require information from the customer, products, order lines, and active promotions. An `OrderPricingService` can be the right place to coordinate those concepts.

If a service merely calls `repository.findById()` and returns the result, it may just be a query service or data access layer, not necessarily a Domain Service. If a service primarily sends emails, makes HTTP calls, or reads files, it is usually an infrastructure/application adapter rather than a Domain Service.

## 7. Example: Order Placement Application Service and Pricing Domain Service

Suppose a customer places an order containing multiple products. The final price depends on each product's price, customer tier, and applicable promotion.

### 7.1. Use Case Command

The command describes the intent to place an order and the data needed for the use case:

```java
public record PlaceOrderCommand(
        UUID customerId,
        List<OrderLineInput> lines,
        String promotionCode) {
}

public record OrderLineInput(UUID productId, int quantity) {
}
```

A command is not an Entity, nor is it a request object forced to be used directly across all adapters. HTML or REST Controllers can have their own request DTOs and map them to `PlaceOrderCommand`.

### 7.2. Domain-Level Pricing Result

```java
public record PriceBreakdown(
        Money subtotal,
        Money discount,
        Money total) {
}
```

`Money` is a Value Object representing an amount along with its currency. In a real application, money addition/subtraction must check currency, rounding rules, and precision; never use `double` for monetary amounts.

### 7.3. Domain Service Executing Pricing Rules

```java
public class OrderPricingService {

    public PriceBreakdown calculate(
            Customer customer,
            List<OrderLine> lines,
            Optional<Promotion> promotion) {

        Money subtotal = lines.stream()
                .map(OrderLine::lineTotal)
                .reduce(Money.zero(customer.currency()), Money::plus);

        Money loyaltyDiscount = customer.discountFor(subtotal);
        Money promotionDiscount = promotion
                .map(p -> p.discountFor(customer, subtotal))
                .orElse(Money.zero(customer.currency()));

        Money discount = loyaltyDiscount.plus(promotionDiscount)
                .min(subtotal);
        Money total = subtotal.minus(discount);

        return new PriceBreakdown(subtotal, discount, total);
    }
}
```

This is an illustrative example; types `Money`, `Customer`, `OrderLine`, and `Promotion` represent domain objects. The Domain Service receives prepared domain data, applies pricing policies, and returns a result. It does not query the database, read HTTP requests, or persist orders.

If the discount policy depended solely on a `Customer`, that behavior could live inside `Customer`. A Domain Service makes sense here because the total price must coordinate multiple order lines, customer policies, and promotions.

### 7.4. Application Service Orchestrating the Use Case

```java
@Service
public class PlaceOrderService {
    private final CustomerRepository customerRepository;
    private final ProductRepository productRepository;
    private final PromotionRepository promotionRepository;
    private final OrderRepository orderRepository;
    private final OrderAuthorization orderAuthorization;
    private final OrderPricingService pricingService;

    public PlaceOrderService(
            CustomerRepository customerRepository,
            ProductRepository productRepository,
            PromotionRepository promotionRepository,
            OrderRepository orderRepository,
            OrderAuthorization orderAuthorization,
            OrderPricingService pricingService) {
        this.customerRepository = customerRepository;
        this.productRepository = productRepository;
        this.promotionRepository = promotionRepository;
        this.orderRepository = orderRepository;
        this.orderAuthorization = orderAuthorization;
        this.pricingService = pricingService;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand command, UserId actor) {
        Customer customer = customerRepository.findById(command.customerId())
                .orElseThrow(() -> new CustomerNotFoundException(command.customerId()));

        orderAuthorization.checkCanPlaceOrder(actor, customer);

        List<OrderLine> lines = command.lines().stream()
                .map(input -> {
                    Product product = productRepository.findById(input.productId())
                            .orElseThrow(() -> new ProductNotFoundException(input.productId()));
                    return OrderLine.create(product, input.quantity());
                })
                .toList();

        Optional<Promotion> promotion = command.promotionCode() == null
                ? Optional.empty()
                : promotionRepository.findApplicable(command.promotionCode(), customer);

        PriceBreakdown price = pricingService.calculate(customer, lines, promotion);
        Order order = Order.place(customer.id(), lines, price);
        orderRepository.save(order);

        return order.id();
    }
}
```

The Application Service is responsible for loading data, checking use-case-level permissions, calling the Domain Service, and creating/saving the order. `Order` still needs to protect its own invariants, such as ensuring the order has at least one line and that the total matches the lines.

The example omits details such as inventory checks, stock reservation, handling price changes between viewing and ordering, idempotency, and event publishing. In a real system, those conditions must be handled within the use case and appropriate domain objects; one must not assume that reading products and saving an order automatically guarantees inventory availability.

### 7.5. Controller Only Translates Request to Use Case

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderService placeOrderService;
    private final CurrentUser currentUser;

    public OrderController(
            PlaceOrderService placeOrderService,
            CurrentUser currentUser) {
        this.placeOrderService = placeOrderService;
        this.currentUser = currentUser;
    }

    @PostMapping
    public String place(
            @Valid @ModelAttribute("form") PlaceOrderForm form,
            BindingResult errors,
            RedirectAttributes attributes) {
        if (errors.hasErrors()) {
            return "orders/new";
        }

        PlaceOrderCommand command = form.toCommand();
        UUID orderId = placeOrderService.placeOrder(command, currentUser.id());
        attributes.addFlashAttribute("message", "Order has been created.");
        return "redirect:/orders/" + orderId;
    }
}
```

The Controller focuses on HTTP binding, input validation, invoking the use case, and choosing the redirect. It does not calculate discounts or interact with repositories.

## 8. Application Services and Transaction Boundaries

The Application Service is usually the right place to set transaction boundaries because it represents a complete use case. For instance, placing an order may need to create the order and write its order lines in the same database transaction.

Key considerations:

- A transaction should cover data modifications that require atomicity within the same storage system.
- A Domain Service should not open or commit transactions on its own.
- Avoid holding a database transaction open while waiting on a slow HTTP call to an external system whenever possible.
- For messages or events that need to be emitted after commit, consider a transactional outbox or an appropriate after-commit mechanism.
- For workflows spanning multiple systems, local transactions cannot roll back all effects; sagas, compensating actions, or asynchronous processing states may be needed.
- Design idempotency for retryable use cases, such as placing an order or creating a payment.

`@Transactional` in the example is Spring's annotation at the application layer. The Domain Model and Domain Service do not need to know that annotation exists.

## 9. Distinguishing Domain Services from Infrastructure Services

The word "service" is also used for technical integration components. Do not confuse them with Domain Services.

| Type | Goal | Example | Typical Dependencies |
|---|---|---|---|
| Application Service | Orchestrate a use case | `PlaceOrderService` | Repositories, Domain Model, Domain Services, ports |
| Domain Service | Execute domain rules | `OrderPricingService` | Entities, Value Objects, domain policies |
| Infrastructure Service / Adapter | Communicate with external technology or systems | `SmtpEmailSender`, `StripePaymentAdapter`, `S3FileStorage` | SDKs, HTTP clients, database drivers, filesystems |
| Query Service | Prepare read data for screens or APIs | `OrderHistoryQueryService` | Repositories, read models, query APIs |

For example, `PaymentGateway` can be a port used by the Application Service. An adapter implements the port using an HTTP client to call the payment provider. This adapter is not a Domain Service because its primary task is technical communication. The rule "when an order is eligible for payment" still belongs to the domain.

## 10. Dependencies and Package Organization

A layered package structure might look like this:

```text
orders/
├── presentation/
│   ├── OrderController.java
│   └── PlaceOrderForm.java
├── application/
│   ├── PlaceOrderService.java
│   ├── PlaceOrderCommand.java
│   └── port/
│       ├── OrderRepository.java
│       └── PaymentGateway.java
├── domain/
│   ├── Order.java
│   ├── OrderLine.java
│   ├── Money.java
│   └── OrderPricingService.java
└── infrastructure/
    ├── JpaOrderRepository.java
    └── PaymentGatewayAdapter.java
```

Package names can vary by project. What matters is the dependency direction: presentation calls application; application uses domain and ports; infrastructure implements ports. The domain does not depend backwards on Controllers, Spring MVC, JPA, or vendor SDKs.

In a small project, there is no need to create many packages or interfaces just to follow a diagram. Start with boundaries that carry real meaning and split when justified by lifecycle, rate of change, or testing needs.

## 11. Dependency Injection and Service Lifecycle

In Spring, Application Services are typically registered with `@Service`. Domain Services can be plain Java classes provided via configuration or registered as beans if injection is needed.

For example:

```java
@Configuration
public class DomainServiceConfiguration {
    @Bean
    OrderPricingService orderPricingService() {
        return new OrderPricingService();
    }
}
```

Constructor injection makes dependencies explicit and simplifies testing. Avoid field injection or calling `new` on repositories/adapters directly inside a service because that hides dependencies.

Spring service beans typically have singleton scope. Therefore, do not store per-request mutable state in fields of a shared service. Per-execution data must reside in local variables or explicitly passed command/context objects. Stateless Domain Services naturally fit singleton scope.

## 12. Error Handling and Service Results

An Application Service can return typed results or throw domain/infrastructure exceptions. The Controller or exception handler maps those results into HTTP responses.

Distinguish between several groups:

- **Input errors:** request is missing fields or malformed; usually handled at the Controller/binding layer.
- **Business rejections:** customer is ineligible to order or promotion does not apply; represented via domain results or typed domain exceptions.
- **Resource not found:** repository cannot find the required object; the use case translates this into an appropriate outcome.
- **Infrastructure failures:** database or external service unavailable; must be distinguished from business rejections.

A Domain Service should not return HTTP status codes or translated message strings. It returns domain-level codes or results. The Application Service can package the use case result; the Controller decides the status code, redirect, or View.

Do not catch generic exceptions and ignore them to return success. If a use case fails, data state and the response must accurately reflect that outcome.

## 13. Testing Each Service Type

Separating Application Services and Domain Services enables targeted testing:

| Component | Testing Focus | Typical Testing Approach |
|---|---|---|
| Domain Service | Rules, calculations, edge cases, and invariants | Pure unit tests, no Spring context or database needed |
| Application Service | Repository coordination, Domain Service calls, permissions, transactions, and results | Unit tests with test doubles; integration tests for persistence/transactions |
| Controller | Binding, validation, use case invocation, and HTTP/View responses | `WebMvcTest` or `MockMvc` |
| Infrastructure Adapter | Database, message broker, or external service communication | Integration tests with Testcontainers or suitable mock servers |

For `OrderPricingService`, test cases might include:

- Without promotion: total equals the sum of order lines minus valid customer loyalty discount.
- With promotion: discount is calculated according to the applicable policy.
- Total discount does not exceed subtotal.
- Promotion does not apply to ineligible customers or products.
- Monetary amounts share the same currency and are rounded according to defined rules.

For `PlaceOrderService`, tests should verify that execution stops if the customer does not exist, order permissions are checked, the Domain Service is called with appropriate data, the order is saved on success, and not saved when the use case is rejected. Controller tests only need to verify that valid requests are converted into commands and produce the right responses.

## 14. Common Design Mistakes

1. **Naming every class `Service` without clear responsibilities:** readers cannot tell whether the class orchestrates a use case or owns domain rules.
2. **Putting business rules into the Application Service:** multiple use cases end up duplicating the same conditions or calculations.
3. **Putting repositories and HTTP into a Domain Service:** the Domain Service becomes coupled to infrastructure and hard to test in isolation.
4. **Creating a Domain Service for behavior belonging to an Entity:** separates behavior from the data and invariants it needs to protect.
5. **Letting an Application Service become a giant class:** one service manages too many unrelated use cases; split by use case or meaningful behavior group.
6. **Storing per-request state in a Domain Service:** singleton beans can leak data across users or concurrent requests.
7. **Having Controllers coordinate multiple repositories directly:** use case logic gets tied to HTTP and becomes hard to reuse.
8. **Treating an Infrastructure Adapter as a Domain Service:** SDK details or external protocols leak into the domain.
9. **Creating pass-through services with no value:** a class that merely forwards a single call without establishing a boundary, contract, or distinct responsibility adds unnecessary complexity.

## 15. How to Decide Where Logic Belongs

When adding behavior, ask yourself:

1. Is this an application-level operation coordinating multiple steps? If yes, place that flow in an Application Service.
2. Is this a rule of a single Entity or Value Object? If yes, place the behavior inside that object itself.
3. Does the rule belong to the domain but coordinate multiple objects with no natural owner? Consider a Domain Service.
4. Is the work primarily calling a database, HTTP API, filesystem, or message broker? Place it in a repository or Infrastructure Adapter.
5. Is the goal preparing read data for a View or API? Consider a Query Service or read model.
6. Does the code depend on HTTP, templates, or sessions? Keep those details in the presentation adapter and pass required data into the Application Service.

Do not create a Domain Service just because a calculation spans many lines of code. Nor should you create an Application Service for every Entity method. Choose placement based on business meaning and boundaries of change.

## 16. Conclusion

Application Services and Domain Services serve two distinct purposes in MVC. An Application Service orchestrates a use case: loading data, invoking business logic, managing transactions, and returning results to the Controller. A Domain Service expresses domain rules that coordinate multiple domain objects without naturally belonging to any single Entity or Value Object.

Keep Controllers focused on HTTP, let Application Services orchestrate, place invariants in the Domain Model, and create Domain Services only when business rules genuinely require them. Repositories and Infrastructure Adapters handle storage and technical integrations. When these boundaries are clear, business logic can be reused across multiple interfaces and tested without launching the entire web application.
