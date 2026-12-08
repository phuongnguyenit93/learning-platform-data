# Identifying Quality Problems Causing Real Costs

In the **Continuous Improvement** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we focus on the first step of every improvement effort: identifying which quality problem is causing the team, product, or users to pay an observable cost.

A code smell, a static analysis warning, or a rising metric can be a signal worth investigating. However, a signal by itself does not prove that it is causing harm. A long method might be stable and rarely change; a flaky test might waste the entire team's time every week; a duplicated business rule might force every change to touch multiple places and may have already produced inconsistent behavior.

The goal of **CODE_QUALITY_FUNDAMENTALS** is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. To improve those properties, a team needs to connect a technical issue to real work: which changes are slowed down, which defects reach users, which operational tasks have to be repeated, or which risks are increasing because of a specific mechanism.

> **Start from a verifiable situation: who is encountering friction, in what work, what cost or risk arises, and what evidence shows the problem deserves priority?**

This lesson guides you through recognizing signals, distinguishing symptoms from causes, gathering evidence, estimating bounded costs, establishing a baseline, prioritizing problems, and turning investigation findings into an improvement experiment that can be evaluated.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish an observed quality problem from gut impressions, code smells, or pre-chosen solutions.
2. Recognize the types of costs caused by code quality: rework, waiting, escaped defects, operations, understanding, and risk.
3. Write a problem statement tied to a change scenario, incident, or recurring task.
4. Gather evidence from pull requests, CI, tests, issues, incidents, telemetry, and user feedback.
5. Measure frequency, time, scope, and impact using clear units.
6. Distinguish already-incurred costs from expected losses or unrealized risks.
7. Identify verifiable causes rather than stopping at symptoms or blaming individuals.
8. Prioritize problems by impact, frequency, certainty, remediation cost, and risk reduction.
9. Propose a small change with a clear hypothesis, success criteria, and stop conditions.
10. Evaluate improvements using before-and-after data without claiming causality beyond the evidence.

## 2. What Is a Quality Problem?

A quality problem exists when **current behavior, structure, or process causes significant friction or risk relative to what the product and team need to achieve**.

Problems can manifest in many places:

- Hard-to-understand code prevents newcomers from finding where a rule is owned.
- Unstable tests force changes to be rerun multiple times.
- Missing integration tests allow schema errors to appear only after deployment.
- Duplicated business logic causes different flows to return different results.
- Deployment configuration and procedures depend on one person's memory.
- A query creates heavy load and increases latency in an important user scenario.

A quality problem does not necessarily have to have caused an incident already. A mechanism can create serious risk and can be demonstrated through technical reasoning before consequences occur. However, it must be clearly recorded as a **grounded risk**, not described as damage that has already happened.

### 2.1. Distinguishing Signal, Problem, Cause, and Solution

| Concept | Question | Example |
| --- | --- | --- |
| **Signal** | What do we observe? | CI has many reruns; a class has high complexity. |
| **Problem** | How is work or are users affected? | PRs must wait for reliable results; policy changes often miss one flow. |
| **Hypothesized cause** | What mechanism could produce the effect? | Tests share state; the rule is duplicated across multiple modules. |
| **Hypothesized solution** | What change could reduce the cause? | Isolate fixtures; centralize the rule in one responsible owner. |
| **Result to verify** | What evidence will differ after improvement? | Reruns decrease; policy changes no longer require editing multiple copies. |

If you start with "we need to rewrite the service," the team has picked a solution before defining the problem. A rewrite might help, or an unstable test or an unclear data boundary might be the real cause.

### 2.2. Not Every Imperfection Is a High-Priority Problem

A piece of code may not use the most optimal structure yet still remain easy to understand, stable, and rarely changed. A warning may be formally accurate yet unrelated to product risk.

Ask:

- Is anyone having to do extra work because of this?
- What behavior is slow, wrong, or hard to verify?
- Does the situation recur?
- What are the scope of impact and consequences?
- Is there evidence that improving it will make the work better?

If there is no observable impact yet, you can still record a hypothesis to monitor. However, you should not automatically assign high priority just because a metric or tool turns red.

## 3. Common Types of Quality Costs

Quality cost is not just the money spent fixing bugs. It includes rework time, waiting time, operational disruption, and risks borne by the product.

### 3.1. Rework Cost

Arises when work must be corrected or redone due to defects, missing information, or missed changes.

Examples:

- A PR goes through multiple revision rounds because requirements and contracts are unclear.
- A policy is updated in two modules, but the third module is forgotten.
- Tests do not check boundary values, so the bug returns and requires a hotfix.
- Data must be manually repaired after a migration that was not thoroughly tested.

You can record the number of extra edits, handling time, and root reasons. Do not lump the entire PR open duration into "quality cost" if part of it was waiting for approval or requirement changes.

### 3.2. Waiting and Workflow Disruption Cost

Arises when developers or the team have to wait for:

- Slow CI pipelines or busy runners.
- Blocked reviews because no one understands the module.
- Unavailable integration environments.
- An unowned architectural decision.
- External dependencies whose contracts have not been confirmed.

Waiting time lengthens completion time and can cause context switching. However, **PR open duration does not equal lost labor hours**. Separate wall-clock time, waiting time, and active human effort.

### 3.3. Escaped Defects Cost

Defects not caught before release can create:

- Customer support and investigation overhead.
- Hotfixes, rollbacks, or data recovery.
- Incorrect transactions, data loss, or service outages.
- Refunds, penalties, or SLA breaches.
- Loss of user trust.

For severe incidents, a single occurrence can be enough to prioritize remediation. Do not look only at frequency while ignoring impact severity.

### 3.4. Operational and Maintenance Cost

Examples:

- On-call engineers must run multiple manual checks for one alert.
- Scheduled jobs require frequent manual restarts.
- A service is hard to deploy because configuration is inconsistent.
- Redundant queries increase database load.
- Missing runbooks prolong recovery time.

These costs can recur even when code does not change.

### 3.5. Comprehension and Knowledge-Transfer Cost

When responsibilities, contracts, or decisions are unclear, the team may have to:

- Repeatedly ask the original author.
- Read many files to locate a single rule.
- Set up hard-to-reproduce environments.
- Do multiple review rounds to verify assumptions.
- Take a long time to hand over work because only one person understands the process.

Not every question is waste; discussion is part of collaboration. A problem emerges when the same information must be rediscovered repeatedly or one person becomes a bottleneck for critical work.

### 3.6. Unrealized Risk

A design may create risks of data loss, information exposure, or inability to roll back even without an incident yet. You can log the risk if the mechanism and triggering conditions are clear.

Distinguish between:

- **Incurred cost:** has concrete events and evidence.
- **Recurring likely cost:** a mechanism or multiple similar occurrences have been observed.
- **Projected risk:** consequences that can occur under a grounded scenario.
- **Unverified hypothesis:** needs more data before evaluation.

## 4. Finding Signals in Daily Work

Quality problems usually leave traces in development and operations workflows.

| Source | Observable signals | Questions to ask |
| --- | --- | --- |
| Pull request | Multiple fix rounds for the same error; many files must stay in sync. | What makes changes hard to review or easy to miss? |
| CI/CD | Long pipelines, reruns, environment-failing jobs. | Which checks add value and which create noise? |
| Tests | Flaky tests, quarantined tests, unclear assertions. | Does the cause lie in code, data, or environment? |
| Incidents | Repeated hotfixes, long investigation time. | What mechanism contributed to creating or prolonging the incident? |
| Telemetry | Rising latency, errors, retries, or resource usage. | Which scenarios are affected and since which release? |
| User support | Same question or bug reported repeatedly. | Which contract or experience is causing confusion? |
| Onboarding | Newcomers cannot run tests or do not know where to edit. | What knowledge is hard to find or lacks verification? |
| Security | New alerts, overly broad permissions, mishandled secrets. | Which trust boundaries need checking? |
| Operations | Repeated manual steps, difficult rollbacks. | Which steps are easy to automate or need clarification? |

### 4.1. Use Data Sources Matched to the Problem

If the problem is slow CI, inspect queue, setup, and execution times of each job. If the problem is authorization defects, inspect role-based tests, access logs, and data scoping. If the problem is difficulty changing code, inspect PR history, the number of places where the same rule must be edited, and past omissions.

Do not use one generic metric to explain every problem. **Evidence must match the mechanism under investigation.**

### 4.2. Listen to the People Doing the Work

Developers, reviewers, QA, support, and on-call engineers can see different parts of the same problem.

Ask situational questions:

- "When was the last time this forced you to redo work?"
- "Where did you have to search for that information?"
- "Which step made you wait the longest?"
- "What helped you identify the cause?"
- "If this change happens again, what do you expect you will need to do?"

Concrete questions usually yield more useful data than "do you think the code is good?"

## 5. Describing a Problem with a Verifiable Scenario

A problem record should help someone who was not involved understand what is happening and why it is worth addressing.

You can use this structure:

> **When** [condition or task], **the team/user must** [action or friction] **because** [observed mechanism]. This leads to [incurred impact or grounded risk], supported by [evidence sources]. We do not yet know [what remains unverified].

Weak example:

> "CI is too slow, we need to optimize the pipeline."

Actionable example:

> "When submitting a Java PR, the team must wait for the integration test suite to initialize the database and run sequentially before receiving unit test results. Over the last 30 days, median time from job start to first result was 18 minutes. Eight PRs had to be rerun due to an unstable test group. We need to break down per-job timings and verify the cause of the flaky tests before changing pipeline order."

The second example includes scope, time window, events, and next questions. The numbers here are an **illustrative scenario**, not measurements from the current repository.

### 5.1. Record Known Facts Separately from Speculation

| Observed fact | Hypothesis to test |
| --- | --- |
| `PaymentRepositoryIT` fails intermittently in CI. | Tests may share a database or port. |
| Every time a customer tier is added, three modules are edited. | Three modules may own copies of the same policy. |
| p95 increased after a deploy. | A new query may introduce N+1 queries. |
| Newcomers must ask the owner how to roll back. | The runbook may be missing or outdated. |

A hypothesis is a starting point for investigation, not a final conclusion.

## 6. Collecting Quality Evidence

A problem worth prioritizing needs enough evidence to confirm its impact. Not every case requires a dashboard or large-scale statistics; a reliably reproducible test or a well-documented incident can be enough to start.

### 6.1. Fields to Record

- **Timeframe:** relevant date range or releases.
- **Scope:** module, endpoint, user segment, or environment.
- **Frequency:** number of occurrences per period or per attempt.
- **Denominator:** total matching PRs, requests, deployments, or transactions.
- **Impact:** rework time, latency, errors, data impact, or disruption.
- **Source:** links to issues, tests, traces, reports, PRs, or incidents.
- **Confidence level:** confirmed, partial evidence, or still a hypothesis.
- **Limitations:** missing data, environment differences, or confounding factors.

### 6.2. Protecting Data and Privacy

When collecting logs or production examples:

- Strip tokens, passwords, private keys, and credentials.
- Do not paste personal data or real customer payloads into issues unnecessarily.
- Use synthetic IDs or anonymized data.
- Link only to sources that recipients are authorized to access.
- Do not expand permissions merely for investigation convenience.

Evidence must be sufficient to verify, without copying sensitive data out of controlled systems.

### 6.3. One Data Source Is Rarely Enough

A dashboard can show rising latency without proving code is the cause. A PR with many review rounds might reflect changing requirements rather than confusing design. Combining sources helps test hypotheses:

- Metrics reveal the phenomenon.
- Traces or logs pinpoint the execution path.
- PRs/commits show related changes.
- Tests reproduce specific conditions.
- Interviews with practitioners illuminate the actual work.

## 7. Measuring Cost in Clear Units

You do not need to convert every problem into currency immediately. You can start with easily verifiable units:

- Reruns per month.
- Incident investigation hours.
- Minutes from commit to first CI result.
- PRs requiring follow-up fixes.
- Number of places that must be updated for the same rule.
- Manual operational interventions.
- Error rate per total requests.
- Service recovery time.

### 7.1. Calculating Rework Effort

A simple estimate:

\[
\text{Effort}_{rework} =
\sum_{i=1}^{n} \text{additional handling time of event } i
\]

For example, if there were 6 follow-up fixes and each recorded 20 minutes of actual work, total rework effort is 120 minutes. Do not add the entire time the PR stayed open if developers were not actively working during that wait.

### 7.2. Measuring CI Cost

You can separate:

\[
\text{Runner time} =
\text{initial run time}
+
\text{rerun time}
\]

This is CI resource cost, not equal to developer labor hours. To count human effort, separately measure time spent investigating, restarting jobs, reading logs, or handling results.

### 7.3. Estimating Expected Risk

Where sufficiently reliable probability and impact data exist, you can reference:

\[
\text{Expected loss} =
P(\text{event}) \times \text{Impact}(\text{event})
\]

This expression is meaningful only when probability and impact are estimated on a sound basis within the same context. A rare incident with huge impact still warrants separate evaluation; do not use an ungrounded probability to deprioritize it.

**Do not directly add wait minutes, bug counts, and severity levels** into a single score without clear conversion rules and rationale. Keeping units separate is usually more honest than a falsely precise composite number.

## 8. Avoiding Double Counting and Cost Inflation

One incident can leave multiple traces: support tickets, on-call hours, hotfixes, rollbacks, and fix PRs. Summing all of them without checking which represent the same work causes double counting.

Example:

- 90 minutes investigating the incident.
- 30 minutes writing the hotfix.
- 20 minutes verifying after deploy.
- Support ticket logs the same 90 minutes of investigation.

If the support ticket merely records the same 90-minute investigation, do not add it again. Identify **distinct activities** before summing.

Also avoid attributing an entire outage to one change when multiple factors contributed, multiplying wait time across all team members when not everyone was blocked, treating projected costs as incurred costs, comparing periods with vastly different PR counts or traffic without normalization, or using a single rare incident to claim a long-term frequency.

When data is insufficient, report estimate ranges and assumptions rather than inventing false precision.

## 9. Establishing a Baseline Before Improving

A *baseline* is data describing the state before a change. Without a baseline, a team cannot easily tell whether the problem shrank or only the measurement changed.

### 9.1. Choose an Appropriate Time Window

The measurement window should be long enough to reflect normal work. For a pipeline with many PRs per day, a few weeks can provide an initial signal. For rare incidents or infrequent migrations, inspect a longer history or use drills and risk analysis.

No single time window fits every problem. Explicitly note start date, end date, sample size, and anomalies.

### 9.2. Use Both Median and High Percentiles

Means can be skewed by a few very slow runs. Look at:

- Median (p50): the middle experience.
- p90 or p95: slower-than-usual cases.
- Min/max: observed range, interpreted carefully.
- Failure or rerun rate: events over denominator.

For example, CI p50 of 12 minutes with p90 of 38 minutes can indicate a subset of jobs or environments slowing down certain PRs.

### 9.3. Compare Like with Like

Comparing a pipeline before and after improvement requires checking similar runner types/resource configurations, test counts and scope, comparable PR sizes or change types, request traffic, and releases or infrastructure incidents that could skew data.

If the measurement method changes, record it clearly. Do not claim improvement merely because the denominator changed.

## 10. Finding Causes Instead of Stopping at Symptoms

A problem can have multiple contributing causes. Investigation methods should help the team test hypotheses, not turn into a blame game.

### 10.1. Ask "Why" in a Verifiable Chain

Example:

1. Why do PRs have to rerun integration tests?
2. Because tests fail intermittently.
3. Because multiple tests share the same database schema and data.
4. Because each test does not create its own namespace or isolated data.
5. Because the test suite was designed before parallel execution and has not been updated.

Each answer needs evidence. If the third answer is unverified, inspect logs, test setup, or try running tests in isolation.

### 10.2. Distinguish Proximate Causes from Systemic Causes

- **Proximate cause:** one test reads data created by another test.
- **Systemic cause:** the test suite lacks data-isolation rules for parallel runs.
- **Contributing condition:** runners increased worker count, making collisions appear more often.
- **Impact:** reruns, waiting for results, and eroding trust in CI.

Fixing one test's data can restore green builds quickly, but if the suite still shares state, the failure can return in another test.

### 10.3. Do Not Treat "5 Whys" as a Mandatory Formula

Some problems have two or more causal branches. Some cannot meaningfully answer five levels. The goal is to find an actionable mechanism, not to hit a fixed number of questions.

You can use causal diagrams, data-flow analysis, architecture reviews, traces, or controlled experiments. Choose the method that helps verify hypotheses.

## 11. Prioritizing Problems by Impact and Actionability

A backlog may hold dozens of issues. You cannot tackle all of them at once. A useful evaluation examines:

| Factor | Question |
| --- | --- |
| **Impact** | If the problem occurs, how are users, data, or the team affected? |
| **Frequency** | How often does the problem appear in a given period? |
| **Scope** | How many services, users, or workflows are involved? |
| **Certainty** | Has evidence confirmed the cause, or is it still a hypothesis? |
| **Remediation cost** | How much effort, change, and coordination is needed? |
| **Risk of fixing** | What behavior changes or disruptions could the improvement cause? |
| **Reversibility** | Can we test small, toggle on/off, or roll back? |
| **Timing** | Is there an upcoming change or release creating an opportunity to address it? |

### 11.1. Do Not Prioritize by Frequency Alone

An authorization flaw may not occur frequently yet carry huge impact. A formatting warning may appear thousands of times without creating meaningful cost.

### 11.2. Do Not Prioritize by Ease of Fix Alone

An easy task does not automatically outrank a serious data risk. Conversely, a large problem with an unknown cause may need a small investigation task before committing to a long refactor.

### 11.3. Group Decisions into Three Buckets

- **Address now:** serious risk or defect actively affecting users.
- **Investigate further:** potentially large impact, but evidence/cause is insufficient.
- **Monitor or conditionally accept:** low impact, infrequent, or remediation cost exceeds current benefit; set a review trigger if context changes.

Deferring a problem is also a decision. Record the reason, owner, and review condition.

## 12. Comparing Benefits and Costs of an Improvement

An improvement can reduce recurring cost while introducing new costs. For example, centralizing logic into a shared service can eliminate duplication but increase runtime dependencies and operational overhead.

Examine implementation and review cost, risk of behavior change, migration or compatibility cost, operating cost of new components, expected recurring benefit, and ability to revert if the hypothesis is wrong.

A simple comparison can be:

\[
\text{Net benefit over period} =
\text{observed cost avoided}
-
\text{implementation and operating cost}
\]

Use this comparison only when components can be expressed in the same unit and timeframe. Otherwise, present factors separately and explain the trade-offs.

**You do not need to prove every improvement pays back in a single exact number.** For security, data safety, or compliance risks, the duty to reduce risk can outweigh direct time savings.

## 13. Proposing a Testable Improvement Hypothesis

A good hypothesis links the cause to the change and expected outcome:

> "If [specific change] addresses [verified mechanism], then [metric or behavior] will improve within [scope/timeframe], while [safety conditions] remain preserved."

Example:

> "If integration tests create isolated databases/schemas instead of sharing mutable data, the test rerun rate caused by data collisions will decrease over the next month, while all mandatory integration tests still run before merge and escaped defects in downstream environments do not increase."

A hypothesis must specify the concrete intervention, the targeted cause, the metric or behavior expected to change, the evaluation timeframe or sample size, guardrails to prevent quality trade-offs, and how to revert if results are poor.

## 14. Choosing Small Changes and Reducing Experiment Risk

You do not need to rewrite the entire pipeline or architecture to test a hypothesis.

You can fix one group of tests sharing fixtures, add a contract test for a failing endpoint, centralize one duplicated rule within a small scope, automate one repeated runbook step, add metrics to pinpoint the cause before optimizing, or use a feature flag/canary for toggleable changes.

### 14.1. Experiment Scope

An experiment should bound:

- Specific module or test group.
- User/traffic volume if rolled out.
- Observation duration.
- Success criteria.
- Stop or rollback conditions.
- Owner responsible for monitoring.

If an experiment is irreversible, verify backups, migrations, and recovery plans before starting.

## 15. Continuous Improvement Loop: Observe, Try, Measure, and Learn

A simple loop can be represented as:

~~~text
Observe work and data
          |
          v
Describe problem with evidence
          |
          v
Identify cause to test
          |
          v
Prioritize and choose small intervention
          |
          v
Execute within controlled scope
          |
          v
Measure results and guardrails
          |
          v
Keep / adjust / revert
          |
          v
Update knowledge and keep observing
~~~

This applies PDCA thinking:

- **Plan:** define problem, baseline, hypothesis, and criteria.
- **Do:** test the change within an appropriate scope.
- **Check:** compare data and verify guardrails.
- **Act:** standardize the change, adjust, or revert.

Continuous improvement does not mean always changing code. Sometimes the best outcome is adding metrics, clarifying ownership, updating a runbook, or deciding not to invest in a low-impact issue.

## 16. Worked Example: Slow Java CI and Test Reruns

Suppose a team develops a Java application and notices PRs often wait a long time to know whether they can merge.

**The numbers below are hypothetical for instructional purposes**, not real measurements from an actual repository.

### 16.1. Scenario and Baseline

Over 30 days, the team observes:

| Metric | Illustrative value |
| --- | ---: |
| Completed PRs in period | 40 |
| Median initial CI time | 18 minutes |
| PRs with at least one rerun due to flaky tests | 8 |
| Average rerun duration | 18 minutes |
| Average investigation time per flaky failure | 6 minutes |
| Required integration tests | Entire suite |

From the hypothetical data:

- Initial CI runs: 40 × 18 = 720 runner minutes, or 12 runner hours.
- Reruns: 8 × 18 = 144 runner minutes, or 2.4 runner hours.
- Manual investigation: 8 × 6 = 48 minutes of human effort, assuming each event actually takes the full 6 minutes.

These three numbers measure **three different types of cost**. 14.4 runner hours is not 14.4 labor hours. Nor do the 48 investigation minutes capture all effects of context switching or review delays.

### 16.2. What Needs Verification

The team should not jump to "sequential integration tests are the sole cause." Analyze:

- Queue, setup, and execution time of each job.
- Which tests fail on rerun without code changes.
- Whether tests share databases, ports, files, or mutable data.
- Whether unit tests wait on an integration environment unnecessarily.
- Which independent jobs can safely run in parallel.
- Which tests are truly required before merge.

### 16.3. Improvement Hypothesis

> "If we separate compile, lint, and fast unit tests into a first feedback path, while isolating data for flaky integration tests, authors will receive early signals sooner and the team will reduce reruns caused by test collisions. All mandatory integration tests must still complete before merge."

Planned interventions:

1. Move compile, format checks, and fast unit tests to the front of the pipeline.
2. Run static analysis in parallel if it does not depend on unbuilt artifacts.
3. Fix fixture/database isolation for tests confirmed to collide.
4. Keep the full integration suite as a mandatory pre-merge gate.
5. Record per-stage durations and rerun reasons.
6. Do not bulk-quarantine tests merely to turn the pipeline green.

### 16.4. Pre-Experiment Evaluation Criteria

Hypothetical criteria can be set:

| Category | Criteria |
| --- | --- |
| Feedback | Median time to first result ≤ 5 minutes on comparable PRs. |
| Stability | Zero reruns from the addressed fixture collision causes in the evaluation sample. |
| Evidence | All mandatory integration tests still complete before merge. |
| Safety | No increase in escaped defects related to tested flows. |
| Cost | Runner time and investigation effort are measured separately. |

These are **experiment targets**, not achieved results. The team must choose an adequate sample size, observe at least one representative work cycle, and adjust if environmental conditions change.

### 16.5. Post-Experiment Evaluation

Suppose results show time to first feedback decreased, while total time until all gates complete stayed unchanged. That can still be valuable because developers catch compile/unit errors earlier. However, do not claim overall PR cycle time dropped if merge time did not change.

If reruns remain high, continue investigating flaky tests. If running tests in parallel increases database collisions, isolate environments or tune parallelism. **An experiment with unexpected results still yields knowledge if hypotheses and data are clearly recorded.**

## 17. Another Example: Duplicated Business Rule

Suppose a shipping-fee policy is implemented separately in checkout, quoting, and order import.

A free-shipping threshold update only modifies checkout. Quoting still uses the old threshold, causing the same order to display two different fees.

### 17.1. Problem Statement

> "During a free-shipping threshold update, the team updated checkout but missed quoting. Both flows return different results for the same customer tier and order total. Related PRs show the rule is defined in three places; we need to confirm these flows share the same contract before centralizing the policy."

### 17.2. Evidence to Collect

- Tests or data reproducing the same input across both flows.
- The PR that changed one copy and missed the other.
- Business contract confirming the flows must stay consistent.
- Change history showing whether duplication issues recurred or happened once.
- Estimate of remediation scope and change risk.

### 17.3. Do Not Jump Straight to a Generic Solution

If all three flows share the same policy, a shared component can reduce divergence risk. However, if order import must preserve historical values for auditing while checkout calculates against the current policy, separate responsibilities before merging.

The real cost here is **observed behavioral divergence and extra remediation effort**. Centralizing the rule is an improvement hypothesis to verify with tests and a follow-up change.

## 18. Choosing Appropriate Metrics and Avoiding Metric Gaming

A useful metric must tie to the question you need to answer.

| Goal | Usable metrics | What to avoid |
| --- | --- | --- |
| Reduce CI time | p50/p90 feedback, runner time, queue time. | Measuring execution time only. |
| Reduce rework | Follow-up fix PRs by cause, rework time. | Counting every extra commit as a quality defect. |
| Reduce production defects | Error rate per request or transaction, incidents by severity. | Counting tickets without a denominator. |
| Improve changeability | Places edited per rule change, change lead time by work type. | Using file count as the sole measure. |
| Improve tests | Flake rate, rerun rate, defects caught by tests. | Inflating coverage with meaningless assertions. |
| Improve operations | Recovery time, manual steps, actionable alerts. | Reducing alerts by disabling important warnings. |
| Reduce key-person dependency | People capable of critical tasks, drill outcomes. | Counting file owners without verifying capability. |

### 18.1. Use Denominators and Segmentation

For instance, "8 PRs had to rerun" must sit beside total PR count. If next month has 80 PRs and 10 reruns, the absolute count rises while the rate may drop.

Similarly, segment latency by endpoint, payload size, or user type when groups behave differently. One system-wide average can hide a severely affected segment.

### 18.2. Do Not Turn Metrics into Misaligned Targets

If a team is evaluated solely on closed PR counts, they may split PRs artificially small or skip tests. If solely on coverage, they may write weak assertions. If solely on pipeline duration, they may drop critical gates.

Metrics should be **signals supporting learning**, paired with quality criteria and qualitative assessment.

## 19. Collaborating When Identifying Quality Problems

A quality problem often crosses multiple roles:

- Developers understand structure and change history.
- QA understands reproduction and behavioral scope.
- Product/Business confirms expected rules and impact.
- SRE/Operations understands stability and operational cost.
- Security assesses trust boundaries and risk levels.
- Support surfaces issues users actually encounter.

Not every role needs to join every issue. Invite the right people to confirm parts of the contract or data that the engineering team cannot decide alone.

### 19.1. Focus on the System, Not Blaming Individuals

Instead of "developer A made a mistake," describe where the rule lived, why reviews or tests missed it, whether requirements were clear, whether the workflow made omission easy, and whether the practitioner had the necessary information and permissions.

This approach does not erase individual responsibility. It helps the team find systemic conditions that can be improved so mistakes recur less often.

### 19.2. Share Evidence and Certainty Level

When putting a problem into the backlog, clearly state what is confirmed, what is still a hypothesis, who can verify next, and when a decision is needed. Avoid turning a single chart or review remark into an unverified conclusion.

## 20. Quality Problem Record Template

You can use the following short template in an issue or improvement session:

~~~markdown
# [Quality problem] <Impact summary>

## Situation
When <task / condition>, <user or team> must <friction>.

## Behavior or Current State
- Actual result:
- Expected result:
- Scope / version / environment:

## Cost or Risk
- Already incurred:
- Frequency and timeframe:
- Measurement unit:
- Projected risk (if any):

## Evidence
- PR / commit / test:
- Incident / issue:
- Metric / trace / dashboard:
- Practitioner feedback:

## Causes
- Verified:
- Hypotheses:
- Unknowns:

## Priority
- Impact:
- Scope:
- Certainty:
- Cost and risk of fixing:

## Experiment Direction
- Small change:
- Metric / behavior to improve:
- Guardrail:
- Evaluation timeframe / sample:
- Stop or rollback condition:

## Ownership
- Verifier / team:
- Implementer / team:
- Review date:
~~~

### 20.1. Short Filled Example

| Field | Illustrative content |
| --- | --- |
| Situation | Java PRs wait a long time before receiving initial check results. |
| Current state | CI runs unit and integration tests sequentially. |
| Cost | p50 18 minutes in a hypothetical 30-day sample. |
| Evidence | CI job timings and 8 rerun PRs in the same hypothetical period. |
| Verified cause | Insufficient; need to analyze tests and job dependencies. |
| Hypothesis | Move fast checks first and isolate flaky fixtures. |
| Guardrail | Mandatory integration tests still run before merge. |
| Evaluation | Compare p50/p90, rerun rate, and escaped defects. |

This is an example of filling out the template, not measurements from a real project.

## 21. Common Mistakes When Identifying Problems

### 21.1. Putting the Solution in the Problem Title

"Need to migrate to microservices" is a proposed solution, not a problem statement. Record the hindered work and its causing mechanism first.

### 21.2. Using Metrics Without Context

"Pipeline takes 20 minutes" requires knowing start-to-end boundaries, p50 vs. p90, whether queue time is included, and which PR types are measured.

### 21.3. Counting Wait Time as Labor Hours

Calendar time can stretch without being entirely human effort. Separate queue, execution, active diagnosis, and rework.

### 21.4. Treating Correlation as Causation

Latency rising after a deploy does not automatically prove that commit caused it. Compare traces, configuration, load, and concurrent changes.

### 21.5. Looking Only at Defects That Already Happened

A security or data-loss risk may need action before an incident occurs. Record scenario, conditions, and certainty level separately.

### 21.6. Prioritizing by Visibility

A prominent red warning may have less impact than a hard-to-reproduce bug affecting critical data. Weigh consequences and scope.

### 21.7. Measuring Too Much Without Making Decisions

A dashboard with hundreds of metrics does not create improvement on its own. Pick one primary question, a few relevant indicators, and an owner accountable for action.

### 21.8. Failing to Revisit Hypotheses

If new data disproves the initial cause, update or close the issue. Do not keep an invalid issue open just because time was spent investigating it.

## 22. Self-Assessment Exercises

### Scenario A: High-Complexity Class

A class has high cognitive complexity, yet has not changed in six months, has zero bugs, and has good tests.

**Question:** Is there enough evidence to prioritize refactoring?

**Hint:** Not yet. Complexity is a signal. Look for actual change scenarios, review difficulty, comprehension time, or concrete risks. You can note it for monitoring rather than creating urgent work.

### Scenario B: Slow Pipeline

CI takes 25 minutes, of which 18 minutes is waiting for a runner. Actual test execution takes only 7 minutes.

**Question:** Will optimizing tests address the real problem?

**Hint:** Not necessarily. Inspect runner capacity, queueing, load history, and job distribution. Changing tests may not improve most of the feedback delay.

### Scenario C: One-Time Bug

A customer reports an incorrect fee, but the team cannot reproduce it yet. There was a recent policy change and many varying configuration factors.

**Question:** Can we record the new commit as the cause?

**Hint:** Not yet. Record the event, anonymized data, version, and hypotheses; check configuration, data paths, and tests. Separate confirmed incident facts from unproven causes.

### Scenario D: Repeated Omissions of the Same Rule

Three consecutive PRs required follow-up fixes because only one of two places holding a policy was updated.

**Question:** What data should be collected and what hypothesis is worth testing?

**Hint:** PR links, number of rule copies, follow-up fix count, actual rework time, and the contract between both locations. The hypothesis may be that the same decision is duplicated; verify before centralizing logic.

### Scenario E: Risk Without an Incident Yet

A singleton service holds request data in a mutable field. No data leak has been reported, yet multiple requests can run concurrently.

**Question:** Can this be considered a quality problem?

**Hint:** Yes, you can record it as a risk if the mechanism and concurrency conditions are identified. Do not describe it as a leak that already occurred. Assess scope and prioritize by data risk.

### Scenario F: Metric Improves After Change

After splitting the pipeline into stages, p50 time to first result drops from 18 to 5 minutes, but the number of integration tests is cut in half.

**Question:** Can we conclude the improvement succeeded?

**Hint:** Not yet. Check whether dropped tests moved to another gate, whether pre-merge evidence remains sufficient, and whether escaped defects changed. Higher speed does not compensate for losing mandatory checks.

## 23. Checklist for Identifying Quality Problems Causing Real Costs

- [ ] The problem is described using a concrete work scenario or behavior.
- [ ] Signal, problem, hypothesized cause, and solution are distinguished.
- [ ] Affected users, teams, or workflows are identified.
- [ ] Expected behavior is grounded in a reliable contract or requirement.
- [ ] Timeframe, scope, frequency, and appropriate denominator are recorded.
- [ ] Measurement units are clear: wait minutes, rework hours, runner time, error rate, or other impact.
- [ ] Incurred cost is separated from projected risk.
- [ ] Incidents, support, hotfixes, and investigation time are not double-counted.
- [ ] Sensitive data is stripped or protected under proper permissions.
- [ ] Baseline includes clear timeframe, sample size, and limitations.
- [ ] Metrics are segmented appropriately rather than relying on a single average.
- [ ] Causes are verified rather than inferred from correlation.
- [ ] Prioritization considers impact, frequency, scope, certainty, and remediation cost.
- [ ] Proposed solution has a hypothesis and evaluation metrics.
- [ ] Guardrails exist to prevent sacrificing other quality aspects to game metrics.
- [ ] Experiment has scope, owner, and stop conditions.
- [ ] Results are compared against a comparable baseline.
- [ ] Conclusions claim only what the evidence supports.
- [ ] Issues are updated or closed when hypotheses are disproved.
- [ ] Gained knowledge is shared in the appropriate project repository/location.

## 24. Conclusion

**Identifying quality problems causing real costs** is the step that helps a team choose the right thing to improve. A metric, warning, or code review comment can point out where to look; prioritization decisions must rest on scenarios, impact, frequency, scope, and evidence.

Distinguish **incurred cost** from **projected risk**, separate waiting time from labor effort, avoid double counting, and do not mistake correlation for causation. Once you understand the mechanism, the team can pick a small change, define success criteria and guardrails, and re-measure before scaling up.

In **CODE_QUALITY_FUNDAMENTALS**, continuous improvement is meaningful when it makes code **more reliable, easier to understand, and easier to change** through evidence-backed adjustments. Instead of starting with "what should we refactor?", start with **"what problem is costing us or our users, and what evidence proves it?"**
