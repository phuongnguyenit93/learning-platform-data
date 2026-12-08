# Stopping Once the Improvement Goal Is Proven

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **refactoring** needs **clear goals and stopping points** rather than continuing until code feels subjectively "pretty".
2. Distinguish **behavior-preservation evidence** from **quality-goal evidence**, such as reduced coupling, easier testability, or lower cost to change a rule.
3. Define verifiable **exit criteria** before refactoring: scope, metrics, edge cases, non-degradation guardrails, and acceptable risk.
4. Select suitable evidence collection methods: behavioral tests, characterization tests, contract/integration tests, dependency reviews, change-time trials, and benchmarks on representative workloads.
5. Recognize signs of **over-refactoring**, **gold-plating**, premature abstraction, and continuing edits when marginal benefit no longer justifies cost/risk.
6. Document decisions to **stop, continue, narrow scope, or roll back** based on evidence, stating remaining limits clearly so maintainers are never misled.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that determine whether source code is **reliable, understandable, and easy to change**. Refactoring is a technique for improving internal structure while protecting externally observable behavior. However, an open-ended refactoring cycle without a stopping point can introduce new risk, spawn unnecessary abstractions, and delay delivering value to users.

**Core idea:** Stopping happens not because you "got tired" or "ran out of cleanup ideas", but because **the pre-defined improvement goal has evidence of being met, guardrails still hold, and further edits carry no clear benefit**. If serious new risk arises, you may also need to stop to evaluate or roll back even before reaching the goal.

## 1. Why Must You Set a Stopping Point for Refactoring?

Suppose a team is tasked with reducing risk when updating discount policies. Before editing, the discount formula is duplicated across three flows: pre-order preview, order confirmation, and partner order import.

The team plans to:
- Consolidate the discount decision into one clearly named component.
- Have all three flows call the same contract.
- Test outputs below, at, and above the threshold.
- Keep API responses and locked amounts on existing orders unchanged.

After completing these, a team member proposes converting all DTOs to interfaces, building a generic rule engine, and migrating the entire system to a new event model "while we're already touching it".

Those extra proposals **might** hold value in another context, yet **they do not automatically belong in the current refactoring scope**. Without proof they address remaining risk, the team risks turning a small, reviewable edit into a sprawling architectural rewrite that is hard to verify.

### What Happens If You Don't Know When to Stop?

| Consequence | Symptom | Why Quality Suffers |
| --- | --- | --- |
| **Unbounded scope creep** | Starting to extract a policy, ending up changing data models and frameworks | Hard to isolate causes if errors arise |
| **Premature abstraction** | Creating interfaces/factories/registries when only one policy exists | Adds places to read and configure |
| **Rising regression risk** | Editing lightly related paths | Can break previously stable behavior |
| **Harder reviews** | PR mixes logic edits, renames, and thousands of reformatted lines | Reviewers struggle to separate structure from behavior edits |
| **Delayed delivery** | Continuing "cleanup" past goal completion | Increases opportunity cost |
| **Losing baseline focus** | Measuring many metrics and cherry-picking the prettiest number | Unclear whether the real goal improved |
| **Trading one risk for another** | Cutting code duplication yet creating huge shared coupling | Modifiability may actually worsen |

**Purposeful refactoring is a bounded activity.** That does not mean ignoring a newly discovered security hole or data bug. Urgent issues must be classified and handled properly, never using "we reached our stopping point" to sweep unacceptable risks under the rug.

## 2. What Must an "Improvement Goal" Look Like?

A good goal clearly states **what must improve**, **why it matters**, and **what evidence proves it**.

Example:

> "Reduce the risk of preview and checkout using two diverging discount formulas. After refactoring, both use one policy with a clear contract; tests below, at, and above threshold pass; API contracts remain unchanged."

This goal is concrete enough to evaluate. By contrast, claims like "code must be cleaner", "design must be modern", or "apply SOLID everywhere" are too vague to tell you when to stop.

### Four Components of a Goal

1. **Initial problem:** what friction or risk currently exists? What evidence shows it?
2. **Desired state:** which concrete structural change solves the problem?
3. **Invariants to preserve:** which business contracts, APIs, data, permissions, transactions, performance, or operational traits must not degrade?
4. **Verification method:** which tests, measurements, reviews, or observations constitute sufficient evidence?

Good goals usually tie to a **reason to change**:
- A business rule currently requires edits in multiple spots.
- A calculation is hard to test because it mixes with I/O.
- A module depends on technical details of multiple adapters.
- A method is hard to follow because readers juggle too many states and branches.
- An area suffers repeated regressions after similar edits.

Absolute numbers are not always necessary. For structural goals, a **before/after dependency diagram** or proving **changing the threshold touches only one policy** can be far more credible than a "clean-code score".

## 3. Distinguishing Two Verification Questions

Refactoring requires at least two distinct forms of evidence:

**Question A — Was required behavior preserved?**

- Do identical valid inputs yield the same business outcomes per contract?
- Do boundary cases, errors, side effects, and critical ordering stay right?
- Do public APIs, JSON, events, databases, and permissions stay compatible?
- Were there unintended shifts in timing, concurrency, or resources?

**Question B — Was the stated improvement achieved?**

- Were duplicated rules brought under one clear owner?
- Can calculation paths run tests independently of I/O?
- Did the number of edit spots for an expected change drop?
- Were unnecessary dependencies removed?
- Did latency or resource usage improve on the target workload?
- Can reviewers follow the processing flow more clearly?

**Green tests answer only part of Question A.** They never prove Goal B succeeded. Conversely, fewer lines or fewer dependencies never prove behavior stayed right.

### Simple Decision Matrix

| Behavior & Guardrails | Improvement Goal | Appropriate Decision |
| --- | --- | --- |
| **Pass** | **Met** | Grounds to **stop refactoring within current scope** |
| **Pass** | **Not yet met** | Investigate why, continue within sensible scope, or adjust plan |
| **Fail** | **Met** | Cannot be marked done; fix or revert edits causing regression |
| **Fail** | **Not yet met** | Halt scope expansion, diagnose, and consider rollback |
| **Insufficient evidence** | Any | Gather missing checks or note unverified risks; do not claim success |

This matrix is not permission to ignore incidents: a severe bug uncovered mid-refactoring must be handled per impact severity, even if pre-existing.

## 4. Write Exit Criteria Before Editing Code

**Exit criteria** specify conditions to conclude "enough for this round". Good criteria are **specific enough** while **not forcing unrelated edits**.

Example for extracting a fee policy:

| Criterion Group | Illustrative Condition |
| --- | --- |
| **Scope** | Touch only the policy and callers previously computing the same policy themselves |
| **Contract** | API responses, currency codes, rounding, and historical data match requirements |
| **Correctness** | Tests below, at, above threshold; ineligible orders; invalid inputs |
| **Structure** | One component owns the formula; no independent logic copies remain in related callers |
| **Testing** | Policy tests run standalone; critical API/job flows verified |
| **Operations** | No unexpected changes to transactions, I/O, timeouts, or logging |
| **Review** | PR reads step by step; unrelated formatting kept separate |
| **Stopping point** | Once items above pass, do not add a generic rule engine without separate demand |

A criterion like **"all tests must pass"** is necessary in many projects, yet insufficient: if current tests omit the exact-threshold case, a **>** vs. **>=** mistake still slips through. Name **the new tests protecting this work's specific risks**.

### Do Not Turn Exit Criteria Into Proxy Goals

Criteria like "cut line count by 30%" or "every method under 20 lines" sound measurable, yet encourage:
- Splitting a clear function into hard-to-trace one-line helpers.
- Packing dense expressions into unreadable shorthand.
- Deleting defensive checks to hit line targets.
- Creating generic abstractions solely to cut textual duplication.

Favor **metrics clearly tied to the problem**. Line counts, cyclomatic complexity, or duplication metrics are supporting signals, never substitutes for semantic and modifiability judgment.

## 5. Baseline: Know the Starting Point Before Claiming Better

You cannot prove an improvement without knowing initial conditions.

A **baseline** does not have to be a massive benchmark suite. Depending on the goal, it can be:
- A list of places holding copies of a formula.
- A diagram of dependencies blocking isolated domain tests.
- Characterization tests recording current behavior.
- A table of conditional branches or edge cases to protect.
- Steps needed to add one new policy variant.
- Metrics like p95/p99, query count, allocations, or resources on a representative workload.
- A concrete change exercise and the files it currently forces editing.

### Example Baseline for Rule Duplication

**Before editing:**
- Preview has one discount expression.
- Checkout has a different expression.
- Order import job has an integer-arithmetic copy.
- When thresholds shift, at least three logic spots require synchronized edits.
- Exact-threshold cases yield two different outputs.

**Desired after editing:**
- One policy decides discounts.
- Callers pass data and consume outputs.
- Policy tests verify outcomes across three threshold zones.
- Confirmation flow tests verify outputs and side effects remain intact.
- Policy updates no longer require editing formulas inside individual callers.

This is far stronger evidence than "code looks cleaner".

## 6. Behavior Preservation Goes Beyond Identical Return Values

Two versions can return identical values on one simple test while diverging in **external behavior**.

Examples:
- New version saves orders **after** emitting events instead of before.
- Adding a cache alters data freshness.
- Switching money from **BigDecimal** to **double** introduces rounding drift.
- Moving **Instant.now()** shifts a transaction across day boundaries.
- Switching loops to parallel streams alters side-effect ordering.
- Replacing exceptions with default values turns real errors into seemingly valid outputs.
- Renaming JSON properties or error codes breaks legacy clients.
- An extracted helper omits permission checks before writing.

### Where Are Contracts Observed?

| Observation Channel | What Might Need Preserving | How to Verify |
| --- | --- | --- |
| Pure outcomes | Money amounts, states, edge cases | Unit tests, decision tables |
| Persistence | Records, transactions, constraints, write timing | Database integration tests |
| Communication | JSON, HTTP status, message schemas, headers | API/contract tests |
| Side effects | Emails, events, payments | Port contract tests and integration tests |
| Security | Permissions by caller and resource | Allowed/denied path tests |
| Resources | Timeouts, memory, query counts, connections | Measure on representative workloads |
| Concurrency | Ordering, idempotency, conditional updates | Appropriate concurrency/transaction tests |
| Historical data | Locked values, rule versions | Read/migration/reconciliation tests |

**Finite tests cannot mathematically prove all possible behaviors.** In practice, build **evidence commensurate with risk**, clearly document unverified areas, and avoid overclaiming certainty.

## 7. Refactoring Cycle With a Stopping Point

A pragmatic cycle:

~~~mermaid
flowchart TD
    A[Identify concrete problem] --> B[Set goal and exit criteria]
    B --> C[Capture baseline and protective tests]
    C --> D[Small, reviewable change]
    D --> E[Run checks and collect evidence]
    E --> F{Behavior and guardrails still hold?}
    F -- No --> G[Fix regression or roll back]
    G --> D
    F -- Yes --> H{Goal proven?}
    H -- Not yet --> I{Clear benefit in continuing?}
    I -- Yes --> D
    I -- No or risk rising --> J[Narrow scope, log remainder]
    H -- Yes --> K[Stop refactoring within scope]
    K --> L[Review, record evidence, and conclude]
~~~

This cycle counters two opposite tendencies:

- **Stopping too early:** only renaming variables while leaving diverging policy calculations across flows; core goal unmet.
- **Stopping too late:** components are already decoupled and well-tested, yet edits continue redesigning the entire system chasing "perfect cleanliness".

Small steps do not mean big changes are never needed. For mandatory migrations or architectural shifts, define **phased milestones and completion criteria per phase**, rather than running an unbounded refactoring loop.

## 8. Java 17 Example: Separating Calculation Rules, Then Stopping at the Right Spot

A checkout service currently looks up prices, computes totals, applies discounts, and persists results. Hypothetical discount policy:

1. Unit prices come from a **trusted catalog**, not from clients.
2. Each line item has a non-blank SKU and positive quantity.
3. **subtotalVnd** is sum of unit price times quantity.
4. **preferred** customers with subtotalVnd of **1,000,000 VND or more** receive **5%** off.
5. Discount rounds to **whole VND** using **RoundingMode.HALF_UP**.
6. **payableVnd = subtotalVnd − discountVnd**.
7. Results are sent to storage via one **save(...)** call.

This is only an **example contract**. Real products must specify valid monetary values, price-list timestamps, currencies, taxes, stacking promotions, fees, and transactional persistence.

### 8.1. Small, Clear Domain Types and Ports

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record OrderItem(String sku, int quantity) {
    OrderItem {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("invalid order item");
        }
    }
}

record CheckoutTotal(
        BigDecimal subtotalVnd,
        BigDecimal discountVnd,
        BigDecimal payableVnd) {
    CheckoutTotal {
        Objects.requireNonNull(subtotalVnd, "subtotalVnd");
        Objects.requireNonNull(discountVnd, "discountVnd");
        Objects.requireNonNull(payableVnd, "payableVnd");
        if (subtotalVnd.signum() < 0
                || discountVnd.signum() < 0
                || payableVnd.signum() < 0
                || subtotalVnd.subtract(discountVnd)
                        .compareTo(payableVnd) != 0) {
            throw new IllegalArgumentException("invalid checkout total");
        }
    }
}

@FunctionalInterface
interface UnitPriceCatalog {
    BigDecimal unitPriceVnd(String sku);
}

@FunctionalInterface
interface CheckoutResultStore {
    void save(CheckoutTotal total);
}
~~~

**OrderItem** holds validated SKU and quantity; **UnitPriceCatalog** defines the price lookup boundary. This example omits authorization, inventory, and fees. **CheckoutTotal** enforces invariants ensuring consistent components.

### 8.2. Before Version: Everything in One Method

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Objects;

final class CheckoutServiceBefore {
    private final UnitPriceCatalog catalog;
    private final CheckoutResultStore store;

    CheckoutServiceBefore(
            UnitPriceCatalog catalog, CheckoutResultStore store) {
        this.catalog = Objects.requireNonNull(catalog);
        this.store = Objects.requireNonNull(store);
    }

    CheckoutTotal checkout(List<OrderItem> items, boolean preferred) {
        Objects.requireNonNull(items, "items");
        if (items.isEmpty()) {
            throw new IllegalArgumentException("empty order");
        }

        BigDecimal subtotal = BigDecimal.ZERO;
        for (OrderItem item : items) {
            Objects.requireNonNull(item, "item");
            BigDecimal price = Objects.requireNonNull(
                    catalog.unitPriceVnd(item.sku()), "catalog price");
            if (price.signum() < 0) {
                throw new IllegalStateException("negative catalog price");
            }
            subtotal = subtotal.add(
                    price.multiply(BigDecimal.valueOf(item.quantity())));
        }

        BigDecimal discount = BigDecimal.ZERO;
        if (preferred
                && subtotal.compareTo(new BigDecimal("1000000")) >= 0) {
            discount = subtotal.multiply(new BigDecimal("0.05"))
                    .setScale(0, RoundingMode.HALF_UP);
        }

        CheckoutTotal result = new CheckoutTotal(
                subtotal, discount, subtotal.subtract(discount));
        store.save(result);
        return result;
    }
}
~~~

This version does not necessarily contain bugs. The specific issue the team chose to fix is that **discount policy is mixed with price-lookup and persistence orchestration**, hindering standalone rule testing and forcing service edits for policy tweaks.

**Bounded refactoring goal:** Extract discount policy into a pure calculation with a clear contract, preserving the **lookup loop and save step** as before; do not alter transactions, APIs, catalog mechanics, or event emission.

### 8.3. After Refactoring Step: Small Policy and Coordinating Service

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

final class DiscountPolicyV1 {
    private static final BigDecimal ELIGIBLE_SUBTOTAL_VND =
            new BigDecimal("1000000");
    private static final BigDecimal DISCOUNT_RATE =
            new BigDecimal("0.05");

    CheckoutTotal calculate(
            BigDecimal subtotalVnd, boolean preferred) {
        Objects.requireNonNull(subtotalVnd, "subtotalVnd");
        if (subtotalVnd.signum() < 0) {
            throw new IllegalArgumentException("negative subtotal");
        }

        BigDecimal discountVnd = BigDecimal.ZERO;
        boolean eligible = preferred
                && subtotalVnd.compareTo(ELIGIBLE_SUBTOTAL_VND) >= 0;

        if (eligible) {
            discountVnd = subtotalVnd.multiply(DISCOUNT_RATE)
                    .setScale(0, RoundingMode.HALF_UP);
        }

        return new CheckoutTotal(
                subtotalVnd,
                discountVnd,
                subtotalVnd.subtract(discountVnd));
    }
}
~~~

And the post-refactoring service:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

final class CheckoutServiceAfter {
    private final UnitPriceCatalog catalog;
    private final CheckoutResultStore store;
    private final DiscountPolicyV1 discountPolicy;

    CheckoutServiceAfter(
            UnitPriceCatalog catalog,
            CheckoutResultStore store,
            DiscountPolicyV1 discountPolicy) {
        this.catalog = Objects.requireNonNull(catalog);
        this.store = Objects.requireNonNull(store);
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
    }

    CheckoutTotal checkout(List<OrderItem> items, boolean preferred) {
        Objects.requireNonNull(items, "items");
        if (items.isEmpty()) {
            throw new IllegalArgumentException("empty order");
        }

        BigDecimal subtotalVnd = BigDecimal.ZERO;
        for (OrderItem item : items) {
            Objects.requireNonNull(item, "item");
            BigDecimal priceVnd = Objects.requireNonNull(
                    catalog.unitPriceVnd(item.sku()), "catalog price");
            if (priceVnd.signum() < 0) {
                throw new IllegalStateException("negative catalog price");
            }
            subtotalVnd = subtotalVnd.add(
                    priceVnd.multiply(BigDecimal.valueOf(item.quantity())));
        }

        CheckoutTotal result =
                discountPolicy.calculate(subtotalVnd, preferred);
        store.save(result);
        return result;
    }
}
~~~

Intentionally preserved parts:
- Per-line price lookup order.
- Handling null or negative catalog prices.
- Empty order validation.
- Single **store.save(...)** call with computed total.
- Outputs and rounding rules.

The team changed only **where discount logic is owned**. There is no evidence requiring swapping **UnitPriceCatalog** into an async HTTP client or inventing a plugin system for non-existent policies.

### 8.4. Evidence Needed Before Stopping

**Structural evidence:** Threshold and discount rate are decided inside **DiscountPolicyV1**; the service no longer holds a policy copy. The policy has no storage or network dependencies.

**Behavioral evidence:** Non-preferred, below-threshold, exact-threshold, above-threshold, rounding, and anomalous catalog price cases match the contract.

**Boundary evidence:** The service still looks up prices and saves one accurate result; invalid requests fail without saving.

**Evidence boundaries:** Real SQL transactions and live infrastructure were not tested here; that belongs to adapter-level integration tests. If refactoring left adapters untouched, existing adapter tests must still run in CI.

Important note: creating a policy does not prove every external code path uses it. In real apps, audit **all callers in scope** and test protected paths.

## 9. Unit Tests Proving Results and Edge Cases

Below uses **JUnit Jupiter (JUnit 5)** to guard the new rule **independently of databases**.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class DiscountPolicyV1Test {
    private final DiscountPolicyV1 policy = new DiscountPolicyV1();

    @Test
    void noDiscountForNonPreferredCustomer() {
        var result = policy.calculate(new BigDecimal("2000000"), false);

        assertEquals(BigDecimal.ZERO, result.discountVnd());
        assertEquals(
                new BigDecimal("2000000"), result.payableVnd());
    }

    @Test
    void noDiscountBelowThreshold() {
        var result = policy.calculate(new BigDecimal("999999"), true);

        assertEquals(BigDecimal.ZERO, result.discountVnd());
    }

    @Test
    void discountAppliesAtExactThreshold() {
        var result = policy.calculate(new BigDecimal("1000000"), true);

        assertEquals(new BigDecimal("50000"), result.discountVnd());
        assertEquals(
                new BigDecimal("950000"), result.payableVnd());
    }

    @Test
    void discountRoundsToWholeVndUsingHalfUp() {
        var result = policy.calculate(new BigDecimal("1000010"), true);

        // 5% of 1,000,010 = 50,000.5 VND;
        // HALF_UP to integer VND becomes 50,001.
        assertEquals(new BigDecimal("50001"), result.discountVnd());
        assertEquals(
                new BigDecimal("950009"), result.payableVnd());
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.calculate(new BigDecimal("-1"), true));
    }
}
~~~

The **exact-threshold** test matters especially because **>** and **>=** are easily confused. The rounding test protects a business detail that expression refactoring can accidentally alter.

**However:** These assertions prove **DiscountPolicyV1 satisfies chosen examples**, not all possible values. For critical monetary code, consider adding **property-based tests**, domain sample datasets, contract tests, and extreme boundary cases per real requirements.

## 10. Testing the Service Still Coordinates and Persists Accurately

A safe refactoring unit must also test committed side effects. The test below uses a stub catalog and recording store without a live database.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class CheckoutServiceAfterTest {

    @Test
    void calculatesUsingTrustedCatalogAndSavesOnce() {
        UnitPriceCatalog catalog = sku -> {
            assertEquals("SKU-01", sku);
            return new BigDecimal("500000");
        };
        List<CheckoutTotal> saved = new ArrayList<>();
        CheckoutResultStore store = saved::add;

        var service = new CheckoutServiceAfter(
                catalog, store, new DiscountPolicyV1());

        CheckoutTotal result = service.checkout(
                List.of(new OrderItem("SKU-01", 2)), true);

        assertEquals(
                new BigDecimal("1000000"), result.subtotalVnd());
        assertEquals(
                new BigDecimal("50000"), result.discountVnd());
        assertEquals(1, saved.size());
        assertEquals(result, saved.get(0));
    }

    @Test
    void rejectsInvalidCatalogPriceWithoutSaving() {
        UnitPriceCatalog catalog = sku -> new BigDecimal("-1");
        List<CheckoutTotal> saved = new ArrayList<>();

        var service = new CheckoutServiceAfter(
                catalog, saved::add, new DiscountPolicyV1());

        assertThrows(IllegalStateException.class,
                () -> service.checkout(
                        List.of(new OrderItem("SKU-01", 1)), false));
        assertEquals(0, saved.size());
    }
}
~~~

This test has value because it verifies:
- Final outputs conform to the contract.
- The service uses the price list supplied through the port.
- Results are **persisted exactly once** on success.
- Invalid catalog prices fail prior to save side effects.

You do not need to mock and verify every addition, helper call, or internal statement order. Unless contractual, overly granular checks make tests brittle during valid refactorings.

### Are Before and After Truly Equivalent?

The example placed two classes side by side. In real work, teams can run the same behavioral test suite on both implementations to spot unintended differences, while still verifying **whether old behavior matched the contract**.

If the old version had a bug (e.g., **>** instead of **>=**), cross-version comparisons might want to keep the bug. In that case:
1. Confirm the right business contract.
2. Separate the **bug fix** from **behavior-preserving refactoring**.
3. Document the behavioral shift transparently and add regression tests.

Never declare "refactor only" when business values actually changed.

## 11. When Can the Example Above Stop?

Revisit the stated goal: **extract discount rules from lookup/save orchestration** for independent testability.

A stopping decision can use this table:

| Criterion | Evidence | Conclusion |
| --- | --- | --- |
| Discount rule has single owner | **DiscountPolicyV1** holds threshold, rate, and rounding | Met within example scope |
| Policy testable standalone | **calculate(...)** runs directly without catalog/store | Met |
| Key business branches tested | Tests below, at threshold, non-preferred, and rounding | Met for defined cases |
| Service boundaries remain right | Catalog and store tested; error path does not save | Met at unit level |
| Unnecessary edits avoided | Protocol, DB, async, and transactions unchanged | Met within scope |
| Real project tests/integration | Must be confirmed in build and representative environment | Unproven from snippets alone |

Since this lesson presents illustrative code only, **there is no claim real tests or pipelines ran**. In real projects, run required checks and collect evidence before declaring done.

If all applicable criteria pass, **this is a sensible stopping point**. Do not:
- Create **IDiscountPolicyFactoryRegistry** for one policy.
- Convert every data type into inheritance hierarchies.
- Replace the whole API with event sourcing.
- Rewrite unrelated order persistence.
- Refactor every other service just because the chance arose.

Those can be proposed separately with **independent problems, evidence, and goals**.

## 12. Measuring Modifiability: Do Not Just Count Lines

When the goal is **maintainability**, different evidence from performance is needed.

### 12.1. A Hypothetical Change Scenario

Suppose the discount rises from 5% to 7% at the same threshold. Before refactoring, the formula might live across services; afterward, changes might sit solely in the policy and contract tests.

Ask:
- **How many business-decision spots need editing?**
- **How many modules need deploying/verifying?**
- **Must the author understand I/O or transaction details just to tweak a pure formula?**
- **Do tests pinpoint policy errors accurately?**
- **Are caller impacts controlled via contracts?**

Document a **change scenario**: "Change rate while keeping customer selection rule". Identify touched areas before vs. after. This provides direct evidence of expected change cost.

### 12.2. Count Dependencies at the Right Boundary

Before refactoring, testing discount math might require configuring catalog and store. Afterward, the policy needs neither dependency.

Evidence:
- **DiscountPolicyV1** holds no reference to **UnitPriceCatalog** or **CheckoutResultStore**.
- Policy unit tests instantiate it directly and assert pure outputs in one call.
- Coordination logic stays inside the service.

Still, do not turn "zero dependencies" into an absolute goal. A component checking dynamic database policies might rightly depend on a fitting port. Right or wrong depends on contracts and reasons to change.

### 12.3. Complexity Metrics Are Supporting Tools

Metrics like branch count, cyclomatic complexity, method length, or dependency count help surface hard-to-read spots. However:
- Reducing branches in one class by pushing them into another class **does not necessarily lower system complexity**.
- Creating many tiny methods with vague names raises navigation overhead.
- One multi-branch algorithm with a clear decision table can be easier to test than a tangled callback chain.
- Static scores know nothing of business invariants humans must maintain.

Use metrics as **supporting evidence**, never a substitute for real modifiability.

## 13. When the Goal Is Performance: Proving Enough to Stop

Some refactorings aim to cut queries, allocations, or latency. Here, **evaluating on representative workloads** is critical.

Example goal phrasing:

> "At 300 req/s with production-like tenant distribution, lower the order-search endpoint p95 below our 250 ms SLO without worsening error rate, p99, memory, or DB cost past agreed guardrails."

This illustrates goal phrasing, **not a default SLO for every project**.

### How to Measure Before and After?

1. **Keep the same workload:** endpoint mix, payload sizes, hot keys, tenant and data skew.
2. **Record environment config:** JDK, heap, GC, instance counts, connection pools, DB, resource caps.
3. **Allow proper warm-up:** JIT, class loading, and caches affect numbers.
4. **Observe both success and errors:** good throughput, p50/p95/p99, timeouts, rejections.
5. **Measure resources:** CPU, allocation, heap, GC, query count, DB wait, connection wait.
6. **Repeat runs to gauge variance:** never conclude from one noisy run or mismatched environments.
7. **Isolate what actually helped:** avoid upgrading DB, changing caches, and refactoring code together while crediting everything to one factor.

If p95 meets target yet p99 degrades sharply, **guardrails failed**. Never declare done by cherry-picking one flattering metric.

### Microbenchmarks Do Not Replace Load Tests

**JMH** helps measure tiny Java snippets on the JVM. Yet a microbenchmark showing a map or stream loop runs 20% faster does not prove the API got faster if most time sits in DB or network I/O.

Stopping points must match **the level of the original problem**:
- Optimizing pure algorithms → algorithm benchmarks plus correctness tests.
- Lowering API p99 → measure at API flow level with real dependencies.
- Lowering DB load → query counts, execution plans, and representative DB metrics.
- Lowering GC pressure → allocation/GC under realistic load.

### When Results Are Inconclusive

If p95 shifts from 248 ms to 246 ms while run-to-run variance exceeds the gap, evidence is insufficient to claim a meaningful gain. Options:
- Measure further with steadier methodology.
- Revise the bottleneck hypothesis.
- Keep the simpler version if refactoring lacks proven benefit.
- Spin performance investigation out of a long-open refactoring PR.

**Never fabricate unmeasured percentage gains.** Without enough data, mark "unproven" rather than coloring the criterion green.

## 14. Avoid Optimizing the Wrong Metric

An important measurement principle: **when a metric becomes an independent target, people optimize the metric without improving real quality**.

| Metric Chased Alone | Misguided Optimization | What Actually Needs Verification |
| --- | --- | --- |
| Fewer lines of code | Compressed expressions, dropped validation | Clear intent, right contracts and edge cases |
| Fewer classes | Stuffing all duties into one service | Sensible coupling, modifiable boundaries |
| Fewer dependencies | Global state or hidden internal I/O | Explicit, injectable, testable dependencies |
| 100% line coverage | Tests executing lines without asserting contracts | Tests capable of catching important bugs |
| Low cyclomatic complexity | Pushing branches into opaque dynamic config frameworks | Real decision complexity kept under control |
| Lower p50 | Ignoring p99 and timeouts | Experience and SLOs across critical request groups |
| Fewer queries | Merging into one heavy query starving DB RAM | Total workload cost, latency, and correctness |
| Zero duplicate lines | Merging two independent policies into one helper | Shared knowledge has one clear owner |

Instead of "reduce line count", use "a promo-threshold change touches no I/O layer and never diverges across flows".

## 15. Stopping Too Early Is Also a Problem

Caution must not become an excuse to abandon accepted work halfway.

### Example 1 — Renaming Only While Skipping the Root Cause

An **OrderManager** class checks permissions, calculates prices, calls payment gateways, and emits events. The goal is **testing price calculation standalone**. The team renames it **CheckoutCoordinator**, adds comments and formatting, yet still cannot test pricing without instantiating four dependencies.

**Conclusion:** Nicer formatting/naming, yet **goal unmet**. Stopping with a done claim misleads everyone.

### Example 2 — Adding Tests While Leaving Two Rule Sources

Two services compute free-shipping thresholds separately. The team adds identical tests to both, yet each keeps its own literal.

**Conclusion:** Tests catch some drift, yet policy edits still touch two places. If the goal was cutting sync update cost, address **rule ownership** or contract sync, not just test count.

### Example 3 — Splitting Methods Without Reducing State Coupling

A long method splits into ten private methods all reading/writing the same set of mutable fields. Readers must still track shared state and call order to follow one action.

**Conclusion:** Code may be shorter per method, yet **independent reasoning and modifiability remain unproven**. Revisit data boundaries, invariants, and responsibilities.

### Example 4 — Measuring Only New Code, Not the System

A calculation improves with a new data structure in a microbenchmark, yet the API remains bottlenecked on connection pools. The original goal was lowering API p99.

**Conclusion:** Local improvement achieved, yet improvement **at the committed level** remains unproven.

## 16. When Stopping Too Late Creates New Costs

### 16.1. "While We're Here" Turns Into System Redesign

A refactoring meant to remove duplicated conditions in two places ends up:
- Renaming all DTOs.
- Writing a rule registry framework.
- Adding unused adapter layers.
- Migrating existing data into new structures.
- Changing message schemas.
- Changing transaction mechanics.

Each new decision warrants independent discussion. Bundling all expands regression surface, slows review, and blocks rollback.

### 16.2. Abstracting for Non-Existent Variants

When only one fixed policy exists, adding **PolicyFactory**, **PolicyProvider**, **PolicyRegistry**, and a DSL to "future-proof" forces newcomers through multiple layers before seeing the real formula.

Without evidence of imminent variants, one clearly named policy class with solid tests is a **better stopping point**.

### 16.3. Rewriting Familiar Constructs Into a New Style

There is no technical reason to convert every loop to Streams, every class to records, or every `if` to pattern matching solely because new Java features exist.

If existing code is clear, right, tested, and outside the improvement goal, style rewrites generate diff noise without cutting risk. **Consistent conventions** matter, yet handle them under separate scope and plans.

### 16.4. Dragging Out Refactoring Loses Real Validation Opportunities

A PR open for weeks constantly conflicts with teammates' edits, increases merge risk, and ages out of alignment with original goals. Smaller PRs with individual criteria gather step-by-step evidence and let you stop when enough is achieved.

## 17. Rules for Deciding Stop, Continue, or Roll Back

A brief review can ask four questions:

1. **Does the original problem still occur within defined scope?**
2. **Do behavioral evidence and guardrails still pass?**
3. **Which concrete risk does the next edit address?**
4. **Do extra benefits outweigh cost, scope, and risk?**

From there come four choices:

| Situation | Decision | What to Document |
| --- | --- | --- |
| Goal met, contract intact | **Stop** | Evidence, scope, and limits |
| Goal unmet, yet small clear path remains | **Continue with control** | Next step, new criteria, risks |
| Goal unmet, cause needs deeper study | **Narrow/pause to measure or spike** | Unknown questions, data collection plan |
| Regression, bad data, or risk exceeds limit | **Fix or roll back** | Impact, recovery path, verification |

Stopping or rolling back **is not automatically failure**. If evidence fails to support a refactoring hypothesis, halting before overcomplicating the system is a responsible engineering decision.

### Distinguish Stopping Scope From Ignoring Technical Debt

You can complete a refactoring meeting **"extract policy for testing"**, while the system still carries **debt in DB transactions or API versioning**. Log those separately and prioritize on their own merits rather than dragging everything into one PR.

Never use "we stopped refactoring" to ignore an active outage or security breach. Those require dedicated remediation per severity.

## 18. Stopping Points in Large Refactorings or Multi-Phase Migrations

Migrating from direct repositories to an adapter layer may span weeks, modules, and deployments. If the sole exit criterion is "all modules migrated", it is hard to tell when any piece is safe to merge.

Set **milestones with individual evidence**:

| Phase | Goal | Phase Stopping Point |
| --- | --- | --- |
| **1. Protect behavior** | Characterization/contract tests for current paths | Tests cover critical paths and known bugs |
| **2. Define port contract** | Domain model free of specific driver APIs | Domain builds/tests without drivers; port contract clear |
| **3. Migrate one caller** | One flow runs through new adapter | Flow unit/integration tests and observability pass |
| **4. Migrate remaining callers** | Zero direct driver usage in scope | Usage audit, regression tests, controlled rollout |
| **5. Remove old path** | Avoid keeping two redundant implementations | Zero old consumers remain; rollback/migration meets requirements |

Each phase can stop independently for review, measurement, and risk containment. If data shows the approach falters, the team can pivot early instead of forcing an ill-suited architecture to completion.

### Feature Flags and Rollout

For operationally risky edits, **feature flags**, canaries, or shadow comparisons help observe behavior before shifting 100% traffic. Yet they carry costs:
- Two coexisting paths require retirement tracking.
- Ensure shadow mode never triggers side effects twice.
- Comparison metrics need consistent sources and rules.
- Plan flag and old-code removal once stabilized.

Thus, exit criteria can include **"new path meets SLO and contract; old path removed post-rollout"**, rather than just "added feature flag".

## 19. When Should Before/After Behavior Be Compared With Real Data?

Manual or unit tests often miss legacy constraints, especially on historical data. Sometimes you can compare **before and after outputs** across a controlled dataset.

Examples:
- Calculating invoice totals across orders with varied discounts, taxes, and refunds.
- Comparing old/new parsers on malformed inputs.
- Comparing result sets of optimized SQL queries.
- Comparing API serialization across versions.

### Reliable Comparison Process

1. **Define data scope:** representative of normal, boundary, old, and anomalous records.
2. **Protect sensitive info:** use authorized data only, access-controlled and policy-compliant.
3. **Define comparison rules:** which values must match exactly vs. which may differ per approved rules.
4. **Control time and dynamic inputs:** price lists, current timestamps, random IDs, or external state must be pinned.
5. **Never execute side effects twice:** especially payments, emails, inventory, and DB writes.
6. **Log differences:** classify diffs into legacy bugs, intentional changes, or regressions.
7. **Conclude only when diffs are explained sufficiently for the risk level.**

**Caution:** If the old version had bugs, old outputs are not the right standard. Comparison reveals **changes**; the business contract decides which changes are right.

## 20. Quantitative Metrics and Qualitative Evidence Complement Each Other

Some improvements can be counted:
- Spots edited when changing a policy.
- Direct domain dependencies on infrastructure libraries.
- Queries or network calls per request.
- p95/p99 latency and allocations at fixed workload.
- Module build/test time after splitting boundaries.

Some improvements require scenario and review evaluation:
- Do class names express responsibilities?
- Can someone unfamiliar with the code find where a rule lives?
- Do tests express boundary cases and errors clearly?
- Can an expected edit be made without understanding unrelated parts?
- Did abstractions reduce assumptions or just add indirection?

**Do not turn qualitative evaluation into unsupported assertions.** Use **task-based review**: hand a concrete change scenario to reviewers and see if they find the edit spot, tests, and dependencies. When feasible, test with two developers not involved in writing the refactoring.

This does not require a formal study per PR. One sharp review question often suffices: **"If thresholds change tomorrow, where does a newcomer edit and how do they know they got it right?"**

## 21. Documenting the Stopping Point in a Pull Request

A PR description can follow this structure:

~~~text
GOAL
Extract discount policy from CheckoutService for standalone testing
and avoid editing logic directly inside the I/O layer.

BEFORE
- Discount logic lived inside checkout method alongside price lookup and save.
- Discount tests required configuring catalog/store.
- Exact-threshold and rounding cases lacked dedicated tests.

AFTER
- DiscountPolicyV1 owns threshold/rate/rounding.
- CheckoutService sums subtotal, invokes policy, and saves result.
- Public API, price lookup, and order persistence unchanged.

EVIDENCE
- Unit tests: below/at threshold, non-preferred, rounding, invalid input.
- Service tests: accurate total, saved once, bad catalog price does not save.
- Build/integration checks: [record actual executed commands and outputs].
- Diff review: no out-of-scope contract changes.

STOPPING POINT
Goal of separating policy and verifying behavior is met.
Not adding factory/registry until a second policy exists.

REMAINING LIMITS
- Adapter/DB transactions protected by separate integration tests.
- Tax and shipping policies remain outside this PR.
~~~

This template forces authors to separate **measured results** from **unverified items**. Never write "PASS" for unexecuted builds, integrations, or benchmarks; if environment limits prevented running them, note missing evidence and hand off verification to the right step.

### How to Log Remaining Work?

If you spot another issue during refactoring that does not belong in the PR, log a backlog ticket:
- Concrete problem and impact.
- Related scope.
- Why it sits outside the current goal.
- Initial evidence/risk.
- Trigger conditions or owner.

Avoid scattering dozens of vague `TODO`s like "clean more". Open follow-up items only for **clear problems and clear benefits**.

## 22. Case Study: Order History API

An order-history export API slows down as an enterprise customer's data grows. The team spots an **N+1** query: for each order line, code queries customer info again. The refactoring goal is **eliminating per-line queries**, without altering responses or creating new memory risks.

### Before Refactoring

For 100 orders, the system executes one list query plus roughly 100 sub-queries. Illustrative only: exact query counts depend on ORM, caches, and code.

The team plans to fetch needed data in one sensible query or load in batches.

### After First Change

The team achieves:
- No more per-line sub-queries for the same need.
- Response contract and item ordering hold in defined tests.
- Representative scenario query count drops from scaling with line count to batch-bounded counts.
- API p95 improves in load tests with matching data and config.
- p99 and memory stay within agreed guardrails.

Someone suggests also switching from ORM to raw JDBC, migrating the API to GraphQL, and building a distributed cache.

### Should You Continue?

If the original goal was **eliminating N+1** and guardrails hold, the team has solid grounds to **stop**. New proposals need their own requirements and evidence.

However, if measurements show the new solution creates an **oversized join** degrading p99 for customers with skewed data, **stopping criteria are not yet met** despite lower query counts. Investigate fan-out, payload sizes, pagination, or better batching.

### Lessons From the Case Study

- "Fewer queries" is not the final goal if user experience and resources worsen.
- "N+1 gone" can be structural evidence, yet still needs testing on realistic workloads.
- Successful refactoring is no excuse to alter unrelated architecture.
- Stopping points rest on **satisfied conditions**, not subjective satisfaction with code freshness.

## 23. Case Study: Overgrown Business Service

A **CustomerAccountService** class has 1,200 lines covering:
- Validating account data.
- Checking permissions.
- Computing credit limits.
- Calling payment gateways.
- Writing audits.
- Formatting API responses.

The team sets a goal: **change credit-limit rules without modifying or executing payment, audit, and HTTP dependencies**.

### An Appropriate Refactoring Step

Extract **CreditLimitPolicy** accepting validated data and returning a clearly named decision. The service retains orchestration and permission checks at appropriate boundaries.

Evidence to stop:
- Policy unit tests never instantiate payment clients or audit repositories.
- Changing one limit touches only the policy and its tests.
- Service tests confirm payment/audit commands never fire upon rejection.
- API/contract tests confirm responses and errors remain unchanged.
- No out-of-scope protocol or transaction changes occurred.

### An Unnecessary Next Step

Immediately splitting the remaining 1,200 lines into 50 classes just to keep every class under 30 lines rarely helps. Ask whether **the remaining code contains the same friction blocking upcoming requirements**. If not, that is a separate proposal.

### What If a Security Flaw Is Found?

If while extracting the policy the team discovers a payment path skipping authorization checks, that is a **safety risk requiring separate classification and remediation per severity**. Never treat it as an optional style tweak or declare safe completion merely because the initial refactoring goal succeeded.

## 24. Checklist Before Concluding a Refactoring

Review as a team, not just formatter results.

### Goal and Scope
- [ ] Initial problem and reason to change are clearly documented.
- [ ] Exit criteria are concrete enough for others to evaluate.
- [ ] Edited code stayed within scope, or expansions were justified.
- [ ] No edits added merely "while we're here" without proven benefit.

### Behavior and Safety
- [ ] Key boundary cases and business error paths tested.
- [ ] APIs, schemas, historical data, and side effects unchanged unintentionally.
- [ ] Permissions, transactions, concurrency, or idempotency guarded at right layers where relevant.
- [ ] Discovered regressions or deviations fixed, explained, or rolled back.
- [ ] Zero "PASS" labels assigned to unexecuted checks.

### Improvement Evidence
- [ ] Compared against a fitting baseline.
- [ ] Evidence ties to the real goal: modifiability, coupling, correctness, or performance.
- [ ] Proxy metrics are not substituting for contracts.
- [ ] Guardrails like p99, error rates, and resources did not breach limits.
- [ ] Reviewers can identify rule ownership and how to make the next edit.

### Handoff and Closure
- [ ] Remaining limits recorded if any.
- [ ] Follow-up work spun into tickets with rationale and owners.
- [ ] Rollback/migration evaluated if operational changes exist.
- [ ] PR and tests stay small enough to inspect cleanly.
- [ ] Stopping decision explained with evidence, not gut feel.

Checklists support **risk-based judgment**. Renaming a local variable needs no migration plan or benchmark; altering critical transactions demands much deeper scrutiny.

## 25. Common Thinking Traps About Stopping Points

| Claim | Problem | More Accurate Mindset |
| --- | --- | --- |
| "Stop only when zero code smells remain." | No codebase lacks potential improvements | Stop once goal is proven and remaining risk is managed |
| "All tests green means done." | Tests may miss contracts or integration paths | Require both goal evidence and guardrail checks |
| "40% fewer lines is success." | Can hide increased implicit complexity | Judge comprehension, modifiability, and behavior |
| "Fixed one class, now fix all similar ones." | Unnecessary scope expansion | Distinguish shared knowledge from syntactic similarity |
| "Interfaces make everything extensible." | Interfaces without variants add pointless indirection | Add abstractions when real substitution needs exist |
| "Faster benchmark means faster API." | May have optimized a non-bottleneck | Measure at the committed system level |
| "Never stop until architecture is perfect." | Architectures always trade off and contexts evolve | Use problem-specific exit criteria |
| "A failing refactoring step must be pushed through." | Escalates cost and risk | Re-evaluate hypothesis, narrow scope, or roll back |
| "Stopping means no need to note leftover debt." | Next person misreads completeness | Record unaddressed scope and clear triggers |
| "Stopping refactoring means ignoring spotted bugs." | Severe risks need dedicated remediation | Classify and resolve per impact severity |

## 26. Practice Exercises

### Exercise 1 — Writing Exit Criteria

An **InvoiceService** computes tax and persists to DB. The team wants to extract tax math into a component testable standalone.

Write at least five criteria covering:
- Structural goal.
- Tax calculation and rounding boundary cases.
- Boundaries that must not change.
- How to prove tax math has zero I/O dependencies.
- Stopping conditions avoiding needless abstractions.

*Hint:* One pure policy with tests, service preserving persistence and API contracts; no need to rewrite the whole repository.

### Exercise 2 — Tests Green Yet Goal Unmet

Two services implement free-shipping conditions separately. The team fixes a comparison operator bug and adds unit tests to each service. Both suites are green.

**Can you stop**, if the goal was "reduce risk of the two services diverging when thresholds change"? Explain using both evidence types: **current correctness** and **future modifiability**.

*Hint:* Green tests guard some current cases; keeping two formula owners still poses a risk during synchronized updates.

### Exercise 3 — Over-Refactoring

After extracting a well-tested discount policy, a teammate proposes:
- Creating five interfaces.
- Adding factories and a plugin registry.
- Converting all DTOs to inheritance.
- Switching to a different database technology.

List questions to demand before expanding scope. Pick one proposal that might hold future value and describe **what evidence would justify it as a separate task with clear goals**.

### Exercise 4 — Measuring Performance Gains

An endpoint has p95 = 270 ms, p99 = 1,500 ms at 300 req/s. After refactoring, p95 = 230 ms yet p99 = 2,100 ms. The stated goal is p95 under 250 ms **without significantly worsening p99**.

Determine which conditions pass, which fail, what needs further analysis, and why completion cannot be declared on p95 alone.

*Hint:* Tail latency and data skew may be shifting; inspect config, error rates, hot keys, and measurement variance.

### Exercise 5 — Preserving Legacy Behavior

While refactoring a fee module, before/after comparison reveals a discrepancy right at the threshold. Old code uses **>**, new code uses **>=**.

State:
- How must the business contract be verified?
- When is this a bug fix rather than pure refactoring?
- Which tests are needed?
- How should the edit be noted in the PR and communicated to callers?

*Hint:* Never treat legacy output as truth solely because it lasted a long time.

### Exercise 6 — Stopping After a Small Change

A 900-line service mixes authorization and payments. This round's goal is preventing authorization policy edits from touching payment code. The team extracted **AuthorizationPolicy** with unit/integration tests guarding payment flows.

A member proposes splitting the entire service into classes under 50 lines. Write a code review comment stating:
- Evidence the goal is met.
- Why wider edits lack justification.
- What condition would warrant revisiting a new refactoring.

### Exercise 7 — Defining Milestones

An API v1 to v2 migration must keep legacy clients working for three months. Split into small milestones, each with **goal, evidence, rollback**, and **stopping point**. Explain when v1 can be deleted without guessing "nobody calls it anymore".

### Exercise 8 — Writing a PR Description

Pick a real code smell in your learning project and write a PR description following: **problem – baseline – goal – guardrails – evidence – stopping point – remaining limits**. No live repo edits needed; focus on decision verifiability.

## 27. Knowledge Self-Check

**Question 1.** Does 30% shorter code after refactoring prove higher quality?

*Answer:* No. Line counts do not describe contracts, coupling, understandability, or regression risk. Evidence must tie to the initial problem.

**Question 2.** Why are green unit tests insufficient to declare a refactoring successful?

*Answer:* Unit tests cover only written cases and may miss integration, side effects, or structural goals. You need both behavior preservation and improvement evidence.

**Question 3.** When should you stop refactoring an extracted policy?

*Answer:* When contracts and edge cases are verified at suitable levels, policy ownership is clear, callers invoke the right policy, and no justified benefit remains for wider edits within current scope.

**Question 4.** If refactoring improves p95 yet p99 breaches guardrails, can it be called complete?

*Answer:* No. Investigate tail latency, validate measurements, and fix or roll back the regressing change before declaring pass.

**Question 5.** Must a good stopping point always rely on quantitative metrics?

*Answer:* No. For design quality, evidence of dependency boundaries, rule ownership counts, and standalone testability can fit. Yet evidence must remain verifiable, not mere preference.

**Question 6.** If a severe security flaw is spotted after meeting the refactoring goal, can it be ignored because "we stopped"?

*Answer:* No. That risk must be classified and resolved via security/remediation processes. Stopping points do not excuse unsafe behavior.

**Question 7.** Why distinguish baseline from target?

*Answer:* Baseline captures pre-edit state; target describes desired state. Without a baseline, claiming real improvement is hard; without a target, knowing when to stop is hard.

**Question 8.** Do more interfaces and factories always make systems easier to change?

*Answer:* No. Without real variation or independent reasons to change, extra indirection adds reading overhead and coupling. Demand proof of need and benefit.

**Question 9.** Why document remaining limits after finishing a refactoring?

*Answer:* So the next maintainer knows what was proven, what went untested, and which issues need separate review; prevents mistaking "goal complete" for "all technical debt eliminated".

**Question 10.** When is stopping prior to reaching the goal the right decision?

*Answer:* When the improvement hypothesis no longer holds, cost/risk outstrips benefit, or regressions require diagnosis/rollback. Document the decision alongside evidence and next steps.

## Key Takeaways

**Stopping once the improvement goal is proven** is core to responsible refactoring. Before editing, state the root problem, baseline, desired outcome, and contracts that must not break. During edits, move in small steps, check **correctness and guardrails**, and measure or evaluate **real benefits** at the right level. Once the goal is met and further expansion lacks proven benefit, **stopping at the right spot** limits regression radius, keeps PRs reviewable, and frees capacity for higher-priority work. If evidence falls short or new risk surfaces, **re-measure, narrow scope, fix, or roll back** instead of pushing forward by inertia. Good refactoring need not make every line "perfect"; it makes the system **more reliable, understandable, and easy to change per a confirmed goal**.
