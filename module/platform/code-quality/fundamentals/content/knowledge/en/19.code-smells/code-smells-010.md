# Speculative Generality and Components Without a Real Need

A developer may add `PaymentProviderFactory`, `AbstractPricingEngine`, multiple strategy interfaces, and a plugin-registration mechanism even though the product currently has only **one** way to calculate prices. The intention is usually good: "prepare to extend later." Yet if that future remains unconfirmed, the new classes can force a small change through many files, contracts, and configuration steps without delivering real value.

This code smell is commonly called **Speculative Generality** — abstracting or generalizing based on **anticipated** scenarios rather than real needs. It goes hand in hand with "just in case" components: interfaces with a single implementation serving no boundary role, unused parameters, empty subclasses, uncalled hooks, or unused extension mechanisms.

This lesson belongs to the **Code Smells** chapter of **CODE_QUALITY_FUNDAMENTALS**. Per module goals, quality code must be **reliable, understandable, and easy to change**. Here the objective is not eliminating every abstraction, but learning to recognize **the cost of unnecessary flexibility**, gather evidence for a useful boundary, and simplify designs without losing the ability to change when a real need arrives.

## 1. A Code Smell Does Not Mean a Certain Bug

A **code smell** is a sign in code structure prompting the team to inspect closer. It **does not prove** the program calculates wrongly, runs slowly, or has a security vulnerability.

With speculative generality, the question is not "is there an interface or not?" but:

> Is this abstraction solving a **real, verified need**, or merely forcing maintainers to carry an unused possibility?

An interface with one implementation can still be justified if it marks an I/O boundary, is a stable public contract, supports dependency inversion, or isolates external systems in tests. Conversely, a system with three implementations can still be over-abstracted wrongly if they lack shared semantics or are forced to share an overly broad interface.

These assessments are distinct:

- **The program runs correctly right now:** current correctness may be fine.
- **The design has a code smell:** comprehension, modification, or testing costs are disproportionate.
- **The design must be refactored immediately:** conclude this only when the change's benefit outweighs risk and cost in real context.

Do not turn an architectural signal into laws like "ban interfaces", "ban inheritance", or "a class may exist only when there are two implementations".

## 2. Why Do Developers Frequently Over-Generalize Too Early?

Several common reasons:

1. **Predicting requirements:** "sooner or later there will be multiple providers", "there will definitely be more formats".
2. **Mechanical design-pattern application:** using Strategy, Abstract Factory, Template Method, or plugin registries simply because you learned the pattern.
3. **Overbroad reading of Open/Closed:** assuming every piece of code must be extensible solely by adding classes without ever editing existing classes.
4. **Early fear of duplication:** merging two scenarios that only look syntactically alike into one generic framework.
5. **Testability at any cost:** creating interfaces and mocks even for pure functions easily tested directly.
6. **Transplanting large-system architecture to small tasks:** adding layers, DI registrations, and configuration to a feature that does not need them yet.
7. **Forgetting to clean up old structures:** an experiment was cancelled, yet its interface, flag, and compatibility branches remain.

These motives can come from a desire to improve quality. Yet **good intentions about extensibility** do not justify **the ongoing cost of maintaining unused extensibility**.

### 2.1. Distinguishing Related Concepts

| Concept | Description | Example |
| --- | --- | --- |
| **Valuable abstraction** | Hides a volatile detail or expresses a stable contract with real consumers | `ProductReader` separating business logic from the database |
| **Speculative Generality** | Prepares for variants lacking requirements or usage evidence | Factory picking policy by `channel` when only one policy exists |
| **Dead code** | Code no longer used within verified system scope | An experimental class never registered or called anymore |
| **Premature optimization** | Changes design for performance before knowing bottlenecks and workload | Caching every value despite no repeated reads |
| **Overengineering** | Solution has more components and machinery than needs justify | Building a plugin framework for one simple report |

These phenomena can appear together, yet differ in cause and response. An unneeded factory can be speculative generality even though it is invoked at runtime. An unused helper can be dead code that was once genuinely needed.

## 3. Recognition Signs in Java Code

| Sign | Common Example | Questions to Ask |
| --- | --- | --- |
| Interface with one implementation and one consumer | `IPriceCalculator` + `DefaultPriceCalculator` | Which boundary is the interface guarding, or is it just forwarding? |
| Abstract class with one subclass | `AbstractOrderProcessor` → `StandardOrderProcessor` | Is there real shared behavior requiring inheritance? |
| Unused parameters | `quote(order, channel, futureMode)` ignoring two parameters | Who supplies those values and when do they take effect? |
| Hook with only an empty default | `protected void beforeSave() {}` | Is there a required variant or actual hook user yet? |
| Factory always returning the same type | `PolicyFactory.create(...)` always creates `DefaultPolicy` | Which real object-creation need is the factory solving? |
| Flag for a non-existent feature | `enableAdvancedRouting` changes no behavior | Does the flag have a rollout schedule, owner, and tests? |
| Config class with "for future use" fields | `supportsMultiTenantMode` without multi-tenancy | Does any current contract need this field? |
| Generic framework used for one case | `RuleRegistry`, `HandlerProvider` for one rule | Does the registry reduce real editing effort? |
| Forwarding-only wrappers | `Facade` → `Manager` → `Service` → `Processor` | Does each layer hold an independent responsibility? |
| Meaningless type parameters | `BaseController<T, U, V>` only uses `T` | Does the generic add type safety or real reuse? |
| Experimental code still bundled in production | `LegacyExperimentalStrategy` never selected | Are there dynamic call paths or compatibility constraints to keep? |

**No single sign is enough to conclude on its own.** Before deleting, verify usage locations, public contracts, dynamic registrations, configuration, and approved upcoming requirements.

### 3.1. Complexity Does Not Live Only in Line Count

A one-line method:

~~~java
return policyRegistry.resolve(context).apply(order, options);
~~~

can look simple yet forces readers to hunt down:

- Where `context` is constructed.
- Which policies are registered in the registry.
- Whether policy selection depends on configuration.
- How many flags `options` has, and which flags actually do anything.
- Which implementation holds exceptions, side effects, and state.

The method's Cognitive Complexity score may be low, yet **navigation cost** and **the knowledge scope needed to understand it** remain high. Lowering a single file's metric by pushing logic across many layers is not automatically an improvement.

## 4. The Real Cost of Unneeded Flexibility

An abstraction introduces a **contract**. Once present, maintainers must wonder how many implementations exist, whether it is invoked dynamically, whether compatibility must be kept, and where edits belong.

| Cost Category | Manifestation |
| --- | --- |
| **Comprehension** | Must trace many layers to see how business logic runs |
| **Modification** | Fixing one small rule may require updating interface, factory, registry, and config |
| **Testing** | Tests must construct unneeded mocks, DI configurations, or fakes |
| **Contract maintenance** | Old signatures must stay because multiple classes implement them, even if headed the wrong way |
| **Dependencies** | Increases number of types, packages, and import directions to understand |
| **Configuration risk** | Misnamed registry keys, unregistered providers, or ambiguous selection order |
| **Review and onboarding** | Newcomers cannot tell which layer is where real edits belong |
| **Opportunity cost** | Time spent building speculative machinery could go toward tests, error handling, or real requirements |

Yet removing an abstraction also has a cost if multiple consumers depend on its contract. Weigh **ongoing maintenance cost** against **safe simplification cost**, rather than deleting merely to lower class count.

## 5. Walkthrough Example: A System with Only One Discount Rule

Suppose a system currently has confirmed requirements:

- An order has `orderId` and non-negative integer VND `subtotalVnd`.
- VIP customers get **10%** off when subtotal is **500,000 VND** or more.
- Non-VIP customers get no discount under this rule.
- Discount rounds down to whole VND via integer division.
- Amount due equals subtotal minus discount.
- There is no sales-channel policy requirement yet; the product currently uses **one** pricing rule.

This is an **illustrative specification for the lesson**, not a universal policy across projects.

### 5.1. Input and Output Data Model

Example using Java 17:

~~~java
record PurchaseOrder(String orderId,
                     long subtotalVnd,
                     boolean vip) {
    PurchaseOrder {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                    "orderId must not be blank");
        }
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }
    }
}

record PriceQuote(String orderId,
                  long subtotalVnd,
                  long discountVnd,
                  long amountDueVnd) {}
~~~

Field names explicitly indicate VND units. `PurchaseOrder` is a record with immutable fields; the example skips data sources to focus on computation structure. If multi-currency or complex rounding rules exist, a richer model than `long` is needed.

### 5.2. Speculative Design Before Variants Exist

Anticipating "there will be multiple policies per sales channel", a developer adds:

~~~java
interface DiscountStrategy {
    long discountVnd(PurchaseOrder order);
}

final class DefaultDiscountStrategy
        implements DiscountStrategy {

    @Override
    public long discountVnd(PurchaseOrder order) {
        if (order.vip() && order.subtotalVnd() >= 500_000L) {
            return order.subtotalVnd() / 10L;
        }
        return 0L;
    }
}

interface DiscountStrategyFactory {
    DiscountStrategy forChannel(String channel);
}

final class DefaultDiscountStrategyFactory
        implements DiscountStrategyFactory {

    private final DiscountStrategy defaultStrategy =
            new DefaultDiscountStrategy();

    @Override
    public DiscountStrategy forChannel(String channel) {
        // No channel-specific policy exists yet.
        return defaultStrategy;
    }
}

final class PricingFacade {
    private final DiscountStrategyFactory factory;

    PricingFacade(DiscountStrategyFactory factory) {
        this.factory = factory;
    }

    PriceQuote quote(PurchaseOrder order, String channel) {
        long discount = factory.forChannel(channel)
                .discountVnd(order);

        long due = Math.subtractExact(
                order.subtotalVnd(), discount);

        return new PriceQuote(
                order.orderId(),
                order.subtotalVnd(),
                discount,
                due);
    }
}
~~~

This is **code that works along one execution path**, yet its structure pays for a future that has not arrived:

- `channel` is an API parameter yet **has no effect on the outcome**.
- `DefaultDiscountStrategyFactory` always returns one implementation.
- `DiscountStrategyFactory` hides no real variant selection yet.
- Tests must build a factory or mock interfaces before verifying a simple calculation.
- Readers may mistakenly believe **two channels are priced differently** when no such policy exists.

Even worse, **an unused parameter is a contract risk**: callers might assume passing `"partner"` activates a dedicated policy. Actual behavior matches `"web"`, creating misunderstandings when the product grows.

Because there is no requirement yet to pick policies by channel, an interface and factory do not currently deliver benefits matching their cost.

### 5.3. Simple Design Meeting Current Requirements

~~~java
import java.util.Objects;

final class PricingService {
    PriceQuote quote(PurchaseOrder order) {
        Objects.requireNonNull(order, "order");

        long discountVnd = 0L;
        if (order.vip() && order.subtotalVnd() >= 500_000L) {
            discountVnd = order.subtotalVnd() / 10L;
        }

        long amountDueVnd = Math.subtractExact(
                order.subtotalVnd(), discountVnd);

        return new PriceQuote(
                order.orderId(),
                order.subtotalVnd(),
                discountVnd,
                amountDueVnd);
    }
}
~~~

Compared to the previous design, this approach:

- Expresses the policy right where readers expect to find it.
- Does not accept `channel` before it has meaning.
- Needs no registry or factory for a single rule.
- Keeps pricing logic free of framework or I/O dependencies.
- Retains the ability to write unit tests with plain data.
- Allows future policy changes via a fresh decision grounded in real requirements.

**Simplicity does not mean cramming everything into one long function.** If a policy already has complex conditions, extract functions or types matching current domain concepts, such as `VipDiscountPolicy`, without immediately building a whole plugin system.

### 5.4. Testing After Simplification

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PricingServiceTest {
    private final PricingService pricing = new PricingService();

    @Test
    void discountsVipAtExactThreshold() {
        PriceQuote quote = pricing.quote(
                new PurchaseOrder("O-01", 500_000L, true));

        assertEquals(50_000L, quote.discountVnd());
        assertEquals(450_000L, quote.amountDueVnd());
    }

    @Test
    void doesNotDiscountVipBelowThreshold() {
        PriceQuote quote = pricing.quote(
                new PurchaseOrder("O-02", 499_999L, true));

        assertEquals(0L, quote.discountVnd());
        assertEquals(499_999L, quote.amountDueVnd());
    }

    @Test
    void doesNotDiscountNonVip() {
        PriceQuote quote = pricing.quote(
                new PurchaseOrder("O-03", 800_000L, false));

        assertEquals(0L, quote.discountVnd());
        assertEquals(800_000L, quote.amountDueVnd());
    }

    @Test
    void roundsDiscountDownToWholeVnd() {
        PriceQuote quote = pricing.quote(
                new PurchaseOrder("O-04", 500_009L, true));

        assertEquals(50_000L, quote.discountVnd());
        assertEquals(450_009L, quote.amountDueVnd());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> new PurchaseOrder("O-05", -1L, true));
    }
}
~~~

These tests guard **required behavior**, rather than locking tests to which factory must exist or how many times a strategy was called. If the structure is refactored again later, the tests remain useful as long as the business contract stays unchanged.

When removing old layers in a real application, check **public APIs, dependency injection, serialization configs, reflection, and cross-module callers**. This example only illustrates domain core logic; never assume every real system can delete an interface without a compatibility plan.

## 6. What Happens When Real Variants Arrive?

Suppose the product later **approves** two distinct policies:

- **DIRECT:** uses the previous 10% VIP rule from 500,000 VND.
- **PARTNER:** 5% discount for partner-processed orders, regardless of VIP flag.

This is a concrete requirement justifying revisiting design variation points.

### 6.1. Start with Explicit Branching If Clear

With just two simple cases, an `enum` and explicit `switch` can suffice:

~~~java
enum SalesChannel {
    DIRECT,
    PARTNER
}

final class DiscountRules {
    static long discountVnd(PurchaseOrder order,
                            SalesChannel channel) {
        if (order == null || channel == null) {
            throw new IllegalArgumentException("missing input");
        }

        return switch (channel) {
            case DIRECT ->
                    order.vip() && order.subtotalVnd() >= 500_000L
                            ? order.subtotalVnd() / 10L
                            : 0L;
            case PARTNER -> order.subtotalVnd() / 20L;
        };
    }
}
~~~

In Java 17, `switch expression` uses the syntax above. The key point is that **the PARTNER branch now has real, testable behavior**. It is no longer a parameter "for the future".

Strategy is not mandatory the instant two enum values exist. If all policies are simple, change together, and appear in one place, direct branching can be easier to understand.

### 6.2. When Do Strategy or a Dedicated Contract Bring Value?

An abstraction like `DiscountPolicy` fits when:

- Real policies have **different algorithms or dependencies**.
- Multiple use cases need to select policies from a managed list.
- Each policy is owned, released, or tested under independent responsibility.
- Policies must be swapped at runtime via validated configuration.
- The contract is stable while implementations genuinely change independently.
- Adding a new policy routinely forces editing the same branch in many places.

Conceptual example:

~~~java
interface DiscountPolicy {
    long discountVnd(PurchaseOrder order);
}

final class DirectDiscountPolicy implements DiscountPolicy {
    @Override
    public long discountVnd(PurchaseOrder order) {
        return order.vip() && order.subtotalVnd() >= 500_000L
                ? order.subtotalVnd() / 10L
                : 0L;
    }
}

final class PartnerDiscountPolicy implements DiscountPolicy {
    @Override
    public long discountVnd(PurchaseOrder order) {
        return order.subtotalVnd() / 20L;
    }
}
~~~

Here there are **two defined and actively used behaviors**. Yet choosing the implementation still needs a trusted source; do not take an enum or privilege straight from user input while skipping contract checks. Do not build a complex plugin registration system if selecting two policies via `switch` suffices.

**Key takeaway:** deferring abstraction does not mean resisting extension. It means **waiting until real variation appears so boundaries go in the right place**.

## 7. YAGNI and Design Principles Do Not Conflict with Simplicity

**YAGNI — You Aren't Gonna Need It** advises against implementing features or mechanisms solely on guesses about future use. It does not advise skipping confirmed requirements, skipping tests, or omitting basic boundaries for reliable systems.

### 7.1. YAGNI Does Not Mean "Write Sloppy Code and Fix Later"

Even with only one policy, the team still needs:

- Clear contracts for inputs and outputs.
- Guards for invalid data and boundary cases.
- Sensible responsibility division.
- Risk-proportionate test evidence.
- Management of I/O, security, transactions, and side effects where present.
- Names expressing business concepts.

YAGNI primarily addresses **unneeded variation machinery**, not baseline quality of current behavior.

### 7.2. Open/Closed Does Not Mean "Never Edit Existing Code"

The Open/Closed Principle is generally stated as components being extensible while limiting edits to stable contracts. That brings value once **variation points are clear**.

Applying it rigidly as "never modify an existing class" leads teams to create layers of abstraction and delegation for unconfirmed behaviors. In practice, editing an existing class protected by tests is not automatically bad design.

Ask: **what changes frequently and what stays stable?** Once evidence exists, place abstractions around that boundary. Beforehand, simple, editable code is usually safer than a framework built on wrong guesses.

### 7.3. Dependency Inversion Can Still Be Needed with One Implementation

Suppose a use case must read data from a database:

~~~java
interface ProductReader {
    Product loadBySku(String sku);
}

final class PriceQuoteUseCase {
    private final ProductReader products;

    PriceQuoteUseCase(ProductReader products) {
        this.products = products;
    }

    // Calculation needs no knowledge of specific JDBC or HTTP classes.
}
~~~

Even if `JdbcProductReader` is currently the sole implementation, the interface creates a **meaningful I/O boundary**: application logic avoids direct database-library dependencies, and tests can supply clean fakes.

Do not delete an interface solely for having "one implementation" if deleting it drags storage mechanics into business logic, raises test cost, or breaks module contracts. What matters is **the reason the boundary exists**, not counting implementations.

## 8. The Wrong Abstraction Can Be Worse Than a Little Duplication

When two new pieces of code appear, they may look alike while carrying different meanings.

Examples:

- Shipping fees and payment processing fees are both calculated as percentages in some cases.
- Two endpoints both accept a string ID, yet one is a SKU and the other is a user ID.
- Two rules both use a 500,000 VND threshold, yet are changed by separate business decisions.

Merging them into `GenericThresholdRule<T>` purely on syntactic similarity can produce a shared abstraction that later sprouts flags like `ignoreMinimum`, `useRoundingB`, `forPartner`, and special cases. Every variant drags along mutual coupling.

A small amount of **expression duplication** is sometimes cheaper than mixing two **distinct reasons to change**.

### 8.1. Signs You Should Extract an Abstraction

- Multiple snippets **express the same business rule**, so changing the rule requires updating all of them.
- Implementations share a **clear, stable common contract**.
- Extracting the abstraction enforces invariants in one place.
- Callers understand the abstraction's name without knowing internal exceptions.
- Evidence exists of repeated changes or missed-update bugs.

### 8.2. Signs You Should Keep Them Separate

- Similar only in syntax, differing in owner or reason to change.
- Merging requires adding multiple control flags.
- The shared contract increasingly uses generic types like `Object` or `Map<String, Object>` because cases diverge too much.
- Adding a new variant routinely forces editing the old abstraction and many implementations.
- Cases are tested against different business domains and rarely change together.

**There is no rigid "rule of three"** forcing abstraction once something repeats three times. Repetition count is a signal; **conceptual identity and change trends** matter more.

## 9. Where Do "Unneeded" Components Commonly Appear?

### 9.1. Unused Parameters and Flags

~~~java
long calculateFee(long subtotalVnd,
                  boolean enableFuturePricing) {
    // Flag does not participate in calculation.
    return subtotalVnd >= 500_000L ? 0L : 30_000L;
}
~~~

Callers may mistakenly believe the flag changes pricing behavior. For unpublished internal APIs, remove the parameter and update callers. For public APIs, assess compatibility and deprecation schedules rather than breaking signatures arbitrarily.

If a flag represents an explicitly scheduled feature with state-based tests, that may be phased rollout rather than speculative generality. Document activation timing and cleanup criteria.

### 9.2. Empty Hooks and Empty Subclasses

~~~java
abstract class BaseBatchProcessor {
    void run() {
        beforeProcess();
        process();
        afterProcess();
    }

    protected void beforeProcess() {}
    protected void afterProcess() {}
    protected abstract void process();
}
~~~

The Template Method pattern makes sense when steps are genuinely customized. Yet if the entire system has one subclass, both hooks are empty, and no external consumer extends it, readers are forced to trace an imaginary lifecycle.

When simplifying, keep **actual processing steps** in an explicit class. Do not delete hooks without checking frameworks, library subclassing, or public extension points.

### 9.3. Multi-Layered Repositories and Managers

A pattern might look like:

~~~text
ReportController
    → ReportFacade
    → ReportManager
    → ReportProcessor
    → ReportService
    → ReportRepository
~~~

Layers add value when each handles a distinct responsibility: validation, transaction coordination, business rules, data persistence. Yet if `Facade`, `Manager`, and `Processor` merely pass the exact same arguments down the chain, ask whether layers can be trimmed while preserving boundaries.

**Names like "Manager" or "Service" are not problems by themselves.** Cost comes from classes lacking independent contracts and reasons to change.

### 9.4. Registries, Plugins, and "Future Providers"

A real plugin system typically needs:

- Multiple independent providers.
- Ability to install/remove plugins without modifying the core.
- Versioning and contract compatibility.
- Clear authorization, configuration, and failure policies.
- Per-plugin testing and fault isolation.

If there is currently one report flow with no dynamic provider loading requirement, a registry may merely add config errors, startup steps, and extra places to search.

### 9.5. Generic Frameworks for One Use Case

A simple CSV import task does not necessarily need `AbstractImporter<TInput, TState, TConfig, TOutput>` with multiple lifecycle extension points. Start with a responsibility-clear pipeline separating parser, validation, and writer if each genuinely has a contract to protect.

When JSON, XML, or a new source arrives, you will have **two real cases** to discern shared parts from differences, rather than guessing what they might look like.

## 10. Distinguishing "Not Needed Yet" From Required Extensibility

Some contexts genuinely require preparing contracts before multiple implementations appear in the same repository:

| Context | Why Abstraction May Be Needed Now | Evidence to Expect |
| --- | --- | --- |
| **Public SDK or extension API** | External users can write implementations absent from internal code | Public contracts, compatibility policy, extension docs |
| **Third-party plugins** | Components loaded or deployed independently | Registration mechanism, versioning, compatibility tests |
| **Infrastructure boundaries** | Domain must stay decoupled from DB, network, clock, or ID sources | Architecture, tests using fakes, swap requirements |
| **Approved feature rollout** | Two behaviors must coexist during transition | Rollout plan, flags, old-branch removal date |
| **Multiple real tenants/policies** | Confirmed differences requiring strict isolation | Specs, per-variant tests, policy-selection contracts |
| **Long-term data compatibility** | Multiple schema or event versions must stay supported | Consumers, migration schedule, deprecation plan |

Saying only "maybe we'll need it later" without **users, contracts, rollout schedules, or real constraints** is weak justification.

At the same time, **seeing zero callers in the repository** does not prove there are no users. Public SDKs, reflection, DI configs, `ServiceLoader`, serialization, external scripts, and partner integrations can use components through paths invisible to static search.

## 11. How to Verify a Component Is Genuinely Unneeded

Before deleting a class, interface, parameter, or hook, check in stages:

1. **Find static references:** imports, method calls, `implements`, `extends`, and instantiations.
2. **Check wiring and configuration:** DI containers, bean names, `ServiceLoader`, registries, and system configuration files.
3. **Check public contracts:** APIs consumed outside the module, published libraries, serialization schemas, extension interfaces.
4. **Check runtime usage:** is telemetry reliable, are there seasonal paths, flags, or infrequent jobs?
5. **Check real requirements:** approved issues, scheduled features, compatibility duties, or partner commitments.
6. **Check tests:** do tests guard an actively used variant, or only test speculative possibilities?
7. **Record evidence and assumptions:** why deletion or merging is believed safe; what remains unverified.

An IDE report of "0 usages" is a **clue**, not absolute proof. With reflection and external bindings, coordinate with API owners and run integration tests.

### 11.1. Cases Safe to Simplify Immediately

- Internal class with no dynamic bindings.
- No external users or public contracts.
- No committed variant requirements.
- Existing tests protecting simple behavior can remain intact.
- Small, easily reversible, low-risk structural change.

### 11.2. Cases Requiring a Migration Path

- Published public API or plugin interface.
- Multiple applications sharing a library.
- Data already serialized using old types or fields.
- Feature flag transitioning users between two execution paths.
- Background processes/runtime configs referencing a rarely called class.

In such cases, **mark deprecated**, measure usage within permitted scope, support temporary compatibility, and remove in an appropriate release. An unnecessary abstraction in a clean-slate design does not justify breaking deployed contracts today.

## 12. Safe Refactoring From Speculative Structure to Minimal Design

### Step 1 — Restate Current Requirements

State clearly which cases the system currently supports, inputs, outputs, side effects, errors, and confirmed variants. Example: "Currently there is one pricing policy; `channel` does not affect calculation."

If future channels remain debated, capture that under **assumptions to revisit**, rather than pretending it is a live feature.

### Step 2 — Diagram Call Flow and Dependency Direction

~~~mermaid
flowchart TD
    A[Caller] --> B[PricingFacade]
    B --> C[DiscountStrategyFactory]
    C --> D[DefaultDiscountStrategy]
    D --> E[Current discount rule]
    A -. Simplified .-> F[PricingService]
    F --> E
~~~

The diagram highlights **navigation paths to understand behavior**. Confirm whether each layer holds a real responsibility or merely forwards calls.

### Step 3 — Protect Behavior Before Deleting

Write or strengthen tests for:

- Normal values.
- Business boundary conditions.
- Invalid inputs.
- Exceptions or error states.
- Key side effects and preserved ordering.
- Caller contracts if used outside the module.

For structural changes, write tests against observable behavior. Do not let tests require a factory class to exist unless that class is part of a public contract.

### Step 4 — Collapse Layers Lacking Independent Responsibility

Move rules into a clearly named component; drop unused interfaces, factories, hooks, and parameters once verified safe. Keep boundaries for I/O, security, transactions, and authorization that actually carry real meaning.

Do not overhaul the entire system's architecture in one refactoring pass. Keep each step small and reviewable.

### Step 5 — Re-Run the Right Test Suites

- **Unit tests:** problem-domain behavior stays unchanged.
- **Integration/contract tests:** wiring, APIs, and adapters still work.
- **Compatibility tests:** public APIs, data formats, and key consumers remain unbroken.
- **Performance tests where warranted:** removing delegation rarely yields major speed gains; do not claim speedups without measuring.

### Step 6 — Check for Orphaned Wiring or Configurations

After deleting a factory, verify whether any configs or registrations still reference it. In DI-wired apps, a change that compiles cleanly can still fail wiring at startup.

### Step 7 — Document Conditions for Revisiting the Abstraction

Example:

> "Using `PricingService` directly because only one discount policy exists today. If at least two approved policies emerge with independent change lifecycles, evaluate extracting `DiscountPolicy` at the current boundary; do not introduce a registry until dynamic selection is needed."

This template does not turn "two policies" into a hard scientific law. It records **the trigger for revisiting design**, preventing repeating the same debate from scratch months later.

## 13. Testing: Avoid Locking Tests to Unneeded Abstractions

A fragile test might check:

~~~java
// Conceptual example: testing structural details instead of outcomes.
verify(factory).forChannel("web");
verify(strategy).discountVnd(order);
~~~

Those calls may hold in the old design yet prove nothing about **amount due**. Once two layers are merged, the test breaks even though user-facing behavior did not change.

Instead, for pure calculation cores, prefer:

~~~java
PriceQuote quote = new PricingService().quote(
        new PurchaseOrder("O-01", 500_000L, true));

assertEquals(50_000L, quote.discountVnd());
assertEquals(450_000L, quote.amountDueVnd());
~~~

For a use case that genuinely calls external systems, verifying interactions makes sense **when that is the contract**: e.g., recording one transaction or skipping notifications if pricing fails.

**Not every interaction test is wrong.** The issue is locking down **implementation details carrying no business value**, making teams afraid to simplify structure.

### 13.1. Class Count Is Not a Quality Metric

A system with one well-tested `PricingService` is not inherently worse than one with six classes and many mocks. Conversely, a single class mixing pricing, SQL, emails, and retries can be harder to maintain than a multi-class design with clear responsibilities.

Measure and review by **correct behavior, change scope, clarity of responsibilities, and test isolation**, rather than counting classes in one absolute direction.

## 14. Choosing Abstraction Level by Real Cost of Change

Picture two options:

- **Simple today:** fast to build and understand, fewer types and configs; when new requirements arrive, refactoring may be needed.
- **Generalized upfront:** higher design and test cost now, potentially easier to extend **if predictions prove right**; if predictions miss, pays unnecessary overhead long-term.

A conceptual model:

~~~text
Expected total cost =
    current implementation cost
  + comprehension and maintenance cost
  + modification cost when real requirements arrive
  + error and verification cost
~~~

This model is **not an exact monetary formula**. It highlights what gets overlooked when asking only "will adding a class later be easy?".

| Question | Minimal Design | Pre-Generalized Design |
| --- | --- | --- |
| Supports current requirements | Usually direct | May require many classes to reach the same output |
| Cost to understand main flow | Usually low | Rises with multiple selection/registration layers |
| When variants do not materialize | Less code to maintain | Must maintain unused hooks/contracts |
| When variants match predictions | Needs refactoring to extract | Can reuse existing extension points |
| When variants differ sharply from guesses | Redesign based on real needs | May have to tear out the wrong abstraction first |
| Testability | Good if boundaries and data are clear | Good if abstraction mirrors real contracts; worse if mocks dominate |

Because the future is uncertain, **deferring costly decisions until better information arrives** is often a risk-reduction strategy. Yet hard-to-reverse decisions — such as public APIs, deployed data schemas, or partner plugin hooks — warrant early design investment grounded in committed contracts.

## 15. Four Comparison Scenarios to Avoid Mechanical YAGNI

### 15.1. Service with One Pure Calculation

**Context:** an internal report computes a score from a few inputs, no I/O inside the math, no variants.

**Assessment:** building interfaces, factories, and registries just to test a pure function is usually unnecessary. One clearly named class or function and unit tests suffice.

### 15.2. One Database Implementation for a Core Use Case

**Context:** checkout needs to read orders from a database in a long-lived system. One JDBC adapter exists today.

**Assessment:** a narrow `OrderRepository` at the application boundary can be highly valuable even with one implementation, because it isolates I/O, eases rule testing, and decouples from JDBC details. This is not necessarily speculative generality.

### 15.3. Public API Providing Third-Party Extension Points

**Context:** the product ships an SDK where customers write independent plugins outside your repository.

**Assessment:** internal implementation count does not reflect real users. Preserve published contracts, compatibility checks, versioning, and deprecation workflows. Do not delete merely because the IDE says "one implementation".

### 15.4. Approved Feature Rolling Out in Phases

**Context:** the app must support two fee calculations during a transition period, with feature flags, tests, and a scheduled retirement date for the old path.

**Assessment:** supporting two behaviors is a real transitional need, not speculation. Track **the removal date for the old branch** so both paths do not linger permanently after rollout finishes.

## 16. When Not to Refactor Immediately

A code smell may be confirmed yet still not top priority if:

- The component rarely changes, sits off critical risk paths, and does not impede testing.
- Refactoring would break a public API with active users.
- The team is handling a critical incident; major structural edits add risk right now.
- Regression tests needed to guard behavior are missing.
- Data on dynamic usage or compatibility is insufficient.
- Simplification cost exceeds expected benefit in the current phase.

In such cases, **record conditional design debt**:

- Where the smell lives and what cost it incurs.
- Why it is not fixed immediately.
- What kind of change would make it urgent.
- What tests or usage data are needed prior to refactoring.
- Who owns the decision when conditions shift.

This is responsible prioritization, not denying the problem exists.

## 17. Template for Recording Decisions to Keep or Remove an Abstraction

A short note can be used:

~~~markdown
### DESIGN-010 — <name of abstraction or extension mechanism>

Scope:
- Modules / features / contracts involved:

Current need:
- Active use cases:
- Users or systems consuming the contract:
- Confirmed variants, not merely predicted ones:

Assumptions and evidence:
- Why the abstraction was created:
- Static call sites, runtime config, and public APIs:
- Tests and docs relying on it:

Cost:
- Extra layers, dependencies, and config:
- Friction in review, testing, or modification:
- Risk if simplified:

Decision:
- Keep / simplify / deprecate / investigate further:
- Behavior and compatibility to protect:
- Approver / owner:

Revisit conditions:
- When a specific business variant arrives:
- When the old API has no remaining consumers:
- When the structure causes measurable bugs or change cost:
~~~

This template is for decisions with lasting impact or likely debate. Not every small helper needs formal paperwork. The aim is **preserving rationale**, preventing future maintainers from resurrecting unnecessary machinery thinking it served a real requirement.

## 18. Common Misconceptions

**"An interface with one implementation is always a code smell."** No. I/O boundaries, public contracts, plugins, and dependency inversion can justify an interface even when only one implementation sits in the repo.

**"YAGNI means never designing anything ahead."** No. Current security, data, testability, compatibility, and responsibility boundaries still require proper design.

**"Following SOLID requires Strategy and Factory for every business rule."** No. Design patterns are tools for specific problems; using them without need increases dependencies and reading cost.

**"Two similar places always need a base class."** Not necessarily. Two snippets can share syntax yet differ in reasons to change. Wrong abstractions create more coupling than keeping them separate.

**"There will be many types later, so designing generics now saves time."** No evidence yet. The future may diverge from predictions, and pre-built generic frameworks can make real extensions harder.

**"Removing a factory will definitely speed up performance."** Unfounded without measurement. The main gain in this example is simplifying responsibilities and tests; runtime speed may barely change.

**"Any class with zero usages is safe to delete."** No. Reflection, DI configuration, SPI, public SDKs, serialization, and external callers may not appear in ordinary search.

**"The abstraction already exists, so keeping it is harmless."** Not quite. It carries contracts, configuration, tests, and maintenance burden; when it serves no purpose, weigh the cost of keeping it.

**"Tests are green, so any layer can be removed without checking contracts."** Unit tests do not prove runtime wiring, external integrations, or public compatibility remain intact.

**"Simplifying means cramming everything into one class."** False. Dropping speculative variation machinery does not mean erasing necessary boundaries for databases, transactions, authorization, and business rules.

**"Not fixing a smell hasn't caused an incident yet, so the code must be fine."** No. Reading and modification costs affect quality too; watch closely once the area changes frequently or tests become hard to set up.

## 19. Applied Exercises

### Scenario A — A Factory That Never Picks Another Type

`InvoiceFormatterFactory.create("pdf")` currently always returns `TextFormatter`; only a text export use case exists, and PDF is unapproved. Tests mostly mock the factory.

**Question:** where are the speculative signs? How should improvement begin?

**Hint:** the format parameter and factory create the illusion of variants where none exist. Verify callers/public APIs; write tests on text output; simplify signature and internals if compatibility allows. When a real PDF requirement arrives, design the boundary from two known behaviors.

### Scenario B — Single-Implementation Repository Interface

`OrderUseCase` depends on `OrderRepository`, whose real implementation uses JDBC. Unit tests use fakes to test ordering policy; integration tests verify DB mappings.

**Question:** should the interface be deleted just because there is one real implementation?

**Hint:** not necessarily. The interface hides I/O details and protects testability — a boundary yielding real present benefit. Evaluate contract quality and responsibilities rather than implementation count.

### Scenario C — Two Similar Functions from Different Domains

One function calculates shipping fees and another calculates cancellation fees, both using percentages. The team plans to merge them into `GenericFeeCalculator` with several boolean flags.

**Question:** what must be checked before extracting the abstraction?

**Hint:** do both fees share the same reason to change, rounding rules, conditions, and business owner? If not, keeping them separate may be better. Share only what **genuinely shares meaning**, not merely similar-looking formulas.

### Scenario D — Empty Hook in a Public Library

A library lets partners extend `BaseImporter` and override `beforeImport`. Inside the repository there is only one subclass and an empty default hook.

**Question:** is there enough basis to delete the hook?

**Hint:** not yet. Check public contracts, partner usage, versioning, and deprecation policies. An empty default hook may be part of a public extension API used outside the repository.

### Scenario E — Feature Flag Finished Rolling Out

Six months ago, the team added `newCheckoutEnabled` to gradually migrate users. Today 100% of traffic uses the new path, yet the old path remains "just in case we need to roll back".

**Question:** is this a real need or an emerging code smell?

**Hint:** during rollout, both branches were a real need. Once complete, verify rollback feasibility, data state, and release policy. If the old path is no longer needed, plan test-backed removal; keeping a dead branch permanently raises change cost.

### Scenario F — Simple Class Loaded with External Dependencies

A class calculates fees while calling JDBC and HTTP directly. The team plans to delete two adapter interfaces to "cut down class count" under YAGNI.

**Question:** is that an appropriate way to reduce speculative generality?

**Hint:** probably not. I/O boundaries keep domain logic independent, simplify testing, and isolate external failures. YAGNI does not demand dismantling abstractions solving real current problems.

### Scenario G — Possible New Market Without a Contract Yet

Product mentions "maybe" expanding into a new market with different tax rules. An engineer wants to build a generic plugin tax engine right now before tax laws, scope, and launch dates exist.

**Question:** what is the lower-risk option?

**Hint:** keep current tax policy clear and tested; record assumptions, limits, and revisit triggers. When the new market requirement arrives, use concrete contracts to identify variants and boundaries. Do not build a plugin around an unknown tax model.

## 20. Checklist When Reviewing Speculative Generality

- **Real need:** which existing or committed use case does the abstraction serve?
- **Consumers:** who invokes the interface/hook/registry, including outside the repository?
- **Variants:** which actual implementations and behaviors exist today?
- **Meaning:** does the shared contract reflect one business concept or merely similar syntax?
- **Cost:** how many layers must readers traverse to understand one behavior?
- **Boundary:** does the abstraction protect I/O, public APIs, security, or key dependencies?
- **Parameters and flags:** are there parameters, branches, or hooks having no effect on current requirements?
- **Correctness:** are input, output, and boundary tests in place before refactoring?
- **Compatibility:** could reflection, DI, serialization, SDKs, or external consumers break?
- **Smallest step:** is removing a forwarding layer enough improvement instead of rewriting everything?
- **Future change:** is there a clear event or data signal for revisiting the decision?
- **Result:** after simplification, is code easier to understand, test, and edit while honoring contracts?

**Speculative Generality** reminds us that extensibility always carries a cost. Good design does not predict every conceivable variant; it **clearly meets current needs, protects boundaries that already have a reason to exist, and stays flexible enough to evolve when new evidence arrives**. In **CODE_QUALITY_FUNDAMENTALS**, eliminating unnecessary "just in case" machinery makes code **more reliable via fewer misconfigurable paths, easier to understand via direct responsibilities, and easier to change by avoiding lock-in to unverified future guesses**.
