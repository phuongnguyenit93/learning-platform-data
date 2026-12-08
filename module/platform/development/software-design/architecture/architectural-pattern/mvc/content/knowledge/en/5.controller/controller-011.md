# Avoiding Direct Dependencies on UI or Database Details

The Controller is the entry point for requests and orchestrates operations in an MVC application. Sitting between the UI and application processing, the Controller naturally knows where a request arrives from, which use case to call, and how the outcome should be returned. However, if the Controller depends directly on template structure, UI components, SQL queries, database tables, or vendor-specific persistence library APIs, a change in any of those details can force edits across many Controllers.

Good design keeps the Controller at the communication boundary: receiving input data, checking request-level structure and constraints, invoking a meaningful application operation, and converting the result into an appropriate response. Presentation and data access sit behind clear contracts. This structure makes it easier to change the UI, swap storage mechanisms, and test processing flows.

## 1. Why Limit Controller Dependencies?

In a web application, a request passes through several parts: the browser sends an HTTP request, the Controller receives it, the application service executes the use case, the business Model checks rules, the repository retrieves data, and the outcome becomes HTML or JSON.

The Controller needs to coordinate those parts without knowing every internal detail. If the Controller formats display strings, builds HTML, writes SQL, and manages transactions, it gains many reasons to change:

- Page layout or field names change.
- The application migrates from server-rendered HTML to a JSON API.
- The database changes tables, columns, or engine.
- Business rules change.
- Transaction, caching, or query optimization strategies change.

When all these reasons to change concentrate in one class, small edits cause wide ripple effects and testing becomes difficult. The Controller also loses reusability because it is welded to a specific UI and a specific storage mechanism.

The goal is not to strip all knowledge of HTTP or Views out of the Controller. The Controller is an adapter for the protocol and interface: it must know routes, HTTP methods, response types, and can choose logical View names. What must be limited is coupling to **implementation details** such as DOM selectors, internal HTML markup, table names, SQL statements, or database-vendor APIs.

## 2. Recognizing Two Groups of Coupling Details

### 2.1. UI details

UI details are decisions about how data is presented or how users interact. They may include:

- HTML structure, tag names, CSS classes, DOM selectors, and page layout.
- Specific UI component or library names.
- Localized text strings, date/currency formatting, and status labels.
- How a UI region opens a modal, updates a page fragment, or drives animations.
- Exact template filenames or view directory structures of a specific engine.

A Controller may choose a logical View such as `orders/detail` in a Spring MVC app. That is part of the contract between the Controller and framework. Yet the Controller should not build HTML itself, query DOM elements, pick CSS classes, or duplicate formatting rules per page.

For example, a Controller should not build HTML strings for order lines:

```java
// Anti-pattern: Controller mixes request orchestration with presentation.
@GetMapping("/{id}")
@ResponseBody
String detail(@PathVariable long id) {
    Order order = orderRepository.findById(id).orElseThrow();
    return "<h1>Order " + order.getId()
        + "</h1><p>Total: " + order.getTotal() + "</p>";
}
```

This snippet couples the Controller to HTML markup and data formatting. If the same info needs to appear on another page or an API, presentation logic gets duplicated. Data escaping, localization, and layout changes also become hard to manage.

### 2.2. Database details

Persistence details are decisions about how data is written and read. Examples:

- Table names, column names, foreign keys, and specific SQL statements.
- `JdbcTemplate`, `EntityManager`, `ResultSet`, or ORM library APIs.
- Persistence mapping annotations, lazy-loading proxies, and ORM-coupled entity structures.
- Pagination mechanics, row locking, query optimization, or vendor-specific features.
- Connection handling, transactions, and retries in the infrastructure layer.

The Controller should not know whether orders live in an `orders` table, span multiple tables, or come from an external service. It only needs to invoke application operations like `getOrderDetail(id)` or `placeOrder(command)` and handle the contract outcome.

Anti-pattern example:

```java
@Controller
public class OrderController {
    private final JdbcTemplate jdbcTemplate;

    public OrderController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @PostMapping("/orders")
    public String create(@RequestParam String customerId,
                         @RequestParam BigDecimal total) {
        jdbcTemplate.update(
            "insert into orders(customer_id, total, status) values (?, ?, ?)",
            customerId, total, "PENDING"
        );
        return "redirect:/orders";
    }
}
```

The Controller knows the schema, SQL syntax, column names, and persisted status values. Changing the schema or storage mechanism forces editing the orchestration layer. The example also bypasses total calculation rules, permission checks, transactions, and order business conditions.

## 3. How Should Dependency Boundaries Be Organized?

A common structure has the Controller invoke an application service or use case. The application service coordinates business logic and depends on required contracts, such as repository interfaces. Infrastructure components implement those contracts using JDBC, JPA, or another storage mechanism.

```mermaid
flowchart LR
    B[Browser or API client] --> C[Controller]
    C --> U[Application Service / Use Case]
    U --> D[Business Model]
    U --> P[Repository Port]
    A[Persistence Adapter] -. implements .-> P
    A --> DB[(Database)]
    U --> R[Use case result]
    R --> M[Presenter / View Model Mapper]
    M --> V[View or API Response]
```

The Controller invokes the use case through an application contract. The use case uses the business Model and an abstraction to read or write data. An infrastructure adapter implements that abstraction. Thus, business code does not need to depend on specifics of a particular database.

This applies the Dependency Inversion Principle at an appropriate boundary. Abstractions sit on the side consuming storage capabilities; concrete implementations sit on the infrastructure side. Not every project needs every layer or Clean Architecture naming. Application scale and complexity determine how many components are warranted.

### 3.1. Application contracts instead of storage details

An application contract should express the goal of the use case, not how data is queried. Example:

```java
public interface OrderDetailQuery {
    OrderDetailData getById(long orderId);
}

public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
```

Names like `getById` and `execute` express operations the application provides. The contract exposes no `SELECT`, table names, `ResultSet`, or ORM annotations. Implementations can use JPA, JDBC, optimized read queries, or external service calls without the Controller knowing.

### 3.2. Presentation contracts instead of View structure

The Controller can transform data into a View Model or response DTO. This type holds fields the View or client needs, without necessarily matching entities or table structures.

```java
public record OrderDetailViewModel(
    String orderNumber,
    String customerName,
    String statusLabel,
    String formattedTotal
) {}
```

View Models separate the presentation contract from the business Model and persistence. If a template changes layout, the View Model can stay unchanged. If an entity changes ORM mappings, the View Model stays stable as long as output data still meets the contract.

The Controller can still pick a logical View in Spring MVC, such as `orders/detail`. That is a response routing decision at the web boundary. It does not mean the Controller knows how many fragments the template has, which CSS classes are used, or how components are built.

## 4. Example: Controller Orchestrating Through a Use Case

Suppose an e-commerce app has features to create an order and view order details. The user submits a form with shipping info and selected items. The Controller receives the request, validates form data, converts it into a command, and calls the use case. The use case verifies business rules, calculates totals, and saves the order through a repository abstraction.

### 4.1. Input model and use case contract

Do not bind an ORM entity directly from the request. Define a request model with fields clients are allowed to send:

```java
public record PlaceOrderForm(
    @NotBlank String shippingName,
    @NotBlank String shippingAddress,
    @NotEmpty List<@Valid OrderLineForm> lines
) {}

public record OrderLineForm(
    @Positive long productId,
    @Positive int quantity
) {}
```

The command expresses the application-level request:

```java
public record PlaceOrderCommand(
    CustomerId customerId,
    String shippingName,
    String shippingAddress,
    List<RequestedOrderLine> lines
) {}

public record RequestedOrderLine(long productId, int quantity) {}

public record PlaceOrderResult(String orderNumber) {}
```

`customerId` in the command is taken from the server-side authenticated identity, never trusting an arbitrary client-supplied value. The use case will check products, current prices, ordering preconditions, and other rules before persisting.

### 4.2. Thin HTML Controller

The Controller receives data and delegates to the use case. It has no knowledge of how entities are persisted or how templates render forms:

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") PlaceOrderForm form,
            BindingResult errors,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes redirectAttributes) {

        if (errors.hasErrors()) {
            return "orders/new";
        }

        PlaceOrderCommand command = new PlaceOrderCommand(
            principal.customerId(),
            form.shippingName(),
            form.shippingAddress(),
            form.lines().stream()
                .map(line -> new RequestedOrderLine(
                    line.productId(), line.quantity()
                ))
                .toList()
        );

        PlaceOrderResult result = placeOrder.execute(command);
        redirectAttributes.addFlashAttribute(
            "message", "Order has been created."
        );
        return "redirect:/orders/" + result.orderNumber();
    }
}
```

This is a condensed Spring MVC example. The Controller knows HTTP POST, the request model, authenticated principal, and redirect logic. It knows nothing of SQL queries, table names, ORM entities, or template markup. When validation fails, it returns the input View for the framework to render errors; when it succeeds, it redirects to the detail page under Post/Redirect/Get.

In larger systems, mapping `PlaceOrderForm` to `PlaceOrderCommand` can move into a dedicated mapper to keep the Controller shorter. However, do not introduce a separate mapper when conversion covers only a few fields and does not obscure readability.

### 4.3. Repository abstraction and persistence implementation

The use case can depend on a repository interface:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

An infrastructure adapter implements the interface using Spring Data JPA or JDBC. Illustrative example with JPA:

```java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpaRepository;
    private final OrderPersistenceMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository jpaRepository,
            OrderPersistenceMapper mapper) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        jpaRepository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(mapper::toDomain);
    }
}
```

`SpringDataOrderJpaRepository`, JPA entities, and persistence mappers belong to infrastructure. Controllers and use cases need not reference them. If JPA is later swapped for JDBC, the adapter can be replaced or rewritten while the `OrderRepository` contract remains intact as long as business semantics do not change.

## 5. Independence from UI Structure

The Controller must know what kind of response a request asks for, yet should not become the place describing UI details. Structure it as follows:

1. The Controller receives the request and invokes a query or use case.
2. The application result is transformed into a View Model or response DTO.
3. The View renders the View Model to HTML; the API serializer converts the response DTO to JSON.
4. Layout, components, CSS, and presentation copy are managed in the UI layer.

### 5.1. One use case, multiple presentations

Order detail data can serve both a web page and a mobile app API. Both adapters can call the same query:

```java
@Controller
@RequestMapping("/orders")
class WebOrderController {
    private final OrderDetailQuery query;

    WebOrderController(OrderDetailQuery query) {
        this.query = query;
    }

    @GetMapping("/{id}")
    String detail(@PathVariable long id, Model model) {
        OrderDetailData data = query.getById(id);
        model.addAttribute("order", OrderDetailViewModel.from(data));
        return "orders/detail";
    }
}

@RestController
@RequestMapping("/api/orders")
class OrderApiController {
    private final OrderDetailQuery query;

    OrderApiController(OrderDetailQuery query) {
        this.query = query;
    }

    @GetMapping("/{id}")
    OrderDetailResponse detail(@PathVariable long id) {
        return OrderDetailResponse.from(query.getById(id));
    }
}
```

Both Controllers share the same query logic while returning different contracts. The Web Controller picks a logical View; the API Controller returns a JSON DTO. Neither needs to know whether data came from SQL joins, a cache, or a JPA repository.

### 5.2. Separating presentation content from business rules

The following usually belong in the presentation layer or presenter:

- Formatting currency, dates, times, and units by locale.
- Converting internal enums into user-friendly labels.
- Grouping data into sections, tabs, or cards.
- Building success messages and action guidance text.
- Choosing which fields appear in a public response.

Calculating order totals, checking cancellation eligibility, and determining current prices belong to business logic. A View Model can carry a `canCancel` flag to help render a button, yet the server must still verify permissions and check state when receiving a cancel request.

## 6. Independence from Database Details

### 6.1. Use business-meaningful repositories or ports

A repository abstraction should offer operations in the language of the domain or use case, such as `findOpenOrdersForCustomer(customerId)`. It should not force the Controller to pass table names, SQL strings, or driver-specific result types.

In some apps, the application service calls repository interfaces. For complex read queries, a query service or read port returning suitable projections can be used. Either way, contracts at the application layer should express required data and behavior rather than exposing storage technology.

### 6.2. Keep ORM entities at the persistence boundary when needed

JPA entities can carry annotations, lazy relationships, proxies, and lifecycle rules tied to a persistence context. If a Controller takes or returns such an entity directly, it can inadvertently:

- Trigger extra queries when the View reads lazy relationships.
- Serialize a huge object graph or hit circular references.
- Leak internal fields when returning JSON.
- Become coupled to storage model property names and relationships.
- Allow request payloads to overwrite fields clients may not modify.

Using a JPA entity also as the Domain Model can work in simple apps if constraints stay manageable. What to avoid is coupling Controllers to ORM internals or treating persistence structures as UI contracts. When the two models evolve at different rates, translate via mappers or DTOs at the boundary.

### 6.3. Place transactions in the right layer

Transactions normally belong to the application service or a use case boundary because one operation may update multiple aggregates or call several repositories. The Controller should not manage transactions itself by opening connections and committing after rendering responses.

For example, placing an order may require creating the order, writing line items, and reserving stock in a single transaction or consistent workflow. The application service coordinates that boundary; repository adapters execute storage operations. Exact transaction mechanics depend on the system and should not be embedded in the Controller.

## 7. Error Handling Without Leaking Infrastructure Details

The Controller must translate use case error outcomes into appropriate protocol responses. However, it should not depend on database driver exceptions or vendor-specific error codes to decide UI content.

One approach is for the application layer to return meaningful error results or throw standardized application exceptions, such as:

- `OrderNotFound` — order not found per application contract.
- `OrderCannotBeCancelled` — current business state disallows cancellation.
- `CustomerNotAuthorized` — caller lacks permission for the operation.
- `DuplicateOrderReference` — reference code already in use.

The persistence adapter can translate unique constraint or query errors into appropriate application errors. The Controller or `@ControllerAdvice` maps application errors to status codes, error Views, or response DTOs. Details like SQL, table names, stack traces, and server addresses belong strictly in internal logs.

Centralized error mapping example in Spring MVC:

```java
@ControllerAdvice
public class WebErrorHandler {

    @ExceptionHandler(OrderNotFound.class)
    public ResponseEntity<ApiError> notFound(OrderNotFound error) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("ORDER_NOT_FOUND", "Order not found."));
    }

    @ExceptionHandler(OrderCannotBeCancelled.class)
    public ResponseEntity<ApiError> conflict(
            OrderCannotBeCancelled error) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError(
                "ORDER_STATE_CONFLICT",
                "Order cannot be cancelled in its current state."
            ));
    }
}
```

This example targets APIs; for HTML-returning Controllers, the handler can return an error View or redirect with a notice. What matters is that web code only knows errors at the application contract level, without needing to know whether the original exception came from JDBC or JPA.

## 8. Input Control and Boundary Security

Reducing dependencies does not mean neglecting the Controller's security responsibilities. Because the Controller is the boundary receiving external input, it must still validate request structure, apply input checks, and pass verified identity to the use case.

Key principles:

- Use request models or form objects with an allowlist of fields; avoid binding persistence entities directly.
- Validate types, formats, required fields, and size bounds at the web boundary.
- Obtain user identity from the verified security context; do not trust arbitrary `userId` values in requests.
- Let application services and business Models enforce permissions and data-protecting business rules.
- Never return entities or internal exceptions directly to clients.
- Never pass untrusted input into HTML, SQL, or logs without proper sanitization/encoding.

Controller checks stop malformed requests early, yet do not replace business rules. A use case can be called from multiple Controllers or background jobs, so critical invariants must be enforced in the application or domain layer.

## 9. Testing When Controllers Depend on Contracts

When a Controller depends only on use case, query service, or presenter abstractions, it can be tested without spinning up a real database. Tests can supply mocks/fakes for those contracts, send requests, and verify HTTP boundary outcomes.

| Test scope | Replaceable dependencies | What to verify |
|---|---|---|
| Controller unit test | Fake or mock application service | Request converts into right command; result picks right View or response |
| MVC slice test | Mock use case and web config | Routing, binding, validation, status codes, and View logic |
| Application service unit test | Fake repository port | Use case orchestrates properly and enforces business rules |
| Repository adapter test | Test database | ORM/SQL mapping, queries, and transactions work properly |
| Integration test | Real adapters and components in test env | Request flows across boundaries and returns accurate results |

In Spring MVC, `MockMvc` can verify routes and responses without launching a real HTTP server. Repository adapters must be tested separately against an appropriate database to catch mapping or query bugs. Controller unit tests do not prove SQL is correct; repository tests do not prove UI rendering is correct. Each test layer has its own purpose.

Example Controller test with a mocked use case:

```java
@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    PlaceOrderUseCase placeOrder;

    @Test
    void redirectsAfterOrderIsCreated() throws Exception {
        given(placeOrder.execute(any(PlaceOrderCommand.class)))
            .willReturn(new PlaceOrderResult("ORD-1001"));

        mockMvc.perform(post("/orders")
                .with(user("customer-1"))
                .param("shippingName", "An")
                .param("shippingAddress", "12 Nguyen Hue")
                .param("lines[0].productId", "7")
                .param("lines[0].quantity", "2"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/orders/ORD-1001"));
    }
}
```

This test illustrates the idea; security setup, field names, and mock annotations depend on your Spring version and project configuration. The test verifies the Controller's HTTP behavior while the use case is mocked, needing no knowledge of how data is stored.

## 10. Common Mistakes and How to Fix Them

**Controller executes raw SQL directly.** Writing SQL inside the Controller couples it to schema and driver details. Move data operations into a repository adapter and have the Controller call a use case or query service.

**Controller depends on ORM entities.** Passing entities to Views or APIs can leak persistence details to the UI. Consider View Models or response DTOs when an independent contract is needed, especially for public APIs or entities with complex relationships.

**Controller builds HTML or formats every field.** This mixes orchestration with presentation. Let Views or presenters handle layout and formatting; the Controller only passes prepared data.

**Application service returns web-framework types.** Returning `ModelAndView`, `HttpServletResponse`, or Spring request types binds the use case to a single web adapter. Prefer framework-independent application types, letting the Controller convert them into concrete responses.

**Repository interface renamed yet still leaks SQL.** An interface taking `String tableName`, returning `ResultSet`, or asking the Controller for SQL still leaks storage details. Contracts should describe retrieval needs in application terms.

**Creating too many forwarding layers.** Not every call needs a new interface, mapper, and service. If a class adds no useful boundary, policy, or substitutability, it simply obscures the flow. Add abstractions when parts change independently or genuinely need testing/swapping.

**Pushing all logic into application services.** Keeping Controllers thin does not mean dumping all domain rules into one giant service. Application services orchestrate use cases; the business Model still protects domain invariants and behaviors.

## 11. Choosing the Right Level of Separation

Not every MVC app needs complex multi-layered architecture. Choose separation depth based on risk and rate of change:

| Context | Suitable structure |
|---|---|
| Small app, simple CRUD, one UI, one database | Controller calls a simple service or data abstraction; keep SQL and persistence entities out of Views |
| Rich business rules and state transitions | Controller calls use case; application service orchestrates business Model and repository ports |
| HTML, APIs, and mobile apps together | Each adapter has suitable request/response models; share use cases and business rules |
| Multiple storage backends or planned infrastructure swaps | Place ports on the application side and implement separate adapters per technology |
| Complex read queries or dedicated performance needs | Use query services/read models; keep SQL and table structure out of Controllers |

The goal is separating decisions that change at different rates. If the UI changes frequently while business logic is stable, View Model contracts reduce blast radius. If the database may be replaced or tuned independently, repository ports and adapters keep Controllers and use cases stable.

## 12. Controller Review Checklist

When reviewing a Controller, ask:

1. Does the Controller focus on receiving requests, checking boundary input, and orchestrating use cases?
2. Does it build HTML, manipulate the DOM, format data, or contain layout rules itself?
3. Does it know table names, column names, SQL, `EntityManager`, `ResultSet`, or database-specific APIs?
4. Does it accept or return ORM entities directly where a separate interface contract is needed?
5. Does input data restrict allowed fields and pull identity from a verified source?
6. Are business rules and permissions enforced in the application/domain layer rather than just hiding UI buttons?
7. Are infrastructure errors translated into application errors and safe responses?
8. Can the Controller be tested with mocked use cases without a real database?
9. Are there abstractions that provide no meaningful change isolation, substitutability, or testability?

If a Controller has too many dependencies on UI or storage details, start by identifying what changes independently. Defining clear input contracts, application operations, and output contracts is often enough to shrink the blast radius.

## Conclusion

The Controller should depend on communication contracts and meaningful application operations, keeping presentation details in Views/presenters and storage details in repository adapters. The Controller still knows HTTP, routes, and response selection, without needing to know how HTML is constructed or which tables store data. When this boundary is clear, UI and databases can evolve more independently, business logic is reusable across channels, and Controllers can be tested without booting full infrastructure.
