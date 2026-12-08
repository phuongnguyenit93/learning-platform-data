# Overloaded Models and Data-Only Models

In the Model–View–Controller (MVC) architecture, the Model represents the data and business rules managed by the application. When designing a Model, two common extremes are stuffing too many responsibilities into a single Model and reducing the Model to structures holding only fields with getters/setters. Both approaches obscure the boundary between data and behavior, making the application hard to change and hard to test.

A balanced design places business behavior near the data it protects while delegating use case coordination, data access, and HTTP communication to appropriate components. To understand this organization, consider an order management application: users can create, confirm, and cancel orders and view order totals.

## 1. The Model in MVC Is Not Necessarily a Single Class

The Model in MVC is the part of the application responsible for state and business logic. In a small application, this part may be represented by a few classes. In a larger application, the Model typically consists of several collaborating parts:

- **Domain objects:** represent business concepts, state, behaviors, and invariants to be protected, such as `Order` and `OrderLine`.
- **Application services:** coordinate a use case—for example, loading an order, invoking domain behavior, managing transactions, and returning results to the communication layer.
- **Repositories:** provide ways to read and persist business objects without forcing domain rules to depend directly on database details.
- **Supporting business components:** may include policies, domain services, or calculators when a rule does not naturally belong to a single object.

In a web application, the Controller receives requests and passes data into the Model layer. Views or response builders use the results to present output to the user. Therefore, never equate the entire Model with an ORM entity or a Java class named `Model`.

```mermaid
flowchart TD
    U[User] --> C[Controller]
    C -->|Command / business data| A[Application Service]
    A --> D[Domain Object]
    A --> R[Repository]
    R <--> DB[(Database)]
    D --> A
    A -->|Business result| C
    C --> V[View / HTTP response]
    V --> U
```

The diagram shows one common organization in web applications using MVC and business layers. Not every project needs every component shown. The goal is to place each responsibility where enough information exists and there is a clear reason to change.

## 2. What Is an Overloaded Model?

An overloaded Model (fat model, or God object in some cases) arises when a single class or Model component takes on too many unrelated jobs. For instance, an `Order` class simultaneously holds order state, calculates prices, checks permissions, queries the database, sends emails, generates HTML content, and handles payment workflows.

A domain object can have many behaviors. Having many methods does not automatically make it an overloaded Model. The problem occurs when methods belong to disparate responsibilities, forcing the class to know too many details and giving it too many reasons to change.

### Warning Signs

- A business class contains domain rules alongside executing SQL, making HTTP calls, sending emails, or interacting directly with a UI framework.
- Multiple unrelated features depend on one massive class—for example, orders, invoices, shipping, and notifications all processed in one `OrderManager`.
- Changing one small rule requires editing or re-testing many unrelated parts.
- Creating the object in tests is hard because it requires initializing a database, mail server, HTTP request, or multiple external services.
- Methods take many parameters and contain complex branches sharing unclear internal state.

### Example of a Model Taking On Too Many Responsibilities

The snippet below assumes an `Order` class that acts as a domain object while also performing persistence and notifications itself:

```java
public class Order {
    private UUID id;
    private OrderStatus status;
    private List<OrderLine> lines;

    public void confirm(Connection connection, MailClient mail) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Invalid order");
        }

        BigDecimal total = calculateTotal();
        // Directly executes SQL statements to update the order.
        mail.send("Order " + id + " confirmed. Total: " + total);
        status = OrderStatus.CONFIRMED;
    }

    public BigDecimal calculateTotal() {
        return lines.stream()
            .map(OrderLine::subtotal)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Although persistence and mail implementation details are omitted, the example shows `Order` must know about database connections and the mail system. The order confirmation rule is mixed with how data is stored and how notifications are sent. Replacing JDBC with another storage mechanism or swapping email providers forces changes to the domain class as well.

### Consequences of an Overloaded Model

**Tight coupling:** business rules depend on frameworks, databases, or external services. An infrastructure change can ripple into domain code.

**Hard to test:** checking a simple order condition requires setting up numerous dependencies. Unit tests become slow or brittle due to environment setup.

**Hard to reuse:** the same behavior cannot easily be called from another API, background job, or different UI because it is tied to one specific execution flow.

**Hard to collaborate on:** multiple developers editing one large class easily create merge conflicts and cause changes in one feature to break another.

**Unclear responsibility:** the class name may still be `Order`, yet readers cannot tell whether it represents an order or orchestrates an entire system workflow.

## 3. What Is a Data-Only Model?

A data-only Model is commonly referred to as an anemic domain model when domain objects contain only data fields and getter/setter methods while nearly all business rules live outside those objects.

Example:

```java
public class Order {
    private UUID id;
    private OrderStatus status;
    private List<OrderLine> lines;

    public UUID getId() { return id; }
    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
    public List<OrderLine> getLines() { return lines; }
    public void setLines(List<OrderLine> lines) { this.lines = lines; }
}
```

The class above only holds state. If Controllers or procedural services must inspect status, compute totals, confirm orders, and update multiple fields through setters, `Order` no longer protects its own rules.

### Scattered Business Rules

For example, multiple places might write the confirmation check themselves:

```java
if (order.getStatus() == OrderStatus.DRAFT
        && !order.getLines().isEmpty()) {
    order.setStatus(OrderStatus.CONFIRMED);
}
```

If this snippet appears in a Controller, a reporting service, and a background job, each place can gradually diverge in how it checks conditions. One place forgets to check for empty orders; another permits confirming a cancelled order. When the rule changes, developers must hunt down and update every copy of the logic.

### Consequences of a Data-Only Model

- **Loss of encapsulation:** any component holding a reference to the object can mutate state via setters, even if the mutation violates business rules.
- **Duplicated logic:** conditions and calculations get repeated across multiple services or Controllers.
- **Harder invariant enforcement:** the object can end up in invalid states because there is no centralized gatekeeper controlling state transitions.
- **Fragmented business testing:** verifying a single rule requires testing multiple calling classes instead of testing behavior on the responsible object.
- **Bloated services:** to compensate for anemic data objects, service classes become home to every business decision and eventually grow overloaded themselves.

## 4. Comparing the Two Extremes

| Aspect | Overloaded Model | Data-Only Model |
|---|---|---|
| Division of responsibility | One class takes on many disparate jobs | Behavior is pushed outside data objects |
| Business rules | Mixed with storage, transport, or integration | Scattered across Controllers and procedural services |
| State encapsulation | Can be obscured by excessive responsibilities | Usually weak because state is mutated directly via setters |
| Dependencies | Many infrastructure dependencies concentrated in one class | Many external components know internal data layout |
| Testing | Hard to isolate due to dependencies on multiple systems | Hard to find a single test point for a rule |
| When requirements change | One change can impact multiple responsibilities | One rule may need updating in multiple places |

The two extremes look opposite, yet both stem from failing to clarify who owns a rule. Putting everything into one class overloads it. Stripping all behavior out of data objects without a clear home leaves objects anemic while external services carry all the work.

## 5. Organizing a Balanced Model

A balanced design does not aim to give every class the same number of methods or force every rule into entities. Assign responsibilities based on the nature of the behavior:

| Component | Primary Responsibility | Order Example |
|---|---|---|
| Controller | Receive requests, validate input shape, call use case, and build response | Receives `POST /orders/{id}/confirm` |
| Application service | Coordinate use case, manage transactions, orchestrate objects and external ports | Load order, check permissions, call `order.confirm()`, and save |
| Domain object | Protect state, rules, and invariants belonging to the object | Allow confirming only `DRAFT` orders with line items |
| Repository | Read and persist domain objects | Find and save `Order` |
| DTO / View model | Carry data across communication boundaries | `ConfirmOrderRequest`, `OrderResponse` |
| Integration component | Communicate with external systems | Send notifications via a notification port |

### Place Behavior Close to the Data It Protects

If a rule involves only the state and internal data of one order, `Order` is typically the right home for it. For example, an order can only be confirmed when in draft status and containing at least one line item.

If an action coordinates multiple objects, calls repositories, manages transactions, or executes a use case, an application service is the right home. For example, confirming an order requires loading the order, verifying the actor, invoking domain behavior, persisting changes, and emitting an event or requesting notification.

If a behavior requires an independent policy or data from multiple sources, it can be extracted into a policy or domain service. Avoid creating services merely to forward a call without a clear responsibility.

### Implementation Example with Java and Spring MVC

In the example below, the Controller handles HTTP, the application service coordinates the use case, `Order` holds state transition rules, and the repository handles persistence. Imports, constructors, getters, and supporting types are omitted to keep focus on responsibility boundaries.

Domain object holding confirmation behavior:

```java
public class Order {
    private UUID id;
    private OrderStatus status;
    private List<OrderLine> lines;
    private Instant confirmedAt;

    public void confirm(Instant now) {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException(
                "Only draft orders can be confirmed"
            );
        }

        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }

        status = OrderStatus.CONFIRMED;
        confirmedAt = now;
    }
}
```

Application service coordinating the action:

```java
@Service
@RequiredArgsConstructor
public class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final OrderAccessPolicy accessPolicy;
    private final Clock clock;

    @Transactional
    public Order confirm(UUID orderId, UUID actorId) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        accessPolicy.ensureCanConfirm(actorId, order);
        order.confirm(clock.instant());

        return orderRepository.save(order);
    }
}
```

Controller translating the request into a business call and returning a response:

```java
@RestController
@RequestMapping("/orders")
@RequiredArgsConstructor
public class OrderController {
    private final OrderApplicationService orderService;

    @PostMapping("/{id}/confirm")
    public ResponseEntity<OrderResponse> confirm(
            @PathVariable UUID id,
            @AuthenticationPrincipal AppPrincipal principal) {

        Order order = orderService.confirm(id, principal.userId());
        return ResponseEntity.ok(OrderResponse.from(order));
    }
}
```

`Order` knows nothing about HTTP, the database, or sending emails. It enforces state transition rules. `OrderApplicationService` knows the use case sequence and manages the transaction. The Controller knows how to receive requests and return responses. When the API format must change, domain rules stay untouched; when the confirmation rule changes, `Order`'s behavior provides a focused place to update and test.

Permission checking in this example sits in `OrderAccessPolicy`, because confirmation rights may depend on the actor and order data. That is an application policy decision. Whether authorization is checked in the security layer, a policy, or an application service, requests must be verified on the server side; hiding a button in the UI does not protect an endpoint.

## 6. Not Every Data-Only Object Is Bad Design

The concept of an anemic domain model refers to a domain model where domain objects lack behavior and rules are placed outside. It does not mean every data-only class needs business methods bolted onto it.

The following kinds of objects should normally focus on data:

- **Request DTO:** represents data submitted by the user.
- **Response DTO:** represents data returned to an API or UI.
- **View model:** gathers data needed to render a screen.
- **Projection or read record:** carries queried data for reporting or display.
- **Cross-layer data transfer object:** carries information across a boundary without carrying domain rules.

A simple CRUD application with few rules that mainly saves and reads data can also use thin entities alongside simple application services. That is not inherently a problem. As business complexity grows—with multiple states, invariants, or behaviors needing protection—placing appropriate rules into domain objects reduces duplication and prevents invalid states.

What to avoid is using a setter-only DTO or entity as the primary business model and allowing anywhere in the codebase to mutate critical state arbitrarily. Distinguish clearly between objects used to transport data and objects responsible for upholding rules.

## 7. How to Identify and Improve Each Case

### When a Model Is Overloaded

1. List all responsibilities the class currently performs: domain rules, use case coordination, data access, HTTP handling, notifications, and presentation.
2. Identify what belongs intrinsically to the object. Keep behaviors protecting its state and invariants inside it.
3. Move multi-step coordination to an application service.
4. Move persistence operations to a repository and external communication to appropriate ports or adapters.
5. Remove framework dependencies from the domain object when they are unnecessary for business rules.
6. Re-test critical behaviors and integration flows after separating responsibilities.

Do not split one class into many small classes solely based on line count. Each new class should have an explainable responsibility and a clear contract.

### When a Model Is Data-Only

1. Find conditions and calculations duplicated in Controllers or services.
2. Identify which data is required to evaluate a rule and which object owns that data.
3. Convert rules directly tied to an object's state into methods named in business language, such as `confirm()`, `cancel()`, or `changeAddress()`.
4. Reduce arbitrary state mutation by restricting setters, validating input in constructors, or using business methods.
5. Keep coordination, transactions, and repository access in application services.
6. Locate old call sites and migrate them to the new behavior, avoiding maintaining two ways to enforce the same rule.

For example, instead of letting callers invoke `order.setStatus(CONFIRMED)` everywhere, provide `order.confirm(now)`. This method can check the current status and required conditions before updating. Every flow executing confirmation must pass through the same rule.

## 8. Testing Model Design

Tests should mirror the responsibility of each component:

| Test Type | What to Verify | Example |
|---|---|---|
| Domain object test | Rules and invariants are enforced | `Order` refuses to confirm cancelled or empty orders |
| Application service test | Use case sequence and component collaboration | Does not save order when policy denies permission |
| Repository / data integration test | State mapping and persistence accuracy | Confirmed order is saved and read back accurately |
| Controller test | HTTP contract and request/response translation | Valid request calls service; errors map properly |
| Integration test | Components work properly together | Order confirmation endpoint updates data and returns proper response |

Domain objects can be tested via unit tests without initializing a Spring context or database. Application services can use fake or mock repositories to test orchestration. Integration tests verify aspects that unit tests alone cannot confirm, such as transactions, ORM mapping, and endpoint configuration.

A healthy sign is being able to test `Order.confirm()` by instantiating an order in memory, calling the method, and asserting the new state or expected error. If you must spin up HTTP requests and a database just to check an order's state condition, the rule may be misplaced or test boundaries may be misaligned.

## 9. Model Design Checklist

- Does each class have one primary responsibility and an explainable reason to change?
- Do domain objects protect invariants tied directly to their own state?
- Are business rules duplicated across multiple Controllers or services?
- Do application services focus on coordinating use cases rather than becoming home to all rules?
- Do repositories isolate storage details from domain behavior?
- Do domain objects avoid unnecessary dependencies on HTTP, Views, and infrastructure services?
- Are DTOs and projections clearly distinguished from domain objects?
- Can core behaviors be tested independently, and do integration flows have appropriate tests?

## Conclusion

An overloaded Model packs disparate responsibilities into a single component; a data-only Model pushes behavior and rules outward, causing them to scatter. In MVC, good design places state-protecting rules close to domain objects, places use case coordination in application services, isolates storage via repositories, and keeps Controllers focused on communication. This division gives business logic a clear home to execute, makes testing easier, and reduces coupling to how the application presents or persists data.
