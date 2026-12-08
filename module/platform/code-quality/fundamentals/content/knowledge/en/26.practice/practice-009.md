# Comparing Metrics With Qualitative Review Findings

## 1. Lesson Objectives

In the **Practice** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we practice combining **quality metrics** with **insights from code reviews** to evaluate a change or area of the codebase. Metrics reveal trends and scope; qualitative review explains what they mean in the context of business rules, architecture, and system operations.

The module aims to **understand the attributes that determine whether source code is reliable, understandable, and changeable**. Good numbers alone do not prove code is good; a persuasive review comment also needs evidence and context. Combining both sources keeps teams from jumping to conclusions and directs improvements toward actual root causes.

After this lesson, you can:

- Distinguish what **quantitative metrics** measure from what **qualitative review** can explain.
- Verify scope, definitions, timing, and data quality before comparing numbers.
- Cross-check metrics like complexity, coupling, coverage, and code churn against reading the actual code.
- Handle scenarios where metrics and review findings agree or contradict each other.
- Use a Java 17 order-quote workflow example to practice analysis.
- Write evidence-backed conclusions stating risks, missing proof, and next actions instead of grading code with a single composite score.

## 2. Two Sources of Evidence Answer Two Different Questions

**Quantitative metrics** turn an attribute into numbers that can be tracked, compared, or thresholded. Examples:

- Cyclomatic complexity or cognitive complexity of a method.
- Fan-in/fan-out, inter-package dependencies, or architectural cycles.
- Line/branch coverage of a test suite.
- Code churn, how often a file changes, or how many files are touched.
- Issue counts by severity, alert resolution time, or build failure counts.

**Qualitative review** inspects code and context to interpret the meaning behind a design choice:

- Does a method have many branches because business rules are genuinely complex or because unrelated responsibilities were mixed?
- Does a class have high fan-out because it is a valid composition root or because it depends on the wrong layer?
- Is test coverage low in a low-risk branch or missing critical money-calculation logic?
- Does a file change frequently because it owns a central policy or because multiple teams edit the same bottleneck?
- Does a passing test verify the right contract or only lock down internal implementation details?

| Source of Evidence | Strongest At | Cannot Answer on Its Own |
| --- | --- | --- |
| **Metrics** | Spotting trends, outliers, scope, and changes over time | Why numbers rose, whether behavior matches business rules, what the actual risk is |
| **Code review** | Understanding semantics, responsibilities, contracts, side effects, and trade-offs | Does not automatically supply broad scale counts or long-term trends |
| **Testing** | Verifying explicitly described behaviors and cases | Does not prove every input, environment, or the entire architecture |
| **Operational telemetry** | Showing errors, latency, and load actually observed | Does not cover unexecuted paths or future changes |

No single source replaces the others. A solid assessment clarifies **what each piece of evidence proves and where its limits lie**.

## 3. Before Comparing, Verify Metrics Share the Same Meaning

A clean chart is useless if two measurements do not share the same scope. Before comparing, verify:

1. **Unit of measurement:** class, method, package, module, repository, or pull request?
2. **Definition:** which complexity algorithm? Does fan-out count classes or packages? Does coverage count lines or branches?
3. **Code scope:** are production sources, test sources, generated code, and external dependencies included?
4. **Timestamp:** were numbers generated from the same commit or a stale report?
5. **Configuration:** are analyzer version, rule profile, and exclusions identical?
6. **Comparison baseline:** is a small PR being compared against the whole repository or two modules with very different responsibilities?
7. **Data reliability:** did the scanner finish, did tests actually run, and is data missing or stale?

For example, coverage rising from 72% to 86% could mean:

- Valuable tests were added for production logic.
- Many untested lines of code were deleted.
- A hard-to-test directory was excluded from coverage.
- The tool changed how coverage is computed.

The final percentage looks identical while its meaning differs completely. **Never interpret a trend before verifying how it was measured.**

### State Scope and Baseline Explicitly

When reporting, write in this form:

```text
Commit: 4f8c2d1
Scope: src/main/java/com/example/checkout
Metric: branch coverage
Tool/config: JaCoCo <version>, same report configuration
Comparison: main branch at merge base
Result: 78% -> 84%
```

This illustrates the metadata to record, not results actually run on a concrete repository. If tool version or reference commit is unknown, mark it **unverified** rather than presenting figures as settled fact.

## 4. Practice Scenario: Modifying the Order-Quote Flow

Suppose a Java application has a **preview order total** use case. Confirmed requirements:

- Each line item has a valid SKU and a positive integer quantity.
- Unit prices come from the catalog contract in whole non-negative VND.
- Shipping fee is 30,000 VND when merchandise subtotal is under 500,000 VND; 500,000 VND and above is free.
- Output returns merchandise subtotal, shipping fee, and grand total.
- Preview is read-only: it does not reserve inventory, create orders, or charge payment.
- Monetary multiplication and addition must not silently overflow.

A PR extracts fee calculation out of the existing service. The team observes the following **hypothetical** metrics:

| Metric | Before Change | After Change | Notes |
| --- | ---: | ---: | --- |
| Cyclomatic complexity of `CheckoutPreviewService.preview` | 14 | 8 | Same analyzer and method scope |
| Package fan-out of application package | 9 | 7 | Counts direct package dependencies |
| Branch coverage of quote flow | 76% | 88% | Same test scope and configuration |
| High-severity maintainability issues in module | 12 | 10 | Two prior issues confirmed resolved |
| 30-day service code churn | 18 edits | 17 edits | Commit count touching file, not defect count |

These numbers are **learning data for analysis**, not universal quality thresholds. Looking at the table alone cannot prove the PR is definitely better. You must inspect what changed, which tests were added, and what code review uncovered.

## 5. Qualitative Review Findings for the Same PR

A reviewer traces the flow from endpoint through service, policy, and adapter, noting:

**Strengths**

- The free-shipping rule now lives in a dedicated policy; the 500,000 VND threshold is named and tested on both sides.
- Application logic depends on a price-lookup interface rather than instantiating JDBC classes directly.
- Monetary multiplications and additions use overflow-checked math.
- Preview no longer calls the stock-reservation or payment ports.

**Issues Needing Clarification**

- New branch coverage rose, yet no test proves the production adapter handles missing SKUs according to contract.
- A catalog error branch maps to a generic response; compatibility of public error codes with legacy callers needs verification.
- The application package lowered its fan-out, yet the composition root increased fan-out because it wires concrete parts together. That may be an appropriate trade-off.

**Initial Review Conclusion**

The PR improves structure and adds evidence for fee-calculation logic. However, before merging, verify the endpoint's error contract and add or link an integration test for the catalog adapter. The metrics align with these findings, yet **do not replace verifying contracts and error paths**.

### Code Illustrating the Metrics and Comments

An older version might bundle price lookup, fee calculation, and side effects inside one service:

```java
// Illustrates the "before" version: concrete dependencies and side effects in preview.
final class CheckoutPreviewBefore {
    private final JdbcPriceCatalog catalog;
    private final StockReservation reservation;
    private final PaymentGateway payment;

    CheckoutPreviewBefore(
            JdbcPriceCatalog catalog,
            StockReservation reservation,
            PaymentGateway payment) {
        this.catalog = catalog;
        this.reservation = reservation;
        this.payment = payment;
    }

    long preview(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        long unitPrice = catalog.findUnitPriceVnd(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException("negative catalog price");
        }
        long subtotal = Math.multiplyExact(unitPrice, (long) quantity);
        long shipping = subtotal >= 500_000L ? 0L : 30_000L;
        reservation.reserve(sku, quantity);
        payment.charge(Math.addExact(subtotal, shipping));
        return Math.addExact(subtotal, shipping);
    }
}
```

A reviewer can highlight two separate defects: the service depends directly on a JDBC adapter, and a preview operation reserves inventory and charges payment. Method complexity alone exposes neither defect; review must trace **dependency types** and **side effects**.

After clarifying contracts, calculation depends only on narrow capabilities:

```java
// Contracts consumed by the application layer.
interface PriceCatalog {
    long unitPriceVnd(String sku);
}

interface ShippingFeePolicy {
    long feeVnd(long subtotalVnd);
}

record PreviewQuote(long subtotalVnd, long shippingFeeVnd, long totalVnd) {}

final class CheckoutPreviewAfter {
    private final PriceCatalog catalog;
    private final ShippingFeePolicy shippingPolicy;

    CheckoutPreviewAfter(
            PriceCatalog catalog, ShippingFeePolicy shippingPolicy) {
        this.catalog = catalog;
        this.shippingPolicy = shippingPolicy;
    }

    PreviewQuote preview(String sku, int quantity) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        long unitPrice = catalog.unitPriceVnd(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException("negative catalog price");
        }
        long subtotal = Math.multiplyExact(unitPrice, (long) quantity);
        long shipping = shippingPolicy.feeVnd(subtotal);
        if (shipping < 0) {
            throw new IllegalStateException("negative shipping fee");
        }
        return new PreviewQuote(
                subtotal, shipping, Math.addExact(subtotal, shipping));
    }
}
```

This is a condensed example comparing designs; interfaces do not replace adapter implementations or application configuration. Crucially, the preview service no longer holds reservation or payment ports. A composition root wires `JdbcPriceCatalog` and the real policy into the constructor. When fan-out drops and review confirms wrong dependencies were removed, both sources agree. If fan-out dropped only because the analyzer misses dynamic wiring, review must inspect actual configuration and runtime wiring.

## 6. Cross-Checking Each Metric Against Reviewer Observations

### 6.1. Lower Complexity: Potentially Good, Check Where Logic Moved

Cyclomatic complexity roughly estimates independent control-flow paths inside a method. Dropping from 14 to 8 may mean the method is easier to trace.

Yet reviewers must ask:

- Are the removed branches properly handled inside the new policy?
- Did overall complexity across the group of methods rise noticeably?
- Was logic pushed into another class without clarifying responsibility?
- Was an error branch or business condition accidentally dropped?
- Do tests cover critical branches after moving logic?

If `preview` drops from 14 to 8 while the new policy jumps from 2 to 9 and branches scatter across meaningless helpers, the gain may be merely **shifting numbers around**.

Conversely, if logic moves into named policies where each part is easily testable and the main flow becomes clearer, the change is a real improvement even if module-wide branch count stays identical.

### 6.2. Lower Fan-Out: Inspect Dependency Direction and Role

Lower fan-out can indicate the application layer knows fewer packages. That helps when application code previously imported adapters, ORMs, or HTTP clients directly.

However:

- High fan-out in a composition root is normal when wiring adapters.
- A facade class may hold several dependencies while maintaining a single cohesive orchestration role.
- A package with low fan-out that depends in the wrong direction on a volatile package still creates risk.
- If dependencies are hidden behind reflection or string config, static import counts drop while runtime coupling remains.

Reviewers should inspect **which edges disappeared and which new edges appeared**, not just total fan-out. Ask: "Did the application stop knowing about JDBC because we introduced a port, or because dependencies are now loaded dynamically from config?"

### 6.3. Higher Coverage: Check Whether Tests Verify Key Behavior

Branch coverage climbing from 76% to 88% is encouraging if:

- Source scope and measurement config remained constant.
- New tests assert the contract rather than merely exercising lines.
- Critical error paths and business boundaries are covered.
- Tests do not rely so heavily on mocks that real adapters go untested.

Coverage does not measure assertion quality. A test that simply runs:

```java
service.preview(request);
```

executes branches without asserting response, errors, or side effects—failing to prove the contract.

Reviewers must inspect **what tests assert**, not just line/branch percentages.

### 6.4. Fewer Maintainability Issues: Verify Which Issues Were Resolved

High-severity issues dropping from 12 to 10 looks positive. Still verify:

- Which two issues vanished?
- Were they fixed, or silenced by changing rules, suppressions, or exclusions?
- Did new issues appear while net count fell?
- Did severities or fingerprints change after an analyzer upgrade?
- Was the baseline updated according to process?

Hiding an issue from a report is not fixing it. Reviewers should compare **issue identities, diffs, and closure reasons**.

### 6.5. Nearly Unchanged Code Churn: Inconclusive on Its Own

Code churn reflects how often a file or region changes as defined by the tool. It helps spot volatile areas.

High churn can stem from:

- A file owning core business policy that legitimately evolves with product rules.
- Too many unrelated responsibilities crammed into one file.
- Unstable APIs or multiple teams colliding on edits.
- An active feature-delivery phase.

Low churn does not prove code is healthy either; an important module may sit untouched while harboring serious latent defects.

In our example, churn moving from 18 to 17 edits tells us little without knowing **who edited, why, and whether file boundaries shifted**.

## 7. When Metrics and Review Agree

The easiest case to assess is when both sources point in the same direction.

Example:

- Application fan-out is high.
- Review sees the service importing JDBC, payment gateway, and notification adapters directly.
- Tests must spin up heavy infrastructure just to verify pricing math.
- After introducing narrow application ports, fan-out drops and unit tests use simple fakes.

Here, the evidence reinforces itself:

| Evidence | What It Shows |
| --- | --- |
| Before/after fan-out | Direct dependency surface shrank |
| Import/constructor diff | Exactly which dependencies moved |
| Code review | Why those dependencies did not belong in application logic |
| Unit tests | Business logic verifies cleanly without real adapters |
| Integration tests | Wiring and production adapters still work per contract |

A resulting conclusion might read:

> "This change removes direct infrastructure dependencies from the application layer and centralizes wiring in the composition root. Code review confirms the new ports reflect use-case needs; unit tests no longer instantiate JDBC to check pricing. Integration tests verify the adapter returns prices according to contract."

This is a strong conclusion because it names **the change, the evidence, and the scope**. It avoids mechanical claims like "lower fan-out means better architecture."

## 8. When Metrics and Review Disagree

Disagreements are prime opportunities to sharpen reasoning. Never assume one source is automatically right.

### Case A: Complexity Drops, Yet Review Spots Dropped Logic

A method drops from 14 branches to 8 because error conditions were folded into a helper. Yet the reviewer spots that the helper returns zero fee on catalog timeouts, whereas the contract mandates throwing an error.

**Interpretation:** The metric shows method control flow changed; it does not prove semantics held. Fix the error path and add a test. Lower complexity may still be a structural win, yet the PR violates the contract.

### Case B: Fan-Out Rises, Yet Design Gets Clearer

A new composition root is added with fan-out rising from 4 to 9. It serves as the single place constructing adapters and injecting interfaces into use cases.

**Interpretation:** Higher fan-out fits the wiring responsibility. Review confirms business modules no longer depend backward on adapters. Never demand lower fan-out in a composition root just to tidy a dashboard.

### Case C: Coverage Drops, Yet Tests Become Stronger

A team deletes brittle snapshot tests tied to private implementation details, replacing them with integration tests checking real contracts. Line coverage falls from 91% to 87%.

**Interpretation:** Inspect what test types and scope changed. Lower coverage might expose an untested branch, or simply reflect dropping test-only scaffolding while covering boundaries better. Never judge quality by percentage alone; identify which behaviors are no longer verified.

### Case D: Issues Drop, Yet Review Uncovers New Risk

The analyzer reports fewer issues after excluding a directory. The reviewer sees that exact directory holds request-authorization logic.

**Interpretation:** Numbers fell because scan scope shrank, not because code improved. Restore coverage or document a solid technical justification with compensating checks.

### Case E: High Churn, Yet Changes Are Controlled

A pricing-policy module changes frequently due to ongoing promotions. Review shows each edit stays isolated inside the policy and tested via pricing tables.

**Interpretation:** Churn reflects real business volatility, not poor design. Verify changes do not ripple to callers, contracts remain intact, and tests match rules.

## 9. Practice Workflow: From Numbers to Conclusions

Apply this workflow to a PR or module improvement review:

1. **State the question:** are we assessing complexity, coupling, testability, or change risk?
2. **Pick relevant metrics:** avoid gathering every available number if it does not answer the question.
3. **Verify measurement consistency:** check scope, definitions, commits, tools, and data completeness.
4. **Spot anomalies:** where did numbers jump or drop—method, package, or module?
5. **Read code and review findings:** trace root causes and impacted contracts.
6. **Inspect tests:** verify assertions, boundaries, error paths, and side effects.
7. **Check operations where relevant:** inspect logs, metrics, or traces for production behavior.
8. **Classify alignment:** agreement, disagreement, insufficient evidence, or incomparable numbers.
9. **Choose action:** fix code, add tests, adjust scan config, update docs, or accept a reasoned trade-off.
10. **Re-measure on the same scope:** confirm the effect afterward and note remaining limits.

```mermaid
flowchart TD
    A["State quality question"] --> B["Select and verify metrics"]
    B --> C["Identify changed areas"]
    C --> D["Read code and review findings"]
    D --> E["Cross-check tests and runtime evidence"]
    E --> F{"Do evidence sources agree?"}
    F -->|Yes| G["Record conclusion and confidence"]
    F -->|No| H["Investigate scope, assumptions, and blind spots"]
    H --> I["Gather missing evidence or fix measurement"]
    I --> D
    G --> J["Choose action and re-measure"]
```

## 10. Distinguishing Conclusions, Hypotheses, and Actions

A thorough report separates three parts:

### Evidence-Backed Conclusion

Example:

> "Application package fan-out dropped from 9 to 7 using the same tool and package scope. The diff confirms two direct adapter dependencies were replaced by application-owned interfaces."

### Hypothesis Needing Verification

Example:

> "Extracting the policy should reduce edits to `CheckoutPreviewService` when fee thresholds change. Not enough post-deploy history exists yet to confirm that impact."

### Concrete Next Action

Example:

> "Add an integration test for missing SKUs in the catalog and verify the endpoint returns the documented error code."

Do not write:

> "Quality improved by 20% because coverage rose 12 points."

A 12-percentage-point coverage gain does not equal a 12% or 20% quality jump. They are different quantities; report **how much coverage changed and what specific test evidence was added**.

## 11. Reading a Metric Suite Instead of Chasing One Score

No single metric captures software quality. A small suite illuminates multiple dimensions:

| Attribute | Quantitative Metrics to Inspect | Qualitative Questions to Ask |
| --- | --- | --- |
| **Complexity** | Cyclomatic/cognitive complexity, branch count | Do branches reflect domain rules or tangled responsibilities? |
| **Dependencies** | Fan-in/fan-out, Ca/Ce, SCCs, dependency counts | Do dependencies follow proper boundaries and reasons to change? |
| **Testability** | Line/branch coverage, test execution time | Do assertions verify contracts and critical error paths? |
| **Maintainability** | Maintainability issues, code churn, duplication | Does structure keep changes localized and readable? |
| **Reliability** | Defect rate, test failures, escaped defects | Where do failures occur, and what data/user impact do they carry? |
| **Performance** | Latency, throughput, allocations, CPU | Was a representative workload measured and trade-offs understood? |

A good dashboard need not overflow with charts. It answers clear questions and tells readers **when to look deeper**.

## 12. Avoid Turning Metrics Into Targets to Game

Once a number becomes a hard target, teams optimize the metric instead of the underlying attribute.

Examples:

- Lowering complexity by shattering branches into tiny helpers across many files.
- Boosting coverage with assertion-free tests that just call methods.
- Lowering fan-out via reflection or class-name strings while dynamic coupling persists.
- Reducing issues by disabling rules or expanding exclusions.
- Lowering churn by merging responsibilities into a rarely touched monolith that becomes painful to review.

This reflects **Goodhart's law** in engineering metrics: when a measure becomes the sole target, behavior shifts to optimize the number rather than the original goal.

### Reducing Metric-Gaming Risk

1. Combine multiple evidence sources instead of deciding from one score.
2. Inspect metric definitions and scope whenever numbers shift unexpectedly.
3. Read diffs and concrete issues rather than dashboards alone.
4. Treat thresholds as signals to inspect, never laws of nature.
5. Never rank individuals by bug counts, review comments, coverage, or churn.
6. Flag when a metric does not fit a component type, such as composition roots or generated code.

## 13. Comparison Record Template

Use this short template for major reviews or improvement reports:

```text
Scope:
- Commit / PR:
- Module / package:
- Target contract or goal:

Metrics:
- Metric name and definition:
- Tool / configuration:
- Before -> After:
- Scope and baseline:

Qualitative Observations:
- What the reviewer observed:
- Code / test evidence:
- Impact on callers, data, or operations:

Cross-Check:
- Points of agreement:
- Conflicts / unclear points:
- Metric blind spots:

Conclusion:
- What can be stated with confidence:
- Hypotheses needing verification:
- Next actions and owner:
```

You need not fill every field for minor PRs. Use it when changes carry architectural impact, high risk, or require alignment across teams.

## 14. Practice Exercises

### Exercise 1 — Metrics Improved, Did Behavior?

A PR reports:

- Complexity of `InvoiceService.calculate` fell from 16 to 7.
- Branch coverage rose from 70% to 90%.
- The reviewer notices the branch handling cancelled invoices is no longer called.

**Questions:**

1. Can we conclude quality improved from those two metrics alone?
2. What must be checked in the contract and tests?
3. Which review concern must be addressed before merging?

**Hint:** No conclusion yet. Verify whether cancelled invoices must be rejected or handled specially, check whether new tests cover that branch, and see why the old branch vanished. If the contract requires handling cancelled invoices, dropping that branch is a bug despite nicer complexity/coverage scores.

### Exercise 2 — Fan-Out Rises in the Composition Root

After extracting adapters, fan-out in package `bootstrap` rises from 4 to 9 while `application` drops from 8 to 3. Review confirms `application` depends solely on interfaces while `bootstrap` constructs and wires concrete classes.

**Question:** Should we demand lower fan-out in `bootstrap`? What evidence shows the change is sound?

**Hint:** Never apply thresholds mechanically. A composition root's job is knowing adapters to wire them. Check the dependency graph, imports, and wiring tests to confirm dependencies point inward and `application` has no backward dependencies.

### Exercise 3 — High Coverage With Weak Tests

Coverage reaches 98%, yet most tests invoke methods without asserting outputs. Review finds zero tests for negative prices or integer overflow.

**Question:** How do you phrase the review comment without dismissing the data while highlighting the gap?

**Hint:** Note that coverage confirms lines executed within the measured scope, yet assertions fail to verify the contract on negative prices and overflow. Request assertions on explicit outcomes and error cases; do not treat 98% as sufficient proof.

### Exercise 4 — Issues Drop After Config Changes

Maintainability issues fall from 30 to 12 after `src/main/java` gets added to exclusions.

**Question:** Is this a quality improvement? What must be checked?

**Hint:** Cannot conclude improvement. Scan scope changed and likely excluded most production code. Inspect the scanned file list, exclusion rationale, re-compare on identical scope, and verify which issues were truly fixed.

### Exercise 5 — High Churn With Controlled Edits

`ShippingPolicy` was edited 15 times this month, yet every PR changed one rule, included table-driven tests, and left callers untouched.

**Question:** Is high churn alone enough to propose splitting the module?

**Hint:** Not yet. Churn may reflect genuine business policy updates. Check whether multiple teams collide on the file, review latency, merge conflicts, blast radius, and whether the policy already has sound boundaries.

### Exercise 6 — Writing an Evidence-Backed Conclusion

A PR shows lower fan-out, higher branch coverage, and two fixed issues. Review notes contract tests for the adapter are still missing.

**Task:** Write a 3–5 sentence conclusion stating what improved, remaining risks, and the next action.

**Hint:** State that dependency structure and branch tests improved over the same measured scope and two concrete issues were resolved. However, adapter integration/contract behavior remains unverified, so production data paths lack complete proof. Add or link contract tests before treating the entire flow as protected.

## 15. Checklist When Comparing Metrics With Reviews

- **Clear evaluation question:** which decision are the metrics informing?
- **Matching scope and definitions:** do before/after measurements share tool, source scope, and commit reference?
- **Look beyond totals:** which specific issues, dependencies, and branches actually changed?
- **Context-aware review:** do readers understand the component's purpose, contract, and responsibilities?
- **Meaningful test assertions:** does higher coverage pair with checks on outcomes and error paths?
- **Cross-checked evidence:** do metrics and qualitative review agree or conflict, and why?
- **Documented limits:** what blind spots remain in scanners, tests, or runtime telemetry?
- **No gaming:** did the change genuinely improve understandability and modifiability, or just polish numbers?
- **Facts separated from hypotheses:** what is proven versus what needs follow-up monitoring?
- **Owned actions:** what fixes, extra tests, measurement tweaks, or trade-offs have clear owners?

## 16. Key Takeaways

**Comparing metrics with qualitative review findings** puts numbers in their proper place: metrics surface trends and hotspots; review explains responsibilities, contracts, impact, and the "why" behind numbers. Before concluding, confirm matching measurement scope, inspect concrete issues and diffs, and cross-check tests and runtime evidence. Where sources agree, document what is proven; where they conflict, investigate assumptions and blind spots rather than picking one side by gut feel. A sound assessment ends with **a clearly scoped conclusion and concrete improvement actions**, making code more reliable, understandable, and changeable.
