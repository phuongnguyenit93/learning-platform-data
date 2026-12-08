# Limits of the Thin Controller Principle

In MVC, the Controller receives requests, passes input data to the appropriate handler, and builds a response for the caller. The **thin controller** principle encourages keeping this component focused on HTTP communication and necessary orchestration, while placing business rules in the Model or application services.

This principle prevents bloated Controllers, reduces business logic duplication across endpoints, and makes critical behavior independently testable. However, "thin" does not mean the Controller may contain zero logic, nor that every line of code must be pushed into a new Service class. Applied mechanically, it can spawn pass-through forwarding layers, overly broad services, or logic hidden in harder-to-find places.

In MVC web applications, the Controller is also the boundary between HTTP and the application. It must understand requests, binding, status codes, headers, redirects, and error representation. A good Controller therefore carries enough responsibility to form a clear HTTP contract while ensuring business rules are protected where they belong.

## 1. What Does Thin Controller Mean?

The Controller normally performs tasks tied directly to the request:

- Accepting paths, query parameters, headers, cookies, and bodies.
- Binding data into input objects or typed parameters.
- Checking formats and input preconditions at the communication boundary.
- Obtaining authenticated user info from the security context.
- Invoking the corresponding use case or application service.
- Converting results into a response, view name, redirect, or HTTP status code.
- Translating application errors into protocol-appropriate responses.

The Controller should not decide rules such as which orders can be cancelled, what discounts apply, who is authorized to approve a transaction under business policy, or which state transitions are valid. Those decisions must be protected in the Model or application service so every calling flow obeys them.

Responsibilities can be illustrated as follows:

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Controller"]
    B --> C["Binding and input validation"]
    C --> D["Application Service / Use Case"]
    D --> E["Domain Model and data"]
    E --> D
    D --> F["Application result"]
    F --> B
    B --> G["HTTP response / View"]
~~~

This diagram shows a common organization, not a mandatory chain for every framework. A small application can call the Model directly from the Controller. A larger one can have application services, domain services, repositories, and integration ports. What matters is that business decisions have a clear owner and do not depend on whether requests arrive from a web page, API, or background job.

### Thin controllers are not measured by line count

A 30-line Controller method handling binding, response selection, and error messages can be easier to understand than a 5-line method routing through four intermediate layers. Line count is merely a signal to inspect, not a quality metric.

Evaluate a Controller with these questions:

- Does it contain business rules needed by multiple flows?
- Does it interact directly with multiple repositories or external systems?
- Does it manage a long workflow with many business decisions itself?
- Can it be read as a concise description of request and response?
- Are returned errors and outcomes clear with respect to HTTP?

Thin controller is a principle about responsibility boundaries. The goal is making flows readable and protecting rules, not hitting an arbitrary line limit.

## 2. Benefits of Keeping Controllers Focused

### 2.1. Avoiding duplicated business rules

Suppose the application lets users cancel orders via a web page, a staff API, and a batch job. If each Controller checks order status itself, implementations can diverge. One place might allow cancelling a delivered order while another rejects it.

Placing the cancellation rule in the Model or use case ensures every entry point shares one behavior. The Controller merely forwards the cancellation request to the appropriate operation.

### 2.2. Easier testing of business behavior

Use cases can be tested with input data and required dependencies without constructing HTTP requests. Controller tests focus on routing, binding, status codes, and response construction.

This separation clarifies the cause when tests fail: whether the bug sits in business rules or in HTTP communication.

### 2.3. Letting multiple interfaces share business logic

When the app adds a REST API, admin portal, background job, or message queue consumer, those flows can invoke the same use case. If business logic sits inside one UI's Controller, other channels must duplicate it or loop back through HTTP.

### 2.4. Reducing web framework coupling

Business rules do not need to depend on routing annotations, `HttpServletRequest`, status codes, or template engines. You can swap frameworks or add a new interface with minimal impact on the Model.

### 2.5. Clarifying responsibilities and change scope

Controllers focus on communication contracts; use cases orchestrate operations; Models protect rules; repositories handle persistence. When a requirement changes, developers can locate the affected area faster.

## 3. Limit 1: Controllers Still Need to Handle HTTP Logic

An extreme reading of thin controllers can push protocol-bound decisions into application services. That makes services know too much about HTTP and blurs boundaries.

The Controller is usually the right place to:

- Choose among returning HTML, JSON, a redirect, or no content.
- Pick status codes like `200`, `201`, `204`, `400`, `404`, or `409` based on use case results.
- Set headers, cookies, or caching info per endpoint contract.
- Bind query parameters, path variables, and bodies.
- Convert input data into commands.
- Select Views and prepare presentation data.
- Map categorized errors into protocol responses.

For example, after creating a resource, the Controller can return HTTP `201` and a `Location` header. That is an HTTP contract decision; there is no need to push it into the Model just to shave lines off the Controller.

~~~java
@PostMapping
ResponseEntity<TaskResponse> create(
    @Valid @RequestBody CreateTaskRequest request
) {
    TaskResult result = createTask.execute(
        new CreateTaskCommand(request.title(), request.dueDate())
    );

    URI location = URI.create("/tasks/" + result.id());
    return ResponseEntity
        .created(location)
        .body(taskMapper.toResponse(result));
}
~~~

The use case handles task creation. The Controller turns the request into a command, then decides how to represent the outcome over HTTP. Picking status codes and headers is not a business rule.

Similarly, in HTML-returning MVC apps, the Controller can return a template name or redirect upon completing an operation. Selecting the response is a natural part of the Controller's responsibility.

## 4. Limit 2: Not Every Operation Needs a New Service Layer

Some projects interpret thin controllers as a rule that "every endpoint must call its own Service." For simple features, this can produce classes that merely forward calls:

~~~java
@Service
class TaskService {
    private final TaskRepository repository;

    TaskService(TaskRepository repository) {
        this.repository = repository;
    }

    Task findById(long id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

If this class holds no orchestration, rules, transaction boundaries, or reusable behavior, it may just increase the number of files to open while reading code. However, if the read involves authorization, tenant filtering, result transformation, or needs a stable application contract, such a service can be worthwhile.

Consider three cases:

| Situation | Potentially suitable organization |
|---|---|
| Small CRUD feature, single UI, negligible rules | Controller calling a simple data abstraction may suffice in small apps |
| Use case with multiple steps or used by multiple adapters | Create an application service/use case to orchestrate |
| Complex state rules, invariants, or business policies | Put rules in Domain Model/domain service; application service orchestrates |

There is no requirement that every app have the exact same number of layers. Add a layer when it creates a useful responsibility or boundary: transaction control, multi-component coordination, use case reuse, framework isolation, or a meaningful test seam.

## 5. Limit 3: Moving Everything to Services Can Create Giant Services

Bloated Controllers are a problem, yet a Service class holding dozens of use cases is not automatically better architecture. A `TaskService` can gradually accumulate task creation, assignment, approval, report export, reminder emails, and external system syncing. Over time, that class gains many reasons to change and becomes a dependency bottleneck.

Signs of an overly broad service:

- Many unrelated methods sharing nothing except operating on the same entity type.
- Constructors with too many dependencies.
- Small edits in one use case risking impact on unrelated flows.
- Methods sharing ambiguous state or vague helpers.
- Testing one behavior requires instantiating many unrelated components.

Organize services by **use case or related group of behaviors**, rather than purely by database table name. For instance, `CreateTask`, `AssignTask`, and `CompleteTask` can be distinct application operations when they have different rules and dependencies. Not every operation needs its own class if they are very small and share a clear boundary.

Nor should business logic be hidden inside a Helper or Mapper class just to make a Service look smaller. Code location must reflect real responsibility, not cosmetic reshuffling.

## 6. Limit 4: Thin Controllers Do Not Replace Proper Separation of Validation

Validation is often where communication and business responsibilities get confused. Not every check belongs in a single layer.

Distinguish them as follows:

| Check category | Example | Appropriate place |
|---|---|---|
| Binding and format | String fails to parse as date, malformed JSON | Web framework / Controller boundary |
| Input constraints | Required title, max length, valid email format | Form Object / Request DTO and boundary validation |
| Object invariants | Non-negative quantity, non-null status | Domain Model |
| State-based rules | Cannot complete a cancelled task | Domain Model or domain service |
| Context-dependent rules | User may only approve orders assigned to their team | Application service and authorization policy |

Spring MVC can use `@Valid` to validate a Request DTO. The Controller handles binding or validation errors and picks the appropriate response. Yet format-valid data can still be invalid under business rules.

For example, a 40-character title passes validation, yet a locked task cannot be edited. That rule must be checked inside the business operation so it cannot be bypassed when requests arrive from an API or background task.

Do not move all validation into the Controller because the Model can be called from elsewhere. Nor should you push all format checks into the Domain Model, coupling the business model to how web forms collect inputs.

## 7. Limit 5: Authorization Has Multiple Layers and Cannot Rely Solely on Controllers

Controllers can participate in endpoint-level authentication and authorization. For instance, Spring Security can restrict endpoints via configuration or method security. However, permission rules depending on specific data usually need to be checked close to the use case or business logic.

Suppose a user has permission to access the order approval feature, yet may only approve orders belonging to teams they manage. Checking a general role at the Controller is not enough; the application must verify the relationship between the user and the specific order.

A sound structure is:

- Security filters authenticate identity and build the principal.
- The Controller extracts needed identity info and passes it into the command.
- The application service verifies resource-level permissions or calls an authorization policy.
- The Domain Model protects unbreakable state conditions.

A `canApprove` flag that hides a button in the UI only improves user experience. Every request executing the operation must still be verified on the server. Keeping Controllers thin does not mean skipping boundary security; it means placing each authorization decision where sufficient context exists to evaluate it.

## 8. Limit 6: Transactions, Consistency, and Side Effects Need Clear Boundaries

A Controller might call multiple services. If each service opens and commits its own transaction, a multi-step use case can leave inconsistent state when a later step fails.

For instance, assigning a task might update the assignee, write an audit entry, and create an event to send a notification. The application must determine which data changes must succeed or roll back together, and which side effects should run after the transaction commits.

Transaction boundaries usually belong in the application service or use case because it knows all operations being coordinated. The Controller should not drive per-request commit/rollback commands. The Model still guards business invariants, and repositories perform persistence.

For side effects such as sending emails or calling external services, avoid holding a database transaction open across network waits unnecessarily. Record an event inside the same transaction and process it post-commit using a suitable mechanism such as a transactional outbox. This is an application consistency decision, not a trick to shorten the Controller.

## 9. Limit 7: Errors Must Be Mapped at the Right Boundary

A use case may detect nonexistent resources, conflicting states, or denied actions. The Controller must build appropriate responses, yet if every Controller catches and converts every exception itself, error-handling code gets duplicated.

In Spring MVC, `@ControllerAdvice` and handler methods can centralize mapping application errors into HTTP responses:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(TaskNotFoundException.class)
    ResponseEntity<ApiError> handleNotFound(
        TaskNotFoundException exception
    ) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("TASK_NOT_FOUND", "Task not found"));
    }

    @ExceptionHandler(TaskStateConflictException.class)
    ResponseEntity<ApiError> handleConflict(
        TaskStateConflictException exception
    ) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("TASK_STATE_CONFLICT",
                "Current task state does not allow this operation"));
    }
}
~~~

This is an adapter at the web boundary: it translates application-classified errors into HTTP statuses and bodies. Never return stack traces, SQL statements, or internal info to users. Technical logs should be recorded in an appropriate place with controlled access.

Not every error should be caught and turned into `200` with a generic message. Status codes must reflect the API contract; validation, not-found, conflict, unauthorized, and server errors carry distinct meanings.

## 10. Example: A Bloated Controller and How to Split It

Suppose an order approval endpoint needs to load the order, check permissions, check status, update data, and send a notification. If everything sits in the Controller, the method mixes HTTP with business rules:

~~~java
@PostMapping("/{id}/approve")
ResponseEntity<?> approve(
    @PathVariable UUID id,
    @AuthenticationPrincipal AppPrincipal principal
) {
    Order order = orderRepository.findById(id).orElseThrow();

    if (!principal.hasRole("APPROVER")) {
        return ResponseEntity.status(403).build();
    }

    if (order.getStatus() != OrderStatus.PENDING) {
        return ResponseEntity.status(409).build();
    }

    order.setStatus(OrderStatus.APPROVED);
    order.setApprovedBy(principal.userId());
    orderRepository.save(order);

    notificationClient.sendApprovalNotice(order);

    return ResponseEntity.ok(order);
}
~~~

This method has several flaws. It mixes data access, authorization, state transition rules, side effects, and response construction. Rules could be bypassed in another flow; sending the notification could also fail after data is already saved.

You can move orchestration into a use case:

~~~java
public record ApproveOrderCommand(UUID orderId, UUID actorId) {}

public record OrderApprovalResult(
    UUID orderId,
    OrderStatus status,
    Instant approvedAt
) {}

@Service
class ApproveOrder {

    private final OrderRepository orders;
    private final OrderAuthorization authorization;
    private final Clock clock;

    ApproveOrder(
        OrderRepository orders,
        OrderAuthorization authorization,
        Clock clock
    ) {
        this.orders = orders;
        this.authorization = authorization;
        this.clock = clock;
    }

    @Transactional
    public OrderApprovalResult execute(ApproveOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        authorization.requireCanApprove(command.actorId(), order);
        order.approve(command.actorId(), clock.instant());

        return new OrderApprovalResult(
            order.getId(),
            order.getStatus(),
            order.getApprovedAt()
        );
    }
}
~~~

The `Order` object is responsible for guarding valid state transitions. The authorization policy evaluates permissions on the specific order. The use case coordinates loading the order, checking permissions, and executing the operation within a transaction boundary. The example omits recording a notification event; in a real application, notifications should be handled by a mechanism compatible with transactions and retries.

The remaining Controller focuses on HTTP:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final ApproveOrder approveOrder;
    private final OrderResponseMapper responseMapper;

    OrderController(
        ApproveOrder approveOrder,
        OrderResponseMapper responseMapper
    ) {
        this.approveOrder = approveOrder;
        this.responseMapper = responseMapper;
    }

    @PostMapping("/{id}/approval")
    ResponseEntity<OrderResponse> approve(
        @PathVariable UUID id,
        @AuthenticationPrincipal AppPrincipal principal
    ) {
        OrderApprovalResult result = approveOrder.execute(
            new ApproveOrderCommand(id, principal.userId())
        );

        return ResponseEntity.ok(responseMapper.toResponse(result));
    }
}
~~~

The Controller still has logic: reading the ID, obtaining identity, building the command, calling the use case, and mapping the result into a response. That is orchestration and protocol logic suited to the HTTP boundary. The decision of whether the order can be approved lives in the application and Model.

## 11. When Should Some Logic Stay in the Controller?

Do not turn every conditional into a use case or policy. Some logic belongs to requests and responses and is best kept close to the Controller:

- Converting a query parameter into a standard type.
- Picking default values for UI parameters.
- Checking a required endpoint header.
- Choosing a `204` response when a use case returns no content.
- Returning a redirect after a form operation.
- Picking a template for display state.
- Mapping an application outcome to an HTTP status code.
- Building a URL or `Location` header from a resource identifier.

For instance, if an endpoint lets users pick page and page size, the Controller can normalize parameters or apply protocol limits. However, if pagination rules tie to access control or business policies, the application layer must verify them too.

A practical test for deciding placement is asking: "If this same operation were called from another API or background job, would this logic still be needed?" If yes, it is likely application or business logic. If the logic exists solely because of HTTP, HTML, or how the endpoint responds, the Controller is a reasonable place.

## 12. Testing by Responsibility Boundary

The thin controller principle pays off only when boundaries are tested appropriately. Tests can be divided as follows:

| Scope | What to verify |
|---|---|
| Controller / Web layer | Routing, binding, input validation, principal, status codes, headers, responses, and redirects |
| Application service / Use case | Orchestration sequence, resource permissions, repository/port calls, and transaction boundaries |
| Domain Model | Invariants, state transitions, calculations, and business rules |
| Repository / Adapter | Queries, mapping, and external system interactions |
| Integration | Real request flow, security filters, transactions, persistence, and error mapping |

Controller tests need not repeat all business rules if those rules are already tested in the use case and Model. Conversely, use case tests do not verify whether the endpoint returns the right HTTP code or binds the body properly.

In Spring, MVC slice tests can verify the web layer with a mocked use case, while use cases are tested independently with fake repositories or test doubles. Critical flows need integration tests covering the application's real security configuration and database.

Do not use unit test count as sole proof that a Controller is thin. Check whether logic sits in the right place, contracts are clear, and behavior is testable at the corresponding boundary.

## 13. Signs of Mechanical Application

Signs that a team is treating "thin controller" as a purely cosmetic goal:

- Every endpoint has a Service that simply forwards one call without creating a useful boundary.
- Services know about `HttpServletRequest`, `ResponseEntity`, template names, or HTTP status codes unnecessarily.
- The Controller is down to one line while real logic is buried in mappers, helpers, or hard-to-trace event listeners.
- A single catch-all Service holds every use case for the entire module.
- Business rules are checked in the Controller to avoid making the Model complex.
- Every error is caught in the Controller and returned with the same response.
- Hiding buttons in the View is treated as sufficient protection for an action.
- Transactions break into fragments because individual services manage transactions without a use case boundary.

When you spot these signs, trace a request from start to finish and identify where decisions are actually made. Then place responsibilities at the boundary that has full context, rather than merely moving code into another file.

## 14. Applying the Principle Flexibly

Use this sequence when designing an endpoint:

1. Define the HTTP contract: method, path, input, output, and status codes.
2. Identify what belongs to binding, formatting, and protocol responses.
3. Identify the use case the request intends to perform.
4. Put multi-component orchestration and transaction boundaries in an application service when needed.
5. Place invariants and state rules in the Model or domain service.
6. Determine where endpoint-level permissions and resource-level permissions are checked.
7. Design how application errors map into HTTP responses.
8. Test each boundary and run integration tests for critical flows.

Do not add new layers just to match a diagram. If a feature is simple, a Controller calling a small abstraction can suffice. As use cases grow, multiple interfaces share them, or critical rules emerge, separate orchestration and business logic into components with clear responsibilities.

## 15. Key Takeaways

Thin controllers keep the HTTP boundary clear, prevent duplicating business rules, and help multiple interfaces share one behavior. Yet "thin" does not mean zero logic, few lines of code, or forcing one Service per endpoint.

The Controller still needs to handle binding, boundary input data, request identity, and response construction. Application services suit orchestrating use cases and transaction boundaries; Domain Models protect invariants and state transitions; adapters handle communication with databases or external systems.

Merely shifting code from a Controller to a Service without clarifying responsibilities leaves complexity intact. Judge logic placement by reasons to change, required context, and reusability. A good Controller makes it easy for readers to understand how requests are handled, while critical rules are guarded where every calling flow must obey them.
