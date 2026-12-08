# Package Boundaries for Model, View, and Controller

MVC (Model–View–Controller) separates an application into three responsibilities: the Model manages state and business rules, the View presents data, and the Controller receives interactions and coordinates processing. This separation only holds long-term value when the source code structure also reflects those boundaries. If all classes are placed in a single shared package, or if Controller, Model, and View depend circularly on one another, finding code, changing features, and testing become increasingly difficult.

Good package organization helps readers recognize which responsibility a class belongs to, restricts allowed dependencies, and identifies where to extend when adding functionality. There are two common organization approaches: **package by layer** and **package by feature**. Both can be used with MVC; the right choice depends on application scale, number of features, and how development teams work.

## 1. What Is a Package Boundary and Why Does It Matter?

A package boundary is an organizational boundary in source code, typically expressed through package names, access visibility, and dependency rules between groups of classes. A good boundary answers three questions:

- Which part of the application is this class responsible for?
- Which packages are allowed to use this class?
- When changing a feature or an implementation detail, which scope of source code needs to change accordingly?

For example, an order management application may contain `OrderController`, `Order`, `OrderRepository`, and the template `orders/detail.html`. If all are placed in the same package or in an unstandardized directory, developers struggle to tell which class handles HTTP, which contains domain rules, and which only serves display.

When boundaries are clear:

- The Controller does not need direct access to database tables or SQL queries.
- The business Model does not depend on requests, responses, or templates.
- The View receives prepared data for presentation and does not execute business rules itself.
- Features can be developed and tested within an easily identifiable scope.
- Changes to the UI or storage have minimal ripple effects on the rest of the system.

Packages do not automatically create good architecture. Simply renaming directories to `model`, `view`, and `controller` without controlling dependencies still allows classes to call across arbitrarily. Directory structure, import rules, access modifiers, and architecture tests must reinforce one another.

## 2. Defining Responsibilities Before Splitting Packages

Before choosing a package layout, agree on what belongs to each part of MVC.

| Part | Content that typically belongs here | Content that should not be placed here |
|---|---|---|
| Model | Domain entities, value objects, state, and business rules; application services may live in a separate package to orchestrate use cases | HTML, CSS, `HttpServletRequest`, template names, or UI control statements |
| View | Templates, components, layouts, UI resources, and presentation code | Database queries, authorization rules, or key business decisions |
| Controller | Routes, request mapping, boundary input validation, calling use cases, and choosing response types | SQL, lengthy business logic, DOM manipulation, or detailed UI construction |

In a Java application, not every component of the View is a Java package. HTML templates, CSS, JavaScript, and images typically reside in resource directories such as `src/main/resources/templates` or `src/main/resources/static`. A presentation-side Java package may contain presenters, View Models, formatters, or server-side components if the framework uses them.

Model must also be understood in context. The business Model is the part that describes the application domain. `org.springframework.ui.Model` in Spring MVC is merely a container of attributes that the Controller passes to the View; it is not the entire business Model. Database mapping classes can live in a separate persistence adapter, although small applications may share entities and domain objects when doing so does not leak infrastructure details.

## 3. Package by Layer

With package by layer, classes sharing the same technical responsibility are placed in the same package. A typical Java structure:

```text
src/main/java/com/example/shop/
├── controller/
│   ├── OrderController.java
│   └── CustomerController.java
├── application/
│   ├── OrderService.java
│   └── CustomerService.java
├── model/
│   ├── order/
│   │   ├── Order.java
│   │   ├── OrderLine.java
│   │   └── OrderStatus.java
│   └── customer/
│       ├── Customer.java
│       └── CustomerId.java
├── repository/
│   ├── OrderRepository.java
│   └── CustomerRepository.java
├── persistence/
│   ├── JpaOrderRepository.java
│   └── JpaCustomerRepository.java
└── presentation/
    ├── order/
    │   ├── OrderDetailViewModel.java
    │   └── OrderViewMapper.java
    └── customer/
        └── CustomerViewModel.java

src/main/resources/
├── templates/
│   ├── orders/
│   │   ├── detail.html
│   │   └── list.html
│   └── customers/
│       └── detail.html
└── static/
    ├── css/
    └── js/
```

Here, `controller` holds web Controllers, `model` holds the domain model, `application` orchestrates use cases, `repository` holds data access contracts, and `persistence` holds concrete implementations. `presentation` holds data or mappers serving the View. Templates and static resources are placed in `resources` because they are not Java packages.

### 3.1. Advantages

- Easy to recognize the technical layers of the system.
- Suitable for small applications or applications with few features and relatively uniform business rules.
- Newcomers can easily find a Controller, service, Model, or repository by responsibility type.
- General dependency rules can be applied across layers.

### 3.2. Limitations

As the number of features grows, each layer package can become a hub holding a large number of classes. To understand the order placement feature, a developer must navigate across `controller`, `application`, `model`, `repository`, `persistence`, and `presentation`. Classes of a single feature are scattered across multiple locations.

A single `controller` package may also contain dozens of unrelated Controllers. If a layer package allows every class to call every other class in the same layer, cross-dependencies between features grow easily and become hard to spot.

Therefore, package by layer is usually suitable at small to medium scale or when teams are structured around technical layers. As the system grows, it can transition to package by feature or combine both approaches.

## 4. Package by Feature

With package by feature, classes serving the same business capability are placed close together. For example:

```text
src/main/java/com/example/shop/
├── order/
│   ├── OrderController.java
│   ├── OrderApplicationService.java
│   ├── Order.java
│   ├── OrderLine.java
│   ├── OrderRepository.java
│   ├── JpaOrderRepository.java
│   └── OrderDetailViewModel.java
├── customer/
│   ├── CustomerController.java
│   ├── CustomerApplicationService.java
│   ├── Customer.java
│   ├── CustomerRepository.java
│   └── CustomerViewModel.java
└── shared/
    ├── error/
    └── web/

src/main/resources/
└── templates/
    ├── orders/
    └── customers/
```

The `order` package contains the main components of the order feature; the `customer` package contains the components of the customer feature. A change in the order placement flow can usually be made by reading classes in the same source code area.

### 4.1. Advantages

- Classes related to the same feature sit close together.
- Easy to locate the scope of change when adding a use case.
- Reduces constant navigation across many layer packages.
- Ownership can be assigned by feature team or business domain.
- Facilitates modularization when features need to be deployed or tested more independently.

### 4.2. Limitations

Without internal conventions, a feature package can mix Controllers, persistence entities, business Models, View Models, and presentation logic. The package name indicates the feature, not necessarily the dependency boundaries.

Additionally, feature packages may directly call one another excessively. For example, `order` reaches deep into the internal structure of `customer`, while `customer` depends on `order`'s Controller. This creates circular dependencies and makes both features difficult to change independently.

To avoid that issue, each feature needs conventions regarding public components, internal components, and contracts permitted for use by other features.

## 5. Combining Feature-Based and Layer-Based Organization

For MVC applications with many features, a hybrid approach often strikes a good balance between discoverability and responsibility boundaries. Top-level packages are divided by feature; inside each feature, groups of classes are divided by responsibility.

```text
src/main/java/com/example/shop/
├── order/
│   ├── web/
│   │   ├── OrderController.java
│   │   └── OrderDetailViewModel.java
│   ├── application/
│   │   ├── PlaceOrderUseCase.java
│   │   └── OrderQueryService.java
│   ├── domain/
│   │   ├── Order.java
│   │   ├── OrderLine.java
│   │   └── OrderRepository.java
│   └── infrastructure/
│       └── JpaOrderRepository.java
├── customer/
│   ├── web/
│   ├── application/
│   ├── domain/
│   └── infrastructure/
└── shared/
    ├── security/
    └── error/
```

In this example:

- `order.web` contains the Controller and data types serving web communication.
- `order.application` orchestrates use cases and queries.
- `order.domain` contains business rules along with domain-owned repository contracts.
- `order.infrastructure` implements storage or technical integrations.

Package names can vary depending on project conventions. Some projects use `controller` instead of `web`, `model` instead of `domain`, or place repository contracts in `application.port`. What matters is that roles and dependency directions are uniformly understood.

### 5.1. When to Use the Hybrid Structure?

The hybrid structure is useful when:

- The application has many independent business features.
- A feature has multiple Controllers, use cases, and domain rules.
- Teams need to own features from UI through business logic and integration.
- There is a need to control dependencies among web, domain, and infrastructure.

It is unnecessary to create all four subpackages for every feature. A simple CRUD feature may only need `web` and `application`; only add separate `domain` or `infrastructure` packages when responsibility and complexity genuinely require them.

## 6. Dependency Rules Between Packages

Package names only describe locations. Dependency rules determine which classes are allowed to reference which classes. A useful principle is that communication and infrastructure details depend on application or domain contracts; the business Model does not depend on the web framework or UI.

```mermaid
flowchart TB
    W[Web / Controller] --> A[Application]
    A --> D[Domain Model]
    A --> P[Repository Port]
    I[Persistence Adapter] -. implements .-> P
    I --> DB[(Database)]
    W --> V[View Model / Presenter]
    V --> T[View Template]
```

The rules can be stated at a high level:

| Source Package | May Depend On | Should Avoid Depending On |
|---|---|---|
| `web` / `controller` | Application services, commands/queries, request models, View Models, and web framework APIs | SQL, internal ORM entities, detailed business rules |
| `application` | Domain Model, repository/gateway contracts, and application data types | Servlet API, templates, CSS, or concrete JPA implementations |
| `domain` / `model` | Domain concepts and required foundational libraries | Controllers, Views, HTTP, Spring MVC, databases, or specific ORMs |
| `infrastructure` / `persistence` | Contracts to implement and infrastructure libraries | Forcing the business Model to depend back on the implementation |
| `view` / `presentation` | View Models, prepared data, and presentation frameworks | Repositories, SQL queries, or business rules that mutate data |

In a simple MVC project, the Controller may call a service and pass data directly to the View. As the application grows larger, defining explicit application services and repository ports prevents the Controller from becoming a home for business logic or queries.

### 6.1. Avoiding Circular Dependencies

Example of an undesirable dependency:

```text
order.controller -> customer.controller
customer.controller -> order.controller
```

Two Controllers calling each other makes orchestration flow hard to follow and prone to loops. If the order feature needs customer information, it should call an application contract such as `CustomerQueryService` or an appropriate use case instead of calling the customer Controller.

Similarly, the Model should not import a View Model just to retrieve a display string; the View should not call back into a Controller or repository to load data on its own. Pass data through contracts at appropriate boundaries.

### 6.2. Keeping Package APIs Small and Intentional

Do not make every class `public` if it only serves internally within a package. In Java, package-private visibility (omitting `public`) helps restrict usage from other packages. Service interfaces or required data types can be made public, keeping mappers and implementations internal when sharing is unnecessary.

For example:

```java
package com.example.shop.order.application;

public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}

record PlaceOrderResult(String orderNumber) {}
```

This example illustrates package visibility in Java; if `PlaceOrderResult` needs to be used by a Controller in another package, that type must have appropriate visibility or be placed in an intentional public contract package. Do not widen access modifiers merely to make an arbitrary import compile.

## 7. Example Request Flow Across Package Structure

Suppose a user submits a request to create an order. With a hybrid feature-and-layer structure, the flow might proceed as follows:

```mermaid
sequenceDiagram
    actor User as User
    participant C as order.web.OrderController
    participant A as order.application.PlaceOrderUseCase
    participant D as order.domain.Order
    participant R as order.domain.OrderRepository
    participant I as order.infrastructure.JpaOrderRepository
    User->>C: POST /orders
    C->>C: Bind and validate PlaceOrderForm
    C->>A: execute(PlaceOrderCommand)
    A->>D: Create Order and apply domain rules
    A->>R: save(order)
    R-->>A: Save result
    Note over R,I: Runtime adapter configured to implement repository port
    A-->>C: PlaceOrderResult
    C-->>User: Redirect or response
```

The Controller only handles the HTTP boundary and converts data into a command. The application use case orchestrates the operation. The Domain Model checks rules and maintains valid state. The repository port describes persistence needs; the infrastructure adapter executes them via JPA or JDBC. The result returns to the Controller to choose the response.

An abridged example of the packages and classes:

```java
// order/web/OrderController.java
package com.example.shop.order.web;

@Controller
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public String create(@Valid @ModelAttribute PlaceOrderForm form,
                         BindingResult errors) {
        if (errors.hasErrors()) {
            return "orders/new";
        }

        PlaceOrderCommand command = new PlaceOrderCommand(
            form.customerReference(), form.lines()
        );
        PlaceOrderResult result = placeOrder.execute(command);
        return "redirect:/orders/" + result.orderNumber();
    }
}
```

```java
// order/application/PlaceOrderUseCase.java
package com.example.shop.order.application;

public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
```

```java
// order/domain/OrderRepository.java
package com.example.shop.order.domain;

public interface OrderRepository {
    void save(Order order);
}
```

```java
// order/infrastructure/JpaOrderRepository.java
package com.example.shop.order.infrastructure;

@Repository
class JpaOrderRepository implements OrderRepository {
    // Implemented with Spring Data JPA or EntityManager.
}
```

These snippets outline locations and contracts; a runnable project must fully define the command, result, form, entity, constructor injection, imports, and Spring configuration to register the implementation. Exchange types such as `PlaceOrderCommand` and `PlaceOrderResult` must have appropriate visibility (typically `public` in their own files or in a public contract package) if the Controller and application use case are in different packages. The example shows that the Controller only imports the use case contract, while the infrastructure class implements the repository port. The Controller does not need to import `JpaOrderRepository`.

## 8. Where to Place Views and UI Resources?

For server-rendered applications, templates typically live outside `src/main/java`:

```text
src/main/resources/
├── templates/
│   ├── layout/
│   │   └── main.html
│   └── orders/
│       ├── new.html
│       ├── detail.html
│       └── list.html
└── static/
    ├── css/
    └── js/
```

The Controller can return the logical View name `orders/detail`; the framework resolves the corresponding template by convention. The View receives attributes that the Controller placed into the model container or View Model. Do not place HTML templates into the domain package or have entities hold template file names.

If the UI is an SPA built as a separate frontend project, frontend components and routes are often organized by feature similarly:

```text
frontend/src/
├── features/
│   ├── orders/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── api/
│   │   └── types/
│   └── customers/
│       ├── components/
│       ├── pages/
│       ├── api/
│       └── types/
└── shared/
    ├── components/
    └── utilities/
```

A frontend component is not a server-side Controller. It manages interactions and calls APIs; the backend Controller remains the entry point receiving HTTP requests on the server. Name them clearly to avoid confusing UI components, client-side controllers, and backend MVC Controllers.

## 9. Consistent Package and Class Naming

Package names should be short, lowercase, and describe the role or feature. Class names use nouns or noun phrases expressing purpose. Some reference conventions:

| Component Type | Example Name |
|---|---|
| Controller | `OrderController`, `OrderApiController` |
| Application service / use case | `PlaceOrderUseCase`, `OrderQueryService` |
| Business Model | `Order`, `OrderLine`, `Money` |
| Repository port | `OrderRepository` |
| Persistence adapter | `JpaOrderRepository`, `JdbcOrderRepository` |
| Request model | `PlaceOrderForm`, `CreateOrderRequest` |
| View Model | `OrderDetailViewModel` |
| Mapper | `OrderViewMapper`, `OrderPersistenceMapper` |

Avoid generic packages like `utils`, `common`, `misc` containing unrelated classes. If there are shared components, group them by specific capability such as `security`, `error`, `clock`, or `pagination`. The `shared` package should be small and contain genuinely shared contracts; do not turn it into a place for any class that is hard to categorize.

## 10. Enforcing Boundaries with Tools and Conventions

### 10.1. Restricting Access Visibility

In Java, package-private keeps classes scoped to the package. Constructors, methods, and fields should also have the minimum necessary visibility. Do not make persistence implementations public just so Controllers or other packages can call them directly.

### 10.2. Architecture Dependency Checks

ArchUnit or build tool module rules can be used to verify critical boundaries. For example, checking that the domain package does not depend on Spring Web:

```java
@AnalyzeClasses(packages = "com.example.shop")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnWeb =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("org.springframework.web..", "jakarta.servlet..");
}
```

This rule is an illustrative example; adjust the root package and web libraries to match the project. Additional rules can ensure `web` does not depend on `infrastructure`, or that features only access public APIs of other features.

### 10.3. Organizing Tests to Match Production Structure

Tests should reflect the scope of responsibility they verify. Test packages can mirror the source code:

```text
src/test/java/com/example/shop/
├── order/
│   ├── web/OrderControllerTest.java
│   ├── application/PlaceOrderUseCaseTest.java
│   ├── domain/OrderTest.java
│   └── infrastructure/JpaOrderRepositoryTest.java
└── customer/
    └── ...
```

Domain unit tests do not need a Spring context or database. Controller tests can mock the use case and check routes, validation, status, or redirects. Repository adapter tests need a test database to verify mapping and queries. Placing tests close to their corresponding packages helps readers locate verification evidence for each boundary.

## 11. Common Mistakes

**Splitting into only three packages `model`, `view`, `controller` and stopping there.** This structure may suffice for small examples, but in large applications each package easily becomes a container for hundreds of classes. Group further by feature or domain when needed.

**Putting every data class into `model`.** Domain entities, ORM entities, request DTOs, and View Models serve different purposes. Placing them all in one package without distinction makes it easy for Controllers and Views to misuse internal data types.

**Placing templates into Java packages.** HTML, CSS, and JavaScript are normally resources or part of a frontend project. Keep them where the framework and build tools expect them; Java packages can hold presenters or View Models.

**Letting the Controller access persistence directly.** Having the Controller import `JdbcTemplate`, `EntityManager`, or a JPA adapter couples the communication layer to storage technology. Call application services or query services through contracts instead.

**Letting a feature call another feature's Controller.** A Controller is a protocol adapter, not an internal API between features. Call the target feature's public use case or service.

**Creating an oversized `shared` package.** A component without an obvious place does not automatically mean it is truly shared. Place classes near where responsibility is owned and only move them to `shared` when multiple parties use the same stable concept.

**Creating too many empty packages or intermediate layers.** Every package should represent a meaningful boundary. Do not create `service`, `manager`, `helper`, `adapter` for a feature with only one simple class if it does not help control dependencies or find code.

**Not checking dependencies after the structure is established.** Initial conventions are easily broken as new features are added. Review checklists, package-private visibility, and architecture tests can preserve boundaries over time.

## 12. Choosing a Package Structure by Scale

| Context | Structure to Consider | Reason |
|---|---|---|
| Exercise or small CRUD application | Simple layer-based | Few classes, easy to understand and get started |
| Medium app with multiple distinct features | Feature-based | Keeps related classes together and limits scope of change |
| Large app, complex business logic | Feature combined with internal layers | Expresses the business domain while controlling technical dependencies |
| Multiple development teams or independently deployable modules | Clear feature/module boundaries and controlled internal APIs | Reduces cross-dependencies and supports ownership |

There is no single package structure suitable for every application. You can start with a simple structure and split packages when class count, change frequency, or dependency volume makes finding and controlling code difficult. Avoid building complex architectures solely in anticipation of a hypothetical change with no real need yet.

## 13. Package Boundary Review Checklist

When reviewing an MVC source code structure, check:

1. Do packages clearly express the feature or responsibility of the classes inside?
2. Does the business Model avoid depending on Controllers, Views, HTTP, or persistence frameworks?
3. Does the Controller call application services/use cases instead of directly accessing SQL or repository implementations?
4. Does the View receive appropriate presentation data and avoid calling the storage layer directly?
5. Are templates, CSS, JavaScript, and UI resources in the locations expected by the framework/build?
6. Do features call one another through public contracts instead of reaching deep into internal packages?
7. Are there any circular dependencies among Controller, Model, View, or across features?
8. Are internal classes restricted to appropriate access visibility?
9. Are there architecture tests or review conventions to detect dependency violations?
10. Is the current structure proportional to the actual scale and complexity?

## Conclusion

Package boundaries help source code structure reflect MVC responsibilities and constrain dependencies between parts. Organizing by layer makes it easy to find classes by technical role; organizing by feature keeps components of the same capability close together; combining features with internal layers is often suitable when an application has rich business logic and needs stricter architectural control. Whichever approach is chosen, the business Model must remain independent of UI and infrastructure, the Controller should coordinate through application contracts, and the View should only present prepared data. Dependency rules, access visibility, and architecture tests are what keep package boundaries effective over time.
