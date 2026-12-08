# Prioritizing Changes by Impact, Risk, and Effort

A maintenance team has 30 improvement proposals: cut build time, add tests for the checkout flow, update a dependency with a security alert, split an unreadable service, fix a dashboard, reduce slow queries, and standardize logging. Every proposal has a reasonable rationale. Yet the team only has capacity to execute a few items in the current cycle.

If work is chosen by whoever asks loudest, priorities get driven by perceived urgency. If only the lowest-effort items are picked, the team keeps fixing small things while major risks remain. If everything is collapsed into a single score, an objective-looking number can hide assumptions and differences across impact types.

**Prioritizing changes by impact, risk, and effort** is how teams compare improvement opportunities using evidence, context, and realistic capacity. The team needs to understand what value a change can create, what happens if delayed, how much effort is required, and what uncertainties must be clarified before deciding.

This lesson belongs to the **Continuous Improvement** chapter of the `CODE_QUALITY_FUNDAMENTALS` module. The module's goal is understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. Good prioritization ensures teams spend effort on changes that observably improve product quality instead of chasing closed-task counts.

After this lesson, you can:

- Distinguish impact, risk, effort, urgency, and uncertainty.
- Identify who is affected, which execution paths are touched, and consequences of inaction.
- Compare improvement benefits against implementation, operational, and opportunity costs.
- Use impact–effort matrices or simple rankings without creating false precision.
- Understand how to apply cost of delay and WSJF along with their limitations.
- Prioritize severe risks even when frequency is low or benefits resist monetization.
- Separate investigation work to reduce uncertainty from solution delivery.
- Balance short-term improvements, technical debt, reliability, and long-term capability.
- Document selection rationale, review triggers, and evidence to refresh priority order.

## 1. Prioritization Is Allocating Finite Capacity

A backlog may hold many valid tasks, yet not all can be done immediately. Teams face constraints on:

- Developer, reviewer, QA, and operations time.
- Domain knowledge and people familiar with legacy components.
- Deployment windows, test environments, and coordination bandwidth.
- Budget, product commitments, and regulatory deadlines.
- Capacity of the system and users to absorb change.

Choosing one task means deferring others. That is **opportunity cost**: the value of the best alternative delayed or forgone.

For example, spending two weeks speeding up builds may save the team many hours over coming months. Yet if a dependency has an actively exploited severe vulnerability, delaying the patch may create far greater risk. Both are technical tasks, yet their impact and timing differ.

Prioritization is not a contest to find the "best" task on one axis. It is deciding **what should go first in the current context, why, and what would cause the decision to change**.

## 2. Separate Evaluation Dimensions

Four concepts are frequently conflated:

| Dimension | Question | Example |
| --- | --- | --- |
| **Impact** | If the change succeeds, what is improved or protected? | Fewer payment errors, faster build times |
| **Risk** | What bad outcome could occur if undone or done wrong? | Data exposure, lost transactions, downtime |
| **Effort** | What resources are needed to build and ship the change? | 3 person-days, two-team coordination, migration |
| **Uncertainty** | What unknowns could change estimates or decisions? | Unclear which consumers use old API |

You can also factor in:

- **Urgency:** deadline before consequences hit or an opportunity closes.
- **Evidence confidence:** is data strong enough to back estimates?
- **Dependencies:** must prerequisite work finish first?
- **Reversibility:** if wrong, can we roll back or pivot easily?

A high-impact task is not necessarily urgent. A low-effort task is not necessarily worth doing. A low-probability risk can still demand high priority if its consequences are severe.

## 3. Define Impact by Outcomes, Not Task Names

Task names like "refactor checkout," "clean up service," or "improve logging" describe activities without stating value.

Translate activities into outcomes:

| Activity | Outcome to clarify |
| --- | --- |
| Refactor checkout | Fewer errors when changing pricing policies; fewer places edited per rule |
| Add tests | Catch calculation threshold bugs before deployment |
| Reduce build time | Shorten CI feedback loop for every PR |
| Update dependency | Remove vulnerable versions from deployed artifacts |
| Split module | Reduce cross-coupling so changing one rule avoids rebuilding the system |
| Add dashboard | Spot stuck transactions early and cut investigation time |

A well-stated impact specifies:

1. **Who or what benefits?** Users, developers, operations, integrated systems.
2. **Which path or capability changes?** Payments, build, deploy, incident diagnosis.
3. **What improves?** Error frequency, latency, recovery time, change cost.
4. **What evidence confirms it?** Incidents, metrics, tests, tickets, PR history, or user feedback.
5. **When does benefit appear?** Immediately after deploy, on every PR, next quarter, or only when building future features.

Avoid listing "cleaner code" as the sole outcome. Explain which changes become easier or which risks shrink because the code is cleaner.

## 4. Distinguish Risk from Positive Impact

Impact usually describes gains when an improvement succeeds. Risk describes adverse consequences and their likelihood.

For example, adding permission checks on an admin endpoint does not make the product faster, yet reduces the risk of unauthorized data access. That is protective value.

Risk assessment examines:

- **Consequence:** what happens if the bug or flaw triggers?
- **Likelihood:** how easily can triggering conditions arise?
- **Exposure:** who can reach the path or data?
- **Blast radius:** one user, one tenant, multiple services, or the entire system?
- **Detectability:** would the team know an incident is occurring?
- **Recoverability:** do rollbacks, backups, idempotency, or recovery procedures exist?

Do not invent exact probabilities without data. Use qualitative descriptions like "unknown likelihood, severe consequence" and decide whether to investigate or mitigate first.

### Low-Probability, High-Consequence Risks

A rare concurrency bug in billing could affect thousands of transactions if triggered. An authorization flaw might rarely be exploited yet cause massive data exposure. Low frequency does not automatically make risk low.

For such cases, average scores can obscure extreme consequences. Set mandatory thresholds or priority rules for risk categories like security, data safety, compliance, and transactional integrity.

## 5. Effort Is More Than Coding Days

Effort estimates must include everything needed to reach usable production state:

- Discovery and assumption verification.
- Design, implementation, and review.
- Unit, integration, contract, or performance tests.
- Migrations, backfills, and data verification.
- Updating docs, configuration, and dashboards.
- Coordinating consumers or dependency owners.
- Deployment, monitoring, rollout support, and rollback readiness.
- Fixing issues uncovered during unknowns.

A change estimated at "two coding days" can require much more calendar time waiting on reviews, environments, or migration windows. Separate **person-days of effort** from **calendar time**.

### Estimate in Ranges Under Uncertainty

Example:

| Item | Illustrative effort |
| --- | ---: |
| Survey consumers and contracts | 1–2 person-days |
| Add tests and compatibility adapters | 2–4 person-days |
| Execute migration/rollout | 2–5 person-days |
| Preliminary total range | 5–11 person-days |

Numbers are illustrative only. A wide range signals the team lacks clarity on consumers and migration. Do not take the midpoint of 8 days and present it as an exact commitment.

Nor should you convert person-days to calendar days simply by dividing by headcount. Dependencies, reviews, and sequential steps often lengthen the schedule.

## 6. Use Evidence to Ground Impact

Improvement proposals can rely on several evidence types:

- **Incidents and defects:** count, severity, recovery time.
- **Operational metrics:** latency, error rate, queue lag, retry rate, resource usage.
- **Delivery data:** build duration, review wait, lead time, deploy frequency.
- **Change history:** PRs touching the same rule, churn, impacted file count.
- **Tests:** untested branches, flaky tests, runtime.
- **User feedback:** friction points, repeated manual steps, display bugs.
- **External requirements:** deadlines, audits, security policies, or compatibility rules.

Note source, timeframe, and data limits. Saying "CI is slow" should include p50/p90 durations, job counts, measurement window, and recent changes. One 20-minute build does not prove builds average 20 minutes.

### Past Data Does Not Automatically Predict the Future

If a module rarely changed over six months, refactoring may not pay off immediately. Yet an upcoming roadmap expanding that module can raise the cost of keeping the old structure. Read historical data alongside upcoming plans.

Conversely, roadmaps are not guaranteed. Separate committed work from speculative forecasts.

## 7. Impact–Effort Matrix: An Initial Screening Tool

A simple approach places proposals on a matrix:

```text
High impact
     |
     |  Prioritize early      Plan carefully
     |  if effort is low      if effort is high
     |
     |  Useful small tasks    Consider deferring,
     |  or quick wins         splitting/investigating
     |
     +------------------------------------> Effort
          Low                        High
Low impact
```

The matrix starts discussion rather than dictating final order. It does not clearly show urgency, risk, dependencies, or uncertainty.

Example:

| Proposal | Impact | Effort | Initial assessment |
| --- | --- | --- | --- |
| Fix critical access-control alert | Very high | Low–medium | Handle early via security workflow |
| Automate build artifact caching | Medium–high | Medium | Measure benefit and pilot |
| Rename a rarely used helper | Low | Low | Wait for related work |
| Split large payments module | High | High | Investigate, phase execution |
| Add threshold fee tests | High | Low | Candidate for early priority |

Levels are qualitative examples. Do not turn the matrix into "high impact, low effort always wins": a severe risk or hard deadline can outrank quick wins.

## 8. Avoid Creating Falsely Precise Scores

Teams may use a 1–5 scale to support comparison, keeping in mind:

- A score of 4 is not necessarily twice a score of 2.
- Raters may interpret "high impact" differently.
- Security severity cannot be arbitrarily added to UX convenience.
- Inputs may be pure guesses.
- A total score hides which factors drove the ranking.

Example scoring table:

| Proposal | Impact (1–5) | Risk reduction (1–5) | Effort (1–5) | Evidence |
| --- | ---: | ---: | ---: | --- |
| Add payment retry tests | 4 | 5 | 2 | Duplicate-retry incidents |
| Shorten build | 4 | 2 | 3 | CI p90 rising |
| Rename helper | 1 | 1 | 1 | No clear pain point yet |

These scores only summarize team judgment. Do not compute `4 + 5 - 2 = 7` and treat 7 as an objective value measurement. Before using scoring, align on scale definitions and note evidence confidence.

### When Is Scoring Useful?

- Many similar proposals need initial triage.
- The team shares definitions and rating criteria.
- Underlying data is reasonably consistent.
- Output opens discussion rather than replacing engineering judgment.
- You can explain why one proposal ranks above another.

When two proposals involve fundamentally different risk classes, comparing them with a single number may be inappropriate. Apply mandatory thresholds or separate buckets before ranking the rest.

## 9. Value Versus Effort

Another ranking lens compares expected value against effort.

Value can include:

- Direct user benefit.
- Fewer incidents and losses.
- Faster future development.
- Lower operational cost.
- Unlocking a product capability.
- Reducing uncertainty or improving subsequent decisions.

Effort should include total effort to complete the change, not just lines of code.

A value–effort view typically flags:

- High value, low effort: early candidates.
- High value, high effort: phase or plan carefully.
- Low value, low effort: do opportunistically or bundle with related tasks.
- Low value, high effort: require strong justification or drop.

Yet "value" may resist monetization. Security, compliance, or recoverability improvements are sometimes mandatory prerequisites rather than discretionary investments.

## 10. Cost of Delay: The Price of Waiting

**Cost of delay** is the value lost or extra cost/risk accrued by postponing a change.

Examples:

- A dependency with an actively exploited vulnerability: each delayed day extends exposure.
- A CI optimization saving time on every PR: savings accumulate per run.
- A contract change required before a partner sunsets an old API: delay hits a hard deadline.
- A refactor unrelated to the roadmap: short-term delay cost may be low.

Cost of delay asks: **if we do not do this in the current cycle, what is lost or becomes costlier?**

### Not All Benefits Accrue Linearly Over Time

Some opportunities have hard deadlines; some risks scale with exposure; some benefits accrue per usage. Do not multiply a weekly savings estimate without understanding how value behaves over time.

Document:

- Critical milestones.
- The mechanism creating cost while waiting.
- Evidence of frequency or growth rate.
- What changes if postponed one more cycle.

For example, if CI runs 300 times weekly and an optimization saves an average of 2 minutes per run, the team can estimate roughly 600 CI minutes saved per week. Yet you cannot claim the team saved exactly 10 labor hours: builds may run off-machine or during wait periods that do not directly consume developer focus.

## 11. WSJF: A Conditional Comparison Tool

**Weighted Shortest Job First (WSJF)** prioritizes work by comparing cost of delay to job size. A common expression is:

\[
WSJF = \frac{Cost\ of\ Delay}{Job\ Size}
\]

In some implementations, cost of delay breaks down into business value, time criticality, and risk reduction/opportunity enablement. Job size represents relative effort.

Illustrative example:

| Task | Business value | Time criticality | Risk reduction | Job size |
| --- | ---: | ---: | ---: | ---: |
| Patch high-risk dependency | 3 | 5 | 5 | 2 |
| Cut CI time | 4 | 2 | 2 | 3 |
| Refactor rarely used helper | 1 | 1 | 1 | 1 |

If scores are ordinal ratings assigned by the team, WSJF yields only a **relative ranking signal**. Division does not turn ordinal ratings into objective measurement ratios.

WSJF helps when the team understands each component, applies consistent scales, and compares many items. It should not override mandatory decisions on security, compliance, or active incidents.

### Limitations of WSJF

- Outcomes depend on how cost of delay and job size are scored.
- Scores vary by evaluator.
- Tasks with dependencies or mandatory ordering cannot be ranked independently.
- High-consequence risks can be diluted by averaged scores.
- Data quality and assumptions drive the result.
- Optimizing the formula can encourage artificial task splitting.

Use WSJF as a conversation aid and sensitivity check: if changing one small assumption flips the ranking, investigate further.

## 12. Put Severe Risks Behind Separate Priority Thresholds

Certain tasks should not compete with quick wins on the same point scale:

- Exploited or high-exposure security vulnerabilities.
- Risk of losing or corrupting financial data.
- Imminent regulatory or contractual violations.
- Risk of data loss or inability to recover.
- Ongoing production incidents.
- Single points of failure that could take down an entire service.

Teams can define **mandatory thresholds**: if a finding meets specific conditions, trigger immediate remediation or a formal risk-owner decision. Once thresholds are satisfied, remaining tasks can be compared via matrices or scoring.

Thresholds must reflect organizational policy, not be invented from a single lesson. For example, a Critical CVE does not automatically mean every environment halts all work; it must be triaged under security procedures based on reachability, exposure, and SLA timelines.

## 13. Account for Dependencies and Execution Order

A high-impact proposal may be blocked if prerequisites are incomplete.

Example:

```text
A. Add metrics tracking payment retries
          |
          v
B. Implement idempotency mechanism
          |
          v
C. Enable automatic retries for production traffic
```

Enabling retries before idempotency is in place can increase duplicate transactions. Task ordering is part of risk management.

When reviewing the backlog, ask:

- Are there technical or business prerequisites?
- Can tasks run in parallel or must they be sequential?
- Does another team own a dependency?
- Does one change unlock several downstream tasks?
- Can we deploy incrementally while staying in a safe state?
- Do deadlines or release trains constrain ordering?

A low-effort task can be an **enabler** for larger changes. Its value lies not only in direct output but in the work it unlocks.

## 14. The Value of Reducing Uncertainty

When effort or impact is unclear, do not force a single point estimate. Prioritize a small discovery step:

- Prototype to verify compatibility.
- Benchmark to locate bottlenecks.
- Spike to find consumers of a legacy API.
- Characterization tests to confirm existing behavior.
- Threat modeling for sensitive data paths.
- Inspect dependency trees and actual deployed artifacts.

A spike is valuable when its findings could change the decision. If the answer will not alter ordering or scope, investigating may not be worthwhile yet.

Example:

```text
Before discovery:
  Refactor payment module: 10–30 person-days.
  Consumers and transaction boundaries unknown.

Spike:
  1–2 person-days to list consumers, check transactions,
  and prototype with one adapter.

After discovery:
  Can split into a 4–6 person-day policy extraction
  and a separate 5–9 person-day migration.
```

Numbers are illustrative only. A spike is not a commitment to finish the refactor; it buys information for better decisions.

## 15. Balancing Quick Wins and Foundational Improvements

If the backlog contains only quick wins, the team keeps fixing symptoms without reducing root causes. If it contains only foundational refactors, users go long periods without visible value and large-change risk accumulates.

Balance the portfolio across categories:

| Category | Goal |
| --- | --- |
| **Reliability/security** | Reduce defects, exposure, and data-loss risks |
| **Delivery flow** | Cut feedback, build, and review times |
| **Maintainability** | Reduce coupling, complexity, and cost of change |
| **Product enablement** | Unlock roadmap capabilities or user needs |
| **Operational excellence** | Improve observability, recovery, and incident handling |
| **Learning/uncertainty reduction** | Verify assumptions and reduce decision risk |

Rigidly splitting budgets across categories is unnecessary without data support. Yet reviewing the portfolio reveals when a quality dimension is being neglected.

### Do Not Let "Technical Debt" Become a Catch-All Label

Each debt item should describe:

- Observed technical condition.
- Cost or risk it currently creates.
- Affected components and execution paths.
- Proposed change and scope.
- Effort range with assumptions.
- Conditions making remediation urgent.

An item saying "clean up code" cannot compete fairly against other priorities. State clearly which changes the current structure slows down or which risks it increases.

## 16. Breaking Large Changes into Value-Delivering Steps

A high-effort improvement can be split into smaller steps, provided each step yields meaningful value and avoids leaving the system in an unsafe state.

Example for cutting build time:

1. Measure baseline and find slowest jobs.
2. Cache reusable dependencies/artifacts.
3. Run independent jobs in parallel.
4. Separate slow tests from fast feedback loops while keeping pre-merge gates.
5. Re-measure p50/p90 and flake rates.
6. Remove old steps only when evidence confirms the replacement is safe.

Splitting does not mean turning one project into many tickets merely to look busy. Each step needs completion criteria, risk checks, and measurement.

### Avoid Local Optimization

Dropping integration tests from PR pipelines to speed up builds while bugs only surface post-deploy may lower CI time yet raise incident cost. Optimize the whole feedback loop, not one isolated metric.

## 17. Java Example: Storing Improvement Candidate Data

A team can represent proposals with explicit data structures to support discussion. Java 17 example:

```java
enum ImprovementArea {
    RELIABILITY,
    SECURITY,
    DELIVERY,
    MAINTAINABILITY,
    PRODUCT
}

record ImprovementCandidate(
        String id,
        String outcome,
        ImprovementArea area,
        int impactScore,
        int riskReductionScore,
        int effortScore,
        String evidence
) {
    ImprovementCandidate {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        if (outcome == null || outcome.isBlank()) {
            throw new IllegalArgumentException("outcome is required");
        }
        if (area == null) {
            throw new IllegalArgumentException("area is required");
        }
        if (impactScore < 1 || impactScore > 5
                || riskReductionScore < 1 || riskReductionScore > 5
                || effortScore < 1 || effortScore > 5) {
            throw new IllegalArgumentException("scores must be 1..5");
        }
        if (evidence == null || evidence.isBlank()) {
            throw new IllegalArgumentException("evidence is required");
        }
    }
}
```

This record only captures data for team discussion. It does not implement a true prioritization algorithm. The 1–5 scores remain ordinal judgments, and the string `evidence` field is just a reference placeholder; real systems can link issues, metrics, or documents.

A simple helper function:

```java
int discussionScore(ImprovementCandidate candidate) {
    return candidate.impactScore()
            + candidate.riskReductionScore()
            - candidate.effortScore();
}
```

The name `discussionScore` intentionally emphasizes this is a **discussion aid**, not economic value or probability. Never use it to auto-rank all work without checking security thresholds, deadlines, and dependencies.

### Testing Candidate Data Validation

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ImprovementCandidateTest {
    @Test
    void acceptsValidCandidate() {
        ImprovementCandidate candidate = new ImprovementCandidate(
                "IMP-42",
                "Reduce duplicate payment processing",
                ImprovementArea.RELIABILITY,
                5, 5, 3,
                "Linked incident and retry metrics"
        );

        assertEquals("IMP-42", candidate.id());
        assertEquals(ImprovementArea.RELIABILITY, candidate.area());
    }

    @Test
    void rejectsScoreOutsideRange() {
        assertThrows(IllegalArgumentException.class,
                () -> new ImprovementCandidate(
                        "IMP-43",
                        "Improve build time",
                        ImprovementArea.DELIVERY,
                        6, 2, 2,
                        "CI timing report"
                ));
    }

    @Test
    void requiresEvidence() {
        assertThrows(IllegalArgumentException.class,
                () -> new ImprovementCandidate(
                        "IMP-44",
                        "Refactor legacy helper",
                        ImprovementArea.MAINTAINABILITY,
                        2, 1, 2,
                        " "
                ));
    }
}
```

These tests only verify record validation, not whether scores reflect true value. Decision quality still rests on evidence, scale definitions, and accountable owners.

## 18. Making Decisions via Transparent Comparison Tables

Suppose a team must choose among four proposals:

| Proposal | Impact | Risk if delayed | Effort | Uncertainty | Next step |
| --- | --- | --- | --- | --- | --- |
| Patch high-exposure dependency | Protects data and service | High, time-bound | 2–4 person-days | Low–medium | Security triage and tested update |
| Add payment retry tests | Reduces duplicate charges | High if retries enabled | 2–3 person-days | Medium | Confirm current behavior and idempotency |
| Reduce build duration | Speeds up team feedback | Medium, cumulative | 3–6 person-days | Medium | Measure baseline and test caching |
| Refactor stable helper | Improves local readability | Low currently | 1–2 person-days | Low | Bundle with related changes later |

A plausible decision:

1. Handle the dependency under the security workflow given high exposure and urgency.
2. Investigate payment retries in parallel if resources allow; prioritize fixing if duplicates are confirmed possible.
3. Measure and pilot build improvements once capacity opens.
4. Defer the rarely changed helper until an actual need arises.

This is not a universal ordering. If the dependency is unreachable in deployed artifacts or already mitigated, order may shift. If retries are actively creating duplicates in production, it becomes the top-priority incident.

**Tables surface reasoning; evidence decides conclusions.**

## 19. Recording Decisions and Review Triggers

A solid prioritization decision should record:

- Selected work and expected outcome.
- Alternatives considered.
- Key evidence and assumptions.
- Why this ranks ahead of others.
- Prerequisite dependencies or conditions.
- Owner and expected capacity.
- Metrics or signals verifying benefit.
- Date or event triggering reprioritization.

Example:

```text
Decision:
  Prioritize payment retry handling ahead of build optimization.

Rationale:
  Recent incidents show retried requests can trigger two captures;
  direct impact on customer transactions.

Evidence:
  Incident INC-214, sample traces, retry configuration.

Assumption:
  Provider supports idempotency keys under the current contract.

First step:
  Verify contract and write tests for timeout/duplicate scenarios.

Review trigger:
  If the provider does not support idempotency as assumed,
  design an alternative mitigation before enabling retries.
```

Record wrong assumptions and reasons for reprioritization as well. Do not rewrite history to make past decisions look omniscient.

## 20. Tracking Results After Deployment

Prioritization does not end when a task merges. Verify the change delivered expected impact.

Examples:

| Goal | Pre-change indicator | Post-change indicator |
| --- | --- | --- |
| Cut duplicate retry bugs | Duplicate count, incidents | Duplicate rate and reconciliation results |
| Speed up CI | Pipeline p50/p90 | Post-change p50/p90, flake rate |
| Lower change cost | Files/consumers edited | Scope of comparable PRs post-refactor |
| Improve recoverability | Detection/recovery times | MTTD/MTTR or appropriate monitoring times |
| Reduce dependency risk | Artifacts holding vulnerable versions | New artifact scans and advisory status |

Never track a single metric alone. Lowering build time while raising flaky tests or escaped defects is a poor trade. Lowering findings by disabling rules is not a security improvement.

### Choose Sensible Baselines and Timeframes

Before/after comparisons require consistent metric definitions and comparable workloads. If traffic, configuration, or scanner versions changed, log them to avoid misattribution.

A maintainability improvement may not appear immediately in incident rates. Track closer indicators such as time to modify a rule, impacted consumer count, or regressions in subsequent changes.

## 21. Periodically Refining Priorities

A backlog should not be sorted once and frozen. Context shifts:

- New incidents raise risk.
- Updated roadmaps bring heavy changes to a module.
- Dependencies release patches.
- Another project completes a prerequisite.
- Metrics show impact assumptions were wrong.
- Capacity or key personnel change.
- Regulatory or contractual deadlines approach.

Teams can review periodically or upon major triggers. You do not need to re-rank the entire backlog daily; focus on items with new evidence or near the top.

### An Improvement Loop

```text
Observe problems and opportunities
          |
          v
Collect evidence
          |
          v
Assess impact, risk, effort, uncertainty
          |
          v
Select work and document rationale
          |
          v
Execute in verifiable steps
          |
          v
Measure results and residual risk
          |
          v
Update backlog and assumptions
          |
          +----------> Repeat
```

This loop keeps prioritization anchored to real outcomes. If a change fails to yield expected value, the team learns and adjusts instead of continuing purely due to prior investment.

## 22. Common Mistakes

**Picking the easiest tasks first.** Quick wins help, yet should not crowd out severe risks or high cost-of-delay opportunities.

**Picking whoever asks loudest.** Decisions belong to impact, evidence, and accountability, not volume of noise.

**Collapsing everything into one score.** Totals hide differences between security risk, product value, and maintainability.

**Treating low effort as proof of high value.** A small task can still yield negligible benefit.

**Measuring only positive impact while ignoring risk.** A change might add zero features while safeguarding data integrity.

**Ranking without checking dependencies.** A top-scoring item cannot execute before its prerequisites.

**Labeling everything P0/P1.** When everything is urgent, nothing can be distinguished for immediate action.

**Trusting history while ignoring the roadmap.** Quiet areas may soon become active hubs.

**Estimating effort solely by coding time.** Testing, reviews, migrations, rollouts, and coordination all consume capacity.

**Treating WSJF as an objective formula.** Output depends on ratings and assumptions; it never replaces safety thresholds or engineering judgment.

**Ignoring uncertainty.** Unclear estimates need spikes or discovery rather than forced precision.

**Not measuring results after shipping.** Closing tasks does not prove improvement goals were met.

**Leaving priority order stale.** Old backlogs stop reflecting current risks and opportunities.

**Using technical debt as a vague excuse.** State the specific cost or risk created by the current structure.

## 23. Case-Study Exercises

### Case A — Quick Win or Security Risk?

A team has two items: fixing formatting warnings (half a day) and upgrading a dependency with a security advisory (3–5 person-days). The dependency is packaged in production artifacts, though exploit reachability is not yet verified.

Compare impact, risk, effort, uncertainty, and urgency. What evidence is needed before deciding order? Should a separate investigation step be created?

### Case B — CI Optimization or Module Refactor?

CI p90 takes 24 minutes; the checkout module often requires editing multiple files for one pricing change. The team has one week of capacity.

Identify each item's impact, beneficiaries, needed baseline, and cost of delay. What spike or small step could reduce uncertainty?

### Case C — Rare Risk with Major Consequences

A refund flow has a concurrency bug appearing only under rare conditions that can issue duplicate refunds. Meanwhile, the team has many small readability tasks.

Explain why low frequency does not justify low risk ranking. Propose priority thresholds, evidence, and mitigations ahead of a full refactor.

### Case D — Unexpected WSJF Ranking

One proposal scores business value 5, time criticality 1, risk reduction 1, job size 1; another scores 3, 4, 5, and job size 5. Under the team's formula, the first ranks higher.

Audit scale definitions, job-size assumptions, and whether both items belong to the same risk tier. When should mandatory thresholds replace ranking?

### Case E — Low Effort, Unclear Impact

A developer proposes renaming and splitting a helper in a rarely changed module, estimated at one day. No incidents or tickets relate to it.

Identify evidence that could raise priority, and when to wait for related work. Why does "easy to do" not automatically mean "do now"?

### Case F — Dependency with a Deadline

A partner API ends support for its current version in six weeks. Upgrading requires two-team coordination, migration, and contract tests. The team also holds another reliability backlog.

Assess cost of delay, dependencies, effort range, and rollout order. State review triggers if the partner shifts the deadline or offers a compatibility layer.

### Case G — Expected Benefits Do Not Appear After Refactor

The team spent two weeks splitting a service, yet deployment time and bug counts stayed unchanged. Subsequent PRs still touch multiple modules.

Check initial assumptions, chosen metrics, and refactor boundaries. Should the team continue, pivot, or stop? What evidence helps avoid sunk-cost bias?

### Case H — A 30-Proposal Backlog

You must plan the next cycle with proposals spanning security, reliability, delivery, maintainability, and product enablement. Some carry deadlines, some depend on each other, and many have unclear effort.

Group items, identify mandatory thresholds, pick a comparison method for the rest, identify uncertainty-reducing spikes, and document reasons for deferred items.

For each case, answer along the chain: **desired outcome → evidence → impact/risk → effort/uncertainty → dependencies/urgency → decision → post-deploy measurement**.

## 24. Key Takeaways

Prioritizing changes by impact, risk, and effort is deciding **where the team should invest its next capacity and why**.

- Describe desired outcomes rather than listing technical activities alone.
- Separate impact, risk, effort, urgency, and uncertainty; they complement rather than substitute for one another.
- Ground choices in evidence from incidents, metrics, tests, change history, roadmaps, and contracts.
- Factor in cost of delay, opportunity cost, and dependencies.
- Impact–effort matrices, scoring, and WSJF aid discussion, not replace judgment.
- Set separate thresholds for severe risks, security, data safety, and hard deadlines.
- Use spikes when new information could alter decisions; record ranges and assumptions instead of false precision.
- Balance reliability, security, delivery, maintainability, product, and learning.
- Split large work into valuable steps with safe integration states.
- Measure outcomes post-deploy, update assumptions, and revisit priorities as context shifts.

A good prioritization decision does not merely state **what comes first**. It explains **what value or risk is addressed, what evidence backs the choice, what effort is required, and what would make the team change course**.
