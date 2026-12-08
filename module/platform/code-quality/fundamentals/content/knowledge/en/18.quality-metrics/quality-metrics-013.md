# Never Use a Single Metric to Rank Individuals or Claim Causation

> **Chapter:** Quality Metrics  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **quality attributes**, **measured metrics**, **observed signals**, and **management conclusions**.
2. Explain why LOC, commit counts, bug counts, coverage percentages, review times, or deployment counts **cannot rank individual skill or contribution**.
3. Identify common distortions: **varying task difficulty, mismatched denominators, small sample sizes, poor grouping, shifting logging habits, and metric gaming**.
4. Distinguish **correlation**, **temporal order**, **causal mechanisms**, and **causal proof**; know when an observation should only prompt new questions.
5. Read a Simpson's paradox example, verify ratio aggregation math, and explain why even accurate arithmetic can support false conclusions.
6. Design a complementary suite of metrics improving quality at the **system/team level** with explicit denominators, sources, limits, and action plans.
7. Communicate measurements responsibly, respecting privacy and avoiding turning dashboards into simplistic surveillance or HR grading tools.

## 1. An Accurate Number Can Still Support a Wrong Conclusion

Suppose a monthly dashboard shows:

- Team A has **86%** of changes accepted on the first review pass.
- Team B has **75%** accepted on the first review pass.

Someone concludes: "Team A writes better code; let's rank engineers by this rate."

That leap skips vital questions:

- Do both teams handle the same **kind of work**?
- Do minor edits and intricate changes carry equal odds of needing post-review revisions?
- Does "accepted" reflect code quality or **reviewer strictness**?
- Are post-release bugs, security, readability, and user value factored in?
- Are sample sizes, timeframes, missing records, and workflow shifts comparable?

A number can be **arithmetically exact from logged events** yet remain an **incomplete** proxy for what we want to know.

A **metric** is a defined measurement on one class of phenomena; **code quality** is a broader set of properties spanning correctness, reliability, readability, security, modifiability, performance, and resources. A metric carries no built-in root cause or verdict about the people behind it.

> **Metrics are signals for asking questions and testing hypotheses—not verdicts on individuals or causal proof from a single chart.**

### Separate Four Levels of Reasoning

| Level | Statement | What can be concluded? |
| --- | --- | --- |
| **Raw data** | 86 acceptances out of 100 changes | 86 recorded events per collection definition |
| **Metric** | First-pass acceptance rate is 86% | A ratio within the specified scope and period |
| **Interpretation** | This team appears to need fewer post-review edits | A hypothesis, subject to difficulty and review norms |
| **Causal / personal judgment** | Engineers here are stronger so the rate is higher | **Insufficient evidence** to claim |

Skipping the middle two steps is a major source of misuse in quality metrics.

## 2. Clarify What Matters Before Picking Tools and KPIs

Quality concerns take many observable forms. Before opening a dashboard, lock down:

1. **Goal:** cutting payment bugs, catching regressions earlier, improving recovery, or speeding up onboarding comprehension?
2. **Unit of analysis:** request, PR, deployment, incident, module, or team?
3. **Measurement definition:** numerator, denominator, window, exclusions, and missing-data rules.
4. **Data sources:** CI, issue trackers, production telemetry, review systems, or structured surveys?
5. **Confounders:** difficulty, change size, system scope, on-call shifts, customer traits, code age, logging habits.
6. **Intended action:** if the metric moves, what will the team inspect or adjust?
7. **Behavioral side effects:** if treated as a target, how might people optimize it unexpectedly?

Without an explicit goal or decision to inform, **do not add metrics simply because a tool draws nice charts**.

### Different Attributes Need Different Evidence

| Attribute | Potentially useful signals | Evidence that must accompany it |
| --- | --- | --- |
| **Correctness** | Regressions, failed tests, reconciliation gaps | Specs, boundary tests, business checks |
| **Reliability** | Error rates, outage duration, recovery time | Severity, incident type, architecture, traffic |
| **Readability** | Time to grasp a change, repeated review questions | Qualitative reviews, clarity of contracts and responsibilities |
| **Modifiability** | Lead time, edit dependencies, rework rate | Change complexity, design quality, regression testing |
| **Security** | Verified warnings, permission checks, fix times | Threat models, resource-level auth tests, blast radius |
| **Performance** | p95/p99 latency, throughput, CPU, memory, errors | Representative workloads, profiling, baselines, user criteria |
| **Test quality** | Coverage, mutation score, flaky rate | Meaningful assertions, integration boundaries, key regressions |

No single metric replaces the whole table. Even `lead time` is shaped more by approval schedules, release cadences, and project difficulty than by code structure alone.

## 3. Why Not Rank Individuals Using a Single Metric?

### 3.1. Tasks Differ Vastly in Risk and Difficulty

One engineer fixing UI typos ships many small PRs. Another untangling a rare transaction race spends days designing, testing, reconciling, and coordinating with partners.

Counting PRs or commits gives the first engineer higher numbers **without meaning greater contribution or more reliable code**.

Likewise, assigned bug counts reflect who owns messy legacy modules, who sits on-call, feature traffic, and logging norms. Never translate "many bugs assigned to X" into "X writes buggy code."

### 3.2. Crucial Engineering Work Never Shows Up in Code Counts

Reviews catching security flaws, mentoring teammates, simplifying specs, improving test infrastructure, clarifying API contracts, writing onboarding guides, and preventing pre-merge incidents generate very few added lines of code.

Counting easy-to-measure output **penalizes high-value, hard-to-count contributions**.

### 3.3. Workflow Structure Shapes Individual Metrics

PR size and review comments reflect PR slicing norms, reviewer pairings, response habits, and collaboration style. Deployment success reflects infra reliability, release gates, and rollback tooling—none attributable solely to one person.

**Organizational choices drive numbers too**, making personalized dashboards of team metrics deeply unfair.

### 3.4. Optimizing Numbers Degrades Real Quality

Rewarding commit counts encourages fragmented commits. Rewarding bug closures encourages premature closes or relabeling. Rewarding coverage breeds empty tests without assertions.

This illustrates **Goodhart's law**: turning a measure into a rigid target weakens its usefulness as a proxy. Goodhart does not mean "metrics are worthless"; it reminds teams to **watch behavioral reactions triggered by measurement policies**.

### Examples of Misaligned Optimization

| Standalone metric | Behavior it can incentivize | Follow-up questions needed |
| --- | --- | --- |
| Lines of code written | Writing verbose code, avoiding deleting dead code | Did it simplify features and cut bugs? |
| Commit/PR count | Arbitrary slicing, avoiding hard tasks | Were changes purposeful and safe? |
| Bugs closed | Closing tickets fast, under-reporting bugs | Were root causes fixed without recurrence? |
| Review comment count | Posting trivial nits to pad numbers | Did reviews catch real risks and help teammates? |
| Coverage % | Running code with empty assertions | Do tests catch critical wrong behaviors? |
| Task completion time | Dodging complex or cross-team tasks | Did workflow bottlenecks shrink? |
| Incidents linked to a person | Avoiding on-call or legacy ownership | What were exposure, assignment, and root causes? |

**Never use this table to grade people.** Use it to shape healthy incentives and spot process improvements.

## 4. Even Accurate Ratios Mislead: Simpson's Paradox

Suppose "first-pass review acceptance rate" is split into **simple changes** and **complex changes**. Two teams receive very different task mixes:

| Change type | Team A | Team A rate | Team B | Team B rate |
| --- | --- | ---: | --- | ---: |
| Simple | 81/90 | 90% | 19/20 | **95%** |
| Complex | 5/10 | 50% | 56/80 | **70%** |
| **Combined total** | **86/100** | **86%** | **75/100** | **75%** |

Overall, **A beats B**: 86% vs. 75%.

Yet within **both task categories**, B scores higher: 95% vs. 90% on simple edits, and 70% vs. 50% on complex edits.

Why did the ranking flip?

- Team A handled **90%** simple work; Team B handled **20%** simple work.
- Difficulty strongly drives first-pass acceptance.
- Pooled rates mash together **different task mixes**.

This is **Simpson's paradox**: comparisons within meaningful subgroups can reverse when aggregated. The takeaway is **not** "B is better than A," but that **you cannot rank teams from a pooled ratio**, even when the math is completely accurate.

Even after stratifying by difficulty, hidden variables remain: reviewer strictness, code areas, team size, pairing habits, and review standards. Stratifying once never turns data into a valid performance score.

### Error of Averaging Rates Without Sample Weights

Suppose a team has two weeks:

- Week 1: 1/1 change accepted — 100%.
- Week 2: 80/100 changes accepted — 80%.

The unweighted average is **90%**, whereas the rate across **all 101 changes** is:

\[
\frac{1+80}{1+100}=\frac{81}{101}\approx80.2\%.
\]

For the rate across all changes in the window, sum **numerators and denominators** first before dividing. Unweighted averages fit only when weeks themselves are the intended equal-weight unit.

**The right aggregation depends on the question.** Accurate arithmetic never guarantees valid conclusions about people.

## 5. Java/JUnit: Sound Metric Math Without Personal Ranking

This Java 17 snippet computes **summary statistics over event counts**, containing zero HR grading logic. `ReviewCount` preserves numerator and denominator explicitly and returns `OptionalDouble.empty()` when unmeasured instead of assuming 0%.

~~~java
import java.util.OptionalDouble;

record ReviewCount(long accepted, long total) {
    ReviewCount {
        if (accepted < 0 || total < 0 || accepted > total) {
            throw new IllegalArgumentException("Invalid review counts");
        }
    }

    OptionalDouble firstPassRate() {
        if (total == 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of((double) accepted / total);
    }

    ReviewCount combinedWith(ReviewCount other) {
        return new ReviewCount(
                Math.addExact(accepted, other.accepted()),
                Math.addExact(total, other.total()));
    }
}

final class ReviewMetrics {
    private ReviewMetrics() {}

    static ReviewCount combine(ReviewCount... groups) {
        ReviewCount result = new ReviewCount(0, 0);
        for (ReviewCount group : groups) {
            result = result.combinedWith(group);
        }
        return result;
    }
}
~~~

JUnit 5 tests verify Simpson's paradox directly:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ReviewMetricsTest {
    @Test
    void aggregateCanReverseEveryStratifiedComparison() {
        ReviewCount aEasy = new ReviewCount(81, 90);
        ReviewCount aHard = new ReviewCount(5, 10);
        ReviewCount bEasy = new ReviewCount(19, 20);
        ReviewCount bHard = new ReviewCount(56, 80);

        // Within each difficulty tier, B exceeds A.
        assertTrue(bEasy.firstPassRate().orElseThrow()
                > aEasy.firstPassRate().orElseThrow());
        assertTrue(bHard.firstPassRate().orElseThrow()
                > aHard.firstPassRate().orElseThrow());

        ReviewCount aAll = ReviewMetrics.combine(aEasy, aHard);
        ReviewCount bAll = ReviewMetrics.combine(bEasy, bHard);

        assertEquals(86L, aAll.accepted());
        assertEquals(100L, aAll.total());
        assertEquals(75L, bAll.accepted());
        assertEquals(100L, bAll.total());

        // Aggregated together, the order reverses.
        assertTrue(aAll.firstPassRate().orElseThrow()
                > bAll.firstPassRate().orElseThrow());
    }

    @Test
    void zeroObservationsAreMissingNotZeroPercent() {
        assertTrue(new ReviewCount(0, 0).firstPassRate().isEmpty());
    }

    @Test
    void invalidCountsAreRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> new ReviewCount(2, 1));
        assertThrows(IllegalArgumentException.class,
                () -> new ReviewCount(-1, 10));
    }

    @Test
    void aggregationUsesSumOfCountsRatherThanMeanOfRates() {
        ReviewCount all = ReviewMetrics.combine(
                new ReviewCount(1, 1),
                new ReviewCount(80, 100));

        assertEquals(81.0 / 101.0,
                all.firstPassRate().orElseThrow(), 1e-12);
    }
}
~~~

Here tests enforce the **measurement contract**:

- Zero observations differ from 0%.
- Numerator cannot exceed denominator.
- Large sums throw on overflow rather than wrapping silently.
- Aggregation pools counts rather than averaging unweighted percentages.
- Group mixing can flip comparison order.

**What the code must never conclude:** that one person or team is "better" from `firstPassRate`. Metric names and arithmetic only summarize workflow events; they reveal nothing about difficulty, exposure, mechanisms, or change value.

## 6. Correlation Does Not Prove Causation

Suppose a dashboard shows:

- Weeks with more deployments also show more incidents.
- Weeks with higher coverage show fewer reported bugs.

You observe a **statistical association**. From that alone, you cannot claim:

- "More deployments cause incidents."
- "Raising coverage reduced bugs."

Alternative explanations:

- Major campaign weeks drive **more deploys** AND **higher traffic**, causing more incidents.
- Complex modules have both **lower coverage** and **more bugs**, where complexity—not coverage alone—drives failures.
- Teams often **add tests after an incident**, flipping temporal order relative to the naive guess.
- Logging rules, scanners, or reporting habits changed even while underlying quality stayed flat.

### A Simple Causal Sketch

~~~mermaid
flowchart TD
    C["Change scale / complexity"] --> D["Deployment count"]
    C --> I["Incident risk"]
    T["Traffic and external dependencies"] --> I
    P["Testing process improvements"] --> Q["Release quality"]
    P --> V["Recorded coverage"]
    Q --> I
~~~

This diagram is a **hypothesis for discussion**, not proven truth about a live system. It reminds readers that links between deploys and incidents can share **confounding variables**.

### Four Causality Questions

1. **Temporal order:** did the suspected cause precede the effect?
2. **Mechanism:** how would it produce that outcome? Do tests, traces, logs, or architecture confirm the path?
3. **Competing explanations:** what else shifted simultaneously—seasonality, payloads, policies, or measurement tools?
4. **Counterfactual:** had the change not occurred, what would likely have happened?

Because we cannot observe parallel universes ("same system, same moment, with and without change"), design investigations carefully and draw modest conclusions.

## 7. Before-and-After Observations Alone Do Not Assign Credit

A team enables a new linter rule in June. Incidents drop from 10 to 6 in July. We **cannot immediately claim** "the linter cut incidents by 40%."

Perhaps:

- July had fewer deployments or lighter traffic.
- Major bugs had already been cleared the previous month.
- Incident classification or alert thresholds changed.
- Monthly incidents bounce naturally, and two data points are not a trend.
- Architectural fixes or integration tests landed alongside the linter.

To treat the drop as a working improvement hypothesis:

1. Record **when and where** the rule ran, and which bug classes it actually catches.
2. Check **multiple pre/post periods**, traffic, change counts, severities, and release schedules.
3. Log **concurrent changes** and incident classification shifts.
4. Track **bugs targeted by the specific rule**, not just total incidents of every kind.
5. Compare against similar teams or services where available, noting baseline differences.
6. Add qualitative proof, such as a specific bug caught pre-merge by that rule.
7. Report results as "co-occurring" or "consistent with the hypothesis" absent stronger causal design.

**Before/after differences start investigation; they do not prove causation.**

## 8. How to Strengthen Causal Evidence

Not every technical improvement needs a scientific trial. Yet when committing to costly policies or personal KPIs, evidence strength must match the stakes.

| Approach | What it helps answer | Limits to state explicitly |
| --- | --- | --- |
| **Code-level mechanism check** | Which exact failure path did the edit fix? | One fixed path does not cover all production impact |
| **Multi-period before/after** | Did trends shift around adoption time? | Still vulnerable to seasonality and concurrent edits |
| **Comparable peer comparison** | Did adopters change differently from non-adopters? | Groups may still differ in task mix and risk |
| **Randomized trials where safe/feasible** | Effect of an intervention on defined criteria | Never jeopardize users or strip safety controls arbitrarily |
| **Controlled tool/process A/B** | Which practice yields stronger signals? | Depends on subjects, timing, and randomization |
| **Interrupted time series** | Did slope or level shift post-intervention? | Needs enough periods, seasonality/autocorrelation checks |
| **Difference-in-differences** | Compares pre/post shifts across treated vs. control groups | Requires parallel-trends assumption and no asymmetric shocks |
| **Triangulation** | Do independent evidence sources support the same story? | Multiple metrics can share a broken upstream source |

In code quality work, pairing **regression tests reproducing a failure mode**, **before/after telemetry**, and **mechanism reviews** is usually far more actionable than chasing absolute causal percentages.

### Allowed Claims vs. Overreaching Claims

**Observed data:** after adding contract tests for `totalVnd`, three PRs altering the schema failed contract tests before merging, and zero matching production bugs occurred during the period.

- Safe to say: "Contract tests caught three contract-breaking schema changes pre-merge."
- Reasonable hypothesis: "These tests likely lower the risk of breaking older clients."
- Unsupported claim: "Contract tests cut total production bugs by X%," absent control comparisons and confounder checks.

**Direct mechanism evidence** usually suffices to sustain a safeguard without overstating causal impact.

## 9. Biases That Undermine Metric Comparisons

### 9.1. Mismatched Denominators and Definitions

"Bugs per 100 PRs" hinges on which PR gets blamed, when bugs surface, and how PRs are sliced. "Bugs per 1,000 LOC" assumes line count scales defect opportunity evenly across languages, generated code, and architectures.

Metrics are comparable only under **identical definitions, scopes, and collection**. Mark any counting changes on charts instead of pretending continuity.

### 9.2. Small Sample Sizes

A team shipping twice a week with one failure hits a "50% change failure rate." Another shipping 200 times with 10 failures hits "5%." Sample size, edit complexity, and variance differ dramatically.

Never rank individuals on tiny samples. For learning, display **numerators/denominators**, sample sizes, windows, and uncertainty ranges where possible.

### 9.3. Selection Bias

Analyzing only merged PRs ignores abandoned, reworked, or bypassed work. Counting only customer-reported bugs misses bugs caught by monitoring. Measuring closure time only on resolved incidents ignores lingering open ones.

**Logged data is not necessarily the whole picture.**

### 9.4. Shifting Recording Quality

Improving observability often causes **detected bug counts to climb** even while actual risk falls, because hidden issues finally become visible. Never punish teams for finding more bugs; doing so encourages hiding them.

### 9.5. Lag Effects

A bug shipped today may surface weeks later. Attributing all bugs discovered this month to commits made this month scrambles timelines.

Use **release-time cohorts**, adequate follow-up windows, and evidence-based defect attribution.

### 9.6. Correlated Observations

Hundreds of failed requests from one outage are not hundreds of independent bugs. Multiple PRs touching one shared library or authored collaboratively violate independence assumptions. Statistical intervals assuming independent samples break unless clustered by incident, project, or release.

## 10. Metrics Commonly Misused to Grade Individuals

### 10.1. Lines of Code, Commits, and Pull Requests

These count **logged activity**, ignoring difficulty, responsibility, the value of deleting dead code, and customer impact.

A PR **deleting 2,000 duplicated lines** simplifies the system cleanly, yet gets penalized under "lines added" quotas.

### 10.2. Bug Counts and "Who Caused the Bug"

Defects arise from chains of causes: unclear specs, reviews, tests, interfaces, data, configs, schedule pressure, and legacy design. Blaming "the author of the last line touched" often misattributes root causes and breeds blame avoidance.

Post-incident reviews should strengthen **system conditions and missing defenses**, not compile blame lists.

### 10.3. Test Coverage

High coverage shows executed lines, never proving **right assertions**, risk coverage, DB failure handling, or access controls.

Use coverage to spot untested regions and discuss risk—not to declare one engineer "more competent."

### 10.4. Review Duration / Lead Time

Review time reflects PR size, timezones, reviewer load, priorities, CI queues, and approval rules. Security-sensitive PRs legitimately take longer. Forcing identical lead times pressures teams to **rubber-stamp critical reviews**.

### 10.5. Deployment Success, Incidents, and Recovery Time

These operational metrics help teams spot bottlenecks and improve resilience, yet depend heavily on architecture, infra, change difficulty, traffic, and ops duties. They cannot translate directly into "developer performance scores."

Delivery flow metrics (deployment frequency, lead time for changes, change failure rate, recovery time) work best at the **value-stream or team/service level with context**. Never turn any axis into an individual leaderboard or assume reverse causation from raw shifts.

## 11. Replace Leaderboards With Learning Dashboards

A learning dashboard asks **which system issue needs attention**, not "who ranks first?". Group complementary team goals:

| Team goal | Metrics or evidence | Guardrails against distortion |
| --- | --- | --- |
| Ship faster safely | Lead time by change type, review/CI wait times | Change failures, rollbacks, customer bugs |
| Cut regressions | Critical escaped bugs, failure-mode tests | Do not suppress bug logging or hide incidents |
| Improve recovery | Detection/recovery times by incident class | Severity, exposure time, recurring incidents |
| Improve modifiability | Dependency bottlenecks, module onboarding time | Qualitative reviews, correctness, architecture |
| Protect users | Auth defects, corrupt data, contract breaks caught | Negative tests, real access checks, prod monitoring |
| Lower test overhead | CI feedback time, flakiness rate, diagnosis time | Never drop high-risk tests just to speed CI |

A **guardrail** marks what must stay healthy while optimizing another dimension. Cutting lead time by skipping security reviews is an unacceptable tradeoff.

### Reading Multiple Metrics Does Not Mean Summing Them Into One Score

Merging coverage, bugs, PRs, and deploys into an arbitrary weighted "quality score" hides value judgments and masks noise behind false objectivity.

Multi-dimensional dashboards work fine **without composite rankings**. Whenever threshold alerts are needed, publish weights, rationales, limits, challenge channels, and behavioral effects.

## 12. Communicating Numbers Responsibly

Strong reports separate **numbers**, **formulas**, **interpretations**, and **proposed actions**.

### Sample Metric Documentation Card

~~~text
Goal:
  Locate bottlenecks in team code review workflows.

Metric:
  Time from PR marked ready-for-review to first human response.

Unit / Dataset:
  PRs in target repo and period; segmented by change category.

Definition:
  Wait time only; specify handling of weekends, drafts, bots,
  closed PRs, and missing timestamps.

Output:
  Report p50/p95 distribution and PR count, never mean alone.

Limitations:
  PRs vary in complexity and priority; never use to rank reviewers.

Hypothesis:
  Certain periods bottleneck on scarce domain-qualified reviewers.

Next verification:
  Check on-call schedules, approval rules, and concrete PR examples.

Trial action:
  Improve reviewer routing, monitor across periods, and track
  review-escaped defects as a guardrail.
~~~

This is an **illustrative template**, not measurements from a live system.

### Separate Three Sentences in Reports

**Observation:** "p95 review response time rose from 12 hours to 20 hours over the last three periods."

**Hypothesis:** "Specialized reviewers may be handling a heavier wave of complex edits."

**Verification step:** "Segment PRs by complexity, scope, holidays, and queue load before changing process."

Avoid writing "reviewers got lazy and slowed productivity," which asserts unverified blame and mechanism.

## 13. Privacy, Fairness, and Psychological Safety in Measurement

Just because logs, commits, timestamps, and review histories exist per person **does not mean they belong in surveillance or HR scoring**. Engineering metadata can expose work hours, schedules, participation style, and factors unrelated to improvement goals.

Responsible measurement systems apply:

- **Transparent purpose:** everyone knows what is measured and why.
- **Data minimization:** collect no finer personal granularity than process improvement requires.
- **Aggregated reporting:** focus on teams/streams, enforcing minimum sample sizes to prevent re-identifying individuals.
- **Access controls:** clear rules on who sees what, why, and retention limits.
- **Anti-misinterpretation context:** display denominators, scopes, definition shifts, and statistical limits.
- **Feedback channels:** people affected can add context or flag bad data.
- **No punishment for honesty:** higher warning/bug counts from better instrumentation never punish reporters.
- **Audit KPI side effects:** if metrics push teams to dodge hard tasks, rubber-stamp reviews, or hide bugs, fix the metric.

When evaluating individuals for HR purposes, use **fair, contextual processes across multiple appropriate inputs**—never automated "top/bottom" rankings from technical metrics.

This chapter aims to **use metrics to learn and improve quality**, not build personal monitoring systems.

## 14. Case Study: Lead Time Drops, Yet What Happened to Real Quality?

Suppose a team adds auto-merge for PRs meeting certain rules. After a month, median lead time falls from 36 hours to 16 hours—a positive **workflow-latency** signal in the measured window. Before declaring total victory, check:

| Question | Evidence to inspect |
| --- | --- |
| Did the tool actually cause the drop? | Rollout date, PRs eligible for auto-merge, control groups if any |
| Did PR counts or difficulty shift? | Size distributions, change categories, dependencies, release phases |
| Were reviews bypassed? | Merge gates, required approvals, policy audit logs |
| Did production bugs climb? | Change failures, cohort regressions, severities |
| Did rollbacks or hotfixes climb? | Rollbacks, fix time, user impact |
| Do engineers trust and grasp the flow? | Qualitative feedback, edge-case surprises |
| Are measurements comparable? | Before/after start and end timestamp definitions |

A balanced conclusion:

> "During the observed period, median lead time dropped for PRs eligible for auto-merge. Evidence is insufficient to credit the tool solely or declare total quality higher; continue monitoring risk metrics and comparing task segments."

**Never say:** "Anyone with higher post-rollout lead time is underperforming," since tasks and risk profiles vary.

### Learning-Oriented Improvement Approach

1. Identify the bottleneck: review approval waits were observed.
2. Set criteria: lower p50/p95 review waits on comparable PRs.
3. Set guardrails: no rise in severe defects, no bypassed auth or contract checks.
4. Roll out safely in controlled scope.
5. Track across multiple pre/post periods, logging concurrent changes.
6. Investigate outlier PRs as process insights rather than "weak individuals."
7. Tune rules from data and feedback without forcing every PR to the same cadence.

## 15. Design Metrics Like Engineering Contracts

Trustworthy metrics need the rigor of API contracts: definitions, types, units, missing-data behavior, and versioning.

### Example Contract for Review Acceptance Rate

| Field | Illustrative specification |
| --- | --- |
| Name | `first_pass_acceptance_rate` |
| Numerator | Cohort PRs accepted on first review per documented rule |
| Denominator | Total PRs with valid reviews in the same cohort |
| Unit | Ratio 0 to 1, displayed as % |
| Window | PRs first reviewed during the selected week |
| Exclusions | Disclosed bot-generated PRs, PRs without reviewers |
| Missing data | Zero/insufficient samples show "no data," never 0% |
| Segmentation | Difficulty/change type/repository where sample reliability permits |
| Purpose | Spot review-workflow shifts, **never rank individuals** |
| Owner | Team maintaining review workflow and data definitions |

Switching the definition from "first human review" to "first CI pass"—even under a similar name—creates a **different metric**. Log the transition and never splice both onto one unbroken trend line.

### Acknowledge Uncertainty

Not every wiggle signals a real shift. When comparing ratios or percentiles, inspect:

- Observation counts and time span.
- Historical variance across prior periods.
- Confidence intervals or uncertainty methods matched to sampling.
- Bias from missing logs or tool changes.
- Practical significance: does a 1% move matter to users, or is it noise?

"Statistically significant" does not always mean product-meaningful; conversely, a rare high-impact security incident demands action even without large statistical samples.

## 16. A Step-by-Step Method for Reading Any Chart Before Acting

When a metric moves up or down, walk through these questions:

1. **What does it measure?** Numerator, denominator, unit, subject, time resolution.
2. **Is the data trustworthy?** Did pipelines, instrumentation, schemas, or exclusions shift?
3. **Are samples comparable?** Volume, difficulty, traffic, and exposure?
4. **What is the distribution?** Does a mean hide long tails, outliers, work mixes, or tiny periods?
5. **What else changed?** Staffing, processes, architecture, releases, holidays, SLAs?
6. **Is there a mechanism?** Do tests, traces, reviews, or field data back it up?
7. **What extra evidence is needed?** Stratification, cohorts, manual sampling, controlled checks, more periods?
8. **What is the lowest-risk action?** Trial a workflow improvement while watching guardrails before scaling.
9. **How does it affect people?** Could it incentivize dodging hard tasks or hiding incidents?

A chart that cannot answer these questions remains useful as a **signal to look**, never grounds for causal verdicts or grading people.

## 17. Checklist for Building a Quality Dashboard

### Defining Goals

- [ ] I know which quality or workflow problem each metric aims to improve.
- [ ] I have concrete behavioral criteria and scope, not just a "quality score."
- [ ] I never use commits, LOC, bugs, or coverage alone to rank individuals.
- [ ] I have at least one guardrail preventing metric gaming at the expense of real quality.

### Auditing Data and Math

- [ ] Every ratio specifies numerator, denominator, timeframe, and subject.
- [ ] Missing data is distinct from 0%.
- [ ] Pooled ratios weight by the question's unit; never averaged arbitrarily.
- [ ] Task types, difficulty, exposure, and small samples are accounted for.
- [ ] Changes in definitions, instrumentation, classification, and exclusions are logged.
- [ ] Multi-period views and distributions replace single points or raw means.

### Interpretation and Action

- [ ] Observations, hypotheses, and causal claims are kept distinct.
- [ ] Confounders and competing explanations are actively checked.
- [ ] Any causal claims rely on sound methods or experiments.
- [ ] Personal capability is never inferred from metrics shaped by task assignment and team workflow.
- [ ] Qualitative reviews, tests, and telemetry cover critical boundaries.
- [ ] Limits, residual risks, and next steps accompany every report.

### Responsibility and Privacy

- [ ] Collection purposes are communicated and strictly bounded.
- [ ] Aggregated data is preferred, avoiding unnecessary individual surveillance.
- [ ] Access permissions and data retention limits are enforced.
- [ ] Channels exist to flag data bugs, challenge interpretations, and retire stale metrics.

## 18. Common Misconceptions

**"Numbers are objective, so conclusions are objective."** Counting may be exact, yet choosing datasets, goals, denominators, and interpretations still introduces human bias and error.

**"Higher metric means stronger engineer."** Tasks differ in difficulty, duty, and exposure; vital contributions often never appear on metric charts.

**"More commits and lines mean higher productivity."** Deleting dead code, reviewing carefully, and solving hard bugs deliver massive value with very few lines.

**"More reported bugs prove worse code."** Better observability or rising usage also increases logged bugs.

**"Coverage rose and bugs fell, so coverage caused the drop."** Check temporal order, concurrent changes, risk mix, and concrete mechanisms.

**"Strong correlation proves causation."** Moving together can stem from a third variable, biased data, or reverse causality.

**"Controlling for one variable makes comparisons fair."** Unmeasured confounders and biases remain.

**"100% is always better than 95%."** 1/1 and 950/1,000 differ sharply in confidence and exposure.

**"If every metric hits target, the process is healthy."** Making a measure the sole target can push numbers green without improving real quality.

**"Fairness requires tracking every individual tightly."** Heavy personal telemetry does not erase bias; it breeds harm and destroys trust.

**"Without ironclad causal proof, never improve anything."** Low-risk trials guided by sound hypotheses are fine—just state uncertainty and track outcomes honestly instead of overclaiming certainty.

## 19. Practice Exercises

### Exercise A — Analyzing a Leaderboard

A dashboard shows:

~~~text
Engineer X: 25 PRs/month, 0 bugs linked to PRs.
Engineer Y:  5 PRs/month, 3 bugs linked to PRs.
~~~

Write at least **six questions** needed before evaluating X and Y's contributions. Hints: task types, difficulty, collaboration, observation lag, attribution rules, invisible work, and logging reliability.

Then write one statement **you must not conclude** and one **better team-level use** for the dashboard.

### Exercise B — Simpson's Paradox

Using Section 4's table:

1. Recompute pooled rates for A and B.
2. Identify which team scored higher within **each difficulty tier**.
3. Explain why pooling inverted the ranking.
4. Name at least three other variables that could still keep the comparison unfair.
5. Write an accurate conclusion separating **what was observed** from **what cannot be inferred**.

### Exercise C — Testing a Causal Hypothesis

After enabling new static analysis rules, severe incidents dropped 30% over two months.

Build an investigation plan covering:

- Hypotheses on which bug classes those rules can directly block.
- Confounders: load, product changes, seasonality, workflows, reporting habits.
- Pre/post data needed and possible comparable peer groups.
- One concrete example of direct mechanism evidence blocking a bug pre-release.
- How to phrase conclusions if causal proof remains incomplete.

### Exercise D — Replacing a Harmful KPI With Balanced Signals

A team graded solely on `lead time` splits PRs too small, skips integration tests, and avoids hard tasks. Design a team dashboard combining **lead time by change type**, **regressions**, **flaky rate**, **CI duration**, **qualitative feedback**, and **security/reliability guardrails**.

Explain how to keep this new dashboard from becoming a composite individual ranking score.

### Exercise E — Spotting Measurement Changes

One day, security warnings double right after updating a ruleset and adding modules to scan scope. Identify which conclusions are valid vs. invalid from the chart; propose how to annotate the definition shift, triage new warnings, and track real risk.

## 20. Self-Check Questions

1. How do metrics and quality attributes differ? Give a Java correctness example.
2. Why are PR, commit, or line counts insufficient to evaluate personal skill?
3. What causes coverage to rise without corresponding gains in test value?
4. What does Goodhart's law warn about when a metric becomes a target?
5. In the Simpson example, why does B beat A in both difficulty tiers yet trail when pooled?
6. When should you pool numerators/denominators instead of averaging percentages?
7. Why should 0/0 display "no data" instead of 0%?
8. Distinguish observation, hypothesis, and causal claim using deployments and incidents.
9. "After adopting the tool, bugs fell"—what else must be checked before crediting the tool?
10. Which shared factors can influence both deployment count and incident count?
11. What conclusions does a test blocking an API contract break support? What does it not support?
12. Which assumptions does difference-in-differences require for valid conclusions?
13. Why can reporting only a mean hide different distributions or task mixes?
14. Why can rising logged bugs sometimes signal better observability?
15. Which guardrails should a software engineering dashboard include to prevent metric gaming?
16. What belongs in a metric contract for meaningful multi-period comparisons?
17. Why should operational metrics be interpreted at the workflow/team level with context instead of ranking individuals?
18. When evaluating a new workflow, what qualitative and mechanism evidence would you add?
19. How can teams protect privacy when collecting engineering data?
20. Write three sentences describing a metric shift: **observation**, **hypothesis**, and **next verification step**.

## Key Takeaways

**Quality metrics help observe systems—not grade people automatically or prove causation alone.** Arithmetically sound measurements still mislead when denominators, difficulty, logging habits, or task mixes differ. Use metrics to locate risks, spot trends, and test hypotheses at the system level alongside multiple evidence sources, guardrails, context, and qualitative reviews. When presenting results, always separate **what was measured**, **what is assumed**, and **what remains to be checked**. That is how metrics truly serve `CODE_QUALITY_FUNDAMENTALS`: code that is reliable, understandable, and easy to change.
