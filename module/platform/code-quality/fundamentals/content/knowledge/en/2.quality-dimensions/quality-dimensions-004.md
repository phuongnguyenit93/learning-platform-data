# Maintainability and Safe Change

In the `CODE_QUALITY_FUNDAMENTALS` module, source code quality is viewed through the attributes that determine whether software is **reliable, understandable, and easy to change**. In the **Quality Dimensions** chapter, maintainability answers the question: *When requirements change, can developers accurately understand the system, edit the right places, and verify the result with reasonable effort?* Safe change adds the question: *How do we know that the change does not accidentally break behavior currently in use?*

A system running fine today can still take days to adjust a small rule next month. Conversely, code split into many classes, nicely named, or covered by many tests may still be hard to maintain if classes are tangled in dependencies, behavioral contracts are vague, and there is no way to verify the impact of changes.

After this lesson, learners can:

- Distinguish maintainability from correctness, reliability, and scalability.
- Recognize characteristics that make changes costly or error-prone.
- Scope the impact when modifying business logic, API contracts, or data.
- Use Java examples to separate responsibilities while preserving existing behavior.
- Design tests, deployment workflows, and recovery plans suited to change risk.
- Evaluate maintainability through real evidence, avoiding reliance on a single metric.

## 1. What Is Maintainability?

**Maintainability** is the degree to which a system can be analyzed, fixed, adjusted, or improved effectively and controllably. "Maintenance" here does not just mean patching bugs after release to production; it also covers meeting new requirements, improving design, upgrading libraries, optimizing performance, and adapting to operating environments.

In practice, maintainability manifests through several closely linked facets:

| Facet | Practical question | Positive signs |
| --- | --- | --- |
| Analyzability | How many places must you read to know where a rule is running? | Meaningful names, traceable data flow, logs and docs for key behavior. |
| Modifiability | Does changing one rule force edits across many other features? | Clear responsibility boundaries, minimal unnecessary dependencies, stable contracts. |
| Testability | Can you construct inputs, observe outputs, and isolate dependencies to verify? | Decision logic separated from I/O, replaceable dependencies, repeatable tests. |
| Modularity | Can a component be understood and changed relatively independently? | Components have high internal cohesion and few external connections. |
| Appropriate reusability | Can a shared rule be reused without duplication or over-coupling? | Abstractions grounded in genuinely recurring needs. |

These facets are not completely independent. Separating business logic from database access typically makes changes both easier to understand and easier to test. Yet splitting every statement into a separate class can force readers to jump across too many files, harming analyzability.

**Safe change** is the capability to take a change from idea to production with sufficiently trustworthy evidence that critical behaviors remain correct, unintended side effects are controlled, and ways exist to detect and handle incidents if they occur. "Safe" does not mean zero risk; it means risk is identified, bounded, and reduced through appropriate measures.

### Distinguishing from Related Quality Dimensions

- **Correctness:** Does the program implement the required rules and contracts accurately? Correct code can still be hard to modify.
- **Reliability:** Does the system continue operating properly under faults, load, or adverse conditions? Even a small change can degrade reliability if integration testing is missing.
- **Maintainability:** When changes are needed, are understanding, implementing, and verifying them easy and low-risk?
- **Scalability:** Can the system handle growing workload? Adding a cache layer can improve performance but also makes code and state harder to maintain.

Good quality is an intentional balance among attributes; do not optimize class count, line count, or test coverage percentage in isolation.

## 2. Why Can a Small Change Carry Big Risks?

Example: a store wants to raise the free-shipping threshold from 500,000 to 600,000 VND. The requirement only changes one number, yet the rule may live in the checkout page, pricing service, mobile app, cache, revenue reports, and previously saved order data.

The *blast radius* depends on where the rule is used, the types of dependencies between components, and implicit assumptions. Risk rises when developers cannot see every place applying the rule or cannot verify the impact.

```mermaid
flowchart LR
    A["New requirement"] --> B["Understand current behavior"]
    B --> C["Identify change points"]
    C --> D["Update code and related contracts"]
    D --> E["Regression testing"]
    E --> F["Controlled rollout"]
    F --> G["Monitor and handle incidents"]
    G -. "Feedback" .-> B
```

Changes can run into trouble at every step:

1. **Misunderstanding current behavior:** not knowing whether the program gives free shipping at exactly 500,000 VND or only strictly above 500,000 VND.
2. **Missing usage sites:** updating the backend while the frontend still displays the old threshold message.
3. **Breaking contracts:** changing a data type or API field meaning so legacy callers misbehave.
4. **Insufficient evidence:** tests only use a 700,000 VND order without checking values near the threshold.
5. **Unsynchronized deployment:** multiple service versions running simultaneously with different assumptions.
6. **Late detection:** lacking metrics tracking payment failure rates or shipping-fee discrepancies after release.

Therefore, maintainability must be examined across **source code, dependencies, contracts, tests, and operational workflows**, not merely the appearance of individual methods.

## 3. Design Characteristics That Make Code Easy to Change

### 3.1. Clear Responsibilities and High Cohesion

A component should have a sufficiently clear reason to change. If `CheckoutService` calculates fees, connects to the payment gateway, sends emails, writes logs, and builds UI text, a small requirement change may force the modifier to understand all of those parts.

Extracting the fee rule into `ShippingFeePolicy` helps readers locate where to make changes and test the rule with input data. However, **clear responsibility** does not mean "one method per class." Operations that always change together can belong to the same component.

### 3.2. Reducing Unnecessary Dependencies

*Coupling* is the degree to which components depend on one another. High coupling appears when changing an internal data structure forces edits across numerous classes, or when business logic knows details of database tables, network protocols, or presentation.

Common ways to lower risk:

- Establish a clear boundary between business rules and I/O operations.
- Communicate through contracts with business meaning instead of sharing objects containing every field.
- Expose only the details external components genuinely need.
- Pass side-effecting dependencies (clock, network access, data, notifications) via interfaces or callables controllable in tests.

There is no need to create an interface for every class. If there is only one simple implementation and no need for substitution, an extra interface can increase indirection without delivering benefit.

### 3.3. Explicit Contracts and State

A contract covers **valid inputs, outputs, possible errors, side effects, and invariants to preserve**. For example, a fee-calculation method must specify currency, free-shipping threshold, delivery zone, invalid-data handling, and rounding rules if applicable.

Often overlooked details include:

- Is `null` valid? If not, what error is returned?
- Can monetary amounts be negative or have fractional parts?
- Will an unrecognized zone code be rejected or assigned a default?
- Can a data-writing operation be retried without creating duplicate orders?
- Does the rule depend on time, time zone, configuration, or external state?

In Java, enums, appropriate value types, immutable functions, and unit-revealing names often make contracts clearer. For money, `BigDecimal` is more suitable than `double` for most financial calculations because it avoids binary representation errors; yet scale, rounding rules, and currency must still be consistent across system boundaries.

### 3.4. Naming, Structure, and Complexity

Good names tell *why* a rule exists. `isEligibleForFreeShipping` conveys intent far better than a repeated comparison expression. Short functions can be readable, but if every line merely forwards to another function, fragmentation causes difficulty.

| Signal | Impact when changing | Potential improvement to consider |
| --- | --- | --- |
| A rule is duplicated in multiple places | Missing one copy during edits causes behavior drift | Consolidate into a single source of truth when sites truly share the same rule. |
| Method has deep nesting and many boolean flags | Hard to enumerate all execution paths | Clarify business scenarios, extract named decisions, and test key combinations. |
| One class knows details of many external systems | Changing an API or datastore spreads edits widely | Use adapter layers at boundaries to keep business logic more independent. |
| State mutates implicitly via global variables | Results depend on call order and environment | Reduce shared mutable state, pass dependencies explicitly, define state lifecycles. |
| Tests must boot the entire system to test one calculation | Slow feedback, hard to pinpoint causes | Separate pure calculations, add unit tests, and retain necessary integration tests. |
| A small edit frequently breaks unrelated areas | Coupling or unclear contracts | Analyze bug-fix history and add regression tests at affected boundaries. |

These signals guide investigation; they do not automatically prove a design is wrong.

## 4. Java Example: Separating Rules While Preserving Behavior

Suppose a store has the following rules:

- Orders of **500,000 VND or more** receive free shipping.
- Orders below the threshold pay **30,000 VND** for inner-city delivery or **50,000 VND** for outer-city delivery.
- Invalid delivery zone codes are rejected.

### 4.1. Initial Design

```java
import java.math.BigDecimal;

enum DeliveryZone {
    INNER_CITY, OUTER_CITY
}

final class CheckoutService {
    BigDecimal total(BigDecimal subtotal, String zoneCode) {
        DeliveryZone zone = DeliveryZone.valueOf(zoneCode);
        BigDecimal shippingFee;

        if (subtotal.compareTo(new BigDecimal("500000")) >= 0) {
            shippingFee = BigDecimal.ZERO;
        } else if (zone == DeliveryZone.INNER_CITY) {
            shippingFee = new BigDecimal("30000");
        } else {
            shippingFee = new BigDecimal("50000");
        }

        return subtotal.add(shippingFee);
    }
}
```

The code above is simple enough to work. Problems arise as `CheckoutService` accumulates more rules such as promo codes, taxes, date-based conditions, or customer tiers. If every decision is added into the same method, changes become increasingly hard to review. Money values and thresholds also lack names indicating their meaning.

There is no need to rewrite the whole feature immediately. First, capture existing behavior as test cases: below threshold, at threshold, above threshold, and each delivery zone.

### 4.2. Refactoring with Responsibility Boundaries

Keep the existing `DeliveryZone` enum and `total(BigDecimal, String)` input contract intact; extract the shipping rule into its own component:

```java
import java.math.BigDecimal;
import java.util.Objects;

final class ShippingFeePolicy {
    private static final BigDecimal FREE_SHIPPING_MIN =
            new BigDecimal("500000");
    private static final BigDecimal INNER_CITY_FEE =
            new BigDecimal("30000");
    private static final BigDecimal OUTER_CITY_FEE =
            new BigDecimal("50000");

    BigDecimal calculate(BigDecimal subtotal, DeliveryZone zone) {
        if (subtotal.compareTo(FREE_SHIPPING_MIN) >= 0) {
            return BigDecimal.ZERO;
        }
        return zone == DeliveryZone.INNER_CITY
                ? INNER_CITY_FEE
                : OUTER_CITY_FEE;
    }
}

final class CheckoutService {
    private final ShippingFeePolicy shippingFeePolicy;

    CheckoutService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = Objects.requireNonNull(shippingFeePolicy);
    }

    BigDecimal total(BigDecimal subtotal, String zoneCode) {
        DeliveryZone zone = DeliveryZone.valueOf(zoneCode);
        return subtotal.add(shippingFeePolicy.calculate(subtotal, zone));
    }
}
```

In this example, `CheckoutService` retains the role of combining the subtotal and shipping fee; `ShippingFeePolicy` determines the fee amount. Rule modifiers have a clear starting point, and testers can pass `subtotal` and `zone` directly into the fee calculation logic.

**Important limitation:** this example illustrates preserving behavior for the existing input contract; it does not comprehensively define rules for negative amounts, taxes, currency units, or rounding scale. Do not arbitrarily add new data checks during a refactor declared as "behavior-preserving"; such contract changes should be decided and tested separately.

### 4.3. Testing Behavior at the Boundaries

Example using JUnit 5. Alongside testing fee calculation independently, we verify that calling `CheckoutService.total` still works with string zone codes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void belowThresholdPaysTheCorrectFeeForEachZone() {
        BigDecimal subtotal = new BigDecimal("499999");

        assertEquals(new BigDecimal("30000"),
                policy.calculate(subtotal, DeliveryZone.INNER_CITY));
        assertEquals(new BigDecimal("50000"),
                policy.calculate(subtotal, DeliveryZone.OUTER_CITY));
    }

    @Test
    void freeShippingAppliesAtAndAboveThreshold() {
        assertEquals(BigDecimal.ZERO,
                policy.calculate(new BigDecimal("500000"),
                        DeliveryZone.INNER_CITY));
        assertEquals(BigDecimal.ZERO,
                policy.calculate(new BigDecimal("500001"),
                        DeliveryZone.OUTER_CITY));
    }

    @Test
    void checkoutContractStillCalculatesTheTotal() {
        CheckoutService checkout = new CheckoutService(policy);

        assertEquals(new BigDecimal("529999"),
                checkout.total(new BigDecimal("499999"), "INNER_CITY"));
        assertThrows(IllegalArgumentException.class,
                () -> checkout.total(new BigDecimal("100000"), "UNKNOWN"));
    }
}
```

The near-threshold cases catch bugs that use `>` instead of `>=`. The invalid zone case observes the existing input contract. In practice, add cases for real business conditions such as refunds, multiple currencies, or missing data if they fall within scope.

**The core point of refactoring:** change structure while preserving required behavior. Testing provides evidence across covered scenarios, though it cannot alone prove all behavior stayed identical. If the business later **intentionally** changes the free-shipping threshold to 600,000 VND, that is a requirement change: expected criteria must be updated and cases for 599,999/600,000/600,001 VND added, along with reviewing UI copy and contracts with related systems.

## 5. Workflow for Executing a Safe Change

A workflow proportionate to risk level can consist of the following steps.

### Step 1 — Define the Behavior to Change

Write down the conditions before and after the change, who uses the feature, and what must continue holding true. For the shipping rule, state specifically: "From 600,000 VND is free; below the threshold, inner-city and outer-city fees remain unchanged." Confirm the exact-threshold case and invalid cases before editing code.

Avoid vague requirements like "update fees reasonably"; these do not give implementers and testers the same completion criteria.

### Step 2 — Map the Impact Scope

Starting from where the requirement arrives, trace through:

- **Inputs:** APIs, forms, events, partner data imports.
- **Rules:** calculation functions, configurations, feature flags, duplicated similar conditions.
- **Outputs:** API responses, UI, notifications, invoices, reports.
- **State:** databases, caches, queues, background jobs.
- **Contract consumers:** older app versions, third-party integrations, internal jobs.

The depth of review depends on the change. An internal-only pure function differs from changing the meaning of a field in a payment event consumed by multiple services.

### Step 3 — Protect Current Behavior

If the system lacks tests, write **characterization tests** at key points before refactoring. These tests record what the system actually does, even if that behavior looks odd; the team then decides which behaviors are contracts to keep and which are bugs to fix intentionally.

Prioritize data boundaries (0, near threshold, at threshold), high-risk combinations, input errors, and scenarios that previously caused incidents. There is no need to test every meaningless combination; choose cases based on conditions and business impact.

### Step 4 — Small, Purposeful Changes

Separate structural preparation from business-rule changes when doing so eases evaluation. For example:

1. Create tests for the current 500,000 VND threshold.
2. Extract `ShippingFeePolicy` and verify behavior is unchanged.
3. Change the threshold to 600,000 VND and update tests per the new requirement.
4. Update display copy and other sites sharing the same rule.

Each edit having one clear goal makes review, fault isolation, and rollback easier. However, do not split so finely that an unfinished change breaks the build or leaves the system in an incompatible state.

### Step 5 — Verify Across Multiple Layers

| Verification layer | Goal | Example |
| --- | --- | --- |
| Unit tests | Verify rules and boundary values quickly | `ShippingFeePolicy.calculate` with 599,999 and 600,000 VND. |
| Integration tests | Verify components and dependencies interact properly | Checkout service reads fee config and writes order total. |
| Contract tests | Detect incompatible changes between caller and provider | API still returns promised fields, data types, and meanings. |
| Selective end-to-end tests | Confirm critical user flows | Create order, display fee, pay, and receive confirmation. |
| Non-functional checks when needed | Protect attributes that could be affected | Performance, security, concurrency handling, or error monitoring. |

No test coverage percentage automatically guarantees safety. Tests can reach high coverage while only confirming code executed without checking whether results are right. Test-case quality depends on the assumptions and behaviors verified.

### Step 6 — Review and Roll Out According to Impact

Reviews should focus on these questions: are requirements accurately expressed, which callers are affected, are exceptions handled clearly, was the rule missed elsewhere, and do tests cover risk spots?

For changes spanning multiple services, data, or revenue, use staged rollouts, feature flags, post-deploy monitoring, and rollback plans. For low-risk local fixes, these steps can be simpler; the process should match the impact level.

## 6. Safety When Changing Contracts and Data

Splitting logic into clean classes is insufficient if a change breaks existing consumers. Several areas demand special care:

**APIs and events.** Renaming or dropping a field can break legacy apps or other services. When migration is needed, consider a compatibility phase: add the new representation, support both old and new during transition, update callers, and only remove the old path once sufficient evidence exists.

**Databases.** A common workflow is *expand–migrate–contract*: add new columns/structures so current versions keep working; migrate or backfill data and update code; finally drop old structures after verifying consumers no longer use them. Account for migration runtime, historical data, and concurrently running app versions.

**Side effects.** For payments, emails, or event processing, check *idempotency* under retries. A change that increases API call counts can create duplicate transactions even if individual fee calculation logic remains correct.

**Caches and configuration.** Unsynchronized data versions or configurations can produce different results temporarily. Define when rules take effect, cache refresh policies, and version identification.

**Rollback.** Reverting to a prior code version does not automatically restore written data or emitted events. For changes not easily reversible, define compensation plans, data recovery, or safe forward-fix paths beforehand.

To reduce post-release risk, monitor signals directly tied to the change, such as rejected order rate, calculated fee discrepancies, payment errors, and event-processor alerts. Alerts should tell operators when to investigate or halt rollout.

## 7. Trade-offs Between Maintainability and Design Complexity

Maintainability does not increase linearly with the number of interfaces, patterns, or abstraction layers. Every added layer carries costs in navigation, understanding contracts, and tracing.

For example, if a store has only two delivery zones and one stable rule, a conditional expression in `ShippingFeePolicy` may be clear enough. Creating a `ShippingStrategyFactory` with multiple implementation classes might not help yet. If zones gradually acquire distinct formulas, managed by different teams and changing independently, a strategy pattern may then fit.

When considering refactoring, ask:

- Which changes actually happen often or are causing bugs?
- What cost is being paid today: investigation time, regression bugs, slow tests, or duplicated code?
- Does the solution reduce the number of edit locations and dependencies to understand?
- Can newcomers trace the processing flow more easily after the change?
- Is transition risk controlled with tests and rollout milestones?

A sensible improvement addresses **observed change pain** or evidenced risk, rather than complicating architecture just to anticipate every hypothetical future need.

## 8. Measuring and Improving Maintainability

Maintainability is hard to measure with a single number. Combine quantitative signals with feedback from those working directly in the code:

| Observable signal | Cautious interpretation |
| --- | --- |
| Time from understanding requirement to verified fix | If rising steadily for similar changes, dependencies or understandability may need review. |
| Number of components edited for a small change | May indicate scattered rules; sometimes multiple locations are required due to different contracts. |
| Change-failure rate and rework count | Suggests missing tests, contracts, or deployment controls; factor in change difficulty. |
| Time to find root cause and recover after incidents | Reflects observability, responsibility boundaries, and operational procedures. |
| Stability and speed of the test suite | Fast feedback builds confidence to change; flaky tests produce untrustworthy signals. |
| Complexity, duplication, and circular dependencies | Useful for spotting areas to investigate, not for automatically deciding whether to refactor. |

To improve, pick one concrete pain point, form a hypothesis, and test it with an observable change. For example: "Changing the shipping threshold routinely requires editing four places and causes UI drift; centralizing the rule in one place will reduce edit points and improve reliability." After improving, track similar subsequent changes to see if results match expectations.

## 9. Practice Scenario

Given the shipping rule in the Java example in Section 4, perform the following tasks on a separate working branch:

1. **Capture old behavior:** write tests for 499,999, 500,000, and 500,001 VND orders in both zones. Explain why 500,000 VND is a boundary point that must be tested.
2. **Requirement change:** update the free-shipping threshold to 600,000 VND. Add cases for 599,999, 600,000, and 600,001 VND; confirm below-threshold zone fees remain unchanged.
3. **Impact analysis:** suppose the frontend displays "Free shipping from 500,000đ" and the API includes a `shippingFee` field. List places to review and verification criteria after the edit.
4. **Extensibility design:** the store prepares to add a third delivery zone with a 70,000 VND fee below threshold. Propose how to update the delivery-zone contract and required tests, while considering older apps unaware of the new zone code.
5. **Release safety assessment:** suppose the shipping fee is locked when an order is successfully created. State the risk if the new rule applies to previously created orders; propose how to preserve locked prices and monitor errors post-release.

**Self-assessment criteria:** can someone reading your change identify where the business rule lives; can they tell which behaviors were preserved and which were intentionally changed; do tests cover boundaries; can you explain impacts on APIs, UI, and data; if an incident occurs, do you know how to detect and handle it?

## Key Takeaways

**Maintainable** means a system can be understood and modified at reasonable cost. **Safe change** means having appropriate evidence that new requirements work properly, preserved behaviors are unbroken, and unintended consequences can be contained, detected, and handled. Both capabilities reinforce each other: clear design localizes edits; tests, contracts, and operational observability verify edits. The goal is to reduce uncertainty whenever the system must change, not to maximize the number of classes or tests.
