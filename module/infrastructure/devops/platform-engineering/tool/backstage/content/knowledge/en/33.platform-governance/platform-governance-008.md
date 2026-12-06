# Measuring Task Completion Time Instead of Merely Counting Entities

> **Chapter:** Platform Governance  
> **Module:** DEVOPS_BACKSTAGE — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. Practicing plugin development, DevOps tool integration, identity management, and secure portal deployment.

## Objectives

The Software Catalog tells an organization which Components, APIs, Systems, and Resources exist. Entity counts measure catalog coverage, yet they do not prove developers finish their work faster or more easily. A portal can grow by thousands of entities while users still wait on the platform team to grant permissions, fix templates, manually create repositories, or hunt for documentation across multiple systems.

This lesson guides you through building a measurement model centered on **task outcomes and the time from when a user starts until they achieve a usable result**.

Upon completion, learners will be able to:

1. Distinguish entity counts, portal usage, task completion, and real value.
2. Define a task along with start, completion, failure, cancellation, and pause conditions.
3. Measure end-to-end lead time, active time, queue time, wait time, and time-to-first-value.
4. Design an event model linking Backstage actions to outcomes in Git, CI/CD, Kubernetes, and TechDocs.
5. Build funnels, cohorts, and dashboards segmented by task type, team, and complexity.
6. Use medians, p90s, completion rates, and quality guardrails to evaluate experience.
7. Detect missing data, duplicate events, sample bias, Simpson's paradox, and KPI-gaming behaviors.
8. Protect privacy when measuring developer workflows.
9. Turn measurement findings into a backlog to improve templates, catalog, plugins, and platform processes.
10. Evaluate before-and-after changes using appropriate controlled methods.

## 1. Why Entity Counts Are Insufficient to Evaluate a Developer Portal

Entity counts are an inventory and coverage metric. They help answer:
- How many Components are registered?
- How many Systems have owners?
- How many APIs are documented?
- How many repositories have `catalog-info`?
- What percentage of entities carry a TechDocs annotation?

However, entity counts do not answer:
- How long does it take a developer to create a new service?
- Do they have to open tickets for support?
- Do templates finish reliably or fail frequently?
- Do newly generated repositories actually build?
- Do Catalog entities have valid owners?
- Does documentation enable users to self-serve tasks?
- Do tasks succeed on the first attempt or require multiple retries?
- Do users revert to manual processes after trying the portal?

### 1.1. Example of Vanity Metrics

Suppose over one quarter:
- The Catalog grows from 500 to 1,200 Components.
- 300 repositories are automatically ingested.
- The portal logs 2,000 visits.

These numbers look positive, yet fail to prove value:
- 400 Components may lack valid owners.
- 250 entities may be duplicates or inactive.
- 150 template tasks may have failed.
- Developers may still spend 2 days to finish a new service due to permission wait times.
- The 2,000 visits may come from a small group within the platform team.

Therefore, shift from asking "How much data is in the portal?" to "Which jobs do developers finish, how long does it take, and what is the output quality?"

### 1.2. North Star Metric

A useful North Star metric for a Developer Portal can be:

**Percentage of self-service tasks completed to standard within the target duration.**

This metric combines:
- Tasks within portal-supported scope.
- Verified outcomes.
- Minimum quality conditions.
- Completion time.
- Degree of self-service without out-of-band manual intervention.

Do not collapse vastly different task types into one single number. Maintain a portfolio-level North Star alongside per-task-type metrics.

## 2. Defining Tasks and Completion Outcomes

### 2.1. What Is a Task?

A task is a unit of work with:
- An initiating user or group.
- A clear goal.
- A recordable start condition.
- One or more processing steps.
- Verifiable success criteria.
- A final outcome and status.

Example tasks in Backstage:
- Creating a new service from a Software Template.
- Registering a Component in the Software Catalog.
- Finding a service's owner and dependencies.
- Publishing TechDocs for a Component.
- Creating an API definition and linking it to a System.
- Requesting a development environment.
- Setting up a pipeline or connecting a repository to CI/CD.

Not every page view is a task. Page views or clicks help understand navigation, but count a task only when intent and outcomes are defined.

### 2.2. Outcome-Based Task Completion

For the "Create a new service" task, clicking Submit in Scaffolder should not count as complete. Verified completion might require:
1. Scaffolder task succeeds.
2. Repository is published.
3. `catalog-info.yaml` is valid.
4. Component is registered and appears in the catalog.
5. Owner reference resolves.
6. First pipeline succeeds.
7. Minimal documentation is accessible.

Depending on platform maturity, distinguish:
- **Task execution success:** Scaffolder steps finished.
- **Task outcome success:** repository and entity satisfy defined conditions.
- **Time-to-first-value:** the user achieves the first useful action on the new service, e.g., first green pipeline or accessible docs.
- **Operationally ready:** the service also meets production readiness criteria.

Avoid defining completion so broadly that tasks almost never finish, or so narrowly that metrics look good without reflecting value. Each task type needs its own contract.

### 2.3. Task Contract

Document these fields:

| Field | Meaning | Example |
|---|---|---|
| task_type | Type of work | create_service |
| task_version | Version of task definition | v2 |
| start_event | Initiating event | scaffolder.submitted |
| success_event | Successful outcome | service.ready |
| failure_event | Failed outcome | service.creation_failed |
| cancel_event | User cancellation | task.cancelled |
| success_predicate | Verification criteria | repo + catalog + owner + pipeline |
| target_duration | Target completion window | 30 minutes |
| owner | Accountable workflow team | platform-team |
| scope | Environment/scope | staging |
| exclusions | Excluded cases | demo/test automation |

Contracts must be versioned. If completion conditions change, do not mix old and new task versions without noting the boundary.

## 3. Distinguishing Types of Time

A "completion time" metric must define its start point, end point, and waiting intervals.

### 3.1. End-to-End Elapsed Time

Elapsed time is the wall-clock duration from task start until the outcome completes:

\[
T_{elapsed} = t_{completed} - t_{started}
\]

It includes:
- User input time.
- Queue/wait time.
- Automation execution time.
- Waiting for approvals.
- Waiting for dependencies.
- Retry time.
- Time until the user returns to continue.

This is usually the most important metric for developer experience because it reflects how long they actually wait for results.

### 3.2. Active Processing Time

Active time is the sum of intervals where systems or users are actively processing the task as instrumented:

\[
T_{active} = \sum_{i=1}^{n} (t_{step\_end_i} - t_{step\_start_i})
\]

Distinguish:
- Automation execution time.
- Human active time where reasonably measurable.
- Platform operator handling time.
- Wait time.

Never infer human active time from open browser tabs or intervals between two clicks. Those signals are unreliable and risk invading privacy.

### 3.3. Queue Time and External Wait Time

Examples:
- Queue time: task submitted, waiting for a worker.
- Approval wait: waiting for owner/platform approval.
- Provider wait: waiting on Git provider or cloud APIs.
- Build wait: waiting for CI runners.
- Retry/backoff: waiting after transient errors.

\[
T_{elapsed} = T_{active} + T_{queue} + T_{external\_wait} + T_{other}
\]

Decomposition reveals the real bottleneck. If automation runs in 3 minutes while tasks take 6 hours due to approval queues, optimizing template code will barely help.

### 3.4. Time-to-First-Value

Time-to-first-value (TTFV) measures duration until the first useful action after task start.

Example for service creation:
- Task start: developer submits template.
- First value: repository exists and developer can open it.
- Full completion: catalog entity valid, owner accurate, first pipeline passes, and docs accessible.

TTFV and full completion answer different questions. A task may create a repository fast while CI or catalog registration takes hours.

### 3.5. Do Not Strip Wait Times to Make KPIs Look Good

Report both elapsed and active time, never active time alone. Stripping out waiting caused by approvals, external dependencies, or platform queues hides the exact obstacles developers face.

If user-initiated pauses exist:
- Define a pause event.
- Record the pause reason.
- Report full elapsed time.
- Optionally report elapsed excluding user pause if genuinely needed.
- Never automatically classify every period of inactivity as a user pause.

## 4. Event Model for Measuring Task Lifecycles

### 4.1. Events to Record

A foundational event model:

| Event | Meaning |
|---|---|
| task.started | User starts a task |
| task.submitted | Inputs submitted |
| task.queued | Task waiting for worker or approval |
| task.step.started | Step begins |
| task.step.completed | Step finishes |
| task.wait.started | Wait interval begins |
| task.wait.ended | Wait interval ends |
| task.retry | Task or step retried |
| task.paused | Task paused |
| task.resumed | Task resumed |
| task.cancelled | Task cancelled |
| task.failed | Task failed |
| task.completed | Automation finished |
| outcome.verified | Final outcome conditions verified |

Not every event needs to originate in the frontend. Critical outcome events must be verified by the backend or respective source systems.

### 4.2. Sample Event Schema

Example analytics payload with sensitive data removed:

```yaml
event:
  id: evt-01JEXAMPLE
  name: task.completed
  occurred_at: "2026-12-01T02:15:30Z"
  task:
    id: task-7f31
    type: create_service
    definition_version: v2
    status: completed
  actor:
    pseudonymous_id: user-hash-91
    group: platform-consumer-team
  context:
    portal_environment: staging
    template_name: node-service
    template_version: "2.3.0"
    release_id: portal-2026.12.01.1
  correlation:
    scaffolder_task_id: "7f31"
    repository_id: "repo-2841"
    catalog_entity_ref: "component:default/orders-api"
  outcome:
    repository_published: true
    catalog_registered: true
    owner_resolved: true
    first_pipeline_passed: true
    techdocs_available: true
```

IDs and values are dummy data. Never include access tokens, personal emails, repository contents, sensitive branch names, or free-form developer inputs in analytics events.

### 4.3. Correlation IDs

To connect systems, use correlation identifiers:
- Portal task ID.
- Scaffolder task ID.
- Repository ID or policy-compliant normalized repository slug.
- Catalog entity reference.
- CI pipeline run ID.
- TechDocs build ID.
- Release ID.

When a single ID cannot be propagated end-to-end, store mappings in the backend or event pipeline. Avoid using emails or usernames as correlation IDs.

### 4.4. Data Sources

| Source | Data provided | Notes |
|---|---|---|
| Backstage Scaffolder | Task created, status, step execution, duration | Task success does not guarantee outcome completion |
| Software Catalog | Entity ref, owner, kind, lifecycle, processing status | Entity count is inventory; verify freshness/validity |
| Git provider | Repository created, default branch, commits | No need to collect source code contents |
| CI/CD | First build, status, queue/execution duration | Distinguish passing build from properly configured pipeline |
| TechDocs pipeline | Build/publish status and revision | Measures docs artifact availability |
| Identity/Group source | Groups/roles for cohort analysis | Use appropriate group granularity, avoid individual IDs |
| Support/ticket system | Manual support, wait times | Join tickets only with clear policy and correlation |

Backstage provides components like Catalog and Scaffolder, whereas an end-to-end analytics model typically requires instrumentation and integration tailored to your organization's systems. Never assume every task outcome or human wait comes out of the box as a standard metric.

## 5. Building Funnels for Each Task

### 5.1. Service Creation Funnel

A sample funnel:

```mermaid
flowchart TD
    A[Template viewed] --> B[Template submitted]
    B --> C[Scaffolder task started]
    C --> D[Repository published]
    D --> E[Catalog entity registered]
    E --> F[Owner resolved]
    F --> G[First CI pipeline passed]
    G --> H[TechDocs available]
```

Track for each step:
- Tasks entering the step.
- Tasks completing the step.
- Tasks failing/cancelled.
- Time from previous step to current step.
- Conversion rate.
- Drop-off reasons.

Do not force every task type into the same funnel. Finding an owner does not require publishing a repository. Publishing TechDocs does not require creating a service.

### 5.2. Conversion Rate

\[
Conversion_i = \frac{Tasks\ reaching\ step_i}{Tasks\ eligible\ for\ step_i} \times 100\%
\]

The denominator must be tasks eligible to enter that step, not necessarily total page views. If a task was cancelled before reaching the publish step, do not count it as a publish failure.

### 5.3. Completion Rate

\[
Completion\ Rate = \frac{Completed\ tasks}{Eligible\ started\ tasks} \times 100\%
\]

Define handling for:
- User cancellations.
- Platform failures.
- External provider failures.
- Duplicate submissions.
- Abandoned tasks lacking a terminal state.
- Tasks still within the observation window.

Report failures, cancellations, and unresolved/in-progress tasks separately. Never silently drop difficult tasks from the denominator.

### 5.4. Funnels Do Not Replace Cohort Analysis

Funnels show which step loses tasks. Cohorts show which user groups or versions encounter problems:
- Newly onboarded teams.
- New template versions.
- New portal releases.
- Different service types.
- Private vs. public repositories.
- Staging vs. production workflows.
- First-time portal users vs. frequent users.

Never compare cohorts that vary dramatically in complexity without normalizing or explaining differences.

## 6. Time and Quality Metrics to Report

### 6.1. Medians and Percentiles

Completion times typically have skewed distributions: many tasks finish quickly while a few wait a very long time. Means are easily skewed by outliers.

Report:
- p50/median: typical task experience.
- p75: majority of completed tasks.
- p90/p95: distribution tail and slow cases.
- Mean: useful supplement for summing total time or cost.

Example:
- p50 = 12 minutes.
- p90 = 3 hours.
- Mean = 54 minutes.

Reporting only the mean obscures whether most tasks are fast or many are slow. Reporting only the median can hide a group of stuck developers. Inspect both percentiles and distributions.

### 6.2. Completion Within Target

Set targets by task type, e.g.:
- Repository creation and catalog registration within 15 minutes.
- First CI pass within 60 minutes.
- TechDocs published within 10 minutes after merging docs.

These targets are illustrative, not default SLOs. Set them from your organization's baseline and requirements.

\[
OnTime\ Completion = \frac{Completed\ tasks\ within\ target}{Eligible\ completed\ tasks} \times 100\%
\]

Also report tasks still unfinished past the target deadline. Counting only completed tasks lets stuck tasks vanish from the KPI.

### 6.3. First-Pass Success

\[
FirstPass\ Success = \frac{Tasks\ completed\ without\ retry}{Tasks\ started} \times 100\%
\]

Retries may stem from:
- Template bugs.
- Repository name collisions.
- Expired credentials.
- Invalid Catalog entities.
- Unavailable CI runners.
- Developer input errors.

First-pass success reveals whether the experience is predictable or forces repeated attempts.

### 6.4. Rework and Support Dependency

Measure:
- Percentage of tasks requiring platform engineer intervention.
- Support tickets per 100 tasks.
- Task re-run counts.
- Percentage of repositories needing manual metadata fixes after creation.
- Percentage of owner references needing fixes.
- Frequency of manual approvals.
- Platform operator handling time per task.

Self-service does not mean humans are never involved. The goal is reducing repetitive tasks and clarifying where approvals or support are needed.

### 6.5. Quality Guardrails

Faster execution does not mean better quality. Always track:
- Owner resolution rate.
- Catalog entity validity.
- Pipeline first-pass success.
- Security policy compliance.
- Template output conformance.
- TechDocs build success and freshness.
- Rollback or corrective-change rates after service creation.
- Incidents caused by template defaults.

Never optimize lead time by skipping reviews, security scans, ownership validation, or production readiness gates.

## 7. Calculation Example: Creating a New Service

Suppose a cohort starts 100 `create_service` tasks in a month:

| Outcome | Tasks |
|---|---:|
| Repository published | 94 |
| Catalog entity registered | 90 |
| Owner resolved | 86 |
| First CI pass | 78 |
| TechDocs available | 74 |
| Failed | 12 |
| Cancelled | 8 |
| No terminal state yet | 6 |

Total terminal outcomes must be clearly categorized. Out of 100 started tasks, never report the 74 completed tasks as 100% success.

For example:
- Outcomes meeting all 5 contract conditions: 74/100 = 74%.
- 12 failed, 8 cancelled, 6 unresolved.
- Owner resolution rate among catalog-published tasks: 86/90 ≈ 95.6%.
- First CI pass rate among tasks with catalog entities: 78/90 ≈ 86.7%.

Step-level rates use different denominators. State each denominator explicitly so readers do not make invalid comparisons.

### 7.1. Time Breakdown

Suppose median elapsed time is 52 minutes:

| Interval | Median |
|---|---:|
| Input entry and submission | 4 min |
| Worker queue wait | 6 min |
| Repository creation | 3 min |
| Catalog registration | 2 min |
| Owner validation wait | 18 min |
| CI runner queue and build | 15 min |
| Docs publish and verification | 4 min |
| **Total** | **52 min** |

In this example, waiting for owner validation and CI runners dominates total duration. Optimizing template fetch from 3 minutes to 1 minute yields minimal impact. The platform team should prioritize:
- Automated owner/group sync.
- Removing unnecessary approvals while preserving guardrails.
- Increasing runner capacity.
- Displaying queue state and ETAs to developers.

### 7.2. Before-and-After Comparison

| Metric | Before improvement | After improvement |
|---|---:|---:|
| p50 elapsed | 52 min | 24 min |
| p90 elapsed | 5.2 hrs | 1.4 hrs |
| Completion rate | 74% | 91% |
| First-pass success | 68% | 88% |
| Owner resolution | 95.6% | 99% |
| Manual support / 100 tasks | 31 | 12 |

Figures are hypothetical for illustration. Never attribute improvements solely to the portal without controlling for concurrent changes such as runner capacity, staffing, traffic mix, or task definitions.

## 8. Designing Dashboards for Platform Governance

An effective dashboard should include multiple layers.

### 8.1. Portfolio Overview

- Tasks started and completed by task type.
- Completion rate.
- p50/p90 elapsed time.
- On-time completion.
- First-pass success.
- Manual support rate.
- Quality guardrail status.
- Overdue unresolved tasks.

Place entity counts in a separate inventory/coverage section, never substituting them for outcomes.

### 8.2. Task Detail

For each task type, display:
- Funnel.
- Per-stage duration.
- p50/p90 by stage.
- Failure/cancellation reasons.
- Retry counts.
- Queue/approval/external waits.
- Template/version.
- Outcome validation.

### 8.3. Cohort Comparison

Allow filtering by:
- Team or organizational unit.
- Task type.
- Template version.
- Portal release.
- Time period.
- Environment.
- New vs. returning users if justified and privacy-approved.

Never show individual names or individual leaderboards. Use team-level aggregations with minimum sample thresholds to prevent re-identification.

### 8.4. Dashboard Mockup

```text
PLATFORM SELF-SERVICE — MONTHLY

Task type: create_service
Started: 100
Outcome completed: 74
Completion rate: 74%
Median elapsed: 52m
p90 elapsed: 5h 12m
First-pass success: 68%
Manual support: 31 / 100 tasks

Funnel:
Submitted 100
Repository published 94
Catalog registered 90
Owner resolved 86
First CI passed 78
TechDocs available 74

Longest median stage:
Owner validation — 18m
CI queue + build — 15m

Quality:
Owner valid: 95.6%
Security checks passed: 100%
TechDocs build passed: 96%
```

Dashboards should allow authorized roles to drill down into pseudonymized task IDs or correlation IDs. Never expose secrets or raw user inputs.

## 9. Designing Instrumentation in Backstage

### 9.1. Scaffolder Task Lifecycle

Scaffolder tracks task execution and step status. Use task IDs, task statuses, and step metadata to compute:
- Queue-to-start duration.
- Step execution duration.
- Retries/failures.
- Completed/failed/cancelled counts.

However, task execution completion does not guarantee the service is ready. Correlate additional events from Git providers, Catalog, CI, and TechDocs to verify outcomes.

For your running Backstage version:
- Check supported APIs/task stores.
- Use appropriate backend extensions or instrumentation.
- Avoid querying internal database tables directly with unsupported schema dependencies.
- Avoid relying on log text parsing as the sole source of truth when stable events/APIs exist.

### 9.2. Catalog Outcomes

When a template registers a Component:
- Confirm the entity reference.
- Verify the owner reference resolves.
- Check entity processing/validation results.
- Verify repository and TechDocs annotations.
- Record the timestamp when catalog outcome conditions are met.

An entity existing in the catalog with an invalid owner should not count as a completed task if the contract requires a valid owner.

### 9.3. CI/CD Outcomes

Link pipeline runs to tasks/repositories:
- Commit or initial branch.
- Pipeline start/completion.
- Queue duration.
- Build/test/deploy results.
- First successful run timestamp.

If a repository had pre-existing CI or uses a different pipeline, record eligibility explicitly. Never treat the absence of a CI event as a pass.

### 9.4. TechDocs Outcomes

Measure:
- Docs build submitted.
- Build started/completed.
- Publish success/failure.
- Artifact revision.
- First successful read/availability check if needed.

Never use standalone page views as proof of helpful docs. Page views are only an adoption signal; outcomes should rely on build/publish and accessibility on the right entity.

### 9.5. OpenTelemetry and Correlation

When using OpenTelemetry:
- Create traces for tasks or key stages.
- Attach non-PII task IDs/correlation IDs.
- Record spans for external provider calls and stage boundaries.
- Use metric histograms for durations.
- Use counters for task outcomes.
- Never place user IDs, full repository URLs, or free-form inputs into high-cardinality metric labels.

Metric labels should use bounded value sets such as `task_type`, `task_version`, `outcome`, `environment`, and `stage`. Task-specific IDs belong in logs and traces, not time-series metric labels.

## 10. Data Quality and Measurement Accuracy

### 10.1. Missing Start/End Events

If the start event is lost, elapsed time cannot be computed. If the end event is lost, the task may still be running or may have finished with a dropped event.

Rules:
- Never replace a missing timestamp with the current time.
- Distinguish `in-progress` from `unresolved`.
- Run reconciliation jobs against source-of-truth systems.
- Surface event ingestion delays explicitly.
- Exclude unfinished tasks from completion percentiles while retaining them in unresolved counts.
- Never exclude failed tasks from the completion denominator.

### 10.2. Duplicate and Out-of-Order Events

Events can be resent or arrive out of order. Ensure:
- Unique event IDs.
- Idempotent ingestion.
- Task IDs and sequence/stage identities.
- Both event timestamps (`occurred_at`) and ingestion timestamps.
- Rules for event replay handling.
- Never count the same completed task multiple times.

### 10.3. Censoring and In-Flight Tasks

If a task starts near the end of a reporting period, its completion time is not yet known. Do not insert an assumed duration into completed-task percentiles.

Report:
- Completed cohort.
- In-progress count.
- Overdue/unresolved count.
- Failed/cancelled count.
- Observation window and cutoff time.

Survival analysis can estimate completion probabilities over time when a cohort contains many in-flight tasks. Avoid complex statistics if basic dashboards already answer operational questions.

### 10.4. Outliers

A task taking 4 days might reflect:
- Automation bugs.
- Approval queues.
- Developer PTO.
- Provider outages.
- Abandoned tasks.
- Genuinely complex workflows.

Never silently strip outliers. Preserve complete data, classify root causes, and display percentiles/segments. If valid exclusion rules exist, publish them upfront and report excluded counts.

### 10.5. Sample Adequacy

Do not conclude a new template is better from its first few runs. Record:
- Task count per cohort.
- Observation duration.
- Distribution of task types.
- Missing event rate.
- Confidence/uncertainty levels.
- Concurrent changes.

Display warnings for small samples and avoid ranking teams or templates based on a handful of observations.

## 11. Fairness When Comparing Teams and Tasks

### 11.1. Comparing Like-for-Like Work

Team A may create simple stateless services; Team B creates services requiring databases, network policies, and compliance reviews. Comparing raw total elapsed times can be unfair.

Improvements:
- Segment by task type and complexity.
- Record optional standardized complexity attributes.
- Compare identical template versions or adjust for version differences.
- Report both portfolio totals and per-cohort breakdowns.
- Never publish individual rankings.

### 11.2. Simpson's Paradox

A group may appear slower overall because it handles more complex tasks, even if it completes each task category faster.

Example:

| Cohort | Simple task p50 | Complex task p50 | Mix |
|---|---:|---:|---|
| Team A | 20 min | 90 min | 90% simple |
| Team B | 18 min | 80 min | 20% simple |

Comparing only overall elapsed time makes Team B look slower because it handles far more complex tasks. Compare across strata and publish task mixes.

### 11.3. Avoiding Perverse KPI Incentives

Rewarding speed alone leads to:
- Developers picking trivial tasks.
- Platform teams skipping security steps.
- Loosened owner validation.
- Tasks closed early despite unusable outputs.
- Difficult support cases excluded from statistics.

Pair time metrics with quality, security, first-pass success, support rates, and developer feedback. Never use these KPIs to measure individual productivity.

## 12. Privacy and Analytics Data Governance

A Developer Portal can record tool usage behavior. Collect only data required to improve the platform.

Principles:
- Publish the purpose and types of events collected.
- Prefer aggregations and pseudonymous identifiers.
- Never collect code contents, tokens, secrets, free-form prompts/inputs, or unnecessary personal data.
- Restrict access to event-level data.
- Set retention periods.
- Audit data queries and exports.
- Use team-level aggregations only when samples are large enough to prevent re-identification.
- Separate operational telemetry from individual performance reviews.
- Consult privacy/security/legal owners per organizational policy.

Never turn the Developer Portal into an employee surveillance tool. The goal is finding friction in platform workflows, not monitoring individuals.

## 13. Turning Metrics into Governance Decisions

A dashboard creates value only when it drives improvement actions.

### 13.1. Diagnosing Bottlenecks

| Symptom | Possible cause | Action |
|---|---|---|
| High Scaffolder queue time | Low worker capacity | Scale workers, tune concurrency |
| High step execution time | Sequential API calls in template | Parallelize independent steps, cache metadata |
| Repository publish failures | Credential/scope/rate limits | Fix integration and token policies |
| Slow Catalog registration | Provider refresh or processing delays | Inspect providers, ingestion errors |
| Low owner resolution | Missing User/Group metadata | Improve identity sync and owner pickers |
| Low CI first-pass rate | Broken skeleton or default pipeline | Fix template and CI contract |
| Slow TechDocs publish | Build/publisher bottlenecks | Cache dependencies, add workers, or optimize docs |
| High manual support | Confusing flow or missing guardrails | Improve UX, validation, and guidance |
| High p90 with good p50 | A subset of tasks getting stuck | Analyze failure/approval/provider cohorts |

### 13.2. Prioritizing Improvements

Score each issue by:
- Number of impacted tasks.
- Extra time lost.
- Failure/retry rates.
- Security/quality risks.
- Remediation cost.
- Reusability of the fix across teams.

A template bug affecting 70% of tasks normally outranks a minor UI quirk appearing in a tiny cohort.

### 13.3. Governance Review

In monthly reviews:
1. Inspect completion rates and p50/p90 by task type.
2. Inspect unresolved/overdue tasks and failure reasons.
3. Review quality/security guardrails.
4. Identify the biggest bottleneck.
5. Select one or two improvements with owners.
6. Set baselines and targets before rollout.
7. Re-evaluate using a fresh cohort.
8. Log decisions and follow-ups.

Do not simply report "entities grew by 20%." Report how many tasks finished, how much time was saved, whether quality held steady, and which teams still need help.

## 14. Evaluating Before-and-After Improvement Impact

### 14.1. Baseline

Before modifying a template or workflow:
- Lock task definitions and success predicates.
- Lock event schemas and queries.
- Collect an adequate observation window.
- Record task mix and sample size.
- Record portal/template/config revisions.
- Note concurrent changes.

### 14.2. Post-Change Measurement

After the change:
- Keep the same task definition wherever possible.
- If the contract changed, version it and do not mix datasets.
- Use an equivalent observation window or explain differences.
- Compare task mixes.
- Monitor quality guardrails.
- Check for incidents/provider outages during the window.

### 14.3. Controls or Phased Rollouts

When feasible:
- Roll out the new template to one cohort first.
- Keep a comparable cohort on the previous template during evaluation.
- Assign groups using pre-defined criteria.
- Avoid exposing the same group to both versions for the same task.
- Record contamination and exposure.
- Expand only after sufficient evidence.

When a control group is infeasible, use interrupted time series or before/after comparisons with explicit limitations. Never claim causality from two raw before/after numbers alone.

### 14.4. Non-Negotiable Guardrails

An improvement counts as successful only if:
- Duration decreases.
- Completion rate does not degrade.
- First-pass success does not drop.
- Owner/data validity holds steady or improves.
- Security policies remain satisfied.
- Support/rework does not spike abnormally.
- Developer feedback does not show degraded experience for specific groups.

## 15. Step-by-Step Measurement Implementation Plan

### Step 1 — Select Priority Tasks

Start with one or two high-volume, high-friction tasks such as `create_service` and `publish_techdocs`. Do not instrument every click at once.

### Step 2 — Write Task Contracts

Define start, end, success predicate, failure, cancellation, pause, and target duration.

### Step 3 — Design Event Schemas

Include event ID, task ID, task type, version, timestamp, stage, outcome, correlation IDs, and pseudonymous actor/group fields.

### Step 4 — Designate Sources of Truth

Specify which events come from Backstage, Git providers, CI/CD, Catalog, and TechDocs. Document which events are verified by source systems.

### Step 5 — Instrument and Test

Verify:
- Events emit once or ingestion is idempotent.
- Start/end timestamps are valid.
- Correlation IDs join cleanly.
- Missing/duplicate/out-of-order events are detected.
- Secrets/PII never appear.

### Step 6 — Build Metrics and Dashboards

Create completion rates, p50/p90, on-time completion, first-pass success, support rates, and quality guardrails. Display sample counts, observation windows, and data completeness.

### Step 7 — Establish Baselines and Targets

Use real data; never set targets merely to make dashboards green. Align targets with service owners and platform consumers.

### Step 8 — Review and Improve

Pick the biggest bottleneck, assign an owner, set a deadline, re-measure, and record the decision.

## 16. Sample SQL/Pseudocode for Task Duration

Example normalized event data in a `task_events` table. Adjust syntax for your data warehouse:

```sql
WITH task_bounds AS (
  SELECT
    task_id,
    task_type,
    MIN(CASE WHEN event_name = 'task.started'
             THEN occurred_at END) AS started_at,
    MIN(CASE WHEN event_name = 'outcome.verified'
             THEN occurred_at END) AS completed_at
  FROM task_events
  WHERE occurred_at >= TIMESTAMP '2026-11-01 00:00:00'
  GROUP BY task_id, task_type
)
SELECT
  task_type,
  COUNT(*) AS observed_tasks,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (completed_at - started_at))
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (completed_at - started_at))
  ) AS p90_seconds
FROM task_bounds
WHERE started_at IS NOT NULL
  AND completed_at IS NOT NULL
  AND completed_at >= started_at
GROUP BY task_type;
```

This illustrative query includes only tasks with both a start and verified completion. Report tasks missing starts/ends, failed, cancelled, in-progress, and overdue separately. In a production warehouse, explicitly handle task versions, duplicate events, cutoff times, timezones, and observation windows.

Status classification pseudocode:

```text
if start_event_missing:
    status = "UNRESOLVED_START"
elif terminal_failure_event_exists:
    status = "FAILED"
elif cancellation_event_exists:
    status = "CANCELLED"
elif outcome_verified:
    status = "COMPLETED"
else:
    status = "IN_PROGRESS_OR_OVERDUE"
```

Never conclude a task succeeded simply because no failure event was logged.

## 17. KPI Quality Checklist

Before publishing a metric, confirm:

- [ ] Task type and version are defined.
- [ ] Start event is meaningful and consistent.
- [ ] Success predicate is verifiable.
- [ ] Failures, cancellations, pauses, and unresolved states are separated.
- [ ] Elapsed time includes wait intervals needed to reflect user experience.
- [ ] Active time is tracked separately and does not replace elapsed time.
- [ ] Events carry unique IDs and ingestion is idempotent.
- [ ] Missing start/end events and late events are monitored.
- [ ] Percentiles include sample counts and observation windows.
- [ ] Task complexity and cohorts are accounted for.
- [ ] Quality/security guardrails accompany time metrics.
- [ ] Dashboards never rank individuals.
- [ ] Pseudonymization, retention, and access policies are approved.
- [ ] Changes to task definitions are versioned.
- [ ] Before/after conclusions do not overstate causality.

## 18. Common Mistakes

1. **Counting entities alone.** Inventory grows without proving developers finish tasks; measure task outcomes.
2. **Treating Scaffolder completion as service-ready.** Automation finished, yet the repository, owner, or CI may remain unusable; verify outcomes in source systems.
3. **Measuring only active execution.** Ignoring queues and approvals hides real user delays; report elapsed time with decompositions.
4. **Failing to define start/end.** Each dashboard computes differently; use versioned task contracts.
5. **Dropping failed tasks from denominators.** Completion rates appear inflated; report failures/cancellations/unresolved separately.
6. **Using only the mean.** Outliers distort averages; report medians and p90/p95.
7. **Using only the median.** Stuck tasks disappear; monitor tails and overdue tasks.
8. **Lumping all task types together.** Complex tasks skew metrics unfairly; segment by task type.
9. **Comparing teams with different task mixes.** Leads to false conclusions; stratify by complexity/cohort.
10. **Treating page views as outcomes.** Visits do not prove task completion; link to real outcomes.
11. **Missing correlation IDs.** Cannot link repositories/CI/docs back to tasks; design ID mappings.
12. **Ignoring duplicate events.** Tasks get double-counted; enforce event IDs and idempotent ingestion.
13. **Using ingestion timestamps instead of `occurred_at`.** Network delays skew durations; store both timestamps.
14. **Automatically stripping outliers.** Worst user experiences vanish; categorize root causes and publish rules.
15. **Optimizing speed by dropping guardrails.** Fast yet unsafe service creation; pair duration with quality/security.
16. **Using duration KPIs to rank individuals.** Encourages avoiding hard tasks and invades privacy; use aggregates to improve the platform.
17. **Unversioned task contracts.** Changing success rules breaks trend comparisons; tag `task_version`.
18. **Claiming causality from simple before/after numbers.** Confounders may drive results; use cohorts/controls or state limitations.
19. **Omitting sample size.** Small counts cause wild swings; always display `n` and observation windows.
20. **Ignoring support dependency.** Self-service on paper still relies on operators; track manual interventions and ticket rates.

## 19. Self-Check Questions

**Question 1.** Why can Component counts in the Software Catalog not represent self-service effectiveness?

*Suggested answer:* Entity counts only reflect inventory. They do not reveal whether tasks finish, how long they take, whether support was required, or whether outputs meet quality bars.

**Question 2.** For a service creation task, why is Scaffolder task completion insufficient?

*Suggested answer:* The repository might not be published properly, the catalog entity may be invalid, the owner may fail to resolve, CI may not have run, or TechDocs may be missing. Define outcomes around usability goals.

**Question 3.** What is the difference between elapsed time and active time?

*Suggested answer:* Elapsed time is total duration from start to outcome, including queues and waits. Active time is total processing time across instrumented stages. Both are useful and neither replaces the other.

**Question 4.** Why report both p50 and p90?

*Suggested answer:* p50 represents the typical task; p90 reveals slow tasks and tail bottlenecks. Mean alone is easily distorted by outliers.

**Question 5.** How do you prevent completion rates from being inflated?

*Suggested answer:* Base the denominator on eligible started tasks, track failures/cancellations/unresolved separately, and never count only completed tasks.

**Question 6.** Why must Backstage tasks correlate with Git, CI, and TechDocs?

*Suggested answer:* The task engine only knows automation step status. Source systems verify that repositories, pipelines, and documentation genuinely achieved outcomes.

**Question 7.** Why should duration KPIs never be used to rank developers?

*Suggested answer:* Task mixes and complexities vary, data raises privacy risks, and speed KPIs incentivize skipping quality. Use aggregations to find platform friction.

**Question 8.** When can you claim a portal improvement made tasks faster?

*Suggested answer:* When task definitions and cohorts are comparable, sample sizes are sufficient, concurrent changes are controlled or disclosed, and quality guardrails do not degrade.

## Conclusion

Developer Portal governance requires measuring what developers accomplish, not merely counting registered entities. Define task contracts, record lifecycle events, connect Backstage with Git, CI/CD, and TechDocs, and track elapsed time, queue/wait times, completion rates, first-pass success, and quality guardrails.

A strong dashboard reveals which tasks complete, how long they take, which step stalls them, and which teams need support. Use p50/p90, sample sizes, cohorts, and data quality checks to avoid misleading conclusions; protect privacy and never turn KPIs into individual leaderboards. Numbers deliver value only when they drive concrete improvements that are re-measured consistently.
