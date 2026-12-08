# Define the Question Before Choosing the Metric

In the **Quality Metrics** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn a step that is often skipped before opening a dashboard or setting a target like "coverage above 80%": **defining the exact question that needs to be answered to make better engineering decisions**.

The **CODE_QUALITY_FUNDAMENTALS** module focuses on understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. A *metric* is a tool for observing part of those properties. It helps detect trends, raise questions, test hypotheses, and track the impact of changes. However, a good number does not automatically mean good software: 100% branch coverage can still miss a bug right at a threshold; a short method can still be very hard to understand; a shorter review time does not guarantee a high-quality review.

> **Do not start by asking "what metrics should we measure?". Start with "what do we need to know, so that who can decide what, within what scope and timeframe?".**

This lesson guides you through turning a **quality goal → question to answer → appropriate evidence → well-defined metric → actionable step**, along with the limitations of using metrics in Java development.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between a **quality goal**, a **question to answer**, a **metric**, and an **evidence-based decision**.
2. Formulate a concrete measurement question about correctness, readability, testability, complexity, or modifiability of code.
3. Choose one or more metrics that fit the question, rather than defaulting to LOC, coverage, or bug count for every problem.
4. Define a metric's unit, denominator, code scope, time window, data source, and exclusion criteria.
5. Explain the limitations of metrics such as coverage, cyclomatic complexity, defect count, lead time, and operational latency.
6. Recognize the risk of optimizing for a metric (*Goodhart's law*), as well as false conclusions from incomplete data, small samples, or non-comparable comparisons.
7. Combine quantitative metrics with code reviews, tests, and qualitative observations to make safe decisions.
8. Design a small, actionable measurement plan that can be revisited when goals change.

## 2. Why Define the Question First?

A team might start with goals that sound reasonable:

- "Coverage must reach 90%."
- "Every method must be under 30 lines."
- "Reported bugs must drop by 50%."
- "Review every PR within one hour."

Without knowing what problem needs to be solved, those thresholds easily turn into **vanity targets**. A team can raise coverage with tests that do not assert outcomes, split one method into many vaguely named helpers, reduce bug counts by not logging bugs, or approve PRs too quickly just to meet review-time targets.

A more actionable question is:

> "In changes to fee-calculation logic over the past three months, at which boundary conditions did bugs escape, and do current regression tests protect those conditions?"

This question points to multiple kinds of evidence: incident history, boundary conditions in the specification, existing tests, branch coverage of the relevant code, and review findings. A repository-wide coverage percentage might **not be the most suitable answer**.

### 2.1. Two Ways to Start

| Starting from a metric | Starting from a question |
| --- | --- |
| "Increase line coverage to 90%." | "Which critical pieces of logic are not yet executed by automated tests?" |
| "Reduce lines per method." | "Which methods make it hard for newcomers to understand behavior or are frequently mis-edited?" |
| "Reduce open bug count." | "Which severe bugs are still reaching users, and why were they not caught earlier?" |
| "Increase commits per day." | "Are needed changes being delivered safely with acceptable wait times and failure rates?" |
| "Lower p95 at all costs." | "Which user operations exceed latency requirements, under which load patterns, and where is time being spent?" |

The right-hand column does not name a metric immediately. That is intentional: **the question determines how to measure**, and the measurement should be chosen for the property the question aims to clarify.

## 3. Distinguishing Goals, Questions, Metrics, and Actions

A simple thinking framework similar to the *Goal–Question–Metric (GQM)* approach:

~~~text
Quality goal
        |
        v
Question needing an answer
        |
        v
Appropriate evidence and measurement
        |
        v
Interpretation in context
        |
        v
Decision / action
        |
        v
Re-measure and review results
~~~

### 3.1. A Goal Is What You Want to Improve

Example: **reduce the risk of miscalculating amounts in the ordering system when pricing policies change**.

A good goal stays close to real needs: reducing discrepancies, improving recoverability, helping others modify logic safely. "Raise the quality score to 95" does not tell you why that number is useful.

### 3.2. A Question Is a Knowledge Gap to Clarify

Examples:

1. Which groups of conditions most often cause bugs when pricing logic changes?
2. Does the test suite verify values right at the threshold, just below it, and just above it?
3. Are error-handling branches in the recently modified code being executed?
4. When a discrepancy is detected, how long does it take to identify the rule and the responsible place in code?
5. Is the release process letting pricing bugs slip into production?

Not every question requires a percentage metric. A question like "why does this calculation depend on the pre-discount subtotal?" may be better answered by **specifications, ADRs, and code reviews**, not a dashboard.

### 3.3. A Metric Is a Specific Observation

Example: **the proportion of executed branches in the modified pricing code of a PR**, measured by the chosen coverage tool.

The metric answers a very narrow question: were the branches counted by the tool executed? It **does not answer** whether the calculated amount is right, whether assertions are strong, or whether all business edge cases are covered.

### 3.4. An Action Is What Changes Given the Evidence

Examples:

- If an important branch was never executed, add a test that triggers that scenario with meaningful assertions.
- If both branches are executed but a bug occurred right at the threshold, add boundary-value tests and review the test oracle.
- If the issue comes from legacy data versions, add contract/integration tests rather than only increasing unit coverage.
- If the cause is still unknown, investigate further instead of immediately blocking every PR with a fixed percentage.

**A metric is useful when it has a clear link to an actionable decision.**

## 4. What Makes a Good Measurement Question?

Before choosing a metric, complete the question across six components.

| Component | Question to answer | Java example |
| --- | --- | --- |
| **Subject** | What part are we observing? | The quotation module, not the entire monorepo. |
| **Attribute** | What do we want to know about it? | Ability to catch regressions at boundary conditions. |
| **Context** | Under what data, load, or requirements? | Free-shipping policy by customer tier. |
| **Timeframe** | When, and compared to what period? | PRs over the past six weeks. |
| **Decision-maker** | Who will use the answer? | Reviewers and the team owning fee-calculation logic. |
| **Action** | What will be done with the result? | Add tests, adjust contracts, or refine module boundaries. |

A concrete question:

> "In PRs modifying the quotation module's shipping policy over the past six weeks, are there any new conditional branches not yet executed by tests or boundary scenarios lacking assertions, so the team can decide which tests to add before release?"

This question specifies scope, timeframe, evidence, and who can act. It does not force a single metric.

### 4.1. Use the "So What If We Know This Number?" Check

Suppose a team wants to collect the number of methods per class.

Follow up with: **"If that number rises from 12 to 18, what will we decide?"**

- If nobody knows, the metric may just be decorative data.
- If it is meant to identify classes carrying too many responsibilities, additional evidence is needed: do changes frequently touch unrelated methods, does the class have multiple reasons to change, or are there bugs caused by shared state?
- If it is used to evaluate a developer's productivity, reconsider—method count has **no simple relationship** with contribution or quality.

Not every question needs to turn into an automated gate decision. Some metrics are signals to **prioritize investigation**, not to accept or reject a change on the spot.

## 5. Choosing Evidence That Matches the Question

**Quantitative** data helps observe scope, frequency, and trends. **Qualitative** analysis helps explain root causes, semantics, and context. Combining them is usually better than relying on either alone.

| Question to answer | Potentially suitable evidence | What a single number easily misses |
| --- | --- | --- |
| Is critical logic executed by tests? | Line/branch coverage by module or diff, reviewing related tests. | Whether tests have accurate assertions. |
| Do tests detect small faults in logic? | Regression tests, mutation testing, boundary-case reviews. | Equivalent mutants and unmodeled requirements. |
| Can maintainers quickly understand a feature? | Task-based reviews, onboarding feedback, cognitive complexity as a signal. | Cost of navigating across files and domain semantics. |
| Do changes frequently cause post-deploy issues? | Change-linked incidents, rollback/hotfix rate. | Change difficulty and reporting inconsistencies. |
| Where is latency being spent? | Profiling, traces, p95 by endpoint and load pattern. | Individual dependency times and data/load differences. |
| Is an API change safe for clients? | Contract tests, client version analysis, integration cases. | Unobserved clients or usage paths. |
| Are security policies enforced? | Authorization tests, design reviews, targeted scans, real incidents. | Classes of bugs that tools cannot check. |
| Is the team slowed down by reviews or environments? | PR/pipeline timelines, interviews, bottleneck analysis. | Review quality and true causes of delay. |

**There is no universal metric suite that answers every quality question.** Select based on the specific purpose and risk level.

## 6. Distinguishing Common Metric Categories

The metrics below can support **CODE_QUALITY_FUNDAMENTALS**, but their meaning depends on the question asked.

### 6.1. Code Structure Metrics

Examples: lines of code (LOC), cyclomatic complexity, cognitive complexity, inter-module dependencies, duplication rate.

They are useful for **choosing where to inspect closely**. However:

- A long method is not necessarily hard to understand.
- A short method can hide complex conditions.
- Extracting branches into helpers may lower the caller's score without removing business decisions.
- Duplication can be intentional when two similar blocks evolve independently; merging them wrongly creates coupling.

### 6.2. Testing Evidence Metrics

Examples: line coverage, instruction coverage, branch coverage, flaky test rate, mutation score, pass rate per test suite.

They answer different questions:

- Coverage: **which parts were executed?**
- Mutation score: **do tests detect certain simulated code changes?**
- Flaky test rate: **are test outcomes stable under supposedly identical conditions?**

None of these metrics alone proves the entire system is correct.

### 6.3. Change and Defect Metrics

Examples: production incidents linked to a release, deployment rollback rate, time to recovery, time from PR creation to deployment.

These metrics reflect **change processes and operational outcomes**, not directly whether an individual writes good or bad code. Risk profiles and differences across products must be considered when comparing.

### 6.4. Performance and Resource Metrics

Examples: p95 latency, throughput, CPU, heap, GC pauses, database queries per request, cache hit rate.

They are helpful when goals involve speed, cost, or scalability. However, a high cache hit rate can accompany stale or wrong data; low CPU does not guarantee fast responses if the system is waiting on the network.

### 6.5. Operational and Security Metrics

Examples: API error rate by code/endpoint, time to detect and remediate incidents, actionable alerts, proportion of critical security checks performed.

Alert count does not directly represent safety. Few alerts might come from loose rules, limited scanning, or blind spots; many alerts might be false positives. You need to evaluate **detection capability, severity, and remediation of real issues**.

## 7. Java Example: Why Ask the Right Question Before Checking Coverage

Suppose a team updates the shipping fee rules:

- `STANDARD` customers get free shipping from **500,000** smallest currency units and up.
- `PREMIUM` customers get free shipping from **300,000** and up.
- Orders below the respective threshold pay a **30,000** fee.
- A negative subtotal is invalid input.
- This is a hypothetical example of a pure calculation; there is no database, payment processing, or time-varying policy.

### 7.1. A Version With a Bug Right at the Threshold

~~~java
import java.util.Objects;

enum CustomerTier {
    STANDARD, PREMIUM
}

final class ShippingFeePolicy {
    private ShippingFeePolicy() {}

    static long fee(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        long freeFrom = tier == CustomerTier.PREMIUM ? 300_000 : 500_000;

        // BUG: exact threshold must be free.
        return subtotalCents > freeFrom ? 0 : 30_000;
    }
}
~~~

An author might say: "We need to prove that all branches in the method are executed."

That is a **coverage question**, not yet a complete question about **rule correctness**.

### 7.2. Tests That Execute Every Branch Yet Miss the Bug

With JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void standardClearlyBelowAndAboveThreshold() {
        assertEquals(30_000,
                ShippingFeePolicy.fee(400_000, CustomerTier.STANDARD));
        assertEquals(0,
                ShippingFeePolicy.fee(600_000, CustomerTier.STANDARD));
    }

    @Test
    void premiumClearlyBelowAndAboveThreshold() {
        assertEquals(30_000,
                ShippingFeePolicy.fee(250_000, CustomerTier.PREMIUM));
        assertEquals(0,
                ShippingFeePolicy.fee(350_000, CustomerTier.PREMIUM));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.fee(-1, CustomerTier.STANDARD));
    }
}
~~~

In this simple source model, these tests drive the negative condition, customer-tier selection, and fee condition through the outcomes needed to execute both directions. A *branch coverage* report can be very high—even 100% for the branches the tool counts in this method.

**Yet the entire test suite passes even though the method is wrong right at the threshold.** This does not contradict coverage: the metric measures whether branches were executed, not whether every value within a branch returns the right result. Exact percentages also depend on how Java tools count bytecode/branches, so you must read the tool's definition accurately.

### 7.3. Change the Question, Choose Different Evidence

A better question:

> "Does the function correctly enforce the **threshold-and-above** rule for each customer tier?"

Then tests must verify boundary values:

~~~java
@Test
void standardAtExactThresholdMustBeFree() {
    assertEquals(0,
            ShippingFeePolicy.fee(500_000, CustomerTier.STANDARD));
}

@Test
void premiumAtExactThresholdMustBeFree() {
    assertEquals(0,
            ShippingFeePolicy.fee(300_000, CustomerTier.PREMIUM));
}
~~~

These two tests **fail on the buggy version**, even though the previous suite already exercised both the 0 fee and 30,000 fee paths. Fixing it to match the requirement:

~~~java
// In ShippingFeePolicy.fee:
return subtotalCents >= freeFrom ? 0 : 30_000;
~~~

Valuable evidence here includes:

1. A specification clearly stating "from the threshold and above".
2. Tests at exactly 500,000 and 300,000 catching the wrong operator.
3. Tests below and above the threshold protecting both directions.
4. Coverage helping spot unexecuted new branches, without replacing boundary-value selection.

### 7.4. Same Method, Different Questions

| Question | Appropriate metric/evidence | What cannot be concluded from one metric |
| --- | --- | --- |
| Have the branches in `fee` been executed by tests? | Method branch coverage and test list. | That the 300,000 or 500,000 thresholds are right. |
| When updating the policy, could boundary bugs appear? | Boundary tests, oracle review, related bug history. | That high coverage prevents all bugs. |
| Does the method consume heavy CPU in production? | Profiling and execution time under real load. | That a short method is automatically fast. |
| Do clients receive the right fee from the API? | Contract/integration tests, real customer data and policies. | That unit tests on the method suffice for integration. |
| Can a newcomer modify this policy easily? | Task-based review, time to locate edit points, naming/contract review. | That fewer lines automatically mean easier changes. |

**Takeaway from the example:** the question decides what kind of evidence we need. No single coverage percentage replaces every question about quality.

## 8. From Question to a Reproducible Metric Definition

After choosing a metric, the next step is describing it clearly enough that two people measuring independently reach the same interpretation.

A measurement specification should include:

- **Name and purpose:** which question does the metric answer?
- **Unit:** %, count, milliseconds, days, defects per unit of volume?
- **Numerator and denominator:** which cases are counted and which are excluded?
- **Subject and scope:** module, endpoint, service, PR, or whole product?
- **Timeframe:** per build, week, month, pre/post release?
- **Data source:** CI tool, issue tracker, telemetry, logs, review outcomes?
- **Comparison conditions:** configuration, load type, environment, version, and data distribution?
- **Limitations:** what can the metric not tell you?
- **Intended action:** when it rises, falls, or spikes, what will the team investigate or change?

### 8.1. Example: Defining Branch Coverage of Changed Code

Suppose the goal is to find unexecuted new business branches:

~~~text
Name: Branch coverage of changed code
Subject: Branches counted by the tool in Java code modified in the PR
Numerator: Branches in that scope executed by tests
Denominator: Total branches in scope after applying filter rules
Timing: CI build of the commit under review
Source: Report from the configured coverage tool
Action: Review each unexecuted branch; add tests with assertions
        or explain why it is unnecessary/unreachable
Limitation: Does not measure test oracle quality, boundary values, integration bugs, or overall correctness
~~~

This definition must still match **how the tool actually supports diff coverage**. Do not claim to be measuring diff branch coverage if the pipeline only provides repository-wide line coverage.

### 8.2. Example: Flaky Test Rate

A definition might be:

\[
\text{Flaky run rate} =
\frac{\text{Number of test runs that fail and then pass without relevant code changes}}
{\text{Number of test runs in the observed set}}
\times 100\%
\]

This formula is just **one illustrative operational definition**. Another team might measure by *test case* rather than by run, or run multiple repetitions in a controlled environment.

To conclude a test is flaky, you must consider environment, infrastructure, and test-data changes; a single passing rerun does not prove the fault is not in the product. Without clarifying how counts are collected, "2% flaky rate" is easily misunderstood.

### 8.3. Example: Change Failure Rate

One measurement could be the number of deployments in a defined period requiring a rollback, hotfix, or remediation due to a related defect, divided by the total number of deployments in that scope.

But you must clarify:

- Is "one deployment" defined at the service level or whole-system level?
- Which incidents count as caused by this change?
- How is an incident affecting multiple deployments counted?
- Are planned hotfixes included?
- Is recording consistent across periods or teams?

**The denominator and classification rules matter just as much as the numerator.**

## 9. Normalize Scope Before Comparing

Metrics without scope easily lead to false conclusions. "Bugs dropped 30%" could just mean fewer users, a narrowed reporting scope, or a changed classification rule.

### 9.1. Compare Like With Like Under Equivalent Conditions

For example, two Java modules have different characteristics:

- Module A performs pure calculations, easy to unit-test with many cases.
- Module B orchestrates a database and external APIs, with many infrastructure failure paths.

If A has 95% line coverage and B has 75%, that is not enough to conclude B has lower quality. You need the **question, risk level, scope, and test types** for each module.

Similarly, comparing before-and-after p95 latency when request volume, payload size, or endpoint mix changed can mask the true cause.

### 9.2. Different Denominators Create Different Impressions

Suppose across two illustrative weeks:

| Week | Reported defects | Operations processed | Defects per 10,000 operations |
| --- | ---: | ---: | ---: |
| A | 20 | 100,000 | 2 |
| B | 30 | 300,000 | 1 |

Absolute defects rose from 20 to 30, while the rate per operation dropped from 2 to 1 per 10,000 operations. These two conclusions **do not contradict each other**: they answer different questions.

Even so, "operations processed" might not be the right denominator for every defect. If users vary in how likely they are to report bugs or collection methods changed, further investigation is needed.

### 9.3. Avoid Mixing Disparate Groups

A single p95 across an entire API can hide a slowdown in the checkout endpoint while a faster catalog-read endpoint receives more traffic. You may need to segment by endpoint, load type, region, or version—provided segmentation is appropriate and avoids exposing unnecessary sensitive data.

When aggregating across groups, shifts in group proportions can make the overall trend differ from every individual group's trend. Before comparing, ask: **"Are we measuring the same set of subjects over time?"**

## 10. Variability, Sample Size, and Confidence

Small sample sizes cause percentages to swing sharply.

Suppose a service has 5 releases in a month and 1 needs a rollback: the simple rate is 20%. Next month it has 4 releases and 0 rollbacks: the rate is 0%. You **cannot claim the process improved sustainably** from just those two small samples.

When reading metrics, pay attention to:

1. **Actual observation count:** how many PRs, builds, requests, or incidents?
2. **Data distribution:** is the mean skewed by a few extreme values?
3. **Natural variation:** how much does the metric normally fluctuate when the process does not change?
4. **Data source changes:** were tools, filters, or definitions updated?
5. **Seasonality and load effects:** campaigns, major releases, holidays?
6. **Observation window:** long enough to see trends while still relevant to current decisions?

You do not need to turn every dashboard into a complex statistical study. But recording **sample size, timeframe, and variability** prevents overconfident conclusions.

### 10.1. Averages and Percentiles Serve Different Goals

When studying latency:

- **Mean** gives an idea of average cost under the sampled conditions.
- **p50** describes the median value.
- **p95/p99** draws attention to slow requests in the tail of the distribution.

If the goal is ensuring users do not wait too long for most requests, p95 may be more suitable than the mean. Yet p95 also requires **enough observations and sensible grouping**; you cannot draw firm tail conclusions from a handful of requests.

### 10.2. Correlation Does Not Automatically Indicate Causation

If coverage rises and production defects fall in the same quarter, that is encouraging, but it does not prove higher coverage **caused** the defect drop. Over the same period, the team might have reduced change scope, improved reviews, fixed architecture, or seen user traffic shift.

To decide where to invest next, look for a plausible mechanism: which defect classes did the new tests catch, which defects escaped previously, and how did process changes actually take effect?

## 11. Leading and Lagging Indicators

Some metrics describe **early actions or conditions**, while others describe **outcomes that have already occurred**.

| Category | Examples | Useful because | Limitation |
| --- | --- | --- | --- |
| **Leading** | Risky branches covered by tests, invariant checks, review wait time. | Allows action before an incident occurs. | May not predict outcomes if underlying assumptions are wrong. |
| **Lagging** | Severe defects reaching users, rollback count, recovery time. | Tied to real-world impact. | Often appears late and is influenced by many external factors. |

A metric does not always belong permanently to one group. Review time can be an outcome of a workflow while also acting as an early warning sign of delivery delays.

**A useful combination:** use lagging indicators to see whether goals are met, and leading evidence to identify **concrete practices to improve**. Never treat a leading metric as the final goal.

## 12. Choose a Balanced Set of Signals Instead of One Number

A major quality question usually needs multiple perspectives.

Example goal:

> "Over the next three months, pricing policy changes must become safer without making code changes slower or harder to understand."

You can choose three groups of evidence:

| Perspective | Potential metrics/signals | How to interpret |
| --- | --- | --- |
| **Correctness** | Severe pricing discrepancies reaching production; tests on key boundaries. | Are real defects dropping; are rules protected? |
| **Modifiability** | Time to complete comparable changes; number of places edited for one rule. | Is updating a policy easier, or is coupling growing? |
| **Verifiability** | Branches of modified code executed; oracle reviews; regression tests. | Are test gaps spotted and right results verified? |

If delivery time speeds up after a change but pricing discrepancies rise, it cannot be called an overall success. If coverage rises but every requirement change touches six modules, the structure may be getting harder to maintain.

### 12.1. Guardrail Metrics

When optimizing for one goal, track what **must not get worse**.

Examples:

- Increasing throughput → watch error rates, tail latency, and memory.
- Shortening review time → watch post-deploy incidents and risk-check quality.
- Raising coverage → watch flaky tests, assertion quality, and CI duration.
- Reducing LOC → watch helper count, coupling, and time to understand logic.

Guardrails are not absolute guarantees. They help spot **side effects of optimizing a single number**.

## 13. Goodhart's Risk: When a Metric Becomes a Vanity Target

A widely summarized idea states: **when a measure becomes a target, it can lose its ability to represent what you originally wanted to measure**.

In software development, this appears in several ways:

### 13.1. Coverage as the Target

If the only demand is 90% coverage, a team might add tests that just invoke methods or check `assertNotNull` on complex objects. Coverage rises while business bugs remain undetected.

**How to mitigate:** review important scenarios, assertions, and test oracles; use coverage to spot execution gaps, not as the sole criterion.

### 13.2. Bug Count as the Target

If a team is judged by "the fewer bugs the better," they may reclassify issues, delay logging, or discourage bug reports. Data becomes unreliable even though actual quality did not improve.

**How to mitigate:** encourage honest reporting, distinguish severities, and track user impact and root causes.

### 13.3. Delivery Speed as the Target

If judged by commit count or closed PRs, a team may split changes into meaningless tiny slices or prioritize volume over testing. Complex, high-value tasks can look "low-productivity."

**How to mitigate:** measure safe, valuable change delivery at the **process/team** level alongside quality, stability, and real user feedback.

### 13.4. Complexity Score as the Target

If a hard cap is enforced on every method, authors may split branches into fragmented helpers, making individual method scores look cleaner while forcing maintainers to open many files to understand one rule.

**How to mitigate:** use the metric as a review signal; inspect responsibilities, cohesion, and navigation cost.

**Principle:** do not create incentives to hide problems just to make numbers look good. When a metric distorts team behavior, **re-evaluate the metric itself**.

## 14. Do Not Use Technical Metrics to Mechanically Rank Individuals

Measurements like commit count, lines added/deleted, defects found, review comments, or PR turnaround time are heavily influenced by:

- Task difficulty and risk.
- Assigned role: mentoring, reviewing, operations, design.
- System architecture and legacy age.
- External dependencies or waiting on external decisions.
- Logging practices and how work is sliced.

Therefore, they are **not direct objective measures** of an individual's skill or contribution. Misused, they encourage avoiding hard work, inflating unnecessary activity, or hiding incidents.

When aiming to raise code quality, prioritize analyzing **system and workflow conditions**: what blocks reviews, where tests are missing, which areas repeatedly cause regressions, and which docs are unclear. Interviews and conversations with the people doing the work are vital evidence alongside quantitative data.

## 15. Designing Dashboards and Quality Gates With the Right Role

A dashboard should help viewers **answer questions and decide actions**, not simply display lots of charts.

### 15.1. Start Each Chart Group With a Question

Example quality dashboard for a pricing module:

- Question: "Have recent changes increased pricing bugs reaching users?"
- Signals: related incidents by severity and release, noting denominator/load when relevant.
- Interpretation: compare trends only across periods with consistent recording practices.
- Action: investigate defect-prone change types, update tests/specs, or refine design boundaries.

A chart simply showing "quality score: 87" with no calculation method or actionable meaning is rarely useful.

### 15.2. What Should a Quality Gate Block?

A *quality gate* is a rule requiring checks or conditions to pass before advancing a step such as merging or deploying. Certain conditions can block directly when warranted: failed builds, failed required tests, or violations of confirmed critical security rules.

For coverage or complexity, weigh context:

- Is the untested branch part of high-risk behavior?
- Can tests trigger that scenario cleanly?
- Does generated code need exclusion under a transparent rule?
- Is there an exception mechanism that is reviewed and documented?
- Does the metric encourage meaningful tests, or just "turning lines green"?

A good quality gate surfaces risk and drives improvement. It should not become an excuse to **weaken tests or suppress warnings** just to pass a threshold.

### 15.3. A Short Measurement Log Can Beat a Large Dashboard

Early on, a team can use a small table:

| Question | Current evidence | Gap | Next action |
| --- | --- | --- | --- |
| Is shipping fee right at thresholds? | Tests for 400,000 and 600,000. | Missing exact threshold per tier. | Add tests for 300,000 and 500,000. |
| Were new branches executed? | PR branch coverage report. | One error path unexecuted. | Write appropriate error case. |
| Are policy edits scattered? | Diff review of last three PRs. | Tier condition duplicated in two places. | Review rule ownership. |

Only when questions and data are stable enough is there a solid basis for automation or dashboards.

## 16. A Seven-Step Process for Choosing Metrics at Work

**Step 1 — State the problem clearly.** Write one sentence on the risk, cost, or experience you want to improve. Avoid starting with a percentage threshold.

**Step 2 — Identify the decision.** Who will act, and what options do they have? For example: add tests, revise contracts, extract a component, or adjust the pipeline.

**Step 3 — Write an answerable question.** Specify subject, attribute, timeframe, context, and action. If the cause is unknown, allow the first question to be exploratory.

**Step 4 — Pick the smallest useful evidence.** Reviewing a few PRs and adding boundary tests may suffice without building a new dashboard. When repeated observation is needed, choose an appropriate quantitative metric.

**Step 5 — Define the measurement.** Specify numerator, denominator, unit, tool, scope, exclusions, and event classification rules.

**Step 6 — Check limitations and guardrails.** Is the data representative? Could it incentivize gaming? Which metrics will warn of unintended consequences?

**Step 7 — Use the results and revisit the question.** Record the action taken, verify its effect, and retire or replace the metric once it stops informing decisions.

### 16.1. Measurement Plan Template for a PR or Review Session

~~~text
GOAL
Reduce regression risk in fee-calculation rules when policies change.

QUESTION
Are new branches and critical business thresholds covered by tests?

SUBJECT / TIMEFRAME
Changes in the quotation module across PRs reviewed in the current cycle.

EVIDENCE
- Tests for exact thresholds, just below/above, and invalid inputs.
- Branch coverage of changed code if supported by the pipeline.
- Review of the test oracle against confirmed requirements.

LIMITATIONS
Coverage does not prove results are correct.
Unit tests do not verify transactions or production configuration.

ACTION
Add tests with assertions for missing important branches/scenarios;
investigate contract or integration gaps separately.

GUARDRAILS
Flaky tests, CI duration, post-deploy pricing bugs, cost of editing policy.

REVIEW CHECK
After one change cycle, check whether the new tests catch meaningful faults.
~~~

This is an **illustrative template**, not an executed measurement. Each team must substitute real data and suitable conditions.

## 17. Case Study: A Clean Dashboard While Production Bugs Rise

A Java team reports:

- Repository line coverage rose from 78% to 91%.
- Average lines per method decreased.
- Weekly merged PRs increased.

Yet during the same period, users still hit pricing bugs in new campaigns, and several incidents required rollbacks.

### 17.1. The Wrong Question May Have Led to the Wrong Work

If the original question was "how do we raise coverage and lower LOC?", the team may have optimized those exact numbers without touching the cause of pricing bugs.

Hypotheses worth checking:

- Tests executed the code, but assertions did not check the exact thresholds.
- Policy rules were duplicated across services and one place was missed during edits.
- Campaign configs were read differently across instances.
- Tests only used happy-path data, missing error conditions and interactions.
- The deployment pipeline lacked critical integration checks.

These are **possibilities to investigate**, not conclusions drawn solely from the first three metrics.

### 17.2. Rewrite the Question Set

1. Which pricing bugs actually reached users, and what was their impact by severity?
2. Did bugs come from wrong rules, misconfiguration, bad data, integration issues, or concurrency timing?
3. Which tests should have caught those bugs; why did they miss them?
4. To update a policy change, how many rule sources and contracts must be modified?
5. After process changes, do similar bugs recur?

These questions lead to **actionable evidence**: incident analysis, boundary tests, contract testing, ownership review, and change history. Coverage and complexity still have value, as **pieces of the puzzle**.

### 17.3. Better Improvement Criteria

Instead of promising "every metric goes up," the team can specify:

- Severe pricing bug classes are caught and blocked earlier.
- Critical rules have examples/tests clearly expressing the contract.
- Equivalent changes are easy to locate without syncing multiple copies.
- Delivery speed is not achieved by skipping essential verification.

Re-measure after change cycles and state the scope of conclusions clearly. That turns a dashboard from a scoreboard into a learning tool.

## 18. Self-Assessment Exercises

### Scenario A: A Coverage Threshold

A team wants a rule that "every Java class must have 95% line coverage" because the system recently had an authorization bug.

**Question:** What should you ask before accepting that rule?

**Hint:** At which boundary did the authorization bug occur, do tests verify roles/permissions and state, does line coverage detect missing logic, which security integration tests are needed, and how will the new threshold influence how tests are written?

### Scenario B: Faster Reviews

The dashboard shows median time from opening a PR to merging was cut in half.

**Question:** Can we conclude the code is easier to change?

**Hint:** Not yet. Look at PR types, size and risk, CI wait time, review quality, and post-merge incidents. Time may have dropped because the team splits PRs better, or because checks were skipped.

### Scenario C: Shorter Methods

A refactor turns a 100-line method into ten 10-line methods. The original method's complexity score drops.

**Question:** What is the real quality question, and what extra evidence is needed?

**Hint:** Do maintainers understand behavior more easily, is there less hidden state, and can they find edit points faster? Review the call graph, responsibilities, state, regression tests, and subsequent changes—not just per-method scores.

### Scenario D: Bug Count Rises

After a major marketing campaign, reported bugs rise from 10 to 25 per week.

**Question:** What information is missing before declaring quality has worsened?

**Hint:** User count, transaction volume, severity, bug types, recording practices, and like-for-like comparison. Absolute defects can rise alongside usage even while the defect rate falls.

### Scenario E: Choosing a Latency Metric

Users report the checkout page occasionally takes a very long time, yet average latency looks good.

**Question:** How should the question and measurement be reframed?

**Hint:** Focus on tail-distribution experience by checkout endpoint, load pattern, and specific timeframe; inspect p95/p99, traces, external dependencies, and error rates. Do not prioritize optimizing a Java helper's CPU if the bottleneck is in the database or network.

## 19. Checklist Before Adding a Metric to a Report or Quality Gate

- [ ] I have a **quality goal** tied to a real risk or need.
- [ ] I have a **specific question** to answer before choosing a measurement.
- [ ] I know **who will use the result and what decision it informs**.
- [ ] The chosen metric actually measures a relevant aspect of that question.
- [ ] Numerator, denominator, unit, scope, and timeframe are clearly defined.
- [ ] Data sources and measurement settings can be audited or reproduced.
- [ ] Compared groups or datasets share enough contextual similarity.
- [ ] I do not interpret coverage, LOC, or complexity as absolute proof of "correct" or "good" code.
- [ ] Qualitative evidence or extra tests accompany metrics where metrics miss semantics.
- [ ] I have checked sample size, variance, and changes in collection methods.
- [ ] I know what undesirable behaviors could be incentivized if the metric becomes a target.
- [ ] Guardrail metrics exist when optimizing speed, coverage, or code size.
- [ ] Quality gates are justified by risk, not just an arbitrary percentage.
- [ ] Measurements are not used mechanically to rank individuals or hide issues.
- [ ] Results lead to verifiable actions that are re-evaluated.
- [ ] When the question changes, I am ready to drop or replace metrics that are no longer useful.

## 20. Conclusion

**A quality metric only has value in relation to the question it is used to answer.** A number can be mathematically accurate yet unhelpful—or misleading—without clear scope, purpose, denominator, and interpretation limits.

In **CODE_QUALITY_FUNDAMENTALS**, start with goals like "reduce pricing regressions," "help others modify code safely," or "reduce latency in a specific user flow." From there, identify the **decision to support**, formulate a testable question, select suitable evidence, and build a clearly defined metric.

Coverage, complexity, production defects, change time, and latency are all **perspectives**, not the complete truth about quality. When used to **spot problems, test hypotheses, and learn from results** rather than merely maximizing a scoreboard, teams gain a much stronger foundation for building code that is **reliable, understandable, and easy to change**.
