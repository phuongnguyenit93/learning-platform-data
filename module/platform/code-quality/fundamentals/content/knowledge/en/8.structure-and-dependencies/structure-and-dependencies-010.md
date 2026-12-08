# KISS and YAGNI in Choosing the Right Level of Abstraction

## 1. The Problem: Designing for Change Without Creating Extra Burden

When building a feature, developers often have to decide: write logic directly inside a class, extract a method, create a dedicated class, or define an interface with multiple implementations? These choices directly affect how many concepts must be understood, how many files must be opened, the coupling between parts, and the future cost of editing code.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is **understanding the properties that determine whether source code is reliable, understandable, and easy to change**. Belonging to the **Structure and Dependencies** chapter, this lesson uses two principles—**KISS** and **YAGNI**—to choose an abstraction level suited to real needs.

Imagine a team writing a shipping fee rule: free if merchandise subtotal reaches a threshold; otherwise, charge a flat fee. One design might need just one class with one method. Another might create `ShippingStrategy`, `StrategyFactory`, `ShippingRuleRegistry`, `AbstractShippingProvider`, and a plugin configuration system. The second design appears future-ready, yet forces readers through multiple components just to find a simple comparison.

Conversely, cramming everything into one huge method is no good either: as fee calculation gradually comes to depend on region, carrier partner, timing, and contracts, separating responsibilities can become necessary. The practical question is: **what needs to be abstracted right now, what evidence shows it is needed, and what is the cost of each new layer?**

After this lesson, learners will be able to:

- Explain KISS and YAGNI, distinguishing simplicity from skipping essential requirements.
- Recognize levels of abstraction and the costs introduced by each level.
- Choose a right-sized Java solution for current requirements, leaving room for well-reasoned change.
- Distinguish syntactic duplication from business-rule duplication before extracting an abstraction.
- Choose when to introduce an interface, strategy, adapter, or domain class.
- Evaluate decisions by readability, testability, blast radius, and operational risk.

## 2. Understanding Both Principles Accurately

### 2.1. KISS: Keep It Simple, Stupid

**KISS** encourages choosing the simplest design **sufficient to accurately satisfy current requirements and constraints**. "Simple" here means easy to explain behavior, easy to verify, easy to spot bugs, and easy to change when justified; it does not mean writing the fewest characters or fewest files.

For example, instead of building a dynamic rule engine for a single policy, express the policy with clear names, boundary conditions, and matching tests. Yet if the policy involves monetary transactions, concurrency, and recovery requirements, those safeguards are **essential parts of the problem**. Dropping them to make a function shorter is misplaced simplification.

### 2.2. YAGNI: You Aren't Gonna Need It

**YAGNI** advises against building features, extension points, or abstraction layers **based solely on speculative future needs**, before there is a requirement or strong evidence. "Maybe we will support 12 carriers later" does not by itself justify a plugin framework when only one shipping fee rule exists today.

YAGNI does not mean "never plan," "ignore extensibility," or "wait until the system breaks to fix it." If current contracts already require supporting multiple API versions, multiple payment methods, or network-failure recovery, those are **current needs**, even if those cases occur rarely.

### 2.3. How KISS and YAGNI Complement Each Other

| Question | How KISS Helps Answer | How YAGNI Helps Answer |
| --- | --- | --- |
| How should we implement this? | Pick the structure with the fewest concepts that stays correct and clear | Implement only capabilities backed by current evidence |
| Do we need another interface? | Does the interface clarify boundaries more than the cost it adds? | Is there already more than one real implementation or a contract needing protection? |
| Should we generalize? | Is the generalized version simpler than explaining the concrete cases? | Do those variants already exist, or are they speculation? |
| Should we write tests, validation, logging? | Pick clean, straightforward safeguards and observability | If it is a current quality requirement, it is not "extra" |
| Should we refactor after requirements change? | Trim unneeded structure in the updated design | Add flexibility only when real change arrives |

**Practical principle:** optimize for understanding and changing **against known requirements**, while avoiding architectural commitments for uncertain futures.

## 3. What Does "Level of Abstraction" Actually Mean?

**Abstraction** selects key characteristics to capture under a named concept and contract while hiding details consumers do not need to care about. A good abstraction lets readers reason at an appropriate level. A poor abstraction merely moves logic elsewhere and forces readers through extra indirection.

Common levels can be pictured as follows:

| Level | Example | When It Usually Fits | Potential Costs |
| --- | --- | --- | --- |
| Local expression or block | `subtotal.compareTo(threshold) >= 0` | Small, clear condition right at point of use | If duplicated across rules, prone to drift |
| Named method | `isEligibleForFreeShipping(...)` | Need to name a rule or test it separately | Must jump to another call to read |
| Class with clear responsibility | `ShippingFeeCalculator` | A policy with configuration data and invariants | Must manage object instantiation and lifecycle |
| Interface as a boundary | `ShippingQuoteProvider` | Multiple callers need a stable contract or real substitution | Adds an indirection layer and contract |
| Strategy / multiple implementations | `StandardQuote`, `ExpressQuote` | Multiple independent algorithms vary or are selected at runtime | More classes, wiring combinations, and tests |
| Framework / plugin / rule engine | Load rules dynamically from config | Real requirement for dynamic extension or independent release | Operational, versioning, safety, and debugging costs |

Each layer must **buy a concrete benefit**: hide a volatile detail, name a meaningful rule, reduce coupling, guard a contract, or enable independent variants. Adding a `DelegatingService` that merely forwards one method of the same name to a lower class rarely improves quality.

A common myth is "more interfaces mean lower coupling." Coupling depends on **who needs to know what**, contract stability, and dependency direction—not `interface` count. An overly generic interface like `Processor<T>` can obscure domain meaning and force callers to read implementations to know what happens.

## 4. Java Example: Shipping Fee with Exactly One Rule

Suppose the **confirmed** requirements are:

- Merchandise subtotal is supplied as `BigDecimal`, non-negative, already in the same currency.
- Orders with subtotal **200.00 or higher** receive free standard shipping.
- Orders below the threshold incur a **30.00** shipping fee.
- At implementation time, there are no external carriers, express modes, or regional configs.
- Results must be deterministic, easy to test, and make no network calls.

### 4.1. The Temptation of Premature Over-Design

An overly generalized design might look like:

```text
ShippingRule
  └── AbstractShippingRule
        └── ThresholdBasedShippingRule
ShippingRuleFactory
ShippingRuleRegistry
ShippingContext
ShippingExecutionPipeline
ShippingRuleConfigurationProvider
```

When every request passes through a single rule with no dynamic rule-loading requirement, these layers force even changing one fee threshold through multiple classes. Readers struggle to see which business boundary actually needs those components. Each extra mechanism can also need its own configuration, error handling, and tests.

### 4.2. A Right-Sized Solution

A small class with a clear contract usually fits better:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class ShippingFeeCalculator {
    private final BigDecimal freeShippingThreshold;
    private final BigDecimal standardShippingFee;

    public ShippingFeeCalculator(
            BigDecimal freeShippingThreshold,
            BigDecimal standardShippingFee) {
        this.freeShippingThreshold =
                requireNonNegative(freeShippingThreshold, "freeShippingThreshold");
        this.standardShippingFee =
                requireNonNegative(standardShippingFee, "standardShippingFee");
    }

    public BigDecimal calculateFor(BigDecimal merchandiseSubtotal) {
        requireNonNegative(merchandiseSubtotal, "merchandiseSubtotal");

        if (merchandiseSubtotal.compareTo(freeShippingThreshold) >= 0) {
            return BigDecimal.ZERO;
        }
        return standardShippingFee;
    }

    private static BigDecimal requireNonNegative(BigDecimal value, String name) {
        Objects.requireNonNull(value, name);
        if (value.signum() < 0) {
            throw new IllegalArgumentException(name + " must not be negative");
        }
        return value;
    }
}
```

Usage:

```java
var calculator = new ShippingFeeCalculator(
        new BigDecimal("200.00"),
        new BigDecimal("30.00"));

BigDecimal fee = calculator.calculateFor(new BigDecimal("150.00"));
// fee = 30.00
```

This snippet is simple in the ways that matter:

1. **Readable intent:** method name and two fields express the policy.
2. **Explicit boundary condition:** at the exact threshold, fee is 0.
3. **No hidden dependencies:** calculation depends solely on constructor arguments and method parameter.
4. **Input validation:** non-negative and non-`null`; never turns invalid input into a plausible-looking fee.
5. **Easy to test:** no database, clock, HTTP, or framework needed.
6. **Easy to adjust numeric policy:** threshold and fee amounts can change via startup config without creating a factory per price tier.

The example assumes amounts share **the same currency** and policy requires no rounding. In real business code, you need contracts for currency, taxes, which subtotal qualifies for the threshold, and trustworthiness of price sources; until those are addressed, this small class cannot serve as a complete checkout solution.

### 4.3. Tests Guard Behavior, Not Class Structure

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new ShippingFeeCalculator(
                    new BigDecimal("200.00"),
                    new BigDecimal("30.00"));

    @Test
    void chargesFeeBelowThreshold() {
        assertEquals(new BigDecimal("30.00"),
                calculator.calculateFor(new BigDecimal("199.99")));
    }

    @Test
    void makesShippingFreeAtExactThreshold() {
        assertEquals(BigDecimal.ZERO,
                calculator.calculateFor(new BigDecimal("200.00")));
    }

    @Test
    void makesShippingFreeAboveThreshold() {
        assertEquals(BigDecimal.ZERO,
                calculator.calculateFor(new BigDecimal("250.00")));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculateFor(new BigDecimal("-1.00")));
    }

    @Test
    void rejectsNullSubtotal() {
        assertThrows(NullPointerException.class,
                () -> calculator.calculateFor(null));
    }
}
```

The tests verify **business behavior**: below threshold, at threshold, above threshold, and invalid data. They do not constrain how many interfaces or classes must exist. If structure later evolves to meet real requirements, behavioral tests remain valuable.

## 5. When a New Requirement Actually Arrives, Extend from Evidence

Later, the product adds **express shipping**: flat fee 50.00 and never waived by the 200.00 threshold. This is a **confirmed** new requirement, so YAGNI no longer justifies ignoring it.

There are two common choices: add a clear branch if variants are few and fixed; or split independent policies if rules genuinely evolve separately, have distinct integrations, or are selected via runtime config.

### 5.1. Two Simple Variants Can Use an Enum and Switch

The standalone snippet below uses Java 17+:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class ShippingQuotes {
    public enum DeliveryMode { STANDARD, EXPRESS }

    private final BigDecimal freeThreshold;
    private final BigDecimal standardFee;
    private final BigDecimal expressFee;

    public ShippingQuotes(BigDecimal freeThreshold,
                          BigDecimal standardFee,
                          BigDecimal expressFee) {
        this.freeThreshold = nonNegative(freeThreshold);
        this.standardFee = nonNegative(standardFee);
        this.expressFee = nonNegative(expressFee);
    }

    public BigDecimal feeFor(BigDecimal subtotal, DeliveryMode mode) {
        nonNegative(subtotal);
        Objects.requireNonNull(mode, "mode");

        return switch (mode) {
            case STANDARD -> subtotal.compareTo(freeThreshold) >= 0
                    ? BigDecimal.ZERO : standardFee;
            case EXPRESS -> expressFee;
        };
    }

    private static BigDecimal nonNegative(BigDecimal amount) {
        Objects.requireNonNull(amount, "amount");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }
        return amount;
    }
}
```

A clear two-branch `switch` can still be simpler than two subclasses and a factory. Tests must confirm express shipping **always charges the fee** under the stated rule, even when subtotal exceeds standard shipping's free threshold.

If the old class is a public API with callers, do not delete `calculateFor(BigDecimal)` recklessly. You can keep the old method as an adapter for standard mode while introducing the new API. Migration decisions should consider behavioral, source, and binary compatibility.

### 5.2. When Does a Strategy or Interface Make Sense?

Suppose a real requirement later emerges: each carrier quotes via its own API; some differ in timeouts, authentication, or pricing terms; the team needs to modify each integration independently. A contract like below now has concrete meaning:

```java
public interface ShippingQuoteProvider {
    ShippingQuote quote(ShippingRequest request);
}
```

This is a **contract sketch**, where `ShippingQuote` and `ShippingRequest` are domain types defined in the real application. It is not a complete program yet; error models, currency units, timeouts, and rules for indeterminate outcomes still belong in it.

This interface creates a boundary keeping order logic independent of individual carrier SDKs. It should **not** be introduced merely "in case we add multiple carriers someday." The reason to create the abstraction now is **there are real boundaries and real variants**.

### 5.3. Design Evolution Path

```mermaid
flowchart TD
    A[One known policy] --> B[One class and behavioral tests]
    B --> C{Confirmed new requirement?}
    C -->|Not yet| D[Keep design simple]
    C -->|Yes| E{Few and clear variants?}
    E -->|Yes| F[Enum or tested conditional branch]
    E -->|No, independent changes| G[Define contract and boundary]
    G --> H[Interface or strategy when concrete benefit exists]
    F --> I[Re-evaluate readability and risk]
    H --> I
```

This is not a rule saying "two variants use switch, three variants use strategy." The tipping point depends on behavioral divergence, change frequency, caller impact, testing difficulty, and operational needs.

## 6. Duplication and Abstraction: When Should We Consolidate?

A common motivation for introducing abstractions is **DRY** (*Don't Repeat Yourself*). However, seeing two similar snippets **does not prove** they represent the same rule.

### 6.1. Syntactic Duplication Differs from Knowledge Duplication

Suppose two business flows share a similar formula:

```java
BigDecimal invoiceAmount =
        unitPrice.multiply(BigDecimal.valueOf(quantity));

BigDecimal reimbursementAmount =
        approvedRate.multiply(BigDecimal.valueOf(units));
```

Both calling `multiply` does not justify creating `GenericAmountCalculationEngine`. The two calculations may differ in rounding rules, approval authority, auditing, pricing timestamp, and reasons to change. Merging prematurely can cause a reimbursement change to accidentally alter invoice behavior.

Conversely, if the same rule "standard shipping free above threshold X" is copied into the API, batch jobs, and internal tools, separate edits can drift out of sync. Once confirmed as **one single business rule**, placing it in one place for callers to share is a useful abstraction.

### 6.2. Three Questions Before Extracting

1. **Do they share the same reason to change?** If both snippets must change together whenever the policy changes, they may be one concept.
2. **Do they share the same contract and constraints?** If one rounds up and the other rounds down, sharing a couple of arithmetic calls is not enough.
3. **Does the new abstraction have a name expressing the concept accurately?** If you can only name it `CommonUtils`, `BaseProcessor`, or `AbstractSomething`, the shared meaning may not be clear yet.

A pragmatic approach is allowing minor duplication to exist briefly while variation patterns are still unclear, then extracting once the change pattern is clear. That differs from tolerating **duplication that risks corrupting data or duplicating confirmed shared rules**.

### 6.3. The "Wrong Abstraction" Can Cost More Than Temporary Duplication

When two distinct cases are merged wrongly, modifiers typically add `specialCase`, `ignoreValidation`, or `mode` flags to the shared function. After a few iterations, the function must understand both business domains and readers struggle to tell which parameters apply to which branch. In that situation, consider **splitting the abstraction back** into meaningful separate policies, even if a few similar lines reappear.

## 7. Dependency Boundaries: When Does Abstraction Reduce Coupling?

Abstraction helps most clearly when separating **stable policy** from **volatile details**, especially I/O, databases, external services, or time sources.

For instance, a deadline check does not need to call the system clock itself:

```java
import java.time.Duration;
import java.time.Instant;

public final class DeadlinePolicy {
    private DeadlinePolicy() {}

    public static boolean isExpired(
            Instant createdAt, Duration allowedDuration, Instant now) {
        if (allowedDuration.isNegative()) {
            throw new IllegalArgumentException("duration must be non-negative");
        }
        return !now.isBefore(createdAt.plus(allowedDuration));
    }
}
```

This example makes the time dependency explicit via parameter `now`. At the HTTP or application-service boundary, callers can pass `clock.instant()`. Tests can verify exact boundaries without mocking a global system. Real applications should also check `null` arguments and valid time bounds per contract.

There is no need to invent `TimeProviderInterface`, `SystemTimeProviderImpl`, and `TimeProviderFactory` just for one comparison. Java already provides `Clock` if an interchangeable clock object is genuinely needed, or pass `Instant` directly if policy needs only a timestamp. **Prefer leveraging stable platform abstractions** before inventing new frameworks.

### 7.1. Interfaces Are Not a Prerequisite for Testing

To test a pure function, call it directly. For classes hitting a database, constructor-injecting a suitable dependency can help; yet that does not mean every `Service` class needs its own `IService` interface. If there is only one implementation, no public boundary to shield, and tests do not require swapping the component, a concrete class can stay easier to understand and edit.

The right question is: **which dependency needs controlling and why?** Perhaps infrastructure is hard to run in tests, an external vendor changes contracts, or a business domain needs framework independence. When you can state that reason, the abstraction is justified.

### 7.2. Avoid Leaky Abstractions

An interface named `PaymentGateway` whose methods return response types specific to Vendor A's SDK leaves business logic coupled to Vendor A. An interface name does not automatically hide details. To protect the boundary, use data types and error models owned by the application, with adapters translating from the SDK.

Conversely, wrapping every HTTP status, header, and retry mechanism into a custom homegrown framework can be over-engineered. Good boundaries preserve **concepts the consumer needs** and hide **details the consumer does not need**.

## 8. Simplicity Does Not Mean Skipping Reliability

KISS and YAGNI are often misused to justify choices that weaken the system:

| Misleading Claim | Problem | Appropriate Understanding |
| --- | --- | --- |
| "Only one payment button, so no deduplication needed" | Timeouts can lead to double charging | If preventing double charges matters, idempotency/reconciliation is a current requirement |
| "Less code means skipping validation" | Bad inputs create invalid state or cryptic errors | Validating at boundaries and guarding invariants is part of correct behavior |
| "We can add error logging later" | Production incidents happen before diagnostic signals exist | Minimal observability to detect and triage critical failures is a current need |
| "One giant function is KISS because fewer files open" | Mixed responsibilities make edits risky | Pick boundaries that let readers understand and test behavior |
| "Using interfaces everywhere makes extension easy" | Indirection and contracts without clear benefit | Introduce interfaces when real boundaries or variants demand them |
| "YAGNI means ignore migrations for now" | Schema changes can break running instances | Compatibility during real rollouts is a current constraint |
| "Optimize performance early to avoid rewrites" | Premature optimization yields cryptic code without solving measured bottlenecks | Profile bottlenecks and meet defined performance targets |

Specifically, guarding **data consistency, security, resource bounds, and recoverability** is not "gold-plating" when real risks exist. Money-transfer code requires different safeguards than string formatting; KISS must be applied in light of the consequences of failure.

## 9. Choosing Abstraction Level with Concrete Questions

Instead of asking "which pattern should we use?", evaluate variables that directly impact quality:

| Factor | Signs Favoring Direct Simplicity | Signs Favoring Explicit Abstraction |
| --- | --- | --- |
| Real variant count | One known policy | Multiple algorithms with distinct rules |
| Change frequency | Rarely changes, clearly tested | Multiple teams editing independently at different cadences |
| Call sites | Single caller, local scope | Multiple callers relying on a stable contract |
| Dependency volatility | Pure computation, no I/O | External vendor, database, or volatile runtime |
| Cost of failure | Simple path, easy to reverse | Money or critical data needing isolation and dedicated tests |
| Cognitive load | One short function expresses it fully | Callers must track many conditions and side effects |
| Extension need | Unconfirmed assumption | Approved or currently operating requirement |
| Compatibility | Internal only, callers controlled | Public API, multiple client or schema versions |

Do not mechanically tally points and announce "5 out of 8 means strategy." Use the table to **surface evidence and trade-offs**. A single critical safety or compatibility requirement can justify a clear boundary even if other factors lean toward a small solution.

### 9.1. Compare Total Cost, Not Just Line Count

A new abstraction typically carries costs:

- **Comprehension:** extra names, interfaces, classes, and navigation hops.
- **Maintenance:** extra contracts to uphold, variants to keep aligned, tests to run.
- **Operations:** if involving plugins, runtime selection, or config, extra failure points and diagnostics.
- **Compatibility:** new public APIs may require versioning and migration paths.
- **Coordination:** multiple teams or repos must agree on contract semantics.

It can also **save** costs by eliminating wide change propagation, centralizing a business rule, or isolating infrastructure. The right decision weighs whether practical benefits outweigh those costs.

### 9.2. Defer Hard-to-Reverse Decisions When Possible

If you do not yet know which carriers shipping fees will depend on later, keep the fee policy in a small class, test thoroughly, and keep vendor details out of public APIs. That preserves room to change without predicting the final structure prematurely.

When a decision is hard to reverse later—such as public data schemas or partner contracts—clarify upfront and design compatibility around real requirements. **Deferring unnecessary structure differs from deferring understanding existing commitments.**

## 10. Signs of Over-Abstraction and Under-Abstraction

### 10.1. Over-Abstraction

- A small feature passes through multiple `Manager`, `Factory`, `Handler`, and `Provider` classes with only one implementation.
- Hook methods nobody overrides, or configuration parameters with no values other than defaults.
- Subclasses override a method solely to forward verbatim to `super`.
- Layers of generics and control flags force readers to learn an internal framework to understand business logic.
- Adding a small feature consists mostly of editing registrations, mappings, and adapters without changing real rules.

### 10.2. Under-Abstraction

- The same business rule is copied in multiple places and drifts out of sync.
- One class handles validation, pricing, API calls, and database writes, making invariants hard to test.
- Callers must know external SDK details and handle every vendor-specific exception directly.
- Every tweak to one rule forces edits across unrelated modules.
- Complex conditionals repeat without names, decision tables, or tests for overlapping cases.

### 10.3. Evaluate Using Real Editing Experience

Class length, interface count, and metric scores are only **signals**. A 500-line module can still be clear if rules are sequential and focused; a "clean architecture" full of hollow pass-through classes can be exhausting to trace. Observe an actual change: how many places must be read, must unrelated details be understood, which tests prove behavior held, and did hidden dependencies cause bugs?

## 11. Workflow for Applying KISS and YAGNI in a Change

1. **Describe the current contract.** Summarize inputs, outputs, boundary conditions, errors, invariants, and consumers. You cannot choose abstraction level from a task title alone.
2. **Tag future assumptions.** Separate confirmed requirements, mandatory technical constraints, and "maybe later" possibilities.
3. **Write a readable direct solution.** Favor existing codebase structure, clear business names, and explicit dependencies.
4. **Add essential safeguards.** Validation, proper error handling, happy/edge-path tests, and operational safety proportional to failure impact.
5. **Check where responsibilities pile up.** If a function both computes and calls the network, or the same rule is duplicated across places, consider a purposeful boundary.
6. **Justify any abstraction in one sentence.** E.g.: "Extract `ShippingQuoteProvider` because two partners already have separate APIs and orders should not know their SDKs." If you cannot state a need-grounded reason, reconsider.
7. **Verify with a concrete edit and tests.** Inspect the diff, confirm preserved behavior, check edit scope, and assess deploy risk.
8. **Re-evaluate when context shifts.** An interface unneeded once may become essential when new requirements arrive. Do not cling to the initial design at all costs.

```mermaid
flowchart TD
    A[Current requirements and constraints] --> B[Build clear, right-sized solution]
    B --> C[Verify business correctness and reliability]
    C --> D{Evidence a boundary is needed?}
    D -->|Not yet| E[Keep structure simple and tested]
    D -->|Yes| F[Name abstraction and concrete contract]
    F --> G[Weigh read, edit, and ops costs]
    G --> H{Benefits exceed costs?}
    H -->|Yes| I[Extract with tests]
    H -->|Not yet| E
    E --> J[Re-evaluate upon real change]
    I --> J
```

This diagram illustrates decision thinking, not a mandate to hold a meeting for every local variable. For small edits, answer these questions during review. For wide-impact API or data changes, record the decision and compatibility plan.

## 12. Scenario Exercises

### Exercise 1 — An Over-Engineered Rule

A team only needs to check order subtotal for free shipping. A pull request adds 6 classes, 3 interfaces, and a factory; there is no requirement yet to support other carriers. Propose a minimal structure, identify edge cases to handle explicitly (negative amounts, exact threshold, currency), and explain why a factory is unnecessary right now.

### Exercise 2 — Should Two Similar Snippets Be Merged?

VIP discount calculation and refund calculation both multiply an amount by 0.9. However, discounts vary by campaign, whereas refunds follow signed contract terms. Distinguish syntactic duplication from rule duplication, then list evidence needed before building a shared engine.

### Exercise 3 — When Is an Interface Worth It?

A service currently calls only payment provider A. An approved roadmap requires adding B next quarter, and both differ in error codes and reconciliation. Identify the boundary to separate, unified domain result types, tests that must run for both A and B, and details to keep inside adapters.

### Exercise 4 — KISS and Reliability

Someone proposes dropping the idempotency key from the order API because "there is only one pay button." Explain duplicate paths caused by network timeouts, handling indeterminate results, and why these safeguards can be current quality requirements.

### Exercise 5 — Picking Abstraction Level After Real Change

Initially shipping fee had one flat rate and free threshold. Now the team has `STANDARD` and `EXPRESS` modes with different fees. Write a decision table, choose between `switch` and strategy, and state which condition would make you reverse that decision later.

### Exercise 6 — Reviewing Abstractions

A module has `AbstractBaseManager<T>`, `GenericProcessor<T>`, and `ProcessorRegistry`, yet each is used by only one class. Describe how to trace actual intent, distinguish abstractions kept for public API compatibility from removable ones, and write tests before simplifying structure.

Each exercise should be answered in three parts: **confirmed requirements**, **proposed structure and contracts**, and **verification evidence alongside remaining risks**.

## 13. Key Takeaways

- **KISS** calls for the simplest design that still meets contracts, quality constraints, and operational conditions; line count alone is insufficient.
- **YAGNI** prevents building speculative capabilities or extension mechanisms without evidence. It never excuses skipping validation, security, consistency, or recovery currently needed.
- **Every abstraction layer has a price**: extra concepts, contracts, indirection, and testing duties. Add one only for an explainable benefit.
- **Syntactic duplication is not necessarily business duplication**. Consolidate truly shared rules; keep concepts with different reasons to change separate.
- **Interfaces pay off when guarding real boundaries**, isolating volatile dependencies, or supporting active variants. Not every class needs an interface.
- **Design can evolve**: start from real requirements, guard behavior with tests, extract abstractions when evidence appears, and keep evaluating after changes.

A sound choice helps the next developer answer three questions quickly: **what does this code do, which concepts must I know to change it, and why does each boundary exist?** When answers are clear, code has a strong chance of being understandable, reliable, and flexible enough to evolve with real needs.
