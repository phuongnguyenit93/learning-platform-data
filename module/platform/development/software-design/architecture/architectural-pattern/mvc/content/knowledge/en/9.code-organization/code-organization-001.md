# Organizing by Technical Role and by Business Feature

In a Model–View–Controller (MVC) application, the Controller receives interactions, the Model manages state and business rules, and the View presents data to the user. When a project has many screens and features, how these components are placed into directories or packages directly affects finding code, changing features, testing, and collaborating across development teams.

Two common organization approaches are **by technical role** (technical layer / role) and **by business feature** (feature / vertical slice). The first groups files of the same type in one place—for example, all Controllers reside in `controller`. The second groups files that serve a single business capability—for example, the orders feature contains the Controller, Model, service, and View related to orders.

There is no single structure that fits every project. What matters is choosing a structure that helps readers find where a behavior is implemented, see dependency boundaries, and change a feature without traversing too many unrelated areas.

## 1. Organizing Code by Technical Role

Organizing by technical role divides source code based on the responsibility of each type of component in the architecture. In MVC, a basic structure typically has directories or packages such as `controller`, `model`, and `view`.

For example, in a sales management application:

```text
src/main/java/com/example/shop/
├── controller/
│   ├── OrderController.java
│   ├── CustomerController.java
│   └── ProductController.java
├── model/
│   ├── Order.java
│   ├── Customer.java
│   └── Product.java
├── service/
│   ├── OrderService.java
│   ├── CustomerService.java
│   └── ProductService.java
├── repository/
│   ├── OrderRepository.java
│   ├── CustomerRepository.java
│   └── ProductRepository.java
└── dto/
    ├── OrderRequest.java
    ├── OrderResponse.java
    └── CustomerResponse.java

src/main/resources/
├── templates/
│   ├── orders/
│   ├── customers/
│   └── products/
└── static/
```

In this structure, to find a Controller, the developer opens `controller`; to find an entity, they open `model`; to find a template, they open `templates`. Each directory represents a clear technical role.

### Advantages

- **Easy to recognize when starting out:** learners can quickly understand the locations of Controller, Model, View, and supporting components.
- **Consistent with MVC architecture:** the directory structure reflects the familiar roles in the architecture.
- **Few directories initially:** suitable for small applications where the number of features and classes is still limited.
- **Easy to apply shared conventions:** rules for all Controllers, repositories, or DTOs can be set in one area.

### Limitations as the Project Grows

As the number of features increases, a single directory can contain a large number of files. An order confirmation feature may require opening `OrderController`, `OrderService`, `OrderRepository`, `Order`, `OrderRequest`, `OrderResponse`, and a template in another location. Files serving the same behavior are scattered by technical type.

This creates several difficulties:

- Understanding a complete feature requires navigating through multiple directories.
- Changing a business requirement can touch many areas and components are easy to miss.
- File names can become generic, such as `CommonService`, `BaseController`, or `Helper`, making responsibilities hard to determine.
- Multiple teams working together may constantly edit shared packages like `service` or `model`.
- Large technical packages can obscure boundaries between business groups.

For example, when adding an order cancellation feature, a developer may need to find rules in `OrderService`, state in `Order`, the endpoint in `OrderController`, return data in `dto`, and the UI in `templates/orders`. Dividing by role is not wrong, but tracing a single change across multiple layers becomes increasingly costly.

## 2. Organizing Code by Business Feature

Organizing by feature places components serving the same business capability into one area. Instead of grouping all Controllers into a single package, the application groups the Controller, service, Model, and communication data for each feature into its own package.

For example:

```text
src/main/java/com/example/shop/
├── orders/
│   ├── OrderController.java
│   ├── OrderService.java
│   ├── Order.java
│   ├── OrderRepository.java
│   ├── OrderRequest.java
│   └── OrderResponse.java
├── customers/
│   ├── CustomerController.java
│   ├── CustomerService.java
│   ├── Customer.java
│   └── CustomerRepository.java
├── products/
│   ├── ProductController.java
│   ├── ProductService.java
│   ├── Product.java
│   └── ProductRepository.java
└── shared/
    └── ...

src/main/resources/templates/
├── orders/
├── customers/
└── products/
```

The `orders` package contains components related to orders; `customers` contains customer components; `products` contains product components. When working on a requirement in the orders feature, most of the code to inspect is located close together.

### Advantages

- **Easy to trace a feature:** the related Controller, service, domain objects, and DTOs reside in the same area.
- **Smaller search scope:** developers can start from the business package instead of searching through large technical packages.
- **Supports task division:** the team responsible for orders can work primarily in `orders`, and the customer team in `customers`.
- **Clarifies business boundaries:** it is clear which feature owns which data and behaviors.
- **Facilitates module extraction:** a feature package with well-defined boundaries can become an independent module when the architecture needs to evolve.

### Limitations and Risks

- Without agreed conventions, each feature may be organized differently.
- A large feature package can still become a catch-all if responsibilities inside are not separated.
- Features may directly access each other's internal classes, creating hard-to-control cross-dependencies.
- Truly shared components may be duplicated across multiple packages if shared parts are not properly identified.
- Newcomers may find it difficult to understand the internal structure of a feature if the package does not clearly express technical roles.

Organizing by feature does not mean every file in a package is allowed to depend on every other file arbitrarily. The Controller should still not contain all business rules; the Model should still not depend on templates or HTTP. Package structure keeps related code close together, while architectural principles govern how classes are allowed to call one another.

## 3. Comparing the Two Organization Approaches

| Criterion | By Technical Role | By Business Feature |
|---|---|---|
| How files are grouped | Controller with Controller, Model with Model | Components serving the same feature |
| Starting point when searching code | Knowing the type of class to find | Knowing the feature to change |
| Tracing a cross-layer request | Often requires switching across multiple directories | Usually within a single feature package |
| Conventions | Easy to standardize by technical type | Requires standardizing structure across features |
| Business isolation | Business boundaries can become scattered | Feature boundaries are easier to identify |
| Independent evolution | Depends on package structure and conventions | Favorable if cross-feature access is controlled |
| Initial fit | Small applications, few features | Applications with many distinct capabilities |
| Notable risk | Technical packages grow bloated | Feature packages grow bloated or form cross-dependencies |

The two ways of grouping code can be visualized as two different slices across the same application:

```mermaid
flowchart TB
    subgraph Layered[By Technical Role]
        direction TB
        LC[Controllers: Order, Customer, Product]
        LS[Services: Order, Customer, Product]
        LM[Models: Order, Customer, Product]
        LV[Views: orders, customers, products]
        LC --> LS --> LM
        LC --> LV
    end
    subgraph Feature[By Business Feature]
        direction LR
        FO[Orders: Controller + Service + Model + View]
        FC[Customers: Controller + Service + Model + View]
        FP[Products: Controller + Service + Model + View]
    end
```

The two diagrams illustrate file arrangement and do not change the nature of MVC. In both cases, the Controller still coordinates requests, the Model still protects data and rules, and the View still presents results.

## 4. Organizing by Feature While Keeping Internal Technical Roles

For medium and large applications, a balanced option is to group by feature at the top level and then divide by technical role inside each feature. This approach is commonly called feature-first with internal layers.

Example of an orders package:

```text
com.example.shop.orders/
├── web/
│   ├── OrderController.java
│   ├── ConfirmOrderForm.java
│   └── OrderDetailsView.java
├── application/
│   ├── ConfirmOrderUseCase.java
│   └── OrderQueryService.java
├── domain/
│   ├── Order.java
│   ├── OrderStatus.java
│   └── OrderPolicy.java
└── infrastructure/
    └── persistence/
        ├── JpaOrderRepository.java
        └── SpringDataOrderRepository.java
```

These roles can be understood as follows:

- `web`: Controller, form, response DTO, or ViewModel; this is the boundary communicating with HTTP and View.
- `application`: orchestrates use cases, defines call sequences and transaction boundaries.
- `domain`: state, behavior, and business rules of orders.
- `infrastructure`: technical implementation details such as ORM, database adapters, or external connections.

Not every project needs all four directories. A simple feature might only have `OrderController`, `OrderService`, `Order`, and `OrderRepository`. As responsibilities or the number of classes grow, internal groups can be separated without creating deep structures upfront.

### Example of Dependency Direction

In a layered organization, the call flow might look like this:

```mermaid
flowchart TD
    W[Web / Controller] --> A[Application use case]
    A --> D[Domain model / policy]
    A --> P[Port / Repository interface]
    I[Infrastructure adapter] -. implements .-> P
    I --> DB[(Database)]
```

The Controller calls the application service. The application service uses domain objects to enforce rules and uses the repository interface to read or save data. The infrastructure adapter implements the repository interface. The domain does not need to know about Spring MVC, template names, or the database type.

In a simple Spring application, the repository interface can be implemented directly by Spring Data. In more complex systems, a port can be defined in application/domain with a separate adapter in infrastructure. The level of abstraction should match actual needs; do not create extra interfaces just to rename a call without establishing a useful boundary.

## 5. Example Flow in a Feature Package

Suppose a user confirms an order. The `orders` package may contain the Controller, use case, and domain object.

The Controller only receives input and calls the use case:

```java
@RestController
@RequestMapping("/orders")
@RequiredArgsConstructor
public class OrderController {
    private final ConfirmOrderUseCase confirmOrder;

    @PostMapping("/{id}/confirm")
    public ResponseEntity<Void> confirm(
            @PathVariable UUID id,
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody ConfirmOrderForm form) {

        confirmOrder.execute(new ConfirmOrderCommand(
            id, principal.userId(), form.note()
        ));
        return ResponseEntity.noContent().build();
    }
}
```

The use case orchestrates the action:

```java
@Service
@RequiredArgsConstructor
public class ConfirmOrderUseCase {
    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    @Transactional
    public void execute(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        accessPolicy.ensureCanConfirm(command.actorId(), order);
        order.confirm(command.note());
        orders.save(order);
    }
}
```

The domain object guards state transitions:

```java
public class Order {
    private OrderStatus status;
    private List<OrderLine> lines;

    public void confirm(String note) {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException();
        }
        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

The classes are placed close together because they belong to the orders feature, yet each class maintains a distinct responsibility. When confirmation rules need to change, developers can locate `Order` and the use case inside the `orders` package. When the endpoint or input handling needs to change, work can be done in `web` without bringing HTTP into the domain.

The example omits imports, constructors, getters, and supporting types to focus on boundaries. Depending on the actual implementation, `OrderRepository` can be an interface in the domain/application package with a JPA adapter in infrastructure.

## 6. Handling Shared Code and Cross-Feature Dependencies

When organizing by feature, key questions are which components are truly shared and how far one feature can access the internals of another.

### Do Not Put Everything into `shared` or `common`

A `shared` package may hold genuinely shared components such as:

- Identifier types or foundational value objects used by multiple features.
- Shared error conventions or shared result types.
- Authentication, configuration, or infrastructure utilities with clear scope.
- Shared UI components if the project has a separate frontend.

Do not turn `shared` into a dumping ground for any class whose placement is unclear. If `OrderCalculationService` only serves orders, it belongs in `orders`; if a rule belongs to customers, keep it in `customers`. Moving a class into `shared` just because multiple places call it can create wide dependencies and obscure business ownership.

### Calling Other Features Through Explicit Contracts

For example, the orders feature needs customer information. Instead of accessing internal classes of `customers`, it can call a query API or a published application interface:

```java
public interface CustomerLookup {
    CustomerSummary findSummary(UUID customerId);
}

public record CustomerSummary(
    UUID id,
    String displayName,
    boolean active
) {}
```

`orders` depends on the minimal data contract required. It does not need to know how `CustomerController`, ORM entities, or internal repositories of `customers` are implemented.

If two features frequently need to access and directly mutate each other's internal data, business boundaries may not be clearly defined yet. In that case, review data ownership, communication contracts, and where the related rules belong.

### Avoiding Circular Dependencies

Bad example: `orders` calls `customers`, while `customers` also directly calls `orders` to update status. Two packages with a circular dependency are hard to test and hard to change independently.

This can be resolved in one of the following ways depending on the business logic:

- Move a rule that coordinates multiple features into an application service at an appropriate level.
- Use an interface or port to invert the technical dependency.
- Emit a domain event or application event when a business occurrence needs to be communicated to other features.
- Extract a genuinely shared concept into a separate module with a stable contract.

Do not create events for every synchronous call. If an operation needs an immediate result to decide whether to proceed or fail, an explicit application interface call can be simpler and easier to understand.

## 7. Organizing Views and UI Resources

In a Spring MVC application using server-side templates, Java code and templates usually live in two different directory trees. Templates can still be organized by feature:

```text
src/main/resources/templates/
├── orders/
│   ├── list.html
│   ├── details.html
│   └── confirm.html
├── customers/
│   ├── list.html
│   └── details.html
└── products/
    ├── list.html
    └── details.html
```

The order Controller returns a template name such as `orders/details`; the template resides in the `orders` area. CSS, JavaScript, and static image files can be grouped by feature if they are not shared resources. Shared components should have a dedicated area with clear naming and responsibility.

For an SPA application, the frontend can be organized similarly:

```text
src/
├── features/
│   ├── orders/
│   │   ├── OrderPage.tsx
│   │   ├── orderApi.ts
│   │   ├── orderModel.ts
│   │   └── components/
│   ├── customers/
│   └── products/
└── shared/
    ├── components/
    └── http/
```

In both UI styles, a feature's View should receive data through a presentation contract and trigger actions through the corresponding Controller or adapter. Placing files close together does not mean the View is allowed to execute business rules on its own.

## 8. Which Structure to Choose for Each Scale?

The following indicators can guide the selection:

| Context | Suggested Structure | Reason |
|---|---|---|
| MVC exercise or small app, a few screens | Simple organization by technical role | Easy to learn, few classes, low organizational overhead |
| App with many relatively independent features | By feature | Focuses code around work tasks and business boundaries |
| Large feature, many rules and adapters | By feature, with internal layers | Keeps related code close while controlling responsibilities |
| Multiple teams owning different areas | Feature/module with public contracts | Reduces conflicts and cross-dependencies |
| System with independently deployable modules | Modules along defined business boundaries | Can evolve into a modular monolith or independent services when needed |

Do not choose a structure merely because a project has many files. File count is one signal, but business cohesion, the number of teams making concurrent changes, rule complexity, and navigation cost are the critical factors.

### Signs to Migrate from Role-First to Feature-First

- The `controller`, `service`, `model`, or `dto` package already contains many files that are hard to locate.
- A single requirement frequently modifies multiple technical packages for the same feature.
- The development team struggles to determine which area owns a business capability.
- Changes to one feature frequently cause merge conflicts with teams working on other features.
- There is a need to isolate modules or enforce clear package access rules.

If existing packages are still small, easy to navigate, and do not create cross-dependencies, there is no need to migrate just to follow a code organization trend.

## 9. How to Refactor Structure Safely

Transitioning from role-based to feature-based organization should be done in small incremental steps to keep the application working and avoid changing business behavior at the same time.

1. **Choose a feature with relatively clear boundaries.** For example, start with `orders`, since its Controllers, services, repositories, and templates are identifiable.
2. **List the classes and resources belonging to the feature.** Identify the related Controller, Model, services, repositories, DTOs, Views, and tests.
3. **Create the feature package.** Move the related classes into `orders`, preserving class names and behaviors where possible.
4. **Update imports and configuration.** Check component scanning, routes, template mappings, ORM configuration, and test fixtures if they depend on old packages.
5. **Check outgoing dependencies.** Identify which classes of `orders` are directly called by other features; create public contracts if needed.
6. **Run relevant tests.** Unit tests, Controller tests, and integration tests for order flows help catch errors caused by moving packages.
7. **Repeat with the next feature.** Only separate internal layers when class count or complexity genuinely warrants it.

Use IDE-assisted refactoring to move Java packages because the IDE can update imports and references. After each batch of changes, check template paths and configurations written as strings, as refactoring tools do not always detect these references.

### Keep a Matching Test Structure

Tests can be organized by feature so developers can find them alongside production code:

```text
src/test/java/com/example/shop/
├── orders/
│   ├── OrderTest.java
│   ├── ConfirmOrderUseCaseTest.java
│   └── OrderControllerTest.java
├── customers/
└── products/
```

Shared integration tests or infrastructure tests can live in a separate package. Wherever placed, test names should clearly indicate the behavior or contract being verified.

## 10. Common Mistakes When Organizing Code

| Mistake | Consequence | Improvement Direction |
|---|---|---|
| Putting every class in `controller`, `service`, `model` even when features grow large | Hard to trace a behavior across layers | Group by feature, then divide roles internally |
| Creating a feature package but letting one class handle everything | Packages are close together, yet responsibilities remain mixed | Maintain boundaries between Controller, application service, domain, and persistence |
| Putting all shared classes into `common` | The shared package becomes a broad dependency point | Only share stable concepts genuinely needed by multiple places |
| Features directly accessing each other's internal entities and repositories | Cross-dependencies and hard to change independently | Expose the required application API or port |
| Creating many layers and interfaces without reason | Increases class count, makes call flows hard to follow | Only separate when there is a clear responsibility or boundary for change |
| Naming top-level packages by technology instead of business | Hard to identify which area owns a capability | Use business names like `orders`, `customers`, `products` |
| Moving packages while forgetting string-based templates or configuration | Application fails at runtime even though Java compiles cleanly | Check routes, template paths, component scan, and integration tests |

## 11. Checklist for Evaluating an MVC Project Structure

- Can a newcomer locate the Controller, Model, and View of a feature without searching too many places?
- Do top-level package names accurately reflect the application's business capabilities?
- Does every class have a clear responsibility regardless of whether it is organized by role or by feature?
- Does the Controller depend on application contracts instead of persistence details?
- Do domain rules avoid depending on HTTP and Views?
- Do features access each other's internals through controlled contracts?
- Does the `shared` package contain only concepts that are genuinely shared?
- Are Views, static resources, and tests placed where they are easy to find alongside the feature?
- Does the current structure match the scale and the way teams modify code?
- Can adding a new feature follow existing conventions without creating unnecessary layers?

## Conclusion

Organizing by technical role groups Controllers, Models, Views, and supporting components by type of responsibility; this approach is simple and easy to understand for small applications. Organizing by feature groups components that serve the same business capability; this approach improves change traceability and boundary management as the application grows. A pragmatic structure typically groups by feature at the top level and divides by role internally when needed. Whichever approach is chosen, MVC principles must still hold: the Controller coordinates interactions, the Model protects state and rules, and the View focuses on presentation.
