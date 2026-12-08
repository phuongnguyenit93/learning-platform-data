# Considering Rewrites Based on Cost and Risk Evidence

A pricing system has existed for many years. Discount rules are scattered across three modules, variable names are confusing, and every policy change takes multiple rounds of review. One group proposes rewriting the entire system with a new architecture. Another group wants to keep it as-is because it is still serving customers. Both sides have reasons, yet **"old code is hard to read"** and **"a rewrite will be cleaner"** are not enough to justify a major replacement project.

A rewrite can eliminate constraints that have slowed development for years. It can also erase implicit rules, compatibility behaviors, and operational knowledge that exist only in the current system. Costs do not stop at writing new code: the team must also discover behaviors, migrate data, integrate, test, deploy, and support two systems during transition.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Existing Code** chapter, this lesson focuses on **considering rewrites based on cost and risk evidence**. The goal is choosing an approach suited to proven problems while preserving required behaviors and controlling transition risk.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **old code**, **technical debt**, and **code no longer meeting requirements**; avoid assuming long-lived systems must be rewritten.
- Gather evidence on change costs, defects, operations, security, and platform limits before proposing replacement.
- Compare keeping as-is, adding controls, incremental refactoring, replacing a business slice, and a full rewrite.
- Uncover contracts and implicit behaviors of the current system via code reading, data, logs, callers, tests, and discussions with operators.
- Distinguish **behavior to preserve** from **wrong behavior to fix**, avoiding copying bugs into the new system.
- Design incremental transitions using characterization tests, contract tests, migrations, rollout, rollback, and observability.
- Present decisions grounded in lifecycle cost, impact, uncertainty, and residual risk rather than technology preferences alone.

## 1. Existing Code Is Not Automatically Bad Code

A system called **legacy** usually means it has existed for a while, is currently in use, and carries past decisions, data, or constraints. The term alone does not prove low quality. An old application can be very stable, well understood in the business, and cheap to operate; a new application built with modern tech may still lack sufficient controls for data, access permissions, or recoverability.

What must be evaluated is **which goals the current system blocks, and to what extent**:

- Does a small change require editing multiple modules and repeated manual testing?
- Are defects concentrated in certain frequently changing components?
- Can the team deploy, upgrade, or recover the system safely?
- Are there vulnerabilities or end-of-life platforms that cannot be reasonably mitigated?
- Are new requirements blocked by the current data model, protocol, or architecture?
- Do people still understand key business rules and operational procedures?

**Age is context, not sufficient evidence for a rewrite.** Decisions must start from observable problems and consequences.

### Distinguishing Three Concepts

| Concept | Meaning | What Must Be Verified |
| --- | --- | --- |
| **Existing/legacy code** | Code that already exists and may be serving the business | Who uses it, which contracts depend on it, deployment constraints |
| **Technical debt** | Choices or structures increasing future change cost/risk | Cost-generating mechanism, frequency encountered, actual impact |
| **No longer fit for purpose** | System fails to meet current requirements or constraints | Which requirement fails, whether mandatory, mitigation options |

A legacy system can carry technical debt while still being the most economical option to run. A new component may already be unfit because security or scale requirements shifted.

## 2. When Should a Rewrite Be Considered?

A rewrite is worth considering when evidence shows **in-place improvements cannot solve the problem at an acceptable cost or risk**.

Several signals:

### 2.1. Unsupported Platform or Severe Security Risk

- Critical runtime, framework, or libraries are end-of-life and cannot be upgraded compatibly.
- Security flaws or limits exist that cannot be mitigated within the current architecture.
- Authentication, encryption, or secret management fails mandatory requirements.
- Maintaining the old version creates unacceptable compliance or operational risk.

Even in this situation, **a full rewrite is not necessarily the fastest way to cut risk**. Upgrading the runtime, replacing an adapter, isolating a component, or migrating one sensitive service can resolve the issue sooner. Compare timelines and risks across options.

### 2.2. Old Structure Blocks Essential Changes

Examples:

- One business rule must be edited in multiple places and frequently drifts.
- Circular module dependencies force deploying the entire system for any single feature edit.
- Critical logic cannot be tested without connecting to multiple live services.
- The data model cannot represent new requirements without corrupting existing data or APIs.
- One frequently changed component repeatedly causes regressions in other components.

This is meaningful evidence, yet you must still ask **whether a specific boundary can be extracted and improved incrementally**. If issues concentrate in one module, replacing the whole product can unnecessarily expand scope and risk.

### 2.3. Maintenance Cost Has Become a Measurable Barrier

Useful signals:

- Median lead time to complete a similar type of change increases across periods.
- Number of modules/files touched for the same kind of request increases.
- Regression rates or rollback counts climb on related changes.
- Incident investigation and recovery take a long time due to missing observability or unclear ownership boundaries.
- Cost of supporting old environments, old builds, or unmaintained dependencies rises.
- Engineering capacity is consumed keeping the lights on rather than advancing the product.

Do not count tickets or lines of code alone. Examine **denominators, request difficulty, usage volume, and confounding factors**. Many PRs in a month may reflect active feature growth rather than worsening existing code.

## 3. When Should You Not Rewrite Yet?

Some seemingly persuasive reasons are insufficient:

- "Old code uses outdated tech" while the platform remains supported and meets needs.
- "The code isn't pretty" without identifying any cost or risk it creates.
- "New hires dislike this structure" before trying to improve docs, onboarding, or module boundaries.
- "We want a new framework" without proven business, operational, or compatibility benefits.
- "Old tests are missing," prompting a clean-slate rebuild; a new system can also lack tests if contracts remain misunderstood.
- "Rewriting will be faster than fixing" without factoring in behavior discovery, migrations, parallel operations, and user support.

Rewriting does not automatically erase technical debt. If the team carries the same responsibility splits, data models, and old assumptions onto a new stack, debt can **reappear in newer syntax**.

### Bad Smells Do Not Automatically Mean Replacing Everything

| Observed Issue | Smaller Option to Try First |
| --- | --- |
| An oversized class | Split responsibilities and add behavior-protecting tests |
| Two places duplicating rules | Extract a shared policy if they truly share the same contract |
| An old vulnerable library | Upgrade its version or swap the affected adapter |
| Hard-to-reproduce build | Standardize toolchain, dependencies, and pipeline |
| Hard-to-change database | Expand-contract migrations, split schemas or APIs |
| Unclear business flow | Trace callers, data, logs, and build characterization tests |
| A tightly coupled module | Isolate via facade/contract before replacing |

**Rewriting should be an option chosen after comparison**, not the first reflex upon seeing unpleasant code.

## 4. Gather Evidence Before Choosing

A sound decision needs at least four groups of information:

1. **Technical evidence:** dependency structure, change hotspots, complexity, data state, platform limits.
2. **Work evidence:** time to deliver similar changes, review rounds, testing effort, deployment needs.
3. **Behavioral evidence:** business defects, incidents, outputs, existing tests, rules users rely on.
4. **Operational evidence:** load, latency, error rates, recovery time, infrastructure cost, support load.

### Evidence-Gathering Table

| Question | Possible Data Sources | Limits to Record |
| --- | --- | --- |
| Which components change often? | Git history, PRs, change frequency | High churn may reflect feature development |
| How long do changes take? | Tickets, start/finish timestamps, reviews | Separate active work time from wait time |
| Where do defects cluster? | Incidents, bug reports, postmortems | Trace to root cause, not merely detection site |
| Which dependencies carry risk? | Dependency graph, build, runtime inventory | Reflection/dynamic config may not appear fully |
| What is actual behavior? | API contracts, tests, logs, data, operators | Logs miss branches; data may be sensitive |
| Can we upgrade instead of rewrite? | Runtime/dependency upgrade spikes, compatibility tests | Small spikes do not prove full-system migration |
| What is maintenance cost? | Engineering effort, infra, licenses, support | Avoid double-counting costs across teams |
| What are transition risks? | Data migration, cutover plan, rollback rehearsal | Risk often peaks at the boundary between two systems |

### Use Metrics as Signals, Not Verdicts

For example, a module with high cognitive complexity and 15 edits in 30 days may be a review-worthy hotspot. Yet if that module sits at the center of an actively growing feature, the numbers alone do not prove a rewrite is needed. Check **whether changes drag out, cause bugs, or force edits across unrelated areas**.

A low defect rate also does not prove code is risk-free if the system lacks telemetry or has very few users. When data is missing, explicitly state **insufficient evidence** instead of guessing.

## 5. Uncover Implicit Behavior of the Legacy System

One of the biggest risks in rewriting is **re-implementing only what documentation says**, while users and other systems depend on behaviors never formally written into contracts.

For example, an old API might:

- Accept a blank field and auto-fill a default value.
- Return an undocumented sort order that clients depend on.
- Round money at a specific intermediate step.
- Handle duplicate requests in a way that accidentally provides idempotency.
- Return a special error code that an external system uses to decide retries.
- Retain a quirky rule because historical data was created under it.

### How to Discover It

- Trace **callers and consumers**: web apps, mobile apps, batch jobs, partners, reports, internal tools.
- Read **code paths** from entry points to persistence or response outputs.
- Inspect schemas, migrations, sample data, and null/legacy values.
- Check logs, metrics, traces, and postmortems within authorized access.
- Talk with operators, customer support, and domain experts.
- Find existing tests, even flaky or seemingly outdated ones.
- Observe real behavior in safe test environments; never run ad-hoc write trials in production.

### Classify Behavior Before Reproducing It

| Behavior Category | How to Handle in a Rewrite |
| --- | --- |
| **Confirmed contract** | Preserve or alter per approved requirement |
| **Actual undocumented behavior** | Investigate consumers and business rules before deciding |
| **Known bug** | Do not copy automatically; document and decide how to fix |
| **Compatibility behavior needed temporarily** | Keep via adapter/versioning with a retirement plan |
| **Unused behavior** | Verify via telemetry/consumers and remove in a controlled way |
| **Unverified assumption** | Record owner and verification method |

Crucially, **do not treat every current behavior as a requirement**, yet do not delete behavior merely because documentation omits it.

## 6. Characterization Tests and Acceptance Tests Play Different Roles

When working with legacy systems, the exact right outcome is sometimes still unknown. **Characterization tests** record observed behavior of the current implementation on selected inputs, establishing a baseline to catch unintended changes.

**Acceptance/contract tests**, by contrast, verify behavior confirmed by product or contracts. The two can disagree if the legacy system has a bug.

### Java Example: Legacy Discount Rules

Suppose the legacy system computes totals like this:

1. Members get 5% off subtotal.
2. Coupons deduct another 10.00 currency units.
3. If negative, total floors at 0.
4. Rounding to two decimal places occurs only at the final step using `HALF_UP`.

This is **illustrative behavior**; before treating it as a contract, the team must confirm discount ordering and rounding rules with the business owner.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class LegacyPricingCalculator {
    public BigDecimal calculate(
            BigDecimal subtotal,
            boolean member,
            boolean couponApplied) {
        BigDecimal total = subtotal;

        if (member) {
            total = total.multiply(new BigDecimal("0.95"));
        }
        if (couponApplied) {
            total = total.subtract(new BigDecimal("10.00"));
        }
        if (total.signum() < 0) {
            total = BigDecimal.ZERO;
        }

        return total.setScale(2, RoundingMode.HALF_UP);
    }
}
~~~

A characterization test can record the observed outcome:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class LegacyPricingCalculatorCharacterizationTest {
    private final LegacyPricingCalculator calculator =
        new LegacyPricingCalculator();

    @Test
    void recordsCurrentMemberAndCouponOrder() {
        BigDecimal actual = calculator.calculate(
            new BigDecimal("100.00"),
            true,
            true
        );

        assertEquals(new BigDecimal("85.00"), actual);
    }

    @Test
    void recordsCurrentFloorAtZero() {
        BigDecimal actual = calculator.calculate(
            new BigDecimal("5.00"),
            false,
            true
        );

        assertEquals(new BigDecimal("0.00"), actual);
    }
}
~~~

The first test shows the 5% discount runs before subtracting 10.00. Reversing the order yields 85.50 instead of 85.00. The second test records flooring negative totals to 0.

**Yet a characterization test does not prove this policy is right.** If the business owner confirms coupons apply before member discounts, the first test describes a bug to fix. In that case, write an acceptance test for the new contract, document the intentional change, and avoid "protecting" old bugs merely because they existed for years.

### Principles When Writing Tests for Legacy Code

- Label clearly which tests **record current state** and which **define desired behavior**.
- Pick representative and boundary inputs, not only easy examples.
- Account for timezones, locales, processing order, rounding, nulls, exceptions, and side effects.
- When output depends on time or external data, control clocks/fixtures where possible.
- Never treat all old results as invariants; have authorized owners confirm rules.
- When dependencies block testing, start with a small seam or adapter to isolate behavior.

## 7. Compare Options Instead of Only "Keep" or "Rewrite"

There are several intermediate options:

| Option | When Appropriate | Benefits | Risks/Costs |
| --- | --- | --- | --- |
| **Keep as-is and monitor** | System is stable, issues cause no significant cost | Zero transition risk | Current debt remains |
| **Add controls** | Risk concentrates at a protectable point | Quick risk reduction, small scope | May retain hard-to-change architecture |
| **Refactor in place** | Contracts and architecture still fit, issues lie in structure | Incremental improvement, leverages running system | Needs tests and remains bound by platform |
| **Replace adapter/library** | One dependency or integration is the bottleneck | Narrow root-cause fix | API and operational compatibility |
| **Replace one business slice** | A clear capability or flow can be isolated | Learn in small scope, gradually shrink dependence | Must maintain boundary between two systems |
| **Strangler migration** | Traffic can route piece by piece to a new implementation | Phased cutover, scoped rollback | Routing, data, and observability complexity |
| **Full rewrite** | Systemic platform/architecture constraints make smaller options unviable | Coordinated model and platform overhaul | Very high scope, cost, timeline, and risk |

**No option is universally best.** Suitability depends on isolatability, timeline requirements, data risk, team capability, and the cost of running two versions.

### Suggested Decision Matrix

| Evidence | Option to Consider First |
| --- | --- |
| Minor issue, rarely changes, no notable impact | Keep as-is, monitor |
| Isolatable security flaw needing immediate patch | Patch/contain first, plan upgrade or replacement |
| Duplicated logic across a few modules sharing a contract | Refactor and consolidate responsibility |
| Legacy library or protocol blocking upgrades | Replace affected adapter or capability |
| Clear-boundary flow with controllable consumers | Replace slice by slice and shift traffic |
| All modules blocked by a data model/protocol unable to meet mandatory requirements | Evaluate broader replacement program, possibly full rewrite |

The matrix helps **frame questions**, not replace cost and risk evaluation. For example, a small component handling payments may take priority over a large, low-impact module.

## 8. Calculate Lifecycle Cost, Not Just New-Code Writing Cost

A rewrite project routinely overlooks major cost items:

- **Discovery:** reading code, interviewing, analyzing data, finding undocumented consumers.
- **Specification:** agreeing on rules, errors, compatibility, and behavioral changes.
- **Construction:** design, implementation, testing, security reviews, and documentation.
- **Integration:** APIs, databases, queues, file formats, identity, monitoring, and partners.
- **Data migration:** schema conversion, data cleansing, backfills, reconciliation, and bad-data handling.
- **Parallel operation:** infrastructure, monitoring, support, and synchronization during transition.
- **Cutover:** traffic shifting, version coordination, in-flight requests, and rollbacks.
- **Training and handoff:** operators, customer support, developers, and partners.
- **Decommissioning:** data archiving, audit compliance, revoking credentials, and tearing down infra.

Ongoing costs of keeping the old system must also be counted:

- Maintenance and bug-fixing effort.
- Infrastructure, licensing, and support costs.
- Time-to-market for new features.
- Losses from incidents or unmet constraints.
- Opportunity cost of engineers working around old structures.

### Simple Comparison Model

Compare two options over the same time horizon:

~~~text
Total option cost
  = initial implementation cost
  + operational cost over the period
  + change/maintenance cost over the period
  + expected incident and risk cost
  + transition and end-of-life cost
~~~

This is an **accounting checklist**, not a formula letting you precisely sum every risk category. Incident probabilities, damage sizes, and schedules carry uncertainty. Publish ranges, scenarios, and stated assumptions instead of fabricating false-precision ROI numbers.

### Illustrative Estimation Example

Suppose the team estimates:

| Item | Continue Improving Old System | Replace One Capability |
| --- | ---: | ---: |
| Initial effort | 20 person-days | 55 person-days |
| Related maintenance over 12 months | 35 person-days | 15 person-days |
| Integration/transition effort | 5 person-days | 20 person-days |
| Total estimated effort | 60 person-days | 90 person-days |

In this scenario, replacing the capability costs more in the first 12 months. It pays off only if additional gains — such as meeting mandatory security requirements, speeding up future delivery, or eliminating unacceptable risks — outweigh the difference. If the goal is merely trimming a few repetitive edits, improving in place may make more sense.

These figures are **reasoning examples**. Real estimates must separate engineering work, wait time, infra costs, support, and uncertainty without double-counting across teams.

## 9. Java Example: Replacing One Capability Behind a Facade

Suppose the team does not want to replace the entire invoicing application yet. They only want to replace the **pricing engine** because legacy discount rules are hard to edit. One way to lower risk is placing a stable contract at the boundary so traffic can route between old and new implementations.

### 9.1. Define the Shared Contract

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public record PricingRequest(
    BigDecimal subtotal,
    boolean member,
    boolean couponApplied
) {
    public PricingRequest {
        Objects.requireNonNull(subtotal, "subtotal");
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
    }
}
~~~

~~~java
import java.math.BigDecimal;

public interface PricingEngine {
    BigDecimal calculate(PricingRequest request);
}
~~~

This contract is a minimal illustration. Real projects must explicitly define currency, scale, tax, rounding, nullability, errors, and policy versions. Do not use a bare `BigDecimal` when multiple currencies or rounding rules can apply.

### 9.2. Adapter for the Legacy System

~~~java
import java.util.Objects;

public final class LegacyPricingAdapter implements PricingEngine {
    private final LegacyPricingCalculator legacy;

    public LegacyPricingAdapter(LegacyPricingCalculator legacy) {
        this.legacy = Objects.requireNonNull(legacy, "legacy");
    }

    @Override
    public java.math.BigDecimal calculate(PricingRequest request) {
        Objects.requireNonNull(request, "request");
        return legacy.calculate(
            request.subtotal(),
            request.member(),
            request.couponApplied()
        );
    }
}
~~~

The adapter lets callers invoke the **new contract** while still running the legacy implementation underneath. It also provides a single place to manage parameter and exception translation.

### 9.3. New Implementation

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class ReplacementPricingEngine implements PricingEngine {
    private static final BigDecimal MEMBER_FACTOR =
        new BigDecimal("0.95");
    private static final BigDecimal COUPON_DISCOUNT =
        new BigDecimal("10.00");

    @Override
    public BigDecimal calculate(PricingRequest request) {
        Objects.requireNonNull(request, "request");

        BigDecimal total = request.subtotal();
        if (request.member()) {
            total = total.multiply(MEMBER_FACTOR);
        }
        if (request.couponApplied()) {
            total = total.subtract(COUPON_DISCOUNT);
        }
        return total.max(BigDecimal.ZERO)
            .setScale(2, RoundingMode.HALF_UP);
    }
}
~~~

The new implementation shows the rules isolated in a dedicated component, yet **do not assume it is right simply because the code looks cleaner**. It requires acceptance tests grounded in approved policy, covering discount order, rounding, missing data, and monetary limits.

### 9.4. Controlled Routing

~~~java
import java.util.Objects;
import java.util.function.Predicate;

public final class PricingRouter implements PricingEngine {
    private final PricingEngine legacy;
    private final PricingEngine replacement;
    private final Predicate<PricingRequest> useReplacement;

    public PricingRouter(
            PricingEngine legacy,
            PricingEngine replacement,
            Predicate<PricingRequest> useReplacement) {
        this.legacy = Objects.requireNonNull(legacy, "legacy");
        this.replacement = Objects.requireNonNull(replacement, "replacement");
        this.useReplacement =
            Objects.requireNonNull(useReplacement, "useReplacement");
    }

    @Override
    public java.math.BigDecimal calculate(PricingRequest request) {
        return useReplacement.test(request)
            ? replacement.calculate(request)
            : legacy.calculate(request);
    }
}
~~~

The router illustrates shifting **a controlled set of requests** to the new implementation. The predicate here can represent a feature flag or defined cohort; in real systems, configuration must be stable, audited, and not flip arbitrarily mid-transaction.

If checkout uses the new engine while final invoicing uses the old engine for the same order, totals can diverge. Decide **which policy version binds to an order** and persist what is needed so downstream steps honor the same contract.

### 9.5. Contract Testing Across Both Implementations

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PricingEngineContractTest {
    private final PricingEngine legacy =
        new LegacyPricingAdapter(new LegacyPricingCalculator());
    private final PricingEngine replacement =
        new ReplacementPricingEngine();

    @Test
    void bothImplementationsMatchApprovedExample() {
        PricingRequest request = new PricingRequest(
            new BigDecimal("100.00"),
            true,
            true
        );

        BigDecimal expected = new BigDecimal("85.00");
        assertEquals(expected, legacy.calculate(request));
        assertEquals(expected, replacement.calculate(request));
    }
}
~~~

This test has value only if `85.00` has been **confirmed by the business owner**. If copied blindly from the old system, the test may perpetuate a bug. Add cases for boundaries, invalid data, rounding, coupons, and time-varying rules.

**Never conclude correctness solely from equality between two implementations.** Both can be wrong. Use independent acceptance tests, and run shadow comparisons only when operations are pure, deterministic, and side-effect-free.

## 10. Strangler Migration: Migrate Incrementally Instead of One Cutover

The **Strangler pattern** gradually replaces a system by placing a routing/facade layer in front of the old system, then shifting capabilities or flows one by one to the new system. The old system continues serving unmigrated parts.

A conceptual layout:

~~~text
                Client / Consumer
                       |
                       v
                API / Routing Layer
                       |
             +---------+---------+
             |                   |
             v                   v
        Legacy system       New capability
             |                   |
             +---------+---------+
                       |
                Data / Events
                       |
                 Reconciliation
~~~

This diagram illustrates only the idea. In real systems, never let both sides **write to the same data store** without clear ownership rules. Define which system is the source of truth, how events are emitted, how retries work, and how reconciliation runs.

### Transition Steps

1. **Place a facade or routing boundary.** Consumers stop calling internal details of the old implementation directly.
2. **Choose a small capability.** Measurable scope with an owner and clear contract.
3. **Specify behavior.** Use characterization/contract/acceptance tests to separate behaviors to keep from bugs to fix.
4. **Build the new implementation and adapters.** Avoid changing all consumers simultaneously if possible.
5. **Run safe parallel checks.** Compare outputs only on side-effect-free calculations; never send duplicate payment commands or live DB writes.
6. **Migrate a small cohort.** Monitor errors, latency, business outcomes, and rollback readiness.
7. **Expand gradually.** Widen scope only when evidence confirms behavioral and operational health.
8. **Retire the old path.** Verify consumers migrated, data reconciled, and support workflows no longer depend on it before decommissioning.

### Risks to Control

- **Inconsistent routing:** one transaction hits different engines across steps.
- **Dual write:** two systems write the same data and drift out of sync.
- **Event ordering:** late or duplicate events overwrite fresher state.
- **Data migration:** legacy rows miss fields, hold invalid values, or followed different default rules.
- **Illusory rollback:** old application cannot read data written by the new system under a new schema.
- **Blind observability:** team cannot tell which cohort fails or which version introduced a defect.

Strangler reduces blast radius per step, yet **extends the period of operating two systems and increases boundaries to manage**. Without tight control over routing, data, and ownership, it can cost more than a direct upgrade.

## 11. Data Migration and Backward Compatibility

Rewrites frequently alter the data model. This part can be riskier than writing the new service.

A common strategy is **expand–migrate–contract**:

1. **Expand:** add new structures while keeping the old version working, such as new nullable columns or new tables.
2. **Migrate:** backfill/transform data, reconcile counts and totals, monitor errors.
3. **Switch:** move consumers/producers by cohort or capability.
4. **Contract:** drop old structures only after verifying zero consumers need them and the old version is safely shut down.

For instance, if the old system stores order status as integers while the new uses enums/strings, define an **explicit mapping**. Never rely on enum ordinals or assume every legacy value belongs to the new set.

### Data Questions to Answer

- How many rows exist and how are values distributed?
- Are there null, malformed, or deprecated values?
- Can transformation re-run safely (idempotently)?
- How are partially migrated records detected?
- If a backfill stops mid-way, can it resume?
- Must history, audit trails, or reconcilability be preserved?
- Can the old application read/write during the transition?
- On rollback, can new data be read by the old system?

**Rolling back code does not automatically roll back data.** If new schemas or records are not backward-compatible, you need forward fixes or dedicated recovery plans. Rehearse migration and recovery on representative data before production cutover.

## 12. Control Rollout, Rollback, and Side Effects

A transition plan must define:

| Element | Question to Answer |
| --- | --- |
| **Cohort** | Which users, tenants, or flows move first? |
| **Feature flag** | Who controls toggling, is the flag sticky and auditable? |
| **Routing** | Does one request/transaction always use the same logic version? |
| **Data ownership** | Which system is the authoritative data source? |
| **Idempotency** | Do retries or replays cause duplicate side effects? |
| **Monitoring** | Which metrics, traces, and errors govern continue/stop decisions? |
| **Rollback** | Can we revert to old code with existing data? |
| **Forward recovery** | If rollback is unsafe, what is the fix-forward plan? |
| **Communication** | Who needs to know change windows, failures, and support limits? |

### Do Not Use Shadow Mode Recklessly

Shadow execution helps when the new system only **computes results** without side effects. For example, run the old engine to serve requests and run the new engine in compute-only mode, comparing outputs.

Never duplicate:

- Payment or refund commands.
- Emails, SMS, or user notifications.
- Business data writes lacking isolation.
- External partner calls with side effects.

To test side-effecting behavior, use simulated environments, recording adapters, or isolated test data. Mask sensitive fields when comparing and specify exactly which outputs get stored.

### Rollbacks Must Be Tested, Not Merely Written in Plans

A plan claiming "we can turn off the feature flag" fails if the new system wrote data the old system cannot read. Verify:

- Does disabling routing safely send traffic back to the old system?
- Is data written during the cohort window compatible?
- Are there in-flight requests or queued messages not yet processed?
- Must transactions be reconciled before reverting?
- Are history and audit trails preserved?

For transactional systems, **forward recovery** is sometimes safer than rollback. Base the decision on real data state and inter-version contracts.

## 13. Evaluate Outcomes After Replacement

After migrating a capability, verify across all three layers:

### 13.1. Structure and Changeability

- Did the number of places owning the same rule shrink?
- Do consumers depend on stable interfaces instead of internal details?
- Did the number of modules touched by a similar change decrease?
- Can the team test the new capability more independently?

### 13.2. Behavior and Compatibility

- Do acceptance/contract tests pass on confirmed inputs and states?
- What differences exist between old and new systems? Which are approved bug fixes?
- Was data reconciled before and after migration?
- Do legacy consumers, older API versions, and background jobs still work?

### 13.3. Operations and Actual Cost

- Did latency, error rate, throughput, and infrastructure cost shift?
- Did incidents and recovery times drop over a meaningful observation window?
- Did lead time for similar changes improve?
- Was the cost of running two systems eliminated after decommissioning?
- Did new failure modes or new risk concentrations emerge?

### Example Before–After Tracking Table

| Illustrative Metric | Before Transition | After Transition | Interpretation |
| --- | ---: | ---: | --- |
| Locations implementing the policy | 3 | 1 | Observed structural improvement |
| Modules edited per similar change | 4 | 2 | Early indicator of narrower change scope |
| Median PR time for similar changes | 8 hours | 5 hours | Verify task difficulty and wait times are comparable |
| Recorded regression defects | 2/18 changes | 1/20 changes | Small sample, insufficient for long-term conclusion |
| p95 latency | 180 ms | 195 ms | Investigate performance impact |
| Infrastructure cost during parallel run | 1 unit | 1.6 units | Transitional cost temporarily higher |

Numbers are illustrative examples. Never declare success just because some columns improved. Structure and PR speed may improve while latency rises and parallel-run costs remain high. Reports must state **scope, denominators, observation window, and residual risks**.

## 14. Write a Reviewable Technical Decision

A rewrite or capability-replacement decision should be captured in an ADR or structured decision record:

~~~text
Title:
  Replace pricing calculation capability

Context:
  Discount rules are duplicated across three modules.
  Changes of the same kind typically edit multiple places.
  Current contracts and consumers have been inventoried.

Evidenced Problems:
  <verified PRs/incidents/metrics/tests>

Options:
  A. Keep as-is and add controls
  B. Refactor in place
  C. Replace capability behind facade
  D. Full rewrite

Decision:
  <chosen option and rationale>

Costs/Risks:
  <estimates, assumptions, uncertainties, migration, operations>

Behavior Preservation:
  <contract tests, characterization tests, acceptance tests>

Rollout/Rollback:
  <cohort, data ownership, monitoring, stop conditions>

Evaluation Criteria:
  <baseline, observation window, metrics, owner>

Residual Risks:
  <what remains unresolved>
~~~

This is an **illustrative template**, not an approved ADR. A good decision also records **why alternative options were rejected**, so future maintainers understand the trade-offs considered.

## 15. Common Mistakes When Deciding on Rewrites

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Rewriting for attractive new tech | High cost while root problems remain | State problems and measurable gains first |
| Reading docs only without tracing consumers | Misses implicit behaviors and old contracts | Inventory callers, data, logs, and operations |
| Copying all old outputs as expected values | Preserves legacy bugs | Separate characterization from acceptance |
| Skipping tests because new system is "simpler" | Loses verification on critical paths | Write contract tests before and during migration |
| Swapping multiple modules at once | Hard to pinpoint failure causes | Split by capability and controllable boundaries |
| Running two side-effecting systems in parallel | Duplicate payments or DB writes | Shadow pure logic only or use simulated adapters |
| Treating a feature flag as full rollback | New data may be incompatible with old code | Rehearse both code paths and data compatibility |
| Judging by line count or complexity score | Cosmetic optimization, misses real costs | Track changes, incidents, and operational costs |
| Lacking a legacy retirement plan | Maintaining two systems indefinitely | Define decommission criteria upfront |

## 16. Case Study Exercise

An enterprise runs a 9-year-old order management system. The team proposes a full rewrite because:

- Builds depend on an old JDK.
- Shipping fee and order-status validation logic are duplicated across modules.
- Order-related PRs usually require many review rounds.
- An incorrect-invoice incident occurred after changing the free-shipping threshold.
- Several partners still call an old API version.

The team gives rough estimates: full rewrite takes 8 months; incremental refactoring and upgrades take 4 months; full consumer inventories, historical data profiles, and legacy API error rules are not yet documented.

**Question A.** Which pieces of existing evidence support taking action on the system? What information is missing to justify a full rewrite?

**Question B.** Propose at least three options, including one that avoids a full rewrite.

**Question C.** Why must characterization tests be separated from acceptance tests in this scenario?

**Question D.** If replacing the pricing capability first, which risks must be controlled while old and new systems coexist?

**Question E.** Write an interim conclusion you can present to decision-makers without overclaiming beyond available evidence.

### Suggested Answers

**A.** Evidence exists for the aging platform, duplicated logic, review cost, and invoice incident. Yet we do not know whether the old JDK can be upgraded in place, exactly which duplicate site caused the incident, which API consumers remain active, what shapes historical data takes, or usage and operational cost per module. Gather those before choosing replacement scope.

**B.** Consider: (1) upgrade JDK and dependencies first while adding controls; (2) refactor fee and order-status policies module by module; (3) replace the pricing capability behind a facade/strangler; (4) full rewrite only if assessment proves current architecture/platform cannot meet mandatory requirements at reasonable cost.

**C.** Characterization tests record what the legacy system currently does, including undocumented behavior. Acceptance tests define required behavior per confirmed policy. Copying old outputs blindly could preserve the invoice bug; testing solely against incomplete docs could break contracts partners rely on.

**D.** Agree on per-order routing, persisted policy version, source of truth, data migration, idempotency, no ad-hoc dual-writes, output reconciliation, feature flags, telemetry, stop conditions, and rollback/forward-recovery capability.

**E.** Example: "Current evidence shows change costs and inconsistent-pricing risks warrant intervention. Data is insufficient to conclude a full rewrite is needed because consumers, data shapes, and platform upgradability are uninventoried. We propose a bounded spike: upgrade the JDK in a low-dependency module, specify pricing policy with acceptance tests, and pilot replacing the capability behind a facade. After measuring costs, compatibility, and rollout results, the team will decide the next replacement scope."

## Key Takeaways

**Rewriting an existing system is a lifecycle cost and risk decision, not a contest between old and new technology.** Before choosing, identify real problems, locate cost-driving mechanisms, uncover contracts and implicit behaviors, and compare keeping as-is, adding controls, refactoring, replacing individual capabilities, and rewriting from scratch.

If replacing, preserve confirmed behaviors, intentionally decide which bugs to fix, test at boundaries, govern data and consumers, roll out within observable scopes, and rehearse rollback or forward recovery. **A good decision clearly states what is known, assumptions, costs, residual risks, and the evidence that will evaluate outcomes.**
