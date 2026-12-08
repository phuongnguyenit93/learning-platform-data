# Controller Contains All Business Rules

In the **MODEL_VIEW_CONTROLLER** module, the Controller is the entry point for external interactions and routes requests to the appropriate handler. In web applications, the Controller typically works with HTTP: receiving path/query parameters, binding forms or JSON, retrieving the authenticated identity, invoking a use case, and returning a View or response. A common mistake is letting the Controller execute all business rules, query data, update state, check permissions, and format messages directly.

When that happens, the Controller becomes the container for nearly all application behavior. The class bloats, becomes hard to test, is difficult to reuse across multiple interfaces, and easily produces inconsistent rules between endpoints. A more sustainable structure is to keep the Controller focused on the HTTP boundary, move the orchestration of a business action into the application layer (application service/use case), and place invariants and behaviors belonging to business objects inside the Model.

A thin Controller does not mean a Controller that does nothing. It still converts input data, handles protocol-level results, chooses responses, and maps errors appropriately. What should be avoided is turning it into the place where the system's business decisions are made.

## 1. Recognizing When a Controller Holds Too Many Responsibilities

A Controller may start simple with just a few handlers. Over time, each handler gains another condition, query, calculation, or update operation. Common signs include:

- A handler method contains many `if`/`else` branches describing business state.
- The Controller directly calls multiple repositories to coordinate a single action.
- The Controller calculates prices, fees, limits, statuses, or allowed state transitions itself.
- The same rule is repeated across multiple Controllers or endpoints.
- The Controller opens transactions itself or manages multi-step data updates.
- The Controller contains code for sending emails, publishing events, calling payments, or integrating with external services.
- The Controller has to know too many details about entities and database relationships.
- Unit tests for business rules are forced to initialize Spring MVC, requests, or mock numerous web components.
- Changing one rule forces edits across many handlers.

A long handler is not necessarily wrong if most of its code is just request/response mapping. Conversely, a short handler can still have misplaced responsibilities if it decides an important rule itself. Look at what the Controller decides, rather than just counting lines.

## 2. Example of a Bloated Controller

Suppose there is an order creation endpoint. The Controller receives the request, looks up the customer and product, checks selling status, calculates the total, checks the credit limit, creates the order, updates inventory, and sends an email:

~~~java
@PostMapping("/orders")
public String createOrder(
        @ModelAttribute OrderForm form,
        Authentication authentication,
        Model model) {

    User user = userRepository.findByUsername(authentication.getName())
            .orElseThrow();
    Product product = productRepository.findById(form.getProductId())
            .orElseThrow();

    if (!product.isActive()) {
        model.addAttribute("error", "Product is no longer available for sale.");
        return "orders/new";
    }

    if (form.getQuantity() <= 0 || form.getQuantity() > product.getStock()) {
        model.addAttribute("error", "Invalid quantity.");
        return "orders/new";
    }

    BigDecimal total = product.getPrice()
            .multiply(BigDecimal.valueOf(form.getQuantity()));

    if (total.compareTo(user.getCreditLimit()) > 0) {
        model.addAttribute("error", "Credit limit exceeded.");
        return "orders/new";
    }

    Order order = new Order(user, product, form.getQuantity(), total);
    orderRepository.save(order);
    product.decreaseStock(form.getQuantity());
    productRepository.save(product);
    emailService.sendOrderConfirmation(user, order);

    return "redirect:/orders/" + order.getId();
}
~~~

This snippet may work in a small application, but many important decisions are tightly coupled to the protocol and web framework. If a mobile app, another API, or a background job also needs to create an order, they may have to duplicate these conditions. When a rule changes, the copies may not be updated in sync.

In addition, saving the order and decreasing inventory require clear transaction boundaries and concurrency handling. Sending an email within the same request flow also causes email service latency and failures to affect the response directly. These concerns belong to use case design and application infrastructure, and should not be solved by adding more branches to the Controller.

## 3. Distinguishing Layer Responsibilities

A common division in an MVC application:

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| Controller | Receive HTTP, bind data, get principal, invoke use case, choose View/status/redirect | Receive `OrderForm` and return confirmation page |
| Request DTO/Form | Describe data the client is allowed to send and structural validation | `productId`, `quantity`, shipping address |
| Application service / Use case | Orchestrate a business action, manage transactions, call domain and dependency ports | `CreateOrderUseCase` |
| Domain Model | Protect invariants and business behavior belonging to the object | `Order` confirms or cancels according to state |
| Domain service | Hold business rules coordinating multiple objects that do not naturally belong to one entity | Multi-factor pricing policy |
| Repository | Provide persistence and retrieval for aggregates/entities | Find product, save order |
| View / Response DTO | Present data prepared for the recipient | `OrderConfirmationView` |

Not every project needs every layer. A simple use case might only call one repository; a small rule can live directly inside an entity. What matters is placing each decision where there is enough context and responsibility to protect it.

## 4. A Thinner Controller After Extracting the Use Case

The Controller handles only HTTP input and output:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderUseCase createOrder;

    public OrderController(CreateOrderUseCase createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") OrderForm form,
            BindingResult bindingResult,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes redirectAttributes) {

        if (bindingResult.hasErrors()) {
            return "orders/new";
        }

        OrderId orderId = createOrder.execute(
                principal.userId(),
                new CreateOrderCommand(form.productId(), form.quantity())
        );

        redirectAttributes.addFlashAttribute(
                "message", "Order has been created."
        );
        return "redirect:/orders/" + orderId.value();
    }
}
~~~

The Controller still performs HTTP responsibilities: receiving the form, checking binding/validation errors, extracting the identity from the security context, converting data into a command, and choosing the redirect. It does not decide whether the product is for sale, how the price is calculated, or how stock is deducted.

The use case orchestrates the action:

~~~java
public record CreateOrderCommand(long productId, int quantity) {}

public class CreateOrderUseCase {
    private final UserRepository users;
    private final ProductRepository products;
    private final OrderRepository orders;
    private final OrderPricing pricing;

    public CreateOrderUseCase(
            UserRepository users,
            ProductRepository products,
            OrderRepository orders,
            OrderPricing pricing) {
        this.users = users;
        this.products = products;
        this.orders = orders;
        this.pricing = pricing;
    }

    @Transactional
    public OrderId execute(UserId userId, CreateOrderCommand command) {
        User user = users.findById(userId)
                .orElseThrow(UserNotFoundException::new);
        Product product = products.findById(command.productId())
                .orElseThrow(ProductNotFoundException::new);

        Money total = pricing.calculate(product, user, command.quantity());
        Order order = Order.create(user, product, command.quantity(), total);
        product.reserve(command.quantity());
        Order savedOrder = orders.save(order);
        products.save(product);

        return savedOrder.id();
    }
}
~~~

This is an illustrative structural example. In a real application, ID types, currency, transactions, and inventory concurrency handling must fit the domain and database. The use case keeps the business sequence in one place; entities or domain services still enforce the specific rules.

## 5. Placing Rules in the Right Place: Application Service or Domain Model?

Extracting code from the Controller is not enough. If all conditions are moved into one giant service, the problem merely changes its name from Fat Controller to God Service.

Distinguish between them:

### Application service orchestrates the use case

An application service describes an action the system provides. It typically:

- Determines what data needs to be loaded.
- Calls domain methods or domain services.
- Manages transaction boundaries.
- Calls repositories and integration ports.
- Coordinates events or side tasks after business logic completes.
- Returns results at a level appropriate for the caller.

An application service generally should not contain every detailed domain calculation and condition. It coordinates the objects responsible for enforcing those rules.

### Entity/Aggregate protects its own invariants

For example, an order can only be confirmed when it is in a pending state:

~~~java
public class Order {
    private OrderStatus status;

    public void confirm() {
        if (status != OrderStatus.PENDING) {
            throw new InvalidOrderStateException(
                    "Only pending orders can be confirmed."
            );
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

This rule belongs to `Order` because it protects the valid state of the order itself. If the Controller checked the state before calling a setter, another caller could bypass that condition.

### Domain service handles rules involving multiple objects

Some rules do not naturally belong to a single entity. For example, a pricing policy depends on the product, customer segment, timing, and promotions. This can be represented by a domain service or policy:

~~~java
public interface OrderPricing {
    Money calculate(Product product, User customer, int quantity);
}
~~~

A domain service should represent a meaningful business rule, not serve as a dumping ground for unrelated utility functions.

## 6. Distinguishing Input Validation from Business Rules

One reason Controllers bloat is that every kind of check is written inside the handler. Separate at least three groups:

| Check Group | Example | Appropriate Location |
| --- | --- | --- |
| Request structure/format | Required fields, quantity is a positive integer, valid email format | Request DTO, Bean Validation, or form validator |
| Business rules | Cannot place an order when a product is discontinued; delivered orders cannot be cancelled | Domain Model, domain policy, or use case |
| Access permissions | Users may only view or edit orders within their permitted scope | Security layer and server-side use case/policy |

Bean Validation catches malformed input data before calling the use case:

~~~java
public record OrderForm(
        @NotNull Long productId,
        @NotNull @Positive Integer quantity
) {}
~~~

However, `@Positive` does not prove that the quantity is available in stock. Inventory status may change after the form is displayed; the use case/domain must recheck it during execution. Similarly, a form having a valid `productId` does not mean the user has permission to act on every product.

Do not place important business rules solely in JavaScript or HTML validation. The client can be bypassed or replaced; the server must enforce the rules.

## 7. Setting Transaction Boundaries at the Use Case

The Controller generally should not control transactions for a business workflow. The appropriate transaction boundary usually belongs in the application service/use case because that is where the system knows which data operations must remain consistent together.

For example, creating an order may require:

1. Loading the customer and product.
2. Verifying order placement conditions.
3. Reserving or decreasing inventory.
4. Creating the order and order lines.
5. Recording business events to be emitted.

If database changes must succeed or fail together, the use case can run within a transaction. However, do not keep a transaction open while calling slow external services such as email or payment gateways. For integrations requiring durability, consider an outbox pattern or an appropriate saga workflow.

When multiple requests may place orders concurrently, a simple stock check in the Controller or an unlocked read-then-write can cause overselling. An appropriate consistency mechanism is needed, such as conditional updates, optimistic/pessimistic locking, or domain-level reservations.

## 8. Handling Errors Without Stuffing More Branches into the Controller

A bloated Controller often contains repetitive blocks for handling not-found data, invalid states, permission errors, or integration failures. You can let the use case emit meaningful business results or exceptions, then map them to HTTP at the web boundary.

Example:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    ResponseEntity<ApiError> handleNotFound(ProductNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ApiError("PRODUCT_NOT_FOUND", "Product not found."));
    }

    @ExceptionHandler(InvalidOrderStateException.class)
    ResponseEntity<ApiError> handleConflict(InvalidOrderStateException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ApiError(
                        "INVALID_ORDER_STATE",
                        "Order cannot transition to this state."
                ));
    }
}
~~~

For HTML forms, you can use `ControllerAdvice` or a form-specific error-handling mechanism to return the appropriate page. Do not turn every error into HTTP 200 or expose internal information such as SQL, stack traces, or tokens. Error codes and public messages should be stable, while technical details are logged in a controlled manner.

Not every exception should be handled the same way. Form validation errors typically need to return the View with field-level errors; missing resources may return 404; state conflicts may return 409; unexpected system errors should be handled centrally and recorded.

## 9. Authorization Should Not Depend on a Single UI or Controller

The Controller is an appropriate boundary to require authentication and can apply endpoint-level permission checks. However, an important resource access rule should not exist solely in a button or a single handler if the same use case can be invoked from an API, a background job, or another adapter.

For example, viewing the current user's order should obtain `UserId` from the authenticated principal and query within that scope:

~~~java
@GetMapping("/my/orders/{id}")
public OrderDetailView detail(
        @PathVariable long id,
        @AuthenticationPrincipal AppPrincipal principal) {
    return orderQuery.getForOwner(new OrderId(id), principal.userId());
}
~~~

The use case/query must continue scoping data by owner or tenant. Do not trust an `ownerId` sent by the client. If an admin role is allowed to view others' orders, that is a separate policy that must be checked explicitly.

## 10. Testing When Responsibilities Are Separated

When business logic lives in the Controller, tests often have to construct a request context, mock repositories, and verify many framework details. After separating use cases and domain behavior, each layer can be tested according to its responsibility:

| Test Type | What to Verify |
| --- | --- |
| Domain unit test | Invariants, state transitions, and business calculations |
| Use case unit test | Orchestration sequence, repository/gateway calls, and outcomes |
| Controller test | Routes, binding, validation, principal, status, redirects, and ViewModel |
| Repository/integration test | Queries, transactions, and real data updates |
| End-to-end test | User flows through the UI and major components |

Example unit test for an `Order` invariant:

~~~java
@Test
void deliveredOrderCannotBeCancelled() {
    Order order = OrderFixture.delivered();

    assertThrows(
            InvalidOrderStateException.class,
            order::cancel
    );
}
~~~

This example checks the rule without initializing Spring MVC. A separate Controller test can verify that a valid POST invokes the use case with the user ID taken from the principal and the command built from the form.

Do not just verify that the Controller calls a service. Verify behavior and outcomes at the layer that owns the rule—for example, that stock never goes negative, an order does not make an invalid state transition, or a user cannot view resources outside their scope.

## 11. Refactoring a Large Controller Step by Step

There is no need to rewrite the entire module at once. You can refactor incrementally by flow:

1. **Isolate one use case:** choose a handler with many business branches or one needed by multiple endpoints.
2. **Document current behavior:** inputs, permissions, conditions, data changes, errors, and responses.
3. **Extract the request DTO/form:** keep only the fields the client is allowed to send.
4. **Create an explicit command/query:** represent the action the application layer needs to perform.
5. **Move orchestration to the use case:** load data, invoke domain behavior, manage transactions, and return results.
6. **Move invariants back to the Model:** let the entity/domain policy protect valid state itself.
7. **Keep the Controller as an HTTP adapter:** binding, getting the principal, calling the use case, and mapping the response.
8. **Add boundary tests:** domain/use case unit tests and controller tests for the protocol.
9. **Remove old code:** delete the migrated queries, calculations, and business branches so you do not maintain two sources of truth.
10. **Repeat with the next use case:** only extract additional classes when there is a clear responsibility.

A safe approach is to keep routes and response contracts unchanged during the initial refactor. That way, changes stay focused on internal structure and before/after behavior is easier to compare.

## 12. Example Directory Structure by Use Case

A simple structure can be organized by feature:

~~~text
orders/
  web/
    OrderController.java
    OrderForm.java
    OrderViewMapper.java
  application/
    CreateOrderUseCase.java
    CreateOrderCommand.java
    GetOrderQuery.java
  domain/
    Order.java
    OrderItem.java
    OrderPricing.java
    InvalidOrderStateException.java
  persistence/
    JpaOrderRepository.java
~~~

Package naming and splitting depend on project scale. A small project may not need many subpackages; a large project may split by bounded context or feature. What must be preserved is the dependency direction: the web layer knows the application contract; application coordinates domain and ports; domain does not depend on Spring MVC, HTTP, or the template engine.

## 13. Common Wrong Fixes

| Fix Attempt | Potential Problem | Appropriate Approach |
| --- | --- | --- |
| Moving all Controller code into one giant service | Only renames the class; the service still holds all responsibilities | Split use cases and domain behavior by responsibility |
| Creating a service for every line of code | Too many pass-through classes, hard to trace flow | Split only when there is a clear business boundary or testing/reuse reason |
| Putting every rule into entities | Entities may depend on external services or coordinate too many aggregates | Use application/domain services for appropriate rules |
| Putting all validation in the Controller | Rules are duplicated and do not apply to other callers | Separate request validation from domain invariants |
| Letting the View decide permissions | Can be bypassed via direct requests | Enforce authorization server-side |
| Using repositories directly in every handler | Data workflows become scattered | Use cases orchestrate data access |
| Keeping transactions in the Controller | Business boundaries are hard to reuse and test | Place transactions around use cases |
| Catching all exceptions and returning a generic error page | Loses error semantics and hides programming bugs | Map errors purposefully at the adapter |

## 14. Checklist for Identifying a Thin, Clear-Responsibility Controller

When reviewing a Controller, ask yourself:

- Does the handler primarily receive data, call a use case, and build a response?
- Does input data use a dedicated form object/DTO instead of binding directly to an entity?
- Is the user identity obtained from the authenticated security context?
- Can the business rules be invoked from another adapter without duplication?
- Does the Domain Model protect important state transitions and invariants itself?
- Are transactions placed at the appropriate use case boundary?
- Can business errors be mapped to HTTP/View without repeating logic in every handler?
- Can unit tests for business rules run without a web framework?
- Does the Controller avoid depending directly on too many repositories and external services?
- Does splitting classes make the processing flow clearer, or does it just add forwarding layers?

There is no need to force every Controller to have literally one call. A handler can coordinate several protocol steps such as binding, flash messages, redirects, or setting headers. The criterion is that business rules have a clear owner and can be tested independently.

## 15. Workflow for Designing an MVC Request with Clear Boundaries

When implementing a new feature, follow this flow:

1. Define the request and response contracts.
2. Identify the data the client is allowed to send and create an appropriate DTO/form.
3. Authenticate the request, obtain the principal, and enforce permissions on the server.
4. Convert the data into a command or query with business meaning.
5. Invoke the use case to orchestrate the workflow.
6. Let the Model/domain policy protect invariants and execute business behavior.
7. Use repositories and gateways through defined application boundaries.
8. Manage transactions and side effects at the use case.
9. Map results/errors to a ViewModel or response DTO at the web adapter.
10. Test domain, use case, Controller, and integration flows according to their responsibilities.

With this organization, the Controller remains the entry point of the MVC application without becoming the only place that understands business logic. The application layer can serve multiple adapters; the Model protects rules; the View receives only the data appropriate for presentation.

## Conclusion

Putting all business rules inside the Controller makes an application hard to change, hard to test, and prone to inconsistent behavior across endpoints. Keep the Controller in its role as an HTTP adapter: receiving and structurally validating requests, retrieving the authenticated identity, invoking a use case, and returning a View or response. The application layer orchestrates actions and transactions; the Model or domain policies protect invariants; repositories manage data access. Separating responsibilities by use case and testing at the right boundaries keeps an MVC application maintainable without mechanically multiplying classes.
