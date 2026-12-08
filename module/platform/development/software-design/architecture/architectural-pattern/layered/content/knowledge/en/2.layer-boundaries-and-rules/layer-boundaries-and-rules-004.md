# Open Layering: Intentionally Bypassing Layers Without Breaking Boundaries

In a layered architecture, a request normally passes through layers in a defined order. However, not every request needs every layer to participate. A simple read operation might not need to go through the business layer; a component in an upper layer can sometimes call a service in a lower layer while bypassing an intermediate layer. An organization that allows skipping certain layers according to published rules is called **open layering**.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module—learning to organize software with layered architecture—this topic helps determine when a shorter path makes sense while preserving the responsibilities and boundaries of each layer. Open layering is a design choice with trade-offs; it is not a license for every component to arbitrarily call every other component.

## 1. Where Do Closed and Open Layers Differ?

A **closed** layer requires calls from an upper layer to pass through it before reaching a lower layer. An **open** layer allows an upper layer to bypass it to call a lower layer, provided architectural rules permit it.

For example, consider a common split into presentation, business/application, and data access layers:

```mermaid
flowchart TD
    P[Presentation] --> A[Business / Application]
    A --> D[Data Access]
    D --> DB[(Database)]
    P -. "permitted read path" .-> D
```

In a closed model, presentation calls business; business calls data access. Presentation does not call data access directly. In an open model, the architecture may allow an additional direct call path from presentation to a public read API in the data layer. The business layer still exists and remains responsible for cases requiring business rules.

The core idea is that **permission to skip a layer is governed by rules**, not decided ad hoc by each developer inside individual classes. An architecture can also be closed at some boundaries and open at others. There is no requirement for the entire system to follow a single style.

## 2. Skipping a Layer Does Not Mean Skipping Responsibility

Each layer is created to own a set of responsibilities. A call path may become shorter, yet every responsibility must still have a clear place where it is fulfilled.

| Responsibility | Typical Owner of the Responsibility |
|---|---|
| Receiving HTTP, validating input format, converting results to responses | Presentation / Interface layer |
| Orchestrating a use case, defining transaction boundaries | Application layer |
| Protecting invariants and core business rules | Domain layer or corresponding business component |
| Querying, persisting, mapping data, and interacting with the DBMS | Data access / Infrastructure layer |

If a request only reads a simple display label with no business rules to apply, bypassing the business layer can be reasonable. However, if the operation places an order, calculates pricing, records payment, or performs a conditional state transition, bypassing the place that enforces rules compromises the system's ability to guarantee correctness.

Therefore, before opening a call path, answer this question: **what work is the bypassed layer doing on this path?** If the answer is "no necessary work," skipping it can reduce redundant orchestration. If the answer includes authorization checks, applying policies, checking invariants, audit logging, transaction management, or publishing events, you must pinpoint exactly which component will continue to uphold those responsibilities.

## 3. Example: Allowing a Read Path Directly to a Data API

Suppose a Spring Boot application has a feature to display a customer's ID and name in an internal lookup list. The request only fetches two fields already permitted for display; it performs no price calculations, state changes, or business rules. The development team may establish a rule that lookup screens are allowed to call a public read contract in the data layer, bypassing the general business service.

```java
// Public read contract of the data access layer.
public interface CustomerLabelReader {
    Optional<CustomerLabelView> findLabelById(UUID customerId);
}

// Projection containing only the data this screen needs.
public record CustomerLabelView(UUID id, String displayName) {}
```

The controller uses that contract:

```java
@RestController
@RequestMapping("/customers")
@RequiredArgsConstructor
class CustomerLookupController {
    private final CustomerLabelReader customerLabelReader;

    @GetMapping("/{id}/label")
    CustomerLabelResponse getLabel(@PathVariable UUID id) {
        CustomerLabelView label = customerLabelReader.findLabelById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return new CustomerLabelResponse(label.id(), label.displayName());
    }
}

record CustomerLabelResponse(UUID id, String displayName) {}
```

Here, the controller calls `CustomerLabelReader` directly, so the path skips the general business service. For this call path to maintain clear boundaries:

- `CustomerLabelReader` is a public contract with a narrow name and purpose. The controller knows nothing about SQL queries, indexing strategies, or which database is used.
- The result is a read-only projection, not a JPA entity that could be accidentally modified and persisted.
- Query implementation lives inside the data layer. JDBC can be swapped for Spring Data JPA or another data source without forcing the controller to know those details.
- The controller only translates the result into an HTTP response. The query must still apply required data scoping conditions, such as the tenant or organizational unit the user is permitted to view. Access control must still be enforced in the security layer or the responsible component.

This illustrates a concrete open rule: **simple read paths are permitted to call a public read API; write paths and operations with business rules still go through use cases**. If the system uses dependency inversion, the `CustomerLabelReader` contract can live in an inner layer while the infrastructure layer provides the implementation. Where the interface sits depends on the project's chosen dependency model; what must be preserved is a stable contract without leaking storage details upward to the caller.

Do not overgeneralize this example into a rule that "controllers can call any repository at will." If every controller builds queries, filters permissions, joins data, and interprets rules on its own, presentation will gradually take over other layers' responsibilities. At that point, boundaries are broken even if the code remains split across many packages.

## 4. When Should You Not Skip a Layer?

Consider a request to place an order. Creating an order may require checking the customer, verifying each item is still available for sale, calculating prices per policy, reserving inventory, generating an order number, and publishing an event after the transaction succeeds. This is a use case involving orchestration and business rules.

```mermaid
flowchart TD
    C[OrderController] --> S[OrderApplicationService]
    S --> O[Order / Domain rules]
    S --> R[OrderRepository]
    R --> I[Data access implementation]
    I --> DB[(Database)]
```

On this path, the controller should not call the repository directly to create the order. Doing so could skip invariant checks, transaction boundaries, or required coordination steps. Another endpoint or a background job might create orders differently, causing the same rules to be enforced inconsistently.

Signs that an intermediate layer needs to remain in the path include:

- The operation modifies state in a business-meaningful way.
- Multiple steps must be coordinated or succeed/fail together within a single transaction.
- Policies, invariants, or use-case-level authorization must be enforced.
- Audit logs, events, cache updates, or external system calls must occur in a deterministic order.
- Multiple interface types execute the same action—such as an HTTP API, scheduled job, and queue consumer. They need a shared orchestration point so rules are not duplicated.

In these cases, the application or domain layer provides real value. Skipping it just to eliminate one method call typically increases maintenance costs and data inconsistency risks.

## 5. Rules to Keep Open Call Paths Bounded

An open layering policy should be written as explainable, verifiable rules. You can start with the following principles:

1. **Follow only architecturally permitted dependency directions.** An upper layer may call an API of a lower layer if policy allows it. Lower layers must not call back up to controllers or depend on upper presentation details.
2. **Expose only public, narrowly scoped APIs.** Prefer a focused read contract like `CustomerLabelReader` instead of letting upper layers access arbitrary repositories, entities, or internal classes.
3. **Do not shift business responsibilities onto the caller.** A bypassed layer does not participate in a specific request, yet business rules must still be enforced where they are owned.
4. **Do not expose implementation details.** Avoid returning ORM entities, connection objects, queries, or vendor-specific types across boundaries. Use DTOs, projections, or contracts suited to the intended purpose.
5. **Keep transactions and access control explicit.** Direct paths must still maintain authorization policies, user-scoped data filtering, and consistent transactional behavior. Never assume an intermediate service is the only place enforcing those controls.
6. **Limit exceptions.** Specify which layer may call which layer, through which API, and why. If every call path becomes an exception, the model loses predictability.
7. **Preserve substitutability and testability.** You should be able to swap the data implementation or test the caller with a fake implementation without standing up the entire system.

A sample rule table for a traditional layered architecture might look like this:

| Calling Layer | Target Layer | Sample Policy |
|---|---|---|
| Presentation | Application | Allowed |
| Presentation | Domain | Direct calls not allowed |
| Presentation | Data | Only explicitly listed read contracts allowed |
| Application | Domain | Allowed |
| Application | Data | Allowed through appropriate data access contracts |
| Domain | Presentation | Not allowed |
| Data | Presentation | Not allowed |

This table is only an example, not a universal standard for every project. In architectures using dependency inversion, source-code dependency directions between application, domain, and data adapters may differ. In those cases, document **runtime call direction** and **compile-time dependency direction** separately to avoid the misconception that both directions are always identical.

## 6. Open Layering Is Not System Distribution

Layers are a way to divide logical responsibilities. Layers can live inside the same Spring Boot application, the same process, and the same deployment unit. Allowing a controller to call a read API in the data layer does not mean the data layer must be split into a separate network service.

Conversely, a system with multiple independently deployed services can still organize each service using layered architecture. Therefore, when discussing open layering, focus on dependency rights and call paths among responsibilities in source code. Deciding to split into separate processes or services is a separate deployment decision carrying network, operational, and data consistency overhead.

## 7. Testing and Enforcing Open Rules

An intentionally opened call path needs to be tested for both behavior and structure:

- **Controller tests:** replace `CustomerLabelReader` with a fake or mock to verify success responses, not-found cases, and error handling. This test does not need to start a database.
- **Data-layer integration tests:** verify the query returns the right projection, handles missing records, and always applies data partitioning or tenant filters if required by the system.
- **Use case tests:** for write operations like creating orders, verify that business rules, transactions, and coordination steps still run through the application service.
- **Architecture tests:** use ArchUnit or a similar tool to check which packages may depend on which packages. You can place allowed APIs in a public package, keep implementations in an internal package, and forbid presentation from depending on internal packages. Exceptions should be expressed in check rules rather than only written in documentation.

Example of an ArchUnit rule preventing presentation from depending on data-layer internals:

```java
@ArchTest
static final ArchRule presentation_must_not_use_persistence_internals =
    noClasses()
        .that().resideInAPackage("..presentation..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..persistence.internal..");
```

This rule illustrates only part of the policy: it blocks dependencies on internal packages. A project still needs other rules to govern reverse dependencies, domain access rights, and the list of permitted read APIs. Good architecture tests make exceptions visible in code review and fail the build when a change accidentally widens dependency scope.

## 8. Trade-Offs of Choosing Open Layering

Open layering can eliminate unnecessary orchestration wrappers, shorten read paths, and make simple queries easier to optimize. It also lets an architecture reflect the difference between read and write paths: reads can use projections directly, while writes still travel through use cases to protect rules.

On the other hand, upper layers learn more about lower-layer APIs. If too many exceptions accumulate, data-layer changes can affect many controllers; authorization checks or data conversions can become duplicated; and newcomers struggle to predict the standard path of a request. These problems often emerge gradually when an initially reasonable exception gets copied into cases with more complex business logic.

Therefore, weigh the benefit of skipping a layer against the cost of increased coupling. If an intermediate layer merely forwards calls without adding policy or orchestration, consider opening the path or simplifying the design. If that layer owns important rules, keep it in the path. You do not need to force every project to use the same number of layers or apply DDD to every application; what is essential is that responsibilities and dependency rules are clear for the scale of the problem.

## 9. Self-Check Before Opening a Call Path

Before allowing one layer to skip another, ask yourself:

1. Does this specific request genuinely not need the bypassed layer?
2. Which rules, transactions, authorizations, or orchestrations does that layer own that might be relevant?
3. Which public contract will the calling layer depend on, and does that contract avoid leaking implementation details?
4. Is the exception scoped to a clear category of operations, such as read-only queries, or is it turning into general access?
5. Are there behavioral tests and architecture tests protecting this rule?

If you can answer these questions clearly, the team has a solid basis for deciding to open a layer and explaining that decision in code review. If it is not yet clear who remains responsible for a rule after bypassing a layer, keep the path going through that layer until the design is clarified.

Open layering is useful when it removes an unnecessary step while preserving responsibility ownership, public contracts, and agreed dependency directions. Architectural quality lies in rules that can be understood and verified, not in forcing every request through the exact same number of layers.
