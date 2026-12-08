# Synergies and Trade-Offs Among Quality Criteria

In a software system, quality is not a single number. Code that runs accurately yet is hard to change can still slow a project down; highly readable code that corrupts data remains unreliable; a performance optimization can make behavior hard to verify. Therefore, evaluating quality requires looking at **how criteria influence one another** rather than trying to maximize each criterion in isolation.

This lesson belongs to the **Quality Dimensions** chapter of **CODE_QUALITY_FUNDAMENTALS**. The module's goal is understanding the attributes that determine whether source code is **reliable, understandable, and easy to change**. Here, we identify synergistic relationships, conflicting trade-offs, and how to make evidence-based trade-off choices with Java examples.

## 1. Quality Criteria Co-Exist in Every Decision

Common quality dimensions include:

| Criterion | Practical question | Typical evidence |
| --- | --- | --- |
| **Correctness** | Do outputs and system state obey requirements and business rules? | Tests with normal cases, boundaries, business invariants |
| **Reliability** | Does the system continue delivering expected behavior under examined operating and failure conditions? | Error rates, recovery capability, fault testing, monitoring |
| **Security** | Are data, access rights, and resources protected against unauthorized actions? | Authorization checks, security testing, dependency reviews |
| **Performance and resource efficiency** | Does it meet time, throughput, memory, and resource-cost targets? | p95/p99 latency, throughput, CPU, heap, benchmark results |
| **Readability** | Can others grasp intent, processing flow, and key conditions? | Reviews, clarity of names, structure, necessary documentation |
| **Maintainability and modifiability** | Can a requirement change be made safely with controlled blast radius? | Edit time, coupling, dependencies, number of edit points |
| **Testability** | Can behavior be isolated, input data controlled, and outputs observed? | Deterministic tests, easy fixture setup, few external dependencies |
| **Observability** | When the system errs or slows, are signals sufficient to understand causes? | Appropriate logs, metrics, traces, correlation IDs |
| **Simplicity** | Does the solution avoid unnecessary mechanisms and assumptions? | Concepts to grasp, logic branches, proportional complexity |

These criteria differ in **what they measure** and **when they show up**. A test verifies behavior on tested cases; it does not automatically prove security against every attack. Fewer lines of code do not automatically prove maintainability either.

To talk about "synergy" or "conflict," specify the **context**, **compared options**, and **nature of the change**. For example, adding input validation may add tiny processing time while cutting bugs and helping operators see where bad data entered. Conclusions must rest on actual impact, not just criterion labels.

## 2. Four Relationships to Distinguish

### 2.1. Mutual Reinforcement (Synergy)

One change improves multiple criteria simultaneously.

Example: separating shipping-fee calculation from database calls can make rules **easier to read**, **easier to test**, and lower the risk of breaking data connections when editing business logic. Using a meaningful name like **freeShippingThresholdVnd** instead of scattered **500_000** literals also improves readability and safe change together.

Synergy is not automatic: splitting into too many tiny layers can force readers across excessive files without adding clarity.

### 2.2. Conflict or Trade-Off

An option improves one criterion while worsening another under **a specific condition**.

Example: caching product prices cuts query counts and can improve latency, yet if prices change without timely cache invalidation, correctness suffers. Fixing that requires consistency policies, expiration, or versioning, typically increasing complexity.

A trade-off does not mean "to be fast, you must be wrong." It means **a particular option shifts cost or risk onto another dimension**; a better option for both may still exist.

### 2.3. Apparent Conflict

Sometimes two goals only look contradictory because the initial design was suboptimal or the measurement was flawed.

Example: an expression cramming multiple operators onto one line is not necessarily faster than a few clear statements; the Java compiler routinely optimizes equivalent structures. Naming variables and extracting small helpers can boost readability without noticeable performance difference. Conclusions require measuring on critical paths.

### 2.4. Trade-Offs Evolve with Time and Scale

A decision can be great early on yet turn into a burden once data, team size, or requirements grow. Conversely, premature abstraction incurs upfront cost before reuse value materializes.

Example: an internal app initially has one data source; adding generic interfaces for ten source types before any need arises reduces simplicity. Once multiple sources with independent rules genuinely integrate, that boundary makes changes safer.

## 3. Map of Common Criterion Relationships

| Criterion pair | Typical relationship | Mechanism of influence | Conditions to watch |
| --- | --- | --- | --- |
| Readability ↔ Maintainability | Usually synergistic | Clear intent shortens comprehension time before edits | Verbose code or over-fragmentation can backfire |
| Testability ↔ Correctness, reliability | Usually synergistic | Easy to write boundary tests and catch regressions | Poor-quality tests can breed false confidence |
| Module boundaries ↔ Modifiability | Usually synergistic | Limits dependency scope, separates responsibilities | Too many abstractions add navigation cost |
| Input validation ↔ Reliability, security | Usually synergistic | Rejects invalid data early | Distinguish boundary checks from pointless duplicate checks |
| Detailed logging ↔ Diagnosability | Usually synergistic | Provides facts to investigate production bugs | Risks exposing sensitive data and increasing I/O |
| Caching ↔ Latency, consistency | Can conflict | Cuts queries, yet data may go stale | TTL, invalidation, and data versioning must be clear |
| Parallelism ↔ Throughput, determinism | Can conflict | Multiple tasks run concurrently; order harder to reproduce | Race conditions, lock contention, idempotency |
| Reuse ↔ Simplicity, independence | Can conflict | Consolidates logic to cut duplication, yet adds shared coupling | Abstract only when semantics and change cadence truly align |
| Defensive copying ↔ State isolation, memory | Can conflict | Prevents unintended mutation, yet raises allocations | Measure on large data or hot paths |
| Security controls ↔ Latency / convenience | Can conflict | Auth, encryption, authorization carry execution cost | Never weaken mandatory protections just to win a benchmark |

Rows in this table are **hypotheses to test**, not laws. On one path, caching can cut both latency and database load, making the system steadier; on another path, it can cause stale-data bugs. The same technique yields different outcomes because requirements and system boundaries differ.

## 4. Synergy: Greater Clarity Can Make Changes Safer

Consider a discount function. Business goal: VIP customers get 10% off on orders of 1,000,000 VND or more. For illustration, money is integer VND and order total is non-negative.

A terse yet hard-to-read version:

~~~java
static long discount(long x, boolean y) {
    return y && x >= 1_000_000 ? x / 10 : 0;
}
~~~

The code may work on valid inputs, yet names **x** and **y** force readers to guess, and boundary conditions plus negative-value behavior are not clearly expressed.

This can be improved without adding architectural layers:

~~~java
final class DiscountPolicy {
    private static final long VIP_MINIMUM_ORDER_VND = 1_000_000L;

    static long discountVnd(long orderTotalVnd, boolean isVip) {
        if (orderTotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Order total must not be negative");
        }

        boolean eligibleForVipDiscount =
                isVip && orderTotalVnd >= VIP_MINIMUM_ORDER_VND;

        return eligibleForVipDiscount ? orderTotalVnd / 10 : 0;
    }
}
~~~

This change supports multiple criteria at once:

- **Readability:** variable and constant names reveal the business policy.
- **Correctness:** rejects negative inputs per assumptions; the 1,000,000 threshold condition is stated explicitly.
- **Testability:** pure method with deterministic inputs and outputs, no external calls.
- **Modifiability:** if the threshold changes, one place expresses the policy.

A few JUnit 5 tests can lock in the key behaviors:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    @Test
    void appliesDiscountAtBoundaryForVip() {
        assertEquals(100_000L,
                DiscountPolicy.discountVnd(1_000_000L, true));
    }

    @Test
    void doesNotApplyBelowBoundary() {
        assertEquals(0L,
                DiscountPolicy.discountVnd(999_999L, true));
    }

    @Test
    void doesNotApplyForNonVip() {
        assertEquals(0L,
                DiscountPolicy.discountVnd(1_000_000L, false));
    }

    @Test
    void rejectsNegativeTotal() {
        assertThrows(IllegalArgumentException.class,
                () -> DiscountPolicy.discountVnd(-1L, true));
    }
}
~~~

This exemplifies **synergy**: greater clarity and verification make edits less risky. Still, the test suite only confirms written cases; if the business specifies different rounding or needs handling beyond type limits, corresponding requirements and tests must be added. Never conclude "100% bug-free" from a few cases.

## 5. Conflict: Optimizing Latency While Risking Stale Data

A service reads product prices from a data source. To lower latency, the team adds a cache.

~~~java
import java.math.BigDecimal;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class NaivePriceService {
    private final Map<String, BigDecimal> cache =
            new ConcurrentHashMap<>();
    private final PriceRepository repository;

    NaivePriceService(PriceRepository repository) {
        this.repository = repository;
    }

    BigDecimal currentPrice(String sku) {
        return cache.computeIfAbsent(
                sku, repository::loadCurrentPrice);
    }
}

interface PriceRepository {
    BigDecimal loadCurrentPrice(String sku);
}
~~~

The cache reduces queries for the same **sku**. Yet **computeIfAbsent** loads only once and never refreshes when the source updates. If the requirement is "displayed price must reflect the active price-table version," this option creates business bugs despite low latency.

Clarify the contract before fixing:

- How stale is a price allowed to be at most?
- Which timestamp's price must an order use: view time, placement time, or confirmation time?
- Who publishes price updates and how do instances learn about them?
- How must the cache handle memory limits, expiration, and concurrent load?

One option is caching by **immutable catalog version**, provided the data source truly supports querying prices by version:

~~~java
import java.math.BigDecimal;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

record PriceKey(String sku, long catalogVersion) {}

interface VersionedPriceRepository {
    BigDecimal loadPrice(String sku, long catalogVersion);
}

final class VersionedPriceService {
    private final ConcurrentMap<PriceKey, BigDecimal> cache =
            new ConcurrentHashMap<>();
    private final VersionedPriceRepository repository;

    VersionedPriceService(VersionedPriceRepository repository) {
        this.repository = repository;
    }

    BigDecimal priceAt(String sku, long catalogVersion) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (catalogVersion < 0) {
            throw new IllegalArgumentException(
                    "catalogVersion must not be negative");
        }

        PriceKey key = new PriceKey(sku, catalogVersion);
        return cache.computeIfAbsent(
                key,
                k -> repository.loadPrice(k.sku(), k.catalogVersion()));
    }
}
~~~

**Conditions for this example to be valid:** **catalogVersion** represents a consistent snapshot, versioned price data is immutable, and callers know which version applies. If those conditions do not hold, putting the version in the cache key **does not solve correctness**. This is also illustrative code only; an unbounded cache can grow endlessly, so a real system needs size bounds/eviction or a corresponding solution.

Lesson learned: you can achieve both **performance** and **consistency** through an explicit data contract, at the accepted cost of **design, operational, and memory overhead**. A good decision satisfies the required consistency level, backed by tests and real load measurements.

## 6. Another Conflict: More Observability Can Raise Security Risk

Logs aid debugging, operations, and anomaly detection. Yet logging entire requests can accidentally capture:

- Passwords, access tokens, or API keys.
- Personal identifiers, card numbers, or sensitive data.
- Large payloads increasing I/O, storage cost, and response latency.
- Excessive duplicate messages obscuring real signals.

A common solution is **logging selected fields needed for investigation** instead of whole payloads:

~~~java
// Illustration: do not log tokens or payment details.
logger.info("orderAccepted orderId={} result={}",
        orderId, "ACCEPTED");
~~~

Even **orderId** must be evaluated against data policies and log access permissions. Prefer non-PII correlation IDs, mask regulated fields, and enforce retention limits. When deeper debugging is needed, raising log levels should be controlled, time-bounded, and access-checked.

Here **observability** and **reliability** reinforce each other, yet carry risks for **security/privacy** and **performance**. A sound approach preserves needed diagnostic info without leaking data or imposing unnecessary resource overhead.

## 7. Reuse and Simplicity: Cutting Duplication Does Not Always Cut Change Cost

Two functions sharing a few similar lines may represent two independent concepts:

- One service calculates **order cancellation fees** per customer contract.
- One service calculates **return restocking fees** per warehouse policy.

Today both apply a 5% rate. Putting them into one "shared fee calculator" merely because the formula matches can force changes for one business rule to edit shared logic and break the other.

The right choice depends on the **reason for change**:

| Observation | Action to consider | Rationale |
| --- | --- | --- |
| Both snippets implement the exact same business rule and must stay synced | Centralize the rule, share tests | Cuts risk of missing one edit site |
| Both coincidentally share a formula yet follow independent policies | Keep separate, tolerate minor duplication | Avoids unwanted coupling |
| Two data-retrieval paths share the same contract | Abstract when source swapping is needed | Aids testing and implementation changes |
| Only one implementation exists with no expansion signals | Keep design simple, document assumptions | Avoids premature layers |

**DRY (Don't Repeat Yourself)** should focus on duplicating **knowledge or rules** rather than character-by-character text. Conversely, keeping things separate by duplicating the exact same real rule increases technical debt. Evaluate reuse versus maintainability in change context.

## 8. Parallelism: High Throughput Can Complicate Testing and Diagnosis

Suppose a job sequentially processes 10,000 independent tasks. Running tasks concurrently can raise throughput if most time goes to I/O waits. Yet if tasks update a shared balance or aggregate record without proper synchronization, the system risks **race conditions**.

Parallelism introduces new costs:

- Shared state and unpredictable execution order.
- Hard-to-reproduce bugs dependent on scheduling.
- Timeouts, retries, and duplicate processing causing business errors.
- Locks, coordination, and resource contention preventing expected throughput gains.

Do not pick concurrency purely from CPU core counts. Check whether tasks are independent, what consistency is required, where resource bottlenecks lie, and how retries behave. For data-writing flows, transactions, conditional updates, locks, or **idempotency** must match the data and platform.

An effective compromise can be **parallelizing pure computation** while keeping **state-update points** controlled. That improves throughput while keeping correctness and testability manageable.

## 9. Setting Priorities: Mandatory Constraints vs. Optimization Goals

Reasoned trade-offs usually begin by separating two kinds of targets.

**Mandatory constraints (must-have):** requirements that must never be violated. Examples: data must be properly authorized, money never miscalculated, outputs satisfy API contracts and required storage rules. Never trade an explicit constraint violation for a few milliseconds of latency.

**Optimization goals (optimize):** targets improved within those constraints. Examples: cutting p95 latency from 350 ms to 200 ms, shrinking heap footprint, reducing time to add a new report type.

Practical ways to state criteria:

| Goal | Vague phrasing | Verifiable phrasing |
| --- | --- | --- |
| Correctness | "Fee calculation must be accurate" | "Applies exact fee policy for the specified version; passes boundary and refund tests" |
| Performance | "Really fast API" | "p95 processing latency under 250 ms at 100 req/s in the defined test environment" |
| Reliability | "Never fails" | "Job is safely re-runnable, reports errors, and creates no duplicate records under contracted retries" |
| Modifiability | "Clean architecture" | "Add a new payment method without editing logic of existing methods, apart from integration registration" |
| Observability | "Complete logs" | "Includes request ID, error type, and duration, without storing secrets or unneeded data" |

Performance numbers are **examples**; real projects must derive thresholds from user needs, infrastructure limits, and measured data.

An option only counts as an improvement if it preserves **all mandatory constraints**. Among remaining candidates, weigh build cost, complexity, change speed, and performance gains.

## 10. Method for Evaluating a Technical Trade-Off

### Step 1 — Describe the Task and Context

Is this throwaway experimental code, an internal tool, or a long-lived service? Who uses it and what is the cost of failure? Which paths are hot paths and which run rarely? Optimizations for a system handling millions of requests differ from a monthly script.

### Step 2 — Lock Constraints, Priorities, and Metrics

State mandatory requirements, desired goals, and how to measure them. Example: "never return prices from a different catalog version," "p95 under agreed threshold," "maintainers can test offline." Never use line counts or lint scores as the sole metric of maintainability.

### Step 3 — Propose at Least Two Realistic Options

Include **keeping the current approach** as a baseline, alongside one or more plausible alternatives. Note benefits, risks, dependencies, and implementation cost for each. Avoid inventing a weak strawman so your preferred option wins automatically.

### Step 4 — Gather Evidence Proportionate to Risk

Use appropriate benchmarks, contract tests, regression tests, code reviews, technical spikes, or operational data. In Java, microbenchmarks may require dedicated tools like JMH, warm-up, and sound JVM config; wall-clock timing a single run rarely suffices for performance conclusions.

### Step 5 — Compare Options and Accept Consequences Explicitly

A concise decision table can help:

| Option | Latency | Correctness | Maintenance cost | Notes |
| --- | --- | --- | --- | --- |
| Direct query, no cache | Higher, yet measurable | Latest data source per contract | Minimal mechanism | Suitable if already meeting SLO |
| Cache with no refresh policy | Likely low | Uncontrolled stale-data risk | Low initially, rises during incidents | Unsuitable if violating consistency needs |
| Versioned, bounded cache | Likely low | Verifiable per snapshot | Adds version and cache management | Consider when measurements prove value |

Remarks in the table are qualitative. For real decisions, substitute measurements gathered in identical environments and test conditions.

### Step 6 — Record Assumptions and Re-Evaluation Triggers

Example: "Keep direct queries since p95 is currently under 250 ms at production load; revisit if p95 exceeds 250 ms for 7 days or DB query count breaches budget." Specify who monitors, metric sources, and actions when triggers fire.

Review triggers are **prompts to re-analyze**, not automatic orders to deploy changes. If context shifts, re-measure and make a fresh decision.

## 11. Viewing Relationships Over Time: Today and the Next Change

Quality is not measured solely at runtime. A decision's cost also appears when adding features, handling incidents, and onboarding teammates.

Common longitudinal trade-offs:

- **Fewer abstraction layers:** increases simplicity and build speed at small scale, yet can scatter rules as features expand.
- **More abstraction layers:** isolates change in complex systems, yet raises comprehension and navigation costs if boundaries lack real need.
- **Automated tests:** costs effort upfront, reduces regression risk and verification time across future edits; tests tied tightly to implementation details hinder refactoring.
- **Configurability:** supports frequent changes when options are meaningful, yet creates hard-to-test combinatorial states if expanded without limit.
- **Early optimization:** occasionally addresses known hard limits, yet often adds complexity before bottlenecks are confirmed.

Thus, "maintainable code" means code **easy to change along likely axes of change**. Absent evidence, favor correct, simple, well-tested solutions with sensible extension points; add complex mechanisms when requirements and measurements genuinely demand them.

## 12. Practice Scenarios and Analysis Hints

### Scenario A — Enable Caching for Product Catalog?

A catalog-read API takes 180 ms at p95, while the requirement is under 300 ms. One group proposes adding complex caching to drop it to around 80 ms.

**Questions to ask:** do users genuinely need further reduction? How fresh must prices, inventory, and catalog items be? How much code, testing, memory, and cache observability must be added?

**Hint:** if the API already meets targets without a bottleneck, keeping the simpler design may win. If load is projected to climb or queries bottleneck, test caching with an explicit data contract and re-measure. Never decide from one p95 number alone.

### Scenario B — Log Raw Payloads to Investigate Errors?

Operations struggles to reproduce input bugs and suggests logging full requests.

**Questions to ask:** do payloads hold secrets or personal data? Can we log only schema version, request ID, error code, and the violating field? Who can view logs and how long are they kept?

**Hint:** improve observability with selective data, protect sensitive info, and measure I/O impact. Maximizing log verbosity does not maximize quality.

### Scenario C — Merge Two Policies Sharing a Formula?

Partner discount and internal staff discount are both currently 5%, stored in two places.

**Questions to ask:** do they share one rule source, or can they change independently? Who approves each policy? If one rises to 7%, must the other change too?

**Hint:** if inherently independent, keeping them separate supports safe change; if required to stay synced, duplication risks incomplete edits. Analyze business semantics before abstracting.

## 13. Common Misconceptions

**"Improving one criterion must worsen another."** False. Clear naming, removing redundant conditions, or separating pure logic can lift multiple criteria at once.

**"High-performance code is high-quality code."** Insufficient. You must still check correctness, security, recoverability, and adaptability to changing needs.

**"More layers mean easier maintenance."** Not necessarily. Abstractions only add value when representing meaningful boundaries that contain change.

**"Having many tests guarantees reliability."** Test count does not ensure proper risk coverage. Suites missing boundaries, real dependencies, or failure cases still let incidents slip through.

**"Just reading code tells you which option is faster."** Many performance conclusions require live execution data and sound benchmarks. Theoretically better Big-O algorithms can underperform on small inputs or real deployment overheads.

**"More metrics make decisions easier."** Too many measurements disconnected from actual needs create noise. Pick metrics reflecting desired behavior, user value, and core risks.

**"One solution fits every project."** False. Cost of failure, scale, lifespan, operational maturity, and change patterns determine each criterion's value.

## 14. Questions for Reviewing Technical Decisions

Before any "quality improvement" proposal, ask:

1. **Which criterion are we trying to raise?** State it through concrete behaviors and evidence.
2. **What must not degrade?** Record constraints on correctness, data safety, security, and compatibility.
3. **Which other criteria benefit together?** Look for chances to simplify, isolate dependencies, or raise testability.
4. **Where is cost shifted?** Complexity, memory, I/O, operational effort, onboarding time?
5. **Measured or assumed?** Separate facts, hypotheses, and projections.
6. **Does the solution fit current context?** Short-term prototype, internal tool, or long-term core service?
7. **When should we revisit?** State trigger conditions, owner, and data-collection method.

Relationships among quality criteria are **dynamic** and shift as requirements and scale evolve. Sound practice in **CODE_QUALITY_FUNDAMENTALS** means establishing inviolable constraints, prioritizing verifiable gains, accepting justified trade-offs, and recording review triggers. That way, source code remains simultaneously **reliable, understandable, and easy to change** within the context it actually serves.
