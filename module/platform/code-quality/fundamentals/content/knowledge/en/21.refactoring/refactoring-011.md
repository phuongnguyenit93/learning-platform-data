# Evaluating the New Structure by Understandability and Modifiability

In the **Refactoring** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we focus on a crucial question after refactoring: **does the new structure genuinely help others understand the system and carry out subsequent changes more safely?**

The goal of **CODE_QUALITY_FUNDAMENTALS** is understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. A refactoring might shorten methods, lower static-tool warnings, and make class diagrams look balanced. Yet if maintainers must trace through pointless interfaces, edit three places for one rule, or cannot tell which tests protect behavior, the new structure is not necessarily better.

> **Evaluate refactoring by the tasks code must serve: can readers find the responsible spot, understand the contract, implement a real requirement change, and verify behavior more easily?**

This lesson moves from defining evaluation criteria, through Java before–after illustrations, to testing a hypothetical change scenario and making evidence-backed decisions. The focus is **the quality of the new structure**, not counting deleted lines.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **behavior-preserving refactoring** from **bug fixing** and **feature additions**.
2. Identify structural signals supporting **understandability**: clear responsibilities, named data, traceable control flow, explicit dependencies, and visible invariants.
3. Identify signals supporting **modifiability**: single right spot to edit, fewer sync points, contained impact, and verifiable checks.
4. Design a **representative change scenario** to compare before–after structures, rather than relying solely on static metrics.
5. Use Java/JUnit 5 examples to protect behavior when consolidating a duplicated business rule.
6. Distinguish genuinely reduced complexity from complexity merely **dispersed across extra classes or interfaces**.
7. Design observations around comprehension, location time, edit scope, and regression risk without overclaiming.
8. Write code review comments explaining **why a new structure is or is not better** using concrete behaviors and scenarios.

## 2. "Better" Must Be Defined Before Refactoring

*Refactoring* typically aims to improve **internal design while preserving observable behavior under the active contract**. Within that scope, renaming, extracting methods, or moving business rules should not arbitrarily change calculated amounts, exception conditions, or side effects.

A structural change is expected to improve one or several properties:

| Property | Evaluation Question | Evidence to Look For |
| --- | --- | --- |
| **Understandable** | Can a newcomer see which logic decides the outcome? | Readable intent, logical dependency tracing, accurate explanation of invariants. |
| **Modifiable** | Does a similar requirement touch the right responsibility? | Number of places needing updates, coupling, diff scope, and time to find the right spot. |
| **Testable** | Can inputs be constructed and results observed without booting the whole system? | Unit tests at meaningful boundaries, ability to fake needed dependencies. |
| **Reliable** | Was the old contract protected during refactoring? | Regression tests, suitable integration tests, verified exceptions and side effects. |
| **Operable** | Are outages easier to diagnose and recover from? | Clear responsibilities, suitable diagnostic info, data and resource boundaries. |
| **Reasonable cost** | Do benefits outweigh new abstraction layers and management overhead? | Concepts to learn, new dependencies, migration, and long-term maintenance cost. |

**Correctness is a constraint**, not a benefit to trade away freely. If refactoring makes code faster to read yet miscalculates fees, it is not a safely completed refactoring.

### 2.1. Set Goals Around Consumers of the Code

Evaluation must tie to real work:

- Reviewers want to know if the edit dropped a business branch.
- Maintainers want to update policy in one clearly responsible spot.
- Testers want to test exact threshold cases without sending real transactions.
- Operators want to know where config, policy versions, and rollback live.
- Integrators want API contracts unchanged unintentionally.

A refactoring might help logic readers yet burden deployment teams with undocumented configuration steps. Thus, assess **all related work**.

## 3. Do Not Treat Formal Scores as the Final Answer

Signals often cited to declare a refactoring successful:

- Line count dropped from 300 to 100.
- One method split into ten small methods.
- Main function's cyclomatic complexity fell.
- Zero duplicated code reported by tools.
- Multiple interfaces added "for extensibility".
- Test coverage increased.

These can be useful signals, yet **they do not directly answer** whether others understand or modify code more easily.

### 3.1. Complexity May Merely Be Dispersed

Before:

~~~java
long fee(Order order) {
    // One large method with clear decisions right here.
    return computeFee(order);
}
~~~

After:

~~~java
long fee(Order order) {
    return resolver.resolve(contextFactory.create(order))
            .strategy()
            .execute();
}
~~~

Code inside `fee` shrank, yet understanding the outcome forces readers to chase `resolver`, `contextFactory`, `strategy`, and `execute`. If those components carry independent responsibilities, separation may make sense. If there is only one fixed policy, it can inflate **navigation cost**.

**Right question:** is there a real new concept and responsibility boundary, or merely added middleman layers?

### 3.2. Removing Syntactic Repetition Does Not Always Remove Cost

Two similar snippets might represent **two independent rules**. Merging them purely for shape can force two product teams to change the same library despite diverging needs.

Conversely, two short snippets defining one policy that must stay consistent create missed-update risks. Evaluate **duplicated knowledge**, not duplicated token ratios alone.

### 3.3. One Rising Metric Can Hide Another Problem

100% branch coverage does not prove the free-shipping threshold rule was tested. A new class with few direct dependencies might still read a global singleton. A PR touching few files might just push logic into a hard-to-find config file.

Therefore, use metrics to **spot areas to inspect**, then test concrete questions and tasks.

## 4. Establish a Baseline: Before Editing, Who Faced What Friction?

Without recording the initial problem, post-refactoring assessment often reduces to "code looks cleaner". An evidence-backed evaluation specifies:

1. **Change scenario:** next time, what condition, formula, provider, or data type will change?
2. **Where readers must look:** how many places hold the same decision; is ownership clear?
3. **Risk conditions:** negative data, nulls, exact thresholds, concurrency, dependency failures?
4. **Existing evidence:** tests, PR history, regression bugs, or review comments?
5. **Constraints not to break:** APIs, side-effect order, consistency, data formats, performance?
6. **Practical goal:** fewer rule copies, isolated testability, fewer missed edits, or clearer ownership?

### 4.1. Describe With Scenarios Rather Than "Code Smell" Labels

Avoid writing only:

> "Duplicate code found, needs extraction."

Prefer:

> "When adding a new customer tier, both shipping-estimate preview screens must update the same policy. Currently the policy lives in two classes without shared tests. Refactoring should establish one rule-owning spot so adding the next tier avoids duplicating conditions."

The second description supplies **future scenario, cause, and verification criteria**.

## 5. Java Example: Two Quote Paths Duplicating the Same Policy

Suppose an application has two screens showing customers **current estimated shipping fees**:

- Checkout preview.
- Delivery estimate preview.

Both must apply **the exact same policy**:

- `STANDARD` gets free shipping from 500,000 minor currency units.
- `PREMIUM` gets free shipping from 300,000.
- Below respective thresholds incurs a 30,000 fee.
- Threshold applies to merchandise subtotal **before discount**.
- Negative subtotal is invalid data.
- `null` customer tier is invalid.

**Important assumption:** these are two live fee-estimation features, not reviewing already-locked historical invoices. Historical invoices may need to read persisted amounts rather than recalculating with new policies.

### 5.1. Initial Structure

~~~java
import java.util.Objects;

enum CustomerTier {
    STANDARD, PREMIUM
}

final class CheckoutPreview {
    long shippingFee(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        long threshold =
                tier == CustomerTier.PREMIUM ? 300_000 : 500_000;
        return subtotalCents >= threshold ? 0 : 30_000;
    }
}

final class DeliveryEstimatePreview {
    long shippingFee(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        long threshold =
                tier == CustomerTier.PREMIUM ? 300_000 : 500_000;
        return subtotalCents >= threshold ? 0 : 30_000;
    }
}
~~~

Both methods are short, readable, and faithful to the current spec. The problem is not that they "look ugly"; the problem is **a single rule having two places editable independently**.

### 5.2. Testing a Change Scenario Before Refactoring

Next hypothetical requirement:

> "Add tier `VIP`, free shipping from 200,000. Both preview screens must use the new policy."

With the current design, maintainers must:

1. Add `VIP` to `CustomerTier`.
2. Search for every `tier == PREMIUM ? 300_000 : 500_000` expression.
3. Update conditions across at least two classes.
4. Verify nowhere else silently treats `VIP` as `STANDARD`.
5. Run tests for both screens.

This is an **evaluation scenario**, not yet a requirement implemented in the lesson. It provides a concrete question: **"Does the refactored structure make adding VIP easier to locate, edit in fewer places, and safer?"**

### 5.3. Risk of Default Branches

In the initial code, any `tier != PREMIUM` fell into STANDARD. If someone adds enum `VIP` and forgets to update one method, STANDARD/PREMIUM tests keep passing while VIP silently receives the 500,000 threshold.

This is a key lesson in **modifiability**: design boundaries should alert editors when an unconfigured tier lacks a policy, rather than silently falling back to an unjustified default.

## 6. Refactor So One Component Owns the Fee Decision

We establish one policy serving both screens. One option places per-tier thresholds inside an **immutable** policy object with a clear contract. Java 17+ example:

~~~java
import java.util.Map;
import java.util.Objects;

final class ShippingPolicy {
    private final Map<CustomerTier, Long> freeFromCents;
    private final long flatFeeCents;

    ShippingPolicy(
            Map<CustomerTier, Long> freeFromCents,
            long flatFeeCents) {
        Objects.requireNonNull(freeFromCents, "freeFromCents");
        if (flatFeeCents < 0) {
            throw new IllegalArgumentException("Negative flat fee");
        }

        // Copy unmodifiable through the Map API.
        Map<CustomerTier, Long> snapshot = Map.copyOf(freeFromCents);

        // Every supported tier must have an explicit threshold.
        for (long threshold : snapshot.values()) {
            if (threshold < 0) {
                throw new IllegalArgumentException("Negative threshold");
            }
        }

        this.freeFromCents = snapshot;
        this.flatFeeCents = flatFeeCents;
    }

    long shippingFee(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        Long threshold = freeFromCents.get(tier);
        if (threshold == null) {
            throw new IllegalArgumentException(
                    "No shipping policy for tier: " + tier);
        }

        return subtotalCents >= threshold ? 0 : flatFeeCents;
    }
}
~~~

The UI components now simply invoke the policy:

~~~java
final class CheckoutPreview {
    private final ShippingPolicy policy;

    CheckoutPreview(ShippingPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }

    long shippingFee(long subtotalCents, CustomerTier tier) {
        return policy.shippingFee(subtotalCents, tier);
    }
}

final class DeliveryEstimatePreview {
    private final ShippingPolicy policy;

    DeliveryEstimatePreview(ShippingPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }

    long shippingFee(long subtotalCents, CustomerTier tier) {
        return policy.shippingFee(subtotalCents, tier);
    }
}
~~~

Instantiating the policy for the initial two tiers:

~~~java
ShippingPolicy policy = new ShippingPolicy(
        Map.of(
                CustomerTier.STANDARD, 500_000L,
                CustomerTier.PREMIUM, 300_000L),
        30_000L);

var checkout = new CheckoutPreview(policy);
var estimate = new DeliveryEstimatePreview(policy);

long feeA = checkout.shippingFee(400_000, CustomerTier.STANDARD); // 30_000
long feeB = estimate.shippingFee(400_000, CustomerTier.PREMIUM);   // 0
~~~

To read these snippets, treat them as parts of **one complete example**, without placing both versions of `CheckoutPreview`/`DeliveryEstimatePreview` in the same package to compile simultaneously. Before and after versions are shown for design comparison.

### 6.1. What Are the Expected Improvements?

- **Single place deciding fees:** `ShippingPolicy.shippingFee`.
- **Clear contract:** negative subtotals, null tiers, and unconfigured tiers are handled explicitly.
- **Less duplication:** screens no longer duplicate conditions.
- **Controllable inputs:** tests can construct policies with custom thresholds.
- **No request state:** the policy object holds only immutable config; each calculation relies on parameters.

### 6.2. Trade-Offs and Unresolved Aspects

The new design adds one class and a Map lookup. It requires a place constructing configuration and managing policy versions. For an app with just one screen and two tiers that never change, a Map might be overkill.

`Map.copyOf` keeps a copy unmodifiable via Map APIs; since `CustomerTier` is an enum and `Long` is immutable, this example has no nested mutable object risk. However, it **does not automatically verify all enum tiers are configured**. That check occurs when calling `shippingFee` or must be added at construction time if the system wants startup fail-fast validation.

Consolidating the rule does not automatically prove the policy matches the database, production config, or order history. This is a **structural and testability benefit**, not proof the entire system is right.

## 7. Behavior-Preserving Refactoring: Test What Must Not Change

Before adding VIP, verify the new version still satisfies STANDARD/PREMIUM rules. Illustrative JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy(
            Map.of(
                    CustomerTier.STANDARD, 500_000L,
                    CustomerTier.PREMIUM, 300_000L),
            30_000L);

    @Test
    void standardBelowThresholdPaysFlatFee() {
        assertEquals(30_000L,
                policy.shippingFee(499_999, CustomerTier.STANDARD));
    }

    @Test
    void standardAtThresholdGetsFreeShipping() {
        assertEquals(0L,
                policy.shippingFee(500_000, CustomerTier.STANDARD));
    }

    @Test
    void premiumBelowThresholdPaysFlatFee() {
        assertEquals(30_000L,
                policy.shippingFee(299_999, CustomerTier.PREMIUM));
    }

    @Test
    void premiumAtThresholdGetsFreeShipping() {
        assertEquals(0L,
                policy.shippingFee(300_000, CustomerTier.PREMIUM));
    }

    @Test
    void inputValidationRemainsExplicit() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.shippingFee(-1, CustomerTier.STANDARD));
        assertThrows(NullPointerException.class,
                () -> policy.shippingFee(10_000, null));
    }

    @Test
    void bothEntryPointsUseTheSamePolicy() {
        var checkout = new CheckoutPreview(policy);
        var delivery = new DeliveryEstimatePreview(policy);

        assertEquals(
                checkout.shippingFee(400_000, CustomerTier.PREMIUM),
                delivery.shippingFee(400_000, CustomerTier.PREMIUM));
        assertEquals(0L,
                checkout.shippingFee(400_000, CustomerTier.PREMIUM));
    }
}
~~~

Tests verify **several key cases** of the contract, without proving all `long` values or external interactions. You can add property-based tests or differential checks across both implementations if risk justifies it.

### 7.1. Checking Missing Configuration

~~~java
@Test
void missingTierPolicyFailsExplicitly() {
    ShippingPolicy incomplete = new ShippingPolicy(
            Map.of(CustomerTier.STANDARD, 500_000L),
            30_000L);

    assertThrows(IllegalArgumentException.class,
            () -> incomplete.shippingFee(
                    400_000, CustomerTier.PREMIUM));
}
~~~

An unconfigured tier is rejected rather than accidentally falling back to STANDARD's threshold. However, **this is new behavior for a misconfigured case**, so you cannot call every aspect an absolutely behavior-preserving refactoring.

In a real project, if the old policy had a contract for unknown tiers, evaluate whether changing handling is appropriate. Separate it into a clear bug-fix/validation decision instead of mixing it into structural shifts.

### 7.2. Tests Should Not Assert Private Helper Names

Good tests here assert **fees, boundary conditions, exceptions, and both entry points sharing one policy**. Do not assert "`ShippingPolicy` calls one private method" or "must query the Map exactly once" unless contractual.

That way, switching the Map to another valid representation does not break behavioral tests wholesale.

## 8. Trying a New Requirement: Adding the VIP Tier

After refactoring and protecting old behavior, revisit the **change scenario** from section 5:

> "Add VIP tier, free shipping from 200,000. Both preview screens use the new policy; existing two tiers stay unchanged."

This is a **feature change**, no longer a behavior-preserving refactoring step. Handle it as an intentional contract change.

### 8.1. Changing the Customer Tier Model

~~~java
enum CustomerTier {
    STANDARD, PREMIUM, VIP
}
~~~

### 8.2. Adding Configuration at Policy Creation

~~~java
ShippingPolicy policy = new ShippingPolicy(
        Map.of(
                CustomerTier.STANDARD, 500_000L,
                CustomerTier.PREMIUM, 300_000L,
                CustomerTier.VIP, 200_000L),
        30_000L);
~~~

`CheckoutPreview` and `DeliveryEstimatePreview` **need no VIP branches**: both still call `policy.shippingFee`. That is the intended benefit of centralizing a shared rule.

### 8.3. Testing New Feature and Existing Behavior

~~~java
@Test
void vipAtThresholdGetsFreeShipping() {
    ShippingPolicy policy = new ShippingPolicy(
            Map.of(
                    CustomerTier.STANDARD, 500_000L,
                    CustomerTier.PREMIUM, 300_000L,
                    CustomerTier.VIP, 200_000L),
            30_000L);

    assertEquals(30_000L,
            policy.shippingFee(199_999, CustomerTier.VIP));
    assertEquals(0L,
            policy.shippingFee(200_000, CustomerTier.VIP));
    assertEquals(0L,
            policy.shippingFee(200_001, CustomerTier.VIP));

    assertEquals(30_000L,
            policy.shippingFee(400_000, CustomerTier.STANDARD));
    assertEquals(0L,
            policy.shippingFee(400_000, CustomerTier.PREMIUM));
}
~~~

The snippet illustrates one test method inside a test class with proper JUnit imports. In real deployment, inspect all `ShippingPolicy` instantiation sites, config sources, and external contracts: adding an enum value can impact `switch` statements, serialization, API schemas, or external systems.

### 8.4. What Conclusion Is Well-Founded?

You can state:

> "To add VIP to fee calculations for the two preview screens under review, the new structure avoids editing two separate algorithms. Changes focus on the supported tier list and policy configuration data; screens keep the same call pattern. Boundary tests across all three tiers help verify the requirement."

**Avoid claiming:** "Adding VIP across the whole system only needs two lines." Real systems may also have customer entitlements, databases, APIs, UI, and documentation. A good evaluation always states **its tested scope**.

## 9. Evaluating Understandability by Tasks, Not Just Intuition

"Looks cleaner" may be true yet rarely helps teams decide. Better is asking maintainers to complete concrete tasks on before and after structures.

### 9.1. Tasks That Test Understandability

You can ask someone who did not write the refactoring:

1. **Locate decision point:** "At what amount does PREMIUM get free shipping, and where is the result decided?"
2. **Explain inputs:** "Is the fee based on subtotal before or after discounts?"
3. **State invariants:** "How are negative subtotals and unconfigured tiers handled?"
4. **Trace behavior:** "Why do checkout and delivery estimate produce identical results?"
5. **Point where to add VIP:** "To add a new tier, which files genuinely need inspection?"
6. **Identify limits:** "Are past locked invoices recalculated under the current policy?"

A good answer not only finds the right file, but **accurately explains requirements and risks**. This exposes cases where code grew shorter yet harder to comprehend.

### 9.2. Record What Is Observed

Depending on goals, observe:

- Did the reader find the rule owner directly?
- Did they understand currency units and "from ... upward" thresholds accurately?
- How many navigation hops did finding all impacts take?
- How many questions did they ask the author to grasp the contract?
- Did they misread anything or miss a usage site?
- Did they accurately note unsupported cases?

**Never extrapolate hours saved for the whole team from one person's single trial.** Participant familiarity and task difficulty strongly affect results.

## 10. Evaluating Modifiability With a "Change Exercise"

A *change exercise* is a scoped modification task used to compare maintainability across structures.

### 10.1. Designing a Fair Exercise

Pick a **realistic, representative** change aligned with system evolution:

- Adding VIP tier.
- Making shipping thresholds configurable.
- Adding an error case both screens must display consistently.
- Changing rounding rules (if genuinely required by business).
- Adding a customer type lacking a policy yet requiring explicit handling.

Keep requirements, test data, and acceptance criteria identical across before–after comparisons.

### 10.2. Steps to Observe

| Stage | Observation Question | Positive Sign |
| --- | --- | --- |
| **Read requirements** | Does the editor grasp inputs, outputs, and constraints? | Proposes right boundary tests before editing. |
| **Locate code** | How much effort to find all logic locations? | One clear responsibility boundary with linked tests. |
| **Plan** | Must they guess edit order or touch many modules? | Easily names needed edits and untouched areas. |
| **Implement** | Does the diff stay focused on the target feature? | Few sync points and zero duplicated logic. |
| **Verify** | Are fast, fitting tests catching contract bugs? | Tests state outcomes and boundary conditions. |
| **Review** | Can reviewers easily confirm impact scope? | Clear why files changed; boundaries intact. |
| **Operate** | Are there new config, migration, or rollback steps? | New steps noted clearly with matching checks. |

### 10.3. Avoid Uncontrolled "Code Competitions"

If Group A already knows the new code while Group B sees old code cold, timing comparisons are biased. If the refactoring author performs the exercise on their own new code, familiarity bias is huge too.

Simple ways to curb bias:

- Use changes comparable in scope and difficulty.
- Share identical spec docs and completion criteria.
- Give participants comparable ramp-up time.
- Inspect output quality, not time alone.
- Explicitly note sample size, context, and interpretation limits.

You do not need a formal experiment for every refactoring. One walkthrough and one carefully reviewed sample change often suffice to expose key design flaws.

## 11. Metrics Support Evaluation, Never Replace Real Tasks

Helpful evaluation signals:

| Signal | What Question Does It Support? | Limitation |
| --- | --- | --- |
| Number of spots edited for one policy | Does the rule have one owner or copies? | Few files does not guarantee low coupling. |
| Hops from screen to decision | How many layers must readers navigate? | One layer may be a useful boundary. |
| Cyclomatic/cognitive complexity | Is control flow worth inspecting? | Lower scores may come from fragmenting into helpers. |
| Inter-module dependency counts | What relations did refactoring add/remove? | Counting dependencies ignores dependency semantics. |
| Boundary and regression tests | Is critical behavior backed by evidence? | High coverage can still lack oracles. |
| Review/implementation time | Are maintenance costs shifting? | Affected by author, tooling, and task difficulty. |
| Follow-up fixes for missed spots | Was change consistency protected? | Small samples; process changes can skew. |

When metrics and experience conflict, investigate. For instance, if the main method's complexity dropped yet reviewers trace through seven classes to find a threshold, you may have **relocated confusion** instead of fixing the root cause.

### 11.1. Illustrative Observation Table, Not Real Benchmark Numbers

| Observation in Two-Screen Example | Before Refactoring | After Refactoring |
| --- | --- | --- |
| Places holding live fee formula | 2 copies | 1 `ShippingPolicy` |
| Business entry points still active | Checkout and Delivery estimate | Checkout and Delivery estimate |
| Formula copies edited to add VIP | Must check both | Zero branches added in the 2 screens |
| Missing tier config handling | Could fall into default threshold | Throws explicit error |
| Evidence at thresholds | Depended on initial tests | Tests for STANDARD/PREMIUM and VIP exercise |
| Actual team time cost | Not measured | Not measured |

The table reflects **observable properties of the illustrative design**. It is insufficient to claim "50% faster development" or "80% fewer bugs".

## 12. Responsibility Boundaries and Change Ownership

One of the strongest drivers of modifiable structure is **one clear owner for each decision**.

### 12.1. Cohesion

A component's methods and data should support one meaningful responsibility. `ShippingPolicy` holds thresholds and fee calculation; it does not need to know how to build emails, persist orders, or open database connections.

To change fees, maintainers know where to look. To change UI display, no policy edit is needed.

### 12.2. Coupling

Centralizing the rule introduces a dependency from both screens onto `ShippingPolicy`. That is not automatically bad: **depending on a real shared contract** reduces the risk of screens drifting apart.

Yet if the two screens belong to two systems with completely independent release cycles and businesses, sharing one library or service can create coordination overhead. Determine **what must change together** vs. **what must stay independent**.

### 12.3. Avoid Replacing One "God Class" With Many "God Interfaces"

Intermediate layers help only when representing meaningful boundaries: policies, repositories, clocks, gateways, or storage mechanisms with clear contracts.

An interface with one implementation can still make sense to keep business logic independent of infrastructure or enable testing. Yet creating interfaces for every addition, helper, and config simply "to be extensible later" makes readers lose sight of behavior.

**Good structure does not maximize abstractions; it highlights vital responsibilities.**

## 13. Tests Are Both Proof of Correctness and a Design Signal

Good refactoring usually lets tests observe right outputs with less unrelated setup.

### 13.1. Signs Tests Became Easier

- Policy objects construct cleanly with fixed test data.
- No web server boot needed to calculate a fee.
- No live clock or database needed for pure calculations.
- Errors surface as meaningful outcomes/exceptions.
- Tests check behavior instead of poking private fields.
- Boundary tests sit close to business decisions.

### 13.2. Yet Lots of Mocks Are Not Automatically Good

A refactoring spawning many interfaces can force every unit test to configure five mocks, verify ten calls, and chain order-dependent expectations. Such tests break when internal helper layouts change even if outputs stay right.

Ask: do tests verify **contracts consumers rely on**, or merely mirror implementation details?

### 13.3. Refactoring Must Not Lose Integration Evidence

Moving logic from controllers into policies may speed up policy unit tests. Yet integration boundaries must still verify controllers pass the right `CustomerTier`, right monetary units, and the same policy version.

Pure unit suites never guarantee production config or serializers work right. **Multi-layer tests answer different questions**, rather than cramming all assertions into one test layer.

## 14. Evaluating Cases Where Refactoring Unintentionally Altered Behavior

A structural edit can accidentally touch details consumers treat as contractual.

### 14.1. Validation Order and Exceptions

Example:

~~~java
static long checkedFee(long subtotalCents, CustomerTier tier) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }
    java.util.Objects.requireNonNull(tier, "tier");
    return 0;
}
~~~

When both `subtotalCents < 0` and `tier == null`, this throws `IllegalArgumentException` first. If refactoring swaps the order and throws `NullPointerException`, a client can observe the difference. Check whether **error type and order belong to the committed contract**, avoiding silent shifts when the goal is purely structural.

This snippet illustrates **validation order**, not a complete fee function.

### 14.2. Arithmetic and Rounding

~~~java
long byLine = item1Cents / 10 + item2Cents / 10;
long onSum = Math.addExact(item1Cents, item2Cents) / 10;
~~~

For two items worth 9 each, `byLine` equals 0 whereas `onSum` equals 1. If business rules require per-line discounting, switching to discounting the sum is not a behavior-preserving refactoring, even with fewer divisions.

### 14.3. Side Effects and Processing Order

In payment flows, "reserve → charge → confirm" may guard invariants across transaction boundaries. Moving them into parallel helpers without defining order, idempotency, or error handling can cause data loss or duplicate charges.

A prettier dependency graph is insufficient; verify **observable results and side effects**.

### 14.4. Mutable Data and Concurrency

Replacing local parameters with `static` fields for "reuse" can make concurrent requests overwrite each other. Conversely, moving state to proper owners or immutable values eases testing and concurrency reasoning.

Evaluate correctness within **the real scope of state**: single JVM, multiple instances, database, or message queue.

## 15. Trade-Off: Extract a Policy or Keep It Simple?

Not every refactoring warrants a separate class.

### 15.1. When to Keep a Simple Method

~~~java
static boolean isEligible(long points) {
    return points >= 100;
}
~~~

If a rule has one call site, rarely changes, has zero dependencies, and has clear tests, creating `EligibilityFactory`, `EligibilityStrategy`, and `EligibilityResolver` only makes code harder to follow.

### 15.2. When a Policy Makes Sense

A rule that:

- serves multiple business paths;
- owns configuration data and invariants;
- changes under one owner;
- needs extensive boundary tests;
- should stay decoupled from UI or specific databases;

is a reasonable candidate for a `Policy` object.

### 15.3. When Two Similar Rules Must Stay Independent

If live quoting and historical invoices both display fees, yet **one computes projected fees** and **the other must retain locked prices**, never force both onto the live policy just to cut duplicate code.

A structure rates well when **what must change together changes in one place, and what must stay independent stays independent**.

## 16. Look at Comprehension Cost Across the Whole Workflow, Not One File

Maintainers often traverse multiple knowledge sources:

~~~text
Change request
      |
      v
Business contract and examples
      |
      v
Policy execution code
      |
      v
Call sites and configuration
      |
      v
Regression / integration tests
      |
      v
Documentation and release process
~~~

After refactoring, code may be shorter while config hides in an obscure spot, tests sit in an unrelated package, JavaDoc still describes the old policy, or doc examples miss the new tier data.

Thus, evaluating modifiability also asks:

- Is **the source of truth** for each threshold obvious?
- Is the **active policy version** visible?
- Does new configuration require rollout/migration?
- Which tests guard both new and old inputs?
- Must docs update when user contracts shift?
- Is there a rollback plan if refactoring breaks live calculations?

These supplement code structure evaluation, not a reason to turn every evaluation into rewriting all docs.

## 17. Before–After Evaluation Template for Pull Requests

A concise report keeps both **observed facts** and **unverified areas**:

~~~markdown
## Refactoring Goal
Reduce the risk of two shipping-estimate screens using diverging rule copies.

## Pre-Change Friction
- Fee formula lived inside CheckoutPreview and DeliveryEstimatePreview.
- Adding a customer tier required updating both formulas.
- Risk of a new tier falling into the default branch.

## Change Scope
- Created ShippingPolicy owning fee calculation.
- Switched both screens to invoke the shared policy.
- Kept STANDARD/PREMIUM rules unchanged during refactoring.

## Behaviors to Preserve
- STANDARD: 500,000 threshold.
- PREMIUM: 300,000 threshold.
- Below threshold: 30,000; at threshold: free.
- Negative amounts, null tier: rejected per contract.

## Evidence
- Tests just below and at threshold for both tiers.
- Test confirming both screens return identical outcomes.
- Reviewed count of formula definitions post-refactoring.

## Change Scenario for Evaluation
Add VIP with 200,000 threshold.
Expect edits confined to tier model and policy config,
without duplicating logic across both screens.

## Trade-Offs
- Added one policy class and configuration ownership spot.
- Actual development time savings unmeasured.
- APIs, serialization, and config outside example scope still need verification.

## Conclusion
New structure centralizes fee responsibility and simplifies the VIP exercise.
Will continue evaluating during subsequent real business edits.
~~~

Values in this template are **illustrative info from the Java example**, not measurements from a specific repository.

## 18. What Counts as Trustworthy Evidence of "Easier to Change"?

Evidence comes in tiers:

### 18.1. Level 1 — Structural Reasoning

We observe duplicated code consolidated, explicit inputs, and formulas gone from screens. This is **design evidence**, yet does not measure human effort.

### 18.2. Level 2 — Change Exercise Trial

Maintainers perform the VIP-addition task on both structures, comparing accuracy, time to locate spots, edit counts, and missed bugs. Closer to real work, though still influenced by participants and chosen exercises.

### 18.3. Level 3 — Tracking Real Changes Over Time

Over several cycles, the team sees similar requirements causing fewer missed edits, clearer regression tests, or faster reviewer pinpointing. This is real data, yet verify whether **task difficulty and scope stayed comparable**.

### 18.4. Match Conclusions to Evidence Level

| Available Evidence | Fair to Say | Avoid Saying |
| --- | --- | --- |
| Diff inspection only | "One formula now has one owner." | "Productivity jumped 40%." |
| Tests plus change exercise | "The VIP exercise required no screen logic edits." | "All future changes touch only one file." |
| Multiple post-refactoring PRs | "Observed changes required updating fewer duplicates." | "Refactoring alone caused all improvements." |
| Operational results | "Under measured load and version, relevant behavior held steady." | "Regressions are impossible in any environment." |

Stating conclusion limits does not weaken an evaluation; it tells future maintainers **when to re-verify**.

## 19. When the New Structure Fails Evaluation

Suppose a team refactors into:

~~~text
CheckoutPreview
    |
    v
PricingFacade
    |
    v
PolicyResolver
    |
    v
ShippingStrategyFactory
    |
    v
DefaultShippingStrategy
    |
    v
ThresholdRepository
~~~

If adding VIP still requires editing three branches across layers and tests must mock every layer, the new structure likely increased comprehension and change effort despite short classes.

How to review and recover:

1. **Identify who truly owns thresholds and tier selection.**
2. **Remove abstractions lacking stable responsibilities.**
3. **Move config data to one clearly discoverable boundary.**
4. **Check how to test rules without building the entire object graph.**
5. **Verify infrastructure dependencies appear only where truly needed.**

Do not reflexively conclude "collapse everything back into one class". Find a split granularity matching the task and realistic change paths.

### 19.1. Do Not Salvage a Bad Refactoring Just Because Effort Was Spent

If trial tasks show paths got harder to trace and benefits failed to materialize, adjust or roll back the ill-fitting architectural piece. Sunk cost never makes a design choice right.

Accepting design corrections upon new evidence is part of **responsible engineering improvement**.

## 20. Code Review Workflow Focused on Safe Changeability

**Step 1 — Read the rationale.** Which code smell or friction needed solving? Does it relate to upcoming changes?

**Step 2 — Distinguish goals.** Is the PR behavior-preserving structural change, or also bug fixing/feature work? If both, each part must be clear.

**Step 3 — Compare ownership.** Before–after, which rule gained one decision owner? Were hard-to-manage dependencies added?

**Step 4 — Trace one behavior's path.** From input to output, how many layers must a reviewer cross, and can they tell why a branch runs?

**Step 5 — Check invariants and side effects.** Did null, negative, exact-threshold, exception, atomicity, write-order, or concurrency behavior shift?

**Step 6 — Inspect tests and contracts.** Do tests guard old behavior; do new tests couple only to private structure; are integration boundaries checked appropriately?

**Step 7 — Walk through a change scenario.** E.g., add VIP, shift threshold, or add an error code. What changes and what stays untouched?

**Step 8 — Weigh new costs.** Do added classes, Maps, factories, configs, migrations, monitoring, and docs pay for themselves?

**Step 9 — Write a scoped conclusion.** State precisely what improved, supporting evidence, and unverified areas. Set review triggers if the design keeps evolving.

### 20.1. Example Valuable Code Review Comment

> "Moving fee rules into `ShippingPolicy` leaves both screens forwarding inputs without maintaining separate threshold copies. This fixes the friction of updating two classes on every policy edit. Tests cover just-below and exact-threshold cases for STANDARD/PREMIUM. Before merging, please verify production config loading and handling of unconfigured tiers. Under the VIP-addition scenario, neither screen needs new branches."

This comment states **what improved, what evidence backs it, and what gaps remain**, rather than an empty "clean code" compliment.

## 21. Self-Evaluation Exercises

### Scenario A — Heavily Split Method

A 180-line method is split into 15 helpers, all accepting the same `MutableContext` carrying 25 fields. The original method's complexity score drops; reviewers constantly open multiple helpers to see which fields change.

**Question:** What task should evaluate it, and where can it improve?

**Hint:** Ask a newcomer to trace "which field updates before emitting an event" or try adding one validation branch. If dependencies and state ordering stay hidden, splitting merely dispersed complexity. Use explicit stage inputs/outputs or real responsibility splits instead of spawning more helpers.

### Scenario B — Duplicate Code Yet Independent Policies

Checkout projects live shipping fees, whereas invoice printing must show **the fee locked at order creation**. One PR routes both through the same `ShippingPolicy` using current thresholds to remove duplicate code.

**Question:** Why is this a dangerous refactoring?

**Hint:** Both behaviors have different sources of truth and lifecycles. Old invoices could recalculate when policies update. Define contracts first; syntactic duplication never automatically implies shared responsibility.

### Scenario C — Faster Tests Yet Missing Correctness

After refactoring, shipping fee unit tests run fast at 100% coverage. However, the API accepts `customerTier` directly from clients without verifying customer tier entitlements server-side.

**Question:** Can refactoring be said to guarantee system quality?

**Hint:** Not yet. Pure tests only verify math given a provided tier. Auth/entitlement boundaries are a separate security and integration question requiring contract-level verification.

### Scenario D — Adding a New Variant

A system has three refund modes with shared logic yet distinct conditions. One team wants to build a generic rule engine right away for "easy future changes".

**Question:** What evidence is needed before choosing a rule engine?

**Hint:** Which expected variations and boundaries truly differ, policy addition frequency, testing and config mechanics, added layers, and how maintainers locate rules. When needs remain simple, a few clearly responsible policy classes beat an overly generic engine.

### Scenario E — Fewer Files Changed

After refactoring, one change edits two files instead of six. Yet deployment time rises because it requires DB schema updates and migrations.

**Question:** Can you conclude modifiability improved from file count alone?

**Hint:** No. Consider responsibility scope, migration complexity, risk, and rollback capability. Fewer files is a signal, never a measure of total work.

## 22. Post-Refactoring Structure Evaluation Checklist

- [ ] Refactoring goal states **concrete comprehension or change friction**, not just a linter warning.
- [ ] I separated behavior-preserving steps from bug fixes or feature changes.
- [ ] Existing contracts are documented and protected by matching tests.
- [ ] Readers can locate **one responsible owner** for the business decision likely to change.
- [ ] Inputs, boundary values, nulls, and exceptions remain explicit.
- [ ] State and important side effects have clear owners and proper processing order.
- [ ] New classes/interfaces carry explainable responsibilities, not merely lower complexity scores.
- [ ] I checked whether complexity was merely **dispersed across extra layers**.
- [ ] Duplicated code was consolidated by **shared knowledge**, without merging independent rules.
- [ ] A representative change scenario tested the new structure.
- [ ] Maintainers can identify where to edit and which tests to run without asking the author every detail.
- [ ] Tests focus on outcomes/contracts rather than locking private helper call order.
- [ ] Affected configuration, APIs, schemas, and integration boundaries are identified.
- [ ] Metrics like LOC, complexity, and file counts are kept in proper context.
- [ ] No time or defect-rate improvements are claimed without matching data.
- [ ] Any added complexity brings measurable value or solid justification per need.
- [ ] Verification and rollback exist when refactoring carries operational risk.
- [ ] Review conclusions state **evidence, scope, and limits** of claims.

## 23. Conclusion

**Evaluating new structure by understandability and modifiability** prevents a common mistake: treating code deduplication, method splitting, or lower complexity scores as refactoring's end goal.

A structure worth keeping must help maintainers **know where a decision lives, understand why it is right, edit the right spot when requirements shift, and verify behavior at reasonable cost**. A representative change scenario—like adding VIP tier to both preview screens' shipping policy—provides a measure far closer to real work than "code looks prettier".

In **CODE_QUALITY_FUNDAMENTALS**, refactoring builds **reliable, understandable, and easy-to-change** source code when it preserves existing contracts, clarifies responsibilities, and proves itself against concrete tasks. Stop asking only **"is the structure tidier?"**; ask **"can the next person change requirements accurately and with greater confidence?"**
