# Scope of Base Classes and Shared Components

In an MVC application, multiple Controllers, Services, Models, or Views may need to perform similar tasks. For instance, multiple pages need pagination; multiple business operations need permission checks; multiple Entities need to store creation and update timestamps; multiple Controllers need to return errors in a uniform format.

These parts can be reused through a base class, a shared component, utility functions, or an interface contract. However, not every piece of code appearing in multiple places belongs in a parent class or a shared library. It is necessary to determine the actual scope of the rule, the component's responsibility, and which modules are permitted to use it.

The goal is to place shared code at the right boundaries so MVC components remain consistent, testable, and independently changeable. An oversized base class or a catch-all utility package can couple modules together and cause small changes to ripple across the entire application.

## 1. How Do Base Classes and Shared Components Differ?

### 1.1. Base Class

A base class is a class inherited by other classes to obtain common fields or behaviors. It may provide:

- Shared data fields or state.
- Implemented methods that subclasses can use.
- Abstract methods for subclasses to supply specialized parts.
- Hooks allowing subclasses to customize a step in a workflow.

For example, an `AuditedEntity` class can provide `createdAt` and `updatedAt` for Entities that need to track creation/update history.

Inheritance establishes an "is-a" relationship: a subclass is a specialized form of the parent class in both model meaning and behavioral contract. If a subclass cannot honor the parent class's contract, inheritance is usually inappropriate.

### 1.2. Shared Component

A shared component is an object or module providing a single responsibility used by multiple places through a clear contract. It does not require a parent class or inheritance relationship.

Examples:

- `PageRequestFactory` normalizes pagination parameters.
- `CurrentUserProvider` provides the authenticated identity.
- `OrderAccessPolicy` checks order access permissions.
- `MoneyFormatter` formats currency according to Locale.
- `GlobalExceptionHandler` maps errors to HTTP responses.
- `Clock` provides the current timestamp for consistent use in business logic and testing.

Shared components are typically wired into consumers via dependency injection or invoked through interfaces. This relationship expresses "uses-a": a Controller or Service uses a capability, rather than being a subtype of that component.

### 1.3. Quick Comparison

| Criterion | Base Class | Shared Component |
|---|---|---|
| Reuse mechanism | Inheritance | Composition, dependency injection, functions, or modules |
| Relationship | Subclass is a subtype of parent class | Component uses a capability |
| State | Can hold shared state for subclasses | Can be stateless or manage state by contract |
| Extension | Override or implement hooks | Swap dependencies, configure, or implement interfaces |
| Coupling | Tightly couples subclass structure to parent class | Often keeps dependencies behind interfaces |
| Best fit | Contracts and structures are genuinely identical | Behaviors need sharing while classes differ in nature |

Both approaches have their place. What matters is choosing based on the relationship and responsibility scope, rather than choosing solely to reduce lines of code.

## 2. Determining the Scope of Shared Code

Before creating a base class or component, identify who needs it and where the rule belongs.

### 2.1. Application-Wide Scope

Some features are used across multiple modules and do not belong to a specific business domain:

- Handling HTTP errors under a shared convention.
- Logging, correlation IDs, and tracing.
- Authenticating users and retrieving request context.
- JSON, Locale, or time configuration.
- Standardizing API error responses.

These components can live in a platform module or shared web configuration. They should provide stable contracts and avoid depending back on a specific business module.

### 2.2. Single Business Module Scope

Some rules only make sense within one area:

- Checking permission to view and update orders.
- Normalizing filters for a course list.
- Transitioning the state of a leave request.
- Calculating shipping fees for a delivery workflow.

Do not place order rules into an application-wide `BaseService` simply because a few other Services happen to have similarly named methods. If a rule only makes sense in the orders module, keep it in the orders module to preserve clear ownership.

### 2.3. Single Use Case or Single Screen Scope

Some behaviors are used in only one flow:

- Preparing data for the checkout screen.
- Mapping a search form to query criteria.
- Computing display data for a specific report.

There is no need to promote them into shared components without a second consumer or a clear design reason. A private helper method or dedicated mapper can be the clearest option.

### 2.4. Request, User, and Process Scope

Scope of use is not synonymous with object lifecycle in dependency injection.

| Data Scope | Examples | Management Considerations |
|---|---|---|
| Application-wide | Configuration, immutable formatters | Can use singleton if thread-safe |
| Module | Order access policy | Used only by components within the module |
| Request | Correlation ID, request metadata | Use request scope or pass explicitly |
| User/Session | Locale, time zone, user preferences | Read from appropriate context; do not store in mutable singletons |
| Use case | Query criteria or temporary results | Created per invocation; do not share state unintentionally |

By default, a Spring bean is usually a singleton in the `ApplicationContext`. If a singleton bean holds fields that mutate per request, one user's data can affect another user. Keep shared components stateless whenever possible; if state is needed, choose the right scope or pass data explicitly.

## 3. When Should You Create a Base Class?

A base class fits when subclasses genuinely share structure and follow the same stable contract.

### 3.1. Shared Foundational Data or Behavior

For example, many Entities need to store creation and modification timestamps. A JPA-mapped superclass can provide shared audit fields:

```java
@MappedSuperclass
@EntityListeners(AuditingEntityListener.class)
public abstract class AuditedEntity {

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }
}
```

An Entity using the base class:

```java
@Entity
public class Order extends AuditedEntity {

    @Id
    private UUID id;

    private OrderStatus status;
}
```

With `@MappedSuperclass`, the parent class's mappings are applied to child Entities; the parent class itself does not become a separate Entity table under standard JPA inheritance mapping. Auditing must be enabled and configured in the application for timestamp annotations to update.

Only include fields in a base class when they genuinely apply to every subclass. Do not add `createdBy`, `tenantId`, `deletedAt`, or other fields if some Entities do not share the same rules or lifecycle.

### 3.2. Shared Workflow with Clear Extension Steps

A base class can fit when subclasses execute the exact same workflow, differing only in well-defined steps. This is the Template Method pattern.

Conceptual example:

```java
public abstract class ImportJob {

    public final ImportResult run(InputStream input) {
        validateFile(input);
        List<Row> rows = readRows(input);
        validateRows(rows);
        return persist(rows);
    }

    protected abstract List<Row> readRows(InputStream input);

    protected abstract ImportResult persist(List<Row> rows);

    protected void validateFile(InputStream input) {
        // Common validation rules
    }

    protected void validateRows(List<Row> rows) {
        // Common checks
    }
}
```

The base class controls the order of steps; subclasses supply specialized reading and persistence logic. Only use this approach when the step sequence is a contract invariant. If workflows differ significantly, split them into collaborators rather than adding numerous hooks and control flags.

### 3.3. Subclasses Can Honor the Parent Class Contract

A parent class needs a clear contract regarding:

- Preconditions before invoking methods.
- Guaranteed results and invariants.
- Exceptions that may be thrown.
- Subclass overriding permissions.
- Object state and lifecycle.

According to the Liskov Substitution Principle, subclass instances must be usable wherever the parent class is expected without breaking anticipated behavior. If a subclass must disable most parent methods or throw errors for operations promised by the parent, the inheritance model is flawed.

## 4. When Should You Avoid Creating a Base Class?

### 4.1. Merely Matching Method Names or a Few Lines of Code

Two Controllers both having a `list` method does not mean they should inherit from the same `BaseController`. One Controller might render HTML while another returns JSON; pagination, permissions, and error rules may differ.

Look for rules that are genuinely identical. If only a small transformation is shared, an independent component may be more suitable.

### 4.2. Parent Class Holds Too Many Responsibilities

A `BaseController` containing authentication, data queries, pagination, flash messages, file uploads, exception handling, and auditing forces every child Controller to depend on many unrelated capabilities.

When a parent class becomes a collection point for everything "reusable," it often turns into a change bottleneck. Separate by responsibility and inject concrete dependencies where needed.

### 4.3. Subclasses Must Override to Disable Behavior

If a subclass must override a method just to return empty, throw `UnsupportedOperationException`, or skip a parent step, the parent class is likely imposing an unsuitable contract.

Instead of forcing every class into an inheritance hierarchy, use small interfaces or composition so each class receives only the capabilities it needs.

### 4.4. Shared Rules Vary by Module

A base class in a platform module should not contain specific rules like "shipped orders cannot be canceled" or "managers only approve records belonging to their own team." Those rules should be owned by their respective business modules.

Placing them in an application-wide parent class increases coupling and can force unrelated modules to change when order business rules change.

### 4.5. Behavior Needs Runtime Configuration or Replacement

If you need to swap how emails are sent, money is formatted, or access policies work per environment, dependencies via interfaces are usually more flexible than inheritance. Implementations can be configured or decorated without altering class hierarchies.

## 5. Prefer Composition When Sharing Behavior

Composition is how an object uses other objects to fulfill its responsibilities. It usually fits MVC well because Controllers and Services have multiple independent capabilities to coordinate.

Example:

```java
@Service
public class OrderQueryService {

    private final OrderRepository orderRepository;
    private final OrderAccessPolicy accessPolicy;
    private final OrderViewMapper viewMapper;

    public OrderQueryService(
            OrderRepository orderRepository,
            OrderAccessPolicy accessPolicy,
            OrderViewMapper viewMapper) {
        this.orderRepository = orderRepository;
        this.accessPolicy = accessPolicy;
        this.viewMapper = viewMapper;
    }

    public OrderDetailView getDetail(UUID id, UserId viewerId) {
        accessPolicy.requireCanView(viewerId, id);

        OrderProjection order = orderRepository
            .findDetail(id)
            .orElseThrow(OrderNotFoundException::new);

        return viewMapper.toDetailView(order);
    }
}
```

The Service uses three capabilities: querying, authorization checking, and data mapping. There is no need to inherit from a parent class containing all three responsibilities.

Benefits of composition:

- Injects only the dependencies genuinely needed.
- Allows swapping implementations through interfaces.
- Easy to test using fakes or mocks.
- Avoids relying on `protected` methods and parent initialization order.
- Allows reusing the same component across Controllers, Services, or background jobs if the contract fits.

Composition is not a reason to create interfaces for every class. If there is only one implementation and no need for substitution, a concrete class may suffice. Keep abstractions proportional to actual needs.

## 6. Common Shared Components in MVC Applications

### 6.1. Centralized Error Handling

Multiple Controllers may need to map exceptions to error pages or consistent response structures. In Spring MVC, `@ControllerAdvice` is an appropriate mechanism:

```java
@ControllerAdvice
public class GlobalWebExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ModelAndView handleOrderNotFound(
            OrderNotFoundException exception) {

        ModelAndView result = new ModelAndView("errors/404");
        result.setStatus(HttpStatus.NOT_FOUND);
        return result;
    }
}
```

A global handler should handle general response rules. If an error only has meaning within a specific module, a dedicated handler or mapper can be placed at module scope while ensuring clear handling precedence.

Do not let a shared error handler contain business rules for individual modules. It should translate error outcomes into responses, not re-decide business logic.

### 6.2. Authorization Checking Components

Multiple use cases may need access permission checks. Instead of duplicating queries and conditions across Controllers, a policy or authorization service can be created:

```java
@Component
public class OrderAccessPolicy {

    private final OrderRepository orderRepository;

    public OrderAccessPolicy(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    public void requireCanView(UserId userId, UUID orderId) {
        boolean allowed =
            orderRepository.existsVisibleTo(orderId, userId);

        if (!allowed) {
            throw new AccessDeniedException("Access denied");
        }
    }
}
```

This example illustrates a policy inside the orders module. It should be enforced in every use case requiring order access checks, even when requests bypass the UI. Do not rely on the View having hidden a button or link.

### 6.3. Pagination and Sorting Components

Normalizing pagination limits is behavior usable across many queries. It can be encapsulated in a factory or validator:

```java
@Component
public class PageRequestFactory {

    public Pageable create(int page, int size) {
        int safePage = Math.max(page, 0);
        int safeSize = Math.min(Math.max(size, 1), 100);

        return PageRequest.of(safePage, safeSize);
    }
}
```

If each module has different page size limits or sort fields, do not force all of them into one global policy. The shared component can provide a technical maximum bound; each module remains responsible for defining valid filters and sort fields.

### 6.4. Mappers and Formatters

Mappers convert data from Entities or projections into DTOs/ViewModels. Formatters present dates, numbers, and currency according to Locale. These two responsibilities can be shared when rules are genuinely identical.

Avoid a giant `CommonMapper` containing every mapping across all modules. Order mappers belong in the orders module; date/currency formatters can reside in shared presentation code if they have clear contracts.

### 6.5. Auditing, Logging, and Tracing

Capabilities like recording creators/updaters, correlation IDs, structured logs, and tracing cut across multiple modules. They can be provided through listeners, interceptors, filters, or platform libraries.

Do not force individual Controllers to log the same structure manually or generate correlation IDs themselves. At the same time, do not log sensitive data like passwords, tokens, or entire request bodies simply because a logging component is shared.

### 6.6. User Context Providers

A component can provide the current User ID, Locale, or tenant from the authenticated context. Its contract must distinguish server-verified data from client-submitted data.

If the component depends on a request context, define clearly how it behaves in background tasks without an HTTP request. Do not assume every Service always executes inside a web request.

## 7. Organizing Shared Components Along Module Boundaries

A package structure can be divided into business modules and shared infrastructure:

```text
com.example.app
├── shared
│   ├── web
│   │   ├── GlobalWebExceptionHandler.java
│   │   └── PageRequestFactory.java
│   ├── security
│   │   └── CurrentUserProvider.java
│   └── audit
│       └── AuditedEntity.java
├── orders
│   ├── web
│   │   └── OrderController.java
│   ├── application
│   │   └── OrderQueryService.java
│   ├── domain
│   │   ├── Order.java
│   │   └── OrderAccessPolicy.java
│   ├── infrastructure
│   │   └── JpaOrderRepository.java
│   └── view
│       └── OrderViewMapper.java
└── leave
    ├── web
    ├── application
    ├── domain
    └── infrastructure
```

This is just one illustrative structure. Projects can use layer-based or feature-based packages. What matters is dependency direction:

- Business modules can use stable foundational contracts.
- Shared components should not depend on specific Controllers or Entities of business modules.
- Whichever module a business rule belongs to owns that rule.
- Do not let the orders module directly call internal classes of the leave module merely because a class has a convenient method.

### 7.1. Distinguishing Shared Kernel from Technical Utilities

Some domain concepts can be shared across modules, such as `Money`, `UserId`, or `TenantId`. This is a shared model whose semantics must be agreed upon, not merely a utility library.

Conversely, string manipulation functions, UUID generation, or time formatting are technical utilities. Do not mix these two groups into an unbordered `common` package.

If a shared kernel changes, multiple modules may have to change with it. Therefore, share domain models only when all parties genuinely agree on the same concept and rules.

## 8. Designing Interfaces and Contracts for Shared Components

A shared component should have a small contract expressing precisely the capability callers need.

Example:

```java
public interface CurrentUserProvider {
    UserId requireUserId();
    Locale currentLocale();
}
```

Classes needing identity or Locale can depend on this interface. In tests, a fake implementation can be supplied:

```java
public class FixedCurrentUserProvider
        implements CurrentUserProvider {

    private final UserId userId;
    private final Locale locale;

    public FixedCurrentUserProvider(UserId userId, Locale locale) {
        this.userId = userId;
        this.locale = locale;
    }

    @Override
    public UserId requireUserId() {
        return userId;
    }

    @Override
    public Locale currentLocale() {
        return locale;
    }
}
```

Interfaces should describe the consumer's needs. Do not cram dozens of methods into one interface merely because implementations live together in `shared`. Interfaces can be segregated by role so each module depends only on the part it needs.

Not every component requires an interface. If a small, pure, stable helper has only one implementation, a concrete class is usually simpler. Interfaces are valuable when separating contract from implementation, supporting multiple implementations, or providing a meaningful substitution point.

## 9. Avoiding Unsafe Shared State

A singleton component may be accessed concurrently by multiple requests. If it holds data that varies per user, there is a risk of state leakage across requests.

Unsafe example:

```java
@Component
public class CurrentUserContext {

    private UserId currentUser;

    public void setCurrentUser(UserId userId) {
        this.currentUser = userId;
    }

    public UserId getCurrentUser() {
        return currentUser;
    }
}
```

If this bean is a singleton, user A's request can overwrite `currentUser` while request B is using it. Do not store request identity in mutable fields of a singleton.

Safer approaches:

- Pass `UserId` explicitly through use case parameters.
- Use the framework's `SecurityContext` within appropriate boundaries.
- Use a request-scoped bean when per-request state is genuinely required.
- Use a stateless component that reads the current context via framework-supported APIs.

For asynchronous tasks, `SecurityContext` or request contexts may not automatically propagate to other threads. Pass required information explicitly and pass only verified data.

## 10. Testing Base Classes and Shared Components

Components used in many places have a wide blast radius. Testing should verify both their contracts and how modules integrate with them.

| Test Type | Goal | Example |
|---|---|---|
| Base class unit test | Verify shared behavior and hooks | Import workflow always validates file before persisting |
| Component unit test | Verify inputs/outputs and edge cases | `PageRequestFactory` clamps size between 1 and 100 |
| Contract test | Verify implementations comply with interface | `CurrentUserProvider` returns the right User ID and Locale |
| Integration test | Verify framework configuration | `ControllerAdvice` maps exceptions to 404 |
| Module test | Verify modules use components properly | Order service rejects unauthorized users |
| Concurrency test | Verify no state leaks across requests | Two requests with different User IDs do not read the wrong context |

When modifying a shared component, check affected callers and run relevant tests. There is no need to write tests for every trivial wrapper or getter; focus on contracts, boundary rules, and propagation risks.

## 11. Signs of Over-Sharing in Design

You may be abstracting prematurely or misplacing scope when noticing these signs:

- `BaseController` has many dependencies that most subclasses do not use.
- Subclasses must override multiple methods to disable parent behavior.
- A small change in the `shared` package forces multiple unrelated modules to change.
- A shared component takes multiple boolean parameters to branch across different behaviors.
- The `common` package contains business rules, data access, UI code, and utilities mixed together.
- Modules duplicate near-identical logic that actually carries different business rules.
- Singleton components hold user or request data in mutable fields.
- It is unclear who owns a rule or who has authority to change a contract.

When encountering these signs, revisit the questions: which rule does this component protect, who actually uses it, and what needs to change together? You can split the component, narrow the interface, move rules back to their owning module, or remove unnecessary abstractions.

## 12. Decision Process for Whether to Share

Before creating a base class or shared component, walk through these steps:

1. Identify the behavior or data that is repeating.
2. Compare semantics, conditions, and reasons for change across usage sites.
3. Determine ownership scope: application-wide, module, or single use case.
4. If there is a stable "is-a" relationship and shared contract, consider a base class or interface.
5. If only a capability is needed, prefer components and composition.
6. Determine lifecycle and state: stateless, singleton, request-scoped, or per use case.
7. Keep contracts small and expose only necessary methods.
8. Write tests for shared rules and representative integrations.
9. Monitor caller coupling after adoption; if changes spread widely, revisit boundaries.

Do not create abstractions solely on the assumption that another implementation might exist in the future. You can start with clear local code and extract when genuine sharing needs emerge.

## Conclusion

Base classes fit when multiple classes truly share structure and a stable behavioral contract. Shared components fit when multiple places need the same capability without a natural inheritance relationship. In MVC, keep business rules inside their owning modules, place cross-cutting concerns in the appropriate platform layer, keep shared components safe across concurrent requests, and prefer composition when combining independent capabilities. Well-defined scope enables code reuse while preserving boundaries and the modifiability of each component.
