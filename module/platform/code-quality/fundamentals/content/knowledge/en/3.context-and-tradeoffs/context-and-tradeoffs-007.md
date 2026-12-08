# Trading Off Simplicity Against Extensibility

A design that is easy to understand today can become hard to modify when requirements change continuously. Conversely, a design with many interfaces, abstraction layers, and configuration mechanisms can accommodate new functionality yet make a small requirement take a long time to implement. Therefore, **source code quality does not mean having the fewest classes or the most extension points**. A good design must fit the changes that are genuinely likely to happen.

Within *Code Quality Fundamentals*, this trade-off relates directly to three goals: **reliable** code (changes do not break existing behavior), **understandable** code (readers can locate rules and execution flows), and **changeable** code (the cost of adding new requirements stays within a reasonable range).

After this lesson, you can:

- Distinguish helpful simplicity from oversimplification, as well as justified flexibility from speculative abstraction.
- Recognize when to keep a direct conditional branch and when to create an extension point.
- Evaluate the costs of both options across concrete change scenarios.
- Choose designs that can evolve incrementally and are protected by tests.

## 1. Understanding Both Sides of the Trade-Off

### How Does Simplicity Help Code Quality?

A simple solution typically has fewer concepts to remember, fewer data paths, fewer dependencies, and fewer places to edit for a small change. For instance, a method with two clearly named conditional branches is sometimes easier to understand and safer than a system of multiple interfaces, factories, and registries.

Yet **simple does not mean cramming everything into one method**. A long function that calculates prices, accesses a database, sends emails, and catches errors may have few classes yet be very hard to test. The simplicity to aim for is simplicity of the *mental model*: maintainers know where rules live, which steps data passes through, and what consequences a change will have.

### What Is Extensibility?

Flexibility/extensibility is the ability to accommodate **identified kinds of changes** without modifying too many unrelated parts. Examples:

- Adding a new shipping fee calculation while keeping the order creation flow intact.
- Swapping a notification provider without modifying business rules.
- Allowing a development team to plug in an independent handler through an agreed contract.

No design is flexible against *every* change. An interface convenient for swapping a fee algorithm may not help when billing rules, data schemas, and operational workflows change together. Hence, the question to answer is: **“Along which dimension do we need to be easy to extend?”**

| Criterion | Prefer direct design | Prefer extension mechanism |
| --- | --- | --- |
| How code is understood | Fewer classes and fewer indirections | Must understand contracts, selection logic, and component wiring |
| Initial cost | Usually lower | Usually higher due to designing and testing extension points |
| When adding a variant | May require editing conditional branches | Can add a new component within designed boundaries |
| Risk | Rules may bloat or be duplicated | Wrong abstraction increases coupling, configuration, and failure paths |
| Fits best when | Few requirements, fairly stable, small scope | Evidence shows variants will grow and change relatively independently |

**Flexibility has a cost today; its benefit only appears if the matching change occurs.** Conversely, lacking extension points can create heavy costs later when the same rule is scattered across many places.

## 2. Java Example: Starting from Clear Rules

Suppose a retail system currently has only two delivery modes:

- **STANDARD:** 25,000 VND fee; free if order value is 500,000 VND or higher.
- **EXPRESS:** flat 45,000 VND fee.

The rule is used in one place, both modes change on the same release cadence, and there is no requirement yet to integrate multiple carriers.

In this context, a readable implementation is:

```java
enum DeliveryMode {
    STANDARD, EXPRESS
}

record Order(long subtotalVnd) {}

final class ShippingFeeCalculator {
    long calculate(Order order, DeliveryMode mode) {
        if (order == null || mode == null || order.subtotalVnd() < 0) {
            throw new IllegalArgumentException("Invalid shipping input");
        }

        return switch (mode) {
            case STANDARD -> order.subtotalVnd() >= 500_000 ? 0 : 25_000;
            case EXPRESS -> 45_000;
        };
    }
}
```

The snippet above uses Java 17 syntax. Its advantage is that readers see the entire rule in one place. There is no dynamic configuration, no need to hunt down registered implementation classes, and no need to learn an abstract contract just to understand two formulas.

This is not poor design merely because it uses a `switch`. **A centralized, readable, and tested conditional branch does not automatically become a “code smell”.** Problems arise if multiple places branch on `DeliveryMode` to calculate fees, show estimates, pick carriers, and handle refunds; or if each mode develops many distinct rules and dependencies.

Cases worth testing include the 499,999/500,000 VND boundary, the flat fee for EXPRESS, negative values, and `null` inputs. These behavioral tests remain useful even if we change the internal structure later.

## 3. When Extension Starts Paying Off

Over time, real requirements arrive:

1. Each shipping carrier changes its fee rules independently on its own release schedule.
2. Some fee calculations require their own parameters or external services.
3. Changes keep touching an ever-growing `switch`, causing code integration conflicts.

This is **evidence of business variants that need to evolve independently**. We can extract the fee calculation rule into a small contract:

```java
import java.util.Map;

interface ShippingPolicy {
    long fee(Order order);
}

final class StandardShippingPolicy implements ShippingPolicy {
    @Override
    public long fee(Order order) {
        return order.subtotalVnd() >= 500_000 ? 0 : 25_000;
    }
}

final class ExpressShippingPolicy implements ShippingPolicy {
    @Override
    public long fee(Order order) {
        return 45_000;
    }
}

final class ShippingFeeService {
    private final Map<DeliveryMode, ShippingPolicy> policies;

    ShippingFeeService(Map<DeliveryMode, ShippingPolicy> policies) {
        this.policies = Map.copyOf(policies);
    }

    long calculate(Order order, DeliveryMode mode) {
        if (order == null || mode == null || order.subtotalVnd() < 0) {
            throw new IllegalArgumentException("Invalid shipping input");
        }

        ShippingPolicy policy = policies.get(mode);
        if (policy == null) {
            throw new IllegalArgumentException("Unsupported delivery mode: " + mode);
        }
        return policy.fee(order);
    }
}
```

The second example **reuses `Order` and `DeliveryMode` from the first version**; policies are registered when constructing `ShippingFeeService`. Callers only need to know `calculate(order, mode)`, while each rule can be tested and edited independently.

In return, we have more types, must build the registration `Map`, and must handle unregistered modes. Adding a new `DeliveryMode` still requires updating the enum and registration config: **Strategy does not automatically turn the system into a runtime-extensible plug-in platform**. If third parties need to install components without re-releasing the app, that is a larger problem involving identity, compatibility, security, and plug-in lifecycles.

Both versions can be good at different points in time. The key decision is **whether the added structural cost has been offset by real change savings**.

### Having Multiple Branches Does Not Automatically Call for Strategy

The number of `if` or `switch` branches is not enough to decide. Look at how changes occur:

| Observed situation | Reasonable approach |
| --- | --- |
| Two or three short, stable rules used in one place | Keep conditionals centralized with clear naming |
| One long calculation hard to read without many variants | Extract into small methods named after business concepts |
| Branches hold multiple independent algorithms changing often | Consider Strategy or components implementing a shared contract |
| Same branching duplicated across multiple layers | Centralize rules first before choosing an extension model |
| External parties must supply implementations without editing core code | Define extension API, contract versioning, registration, and error handling |

A simple method extraction often solves readability without needing an interface. Conversely, when rules change independently, a small contract can reduce the risk of accidentally breaking another rule.

## 4. Design for Points of Variation, Keep Stable Parts Understandable

Instead of trying to abstract the entire system, separate two kinds of responsibility:

- **Stable part:** invariants or flows that rarely change, such as validating order data, orchestrating fee requests, formatting results, and common error rules.
- **Varying part:** policies where new changes may emerge independently, such as fee formulas by delivery mode or carrier.

A good extension point has **narrow scope and clear business meaning**. The contract `ShippingPolicy.fee(Order)` describes what must be done. A vague contract like `Processor.execute(Object, Map<String, Object>)` appears usable everywhere, yet hides data types, constraints, and error handling. The ability to “do anything” on paper can undermine reliability.

When creating an extension point, answer these questions:

1. Which behaviors is a new component allowed to change, and which invariants must it **never** alter?
2. Are inputs, outputs, units of measurement, and error reporting clear?
3. Can each implementation be tested independently and against a shared contract test?
4. Will the system select implementations at compile time, initialization, or runtime?
5. When an implementation is invalid or fails, what result does the caller receive?

For instance, with shipping fees, a common rule may require non-negative output in VND. If policies arbitrarily return negative values or mix currency units, the interface exists yet the contract lacks rigor. The orchestrator or contract tests must guard those invariants.

## 5. Often-Overlooked Costs of Flexibility

An extensible design does more than add a few classes. It creates ongoing maintenance costs:

**Cognitive cost.** Readers must trace from call site to configuration, registry, factory, and actual implementation. If modifying one formula requires understanding multiple indirection layers, maintainability can drop.

**Testing cost.** Beyond testing business outcomes, you must verify service-type-to-implementation mapping, missing configuration handling, compatibility across implementations, and error rules.

**Contract change cost.** When many classes depend on a shared interface, changing a method signature or input semantics has wide impact. Public APIs or extension points used by other teams carry an especially high cost of change.

**Operational cost.** Dynamic configuration and plug-ins increase the chance of misconfiguration at startup, picking the wrong implementation, or failing to load components. You need observability into which implementation is active and why.

**Performance and system complexity cost.** An interface call in Java usually matters far less than code clarity. However, adding network calls, queues, separate processes, or distributed configuration solely to “extend later” can substantially increase latency and failure points.

On the flip side, an overly direct design also carries costs: editing branches in multiple places, wide-scope regression testing, and rising probability of inconsistent behavior across variants.

Therefore, compare the **total cost of creating, understanding, testing, and changing** across likely scenarios. Line count or class count is only a secondary signal.

## 6. Avoiding the Two Extremes

### Extreme 1: Simplifying Until Everything Is Tangled Together

For example, an `OrderService` class that calculates shipping fees, applies promotions, saves to the database, and sends notifications. Calling one class may feel convenient at first. Later, tweaking shipping fees easily disrupts database transactions or email flows; testing requires spinning up databases and external services.

The remedy is **separating genuinely distinct responsibilities**, naming clearly, and keeping sensible dependency boundaries. Separating responsibilities does not mean creating an interface for every class. A pure fee-calculation class can suffice to isolate business logic.

### Extreme 2: Abstracting Every Imaginable Possibility

For example, a system currently sends only one kind of email yet already builds `NotificationProviderFactory`, `ProviderPluginManager`, `MessageTransformationPipeline`, and multiple adapter layers for channels nobody has asked for. The system still runs, yet editing email content requires navigating a long chain of objects and config.

The remedy is keeping the flow simple and separating content creation from sending if they hold distinct responsibilities; create a multi-channel contract only when there is a requirement or credible evidence. This is the spirit of **YAGNI** (*You Aren't Gonna Need It*): do not pay upfront for capabilities with unproven value.

YAGNI **does not mean skipping basic structure**. Input validation, clear names, business tests, and isolating hard-to-test dependencies deliver value even before extension requests exist.

## 7. A Process for Choosing Design in Real Requirements

### Step 1: Identify What Is Certain Today

Write down how the feature must behave, inputs/outputs, and boundary cases. In the shipping example: STANDARD has a free threshold, EXPRESS has a flat fee, negative subtotals are rejected. These are requirements verifiable by tests.

### Step 2: Classify Future Changes by Evidence

Distinguish among:

- **Committed:** requirements on the roadmap with an owner and expected timeline.
- **Evidenced:** the system has already changed the same rule group multiple times or already has independent variants.
- **Purely speculative:** “someday we might need dozens of carriers”.

Designs can leave room for the first two groups, without trading away too much readability for the last group.

### Step 3: Simulate a Concrete Change

Instead of asking “which design scales best?”, try: “If we add weight-based shipping fees, which files need editing? What scope needs re-testing? Does it touch existing EXPRESS rules?”. Simulating two or three product-realistic changes usually reveals effective extension boundaries better than an abstract class diagram.

### Step 4: Choose the Least Complex Option That Covers Those Scenarios

You can evolve in stages:

```text
Short, centralized conditional
        |
        | Long rule or needs reuse
        v
Dedicated business method/class
        |
        | Multiple independent variants changing often
        v
Small contract + separate implementations
        |
        | Multiple teams/external parties must self-integrate
        v
Versioned extension API + registration/management mechanism
```

These are options, **not mandatory stages**. One system may stay stable for years at the first stage; another needs an extension API from day one because that is the product requirement.

### Step 5: Preserve Reversibility

For uncertain decisions, prefer changes that can be isolated. Keeping shipping calculation in one class and avoiding duplication across screens makes swapping `switch` for Strategy easier next time. A behavior-focused test suite gives evidence that refactoring did not alter outcomes.

The core principle is **deferring unnecessary complexity without deferring clear boundaries and testing**.

## 8. Signs It Is Time to Adjust Flexibility

Revisit the design when you observe one or more of these symptoms:

- Adding one variant requires editing the same conditional across multiple files.
- Development teams frequently collide when modifying the same branching block.
- A new branch brings its own dependencies or lifecycle, making shared handling hard to read.
- Every small change demands re-testing many unrelated features.
- Variant APIs or rules have stabilized enough to be described by a small contract.

At the same time, review for **over-abstraction** when a simple requirement requires edits across many interfaces, factories, and config files; when most interfaces have only one implementation with no replacement need; or when abstract names fail to convey business responsibility. Note that a single-implementation interface can still be reasonable at external service boundaries or for dependency control, so check context before deleting it.

There is no rigid threshold like “three branches means you must use Strategy”. Such numbers do not measure independence, change velocity, or risk per branch.

## 9. How to Refactor Safely from Direct Design to Extensible Design

Once change signals are clear enough, proceed in order:

1. **Lock down behavior with tests:** confirm results for all current options and boundary cases; specify error behavior explicitly.
2. **Centralize scattered logic:** if the same rule appears in multiple places, consolidate it into one business-named home first.
3. **Identify independently varying parts:** find actual differences between policies; keep unrelated details out of the contract.
4. **Extract each implementation:** move formulas out of `switch` into separate classes or functions, keeping equivalent outputs.
5. **Dispatch selection in one place:** register implementations, handle invalid selections, and enforce shared invariants.
6. **Re-run tests and remove the old path:** avoid keeping two active calculation mechanisms that can drift apart.

A successful refactor preserves externally visible behavior. If pricing rules or product requirements change at the same time, clearly separate behavioral changes from structural changes to make regression assessment easier.

## 10. Case Study Exercises

**Scenario A.** An internal application only exports CSV reports in one fixed format. Someone proposes building a `ReportExporterPlugin` system to “support any format later”.

*Hint:* First keep a single CSV exporter component with clear responsibility and output data tests. A plug-in API is not needed yet without evidence of multiple formats or independent teams. If PDF and Excel are needed later, design an export contract matching actual differences.

**Scenario B.** A payment system already integrates three gateways. Each gateway has its own authentication, timeouts, errors, and update schedules. One giant `switch` holds all API call details.

*Hint:* Consider a contract for payment operations and separate adapters per gateway. Standardize results, errors, and idempotency handling at the shared boundary; test each integration separately alongside contract tests. Swapping adapters avoids touching unrelated payment business flows.

**Scenario C.** A screen has three states: `LOADING`, `SUCCESS`, `ERROR`. The team wants to replace display conditions with a dynamically configurable rule engine.

*Hint:* Three simple, stable states typically suit explicit branching. A rule engine adds a configuration language, execution engine, and error handling without commensurate benefits.

For each scenario, try writing out a projected change, listing edit locations and test scope. That concrete comparison provides the basis for choosing.

## 11. Takeaways When Evaluating Design Quality

A reliable, understandable, and changeable design typically exhibits these traits:

- **Transparent current behavior:** newcomers can trace rules without wading through excessive indirection.
- **Extension points tied to real needs:** contracts represent clear business variants, not mere hypothetical possibilities.
- **Stable parts minimally disrupted:** changing one policy does not accidentally alter another.
- **Bounded, tested contracts:** inputs, outputs, and error-case handling are consistent.
- **Evolvable:** no reckless code duplication, clear responsibility boundaries, and behavior-protecting tests to refactor when needed.

Evaluate simplicity and flexibility by **change cost in context**, rather than personal preference for `if`, `switch`, interfaces, or design patterns. Today's right level of abstraction can be adjusted when the product, team, and pace of change evolve.
