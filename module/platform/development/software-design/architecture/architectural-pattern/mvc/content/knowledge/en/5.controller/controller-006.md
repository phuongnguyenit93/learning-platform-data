# Distinguishing Orchestration from Business Rule Execution

In the **Model–View–Controller (MVC)** pattern, the Controller receives user interactions, transforms request data into appropriate inputs, invokes required functionality, and selects a response for the View or client. The Controller is responsible for coordinating the HTTP flow, but it should not become the place that decides every rule in the application.

A common point of confusion is that Controllers often contain conditional statements, call multiple services, and handle several result branches. On the surface, those operations can look like executing business logic. Two responsibilities must be distinguished:

- **Orchestration** is sequencing calls to components, passing data between them, choosing processing branches, and converting outcomes into appropriate responses.
- **Business rule execution** is determining what is allowed to happen, which conditions must be satisfied, which values are valid, and which state transitions are permitted.

For example, a Controller receives an order creation request, checks that form data is properly formatted, calls the order creation service, and redirects to the detail page. Yet whether the customer is eligible to buy the product, what the final price is, whether a discount code is valid, and how inventory is updated are business decisions.

This lesson clarifies that boundary in Java web applications, covering how to structure Controllers, application services, and Models through form handling, errors, access control, transactions, and testing.

## 1. Two Kinds of Work with Different Purposes

### 1.1. Orchestrating requests and responses

The Controller operates at the communication boundary between the client and the application. Common responsibilities include:

- Mapping URLs and HTTP methods to the right operations.
- Reading path parameters, query parameters, headers, or bodies.
- Binding request data into form objects or DTOs.
- Checking input format at the request boundary.
- Retrieving the authenticated identity from the security context.
- Converting data into commands or parameters meaningful to the use case.
- Calling the appropriate application service or business function.
- Translating results into view models, HTTP statuses, JSON, or redirects.
- Mapping errors appropriately for the protocol and client experience.

These tasks answer the question: **How should this request be received, where should it be routed, and how should the response be formed?**

### 1.2. Executing business rules

Business rules belong to the Model, domain objects, domain services, or business components the application uses. Examples include:

- Allowing order cancellation only when the order is in a cancellable state.
- Disallowing order quantities exceeding available supply.
- Applying discount codes according to policy terms, expiration, and limits.
- Calculating taxes and totals according to financial rules.
- Allowing payment status transitions only along valid states.
- Determining whether a customer qualifies for a benefit.

These tasks answer the question: **Does the application allow this action, and what is the correct outcome according to the rules?**

| Criterion | Orchestration | Business rule execution |
|---|---|---|
| Goal | Connect request, use case, and response | Protect application rules and state |
| Data of concern | URL, HTTP method, headers, request DTO, response | Business domain state, policies, and related data |
| Typical decisions | Choose service, view, redirect, or HTTP status | Whether action is valid, what values must be computed |
| Appropriate dependencies | Web framework, request/response contracts, application service | Domain objects, policies, and required data access ports |
| How to test | Request is bound, service is called, response is chosen properly | Rules behave properly across varying states and inputs |

An `if` statement is not automatically a business rule. For example, `if (errors.hasErrors()) return "orders/new";` is form error orchestration. Conversely, `if (order.getStatus() == CANCELLED) ...` to decide whether cancellation is allowed is a business rule, even though it is only one condition.

## 2. Distinguishing the Controller and Application Service

In an MVC application, the Controller and application service can both participate in orchestration, but at two different scopes.

- **The Controller orchestrates web communication:** receives requests, converts data, invokes use cases, and selects HTTP or View responses.
- **The application service orchestrates the use case:** coordinates required business steps, invokes domain objects, repositories, or service ports, and manages transaction scope as designed.
- **The domain model executes rules:** protects invariants, checks preconditions, and decides business behavior.

An application service is not a fourth role in MVC. It is a common way to organize the application layer so the Controller does not have to coordinate multiple business steps itself. In small applications, some steps can be performed directly by domain objects; there is no need to create a service if it does not clarify responsibilities.

~~~mermaid
flowchart TD
    U[Client / Browser] --> C[Controller]
    C -->|Command| A[Application Service]
    A --> D[Domain Model / Policy]
    A <--> R[Repository]
    D -->|Business outcome| A
    A -->|Use case result| C
    C -->|View model / HTTP response| V[View or Client]
~~~

Example with order cancellation:

1. The Controller receives `POST /orders/{id}/cancel`.
2. The Controller retrieves the authenticated user, constructs a command, and calls `CancelOrderService`.
3. The application service loads the order and coordinates the cancellation operation.
4. The domain model checks whether the current state allows cancellation.
5. The repository persists the new state within an appropriate transaction scope.
6. The Controller receives the result and redirects to the detail page or returns JSON.

The Controller knows this is a POST request and needs a redirect. The domain model knows which states are cancellable. Each part answers a different kind of question.

## 3. Signs That a Controller Is Executing Business Logic

A Controller may need a few lines of conditionals to handle a request. However, if it becomes the owner of application policies or invariants, the boundary has blurred.

### 3.1. The Controller calculates prices or benefits itself

Inappropriate example:

~~~java
@PostMapping("/orders")
public String create(OrderForm form) {
    Product product = productRepository.findById(form.getProductId())
            .orElseThrow();

    BigDecimal total = product.getPrice()
            .multiply(BigDecimal.valueOf(form.getQuantity()));

    if ("SAVE10".equals(form.getCouponCode())) {
        total = total.multiply(new BigDecimal("0.90"));
    }

    Order order = new Order(product, form.getQuantity(), total);
    orderRepository.save(order);
    return "redirect:/orders/" + order.getId();
}
~~~

The Controller fetches data, calculates pricing, applies a discount code, creates order state, and saves data. If an API or background job also creates orders, they may end up duplicating the formula.

### 3.2. The Controller decides state transitions itself

~~~java
if (order.getStatus() == OrderStatus.PENDING) {
    order.setStatus(OrderStatus.CANCELLED);
    orderRepository.save(order);
}
~~~

If the order cancellation rule lives only in the Controller, another entry point can change state without enforcing the same conditions. The rule should be protected in domain object behavior or a business service.

### 3.3. The Controller reaches deep into persistence

Common warning signs:

- The Controller writes raw SQL or constructs complex queries.
- The Controller opens connections and manages transactions manually for a use case.
- The Controller knows table details, ORM relationships, or storage mechanisms.
- Multiple Controllers duplicate the same sequence of queries and updates.

Data access should normally go through a repository or suitable abstraction. The application service orchestrates the use case and transaction; the repository handles reading/writing. Not every application needs a separate repository if the framework already provides a suitable abstraction, but the Controller should not be tied to storage details.

### 3.4. The Controller contains many rule branches

A long Controller method branching on customer type, order status, discount policy, shipping region, and payment method is a sign worth investigating. Some branches may be orchestration, yet conditions deciding entitlements or state generally belong to business logic.

### 3.5. The Controller is hard to test without full infrastructure

If testing a fee calculation rule requires booting a web server, session, database, and template engine, the rule has likely been tied to the web boundary. Rules should be testable using domain inputs and domain state.

## 4. Conditions Allowed Inside a Controller

Do not interpret this boundary rigidly as meaning a Controller cannot contain any conditionals at all. A Controller needs to check certain conditions to manage communication.

| Condition or operation | Usually belongs in Controller | Reason |
|---|---:|---|
| Request missing required parameter or malformed | Yes | Checking input contract |
| Binding error, quantity cannot parse as integer | Yes | Data reception failure |
| Selecting View when form has errors | Yes | Response orchestration |
| Selecting redirect after order created | Yes | HTTP flow orchestration |
| Mapping business errors to error page or HTTP status | Yes | Translating outcome to protocol |
| Quantity must exceed 0 per ordering rule | Business must protect | Condition of order creation action |
| Quantity must not exceed available stock | Business | Depends on inventory state |
| Discount code is active and applicable | Business | Depends on policy and validity window |
| Orders may only be cancelled in certain states | Business | Protecting order lifecycle |
| Total must be calculated per tax policy | Business | Affects financial obligations |

A rule can be checked early across layers to improve user experience, yet one business component must bear final responsibility. For example, form validation may reject a quantity of 0, while the Model must still enforce valid quantities because the use case can be called from an API or background task.

## 5. Good Example: Controller Orchestrates, Business Logic Decides

We can split order creation into a form object, command, Controller, application service, and domain model. This example follows Spring MVC style; classes and annotations should be adapted to the actual framework version.

### 5.1. Form object defines the form contract

~~~java
public class CreateOrderForm {
    @NotBlank
    private String productId;

    @NotNull
    @Positive
    private Integer quantity;

    private String couponCode;

    // Getters and setters
}
~~~

The form object describes the data the client is permitted to send. Binding and validation can catch missing fields, wrong types, or non-positive quantities before invoking the use case. Never bind all fields of an order entity directly from the client, as clients could supply fields like price, status, creator, or permissions they have no authority to decide.

### 5.2. Command describes business intent

~~~java
public record CreateOrderCommand(
        String customerId,
        String productId,
        int quantity,
        String couponCode
) {}
~~~

The command carries no HTTP details. It describes the information needed to carry out the order creation use case. `customerId` comes from the server-side authenticated identity rather than trusting an arbitrary form-submitted value.

### 5.3. Controller receives, invokes, and responds

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderService createOrderService;

    public OrderController(CreateOrderService createOrderService) {
        this.createOrderService = createOrderService;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateOrderForm form,
            BindingResult errors,
            @AuthenticationPrincipal CurrentUser currentUser
    ) {
        if (errors.hasErrors()) {
            return "orders/new";
        }

        CreateOrderCommand command = new CreateOrderCommand(
                currentUser.customerId(),
                form.getProductId(),
                form.getQuantity(),
                form.getCouponCode()
        );

        OrderReceipt receipt = createOrderService.create(command);
        return "redirect:/orders/" + receipt.orderId();
    }
}
~~~

The Controller performs tasks belonging to the web boundary:

- Receiving the form and checking binding/validation errors.
- Obtaining user identity from the authentication context.
- Converting the form into a command.
- Invoking the order creation use case.
- Selecting the redirect URL upon success.

The Controller does not compute prices, verify coupon codes, or update stock. If a business error occurs, it can be mapped to an appropriate message via an exception handler or application error mechanism.

In Spring MVC, `BindingResult` must immediately follow the parameter annotated with `@Valid` or `@Validated` to receive its binding errors. The example assumes the user is authenticated and `CurrentUser` is a principal provided by the application.

### 5.4. Application service orchestrates the use case

~~~java
@Service
public class CreateOrderService {
    private final ProductRepository products;
    private final OrderRepository orders;
    private final PricingPolicy pricingPolicy;

    public CreateOrderService(
            ProductRepository products,
            OrderRepository orders,
            PricingPolicy pricingPolicy
    ) {
        this.products = products;
        this.orders = orders;
        this.pricingPolicy = pricingPolicy;
    }

    @Transactional
    public OrderReceipt create(CreateOrderCommand command) {
        Product product = products.getRequired(command.productId());
        product.reserve(command.quantity());

        Money total = pricingPolicy.calculate(
                product,
                command.quantity(),
                command.couponCode()
        );

        Order order = Order.create(
                command.customerId(),
                product,
                command.quantity(),
                total
        );

        products.save(product);
        orders.save(order);
        return new OrderReceipt(order.getId());
    }
}
~~~

The application service orchestrates the steps of the use case: loading the product, invoking the pricing policy, creating the order, and saving the order inside a transaction. It should not become a utility class containing every rule. Invariants belonging to an order or product should be guarded by domain objects; standalone policies can be expressed as domain services or policy objects.

In this example, `product.reserve(quantity)` is a business behavior on the product: it must reject invalid quantities or amounts exceeding available supply and update the reserved quantity. When concurrent requests can reserve the same product simultaneously, the repository needs locking or conditional/versioned updates to prevent two transactions from reading the same stock level and overselling inventory.

The `@Transactional` annotation here illustrates a transaction boundary. Actual transaction configuration depends on the framework, data store, and operations needing consistency. With concurrent stock reservation, simply reading quantity before saving the order can hit a race condition; atomic updates, locking, or an appropriate consistency strategy is required.

### 5.5. Domain model executes rules

~~~java
public class Order {
    private OrderStatus status;

    public void cancel() {
        if (status != OrderStatus.PENDING) {
            throw new OrderRuleViolation(
                    "Only pending orders can be cancelled"
            );
        }

        status = OrderStatus.CANCELLED;
    }
}
~~~

The cancellation rule lives where order status is owned. The Controller does not need to know every detail of the order lifecycle; it simply calls the use case. The application service loads the entity, calls `order.cancel()`, and saves the result in an appropriate transaction.

## 6. Orchestrating Multiple Steps Without Turning the Controller into Business Logic

A use case may need to coordinate multiple steps. For instance, confirming an order might:

1. Load the order.
2. Check whether the requester has permission to act on the order.
3. Check confirmation preconditions.
4. Reserve stock or confirm payment.
5. Transition the order state.
6. Persist changes and emit an event.

These steps do not need to live in the Controller. The Controller simply receives the request and calls a use case like `ConfirmOrderService.confirm(command)`. The application service sequences the required collaborators; domain objects or policies decide business conditions.

~~~mermaid
sequenceDiagram
    actor User as User
    participant C as OrderController
    participant A as ConfirmOrderService
    participant O as Order Model
    participant P as Payment Gateway
    participant R as OrderRepository

    User->>C: POST /orders/{id}/confirm
    C->>C: Validate request and get principal
    C->>A: confirm(command)
    A->>R: Load order
    R-->>A: Order
    A->>O: Check / confirm state
    O-->>A: Rule result
    A->>P: Confirm payment (if use case requires)
    P-->>A: Payment outcome
    A->>R: Save changes
    A-->>C: Use case result
    C-->>User: Redirect or HTTP response
~~~

The diagram is a high-level illustration. In real systems, do not hold a database transaction open for a long time just waiting on an external service. Payments, event publishing, and state updates may need dedicated consistency designs such as outbox, saga, or compensating workflows depending on requirements. The key point of this lesson is that the Controller should not own this chain of business policies itself.

## 7. Error Handling: Controller Maps, Business Logic Detects

Errors come from multiple sources and should not be merged into a single category.

| Error category | Example | Primary detection point | Possible response |
|---|---|---|---|
| Binding / format | Quantity is not an integer | Request boundary, Controller | Return form with error or HTTP 400 |
| Input validation | Missing product ID, non-positive quantity | Form DTO and validation | Return form or HTTP 400 |
| Business rule | Delivered order cannot be cancelled | Model / domain service | Business message or HTTP 409 |
| Resource not found | No order with submitted ID | Application service / repository | HTTP 404 or not-found page |
| Insufficient permissions | User may not view this order | Authorization mechanism / use case | HTTP 403 or appropriate response |
| Technical error | Database unavailable | Infrastructure | HTTP 500 with safe message and internal log |

The Model or business service can return a failure result or throw a semantically meaningful business exception. The Controller or exception handler converts that outcome into a protocol response. Never let the Model return `HttpServletResponse`, HTTP status codes, or HTML directly.

Example of centralized error mapping:

~~~java
@ControllerAdvice
public class WebExceptionHandler {
    @ExceptionHandler(OrderRuleViolation.class)
    public String handleOrderRuleViolation(
            OrderRuleViolation exception,
            Model model
    ) {
        model.addAttribute("message", exception.getMessage());
        return "orders/error";
    }

    @ExceptionHandler(OrderNotFound.class)
    public ResponseEntity<Void> handleOrderNotFound() {
        return ResponseEntity.notFound().build();
    }
}
~~~

This is an abbreviated example; an application typically needs separate handlers for HTML and APIs, stable error codes or localized messages, and must avoid exposing stack traces or internal details to clients.

## 8. Authorization Is Not the Same as Business Rules

Controllers or security filters can participate in authentication and authorization at the request boundary. Still, distinguish:

- **Authentication:** Who is sending the request?
- **Authorization:** Is that principal permitted to access the resource or perform the action?
- **Business rules:** Even when authorized, is this operation valid given the current state and business policies?

For example, a staff member has permission to cancel orders, yet can only cancel when the order has not shipped. Permission to cancel is an access policy; the order state condition is a business rule. Both must be enforced on the server.

Never rely on the View hiding a cancel button to conclude a request cannot happen. Clients can invoke endpoints directly. Likewise, do not trust `customerId`, `role`, or `isAdmin` sent by a form; retrieve identity and permissions from a trusted authentication context.

## 9. Questions to Tell Whether Code Is Orchestration or Business Logic

When reviewing a block of code in a Controller, ask:

1. Is this code passing data between request, service, and response, or deciding what is valid in the business domain?
2. Must this decision be identical when called from Web, API, batch jobs, or another use case?
3. If the URL, HTTP method, or template changes, should this rule change?
4. If a business policy changes, would multiple Controllers need edits?
5. Can this code be tested with domain state without constructing an HTTP request?
6. Does this code depend on current entity state, policies, entitlements, or invariants?

If the goal is converting data and picking a response, the code usually belongs to orchestration. If the goal is determining whether an action is permitted, computing business values, or protecting state, the code belongs to the Model or business components.

Some flows involve both kinds of work. In those cases, separate them: the Controller performs binding and calls the use case; the Model evaluates rules and returns an outcome; the Controller maps that outcome into a response.

## 10. Testing Each Responsibility Separately

Clear boundaries help you choose the right kind of test.

### 10.1. Unit tests for business rules

Test domain objects or policies with cases such as:

- Orders in `PENDING` state can be cancelled.
- Orders in `SHIPPED` state cannot be cancelled.
- Expired discount codes are rejected.
- Quantities exceeding stock cannot be ordered.
- Final prices are calculated accurately per policy.

These tests need no HTTP requests, Controllers, or template engines.

### 10.2. Unit tests for application services

Verify that the service calls the right repositories, policies, and collaborators, and handles outcomes and errors according to the use case. You can use fakes or mocks for external dependencies, while still needing integration tests for real transactions and storage.

### 10.3. Web tests for Controllers

Verify:

- URLs and HTTP methods map to the right handlers.
- Forms bind properly and validation errors return the right View.
- Commands are constructed from verified data.
- Application services are called with expected data.
- Success results produce the right redirect or response.
- Business errors map to the right responses.

### 10.4. Integration tests for use cases

Verify full flows with a test database, transactions, and required adapters. Pay special attention to concurrent operations like reserving stock or updating state to verify the application does not corrupt data under concurrent requests.

## 11. Common Misconceptions

### "Controllers must contain zero logic"

Controllers need orchestration logic. Checking binding errors, selecting Views, building redirects, or mapping errors is legitimate work. What to avoid is letting the Controller own business policies.

### "Every condition must go into the Model"

Protocol conditions such as missing parameters, type mismatches, or binding errors belong to the request boundary. There is no need to push these HTTP details into the Model. Business rules must be protected in the Model even if the Controller performs preliminary checks.

### "Application service and domain model are the same thing"

The application service orchestrates a use case and its collaborators. The domain model holds state, behavior, and domain invariants. Some applications use domain services or policies for rules that do not belong to a single entity.

### "Moving code to a Service solves everything"

If an `OrderService` is just a second Controller with conditionals, queries, and formatting mixed together, the class name does not improve the boundary. Clearly separate use case orchestration, domain rules, data access, and responses.

### "Controller validation is enough to protect business logic"

Clients can call use cases through multiple entry points. Form validation provides early feedback, yet the Model must still guard invariants and business conditions.

## 12. Controller Review Checklist

- [ ] The Controller handles only request/response details and communication orchestration.
- [ ] Request data is bound into form objects or DTOs with appropriate fields.
- [ ] User identity comes from the authentication context, not client-supplied values.
- [ ] The Controller converts data into clear commands or use case parameters.
- [ ] Pricing, entitlement, state, and precondition rules are enforced in business components.
- [ ] Application services orchestrate use cases and transactions when needed.
- [ ] The Controller does not write queries or manage storage details directly.
- [ ] Binding errors, business errors, and technical errors are distinguished.
- [ ] Results are mapped into appropriate Views, redirects, or HTTP responses.
- [ ] Separate tests exist for business rules and HTTP orchestration.

## Conclusion

The Controller is responsible for communication orchestration: receiving requests, checking input contracts, obtaining authentication context, invoking use cases, and selecting responses. The application service orchestrates use case steps; the Model and business components decide what is valid, compute outcomes, and protect state. When this boundary is clear, the same rules can serve Web, API, and background tasks, errors map cleanly to each channel, and components can be tested independently. Evaluate code by asking whether it is translating data or making business decisions so that every responsibility sits in the right place.
