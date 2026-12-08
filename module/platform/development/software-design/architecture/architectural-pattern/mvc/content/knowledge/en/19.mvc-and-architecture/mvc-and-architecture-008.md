# Multiple Interfaces Sharing a Set of Use Cases

An application can deliver the same business capabilities through multiple interfaces: customers placing orders on a website, staff processing orders in an admin portal, a mobile app creating orders via an API, or a partner system sending integration requests. These interfaces differ in how they receive input, authenticate, navigate, and present results, yet they may share the same business operations such as creating an order, cancelling an order, viewing details, or checking status.

If each interface re-implements business rules itself, versions quickly drift apart: the website checks inventory while the API forgets to check; the admin portal updates status one way while the mobile app does it another way; errors and access permissions also become inconsistent. A good design lets separate Controllers or adapters translate requests into application commands and then invoke shared use cases. Business logic and transactions execute once in the application layer; each interface independently converts the result into HTML, JSON, or an appropriate format.

In MVC, the Controller is the boundary between the interface and processing. When multiple interfaces exist, each interface can have its own Controller, but Controllers do not need their own copies of business logic. They share a set of use cases with clear contracts.

## 1. The multi-interface problem

Consider an order management system with four interfaces:

| Interface | Users | Interaction style |
|---|---|---|
| Customer website | Shoppers | HTML forms, sessions, redirects |
| Admin portal | Operations staff | HTML, data tables, administrative actions |
| Mobile app | Customers | JSON API, tokens, structured responses |
| Partner API | External systems | API keys/OAuth, separate contracts and versions |

All four interfaces may need to create orders. However, inputs and outputs differ:

- The website may render forms, field-level validation errors, and redirect to a detail page.
- The mobile app sends JSON and expects `201 Created` with an order code.
- The admin portal may allow staff to place orders on behalf of customers if authorized.
- The partner API needs to verify tenant, external reference ID, and retry rules.

What they share is that order-creation business logic must remain consistent: verifying permissions, products, pricing, inventory, order invariants, persisting data, and publishing required events. Differences in HTTP, forms, and presentation belong to each interface's adapter.

## 2. Dividing responsibilities

A common organization separates into three zones:

1. **Interfaces and adapters:** receive requests, authenticate via the channel's mechanism, bind data, convert into commands/queries, and present responses.
2. **Application layer:** provides use cases, orchestrates workflows, checks context-aware permissions, manages transactions, and invokes domain/repositories.
3. **Domain and persistence:** holds business rules, state, and data consistency.

```mermaid
flowchart TB
    subgraph Interfaces["Interfaces / Adapters"]
        WEB["Web MVC Controller"]
        ADMIN["Admin Controller"]
        API["Mobile REST Controller"]
        PARTNER["Partner API Adapter"]
    end
    subgraph Application["Application layer"]
        USE["CreateOrderUseCase"]
        CANCEL["CancelOrderUseCase"]
        QUERY["GetOrderDetailsQuery"]
    end
    subgraph Core["Domain and persistence"]
        POLICY["Access Policy"]
        MODEL["Order / Inventory Model"]
        REPO["Repository"]
        DB[("Database")]
    end
    WEB --> USE
    ADMIN --> USE
    API --> USE
    PARTNER --> USE
    WEB --> QUERY
    ADMIN --> QUERY
    API --> QUERY
    USE --> POLICY
    USE --> MODEL
    USE --> REPO
    QUERY --> REPO
    REPO --> DB
```

Adapters call the same use case contracts. The application layer does not need to know whether a request arrived via Thymeleaf, JSON, mobile, or a partner system. It receives business data already converted into application input types and executes the same rules.

This combines MVC with Ports and Adapters thinking: MVC organizes presentation and request control; application use cases establish behavior boundaries that multiple adapters can call. Not every project needs full hexagonal architecture, but UI-independent use case contracts reduce framework coupling.

## 3. Do not equate Controllers with use cases

A Controller handles protocols and coordinates requests. A use case describes a goal a user or system wants to accomplish.

For example:

- `POST /orders` is an HTTP route.
- `CreateOrderUseCase` is the order-creation behavior.
- `CreateOrderCommand` is the behavior's input data.
- `CreateOrderResult` is the result returned by the application.

One use case can be invoked from multiple routes or multiple interfaces. Conversely, one interface can invoke multiple use cases. Do not put business logic into each Controller method merely because routes have different names.

### Comparing two ways of organizing

| Organization approach | Consequence |
|---|---|
| Each Controller checks prices, stock, permissions, and updates orders itself | Logic is duplicated; interfaces can behave differently |
| Each Controller forwards requests to shared use cases | Rules and transactions have one coordination point; adapters focus on protocol |

This does not mean every interface must share the same Controller. An HTML Controller needs `Model`, `BindingResult`, flash attributes, and redirects; a REST Controller needs statuses, headers, and JSON. They have separate lifecycles and contracts.

## 4. Designing use case contracts

A use case contract should express a concrete action without depending on `HttpServletRequest`, `Model`, `ResponseEntity`, or UI framework classes.

Example order-creation contract:

```java
public record CreateOrderLine(
    UUID productId,
    int quantity
) {}

public record CreateOrderCommand(
    UUID customerId,
    List<CreateOrderLine> lines,
    String note
) {}

public record CreateOrderResult(
    UUID orderId,
    String orderNumber,
    OrderStatus status,
    BigDecimal total,
    String currencyCode
) {}

public interface CreateOrderUseCase {
    CreateOrderResult execute(CreateOrderCommand command);
}
```

The command is an internal contract of the application layer. HTML forms and JSON requests do not have to match the command structure; each adapter can accept its own payload and map it to the command.

### Do not pass protocol data into use cases

Avoid designs such as:

```java
// Avoid: application layer depends directly on HTTP and MVC.
public interface CreateOrderUseCase {
    ResponseEntity<?> execute(HttpServletRequest request, Model model);
}
```

Such a contract makes the use case hard to invoke from mobile, message consumers, batch jobs, or standalone tests. The application layer should use application data types and exceptions; adapters are responsible for converting them into HTTP responses or Views.

### Use separate commands and queries

State-changing operations are usually represented by commands:

- `CreateOrderCommand`
- `CancelOrderCommand`
- `ConfirmOrderCommand`

Read queries can be represented by queries:

- `GetOrderDetailsQuery`
- `ListCustomerOrdersQuery`
- `GetOrderSummaryQuery`

Commands and queries can have separate DTOs. You do not need full CQRS for every application; separating read/write contracts already clarifies intent and access permissions.

## 5. Identity and authorization across multiple channels

Interfaces can use different authentication mechanisms:

- Websites use sessions and cookies.
- Mobile apps use access tokens.
- Partners use OAuth client credentials or API keys.
- Background jobs use service identities.

The application layer should receive verified identity through a stable abstraction. Never accept an `actorId`, role, or tenant self-reported by the client in JSON and treat it as truth.

Example port for retrieving the current actor:

```java
public record Actor(
    UUID id,
    UUID tenantId
) {}

public interface CurrentActor {
    Actor get();
}
```

The application's security adapter implements `CurrentActor` based on the security context. For a channel using a different authentication mechanism, that channel's integration maps the verified identity into the same abstraction. Background jobs can provide their own service actor.

Do not put Spring's `Authentication`, `Principal`, or `SecurityContext` types into the application contract. If a use case is invoked from a message consumer, scheduled job, or asynchronous thread with no request context, do not assume a thread-local `CurrentActor` still exists. In those cases, pass a verified `Actor` explicitly into the use case input or establish a service actor inside a managed execution scope that is cleaned up after processing.

An application service can use the actor and policy:

```java
@Service
@RequiredArgsConstructor
public class CreateOrderService implements CreateOrderUseCase {
    private final CurrentActor currentActor;
    private final CustomerAccessPolicy customerAccess;
    private final ProductRepository products;
    private final OrderRepository orders;

    @Override
    @Transactional
    public CreateOrderResult execute(CreateOrderCommand command) {
        Actor actor = currentActor.get();
        customerAccess.ensureCanCreateFor(actor, command.customerId());

        List<OrderLine> lines = command.lines().stream()
            .map(line -> {
                Product product = products.findById(line.productId())
                    .orElseThrow(ProductNotFoundException::new);
                return OrderLine.create(product, line.quantity());
            })
            .toList();

        Order order = Order.place(command.customerId(), lines, command.note());
        orders.save(order);

        return new CreateOrderResult(
            order.getId(),
            order.getOrderNumber(),
            order.getStatus(),
            order.getTotal(),
            order.getCurrencyCode()
        );
    }
}
```

This is an illustrative example; constructors, factories, and repositories must match the actual domain model. The key point is that permissions are checked inside the use case flow, identity comes from a verified source, and rules for quantity, status, and totals remain protected by the domain.

### Channel-level vs. business-level permissions

Adapters can check endpoint access permissions, such as restricting admin routes to staff only. The application layer still needs to check permissions on specific resources and actions.

For example, a staff member may access the admin portal but only be allowed to create orders for customers in their assigned branch. A partner may only create orders in its provisioned tenant. Never infer data access permissions solely from the fact that a request passed authentication.

## 6. Each interface has its own Request DTO

A business command does not have to be a public contract. Let each adapter define input data suited to its interface.

Form for the website:

```java
public record CreateOrderLineForm(
    @NotNull UUID productId,
    @Positive int quantity
) {}

public record CreateOrderForm(
    @NotNull UUID customerId,
    @NotEmpty List<@Valid CreateOrderLineForm> lines,
    @Size(max = 500) String note
) {}
```

Request for the REST API:

```java
public record CreateOrderLineRequest(
    @NotNull UUID productId,
    @Positive int quantity
) {}

public record CreateOrderRequest(
    @NotNull UUID customerId,
    @NotEmpty List<@Valid CreateOrderLineRequest> items,
    @Size(max = 500) String note
) {}
```

Adapters convert the data:

Public types in the example belong in separate Java files following project conventions; they are grouped in one code block for readability.

```java
@Component
public class CreateOrderFormMapper {
    public CreateOrderCommand toCommand(CreateOrderForm form) {
        List<CreateOrderLine> lines = form.lines().stream()
            .map(line -> new CreateOrderLine(
                line.productId(), line.quantity()
            ))
            .toList();

        return new CreateOrderCommand(
            form.customerId(), lines, form.note()
        );
    }
}

@Component
public class CreateOrderRequestMapper {
    public CreateOrderCommand toCommand(CreateOrderRequest request) {
        List<CreateOrderLine> lines = request.items().stream()
            .map(item -> new CreateOrderLine(
                item.productId(), item.quantity()
            ))
            .toList();

        return new CreateOrderCommand(
            request.customerId(), lines, request.note()
        );
    }
}
```

The REST request can name the field `items` in JSON while the form uses `lines`; that difference does not need to leak into the application layer. Interface DTOs can evolve with API versions or form UX without forcing the domain command to change.

### Validation at each layer

- Adapter/DTO checks syntax, types, required fields, lengths, and request structure.
- Application layer checks use case preconditions and access permissions.
- Domain model checks invariants and valid state transitions.
- Database constraints protect ultimate consistency.

Do not rely on Bean Validation on one interface and assume another interface has already validated it. Partner APIs and HTML forms must both pass through application/domain rules.

## 7. One use case, multiple Controllers

The MVC website can call the use case and redirect upon success:

```java
@Controller
@RequiredArgsConstructor
@RequestMapping("/orders")
public class OrderPageController {
    private final CreateOrderUseCase createOrder;
    private final CreateOrderFormMapper formMapper;

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateOrderForm form,
            BindingResult errors,
            RedirectAttributes redirect) {

        if (errors.hasErrors()) {
            return "orders/new";
        }

        CreateOrderResult result = createOrder.execute(formMapper.toCommand(form));
        redirect.addFlashAttribute("message", "Order created");
        return "redirect:/orders/" + result.orderId();
    }
}
```

The REST Controller invokes the same use case while returning a response per the API contract:

```java
@RestController
@RequiredArgsConstructor
@RequestMapping("/api/v1/orders")
public class OrderApiController {
    private final CreateOrderUseCase createOrder;
    private final CreateOrderRequestMapper requestMapper;

    @PostMapping
    public ResponseEntity<OrderApiResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        CreateOrderResult result = createOrder.execute(requestMapper.toCommand(request));

        URI location = URI.create("/api/v1/orders/" + result.orderId());
        OrderApiResponse response = new OrderApiResponse(
            result.orderId(),
            result.orderNumber(),
            result.status().name(),
            result.total(),
            result.currencyCode()
        );
        return ResponseEntity.created(location).body(response);
    }
}
```

Both Controllers share `CreateOrderUseCase`, so order-creation logic is not duplicated. The website uses redirects and flash messages; the API returns `201 Created`, `Location`, and JSON. The mobile app can use this API or a separate adapter if mobile contracts have distinct requirements.

Do not build one giant Controller with `if (isMobile)`, `if (isAdmin)` branches returning different response types. Each adapter should be explicit about its protocol, edge permissions, and data conversion.

## 8. Application results and dedicated Presenters per interface

The use case returns a stable typed application result. A Presenter or adapter converts that result into the shape needed by each interface.

Example:

| Component | Output data |
|---|---|
| Use case | `CreateOrderResult` with ID, order number, status, total |
| Website Presenter | `OrderCreatedPageView` with title, status label, navigation URL |
| Mobile API adapter | `CreateOrderResponse` with JSON fields and `Location` |
| Admin Presenter | `AdminOrderCreatedView` with extra operational info if authorized |

Never return JPA entities directly from Controllers. Entities can contain lazy relationships, internal fields, technical state, or data not allowed to be exposed.

### ViewModels do not have to match

The website may need `statusLabel`, `totalText`, and `createdAtText` formatted by locale. The mobile API should typically receive status codes, numeric amounts, and currency codes to format itself. Admin may need extra audit fields.

Contracts can differ:

```java
public record OrderPageView(
    String orderNumber,
    String customerName,
    String statusLabel,
    String totalText
) {}

public record OrderApiResponse(
    UUID id,
    String orderNumber,
    String status,
    BigDecimal total,
    String currencyCode
) {}
```

Sharing use cases does not mean sharing ViewModels or JSON schemas. Share business logic; tailor presentation contracts to each client.

## 9. Sharing read queries while keeping separate output contracts

Multiple interfaces may need to read the same order data. A shared query service or query use case can be used:

```java
public record GetOrderDetailsQuery(UUID orderId) {}

public record OrderLineData(
    UUID productId,
    String productName,
    int quantity,
    BigDecimal lineTotal
) {}

public record OrderDetailsData(
    UUID id,
    String orderNumber,
    OrderStatus status,
    BigDecimal total,
    String currencyCode,
    List<OrderLineData> lines
) {}

public interface GetOrderDetailsUseCase {
    OrderDetailsData execute(GetOrderDetailsQuery query);
}
```

The query service checks access permissions and retrieves the required data. Then the website presenter builds the page ViewModel; the API adapter builds the JSON response. If one interface needs different data or specialized query optimization, a dedicated query projection can be created while preserving the same access policy.

Do not force every screen to use one huge DTO containing every field. That easily causes overfetching and accidental data exposure. Nor should you create one query per UI pixel; split by meaningful use cases and data needs.

## 10. When do interfaces need different use cases?

Not all operations with similar names share the same semantics.

For example:

- A customer cancels an order under self-service policy.
- Staff cancels an order after verifying an operational reason.
- A partner system requests cancellation by external reference ID.

If actions have different permissions, preconditions, or effects, model separate use cases or commands with clear semantics:

- `CancelOwnOrder`
- `CancelOrderForCustomer`
- `RequestPartnerOrderCancellation`

Do not create a generic `updateOrder(status, actorId, isAdmin, force, source)` with many boolean flags. An ambiguous contract makes policies hard to read and checks easy to skip. Only share genuinely identical domain behavior inside dedicated use cases.

### Avoid overly broad catch-all services

An `OrderService` class might hold dozens of methods for creating, editing, cancelling, searching, reporting, and resending invoices. This is not automatically wrong, but if it becomes the place every Controller depends on, use case boundaries become hard to recognize.

You can organize by goal:

```text
orders/
  application/
    create/
      CreateOrderUseCase
      CreateOrderService
      CreateOrderCommand
    cancel/
      CancelOrderUseCase
      CancelOrderService
    query/
      GetOrderDetailsUseCase
      ListOrdersUseCase
  web/
    OrderPageController
    OrderPagePresenter
  api/
    OrderApiController
    OrderApiMapper
```

This is an example folder layout, not a mandatory rule. Projects can group by feature or module, as long as contracts and responsibilities are clear.

## 11. Shared transactions and side effects

Transactions should typically open at the application use case boundary. When the website and API call the same use case, both get the same consistency guarantees:

```java
@Transactional
public CreateOrderResult execute(CreateOrderCommand command) {
    // Check permissions, create aggregate, persist data.
}
```

Controllers should not open transactions themselves and call multiple repositories directly. If each interface has its own transaction implementation, behavior can diverge and testing becomes harder.

### Sending notifications and events

After creating an order, the application may need to send an email, push notification, or message to another system. Do not let each Controller trigger side effects itself, because one interface may forget or send twice.

The application use case emits a domain event or writes an outbox record in the same transaction as the business data. A worker processes the outbox after commit and must handle retries/deduplication. Each interface can choose how to notify the user, while shared business effects originate from one place.

If the website needs an email while mobile needs a push notification, that difference belongs in subscribers or notification adapters. That the order was created, inventory updated, and business event recorded still belongs to the same use case.

Do not hold a database transaction open while making long network calls. Use an outbox or suitable coordination workflow to avoid holding locks and connections during external waits.

## 12. Standardizing errors in the application layer, mapping per interface

Use cases can raise application-meaningful errors:

- `OrderNotFoundException`
- `CustomerAccessDeniedException`
- `InsufficientInventoryException`
- `InvalidOrderStateException`
- `ConcurrentUpdateException`

Adapters convert errors into appropriate responses:

| Application error | HTML website | REST API |
|---|---|---|
| Order not found | 404 page | `404 Not Found` |
| Forbidden | 403 page or non-disclosing page | `403 Forbidden` or `404` per policy |
| Invalid form data | Re-render form with field errors | `400` or `422` per contract |
| Insufficient inventory | Notice allowing shopping alternatives | `409 Conflict` or defined business error code |
| Concurrent update | Page prompting reload | `409 Conflict` |

Do not let application services return `ModelAndView`, redirect strings, or HTTP statuses. Those concepts belong to adapters. Also never return raw internal exceptions to users; adapters map them to designed public codes and messages.

## 13. Versioning and contract evolution

When multiple interfaces exist, each contract can evolve at its own pace:

- Internal websites can deploy simultaneously with the backend.
- Older mobile app versions can stay in use for months.
- Partner APIs may require deprecation notices and version migration windows.
- Admin portals may release on a different cadence.

Keep internal commands as stable as needed and let adapters handle wire-contract differences. For public APIs, consider explicit versioning, backward compatibility, and deprecation periods.

Do not pass `/api/v1` JSON DTOs directly into application commands and tie all business logic to the public schema. An API field rename should not force domain or use cases to change when business meaning has not changed.

### When is a Backend for Frontend (BFF) needed?

If mobile and web need vastly different data aggregation, caching, or orchestration across multiple backends, a dedicated BFF per experience can help. A BFF is an edge adapter/orchestration layer; it should still invoke shared use cases or services rather than duplicating business rules.

You do not need a BFF just because you have two interfaces. If a REST API and an MVC Controller can call use cases directly, adding a BFF layer adds extra hops and operational complexity unnecessarily.

## 14. Testing when multiple interfaces share use cases

Separating use cases from interfaces lets you test by responsibility:

| Test type | What it proves |
|---|---|
| Use case unit test | Orchestration rules, permissions, results, and business errors |
| Domain test | Invariants and valid state transitions |
| Web Controller test | Form binding, validation, redirects, and flash messages |
| API Controller test | JSON contract, status, headers, and errors |
| Security test | Each channel's identity and permissions map properly |
| Integration test | Transactions, repositories, and constraints work |
| Contract test | API responses stay compatible with clients or partners |
| End-to-end test | Each interface completes its user journey |

### Testing a use case once for multiple adapters

Unit tests can invoke the use case contract directly with a fake `CurrentActor`:

```java
@Test
void createsOrderForAuthorizedCustomer() {
    given(currentActor.get()).willReturn(
        new Actor(actorId, tenantId)
    );
    willDoNothing().given(customerAccess)
        .ensureCanCreateFor(new Actor(actorId, tenantId), customerId);

    CreateOrderResult result = useCase.execute(command);

    assertNotNull(result.orderId());
    then(customerAccess).should()
        .ensureCanCreateFor(new Actor(actorId, tenantId), customerId);
    verify(orders).save(any(Order.class));
}
```

This is an illustrative example; policies can be designed to return a result or throw an exception. Tests must verify unauthorized, insufficient-inventory, and invalid-state cases as well.

### Testing each adapter separately

Web Controller tests verify forms convert to commands and success leads to a redirect. API Controller tests verify JSON requests map properly and return `201 Created` with a `Location` header. Use cases can be mocked in adapter tests to focus on protocol; separate integration tests prove real wiring invokes the right use case.

### Checks not to skip when adding an interface

When adding a mobile or partner API, verify:

- The new adapter calls the same use case or an intentionally specialized use case.
- No duplicate copies of inventory, pricing, or state rules exist in the Controller.
- Identity and tenant are verified from credentials.
- Errors and side effects follow the same rules.
- Contract tests verify data does not exceed permission scope.

## 15. Common design mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Each interface rewrites business logic | Rules diverge by channel | Share application use cases |
| Using one Controller for every protocol | Complex conditionals and hard-to-maintain responses | Separate Controllers/adapters per interface |
| Application service depending on `HttpServletRequest` | Cannot be called from other interfaces or standalone tests | Use pure application command/query contracts |
| Sharing one DTO across forms, JSON, and Views | Wire contracts become coupled to internal UI | Map between interface DTOs and commands/results |
| Returning entities directly to all clients | Data leaks, lazy loading, and ORM coupling | Use separate Responses/ViewModels |
| Trusting `actorId` or role in request bodies | Identity and privilege spoofing | Extract actor from verified security context |
| Checking permissions only in Controllers | Other adapters may forget checks | Enforce policies at application/domain boundaries |
| One generic `update` for every action | Semantics and permissions hard to control | Create goal-specific use cases |
| Each Controller sending emails or messages itself | Inconsistent and potentially duplicate side effects | Use domain events / outbox in application flow |
| Forcing every client to use the same response shape | Overfetching or poor client experience | Use per-channel presenters / response mappers |
| Adding a BFF without a clear need | Extra network hops and operational layers | Add only when dedicated orchestration is needed |

## 16. Workflow for adding a new interface to the system

Suppose the application already has an MVC website and needs a mobile API:

1. **List mobile journeys.** Identify goals such as creating orders, viewing details, cancelling orders, and tracking status.
2. **Map to existing use cases.** Find corresponding business behaviors; identify genuine differences in permissions or rules.
3. **Design the API contract.** Create request/response DTOs, statuses, error codes, and appropriate versioning.
4. **Build the adapter.** Controller accepts JSON, authenticates tokens, validates structure, and maps to commands/queries.
5. **Invoke use cases.** Reuse application services, policies, transactions, and domain models.
6. **Build tailored responses.** Presenters/mappers return just enough data for mobile; never serialize entities.
7. **Test.** Use case unit tests, controller/security tests, integration tests, and contract tests.
8. **Observe after deployment.** Track errors by adapter, use case, correlation ID, and client version.

If mobile requires a genuinely new business behavior, create a new use case with clear naming and permissions. Do not modify an existing use case just to fit a new protocol when its business meaning has not changed.

## 17. Multi-interface architecture checklist

- Does each interface have an adapter/Controller suited to its protocol?
- Do Controllers invoke application use cases instead of implementing business logic themselves?
- Are command/query contracts independent of HTTP, templates, and frameworks?
- Are Request DTOs and responses/ViewModels designed for each interface's needs?
- Do identities and tenants come from verified credentials?
- Do policies check permissions on each resource and action?
- Does the domain model protect invariants regardless of which channel invokes the use case?
- Are transactions and side effects contained within the same application flow?
- Are application errors mapped individually into appropriate HTML or HTTP responses?
- Does the API have versioning and backward compatibility where needed?
- Are use case tests UI-independent and adapter tests verifying their own contracts?
- Are telemetry and correlation in place to trace requests from each interface to use cases?

## Conclusion

Multiple interfaces can share a single set of use cases when Controllers or adapters take responsibility only for receiving requests, edge authentication, data conversion, and result presentation. The application layer provides commands/queries and orchestrates business logic; the domain model guards invariants; repositories and transactions protect data. Each interface still retains its own Request DTOs, responses, presenters, navigation, and error mappings. This organization lets website, admin, mobile, and partner integrations deliver tailored experiences while sharing one source of business rules and remaining testable along clear boundaries.
