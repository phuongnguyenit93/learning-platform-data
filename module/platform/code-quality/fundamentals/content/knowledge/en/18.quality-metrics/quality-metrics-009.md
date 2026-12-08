# Scope Normalization Before Comparing Components

Two modules both report "average complexity 12," yet one counts only hand-written production Java while the other includes tests and generated code. One service has 20 bugs and another has 5, yet their request volumes differ by a hundredfold. Ranking directly from those raw numbers can push a team to prioritize the wrong improvements.

In the **CODE_QUALITY_FUNDAMENTALS** module, quality metrics provide part of the evidence for assessing whether source code is **reliable, understandable, and easy to change**. In the **Quality Metrics** chapter, before comparing two components, ensure both are measured under **matching definitions, scope, units, timeframes, and relevant conditions**.

That is the goal of **scope normalization**: clarifying and aligning what enters a measurement instead of placing arbitrary available figures side by side. Done right, normalization makes comparisons meaningful; done poorly, it dresses up a table to look rigorous while supporting unfounded claims.

## 1. Scope Normalization Is More Than Dividing by Line Count

When people say "normalize metrics," they may mean several distinct tasks:

| Activity | Question to answer | Example |
| --- | --- | --- |
| **Scope normalization** | What exactly is measured and what is excluded? | Hand-written production Java only, excluding tests and generated code. |
| **Definition normalization** | Do tools count "lines," "branches," or "defects" by the same rules? | Both use NCLOC from the same tool and config. |
| **Unit/denominator normalization** | Is the metric a count, ratio, per KLOC, or per request? | Defects per 1,000 NCLOC or errors per 10,000 requests. |
| **Timeframe normalization** | Are both components measured over matching periods and deployment states? | Same 90 days, same bug-logging policy. |
| **Cohort grouping** | Are their roles and traits close enough to place side by side? | Comparing similar APIs rather than a parser library vs. a payment service. |
| **Contextual adjustment** | Do load, environment, maturity, or risk differences require separate interpretation? | A service handling few requests where each carries high financial value. |

For instance, **dividing bugs by LOC** addresses only part of the denominator problem. It does not erase differences in runtime exposure, load, bug classification, or severity.

**Foundational rule:** Before computing a ratio, verify **whether numerator and denominator share the exact same scope**.

## 2. Every Metric Needs a Measurement Contract

A trustworthy measurement should be specified as a **measurement contract** detailing how someone else can reproduce the same result.

Minimum fields:

1. **Metric name:** e.g., hand-written production Java NCLOC, branch coverage, or failed request rate.
2. **Exact definition:** by which rule is a "line" or "defect" recognized?
3. **Unit of observation:** file, method, class, module, service, request, transaction, or deployment?
4. **Included scope:** paths, languages, source sets, runtimes, or components counted.
5. **Excluded scope:** tests, generated code, third-party dependencies, migrations, fixtures, or unowned code.
6. **Timeframe or revision:** commit, release, and observation window.
7. **Tool and configuration:** counting tool, version, filters, test profiles, aggregation logic.
8. **Denominator and missing-data rule:** what do you divide by? If denominator is 0, record **N/A**, never 0%.
9. **Owner and intended use:** who validates the data, and which conclusions are permitted?

Only when two measurements share compatible contracts do we have grounds for direct comparison.

### Example of a Verifiable Definition

~~~yaml
metric: java_handwritten_production_ncloc
unit: lines
scope:
  include:
    - Team-maintained production Java sources
  exclude:
    - Java test sources
    - generated Java sources
    - vendored/dependency sources
definition: non-blank lines that do not contain only comments, per chosen tool
revision: commit recorded in the report
tool: exact tool name and version
ownership: component owning team
~~~

This is an **illustrative contract template**, not a ready-to-run config for a specific tool. In practice, plug in real paths, filters, and versions, and never pass off estimates as measured values.

## 3. Define Component Boundaries Before Counting

"Module A" and "Module B" can be defined differently:

- A build module may contain production code, tests, resources, and generated sources.
- A deployed service may span multiple build modules.
- A business bounded context may cross repositories.
- A library may serve multiple services while owned by one team.
- A large file may be moved to another module with zero change in product behavior.

Choose the **unit of ownership and measurement** that fits your question.

| Question | Suggested scope | Avoid accidentally mixing |
| --- | --- | --- |
| "Which module needs structural review?" | Hand-written production code owned by the module. | Test fixtures, generated clients, and vendored libraries. |
| "Which component has the most operational defects?" | Service or use case over matching operational window. | Bugs from other environments or unrelated components. |
| "What is the product code coverage?" | Branches/lines identified in production targets. | Generated sources or classes dropped arbitrarily from test targets. |
| "Which PR is harder to review?" | Meaningful diffs broken down by change type. | Format-only lines lumped silently into logic edits. |
| "Did the release get slower?" | Matching endpoints/workloads, environments, and latency definitions. | Benchmarks from different hardware or traffic without notes. |

**Scope is not merely a single folder path.** Check whether folder layout actually matches responsibility and operational boundaries.

## 4. Example: Two Modules and the Total-LOC Trap

Suppose we observe two modules in the same product area over **one hypothetical reporting period**. These numbers are solely for practicing analysis, not measured from a live system.

| Code category | Module A | Module B |
| --- | ---: | ---: |
| Hand-written production Java, NCLOC | 2,400 | 1,800 |
| Test Java, NCLOC | 1,100 | 650 |
| Generated Java, NCLOC | 800 | 2,300 |
| **Total of three categories** | **4,300** | **4,750** |

Looking only at totals, B has **4,750 lines** vs. A's **4,300 lines**. Yet if the question is "Which module has more hand-written production Java to review and maintain?", A is larger than B: **2,400 vs. 1,800 NCLOC**.

This reversal involves no tricky math. It happens because **comparison scope changed**:

- The three-category total measures selected file content size.
- Hand-written production Java is a distinct scope tied to maintenance ownership.
- Generated code can be bulky while edited mainly via generators or schemas.
- Test code carries independent value and should never be dismissed as "bloat" just for raising total LOC.

**Dropping tests and generated code does not make every metric right automatically.** If you want to gauge test maintenance effort or generator-upgrade impact, measure those two groups separately. The rule is **pick scope to fit the question**, not permanently exclude categories to shrink numbers.

## 5. Even "LOC" Can Have Different Definitions

One tool counts **physical lines**, another counts **non-comment lines of code (NCLOC)**. A formatter alters line wrapping; another tool classifies trailing inline comments under its own rule.

Java example:

~~~java
// Same logic in two layouts.
if (accountActive && balance > 0) { process(); }
~~~

~~~java
if (accountActive && balance > 0) {
    process();
}
~~~

Physical line counts differ, yet you cannot conclude the second snippet holds more business rules.

For fair comparisons:

- Pick **one definition**: physical LOC, NCLOC, logical statements, or another metric.
- Fix the **tool and version** when counts depend on parser rules.
- Fix **include/exclude settings** and generated-source detection.
- Annotate **formatter migrations** since they cause massive line swings.
- Never combine counts from two distinct counting rules merely because both say "LOC."

A before/after LOC chart is meaningful only when both points follow **the same standard** or clearly mark where the standard changed.

## 6. Same Code Scope Over Different Timeframes Remains Incomparable

Suppose defect counts cover the **past 90 days** for A and the **past 12 months** for B. If A has 9 bugs and B has 7, comparing raw counts directly cannot rank them.

Check:

- **Time window:** matching 30 or 90 days, or identical release cycles?
- **Inclusion criteria:** detected, confirmed, reproduced, or closed within the period?
- **Timestamp basis:** date reported vs. date introduced into production?
- **Active exposure:** were both services running over the full window, or did one launch recently?
- **Load and exposure:** how much do requests, users, or transactions differ?
- **Process shifts:** did the team start logging lower-severity bugs partway through?

**Matching reporting windows is only a necessary condition.** Bugs found over the same 90 days across components with vastly different user counts, data types, and test depth still do not prove "better quality."

### Snapshots and Windows Are Different Time Forms

**NCLOC at commit X** is a point-in-time snapshot. **Defects in 90 days** aggregate events over a window. When computing defects/KLOC, specify whether LOC was taken at **period start, period end, or period average**, and verify whether size shifted heavily.

If a mid-period migration moved half the code to another module, dividing full-period bugs by ending NCLOC skews the ratio. Reports must note boundary shifts and consider splitting periods.

## 7. Denominator Normalization: Defect Density per KLOC

Continuing the illustrative data, assume the same 90-day period and identical rules for **confirmed production defects attributed to each component**:

| Metric | Module A | Module B |
| --- | ---: | ---: |
| Hand-written production Java, NCLOC | 2,400 | 1,800 |
| Confirmed production defects in period | 9 | 7 |

A common ratio:

\[
\text{Defects per KLOC}
= \frac{\text{Counted defects}}{\text{Production NCLOC}/1000}
\]

Results:

- A: **9 / 2.4 = 3.75 defects/KNCLOC**.
- B: **7 / 1.8 ≈ 3.89 defects/KNCLOC**.

B has fewer total bugs than A (7 vs. 9), yet slightly higher density per this chosen denominator. That **does not prove** B has worse quality: sample counts are tiny, the gap is narrow, and testing effort, business complexity, and bug attribution may differ.

### When Is This Ratio Useful?

Use it as an **exploratory signal** across comparable components measured consistently, prompting: "Does any module show unusually high defect density worth inspecting?"

### When Does This Ratio Mislead?

- Generated code is excluded from the denominator while bugs in generated code stay in the numerator.
- A bug in a shared dependency gets double-counted under two modules.
- Service B has little LOC yet carries high-risk business logic.
- Module A is 8 years old while B just launched with different exposure.
- LOC drops by moving logic into a library while bugs still get logged on the calling module.
- One component uncovers more bugs simply because it is tested more thoroughly, not because it is worse.

**Normalized ratios do not automatically fix bad input data or incomparable subjects.**

## 8. Defects per LOC Differ From Errors per Usage Volume

"Error rate" can carry different denominators:

~~~text
9 confirmed defects / 2,400 NCLOC
    -> defect density per code size

25 failed requests / 5,000 requests
    -> 0.5% failed requests

50 failed requests / 50,000 requests
    -> 0.1% failed requests
~~~

The two request examples show **absolute failures 50 > 25**, yet a lower failed-request rate due to different traffic volumes.

Note:

- "Confirmed defects" count logged and triaged **bugs/incidents**.
- "Failed requests" count **executions** failing a metric's contract check.
- One defect can trigger thousands of failed requests.
- A failed request can be valid behavior, such as HTTP 403 for unauthorized access, rather than a code bug.

Thus, **you cannot swap NCLOC for request count and keep the same meaning**. Each answers a different question.

## 9. When Aggregating Ratios, Weight Properly

Suppose two modules have branches detected by a coverage tool:

| Module | Covered branches | Total counted branches | Branch coverage |
| --- | ---: | ---: | ---: |
| A | 72 | 90 | **80.00%** |
| B | 35 | 40 | **87.50%** |

A simple unweighted mean of percentages yields:

\[
(80 + 87.5)/2 = 83.75\%
\]

Yet if asking **"what share of branches across A+B combined are covered?"**, divide **total numerator by total denominator**:

\[
\frac{72+35}{90+40}\times100
=\frac{107}{130}\times100
\approx82.31\%
\]

**82.31%** describes pooled branch coverage. **83.75%** is an unweighted module average treating both modules equally. They answer **two different questions**.

**Never choose an aggregation formula just because it produces a prettier number.** Decide upfront whether you want total branch coverage or average coverage across modules.

### Do Not Arbitrarily Add Metrics With Different Units

Adding across incompatible units makes no direct sense:

~~~text
80% branch coverage
+ 3.75 defects/KLOC
+ 25 cognitive complexity points
= 108.75 "quality points"
~~~

These metrics have **different units, directions of goodness, and limits**. If an organization builds a composite score, document normalization, weights, sensitivity, and intended purpose; never treat arbitrary addition as objective proof.

## 10. Different Component Types Must Be Grouped Separately

Even with the same metric and tool, **dissimilar components** should rarely be ranked head-to-head.

Examples:

| Component | Key trait | Why mechanical comparison fails |
| --- | --- | --- |
| **Format parsing library** | Heavy parsing, edge cases, data errors. | High branching and intricate tests without HTTP runtime traits. |
| **REST Controller** | Mainly translates HTTP requests/responses. | Minimal logic may reflect clean layering, not automatically superior design. |
| **Payment Service** | Transactional rules, security, strict reliability. | One minor flaw outweighs dozens of UI glitches. |
| **Batch Worker** | Large data processing, retries, checkpoints. | Throughput and latency fit batch metrics, not interactive request targets. |
| **Generated API Client** | Line counts dictated by generator. | High LOC reflects schema size, not developer choices. |
| **Test Utility** | Fixtures, assertions, test builders. | Different code role from production; explain size/quality metrics separately. |

**Scope normalization does not make fundamentally different things equivalent.** Group into comparable **cohorts** (peers with similar roles), or report per group with context.

For instance, compare NCLOC trends across two hand-written production Java libraries with similar goals, using requirements and tests to explain gaps. Never rank a parser library against a payment service solely on NCLOC or coverage.

## 11. Inspect Distributions Instead of a Single Average

Suppose two modules both average **complexity 8 per method** under the same tool. That hides whether:

- A has many methods uniformly scoring 7–9.
- B has mostly simple methods plus one huge, tangled method spanning critical paths.

An average can **hide hotspots**. Combine:

1. Count of measured items, e.g., **how many methods**.
2. Distribution stats (median, percentiles, max) when sample size and aggregation make sense.
3. Outliers needing manual review.
4. Change frequency and real bugs at those outliers.
5. Business responsibility, not only table rank.

**A complex method is not automatically bad.** It may implement an inherently intricate algorithm clearly with strong tests. Metrics locate where to read and ask questions; they do not replace reviewer judgment.

### Be Careful With Percentiles on Small Datasets

If a module has 4 methods, p95 complexity carries little standard statistical meaning. With thousands of methods, distributions add far more clarity than means.

When comparing p95 latency across services, never **average two p95s** and call it overall system p95. Computing combined percentiles requires underlying distributions/histograms and a consistent definition of counted requests.

## 12. Coverage Normalization: Tests and Code Scope Must Match

Coverage sounds straightforward: what share of lines or branches did tests execute? Fair comparison requires checking:

- Which **classes were instrumented**?
- Are **generated code** and support classes included?
- Did only **unit tests** run, or integration tests too?
- Were the same build profiles and feature flags active?
- Do tests cover matching platform/version scopes?
- Are certain methods unreachable in tests due to external dependencies?
- Is the metric **line, branch, or instruction coverage**?

For example, A gets 80% branch coverage from unit + integration tests, while B gets 90% from unit tests instrumenting only its tiniest packages. Those numbers are incomparable when **class sets and test runs differ**.

Conversely, forcing all teams to run identical test suites is not always right. Define the **measurement contract** and surface differences—reporting "unit coverage" and "combined coverage" separately when helpful.

**High coverage does not prove sound test oracles.** Tests executing branches without asserting expected outputs achieve high coverage while letting logic bugs escape.

## 13. Normalizing Churn and Change Scope

**Churn** relates to lines added/deleted or edit counts over a period. Comparing fairly requires knowing:

- Are moved lines or renamed files counted?
- Are formatter migrations included?
- Are tests and generated code separated?
- Is "one edit" counted per commit, PR, or logical change?
- Are time windows identical?
- How many features or requirements shipped during the window?
- Did one module release much more often than the other?

Hypothetical example:

| Unit | Production Java NCLOC | Total counted added/deleted lines in period |
| --- | ---: | ---: |
| A | 2,400 | 800 |
| B | 1,800 | 300 |

Raw ratios:

- A: **800 / 2,400 ≈ 0.33**.
- B: **300 / 1,800 ≈ 0.17**.

This is **not the unique fraction of code changed**, since one line may be edited repeatedly and diffs count additions/deletions per line. It is simply a churn ratio under an agreed rule, requiring context on delivered work, file moves, and lifecycle stage.

Higher churn in A may reflect planned feature delivery. Treating high churn as "bad code" pushes teams to game commits or skip needed edits, ruining the metric.

## 14. Java 17 Example Enforcing Comparison Contracts

When automating reports, attach **scope metadata** directly to measurements. The Java 17 example below rejects comparing snapshots from **different periods or protocols**, and avoids silently returning 0% when a denominator is zero.

This class demonstrates **post-collection calculation**. It does not scan repositories, measure coverage, or audit upstream input quality.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class MetricEvidence {
    private MetricEvidence() {
    }

    public record Scope(
            String sourceKind,
            String protocolId,
            String period) {

        public Scope {
            requireNonBlank(sourceKind, "sourceKind");
            requireNonBlank(protocolId, "protocolId");
            requireNonBlank(period, "period");
        }
    }

    public record Snapshot(
            String component,
            Scope scope,
            long productionNcloc,
            long confirmedProductionDefects,
            long coveredBranches,
            long totalBranches) {

        public Snapshot {
            requireNonBlank(component, "component");
            Objects.requireNonNull(scope, "scope");
            if (productionNcloc < 0 || confirmedProductionDefects < 0
                    || coveredBranches < 0 || totalBranches < 0
                    || coveredBranches > totalBranches) {
                throw new IllegalArgumentException(
                        "Invalid metric counts");
            }
        }
    }

    public record Comparison(
            BigDecimal leftDefectsPerKloc,
            BigDecimal rightDefectsPerKloc,
            BigDecimal leftBranchCoveragePercent,
            BigDecimal rightBranchCoveragePercent) {
    }

    public static Comparison compare(Snapshot left, Snapshot right) {
        requireComparable(left, right);

        return new Comparison(
                defectDensity(left),
                defectDensity(right),
                percent(left.coveredBranches(), left.totalBranches()),
                percent(right.coveredBranches(), right.totalBranches()));
    }

    public static BigDecimal combinedBranchCoverage(
            Snapshot left, Snapshot right) {
        requireComparable(left, right);

        long covered = Math.addExact(
                left.coveredBranches(), right.coveredBranches());
        long total = Math.addExact(
                left.totalBranches(), right.totalBranches());
        return percent(covered, total);
    }

    private static void requireComparable(
            Snapshot left, Snapshot right) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");

        if (!left.scope().equals(right.scope())) {
            throw new IllegalArgumentException(
                    "Measurement scopes are different");
        }
    }

    private static BigDecimal defectDensity(Snapshot snapshot) {
        if (snapshot.productionNcloc() == 0) {
            throw new IllegalArgumentException(
                    "Defect density denominator is zero");
        }

        return BigDecimal.valueOf(
                snapshot.confirmedProductionDefects())
                .multiply(BigDecimal.valueOf(1_000L))
                .divide(BigDecimal.valueOf(
                        snapshot.productionNcloc()),
                        2, RoundingMode.HALF_UP);
    }

    private static BigDecimal percent(long part, long total) {
        if (total == 0) {
            throw new IllegalArgumentException(
                    "Coverage denominator is zero");
        }

        return BigDecimal.valueOf(part)
                .multiply(BigDecimal.valueOf(100L))
                .divide(BigDecimal.valueOf(total),
                        2, RoundingMode.HALF_UP);
    }

    private static void requireNonBlank(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    name + " must not be blank");
        }
    }
}
~~~

### Why Does the Example Enforce Scope Checks?

- **Scope** binds source category, protocol version, and observation period to the counts.
- **compare** throws when two Scopes differ instead of putting incompatible data into one table.
- **productionNcloc** serves as the defect-density denominator rather than mixing all files.
- **coveredBranches/totalBranches** stay paired so pooling never averages raw percentages.
- **Zero denominators** never quietly return 0, because "nothing to measure" differs from "0% covered."
- **BigDecimal** avoids binary floating-point artifacts in reports and fixes rounding behavior.

**Important limit:** Checking Scope string equality only validates supplied metadata. It **does not prove** both pipelines actually followed the same protocol. In real systems, `protocolId` should point to a controlled measurement config stored with collection evidence. A Snapshot can still carry wrong metadata even with clean field names.

Components must also be verified as **comparable in purpose** beyond what this helper class can check automatically.

## 15. JUnit 5 Tests for Comparison and Aggregation

JUnit 5 can verify these exact calculations from the earlier dataset:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class MetricEvidenceTest {
    private static final MetricEvidence.Scope SCOPE =
            new MetricEvidence.Scope(
                    "JAVA_PRODUCTION_HANDWRITTEN",
                    "METRIC_PROTOCOL_V1",
                    "2026-Q3");

    private static MetricEvidence.Snapshot moduleA() {
        return new MetricEvidence.Snapshot(
                "A", SCOPE, 2_400L, 9L, 72L, 90L);
    }

    private static MetricEvidence.Snapshot moduleB() {
        return new MetricEvidence.Snapshot(
                "B", SCOPE, 1_800L, 7L, 35L, 40L);
    }

    @Test
    void computesDensityAndBranchCoverage() {
        var comparison = MetricEvidence.compare(moduleA(), moduleB());

        assertEquals(new BigDecimal("3.75"),
                comparison.leftDefectsPerKloc());
        assertEquals(new BigDecimal("3.89"),
                comparison.rightDefectsPerKloc());

        assertEquals(new BigDecimal("80.00"),
                comparison.leftBranchCoveragePercent());
        assertEquals(new BigDecimal("87.50"),
                comparison.rightBranchCoveragePercent());
    }

    @Test
    void aggregatesCoveredAndTotalBranchesBeforeDividing() {
        assertEquals(new BigDecimal("82.31"),
                MetricEvidence.combinedBranchCoverage(
                        moduleA(), moduleB()));
    }

    @Test
    void rejectsDifferentReportingPeriods() {
        var otherScope = new MetricEvidence.Scope(
                "JAVA_PRODUCTION_HANDWRITTEN",
                "METRIC_PROTOCOL_V1",
                "2026-Q2");

        var other = new MetricEvidence.Snapshot(
                "C", otherScope, 100L, 1L, 1L, 2L);

        assertThrows(IllegalArgumentException.class,
                () -> MetricEvidence.compare(moduleA(), other));
    }

    @Test
    void rejectsDifferentMeasurementProtocols() {
        var otherScope = new MetricEvidence.Scope(
                "JAVA_PRODUCTION_HANDWRITTEN",
                "METRIC_PROTOCOL_V2",
                "2026-Q3");

        var other = new MetricEvidence.Snapshot(
                "C", otherScope, 100L, 1L, 1L, 2L);

        assertThrows(IllegalArgumentException.class,
                () -> MetricEvidence.compare(moduleA(), other));
    }

    @Test
    void doesNotInventRatioWhenDenominatorIsZero() {
        var empty = new MetricEvidence.Snapshot(
                "Empty", SCOPE, 0L, 0L, 0L, 0L);

        assertThrows(IllegalArgumentException.class,
                () -> MetricEvidence.compare(empty, moduleA()));
    }
}
~~~

This illustrates **testing calculations and rejecting incomparable data**. Production use also requires rules for missing coverage, upstream data checks, config audits, and domain exceptions; never mistake calculator unit tests for proof the whole metric pipeline is accurate.

## 16. When to Record "Not Comparable" Instead of Forcing a Ratio

Quality reports encounter situations like:

| Situation | Responsible reporting |
| --- | --- |
| Module has zero production lines in selected scope | Record **N/A** or omit defect density; explain zero denominator. |
| Module has only 4 methods | Report raw counts and per-method figures; avoid heavy percentile claims. |
| Service deployed for only 7 days | State exposure time; never compare straight to a 90-day service. |
| Two coverage tools use different rules | Report separately or re-measure with one consistent pipeline. |
| Defects lack component attribution | Flag missing data; do not allocate arbitrarily just to emit a rate. |
| Unclear whether generated code was excluded | Mark scope unverified; keep out of rankings. |
| Two services differ starkly in traffic or domain | Present within cohorts and context; never label good/bad from one metric. |

**N/A is not 0.** An uncomputable rate due to missing denominator differs fundamentally from a true 0% rate. Turning N/A into 0 makes dashboards show "zero risk" for unmeasured components.

## 17. Handling Structural Refactors or Ownership Transfers

A component may be split, renamed, or moved partially into a shared module. Without adjusting history, dashboards may report:

- Module A's LOC plummeted.
- The new module's churn spiked abnormally.
- Module A's bugs dropped because attribution rules shifted.
- Coverage jumped because hard-to-test code moved out of scope.

These movements **can be measurement boundary shifts**, not genuine quality changes.

Annotate milestones such as:

1. **Module restructuring:** which code moved and which team owns it now?
2. **Ownership transfer:** who handles measurement and bug triage post-handoff?
3. **Metric definition update:** does history need recalculation?
4. **Tool or rule change:** are before/after results still compatible?
5. **Service/runtime split:** were traffic and incident attributions split accordingly?

To keep continuous trend series, compare only **scope-compatible periods** or recalculate under one definition when historical data allows. Never splice incompatible scopes together without marking the transition.

## 18. Do Not Use Normalization to Build an Absolute Leaderboard

Normalization is essential, yet it never turns metrics into final quality verdicts:

- **Fewer LOC/KLOC** does not guarantee right logic.
- **Fewer reported bugs** does not prove fewer bugs exist; usage or tests may simply be lower.
- **High coverage** does not prove tests have accurate expected values.
- **Low complexity** can be achieved by hiding logic behind hard-to-trace indirection.
- **Low churn** can reflect stability, or neglected maintenance.
- **Low latency** can come from skipped permission checks or incomplete processing.

Organizations using metrics for rewards, penalties, or individual rankings incentivize people to **optimize numbers over real quality**. Metrics should trigger risk discovery and investigation, never replace reading requirements, tests, code, and user impact.

### A Responsible Decision Statement

Instead of concluding:

> "B has 3.89 bugs/KLOC while A has 3.75, so B is lower quality."

Say:

> "Under the hand-written production Java scope and matching measurement protocol this period, B's defect density is slightly above A's. Counts remain small and differences in mission, load, and bug detection are not controlled for. Inspect defect types, severities, and root causes before setting priorities."

The comparison stays **transparent**, without stretching beyond what the evidence supports.

## 19. Workflow for Scope Normalization Before Comparing

A practical process for reviews or quality reports:

~~~mermaid
flowchart TD
    A["State decision question"] --> B["Select observation unit and cohorts"]
    B --> C["Lock definitions, sources, and scope"]
    C --> D["Fix period / revision / tools"]
    D --> E{"Is data compatible?"}
    E -- "No" --> F["Re-measure, group separately, or report N/A"]
    E -- "Yes" --> G["Compute raw numerators and denominators"]
    G --> H["Aggregate with proper weights / units"]
    H --> I["Check distributions, data quality, and context"]
    I --> J["Identify investigation questions / next actions"]
~~~

Step-by-step:

1. **Start from the question:** finding review spots, measuring operational bugs, or evaluating a change?
2. **Identify the subject:** module, service, method, API, request, or release?
3. **Select peer cohorts:** avoid pitting a parser library against a UI endpoint just because both use Java.
4. **Lock the metric contract:** definition, counting rule, numerator, denominator, include/exclude, and sources.
5. **Fix conditions:** revision, window, tool, test profile, traffic/workload where relevant.
6. **Check completeness:** missing data, zero denominators, transferred code, and unattributed bugs.
7. **Compute and aggregate right:** never casually average ratios or percentiles when formulas break.
8. **Read alongside context:** risk profile, business rules, change history, distributions, and criticality.
9. **Pick verifiable actions:** choose code/tests to inspect deeper, without ranking individuals on a number.
10. **Save protocol and results:** enable reproducibility and fair future comparisons.

### Quick Reviewer Checklist

- **Do both tables use the same metric definition?**
- **Are include/exclude scopes identical and verified?**
- **Are production, tests, generated code, and dependencies mixed accidentally?**
- **Do numerator and denominator share the same component and period?**
- **Do component ages, workloads, and missions differ substantially?**
- **Are missing data and zero denominators handled properly?**
- **Are pooled rates computed from raw counts rather than unweighted averages?**
- **Did tools, formatters, CI profiles, or ownership change mid-period?**
- **Do conclusions stay within what the metric actually measures?**
- **Does it point to concrete next checks or tests?**

## 20. Practice Exercises

### Exercise 1 — Misleading Total LOC

Module X has 1,500 production lines, 300 test lines, and 5,000 generated lines. Module Y has 2,000 production lines, 1,000 test lines, and 0 generated lines.

**Question:** Which module is larger in total file lines? Which holds more hand-written production code?

**Hint:** X totals **6,800 lines** vs. Y's **3,000 lines**. Yet if production code is hand-written and counted consistently, Y holds **500 more production lines**. Both answers are right under different scopes.

### Exercise 2 — Defects Over Different Periods

Module A has 12 confirmed defects in 30 days; Module B has 20 defects in 180 days. Both use the same bug classification, with no traffic data yet.

**Question:** Can we conclude A is better because 12 is less than 20?

**Hint:** No. At minimum align timeframes and exposure; then inspect severity, mission, and detection channels.

### Exercise 3 — Wrongly Pooled Coverage

Module A covers 9/10 branches; Module B covers 10/100 branches. A report averages the percentages: `(90% + 10%)/2 = 50%`.

**Question:** What is the pooled branch coverage across A+B?

**Hint:** **(9+10)/(10+100) = 19/110 ≈ 17.27%**. 50% is an unweighted **module average**, not the fraction of total branches covered.

### Exercise 4 — Zero Denominator

A module contains only generated code. Under the metric contract, its hand-written production NCLOC is 0. One defect was found in the generated client during the period.

**Question:** Can we report 0 defects/KLOC since "there is no hand-written code"?

**Hint:** No. Division by zero is **undefined**, and the numerator lies outside the excluded scope. Report N/A, route the defect to appropriate analysis, or pick a suitable metric contract.

### Exercise 5 — Two Services With Different Traits

Service A is a public catalog read API serving millions of requests daily. Service B executes payments with thousands of transactions under strict financial and access rules.

**Question:** Does an identical 0.1% failed-request rate mean equal risk?

**Hint:** No. Consider severity, error type, side effects, recoverability, request volume, and business requirements. Equal rates do not prove equal risk.

### Exercise 6 — Formatter Increases LOC

A team upgrades a formatter and physical LOC rises 18%, while logical statements stay flat and no features were added.

**Question:** Should you report "complexity jumped 18%"?

**Hint:** No. That is layout noise. For trend tracking, preserve counting rules, annotate the formatter milestone, and use appropriate complexity metrics.

### Exercise 7 — Slick Leaderboard Missing Definitions

A dashboard ranks modules by a "quality score" built from LOC, test coverage, defect count, and churn without disclosing formulas, periods, or generated-code exclusions.

**Question:** Why shouldn't it drive immediate refactoring decisions?

**Hint:** Comparability, weights, and data sources cannot be verified. Request the measurement contract, raw values, limits, and purpose; use outputs only as investigation cues, never automated verdicts.

---

**Key takeaway:** Before comparing quality metrics across two components, **normalize boundaries, definitions, data sources, denominators, timeframes, and peer groups**. Dividing by LOC or formatting as a percentage does not make apples-to-oranges data fair. A sound conclusion states **what is measured, what remains unmeasured, and what verification comes next**, helping metrics guide code improvement instead of misleading decisions.
