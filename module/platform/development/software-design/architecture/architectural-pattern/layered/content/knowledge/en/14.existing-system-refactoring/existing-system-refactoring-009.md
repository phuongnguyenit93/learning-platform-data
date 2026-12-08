# Evaluating Results by Cost of Change, Cohesion, and Testability

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module (Learning Software Organization with Layered Architecture), improving an existing system does not end once source code is split into smaller packages or services. You must evaluate whether the new structure helps the team change software safely and with less effort. This lesson focuses on three lenses: cost of change, cohesion, and testability.

Consider an order management system as an example. Originally, a single `OrderService` handled HTTP requests, calculated prices, checked inventory, updated statuses, persisted JPA entities, and sent emails. After a round of refactoring, responsibilities were split into controllers, application use cases, domain models, and adapters. Having more classes does not automatically prove a better architecture. Results must be evaluated by the actual changes the team has to make, how far changes propagate, and how reliably defects are caught.

## 1. Evaluating refactoring by observable outcomes

Refactoring modifies internal structure to improve design while preserving externally observable behavior. Therefore, evaluation must answer two questions:

1. Was existing behavior preserved within the refactoring scope?
2. Does the new structure make future changes more predictable, lower risk, and easier to verify?

A refactoring can increase class count while lowering the cost of change. Conversely, it can also introduce many interfaces, mappers, and pass-through services without making responsibilities any clearer.

| Lens | What to evaluate | Signs of improvement |
|---|---|---|
| Cost of change | How many parts must be edited and how much effort does a new requirement take? | Changes are localized, fewer cross-cutting edits, easier reviews and deployments |
| Cohesion | Do components inside a module serve a single clear purpose? | Related logic sits together, fewer unrelated reasons to change |
| Testability | Can rules and use cases be tested with appropriate isolation? | Tests are fast, clear, stable, and catch meaningful bugs |
| Safety of change | Are regressions caught and is blast radius contained? | Clear contracts, tests at the right layers, fewer bugs spilling into other features |

No single metric captures architectural quality completely. Combine metrics, real change examples, developer feedback, and test evidence.

## 2. Measuring cost of change through real tasks

Cost of change is the effort and risk required to adapt software when requirements change. Do not merely count lines of code or edited files. A change touching multiple files can still be reasonable if each file owns a necessary responsibility; a change editing only one file can be very risky if that file bundles multiple unrelated policies.

Several signals can be tracked:

- **Time from starting to completing a change:** includes understanding, coding, writing tests, reviewing, and fixing regressions.
- **Number of components to understand or modify:** controllers, services, entities, repositories, batch jobs, message consumers, and other adapters.
- **Number of places holding the same rule:** if a discount policy is duplicated across the API, background job, and reports, every policy change requires hunting down all copies.
- **Regression testing scope:** does a small change force running or updating many unrelated tests?
- **Post-change defect count:** especially bugs caused by another module being affected unexpectedly.
- **Review difficulty:** can reviewers trace the changed rule and its impact through a clear flow?

For example, a new requirement introduces zone-based shipping fees. Before refactoring, logic might be scattered across `OrderController`, `OrderService`, `CheckoutBatchJob`, and `OrderEntity`. The team must inspect every location to avoid calculating different fees between online orders and batch order processing.

After refactoring, if fee calculation is centralized in a policy used by application use cases, the change may only require updating the policy and its associated tests. Cost drops because the rule has a single clear owner—not because there are fewer lines of code.

### Comparing via a change table

| Task | Before refactoring | After refactoring with clear boundaries |
|---|---|---|
| Locate fee calculation | Search multiple controllers/jobs/services | Locate the pricing policy |
| Modify rule | Update multiple copies | Update one responsible component |
| Verify | Test across multiple call paths with heavy setup | Test policy and use case within scope |
| Risk | One processing path could be missed | Entry points share the same rule |
| Review | Hard to see where the change impacts | Contracts and dependencies are easy to trace |

This table illustrates expected signals, not a guarantee that every refactoring reduces file counts or time immediately. Initial rounds may add tests, adapters, and mappers, temporarily raising short-term effort. Evaluate payoff across repeated future changes.

## 3. Change propagation and coupling

Coupling describes how much one component needs to know about or is affected by another component. When coupling is high, changing one place tends to force changes elsewhere.

In a layered system, some dependencies are natural: controllers call application use cases; application uses necessary abstractions; adapters implement abstractions to connect to databases or external services. Problems appear when dependencies cross inappropriate boundaries or multiple modules know each other's internal details.

For example, if a controller instantiates `OrderJpaEntity`, calls `EntityManager`, and mutates status directly, it depends on persistence structure. If the schema changes or JPA is replaced by JDBC, the presentation layer must also change.

Evaluate coupling using these questions:

- Does a business change force edits across multiple packages?
- Do modules import concrete implementation classes from other layers?
- Are there circular dependencies between packages or modules?
- Does a schema change unexpectedly alter API DTOs?
- Must several components know each other's call ordering and internal details?
- Is there a central class that every feature must edit whenever a new rule is added?

Do not treat every dependency as bad. A use case calling a repository is a valid relationship. The goal is making dependencies deliberate, pointing toward stable contracts, and limiting knowledge of implementation details.

### Example: depending on details instead of contracts

Tightly coupled design:

```java
@RestController
@RequiredArgsConstructor
class OrderController {
    private final JpaOrderRepository jpaRepository;

    @PostMapping("/orders")
    OrderJpaEntity create(@RequestBody CreateOrderRequest request) {
        var entity = new OrderJpaEntity();
        entity.setStatus("NEW");
        entity.setCustomerId(request.customerId());
        return jpaRepository.save(entity);
    }
}
```

The controller knows both the entity and concrete repository. It also sets the status itself, placing order creation policy in the presentation layer.

Design targeting a use case contract:

```java
@RestController
@RequiredArgsConstructor
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    @PostMapping("/orders")
    OrderResponse create(@Valid @RequestBody CreateOrderRequest request) {
        var result = placeOrder.handle(
            new PlaceOrderCommand(request.customerId(), request.items())
        );

        return new OrderResponse(result.orderId(), result.status());
    }
}
```

The controller depends only on the application contract. The use case coordinates business logic and persistence through suitable abstractions. If storage changes, the controller does not need to know.

Introducing an interface does not automatically reduce coupling. If the interface copies a concrete class's API verbatim or callers still depend on adapter details, the boundary adds little value. Assess whether the abstraction expresses caller needs and hides details callers do not need to know.

## 4. Cohesion: does a module focus on a single purpose?

Cohesion measures how closely elements inside a module serve one task or related concept. A cohesive module typically has a responsibility describable in one sentence, and changes inside it share similar reasons.

For instance, `OrderPricingPolicy` containing pricing, discount, and shipping fee rules can have high cohesion if those rules together serve order pricing decisions. An `OrderService` containing HTTP handling, email sending, pricing, PDF generation, reporting queries, and inventory sync has low cohesion because those capabilities change for unrelated reasons.

Signs of low cohesion:

- Generic module names like `CommonService`, `Manager`, or `Utils` holding unrelated business logic.
- A shipping fee change requires editing the same class as an email template change.
- A class has many dependencies that do not serve the same use case or concept.
- Methods in the same module consistently operate on completely disjoint subsets of data.
- Readers cannot briefly explain what the module is responsible for.

Signs of high cohesion:

- Classes together protect a group of rules or serve one capability.
- Data and behavior that tend to change together sit close together.
- The module has a small public API with internal details hidden.
- Anyone modifying a policy can easily locate related tests and components.
- The module can be understood without reading the entire system.

### Cohesion does not mean cramming everything into one class

A small class is not necessarily cohesive, and a module with multiple classes can still be highly cohesive. For example, package `order.pricing` can hold `PriceCalculator`, `DiscountPolicy`, `ShippingFeePolicy`, and related value objects. Though split into several classes, they all serve the pricing capability.

Conversely, creating one package per class or one service per method can over-fragment the codebase. If classes always change together, depend tightly on one another, and lack independent reasons to separate, boundaries may be too granular.

## 5. Evaluating by reasons to change and isolability

A practical way to assess cohesion and coupling is examining change history or simulating common requests:

- Does changing pricing logic frequently coincide with UI/API changes?
- Do schema changes force edits to application services and controllers?
- Does adding a new input channel (REST, messaging, batch) require duplicating business rules?
- Does changing the email provider force order classes to change?
- Can a module be tested via its contract without standing up the whole system?

You can log changes over a period and map files/packages that often change together. If components frequently change together without sharing a responsibility, hidden coupling may exist. If a rule must regularly be updated in multiple places, duplication or missing ownership is likely present.

However, co-change is not absolute proof. A large feature can legitimately touch multiple modules; a stable module may change rarely simply because no new requirements arrived. Combine Git history with domain knowledge and discussions with developers making the changes.

## 6. Testability as a litmus test for architectural boundaries

A well-testable design enables verifying rules and use cases with right-sized setup, clear outcomes, and minimal dependence on unrelated infrastructure.

For instance, the rule "a shipped order cannot be cancelled" should be testable via unit tests on the `Order` model—without booting Spring, connecting to a database, or sending HTTP requests. Conversely, JPA mappings and transactions need integration tests with a real or compatible test database.

Evaluation questions:

- Can valid business objects be constructed without starting the framework?
- Can external adapters be swapped with fakes or stubs?
- Do tests assert outcomes rather than over-verifying internal call chains?
- Can error paths and post-error state be tested easily?
- Are tests fast, deterministic, and independent of execution order?
- When a test fails, is it clear which layer or rule broke?

Needing to boot the entire application and database just to verify a small rule signals that business logic is too tightly coupled to frameworks or persistence. Yet not every test demands maximum isolation: integration tests are essential to verify adapters, transactions, constraints, and real configuration.

### Choosing the right test type

| Test type | What to verify | Common setup |
|---|---|---|
| Domain unit test | Invariants, calculations, state transitions | Plain Java objects |
| Application test | Use case orchestration, outcomes, and errors | Fake/mock ports |
| Adapter integration test | SQL, mapping, HTTP clients, message adapters | Test database or test service |
| Controller test | HTTP contract, validation, response mapping | Spring MVC test |
| End-to-end test | Critical flows spanning multiple components | Application and test infrastructure |

Good design does not aim to eliminate mocks or integration tests. It ensures each test uses only the dependencies it needs and verifies the right contract.

## 7. Before-and-after example: extracting a discount rule

Suppose before refactoring, an `OrderService` fetched products, calculated discounts, updated orders, and sent emails:

```java
@Service
@RequiredArgsConstructor
class OrderService {
    private final ProductJpaRepository products;
    private final OrderJpaRepository orders;
    private final JavaMailSender mailSender;

    @Transactional
    public OrderEntity place(CreateOrderRequest request) {
        var product = products.findById(request.productId()).orElseThrow();

        BigDecimal total = product.getPrice()
            .multiply(BigDecimal.valueOf(request.quantity()));

        if (request.customerType().equals("VIP")) {
            total = total.multiply(new BigDecimal("0.90"));
        }

        var order = new OrderEntity();
        order.setTotal(total);
        order.setStatus("NEW");
        order.setProduct(product);
        order.setQuantity(request.quantity());

        var saved = orders.save(order);
        mailSender.send(buildConfirmation(saved));
        return saved;
    }
}
```

This class has multiple reasons to change: product schema, VIP policy, order creation workflow, email template, and email delivery mechanism. Tests may need to mock both the JPA repository and mail sender; even testing the discount requires instantiating the whole class with unrelated dependencies.

After refactoring, the discount policy can live in a domain component with a clear responsibility:

```java
public interface DiscountPolicy {
    BigDecimal apply(BigDecimal subtotal, CustomerType customerType);
}

public final class StandardDiscountPolicy implements DiscountPolicy {
    @Override
    public BigDecimal apply(
            BigDecimal subtotal,
            CustomerType customerType) {
        if (customerType == CustomerType.VIP) {
            return subtotal.multiply(new BigDecimal("0.90"));
        }
        return subtotal;
    }
}
```

The application use case orchestrates:

```java
@Service
@RequiredArgsConstructor
public class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductCatalog productCatalog;
    private final DiscountPolicy discountPolicy;
    private final OrderRepository orderRepository;
    private final OrderNotification notification;

    @Transactional
    public OrderResult handle(PlaceOrderCommand command) {
        var product = productCatalog.getSellableProduct(command.productId());

        var subtotal = product.price()
            .multiply(BigDecimal.valueOf(command.quantity()));

        var total = discountPolicy.apply(subtotal, command.customerType());

        var order = Order.place(
            command.customerId(),
            product.id(),
            command.quantity(),
            product.price(),
            total
        );

        var saved = orderRepository.save(order);
        notification.orderPlaced(saved.id());

        return new OrderResult(saved.id(), saved.status());
    }
}
```

This example only illustrates responsibility separation; production systems must explicitly define currency, rounding, price-locking timing, and post-commit notifications. If notifications must be sent after transaction success, a transactional outbox or an appropriate after-commit mechanism can be used.

After refactoring, the discount policy can be tested directly:

```java
@Test
void appliesVipDiscount() {
    var policy = new StandardDiscountPolicy();

    var total = policy.apply(
        new BigDecimal("100000"),
        CustomerType.VIP
    );

    assertThat(total).isEqualByComparingTo("90000.00");
}
```

Use case tests verify totals are computed and orders saved properly. Adapter tests verify repositories persist data properly. You do not need a single test verifying every mock call sequence just to prove the discount policy works.

### Observable design outcomes

| Criterion | Before | After |
|---|---|---|
| Responsibilities | One service does many things | Policy, use case, and adapter have clear roles |
| Changing discount policy | Edit large orchestrator class | Edit policy and related tests |
| Swapping email provider | Risk affecting order placement service | Swap notification adapter |
| Testing discount rule | Set up repository and mail sender | Test policy directly |
| Coupling | Service depends on JPA and mail framework | Use case depends on abstractions |
| Cohesion | Multiple reasons to change in one class | Pricing logic is more focused |

Refactoring has value only if new boundaries genuinely reduce unnecessary knowledge and support change. If `DiscountPolicy` is merely a pass-through while logic still lives inside `OrderService`, or the application service still directly depends on JPA and the mail sender, the goal has not yet been achieved.

## 8. Measuring before and after without chasing a single number

You can establish a baseline before refactoring and compare after completion. A baseline should include representative change examples and relevant indicators:

| Indicator | How to collect | How to interpret |
|---|---|---|
| Change lead time | Time from receiving a requirement to release readiness | Reduction suggests easier comprehension and implementation |
| Number of modules edited together | Track packages/modules modified per request | Less spread suggests better boundaries |
| Locations holding the same rule | Search for duplicate implementations and verify in reviews | Fewer copies reduce policy divergence risk |
| Relevant test execution time | Measure unit, integration, and end-to-end times | Faster tests speed up feedback, without dropping needed tests |
| Test breakage from unrelated changes | Categorize root causes of broken tests | Reduction suggests tests depend less on structure |
| Post-release regressions | Track bugs by change type and blast radius | Reduction suggests better risk control at comparable change volume |
| Inter-module dependencies | Analyze dependency graphs or architecture tools | Used to spot unusual coupling, not as a standalone optimization goal |

Avoid KPI targets like "every change may touch at most three files" or "coverage must hit 90% at all costs." Simplistic targets incentivize artificial module splits, weak tests, or avoiding necessary edits. Metrics are investigation signals, not substitutes for engineering judgment.

### Comparing equivalent changes

For meaningful comparison, pick similar requirements before and after refactoring, such as:

- Adding a discount rule.
- Adding an order status.
- Switching email providers.
- Adding a new input channel for a use case.
- Changing how order lists are queried.

Record investigation time, number of modified components, types of tests executed, and defects introduced. Comparing a minor pre-refactoring tweak against a major post-refactoring feature will skew conclusions.

## 9. Using tests to protect behavior throughout refactoring

Evaluating a new structure only makes sense when behavior is protected. Before relocating logic, understand what the system currently does—including undocumented behaviors.

Use characterization tests (tests recording current behavior) for critical flows. These tests capture current results to detect unintended changes during refactoring. Once behavior is confirmed against requirements, tests can be augmented or adjusted to express desired rules.

A safe sequence:

1. Select a high-risk or frequently changing flow.
2. Record inputs, outputs, persisted state, and critical external effects.
3. Write tests protecting observable behavior.
4. Extract one small responsibility while keeping tests green.
5. Inspect dependencies and rule ownership after moving code.
6. Repeat in small, reviewable steps.
7. Compare cost of change and testability on the next requirement.

Do not write tests to freeze every legacy quirk. Legacy systems may contain bugs or undesired behaviors. When found, separate behavior clients rely on from bugs that need fixing, align on the change, and update tests to the new requirement.

## 10. Distinguishing design improvement from added complexity

A refactoring can look "more architectural" simply by adding layers:

- `OrderController` calls `OrderFacade`.
- `OrderFacade` calls `OrderManager`.
- `OrderManager` calls `OrderCoordinator`.
- `OrderCoordinator` merely calls `OrderService`.

If these classes only forward data without owning rules, hiding details, or providing useful contracts, code reading cost goes up while cost of change does not drop.

Signs of overengineering:

- Every CRUD operation has one-to-one interfaces and implementations with no reason to substitute them.
- Mappers created solely to rename a single field with no reuse value.
- A domain service that only calls a repository without making any business decisions.
- Packages so tiny that readers must open many files to understand one action.
- Classes with circular dependencies or needing to know each other's internal structure.
- Tests requiring many mocks just to run a simple calculation.

However, do not discard an abstraction merely because it adds files. A payment gateway port adds value by hiding protocols and enabling testing; a domain policy adds value when it consolidates independently changing rules; a repository interface adds value when it decouples use cases from storage technology. Judge by the actual role of the boundary.

## 11. Evaluating across multiple dimensions without local optimization

A module can have high cohesion yet high coupling to other modules. For instance, `OrderPricing` centralizes all pricing logic, yet every other module must access internal fields or call multiple methods in a specific order. Internal cohesion is high, yet external contracts are poor.

A test suite can be fast yet mock every collaborator without checking persistence or transactions. Strong unit testability does not prove the integrated system works properly.

A change can touch very few files while piling conditional logic into one big class. Fewer edited files do not mean lower cost of change.

Evaluation must therefore stay balanced:

- Good cohesion keeps responsibilities clear.
- Controlled coupling limits change propagation.
- Good testability catches bugs early and enables safe refactoring.
- Actual cost of change reveals whether those qualities deliver real benefits.

There is no single layered architecture suited to every application. One project needs only simple controllers, application services, domain models, and persistence adapters; another needs policies, module boundaries, or specialized read models. DDD is not mandatory either. Choose a level of separation proportional to business complexity, team size, and rate of change.

## 12. Checklist for reviewing refactoring outcomes

When reviewing an improvement effort, ask:

1. Were business behaviors and API contracts preserved or changed deliberately?
2. Which modules does a typical change cross? Did all those modules actually need to change?
3. Does each module have a responsibility clear enough to state in one sentence?
4. Do business rules have a clear single owner instead of being duplicated across entry points?
5. Do layers depend on appropriate abstractions, or do they still know unnecessary implementation details?
6. Are there circular dependencies or central classes that must know too many modules?
7. Can domain rules be tested without starting infrastructure?
8. Do use case tests verify observable outcomes and state?
9. Do behaviors depending on databases, transactions, and external services have proper integration tests?
10. Are tests stable enough to support refactoring, or are they locked to internal call sequences?
11. Have lead time and blast radius for representative changes improved compared to the baseline?
12. Does each new class, interface, and abstraction solve a concrete problem?

A successful refactoring makes responsibilities easier to understand, rules clearly owned, and future changes less likely to cause unexpected side effects. Evaluate using real change examples, actual dependencies, and testability—rather than package counts, class counts, or a raw coverage percentage.
