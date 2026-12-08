# Experimenting on a Small Scope

The engineering team notices pull requests often wait long on CI, many regressions are caught only after merge, and people are debating whether to turn on stricter quality gates. One proposal is to enable full static analysis and strict testing across the entire repository. Another is to add only a few checks to the most frequently modified module. Rolling out everywhere at once makes it hard to tell which check adds value, which creates noise, and why feedback slows down.

**Experimenting on a small scope** lets a team test an improvement hypothesis under observable conditions, limit risk, and learn before scaling. Instead of changing the whole process at once, the team selects one module, one workflow, or one user group; measures baseline; tests the change; evaluates outcomes; and decides the next step.

In the **Continuous Improvement** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on designing and running a small experiment. That supports the module goal: understanding the properties that determine whether source code is **reliable, understandable, and easy to change**.

A small experiment is not sloppy work. It needs a clear question, bounded scope, before-and-after evidence, stop conditions, and an accountable owner. An experiment's value lies in **what can be learned from the change**, even when outcomes defy expectations.

## Learning Objectives

After this lesson, you can:

1. Turn an improvement idea into a testable hypothesis.
2. Select a pilot scope small enough to control yet representative enough to learn from.
3. Collect a baseline and choose metrics reflecting both benefits and costs.
4. Design before/after or cross-scope comparisons without overclaiming results.
5. Run an experiment using the Plan–Do–Study–Act (PDSA) cycle.
6. Define guardrails, stop conditions, and rollback plans before starting.
7. Decide to adopt, adapt, repeat, or abandon based on evidence.
8. Turn results into an owned process and keep monitoring after scaling.

## 1. Why Experiment Before Scaling?

A quality improvement change typically carries both benefits and costs:

- Adding tests can catch regressions early yet lengthen CI runs.
- Enabling static analysis can uncover new bugs yet generate false positives.
- Splitting modules can lower coupling yet requires migration time and build updates.
- Changing review workflows can sharpen comments yet requires upfront team guidance.
- Adding dependency checks can lower risk yet requires triage effort for alerts.

Rolling out system-wide at once makes it hard to isolate **which change drove which effect**. A bounded pilot enables closer observation and design refinement before scaling costs multiply.

### Small Experiment vs. Small Rollout

Deploying a feature to a subset of users may simply be a phased rollout. A deliberate experiment also requires:

1. A hypothesis or question written upfront.
2. A baseline showing the current state.
3. Defined metrics and collection methods.
4. Pilot scope and observation window.
5. Guardrails protecting users and the system.
6. Post-experiment decision criteria.

If a team simply enables a config in one module and concludes "looks good," that is a small change, not necessarily an evidence-backed experiment.

### Experiments Do Not Replace Mandatory Requirements

Never use a pilot to delay an urgent security patch, bypass regulatory mandates, or test a change posing uncontrolled data-loss risk. Mandatory requirements must still hold across the entire applicable scope. Experimentation fits improvement options that can be safely evaluated and rolled out incrementally.

## 2. Write a Hypothesis Before Picking a Solution

An idea often starts as a remark:

> "CI is slow, we need to optimize the pipeline."

This remark does not state cause, goal, or success verification. Turn it into a hypothesis:

> "If we run fast unit tests and check high-confidence new findings in an early stage for the `billing-core` module, the team will get earlier feedback without increasing serious defects escaping past the gate."

A good hypothesis can be disproved by results. If any outcome can be spun as success, the team does not yet have a testable hypothesis.

### Hypothesis Template

```text
Within [scope / team / workflow],
if we [specific change],
then [observable outcome] will shift in [expected direction / magnitude],
because [believed causal mechanism].

We will evaluate using [metrics and data sources],
over [timeframe / run count],
and stop if [guardrail condition].
```

Example:

```text
Within the billing-core module,
if we add boundary-condition tests and run module unit tests
before long integration stages,
then time to detect logic bugs in PRs will decrease
without increasing post-merge severe defect rates,
because fast-checkable bugs are caught closer to where edits happen.

Evaluate by time from PR open to first test result,
flaky test rate, new findings, and regression bugs.
Stop or adjust if CI exceeds time budget
or data/payment defects occur.
```

This is an illustrative hypothesis, not a proven result. When writing hypotheses, avoid vague goals like "cleaner code" or "happier developers" unless you define how to observe or collect feedback.

### Distinguish Goal, Solution, and Hypothesis

| Component | Example |
| --- | --- |
| **Problem** | Boundary-condition bugs are caught only after merge. |
| **Goal** | Catch bugs earlier in the PR lifecycle. |
| **Tested solution** | Add boundary unit tests and run them in a fast stage. |
| **Hypothesis** | The fast stage will catch this bug class before integration tests run. |
| **Evidence** | Feedback duration, bugs caught per stage, and post-merge defects. |

Do not start by falling in love with a tool and hunting for reasons to adopt it. Start from the problem and pick a change likely to address its cause.

## 3. Choose an Appropriate Pilot Scope

Too wide a scope makes the experiment hard to control; too narrow or atypical a scope may fail to represent where it will later apply.

### Scope Selection Criteria

A good pilot scope typically has:

1. **Clear boundaries:** a module, package, pipeline stage, PR group, or business flow.
2. **Available owner:** someone accountable for rollout, support, and interpreting results.
3. **Manageable risk:** the trial does not expose data or users to unacceptable harm.
4. **Measurability:** baseline and post-change data can be collected.
5. **Problem representativeness:** the scope exhibits the issue the team wants to improve.
6. **Rollback capability:** previous config or workflow can be restored if guardrails trip.
7. **Sufficient learning volume:** enough uses or changes to observe, not just a single isolated case.

### Example Scope Choices

| Candidate scope | Advantages | Risks / limitations |
| --- | --- | --- |
| One standalone class with tests | Very easy to control and reproduce. | May not reflect CI duration or module interactions. |
| One business package | Tests and callers sit close together. | May still depend on other modules. |
| One owned module | Build, test, and ownership boundaries are fairly clear. | Results may not generalize to other modules. |
| One team's PR stream | Reflects real-world workflow. | Hard to compare if work types vary widely. |
| Entire repository | Reflects whole system. | Usually too broad for initial trial; hard to attribute causes. |

**Pick scope to match the question under test.** Testing a test seam might only require one service with a time dependency. Testing CI duration needs a module with enough PRs and pipeline runs. Testing a review workflow requires observing both authors and reviewers.

### Pilot, Canary, and Phased Rollout Are Not Identical

- **Pilot** trials an approach in a small scope to learn about fit, cost, and impact.
- **Canary** routes a release/change to a fraction of traffic or instances to monitor operational risk before scaling.
- **Phased rollout** gradually expands deployment scope once a decision is made.

A pilot can use canary as a deployment technique, yet not every canary is a full improvement experiment. A pilot requires a question, baseline, and evaluation criteria.

## 4. Collect Baseline Before Changing Anything

Baseline describes the current state within a defined scope and timeframe. It answers: **without trying this change, how do things normally look?**

For example, when improving CI feedback, baseline might include:

- Time from PR open to first check result.
- Total pipeline time and per-stage durations.
- Flaky test rate or retry count.
- New findings by severity.
- Post-merge bugs linked to the scope.
- Developer-triggered pipeline reruns.

### Document Measurement Definitions

A metric is useful only when you know:

| Element | What to record |
| --- | --- |
| **Definition** | Which exact time span or event is measured? |
| **Unit** | Seconds, minutes, percent, counts, or bugs? |
| **Source** | CI, issue tracker, test reports, incident system, or survey? |
| **Scope** | Which module, branch, team, or PR type? |
| **Timeframe** | Start date through end date? |
| **Aggregation** | Median, percentile, rate, or total count? |
| **Limitations** | Missing data, sampling, or config changes affecting results? |

For CI duration, median resists skew from a single anomalous run better than mean; p90/p95 exposes slow tail experiences. Never rely on mean alone for skewed distributions.

### Baseline Must Be Representative

A quiet day with few PRs does not represent normal workflow. Pick an observation window covering:

- Typical workdays and release schedules.
- Enough runs to see normal variance.
- PR types matching pilot scope.
- Reasonably stable CI configuration and resources.

No universal day count or sample count fits every experiment. If sample size is small, explicitly note uncertainty and avoid strong claims.

### Log Concurrent Changes

During a pilot, someone might upgrade the JDK, change CI runners, or grow team headcount. These factors complicate before/after comparison. Record potentially confounding changes and avoid bundling multiple major improvements into one trial if possible.

## 5. Choose Balanced Metrics

An improvement can boost one metric while harming another. For instance, dropping integration tests makes pipelines faster; speed rises while reliability drops.

Track at least three groups:

### Outcome Metrics

Measure the ultimate goal:

- Post-merge regression bugs.
- In-scope incident rate.
- Time to complete a change.
- Recovery time on failure.
- Change deployment success rate.

### Leading Indicators

Show whether the improvement mechanism is working:

- Time to first test result.
- Share of PRs adding tests for new branches.
- Share of new findings caught before merge.
- Flaky test / retry count.
- Review time or clarification rounds on contracts.

### Guardrails

Catch unacceptable side effects:

- No increase in severe post-merge defects.
- CI stays within agreed budget.
- Mandatory security checks remain intact.
- No rise in data or transaction errors.
- No excessive false positives or overdue waivers.
- Team waiting times stay within acceptable bounds.

### Example Metric Table

| Category | Metric | Interpretation |
| --- | --- | --- |
| Outcome | Post-merge regression bugs in module | Did reliability improve? |
| Leading | Time to first unit-test feedback | Does the team get earlier signals? |
| Leading | Flaky test rate | Are gate results trustworthy? |
| Guardrail | Severe findings escaping gate | Did the change weaken protection? |
| Guardrail | p90 pipeline duration | Is the team waiting too long? |
| Guardrail | New waivers/exceptions | Is the gate creating noise or workarounds? |

Do not optimize a single metric. If post-merge bugs fall while CI time doubles, assess whether benefits justify costs and whether a better design exists.

## 6. Design the Comparison

Once baseline exists, the team needs a way to assess whether the change relates to observed outcomes.

### Before-and-After Comparison

The simplest design:

1. Measure the scope for a window before the pilot.
2. Apply the change.
3. Measure the same metrics for a window during/after the pilot.
4. Compare with consistent definitions and scope.

Advantage: easy to run. Limitation: results can be confounded by seasonality, PR mix, staffing changes, CI load, or releases.

### Comparing with a Similar Scope

If two modules or teams are reasonably alike, one can pilot first while the other continues the existing workflow briefly. The comparison group illuminates broader trends, yet helps only if both scopes share similar complexity, load, and change mix.

Never deliberately withhold mandatory safety or quality safeguards from a group just to create a control. Foundational requirements applying to everyone must remain intact.

### Match Comparison Design to Capability

| Comparison method | When suitable | Weakness |
| --- | --- | --- |
| Before/after in same scope | No comparable peer group exists. | Vulnerable to time-based confounders. |
| Pilot vs. similar scope | Two modules/teams share close traits. | Hard to ensure true equivalence. |
| Phased rollout | Can expand gradually and observe per wave. | Time trends and cross-wave shifts can interfere. |
| Randomized trial | Large sample, fair splitting possible, low risk. | Unsuitable for many engineering or mandatory changes. |

In internal engineering improvements, complex statistical experimental designs are rarely required. Still, record **what changed, what scope was affected, and comparison limitations**.

### Avoid Overclaiming Causality

If CI drops after adding caching, caching may not be the sole cause. Runners might also have received faster CPUs or PR volume might have been lower. Write:

> "During the pilot, median feedback time fell; results align with the hypothesis, though runners were also upgraded during the same period, so we cannot attribute the entire gain to caching."

This phrasing is far more useful than "caching made CI 40% faster" when factors were not isolated.

## 7. End-to-End Example: Piloting a Quality Gate in One Module

Suppose a team has a multi-module Java repository. The `billing-core` module changes frequently and has a clear owner. The team wants to catch new bugs earlier without blocking the whole repository over legacy findings.

### Observed Problems

- Some boundary-condition bugs are caught only after merge.
- Static analysis exists, yet reports are noisy with legacy findings.
- Developers must wait on integration tests to catch pure logic errors.
- The team does not yet know how an extra gate will affect PR turnaround.

### Pilot Hypothesis

```text
In module billing-core,
if we run fast unit tests and static analysis
for new findings from a high-confidence rule subset at the PR stage,
then the team will catch issues earlier without pushing p90 feedback
past the CI budget and without reducing existing checks.
```

### Pilot Scope

| Element | Decision |
| --- | --- |
| Module | `billing-core`. |
| Participants | Module owners and developers frequently modifying the module. |
| Change | Add fast unit-test stage and gate new findings on a chosen rule subset. |
| Unchanged | Existing mandatory security gates and integration tests remain active. |
| Baseline | PR/pipeline runs during the pre-pilot period. |
| Duration | One observation cycle with enough representative PRs; pre-set evaluation date. |
| Rollback | Disable pilot stage or switch rules to report-only via workflow, keeping mandatory gates. |
| Owner | Module owner. |

### Rule Selection

Do not turn on all rules at once. Start with:

- High-confidence findings with clear correctness impact.
- Null dereferences or resource leaks if the analyzer fits the framework.
- New dependency findings covered by agreed policy.

Rules prone to false positives run in report-only mode for triage first. Never waive or downgrade severities just to hit pilot metrics.

### Gate Rules

1. Module unit tests must pass.
2. New findings from the chosen rule subset must be fixed or carry a valid policy waiver.
3. Legacy baselines are tracked separately; critical findings still follow mandatory workflows.
4. Existing integration tests and security checks remain enforced.
5. Pipeline logs per-stage durations, retries, and finding outcomes.

This is a policy example for a pilot, not a universal template for all projects. Rule lists, severities, and release criteria must be confirmed by owners.

## 8. Draft an Experiment Charter Before Running

A brief plan aligns everyone on the same experiment.

```markdown
# Pilot charter: Quality gate for billing-core

## Problem
New bugs in the module are occasionally caught only after merge;
static analysis reports mix legacy findings with new ones.

## Hypothesis
Fast unit tests and gating high-confidence new findings
will detect issues earlier within the agreed CI budget.

## Scope
- Module: billing-core
- PRs modifying the module
- Owner: billing-core maintainers

## Changes
- Add early unit-test stage
- Gate new findings from selected rule set
- Keep current integration/security gates intact

## Baseline and Metrics
- PR feedback time: median and p90
- Unit-test duration and flaky rate
- New findings by severity
- Post-merge regression bugs
- Waiver and false-positive counts

## Guardrails
- Never skip mandatory security gates
- No increase in severe post-merge defects
- CI p90 stays within approved budget

## Timeline and Decision
Evaluate on agreed date after sufficient representative PRs.
Decision: adopt / adapt / repeat / abandon.

## Rollback
Switch pilot rules back to report-only or remove pilot stage;
mandatory gates stay active.
```

Finalize this charter with real baseline data, CI budget, evaluation date, and approver before starting. Avoid arbitrary numeric targets if data does not yet exist.

## 9. Execute Using the Plan–Do–Study–Act Cycle

PDSA is a short learning loop:

```mermaid
flowchart LR
    P["Plan: state hypothesis, scope, metrics"] --> D["Do: test change under control"]
    D --> S["Study: compare and learn from data"]
    S --> A["Act: standardize, adjust, or stop"]
    A --> P
```

### Plan

- State the problem and hypothesized cause.
- Write a falsifiable hypothesis.
- Pick scope and owner.
- Collect baseline.
- Choose outcome, leading, and guardrail metrics.
- Define comparison method, duration, and reasonable minimum sample size.
- Set stop and rollback conditions.

### Do

- Deploy strictly within chosen scope.
- Log versions, configs, and change timestamps.
- Monitor errors, false positives, CI durations, and participant feedback.
- Avoid making unplanned changes unless necessary.
- If hypothesis or scope must change, log it to avoid muddying results.

### Study

- Compare against baseline using identical definitions.
- Check for missing data, outliers, and environment shifts.
- Review benefits, costs, and guardrails together.
- Read qualitative feedback from participants.
- Separate what is demonstrated from what remains hypothetical.

### Act

Pick one direction:

1. **Adopt:** standardize and expand if results are solid and risks controlled.
2. **Adapt:** refine rules, stages, scope, or measurement, then run another cycle.
3. **Repeat:** sample insufficient or confounders interfered; re-run with cleaner design.
4. **Abandon:** hypothesis unsupported or costs/risks outweigh benefits.

"Not scaling" does not mean a failed experiment. Discovering that a change slows CI without reducing bugs is valuable knowledge preventing wasted broad rollout.

## 10. Monitor While the Experiment Runs

Do not wait until the end date to discover a guardrail broke. Monitor on a cadence matched to pace and risk.

### Pilot Observation Table

| Moment | What to check | Possible action |
| --- | --- | --- |
| Pre-enable | Are baseline, config, owner, and rollback ready? | Delay launch until prerequisites are met. |
| After first run | Does stage trigger properly; are reports readable? | Fix wiring or mis-scoped rules. |
| During pilot | Duration, flakiness, new findings, false positives. | Investigate unusual trends. |
| On guardrail breach | Severe bugs, bad data, CI overload. | Stop or roll back per charter. |
| End of window | Metrics, feedback, costs, data limits. | Decide adopt/adapt/repeat/abandon. |

### Capture Both Quantitative and Qualitative Data

Metrics reveal what changed; feedback reveals why:

- Do developers understand failure messages?
- Do reviewers receive more useful evidence?
- Do false positives cause people to ignore alerts?
- Are new tests maintainable or overly tied to mocks?
- Did any team inherit extra manual steps?

Group qualitative feedback into themes rather than elevating a single anecdote into a broad conclusion. Use short surveys or brief interviews when helpful.

## 11. Set Stop Conditions and Rollback Plans Upfront

Even a small experiment can disrupt users, data, or development flow. Before starting, know **when to stop**.

### Example Guardrails

- New severe defect escapes gate because test scope was trimmed.
- Data corruption or incorrect transactions occur.
- Pilot stage pushes pipeline over time budget on consecutive runs.
- Flaky tests climb until CI results lose trust.
- Scanner produces enough false positives that critical findings get ignored.
- Accountable owner can no longer support the pilot.

Define concrete thresholds per system. Never wait for an outage to decide what counts as "too risky."

### Rollback Does Not Mean Deleting Evidence

When stopping:

1. Restore the prior stable configuration or workflow.
2. Preserve experiment logs, metrics, and findings.
3. Document stop reasons and observed impact.
4. Check whether generated data or state needs remediation.
5. Capture lessons learned and decide whether to retry with a revised design.

If the trial touches schemas or persistent data, code rollback alone may fail; design backward migrations or forward fixes beforehand. Never assume every change reverts with a single command.

## 12. Read Results Without Fooling Yourself

When a pilot ends, teams naturally look for data confirming what they hoped. Test alternative explanations.

### Analytical Questions

1. In what direction and by how much did metrics shift?
2. Is sample size large enough to observe a real pattern?
3. Did environment, staffing, or PR mix shift concurrently?
4. Were results consistent across weeks or change types?
5. Did outcome metrics move, or only leading indicators?
6. Were there unexpected side effects?
7. Did participants alter behavior because they knew they were observed?
8. Do results apply to other modules, or only to the pilot?

### Illustrative Results Table

Suppose post-pilot data shows:

| Metric | Pre-pilot | During pilot | Notes |
| --- | ---: | ---: | --- |
| Median to unit-test feedback | 9 minutes | 4 minutes | Faster feedback. |
| p90 total CI | 24 minutes | 26 minutes | Slow tail edged up; needs investigation. |
| Flaky retry rate | 3% | 5% | Guardrail potentially affected. |
| High new findings pre-merge | 2 | 5 | More caught; inspect finding quality. |
| Post-merge regressions | 1 | 1 | Too little data to claim reduction. |

Numbers are **hypothetical examples**, not actual repository measurements. Sound reading:

- The unit-test stage sped up early feedback as measured.
- p90 and flake rate flag cost/stability issues needing investigation.
- More pre-merge findings can be positive, provided false positives and severity are verified.
- Post-merge regressions stayed flat over the window; cannot yet claim outcome improvement.

An appropriate decision is **adapt**: investigate flaky tests and p90 first while keeping the fast stage in pilot or extending one more cycle. Do not expand immediately just because one metric improved.

### Distinguish "Observed Zero Bugs" from "Proven Safe"

A small pilot may see zero incidents simply due to short duration or low traffic. That does not prove zero risk. For critical properties, rely on targeted tests, path analysis, guardrails, and controlled rollouts—not just the absence of bug reports.

## 13. When Should You Expand?

A pilot is ready to expand when:

- Evidence sufficiently supports the hypothesis.
- Guardrails held or flagged issues were resolved.
- Operating costs are acceptable.
- Implementation is repeatable in the next scope.
- Owners, docs, and support exist for incoming teams.
- Differences between pilot and target scopes are identified.

### Scale Step by Step

Example:

```text
1. billing-core (pilot)
2. customer-profile (similar module with owner)
3. remaining business modules
4. entire repository under tailored policies
```

Not every module needs identical configs. Modules with different builds, slow tests, or different data boundaries may require tuning. **Scale principles and measurement**, not blind copy-paste of every detail.

### Turn the Pilot into an Operational Standard

Once adopting:

1. Update CI templates, guidelines, or official policies.
2. State which modules/scopes apply and from what date.
3. Train owners on reading findings and triaging failures.
4. Move remaining waivers/pending issues into owned backlogs.
5. Set up dashboards and review cadences.
6. Define triggers for updating or retiring the standard.

A successful experiment does not end at the summary meeting. It must transition into a sustainable practice.

## 14. When Should You Repeat or Abandon?

Not every ambiguous result merits expansion.

### Repeat

Appropriate when:

- Sample size was too small.
- Data was missing or measurement failed.
- Environmental shifts made comparison invalid.
- Pilot did not run in the intended configuration.
- A plausible new hypothesis needs testing.

When repeating, document what changed in the design. Do not merge two cycles as if they were one experiment.

### Adapt

Appropriate when the mechanism works yet scope or execution needs tuning—e.g., keeping fast unit tests while moving a noisy static-analysis rule to report-only for refinement.

### Abandon

Appropriate when:

- No evidence supports the hypothesis after a fair trial.
- Costs or risks exceed benefits.
- Another solution addresses the root cause better.
- Pilot scope proved unrepresentative and cannot scale safely.
- Original requirements changed.

Stopping an experiment is a responsible engineering call when the team records the rationale and retains lessons. Never continue merely because time was already invested.

## 15. Common Mistakes

**Changing too many things at once.** When outcomes shift, nobody knows which change caused what. Pick one main change or track concurrent factors explicitly.

**Skipping the baseline.** Without knowing the starting state, improvement cannot be credibly judged.

**Picking an overly atypical scope.** Results from a trivial class may not transfer to modules with DBs, networks, and multiple consumers.

**Picking an overly broad scope.** Hard to contain risk or isolate causes; rollback costs soar.

**Measuring only favorable metrics.** CI speeds up while flakiness climbs; always monitor guardrails.

**Setting targets after seeing results.** Tempting to adjust criteria post hoc to declare victory. Write hypotheses and criteria upfront.

**Inferring causality from weak comparisons.** Before/after differences may stem from runners, load, or PR mix.

**Letting pilots drag indefinitely without evaluation dates.** Experiments turn into permanent limbo.

**Skipping rollback or stop conditions.** When harm occurs, nobody knows who decides or how to recover.

**Treating one successful pilot as universal proof.** Modules differ in traits and risks; scale incrementally.

**Not sharing negative results.** Other teams may repeat the exact same trial and cost.

**Closing the trial upon reporting without operational handoff.** Adopting without updating templates, owners, and docs causes improvements to fade.

## 16. Checklist for Designing a Small Experiment

Before starting:

1. **Problem:** described with data or concrete examples?
2. **Hypothesis:** testable and falsifiable?
3. **Mechanism:** why is the change expected to produce the outcome?
4. **Scope:** clear boundaries and owner?
5. **Baseline:** pre-change data under identical definitions?
6. **Metrics:** outcome, leading indicators, and guardrails included?
7. **Comparison design:** confounders understood?
8. **Window/sample:** long enough to learn without dragging indefinitely?
9. **Safety:** mandatory requirements remain uncompromised?
10. **Rollback:** reversible, including generated data/state?
11. **Owner:** who executes, monitors, and decides?
12. **Criteria:** clear rules for adopt, adapt, repeat, or abandon?
13. **Sharing:** where will findings be recorded and shared?
14. **Sustaining:** if adopted, who owns the workflow post-pilot?

## 17. Self-Check Questions

**Question 1.** A team turns on static analysis for the whole repository and gets 1,500 findings. Why is this not a good experiment?

*Hint:* Scope is too wide, there is no baseline/triage, and false positives, cost, and impact are hard to evaluate. Pick an owned module, a hypothesis, and a manageable rule subset.

**Question 2.** Why write the hypothesis before starting?

*Hint:* It locks expected outcome, mechanism, metrics, and falsification conditions, preventing post-hoc rationalization of any outcome as success.

**Question 3.** A pilot speeds up CI, yet the flake rate rises. Should you expand immediately?

*Hint:* No. Flake rate is a guardrail; investigate causes and weigh speed gains against reliability before deciding.

**Question 4.** Pre- and post-pilot periods differ in PR types and CI runners. Can you conclude the improvement made the pipeline faster?

*Hint:* Not yet. Confounders weaken comparison; normalize scope or note limitations and repeat.

**Question 5.** A pilot succeeds in a small module. Should you copy the exact config to a data-processing module?

*Hint:* Not automatically. Identify build, dependency, data, risk, and ownership differences; expand in stages.

**Question 6.** When should an experiment be stopped?

*Hint:* When guardrails trip, risks turn unacceptable, evidence disproves the hypothesis, or costs outweigh benefits. Record data and stop reasons.

**Question 7.** Why doesn't "zero incidents in two weeks" prove a change is safe?

*Hint:* Time and sample size may be too small; traffic or failure triggers may not have appeared. Use targeted tests, metrics, and risk assessment.

**Question 8.** Once a pilot is adopted, what must the team do so improvements stick?

*Hint:* Standardize policies/templates, assign owners, update docs, set dashboards and review cadences, and move remaining debt into owned backlogs.

## Key Takeaways

- **A small experiment is a controlled learning loop**, not merely deploying a change to a narrow scope.
- **Write hypotheses and criteria before testing.** This clarifies what is tested and when to reject an idea.
- **Choose an owned, representative, reversible scope.** Scope must fit the question under test.
- **Measure baseline and balanced metrics:** outcome, leading indicators, and guardrails; never optimize one number alone.
- **Track confounders and evidence limits.** Before/after does not prove causality by itself.
- **Use PDSA to adopt, adapt, repeat, or abandon.** Negative outcomes still generate valuable knowledge.
- **Expand only with evidence and maintenance capacity.** Successful pilots must become owned, periodically reviewed workflows.

**Question before scaling an improvement:** "What was verified in the pilot scope, which guardrails held, what limitations remain, and what must be checked next in the expanded scope?"
