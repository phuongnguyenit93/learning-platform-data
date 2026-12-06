# Managing Feedback and Product Hypotheses Across Improvement Cycles

> **Chapter:** Platform Products  
> **Scope:** Internal Developer Platform (IDP) in Platform Engineering.  
> **Focus:** Building a continuous learning loop from developer feedback to select, validate, and evaluate improvements across service catalogs, software templates, self-service APIs, golden paths, guardrails, and platform operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **feedback**, **signal**, **problem**, **insight**, **hypothesis**, **experiment**, and **product decision**.
2. Design a multi-source feedback intake system without equating one vocal group's opinion with general demand.
3. Reconstruct **Jobs to Be Done** and user journeys from tickets, logs, interviews, and observation instead of immediately building suggested solutions.
4. Write falsifiable hypotheses specifying audience, intervention, mechanism, outcome, measurement window, success threshold, and guardrails.
5. Choose the right test for an IDP capability—from qualitative research, usability tests, prototypes, and pilots to comparative experiments when feasible.
6. Measure self-service completion, work duration, coverage, manual support, cost, and safety together.
7. Separate hypothesis-supporting evidence from mere correlation or weak signals insufficient for causal claims.
8. Operate an improvement cycle with owners, decisions, a learning log, and closed-loop responses back to users.

## 1. An IDP Must Continuously Learn from Its Users

An Internal Developer Platform does not succeed merely by shipping a portal, service catalog, templates, and APIs. Its value is defined by whether developers can **complete jobs independently** with reasonable time, risk, and effort.

Example: a platform team launches a dev/test namespace provisioning API. Monitoring shows 99.9% API availability, yet users keep filing environment tickets. Potential causes include:

- Users do not know the API exists.
- They lack permissions or do not know how to request access.
- The form asks for too many specialized infrastructure parameters.
- Workflows frequently fail when quotas run out, and errors lack remediation steps.
- The API returns success on receipt while resources are not yet READY.
- Supported scope covers only a small fraction of real demand.

Avoid jumping to "we need a prettier dashboard" or "developers need more training." Instead, **gather signals, diagnose causes, formulate hypotheses, and test evidence**.

Core learning loop:

~~~mermaid
flowchart LR
    A["Collect feedback and data"] --> B["Classify, understand JTBD, verify problem"]
    B --> C["Write testable hypothesis"]
    C --> D["Select small intervention / experiment"]
    D --> E["Measure outcomes and guardrails"]
    E --> F["Make decision + log learnings"]
    F --> G["Respond to users"]
    G --> A
~~~

The loop must stay anchored to real product promises: which capabilities are supported, who is eligible, completion criteria, limits, and ops responsibilities. If users complain about production while the IDP supports dev/test only, that feedback signals **scope expansion demand**, not necessarily a bug in current workflows.

### 1.1. Concepts Often Confused

| Concept | Nature | Example |
| --- | --- | --- |
| **Feedback** | What users say or report from experience | "Creating an environment takes way too long" |
| **Signal** | Qualitative/quantitative observation worth examining | 18 similar tickets; rising provisioning p75 |
| **Problem** | Concrete obstacle in a specific job | Dev/test teams wait on manual approval because quotas are confusing |
| **Insight** | Understanding of cause/behavior backed by multiple evidence sources | Users don't realize they can pick a smaller preset to fit quota |
| **Hypothesis** | Testable statement linking a change to an outcome | Showing remaining quota on the form will cut invalid submissions |
| **Experiment** | Scoped intervention with an evidence-collection plan | Trial updated form with dev/test teams for two weeks |
| **Decision** | Action based on results and constraints | Roll out broadly, iterate, test further, or stop |

A strong insight is never "lots of people asked for button X," but "people doing job Y frequently stall at step Z because they lack information Q, forcing them to ask the platform team."

### 1.2. Do Not Confuse "Feedback-Driven" with Building Every Request

Developers understand their pain well, yet do not always see infrastructure causes, security policies, or holistic architectures. They may ask to "grant cluster-admin so we can fix deployments ourselves," when the underlying need is "see rollout progress and roll back fast without waiting for SREs."

The platform team must **respect the user's problem** while vetting solutions against permissions, policies, cost, and operational obligations. Feedback informs product decisions—it is not a development work order.

## 2. Identifying Users and Jobs to Improve

No single experience metric explains every scenario. New application teams hit onboarding friction; teams running many services hit upgrade and deployment friction; SREs need owner traceability, telemetry, and rollback; security teams need consistent policy enforcement.

Before analyzing feedback, capture:

1. **Persona or segment:** New developer, tech lead, ops team, team with specialized workloads?
2. **Jobs to Be Done:** What job are they completing, in what situation?
3. **Observable outcome:** Service running, DB connected, deployment rolled back, or right owner found?
4. **Eligible scope:** Runtime, environment, resource type, permissions, data class, quota?
5. **Current path:** Portal, CLI, API, tickets, scripts, copy-pasting old repos?
6. **Cost and risk:** Wait times, manual touches, policy errors, incidents, orphaned assets?

A JTBD example:

> When starting a new HTTP service in dev, I want to create repo, pipeline, and namespace in a supported configuration without coordinating manually across teams, so I get my first test deployment and know how to check its status.

Anchor feedback data to this job—not just tool names like Terraform or a portal plugin.

### 2.1. Journey Mapping to Place Feedback Accurately

| Stage | User question | Friction signals |
| --- | --- | --- |
| Discover | "Which offering should I pick?" | Zero-result searches, wrong template selected |
| Prepare | "Do I have permissions and quota?" | Denials, asking around |
| Submit | "Which parameters do I need?" | Form abandonment, repeated submissions |
| Wait | "Is my resource ready yet?" | Missing status, hung requests |
| Verify | "Is the app running?" | API accepted yet health checks fail |
| Operate | "Where are logs, owner, runbook?" | Broken links, missing metadata |
| Change / retire | "How do I upgrade or delete resources?" | Filing tickets or building workarounds |

One complaint—"the IDP is slow"—can mask very different bottlenecks. Mapping feedback to journey stages prevents fixing the wrong component.

## 3. Feedback Sources: Listening Across Channels

A strong improvement loop combines **what users say**, **what they actually do**, and **operational states recorded by systems**.

| Source | What it reveals | Limitations |
| --- | --- | --- |
| Interviews on recent runs | Motivations, context, confusing steps | Small sample and recall bias |
| Task observation | Pauses, tool switches, workarounds | Labor-intensive; observer effect |
| Support tickets and chat | Recurring friction, incidents, unmet needs | Skewed toward vocal teams; multi-message duplicates |
| Portal / CLI / API events | Funnels, completion rates, latency, per-step errors | Rarely explains why choices happened |
| CI/CD and provisioning state | Timestamps, results, retries, provider failures | Misses pre-job wait times unless instrumented |
| Service catalog metadata | Missing owners, stale links, template dependents | Accuracy depends on data sources and updates |
| Incident reviews & policy exceptions | Systemic risks, bypasses, exception demand | Rare events; must weigh impact |
| Per-task surveys | Perceived ease, trust, autonomy | Response and phrasing bias |
| Cost & operational data | TCO, ticket load, orphaned assets | Requires proper team and capability attribution |

Combine at least one qualitative and one quantitative source before major investments. API call counts reflect technical activity—never whether users achieved outcomes.

### 3.1. Interviews: Ask About Real Experiences, Avoid Leading Questions

Ask:

- "When did you last provision an environment? Where did you start?"
- "Did you have to wait, retry, or ask someone for help at any step?"
- "How did you tell the workflow succeeded?"
- "If doing it again tomorrow, which path would you take and why?"
- "What alternative methods are you using?"
- "When does the current golden path fail to fit?"

Avoid:

- "Would you like us to build a new dashboard?"
- "Doesn't this plugin save you tons of time?"
- "Should we add AI to the portal?"

Leading questions collect confirmation for pre-baked ideas instead of uncovering real problems.

### 3.2. Quiet Segments Also Need Understanding

Frequent IDP users generate the loudest feedback. Actively seek out:

- Eligible teams that have never tried the IDP.
- Users who started and abandoned flows.
- Teams relying on external scripts or tickets to bypass the platform.
- Teams running workloads outside golden path limits.
- New developers or engineers unfamiliar with infrastructure tooling.

Listening only to happy portal power-users optimizes for experts while neglecting users facing the steepest barriers.

## 4. Designing a Feedback Taxonomy for Analysis

As feedback grows, consistent tagging aggregates signals without stripping context.

A reference taxonomy:

| Dimension | Example values | Why it helps |
| --- | --- | --- |
| **Type** | Bug, how-to, feature request, reliability, exception, docs, security | Routes to right workflow |
| **Job** | Create service, provision resource, deploy, discover owner, debug, retire | Connects feedback to user needs |
| **Step** | Discover, configure, authorize, execute, verify, operate | Pinpoints bottlenecks |
| **Capability** | Service template, self-service API, catalog, guardrails, CI/CD | Identifies technical owner |
| **Cohort** | New/tenured developer, runtime, env, workload type | Reveals segment differences |
| **Impact** | Cosmetic, time-wasting, job-blocking, critical risk | Supports severity triage |
| **Evidence level** | Unverified, corroborated, measured, disproven | Prevents premature certainty |
| **Handling status** | New, triaged, investigating, decided, resolved, closed | Tracks feedback loop |
| **Scope** | Supported, assisted, preview, out-of-scope | Separates bugs from expansion demand |

Avoid inventing dozens of tags nobody fills out. Start with dimensions answering real decisions; expand only when concrete analytical questions demand it.

### 4.1. Structured Logging Without Losing Original Voice

Illustrative record example:

~~~yaml
apiVersion: platform.example.org/v1
kind: DeveloperFeedback
metadata:
  id: feedback-2026-072
  receivedAt: "2026-11-18"
  source: support-ticket
  relatedRequestId: req-63a
spec:
  userSegment: onboarding-developer
  team: team-orders
  job: provision-dev-environment
  journeyStep: configure
  capability: namespace-self-service
  offeringVersion: "1"
  category: usability
  originalObservation: "Khong biet con bao nhieu quota CPU"
  observedEffect: "Thu lai nhieu lan truoc khi gui ticket"
  evidence:
    - request-status-link
    - sanitized-support-ticket
  eligibility: supported-scope
  evidenceLevel: unverified
  privacyClass: internal
  status: triaged
  owner: platform-product
~~~

This is an **illustrative** schema, not a fixed product standard. Preserve original wording or valid references so analysts do not distort submitter intent. Scrub secrets, tokens, sensitive logs, and unnecessary personal data from descriptions.

### 4.2. Separating Feedback Volume from Unique Problems

One person might report the same bug in chat, a ticket, and an incident. Three records do not prove three affected teams.

Track at minimum:

- Feedback ID preserving source and event.
- **Problem ID** grouping feedback about the same obstacle.
- **Affected team/request/journey** to estimate reach.
- Duplicate flags or linked issue references.
- Confidence level and last-updated date.

Repeated feedback from multiple users remains a strong signal, yet never double-count duplicates in frequency metrics.

## 5. Intake Lifecycle and Closing the Feedback Loop

Treat feedback as an owned product asset, never ephemeral chat messages.

~~~mermaid
flowchart TD
    A["New feedback across channels"] --> B["Log source and classify"]
    B --> C{"Incident / security risk?"}
    C -->|Yes| D["Urgent route: on-call or policy owner"]
    C -->|No| E["Attach job, scope, problem ID"]
    E --> F{"Sufficient context?"}
    F -->|No| G["Request missing info"]
    G --> E
    F -->|Yes| H["Triangulate + discovery"]
    H --> I["Hypothesis / backlog / docs / no action"]
    I --> J["Experiment and decision"]
    D --> K["Outcome and notification"]
    J --> K
    K --> L["Close feedback loop + log learnings"]
~~~

Never route critical incidents into standard product discovery queues. Conversely, never turn template ideas into incidents just because a requester wants faster delivery.

### 5.1. Feedback Status Differs from Roadmap Status

| Feedback status | Meaning |
| --- | --- |
| **Received** | Logged with ID and tracking path |
| **Triaged** | Categorized with next owner assigned |
| **Needs context** | Additional info needed to understand problem |
| **Investigating** | Verifying root cause and impact |
| **Linked to hypothesis** | Tied to an active hypothesis or study |
| **Resolved by guidance/fix** | Solved via docs, config change, or bug fix |
| **Considered for roadmap** | Evaluated for priority; not a delivery commitment |
| **Deferred / declined** | Not funded now, with rationale and alternatives |
| **Closed with outcome** | Submitter can inspect result and linked records |

**Logged does not mean approved**, and **in backlog does not mean dated release**. Closing the loop means giving a clear decision—not necessarily building the originally pitched feature.

### 5.2. Minimum Responsibilities

| Activity | Suggested owner | Output |
| --- | --- | --- |
| Intake, routing, initial reply | Developer Experience / support | Request ID, category, owner |
| Problem analysis, interviews, prioritization | Platform product owner | Problem statement, evidence |
| Telemetry and technical root cause | Capability owner / platform engineer | Error pattern, baseline |
| Security risks and exceptions | Security/policy owner | Mandatory controls and ruling |
| Design/implement changes | Capability-owning team | Experiment, release |
| Track outcomes and guardrails | Product + engineering + SRE as needed | Decision report |
| Update docs/roadmap and reply to submitter | Product / DevEx | Closed loop, links, rationale |

Titles vary by organization. What matters is clear end-to-end accountability for every step.

## 6. From Scattered Feedback to an Evidence-Backed Problem

Feedback saying "namespace provisioning is hard to use" can reflect multiple causes:

- Newcomers cannot locate the offering.
- Users misunderstand existing permissions.
- Default resource presets exceed remaining team quotas.
- The API occasionally throws HTTP 500 instead of clear quota messages.
- Approval waits happen outside measured workflow duration.
- Resources get created without status visibility.

**Decompose the problem** before picking an intervention. Analysis table:

| Signal | Initial causal hypothesis | Next check |
| --- | --- | --- |
| Many tickets asking "where do I get a namespace?" | Poor discoverability | Portal offering-discovery test |
| Frequent QUOTA_EXCEEDED using small preset | Preset and quota mismatch | Analyze available quotas by cohort |
| Many requests stuck PENDING too long | Workflow or dependency stalled | Step event timeline, provider state |
| API succeeds yet app fails to deploy | READY check ignores actual usability | Connectivity/access smoke test |
| Users request cluster-admin | Missing safe path for special tasks | JTBD interviews, find least-privilege option |
| Few tickets yet low adoption | Teams using workarounds | Interview non-users, measure coverage & exposure |

Table causes are **hypotheses**, not proven root causes. Upgrade them to insights only after evidence confirms them.

### 6.1. Problem Statement Template

An effective description:

> For **teams eligible to self-provision dev/test namespaces**, at the **configuration step**, many do not see remaining quotas. They submit over-quota requests and must retry or file tickets. Initial ticket and event data confirm a recurring obstacle; the split between default mismatch and unclear guidance remains unknown.

This names **who**, **where**, **consequence**, **evidence**, and **unknowns**—without presupposing "add an AI wizard."

## 7. Managing a Problem Backlog and Evidence Map

An IDP may receive hundreds of suggestions pointing to only a handful of core problems. Maintain a **problem backlog** separate from or clearly distinguished within the delivery backlog.

| Field | Description |
| --- | --- |
| Problem ID | Stable ID grouping related feedback |
| JTBD / persona | Affected job and user group |
| Scope | Workloads, environments, runtimes, eligible teams |
| Baseline | Frequency, duration, completion, tickets, or risk |
| Evidence | Interviews, logs, events, observations, collection dates |
| Severity / impact | Effect on work and obligations |
| Confidence | Confidence level in current analysis |
| Related hypotheses | Explanations or interventions to test |
| Dependencies | APIs, service catalog, IAM, policies, CI/CD, templates |
| Status / owner | Who is investigating, blockers, next review date |

### 7.1. Evidence Maps Prevent Single-Source Conclusions

Example for the quota problem:

| Evidence | What it supports | What it does not yet prove |
| --- | --- | --- |
| 14/60 eligible provisioning runs denied for quota | Quota errors are common in sample | Why users pick over-quota configs |
| 9 tickets asking about quotas | Some users miss remediation path | Every denied user needs support |
| 5 interviews say "couldn't see remaining quota" | Current UX lacks visibility for this group | Showing quota guarantees higher completion |
| One team sent many retry requests | Retries inflate latency and tickets | Retries represent independent needs |

Never add **14 errors + 9 tickets + 5 interviews** to claim "28 affected users"; multiple rows often trace back to the same journeys.

### 7.2. Confidence Is a Mutable Attribute

Simple qualitative labels:

- **Low:** isolated opinions/assumptions, unknown frequency.
- **Medium:** multiple independent sources point to the same problem, baseline incomplete.
- **High:** defined cohort, measured baseline, reproducible cause or behavior.

Avoid fake precision like 0.873 when no formula exists. Record confidence with rationale and what evidence would change the rating.

## 8. Writing Falsifiable Product Hypotheses

A good hypothesis is a conditional statement where real outcomes **could prove the initial assumption wrong or unsubstantiated**.

Formula:

> **For** [segment/conditions], **if** [intervention], **then** [outcome] will [change magnitude in measurement window], **because** [causal mechanism]. **Success when** [threshold], **provided** [guardrails]; **if unmet**, [decision].

Example:

> For teams eligible for dev/test namespace provisioning, if the form displays remaining quota and suggests compatible presets, self-service completion will rise from a 65% baseline to at least 80% during a four-week pilot, because users avoid over-quota errors. Simultaneously, policy violations do not rise and average resource cost stays within approved budgets.

This is vastly sharper than "Improve Developer Experience with a quota dashboard."

### 8.1. Essential Components

| Component | Example |
| --- | --- |
| **Who** | Teams authorized to self-provision dev/test namespaces |
| **Context** | On offering version 1, within existing quotas |
| **Intervention** | Display remaining quota and suggest valid presets |
| **Mechanism** | Cut denied requests, retries, and support asks |
| **Primary outcome** | Eligible journeys completing without manual help |
| **Baseline** | 65% per defined measurement |
| **Threshold** | At least 80% in pilot, noting sample size |
| **Secondary metrics** | p75 duration, retries, tickets per 100 requests |
| **Guardrails** | No quota/IAM bypass; no rise in orphaned resources |
| **Time / cohort** | Four weeks, comparable pilot teams |
| **Decision rule** | Scale, iterate, or stop based on evidence and confidence |

Example thresholds illustrate hypothesis design, **not universal IDP targets**.

### 8.2. Separating Three Hypothesis Types

1. **Problem hypothesis:** "Provisioning failures stem mainly from users not seeing remaining quotas."
2. **Solution hypothesis:** "Displaying quotas during preset selection reduces over-quota submissions."
3. **Impact hypothesis:** "Cutting quota errors raises completion and shortens time to namespace READY without raising cost/risk."

Each type requires different proof. If the root cause is still unverified, do not bet on a heavy UI—test cheaply with docs or minimal quota display first.

### 8.3. Avoid Hypotheses Written to Always Pass

Weak example:

> If we improve the portal, developer experience will get better.

No audience, intervention, metric, or failure condition. Post-release, any positive anecdote gets spun as success.

Stronger example:

> When new users look for an HTTP template, if the landing page groups options by workload instead of tool name, first-try right-template selection will rise by at least 15 percentage points in a standard usability study without slowing lookup for tenured users.

This can be disproven if users still pick wrong, fail to locate entries, or experienced cohorts slow down.

## 9. Hypothesis Registry: Storing Learnings, Not Just Feature Backlogs

A **hypothesis registry** prevents repeating old debates whenever owners rotate.

Illustrative schema example:

~~~yaml
apiVersion: platform.example.org/v1
kind: ProductHypothesis
metadata:
  id: hyp-quota-visibility-01
  owner: platform-product
  createdAt: "2026-11-20"
spec:
  problemId: problem-namespace-quota-01
  job: provision-dev-environment
  cohort:
    environments: [dev, test]
    eligibility: standard-namespace-offering
  statement: >
    Hien quota va goi y preset se giam request vuot han muc,
    tu do tang ti le self-service completion.
  intervention:
    type: ui-and-api-guidance
    scope: quota-display-and-compatible-presets
  baseline:
    completionRate: 0.65
    measurementWindow: previous-four-weeks
  primaryMetric:
    name: eligible-journey-completion
    target: 0.80
  secondaryMetrics:
    - p75-request-to-ready
    - quota-denials-per-100-journeys
    - support-tickets-per-100-journeys
  guardrails:
    - no-policy-bypass
    - resource-cost-within-approved-budget
    - no-rise-in-orphaned-resources
  experiment:
    design: phased-pilot
    plannedDurationWeeks: 4
  evidenceLevel: medium
  status: proposed
  decisionRule:
    pass: rollout-after-risk-and-operations-review
    fail: revise-or-test-different-cause
~~~

This is a teaching format, not a fixed plugin or PM tool schema. The registry must record **disproven hypotheses** too, as negative findings carry high organizational value.

### 9.1. Linking Entities for Traceability

Link across the chain:

~~~text
Feedback IDs
  -> Problem ID + evidence
  -> Hypothesis ID
  -> Experiment / rollout ID
  -> Metrics + findings
  -> Decision ID
  -> Offering / template / policy version
  -> Follow-up feedback
~~~

When a team asks "Why doesn't the new template auto-increase quotas?", the platform team can inspect the hypothesis, policy, and pilot data rather than relying on memory.

## 10. Defining Measurements Before Experimenting

A hypothesis lacking **event definitions and denominators** yields incomparable numbers.

### 10.1. Measuring End-of-Journey Outcomes

For "provision dev/test namespace," distinguish:

- **Started:** user intentionally starts a request.
- **Eligible:** request falls inside offering scope at start time.
- **Submitted:** valid request submitted.
- **Accepted:** workflow accepted for processing.
- **Ready:** namespace exists, permissions and usability checks pass.
- **Self-served:** user completes without platform staff stepping in.
- **Abandoned:** journey stops without result within defined timeout.
- **Failed:** request terminates with a categorized error.

HTTP 202 Accepted is **not** READY. Never count client network retries as separate demands when a user is still trying to provision one resource.

### 10.2. Denominators to Publish

Suppose 100 environment requests occur in a month:

- 70 match the standard offering.
- 56 of 70 eligible requests complete via self-service.
- 14 eligible requests fail, drop off, or need manual help.
- 30 requests sit outside scope.

Then:

\[
\text{Coverage} = 70/100 = 70\%
\]

\[
\text{Completion within scope} = 56/70 = 80\%
\]

\[
\text{Fully self-served demand} = 56/100 = 56\%
\]

Reporting only 80% hides the 30% unserved demand. Reporting only 56% hides real improvement inside the pilot slice. Report both views and show **coverage** alongside **in-scope quality**.

### 10.3. Measuring Time and Effort Properly

Three distinct quantities:

| Quantity | Definition | Example |
| --- | --- | --- |
| **Elapsed time** | From user need/journey start to usable outcome | 4 hours including waits |
| **Hands-on effort** | Time user or support actually spends operating | 20 minutes configuring/debugging |
| **Machine execution time** | Workflow/engine execution duration | 6 minutes provisioning |

Never convert "one day less waiting" directly into "one labor day saved." Lead time wins matter greatly, yet financial valuation needs its own model without double-counting.

### 10.4. Sample Telemetry

~~~json
{
  "event": "idp_journey_completed",
  "journey": "provision_dev_namespace",
  "offeringVersion": "1",
  "requestId": "req-63a",
  "userCohort": "new-developer",
  "environment": "dev",
  "eligible": true,
  "usedSelfService": true,
  "completedWithoutManualHelp": true,
  "startToReadySeconds": 840,
  "retryCount": 0,
  "failureCategory": null,
  "experimentId": "pilot-quota-visibility"
}
~~~

Production telemetry requires retention, access control, and data-minimization policies. Never log tokens, secrets, sensitive payloads, or unneeded personal info just for product analytics.

## 11. Picking the Smallest Experiment That Answers the Question

Not every hypothesis requires an A/B test or feature build.

| Unknown | Suitable test | Evidence collected |
| --- | --- | --- |
| Do users truly face this problem? | Task interviews, observation, ticket review | JTBD, bottlenecks, rough frequency |
| Why do they take workarounds? | Shadowing and non-user interviews | Causes, trust, constraints |
| Do they understand error messages & fixes? | Usability test or prototype | Comprehension rate, clicks, duration |
| Is the API safe and feasible? | Technical spike, contract test, sandbox pilot | Correctness, authz, retries, cleanup |
| Does the change improve outcomes? | Pilot with baseline; cohort comparison if valid | Completion, p75, tickets, guardrails |
| Does the change hold long-term? | Phased rollout and post-release monitoring | Usage, TCO, incidents, periodic coverage |

### 11.1. Principles for Sizing Experiments

Pick **the smallest scope capable of showing real usage results**:

- One common workload type.
- One defined environment or user group.
- One UI/contract or workflow change.
- Observable status, output verification, rollback path, and support owner.
- Measurable primary outcome and guardrails.
- No need to support every runtime, cloud, and resource immediately.

Keeping tests small never justifies dropping mandatory IAM, policy, audit, or data controls. Never test unvetted workflows on production users or sensitive data without proper approvals and safeguards.

## 12. Experiment Design: Choosing Appropriate Rigor

### 12.1. Usability Tests and Prototypes

If the hypothesis is "users don't understand the difference between Create Service and Provision Resource," a prototype can test:

- Do users pick the right action?
- How long does finding the right offering take?
- Can they explain support limits?
- Do they understand next steps after a policy denial?

A small usability study pinpoints UX flaws clearly, though it cannot prove org-wide impact. Use it to refine designs, then measure post-release.

### 12.2. Cohort or Environment Pilots

For provisioning workflows, trial with eligible dev/test teams while keeping fallback paths or rollback ready. Document in the pilot plan:

- Who enters the cohort and why.
- Start and end dates.
- Exclusion rules.
- Offering/template/policy versions.
- Quota caps and data classification.
- Support and incident handling paths.
- Criteria to scale, stop, or iterate.

### 12.3. Comparative Experiments

With sufficient traffic, equivalent populations, and organizational feasibility, A/B or randomized assignments strengthen causal inference for UI or guidance changes.

In IDPs, however:

- Team counts can be small with uneven experience.
- Teams share tips and workarounds across cohorts (spillover).
- Provisioning errors depend on quotas, cluster load, pipelines, and release cycles.
- You cannot randomly drop security controls for a control group.
- Learning effects make later cohorts faster.

Thus A/B tests are not always practical. Use phased rollouts, matched cohorts, or before–after comparisons noting confounders. Above all, **never claim stronger causality than the design supports**.

### 12.4. Guardrails and Stop Conditions

An intervention that speeds completion by opening policy bypasses is unacceptable.

Example guardrails:

- No increase in effective privileges outside policy.
- No rise in resources missing owners/TTLs.
- No severe increase in provisioning errors or incidents.
- No breach of approved quotas/budgets.
- No secrets or sensitive data leaked to events/logs.
- No sharp UX regression for teams on standard workflows.

Stop conditions must be agreed before the pilot with an empowered owner. Never wait until the end of a window when severe incidents occur.

## 13. Evaluating Results: From Data to Decisions

Every evaluation must answer four sets of questions:

1. **Right users and right job?** Are cohort, scope, window, and version clear?
2. **How did outcomes move?** Baseline, absolute change, and relative change?
3. **Any side effects?** Guardrails, support load, cost, other workloads?
4. **Reliable enough to act?** Sample size, bias, confounders, qualitative evidence?

### 13.1. Before–After Results Example

Suppose the platform team improves quota messaging on a self-service form across two periods:

| Metric | Pre-improvement | Post-pilot |
| --- | ---: | ---: |
| Eligible journeys started | 60 | 50 |
| Completed unaided | 36 | 40 |
| Self-service completion rate | 60% | 80% |
| p75 from start to READY | 9 hours | 2.5 hours |
| Support tickets per 100 journeys | 30 | 12 |
| Resources missing owner | 0 logged | 0 logged |
| Confirmed policy bypasses | 0 | 0 |

Completion improvement:

\[
80\%-60\%=20\ \text{percentage points}
\]

Relative change:

\[
\frac{80\%-60\%}{60\%}\approx33.3\%
\]

Never say "20% improvement" when you mean **20 percentage points**, as the two mean very different things.

**Limitations:** This is a moderate-sample before–after comparison, not a randomized trial. Differences may stem from team skill, workload mix, cluster load, quotas, or support changes during the window. Segment by cohort and inspect telemetry and interviews before attributing all gains to the form.

### 13.2. Control Groups Still Require Caution

Suppose the same period has two cohorts of 40 eligible journeys each:

- Cohort testing new form: 30/40 succeeded = **75%**.
- Cohort staying on old form: 20/40 succeeded = **50%**.
- Observed gap = **25 percentage points**.

Without random assignment or matched workloads, confounders may drive part of the gap. Draw strong causal conclusions only when design, scale, and controls warrant it; otherwise treat the gap as supporting evidence alongside error and UX analysis.

### 13.3. Segment-Level Evaluation

A change might help newcomers while slowing veterans:

| Cohort | Question |
| --- | --- |
| Newly onboarded | Do they find actions and understand policies faster? |
| Frequent users | Were extra steps or duplicate inputs added? |
| Common runtimes | Do templates produce expected outputs? |
| Rare runtimes | Were valid options hidden or hit vague errors? |
| Dev/test | Is provisioning stable? |
| Production / out-of-scope | Do users understand limits and routing? |

Never optimize an overall average that hides severe pain in high-risk or underserved segments.

## 14. Four Decision Outcomes After an Improvement Cycle

| Observed result | Appropriate decision | What to record |
| --- | --- | --- |
| Outcomes meet target, guardrails hold, strong evidence | **Roll out / scale** | New scope, owner, SLO, support, ongoing monitoring |
| Partial outcome gain, clear remaining error steps | **Iterate** | Next hypothesis, concrete tweak, measurement window |
| Insufficient sample or heavy confounders | **Investigate more** | Missing data needed, research cost |
| No outcome gain or unacceptable cost/risk | **Stop / revert / retire** | Rationale, evidence, dependency cleanup, notice |

Disproving a hypothesis is **never wasted failure** if it prevents scaling an ineffective feature. True waste is continuing investment without learning anything.

### 14.1. Decision Rules Must Not Shift After Seeing Numbers

If you targeted at least 80% completion and achieved 67%, do not retroactively lower the bar to 65% and declare victory. Conclude "improved, yet short of target," examine causes, and pick the next move. That builds far stronger credibility.

Do not mechanically reject an intervention for missing one metric narrowly when broader gains are clear; instead document any exception explicitly with evidence, risks, and rationale.

## 15. Short, Disciplined Improvement Cycles

The IDP team must protect live platform reliability while exploring new needs. A sample operating cadence:

| Reference cadence | Activities | Outputs |
| --- | --- | --- |
| **Continuous** | Triage incidents, security risks, blocking bugs | Recovery and risk mitigation by priority |
| **Weekly** | Consolidate feedback, review top friction, contact users for context | Updated problem backlog and owners |
| **Every 2–4 weeks** | Pick hypotheses, run tests, review results | Experiment log, iteration decisions |
| **Monthly** | Review journey metrics, TCO, support load, adoption, scope | Improvement and roadmap priorities |
| **Per product cycle** | Revisit value propositions, support limits, SLOs, offering lifecycles | Expand, merge, deprecate, or maintain |

This cadence is illustrative, not rigid law. Critical incidents never wait for weekly product syncs; experiments touching production require matching safety approvals.

### 15.1. Blending Discovery, Delivery, and Operations

Every cycle mixes five work types:

- **Discovery:** root-cause analysis, interviews, metric design.
- **Experiments:** testing small scoped changes.
- **Delivery:** implementing validated decisions.
- **Operations:** maintaining SLOs, incident response, dependency upgrades.
- **Lifecycle:** migrating or retiring legacy capabilities.

Never rank all work using a single naive "story point value." Security and reliability duties require dedicated prioritization rather than losing out for having low clicks.

### 15.2. Concise Cycle Review Structure

An effective review answers seven questions in order:

1. **What changed?** Baseline, denominators, cohorts, versions.
2. **Which problem hurt most?** Observations and confidence level.
3. **Which hypothesis did we test?** Intervention and window.
4. **Did results meet thresholds?** Primary metric and guardrails.
5. **What remains unknown?** Noise, confounders, conflicting feedback.
6. **What is the decision?** Keep, fix, scale, stop, owner, next review.
7. **Who needs updating?** Feedback submitters, pilot teams, app owners, Security/SRE.

Focus on **decisions and learning**, not dashboard show-and-tell.

## 16. Responding Back to Users: Closing the Learning Loop

Users lose trust if they report problems repeatedly without hearing whether anyone listened, investigated, or decided.

Closing the loop does not mean building every request. A solid reply covers:

- Confirmation of the understood problem and audience.
- Shareable investigation findings or evidence.
- Current decision and rationale.
- What will change, or why it is deferred.
- Workarounds or support channels if available.
- Tracking link and appropriate update schedule.

### 16.1. Example Reply When a Hypothesis Is Supported

> "We tested displaying remaining quotas during preset selection for dev/test teams. In the pilot, self-service completion rose and over-quota errors fell; we continue monitoring by version and user cohort. We are preparing broader rollout once policy checks, support readiness, and docs finish. Thank you to the teams who shared request examples and feedback."

Avoid citing exact figures unless measurement methods and scope are verified.

### 16.2. Example Reply When Deferring Investment

> "The request for production PostgreSQL provisioning has been logged and linked to stateful workload demand. Self-service currently covers dev/test only; production requires clarifying backups, restores, SLOs, on-call ownership, and data controls. We have no committed release date yet, though we continue tracking demand frequency and evaluating conditional support options."

A reply explaining rationale and next paths beats "not on the roadmap."

### 16.3. Publishing Learnings to Roadmap and Docs

When a validated hypothesis ships:

1. Update offering scope and support status.
2. Tag template/API versions and publish release notes.
3. Summarize test outcomes within appropriate scope and confidence bounds.
4. Document behavior changes, limits, and policies.
5. Direct users to updated guides, support, and migrations if needed.
6. Continue post-release outcome tracking to catch regressions.

Passing a pilot does not automatically graduate beta to supported. Verify ownership, operations, SLIs/SLOs, and accountabilities before widening scope.

## 17. Managing Knowledge with a Decision Log

Feedback, hypotheses, and findings often vanish when staff rotate or backlog tools change. A brief **decision log** preserves why choices were made.

~~~yaml
kind: ProductDecision
apiVersion: platform.example.org/v1
metadata:
  id: decision-2026-021
  owner: platform-product
  decidedAt: "2026-12-01"
spec:
  problemId: problem-namespace-quota-01
  hypothesisId: hyp-quota-visibility-01
  intervention: quota-guidance-on-create-form
  experimentId: pilot-quota-visibility
  observedResults:
    baselineCompletion: 0.60
    pilotCompletion: 0.80
    measurementType: before-after
    caveat: "Different cohorts and limited sample"
  guardrails:
    policyBypassObserved: 0
    costReview: passed-for-pilot
  decision: iterate-then-expand
  rationale: >
    Co tin hieu completion cai thien nhung can kiem tra
    lai voi cohort rong va bo sung handling cho quota thay doi.
  alternatives:
    - quota-increase-for-all
    - mandatory-training
  nextSteps:
    - add-quota-freshness-warning
    - test-status-error-guidance
    - review-support-capacity
  nextReview: monthly-product-review
~~~

This format is optional. What matters is linking **demand – hypothesis – result – decision – owner** and explicitly recording evidence limitations.

### 17.1. Fields You Should Never Omit

- Decision maker, date, and authority scope.
- Problem, target user group, capability version.
- Key evidence and valid sources.
- Alternatives considered.
- Assumptions and measurement limitations.
- Outcomes, guardrails, operational costs.
- Decision and next steps.
- Conditions triggering review or reversal.

You do not need a heavy document management system; short linked records in an issue tracker or docs repo work fine.

## 18. Synthesis Case: Improving the HTTP Service Golden Path

**Hypothetical scenario:** Hai Dang Corp has 18 development teams. The IDP provides a service catalog, two HTTP templates, a dev/test namespace API, and standard build/deploy pipelines. The product goal is enabling teams to self-create and test-deploy their first service without manual tickets.

### 18.1. Gathering Feedback

Over six weeks, the platform team logs:

- Users repeatedly asking "why was my repo created without an environment?"
- Several API-accepted requests stalling at namespace provisioning.
- Docs failing to explain when a service is actually ready.
- Support tickets rarely containing correlation IDs, dragging out debugging.

The team inspects per-step events, observes three new developers, and interviews users who dropped off—resisting any rush to replace the entire workflow engine.

### 18.2. Formulating Three Ordered Hypotheses

| ID | Hypothesis | Small test |
| --- | --- | --- |
| **H1 — Visibility** | Users need per-step status and links to active requests | Status page prototype and usability test |
| **H2 — Error handling** | Unremediable quota/permission errors drive retries and tickets | Surface error codes, quotas, self-fix steps in pilot |
| **H3 — Reliability** | Requests hang because orchestration lacks reconciliation on provider timeouts | Inspect event timelines, test retry/idempotency fixes |

H1 addresses UX, H2 addresses error contracts, and H3 addresses operations. All three contribute to the pain and should never be lumped into "redesign the portal."

### 18.3. Designing One Improvement Slice

The team decides to:

- Keep existing Git provider, IaC, and CI/CD.
- Add request ID lookup across portal and CLI.
- Expose PENDING, PROVISIONING, READY, and FAILED states.
- Return QUOTA_EXCEEDED with guidance to downsize presets or request quota properly.
- Verify final success via usable resource and permission checks.
- Alert on hung requests, add bounded retries and proper cleanup.
- Keep production closed during the pilot.

This intervenes on the **user journey**, not a shopping list of new plugins.

### 18.4. Hypothetical Post-Pilot Evidence

In a prior window, 36 of 60 eligible journeys finished unaided. During the pilot, 40 of 50 eligible journeys succeeded.

| Outcome | Before | Pilot |
| --- | ---: | ---: |
| Self-service completion | 36/60 = 60% | 40/50 = 80% |
| p75 from start to test deploy | 1.5 business days | 4 hours |
| Support tickets / 100 journeys | 35 | 16 |
| Unclassified errors | Frequent | Reduced per audit logs |
| Confirmed IAM/quota violations | 0 | 0 |
| Orphaned resources | 1 | 0 |

These figures are **illustrative only**. Because cohorts and timeframes may differ, data alone does not prove the intervention caused everything. Still, results support controlled expansion **if** ops checks and guardrails pass, while continuing broader cohort measurement.

### 18.5. Decision and User Follow-Up

The team keeps status/correlation IDs, strengthens retry tests, and expands gradually across runtimes. They hold off on production because scope, policies, and on-call readiness remain unvetted.

They report findings back to teams who flagged the issues, update offering guides and release notes, and retain the timeout hypothesis for follow-up review. An improvement loop ends only when **learned, decided, and communicated**—not when code merges.

## 19. Counterexample: Feedback Skewing Prioritization

Suppose an engineering manager repeatedly demands "the IDP needs a dedicated cost dashboard." The platform team spends six weeks building it, yet post-release only a few people ever open it. Meanwhile, teams still lack owners and TTLs on dev resources, making cost attribution impossible.

Had discovery happened first, the real problem might have been:

> "When checking service spend, teams cannot map resources to owners and lack a path to reclaim expired environments."

Standardizing owner labels, syncing inventory to existing billing tools, and providing pre-filtered FinOps links could deliver far more value without building a new tool. That is why **problem and solution hypotheses** must be separated from **feature wishes**.

### 19.1. Low-Usage Signals Do Not Mean Low Importance

Incident recovery, emergency access revocation, or mandatory compliance controls may see rare use. Evaluate them by **consequence, obligation, risk, and accountability**, not click counts or request frequency.

Likewise, critical safety obligations may require immediate execution without waiting for product experiments. Discovery still helps minimize UX friction, yet never delays mitigating severe risk.

## 20. Anti-Patterns in Managing Feedback and Hypotheses

| Anti-pattern | Consequence | Remedy |
| --- | --- | --- |
| Feedback scattered in chat without IDs | Lost items, duplicates, users left in dark | Intake door, problem ID, owner, status |
| Loudest requester goes first | Backlog skewed by politics | JTBD, evidence, reach, severity, TCO |
| Treating pitched solutions as proven causes | Building the wrong thing | Separate problem from solution hypotheses |
| Interviewing only happy active users | Misses non-users and dropouts | Proactively interview diverse cohorts |
| Counting tickets without deduplication | Inflated demand frequency | Link shared problems and journeys |
| Hypotheses without thresholds or guardrails | Unfalsifiable, indecisive tests | Baseline, criteria, window, stop rules |
| Measuring only API HTTP success | Blind to unusable user outcomes | Measure READY and end-of-journey results |
| Picking metrics after seeing results | Rationalizing weak features | Lock primary metric & decision rule pre-pilot |
| Claiming strict causality from before–after | Ignores cohort & system shifts | Note confounders; validate further as needed |
| Ignoring security alerts to boost completion | Severe risk exposure | Keep guardrails independent of outcomes |
| Discarding disproven hypotheses | Repeating failed bets | Log negative results in decision log |
| Logging feedback with zero follow-up | Erodes trust in IDP | Close the loop with rationale and next steps |
| Changing template defaults unversioned | Incomparable cross-period results | Track versions, scope, change timestamps |
| Promoting every experiment straight to production | Heavy long-term maintenance drag | Pilot in scope; gate release separately |
| Counting shipped features as value | Blind to product outcomes | Track outcomes, adoption, coverage, TCO, UX |

## 21. Exercise: Building an Improvement Loop for a Self-Service API

**Scenario:** An IDP supports dev/test namespace self-provisioning. Over 30 days there are 120 environment requests, 80 inside supported scope. Of those 80 eligible journeys, 48 finish unaided. There are 16 quota tickets, 10 status tickets, and 6 permission tickets; some may overlap on the same users or requests. The platform team proposes to "rebuild the portal."

### Tasks

1. Compute **coverage**, **in-scope completion**, and **overall self-served demand**.
2. Design a minimal taxonomy covering quota, status, and IAM feedback, noting deduplication rules.
3. Write two problem statements and identify missing evidence needed before picking solutions.
4. Write **two falsifiable hypotheses**, each specifying cohort, intervention, mechanism, primary metric, window, guardrails, and decision rule.
5. Choose one low-cost experiment per hypothesis and explain why rebuilding the portal is premature.
6. Design a minimal event measuring start to READY without double-counting retries.
7. Suppose a pilot sees 50 eligible journeys with 38 self-served completions; compute the rate and delta vs. baseline, and note what cannot be concluded from before–after comparison.
8. Draft a short decision record when completion improves yet orphaned resources rise.
9. Draft a reply to ticket submitters summarizing findings and next steps without promising unapproved launch dates.

### 21.1. Suggested Answers

Initial calculations:

\[
\text{Coverage}=80/120=66.7\%
\]

\[
\text{Completion within scope}=48/80=60\%
\]

\[
\text{Fully self-served demand}=48/120=40\%
\]

Two sample hypotheses:

- **H1:** Displaying remaining quota and compatible presets prior to submission reduces quota denials and raises completion; must uphold quota/IAM rules without increasing waste.
- **H2:** Exposing request IDs, current steps, and remediable errors cuts status tickets and start-to-READY time; must never report PENDING as fake success.

With 38/50 pilot completions, completion reaches **76%**, up **16 percentage points** from 60%. This is a positive signal, insufficient alone for strict causality since cohorts, cluster load, and support may have shifted.

If orphaned resources exceed thresholds, **never scale the pilot just because completion looks strong**. Inspect cleanup, ownership, TTL, and rollbacks; fix and retest. A solid decision records outcomes, guardrails, and rationale together.

## 22. Checklist for Operating an IDP Improvement Loop

| Question | Minimum evidence |
| --- | --- |
| Does feedback represent multiple groups and sources? | Interviews, tickets, events, non-user signals as relevant |
| Is original feedback traceable? | Feedback ID, timestamps, scope, valid sources |
| Are duplicates merged under problems? | Problem ID, affected journeys/teams |
| Are JTBD and end-of-journey outcomes clear? | Persona, context, READY/deploy success/operability |
| Are root causes suitably verified? | Evidence map, confidence tier, open questions |
| Are hypotheses falsifiable? | Intervention, mechanism, metric, threshold, window |
| Are baselines and denominators explicit? | Cohort, eligibility, start/end, retries, dropouts |
| Was the smallest informative test chosen? | Pilot/prototype/contract test justified |
| Are guardrails and stop criteria clear? | IAM, policies, quotas, incidents, cost, owners |
| Were biases and confounders analyzed? | Segmentation, inference limits |
| Do decisions have owners and rationale? | Decision log, outcomes, alternatives |
| Did submitters receive replies? | Announcement channel and trackable result |
| Were offerings, roadmap, and docs updated? | Version, status, support, release notes if shipped |
| Is post-rollout monitoring active? | SLIs/SLOs, product outcomes, support/TCO |

## 23. Key Takeaways

- **Feedback is a signal to investigate**, not a feature shopping list. Translate anecdotes into JTBDs, problem statements, and evidence-backed insights.
- Separate **problem**, **solution**, and **impact hypotheses**; each demands distinct validation.
- A strong hypothesis names **audience, intervention, causal mechanism, outcome, baseline, threshold, timeframe, guardrails, and decision rule**.
- Measure jobs through **usable outcomes**, never mistaking API acceptance or clicks for delivered value.
- Distinguish **demand coverage**, **in-scope completion**, and **overall served demand** to avoid skewed decisions.
- Pilots should be small yet realistic; never strip mandatory policies just to polish metrics.
- Negative, inconclusive, and unexpected findings are all product knowledge. Keep a **decision log** so future owners understand why paths were chosen, changed, or stopped.
- An improvement loop closes only when you have **analyzed, experimented, measured, decided, informed users, and kept monitoring**.
- An effective Internal Developer Platform is not the one with the most plugins; it is one that steadily makes developers more productive, confident, and safe based on evidence.

**Self-check question:** A self-service form tweak lifts completion from 65% to 82%, yet support tickets and unowned resources also rise. What additional data would you gather, what decision would you record, and what would you communicate before rolling out org-wide?
