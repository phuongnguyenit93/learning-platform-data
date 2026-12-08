# Splitting Folders into Three Groups While Keeping Cross-Dependencies

A project can have three folders named `Controller`, `Model`, and `View` and still lack a clear MVC architecture. Folder names only tell you where files live; they do not automatically determine who is allowed to call whom, which boundaries data crosses, or where business rules belong.

For example, the Controller calls the Repository directly, the View calls a Service to load data itself, and the Model imports `HttpServletRequest` or a utility class living in the Controller. The components are separated into three groups in the directory tree, yet responsibilities remain intertwined. When editing one screen, developers have to trace across multiple packages; when changing HTTP protocols or persistence, changes ripple into business logic.

The core problem is **separating files by role name without separating dependencies by responsibility**. For MVC to be useful, you must define boundaries and dependency directions, then organize packages to make those rules visible, verifiable, and hard to violate.

## 1. Splitting Folders Does Not Mean Architectural Separation

A common structure:

~~~text
src/main/java/com/example/shop/
  controller/
  model/
  view/
~~~

This structure can work for a small application if each group has clear responsibilities. Yet by itself it leaves important questions unanswered:

- Is the Controller allowed to access Repositories directly?
- Is `model` a domain model, DTO, service, or all data classes combined?
- Does the View only display data, or does it call APIs/Services itself?
- Does the domain depend on Servlets, Spring MVC, or the template engine?
- Do multiple Controllers share a single business rule?
- When changing the database or switching from HTML to JSON, which classes must change?

Without answers, packages are merely a way to arrange files.

### 1.1. MVC Is Separation of Responsibilities, Not a Folder-Naming Recipe

MVC describes roles:

- **Model:** state, data, and rules that the application must manage or represent. Depending on the variant, the Model part may include the domain model and presentation data.
- **View:** displays data and provides the interactive interface.
- **Controller:** receives requests or actions, orchestrates processing, and selects the response.

MVC does not require every application to have three top-level packages named `controller`, `model`, `view`. An application can be organized by feature, module, or architectural layer, as long as responsibilities and dependency directions remain clear.

### 1.2. Distinguishing File Location from Dependency Rights

Two classes in different folders can still be tightly coupled. Conversely, two classes in the same package can have distinct responsibilities without needing a module boundary.

Distinguish between:

- **Location:** where the file is placed.
- **Responsibility:** which decisions the class is responsible for.
- **Dependency:** which classes it must know or call to complete its work.
- **Boundary:** which parts are allowed to know details of which other parts.
- **Contract:** data and behavior exposed across the boundary.

Folder structure only helps express these decisions. It does not replace them.

## 2. Signs the Three MVC Groups Still Cross-Depend

### 2.1. Controller Accesses Repository and Handles Business Logic

Example:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {

    private final OrderRepository repository;

    @PostMapping("/{id}/cancel")
    public String cancel(@PathVariable UUID id) {
        Order order = repository.findById(id).orElseThrow();

        if (order.getStatus() == OrderStatus.SHIPPED) {
            throw new IllegalStateException("Cannot cancel");
        }

        order.setStatus(OrderStatus.CANCELLED);
        repository.save(order);

        return "redirect:/orders/" + id;
    }
}
~~~

The Controller handles HTTP, queries persistence, decides the cancellation rule, and mutates state. If a REST endpoint, background job, or message handler also needs to cancel an order, the rule may end up duplicated.

The Controller should convert the request into a command and call an application service. The service orchestrates the use case; the domain model protects state rules; the repository is accessed through an appropriate boundary.

### 2.2. View Accesses Model or Service Directly

For example, a template has a helper that queries the database, or a View component calls `OrderService` directly to load a list.

Consequences:

- The View no longer merely presents supplied data.
- It is hard to tell which request produced which query.
- One render can trigger multiple hidden queries.
- Template tests must initialize additional services and persistence.
- Data-loading logic gets duplicated across multiple Views.

The View should receive a prepared Model/ViewModel. If a client UI needs to fetch more data, it calls an API through a client adapter or ViewModel; it does not directly access internal backend repositories.

### 2.3. Model Depends on Controller or HTTP

A business class accepting `HttpServletRequest`, `ResponseEntity`, Spring MVC `Model`, or template names is a sign that the boundary has been inverted.

Example:

~~~java
public class OrderService {

    public String cancel(
            UUID orderId,
            HttpServletRequest request) {
        // Reads session, updates order, and decides redirect
        return "redirect:/orders/" + orderId;
    }
}
~~~

The service now depends on the web protocol. If the same use case is invoked from a job or message listener, it has to fabricate a fake request or add special branches.

An application service should accept data meaningful to the use case, such as `OrderId`, `UserId`, and `CancelReason`. The HTTP adapter is responsible for reading the request, retrieving the authenticated identity, and deciding the redirect.

### 2.4. Utility Packages Become a Junction for Everything

Classes such as `CommonUtil`, `AppHelper`, `GlobalContext`, or `BaseController` can gradually accumulate:

- Session access.
- Retrieving the current user.
- Data formatting.
- Repository queries.
- Entity conversion.
- Message construction.
- View navigation.

When every package imports the same utility, that package becomes an implicit, hard-to-control coupling hub. Split utilities by specific capability, place them in the responsible layer, and pass dependencies through constructors or explicit contracts.

### 2.5. Circular Dependencies Between Packages

A dependency cycle can look like this:

~~~mermaid
flowchart LR
    C[controller] --> M[model]
    M --> V[view]
    V --> C
~~~

For example:

- Controller calls Model to get data.
- Model calls a View formatter to build a display string.
- View formatter calls a Controller helper to get the current user.

Each package may look "reasonable" on its own, yet none can be changed independently. One small change can require compiling, testing, and understanding all three groups.

Not every dependency between packages is wrong. A Controller depending on an application service is normal. The problem is dependencies pointing against responsibility, forming cycles, or making the business core aware of presentation/infrastructure details.

## 3. Dependency Direction Should Be Defined Upfront

A common organization for web applications:

~~~mermaid
flowchart TB
    Web[Web Adapter: Controller, Request/Response DTO, View]
    App[Application: Use Cases, Commands, Queries]
    Domain[Domain: Business Entities, Value Objects, Policies]
    Ports[Ports: Repositories, External Services]
    Infra[Infrastructure: JPA, HTTP Clients, Message Adapters]

    Web --> App
    App --> Domain
    App --> Ports
    Infra -. implements .-> Ports
~~~

Meaning:

- Web adapters depend on application contracts to invoke use cases.
- Application orchestrates use cases and uses the domain.
- Application/domain defines needed infrastructure capabilities via ports when appropriate.
- Infrastructure implements those ports using databases, HTTP clients, or message brokers.
- Domain does not need to know about Controllers, template engines, or concrete JPA adapters.

This is the standard dependency direction in layered or Ports and Adapters architectures. Small projects may not need every package, yet they should still preserve the principle: communication and storage details do not drive business rules.

### 3.1. Controller Calls Application Service Instead of Controlling the Entire Model

Typical flow:

1. Controller receives the request.
2. Controller binds and validates input structure.
3. Controller retrieves user identity from the security context.
4. Mapper converts the request DTO into a command/query.
5. Application service executes the use case.
6. Domain checks invariants and transitions state.
7. Repository port is used to read/write data.
8. Controller converts the result into a ViewModel or response DTO.
9. View or message converter produces the response.

The Controller can check HTTP-level conditions such as missing parameters or invalid formats. Business rules like "a delivered order cannot be cancelled" must be protected in application/domain so all adapters obey them.

### 3.2. View Depends on Presentation Contracts

The View should know the names and types of data supplied to it, such as `OrderDetailView`. The View should not know:

- `EntityManager` or `Repository`.
- Table structures.
- Transaction rules.
- How to call payment services.
- Session or `SecurityContext` details.
- How an application service is implemented.

If the View needs new data, the Controller or ViewModel coordinates fetching it through an appropriate contract. The template only renders the result.

## 4. Example of a Flawed Organization and How to Fix It

### 4.1. Structure Prone to Coupling

~~~text
com.example.shop
  controller/
    OrderController.java
    CustomerController.java
  model/
    Order.java
    Customer.java
    OrderRepository.java
    OrderService.java
    OrderValidator.java
  view/
    OrderFormatter.java
    CurrentUserHelper.java
    templates/
      orders/
~~~

This structure may still run, yet `model` mixes Entity, Repository, Service, and Validator. Meanwhile `view` has a helper accessing user/session state. Over time, classes will cross-import to compensate for unclear boundaries.

### 4.2. Structure by Responsibility Layer

~~~text
com.example.shop
  web/
    order/
      OrderController.java
      CreateOrderRequest.java
      OrderResponse.java
      OrderHttpMapper.java
    view/
      OrderPageController.java
      OrderPageView.java
      OrderPageMapper.java
      templates/
        orders/
  application/
    order/
      CreateOrderUseCase.java
      CancelOrderUseCase.java
      CreateOrderCommand.java
      CancelOrderCommand.java
  domain/
    order/
      Order.java
      OrderId.java
      OrderStatus.java
      OrderRepository.java
  infrastructure/
    persistence/
      JpaOrderRepository.java
      OrderJpaEntity.java
      OrderPersistenceMapper.java
~~~

In this example:

- `web` handles protocol, binding, View, and mapping.
- `application` orchestrates use cases.
- `domain` holds business rules and data types.
- `infrastructure` implements storage.

Package names and counts can vary by framework. What matters is that each class has a reason to exist and dependencies follow the chosen direction.

### 4.3. Controller After Separating Responsibilities

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final CancelOrderUseCase cancelOrder;
    private final CurrentUserProvider currentUser;

    public OrderController(
            CancelOrderUseCase cancelOrder,
            CurrentUserProvider currentUser) {
        this.cancelOrder = cancelOrder;
        this.currentUser = currentUser;
    }

    @PostMapping("/{id}/cancel")
    public ResponseEntity<Void> cancel(
            @PathVariable UUID id,
            @Valid @RequestBody CancelOrderRequest request) {

        UserId actorId = currentUser.requireUserId();

        cancelOrder.handle(new CancelOrderCommand(
            new OrderId(id),
            actorId,
            request.reason()
        ));

        return ResponseEntity.noContent().build();
    }
}
~~~

The Controller only translates the request into a command and picks the response. It does not know whether the repository uses JPA or SQL, nor does it mutate `Order` state directly.

### 4.4. Application Service Orchestrates the Use Case

~~~java
public class CancelOrderService implements CancelOrderUseCase {

    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    public CancelOrderService(
            OrderRepository orders,
            OrderAccessPolicy accessPolicy) {
        this.orders = orders;
        this.accessPolicy = accessPolicy;
    }

    @Override
    public void handle(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() ->
                new OrderNotFoundException(command.orderId())
            );

        accessPolicy.requireCanCancel(command.actorId(), order);
        order.cancel(command.reason());
        orders.save(order);
    }
}
~~~

The service loads the aggregate, checks permissions via policy, and invokes domain behavior. Transactions can be placed at the application boundary according to project conventions. The repository interface is a contract used by application/domain; the concrete implementation resides in infrastructure.

### 4.5. Domain Protects Invariants

~~~java
public class Order {

    private OrderStatus status;

    public void cancel(String reason) {
        if (status == OrderStatus.SHIPPED
                || status == OrderStatus.DELIVERED) {
            throw new OrderCannotBeCancelledException(status);
        }

        if (reason == null || reason.isBlank()) {
            throw new InvalidCancellationReasonException();
        }

        status = OrderStatus.CANCELLED;
    }
}
~~~

This example illustrates a state transition rule. The domain returns no redirects, knows no HTTP status codes, and does not depend on the Controller. HTML Controllers, REST Controllers, and message handlers alike must all go through the same use case/domain behavior.

## 5. Organize by Layer or by Feature?

There are two common approaches, and neither fits every scale.

### 5.1. Package-by-Layer

~~~text
com.example.shop
  controller/
  application/
  domain/
  infrastructure/
  view/
~~~

Advantages:

- Architectural layers are easy to spot.
- Fits small projects or small teams.
- General dependency rules can be applied.

Disadvantages:

- One feature requires editing multiple distant folders.
- `controller` or `service` packages can grow huge.
- Hard to tell what a business module owns.
- Classes from different features easily depend on one another via shared packages.

### 5.2. Package-by-Feature

~~~text
com.example.shop
  order/
    web/
    application/
    domain/
    infrastructure/
  customer/
    web/
    application/
    domain/
    infrastructure/
  inventory/
    web/
    application/
    domain/
    infrastructure/
~~~

Advantages:

- Classes serving one business capability live close together.
- Easy to see which module owns which use cases and data.
- Public APIs between features can be restricted.
- Easier to extract modules as the application grows.

Disadvantages:

- Subpackage names may repeat.
- Without dependency rules, features can still reach deep into each other.
- Temptation to create an oversized `shared`/`common` layer to avoid duplication.

### 5.3. Combining Layer and Feature

A usually balanced option:

~~~text
com.example.shop
  order/
    api/
    application/
    domain/
    infrastructure/
  customer/
    api/
    application/
    domain/
    infrastructure/
  shared/
    kernel/
  bootstrap/
~~~

Here each feature holds its own related classes, while `shared` contains only genuinely shared and stable abstractions. Do not dump everything hard to classify into `shared`.

Whether choosing package-by-layer or package-by-feature, define each module's public API and the dependency direction between them.

## 6. Distinguishing Model, Domain Model, and ViewModel

One source of coupling is using the word `Model` for too many kinds of data.

| Type | Purpose | Should It Depend on View/HTTP? |
|---|---|---|
| Domain Model | Protect state and business rules | No |
| Persistence Entity | Map storage structure | Should not depend on View; normally belongs only to persistence adapter |
| Request DTO | Receive data from client | May depend on validation at web boundary |
| Application Command/Query | Express use case request | Should not depend on HTTP or templates |
| Response DTO | Expose data via API | Belongs to communication adapter |
| ViewModel | Prepare data for a screen | May contain display labels/states; should not contain persistence logic |

It is not mandatory to create all of these types in every application. Separate them when they have different lifecycles, ownership, or reasons to change.

### 6.1. Do Not Use Entities as Contracts for Views and APIs

Returning Entities directly tends to cause:

- Leakage of internal fields.
- Serialization pulling in unwanted relationships.
- Clients coupling to database structure.
- Schema changes breaking APIs.
- Views triggering unintended lazy loading.

Use DTOs or ViewModels suited to the boundary. Mappers convert between models and keep communication layers from leaking persistence structures.

### 6.2. Do Not Put Presentation Data into the Domain

The domain should not store `statusLabel`, `formattedTotal`, `isDialogOpen`, or `redirectUrl`. These are UI or protocol data.

The domain should hold business-meaningful state such as `OrderStatus` and `Money`. Presentation layers convert them into labels, formatted strings, or display flags.

## 7. Cross-Dependencies Are Not Just Import Cycles

A project can have no direct import cycles yet still be heavily coupled.

### 7.1. Coupling via Shared Data

Multiple packages may mutate the same mutable object or database table without a clear contract. Changing one field forces multiple components to update simultaneously.

Identify the data owner, mutation rules, and allowed APIs. For business modules, prefer access via use cases or public interfaces rather than directly modifying internal structures.

### 7.2. Coupling via Global State

Static singletons, `ThreadLocal`, application contexts, or global session helpers hide dependencies from constructors. A class can invoke any service without revealing it in its signature.

Prefer constructor injection and passing required data via parameters. Global state should only be used with clear infrastructure justification and controlled lifecycles.

### 7.3. Coupling via Names and Implicit Conventions

If a Controller must know table names, internal template names, or persistence status strings to operate, it depends on implementation details.

Use enums/value objects and explicit contracts. View names can be part of a web adapter's presentation decision, but should not be passed backward into application/domain.

### 7.4. Coupling via Callbacks and Events

Events can reduce direct dependencies, yet they do not automatically make an architecture loosely coupled. If every module emits and listens to events without clear schemas, versions, or owners, coupling simply shifts from method calls to events.

Define who owns an event, when it is emitted, its semantics, idempotency/repeatability, and error handling. Use events when temporal decoupling or change notifications are needed; do not use them merely to dodge a straightforward dependency.

## 8. Rules for Keeping Boundaries Clear

A few short rules can be recorded in architecture documentation:

1. Controllers depend only on application APIs, mappers, and needed web components.
2. Views receive only presentation data; they do not access repositories.
3. Application does not depend on Controllers, the Servlet API, or template engines.
4. Domain does not depend on web frameworks or persistence adapters.
5. Infrastructure implements ports defined by application/domain.
6. Never return persistence Entities directly over HTTP or to Views.
7. Never place business rules in Controllers, templates, or binding layers.
8. Other modules access only public APIs and do not import internal packages.
9. Avoid dependency cycles between packages/modules.
10. Use constructor injection so dependencies are visible in source code.

These are guiding rules. Projects may have justified exceptions, provided those exceptions have explicit rationale and narrow scope.

## 9. Enforcing Dependencies with Tools

Manual review helps, yet it is not enough as package counts grow. Dependency analysis tools or architecture tests can prevent violations from creeping back in.

### 9.1. ArchUnit Checking That Domain Does Not Depend on Web

Example with ArchUnit:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_web =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..web..",
                "jakarta.servlet..",
                "org.springframework.web.."
            );
}
~~~

This rule illustrates banning domain dependencies on web packages. Adjust package patterns and imports to match the project's actual structure.

### 9.2. Checking That Packages Form No Cycles

If a project uses package-by-feature, you can check that slices have no circular dependencies:

~~~java
@ArchTest
static final ArchRule feature_packages_are_acyclic =
    slices()
        .matching("com.example.shop.(*)..")
        .should().beFreeOfCycles();
~~~

Rules must be applied with appropriate patterns. If top-level packages include `shared`, `bootstrap`, and features, specify which slices are checked so valid shared infrastructure packages are not treated as features.

### 9.3. Enforcing Dependencies in the Build

In multi-module Gradle or Maven projects, domain/application can be separated into dedicated modules. The build will reject changes if the domain module adds a dependency on the web adapter. This is stronger than package conventions because dependencies are enforced at build time.

There is no need to split into many build modules too early. Package boundaries plus architecture tests may suffice for small apps; build modules are useful when multiple teams or features need independent ownership.

## 10. Step-by-Step Refactoring When Cross-Coupling Already Exists

Do not move files in bulk just to make a pretty directory tree. Start from one concrete business flow and clarify responsibilities.

### Step 1: Pick one use case

For example, cancelling an order. Trace the request from Controller to repository and final response.

### Step 2: List currently mixed responsibilities

Mark which parts are:

- HTTP binding and response.
- Structural validation.
- Business rules.
- Transaction orchestration.
- Persistence access.
- Presentation data mapping.

### Step 3: Define the application contract

Create commands/queries and use cases with data types independent of HTTP. Include only information the use case needs, such as `OrderId`, `ActorId`, and `reason`.

### Step 4: Move rules to domain/application

Put state transition conditions into domain behaviors or policies. The Controller should not check state itself and mutate fields.

### Step 5: Separate the persistence adapter

If needed, define a repository port and have the JPA/SQL adapter implement it. Avoid letting application depend on concrete implementations.

### Step 6: Keep Views/APIs at the boundary

Create a ViewModel or Response DTO. The Controller maps commands/results into presentation data. The View does not access Services or Repositories itself.

### Step 7: Add behavior and dependency tests

Test use cases, Controller responses, and architecture rules. Only then move classes or reorganize packages into the chosen structure.

### Step 8: Repeat for the next flow

Once one flow has clear boundaries, apply the same principles to the next use case. Avoid refactoring the entire project in one giant change without protective tests.

## 11. Testing to Detect Coupling

Both behavior and structure must be tested.

| Test Type | Question to Answer |
|---|---|
| Domain unit test | Are rules correct without Spring/HTTP? |
| Application unit test | Does the use case orchestrate properly through ports? |
| Controller test | Is the request converted into a command and response correctly? |
| View/template test | Does the View render from provided data without accessing infrastructure? |
| Integration test | Do persistence adapters and transactions work properly? |
| Architecture test | Does domain depend on web; do packages have cycles? |
| Contract test | Are DTOs and statuses stable for clients? |

A good sign is being able to test domain with plain JUnit, test application with fake ports, test Controllers with MockMvc, and test persistence separately. If testing a domain rule requires booting the servlet container, database, and template engine, boundaries may be mixed.

## 12. Common Misconceptions

### Creating three folders means MVC is applied

Three folders do not prove responsibilities are separated. You must check which class calls which and which layer owns which decisions.

### Every data class belongs in Model

Entities, DTOs, commands, projections, and ViewModels have different purposes. Dumping them into one generic `model` package turns it into a catch-all and blurs boundaries.

### Controllers must be as thin as possible at any cost

A thin Controller is good when it forwards requests through an application contract. However, do not push all processing into a global helper or an unbounded service. The goal is right-sized responsibility, not minimizing Controller line counts.

### Ban all dependencies between packages

An application needs directional dependencies. Controller depending on application makes sense; application using domain makes sense. Ban wrong-way dependencies, cycles, and unauthorized internal imports—not all cross-package references.

### Using interfaces for every class solves coupling

Interfaces do not automatically create good architecture. An interface mirroring every method of a single implementation without representing a contract can just add indirection. Create ports when protecting a boundary or swapping adapters, not simply so every class has an interface.

### Switching entirely to package-by-feature eliminates cross-dependencies

Package-by-feature groups responsibilities by capability, yet modules can still import deeply into one another. You still need public APIs, dependency rules, and architecture tests.

### Use events instead of method calls for everything

Events do not eliminate coupling around schemas, ordering, retries, and semantics. Use events when notification or temporal decoupling is needed; use direct calls when synchronous relationships are simple and clear.

## 13. MVC Structure Review Checklist

- [ ] Controllers do not access Repositories directly for normal use cases.
- [ ] Controllers do not contain business state-transition rules.
- [ ] Views do not access internal Services or Repositories.
- [ ] Application services do not accept `HttpServletRequest`, `ResponseEntity`, or template names.
- [ ] Domain does not depend on Spring MVC, Servlet API, or template engines.
- [ ] Persistence Entities are not arbitrarily used as API/View contracts.
- [ ] Request DTOs, commands, response DTOs, and ViewModels have clear purposes.
- [ ] Dependencies are passed via constructors or explicit contracts.
- [ ] Packages/modules have defined dependency directions and public APIs.
- [ ] There are no unintended dependency cycles.
- [ ] Architecture tests protect critical rules.
- [ ] Domain/application can be tested without booting the web stack.

## Conclusion

Splitting a project into `controller`, `model`, and `view` is only a file-organization step. If Controllers access persistence and process business logic, Views call Services themselves, or Models depend on HTTP, the three groups remain architecturally tangled. Define responsibilities, contracts, and dependency directions first; let Controllers act as adapters, application orchestrate use cases, domain protect rules, infrastructure implement storage details, and Views merely present supplied data. You can organize by layer, feature, or a combination of both, while controlling dependency cycles and testing architectural rules so the folder structure reflects genuine boundaries.
