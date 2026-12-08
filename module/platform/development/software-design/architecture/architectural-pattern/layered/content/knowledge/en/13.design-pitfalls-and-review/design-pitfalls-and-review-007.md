# Identifying Small Changes That Ripple Across Too Many Layers

A common symptom of a hard-to-maintain design is when a small requirement forces developers to modify many components across different layers. For instance, changing a payment provider forces controllers, services, entities, repositories, and multiple screens to know the provider's custom status codes. Or adding a simple display field forces editing a swath of classes because the exact same data structure is reused across the entire application.

This phenomenon is often called **change amplification**: the scope of modification is significantly larger than the meaning of the change. In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software using a layered architecture — this lesson helps identify when change propagation signals overly tight coupling, how to trace the root cause, and how to improve boundaries between layers.

Not every change touching multiple layers indicates a bad design. Changing an API contract or a business rule may require updating controllers, application services, domain, persistence, and tests. What needs evaluation is whether the modified components truly own part of the changing responsibility or are merely pulled in because they depend on each other's details.

## 1. What Is Change Propagation?

In a layered architecture, each layer has its own responsibility. A typical request may travel from the presentation layer through the application layer, business layer, and data access layer. When changing a rule or detail, several layers may need to coordinate. That is normal if each layer updates the part of the contract it owns.

Change amplification appears when a local change triggers many unnecessary edits, for example:

- Swapping a storage library forces editing many services because they directly use that library's API.
- Adding an attribute to an external response forces the domain entity to change even though the attribute only serves the UI.
- Changing status codes from a payment provider forces controllers and multiple business rules to change because they compare the provider's strings.
- Changing how shipping fees are calculated forces editing multiple modules because the same formula was duplicated.
- Renaming a column in a database table breaks multiple layers because column names or JPA entities leak all the way to the controller.

Distinguish between two phenomena:

| Phenomenon | Characteristics | How to Evaluate |
|---|---|---|
| Intentional propagation | Affected layers genuinely have a changing contract or responsibility | Acceptable if changes are clear and controlled |
| Change amplification | Multiple components are edited solely because they depend on details outside their responsibility | Signal to re-examine coupling, cohesion, and boundaries |

For example, adding a required field to a public request may require updating OpenAPI, DTOs, validation, commands, and business rules. This can be a reasonable change because the input contract and policy genuinely changed. However, if adding a field just to display a provider name forces domain entities, repositories, and other services to change, the design may be sharing one data model for multiple unrelated purposes.

## 2. Symptoms to Spot in a Small Change

When reviewing a pull request or planning a bug fix, observe the scope of change and why each component is affected.

### Multiple Layers Must Know the Same Detail

If controllers, application services, entities, and repositories all contain library names, vendor names, or external status codes, a change in that detail can ripple widely. For example, the string `"PAYMENT_ACCEPTED"` appearing in multiple layers shows that the provider's contract is leaking inward.

### The Same Rule Is Implemented in Multiple Places

If fee calculation, permission checks, address normalization, or status determination logic is duplicated across services, changing the rule requires finding and updating every copy. A missed copy can produce inconsistent behavior.

### Changing One Data Structure Breaks Many Consumers

A `Customer` class that acts simultaneously as a JPA entity, JSON response, use case object, and business model typically has too many reasons to change. Renaming a column or adding ORM annotations can affect serialization; changing an API response can affect internal logic.

### Editing One Module Forces Editing an Unrelated Module

If changing how emails are sent requires editing the orders, reporting, and admin modules just because they all call a utility class with an overly specific API, module boundaries may be wrong.

### Tests Fail in Many Places Even Though Behavior Did Not Change

A minor internal change breaking a slew of mock-interaction tests may indicate that tests depend on implementation structure. However, tests failing across multiple layers can also catch a genuine contract change. Read the assertions and test goals rather than merely counting red tests.

## 3. Example: Payment Provider Details Leaking Across Layers

Suppose a Spring Boot application uses a payment gateway. The provider returns JSON with statuses `APPROVED`, `DECLINED`, and `PENDING`. A poorly isolated design might let these values pass through multiple layers.

```mermaid
flowchart TD
    C[PaymentController] --> S[OrderService]
    S --> E[Order Entity]
    S --> R[OrderRepository]
    R --> DB[(Database)]
    C -. "compares APPROVED / DECLINED" .-> S
    S -. "saves providerStatus" .-> E
    E -. "returns provider status" .-> C
```

Example code:

```java
@Service
class OrderService {
    private final ProviderSdk provider;
    private final OrderRepository repository;

    public void pay(UUID orderId) {
        OrderEntity order = repository.findById(orderId).orElseThrow();
        ProviderResponse response = provider.charge(order.getTotal());

        order.setProviderStatus(response.status());
        if ("APPROVED".equals(response.status())) {
            order.setStatus("PAID");
        } else if ("DECLINED".equals(response.status())) {
            order.setStatus("PAYMENT_FAILED");
        }
        repository.save(order);
    }
}
```

This snippet mixes multiple responsibilities: calling the SDK, interpreting provider-specific statuses, deciding order status, manipulating the persistence entity, and orchestrating the use case. When swapping SDKs or providers, `OrderService` must change. If `ProviderResponse` or `providerStatus` is also used in controllers and reports, the change spreads further.

### Establishing a Stable Internal Contract

Payment communication can be separated behind a port owned by the application layer:

```java
public interface PaymentGateway {
    PaymentResult authorize(PaymentRequest request);
}

public sealed interface PaymentResult {
    record Approved(String reference) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
    record Pending(String reference) implements PaymentResult {}
}
```

The infrastructure adapter converts the provider's response into internal types:

```java
@Component
@RequiredArgsConstructor
class ProviderPaymentAdapter implements PaymentGateway {
    private final ProviderSdk providerSdk;

    @Override
    public PaymentResult authorize(PaymentRequest request) {
        ProviderResponse response = providerSdk.charge(
            request.amount(), request.currency(), request.idempotencyKey()
        );

        return switch (response.status()) {
            case "APPROVED" -> new PaymentResult.Approved(response.reference());
            case "DECLINED" -> new PaymentResult.Declined(response.reasonCode());
            default -> new PaymentResult.Pending(response.reference());
        };
    }
}
```

The application layer works with internal results:

```java
@Service
@RequiredArgsConstructor
class PayOrderService {
    private final PaymentGateway paymentGateway;
    private final OrderRepository orderRepository;

    public void pay(OrderId orderId) {
        Order order = orderRepository.findById(orderId).orElseThrow();
        PaymentResult result = paymentGateway.authorize(
            PaymentRequest.forOrder(order)
        );

        switch (result) {
            case PaymentResult.Approved approved -> order.markPaid(approved.reference());
            case PaymentResult.Declined declined -> order.markPaymentDeclined(declined.reasonCode());
            case PaymentResult.Pending pending -> order.markPaymentPending(pending.reference());
        }
        orderRepository.save(order);
    }
}
```

This is a Java 21 sketch using sealed interfaces and pattern matching for `switch`. Projects on older Java versions can substitute `instanceof` or appropriate enum/result classes. The example also assumes the use case and repository handle transactions as required.

When switching providers, the adapter is usually the primary place that changes. The application service only needs to change if the business meaning or the `PaymentGateway` contract genuinely changes. Controllers and entities do not need to know SDK status names. This boundary limits the blast radius caused by provider details.

## 4. Separating Models by Purpose to Prevent One Change from Pulling Everything Along

A common cause of change amplification is using a single class for multiple roles:

- Persistence entity with ORM annotations and database relationships.
- Domain object expressing identity, behavior, and business invariants.
- Request DTO describing data clients are allowed to send.
- Response DTO describing data returned by the public API.
- Query projection serving a specific screen or report.

These models may look similar in a small application, yet they do not share the same reasons to change. Do not split classes mechanically; split them when lifecycles and contracts diverge.

For example, adding `avatarUrl` to a customer response solely for UI display. If the API uses the JPA entity directly, the change may force the entity and database mapping to change. With a dedicated response DTO, the presentation contract can be extended without altering the domain model or schema if the data already comes from another source.

```java
// Persistence model
@Entity
class CustomerJpaEntity {
    @Id
    private UUID id;
    private String displayName;
    private String email;
}

// HTTP contract
public record CustomerResponse(
    UUID id,
    String displayName,
    String email,
    URI avatarUrl
) {}
```

The controller or mapper converts data into the response. If `avatarUrl` is derived from an external profile service, fetching that data belongs to an appropriate adapter or query service; there is no need to add a column to the entity just because the response added a field.

Similarly, do not turn every class into separate DTOs if they share the same meaning, lifecycle, and change together. The goal is separating contracts that have different reasons to change, not increasing class count.

## 5. Finding Root Causes by Tracing Dependency Paths

When a change ripples widely, reconstruct the path from where the requirement originated to the affected components. A simple table can help:

| Modified Component | Why Did It Have to Change? | Does It Own the Changing Responsibility? | Direction to Handle |
|---|---|---|---|
| Payment adapter | Switching to new provider API | Yes | Keep change in adapter if internal contract stays unchanged |
| Application service | Handling new business outcome | Yes if policy changed | Keep orchestration logic here |
| Order entity | Protecting new payment state | Yes if domain state changed | Update domain behavior and invariants |
| Controller | Translating SDK code into HTTP response | No if only SDK changed | Remove SDK dependency from controller |
| Reports | Displaying provider-specific status string | Usually no | Use internal status or an appropriate projection |

A few questions help find the root cause:

1. Which component decides the meaning of the data or behavior that is changing?
2. Are other layers depending on a stable contract or on implementation details?
3. Is a data type shared merely for convenience, even though each side uses different parts of it?
4. Is a rule duplicated across multiple places?
5. Does the change ripple through unrelated packages/modules due to an overly broad shared dependency?
6. Can the implementation be swapped for another adapter without changing consumers?

Do not judge solely by the number of changed files. A database migration along with updated mappings, repositories, and integration tests can be a reasonable change. Look at causality: did each file change because its own contract or responsibility genuinely changed?

## 6. Forms of Coupling That Amplify Changes

### Implementation-Detail Coupling

Consumers know concrete classes, libraries, response schemas, or ORM types of the provider. Changing the provider forces consumers to change. This can be reduced via stable interfaces/contracts, adapters, and proper dependency direction.

### Shared-Data Coupling

Multiple layers share one entity or mutable object. Renaming a field or changing its data type or meaning impacts multiple parties. Request/response models, commands, domain models, and persistence models can be separated at meaningful boundaries.

### Control Coupling

One module must know another module's internal state or method-call order to operate properly. Changing sequence or state can break consumers. Clarify the contract, move orchestration to the use-case owner, or expose higher-level operations.

### Scattered-Rule Coupling

A policy such as fee calculation or authorization appears in controllers, services, and repositories. When the policy changes, every copy must be updated. Designate a single owner for the rule, while placing complementary checks at appropriate boundaries if data protection is needed.

### Overly Broad Contract Coupling

A shared interface or module serves many consumers with differing needs. Changing one operation forces all consumers to recompile or retest. Consider splitting interfaces by consumer need or dividing public APIs by capability.

Not all coupling is bad. Components must collaborate to complete a use case. The goal is making dependencies reflect meaningful business relationships, reducing reliance on volatile details, and keeping changes within a reasonable scope.

## 7. Reducing Change Amplification with Responsible Boundaries

### Place Contracts Close to the Need Owner

When an application service needs a capability from infrastructure, it can define ports such as `PaymentGateway`, `CustomerLookup`, or `NotificationSender`. Adapters implement the port and translate technical details. Contracts should express the consumer's needs, not mirror the provider's API.

### Keep Dependency Direction Intentional

The presentation layer may depend on application contracts; the application layer may depend on the domain and the ports it needs. Infrastructure provides implementations of those ports. Avoid letting the domain or application services import controllers, HTTP requests, `EntityManager`, `ResultSet`, or provider-specific DTOs.

### Place Rules Where Ownership Is Sufficient

Order state rules should be protected by the appropriate entity or domain policy. Application services coordinate loading data, invoking behavior, and saving changes. Controllers validate syntax and translate protocols. Repositories handle retrieval and storage. When a rule has one clear owner, policy changes tend to stay localized.

### Use Adapters and Mappers at Boundaries

Adapters translate external protocols into internal contracts; mappers translate between persistence models and application/domain models when the two models have distinct reasons to exist. Avoid letting lower or higher layers perform ad-hoc conversions in their own ways.

### Keep Interfaces Small and Need-Driven

An interface should not lump together every imaginable operation. If a consumer only needs to read profiles, a `CustomerProfileReader` port may fit better than a generic CRUD repository. However, do not create an interface for every class just to mock it; abstractions should represent a meaningful boundary or point of variation.

## 8. Do Not Treat Every Multi-Layer Change as an Architectural Flaw

Some changes inherently span multiple layers:

- Adding a new business rule may require updating the domain model, application use case, persistence, and API.
- Changing a public contract requires updating requests/responses, API documentation, clients, and contract tests.
- Adding a required attribute requires changing schemas, migrations, mappings, validation, and existing data.
- Changing the security model may affect controllers, application services, policies, and infrastructure configuration.

In these cases, multiple layers changing together can be the sign of a genuine cross-cutting requirement. Evaluate whether each modification directly serves the requirement or is merely dragged along by leaked details.

For example, adding a `deliveryInstructions` field to an order may require:

1. Updating the request contract if clients are allowed to submit instructions.
2. Checking length and normalizing input at the intake boundary.
3. Updating the command and use case.
4. Protecting domain rules if there are limits or state conditions.
5. Persisting the new field via migration and mapping.
6. Updating the response if clients need to read that field back.

This is intentional coordination because both data and behavior genuinely changed. However, if the same change forces every screen, report, and integration to know the database column name or JPA entity type, the persistence model may be leaking too broadly.

## 9. Reviewing a Pull Request Showing Signs of Propagation

When a small PR touches many layers, do not judge from file count alone. Ask for a clear description of the change and inspect each group of modifications:

- **Input/output contracts:** Did the API or message contract genuinely change? Which clients need to coordinate?
- **Business policies:** Is there a new rule or state? Was the rule's owner updated?
- **Infrastructure details:** Did a library, schema, endpoint, or provider change? Were those details kept inside adapters?
- **Data models:** Are entities, DTOs, and projections being shared beyond their intended purpose?
- **Testing:** Which tests prove business behavior, and which prove integration? Did any tests break solely because they depended on implementation details?
- **Compatibility:** Does the change affect legacy data, older consumers, published APIs, or messages sitting in queues?

A good review does not try to force every PR into touching only one layer. It checks why each layer participates and whether boundaries remain respected after the change.

## 10. Testing to Catch Unwanted Dependencies

Behavioral tests verify that changes do not break rules; architecture tests can catch misdirected dependencies before they become major issues.

For example, using ArchUnit to prevent the application layer from depending on controller packages or persistence details:

```java
@AnalyzeClasses(packages = "com.example")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule application_must_not_depend_on_web =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..presentation..", "..web..");

    @ArchTest
    static final ArchRule domain_must_not_depend_on_infrastructure =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..infrastructure..", "..persistence..");
}
```

Package names in the example must be adjusted to match the project's actual structure. Architecture rules do not prove overall design quality, but they can prevent certain unwanted dependencies from creeping in silently.

When a port has multiple implementations, contract tests can verify that all adapters conform to the same contract. For instance, both `JpaOrderRepositoryAdapter` and `InMemoryOrderRepository` must satisfy the same order lookup rules. These tests allow swapping implementations while keeping consumer behavior intact.

## 11. Measuring Change Scope and Deciding to Refactor

There is no fixed count of files or layers that defines change amplification. You can watch several signals over time:

- A local change request repeatedly forces edits across unrelated packages.
- Multiple PRs must update the same snippet of rules or the same mapping.
- Swapping an adapter forces edits in multiple consumers even though the contract did not change.
- One module has many consumers directly depending on its internal structure.
- Tests repeatedly need edits solely due to class reorganization, not behavioral changes.

When noticing a recurring pattern, consider a scoped refactor:

1. Pick one type of change that occurs frequently, such as switching payment providers.
2. Identify the classes that currently know provider details.
3. Define or narrow an internal contract reflecting actual needs.
4. Move data and protocol translation into the adapter.
5. Update consumers to depend only on the contract.
6. Add behavioral and architecture tests to preserve the boundary.
7. Observe the next similar change: has the scope of edits shrunk and become more predictable?

There is no need to refactor the entire system just because one example was found. Prioritize areas that change often, cause bugs, or impede development. A new abstraction carries a cost: it must be understood, tested, and maintained. Introduce it only when the benefits of isolation and stability outweigh that cost.

## 12. Design Self-Evaluation Questions

Before finalizing a change, ask yourself:

1. What is the requirement genuinely changing: contract, business policy, data, or implementation detail?
2. Does every modified layer own a part of the change?
3. Is any layer changing only because it depends on data types or libraries that do not belong to it?
4. Is a rule being duplicated in multiple places?
5. Can the implementation be swapped while keeping consumer contracts unchanged?
6. Are request, response, domain, and persistence models being over-shared?
7. Do tests prove the required behavior, or do they merely lock down internal structure?
8. Can the change be split into compatible steps to reduce deployment risk?

If a small change frequently ripples across multiple layers because volatile details are shared widely, that is a signal to revisit contract ownership, dependency direction, and data models. If layers change together because a rule or contract genuinely changed, keep that coordination explicit and tested. A good design does not mean never editing multiple layers; it means being able to predict why each layer must change and containing the impact in the rightful owners.
