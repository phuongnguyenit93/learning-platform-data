# Tracking Time from Request to Actual Usability

A developer submits a request to create a database through the Internal Developer Platform (IDP) at 09:00. The portal reports the request was accepted at 09:01, the provisioning controller creates the database at 09:04, but access permissions are not bound to the workload until 10:20. At 10:35, the developer is finally able to connect and run their first test query. If the dashboard only measures the time until the API returns HTTP 202, the platform might report the task completed in one minute. Yet the developer waited 95 minutes before they could actually use the database.

That is the difference between **request accepted** and **usable outcome**. An IDP delivers value when developers can resume their work: the service is created with an owner; the database has a working endpoint, identity, and access permissions; the environment is provisioned; the artifact is deployed and the application is actually healthy. Measuring time to that state shows the platform team where the experience is slow, who is waiting on whom, and which changes reduce wait time while keeping guardrails intact.

This lesson focuses on **time-to-usable**: the duration from when a valid need is submitted through the platform until the user can actually use the result against verified criteria. Related concepts include time-to-value, request lead time, provisioning duration, wait time, processing time, and task completion time. They can all be useful together, but they should not be blended into a single number with unclear start and end points.

An **Internal Developer Platform** is an internal product that helps developers create services, provision resources, and deploy through standardized paths. The **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module explores the service catalog, templates, self-service APIs, guardrails, platform operations, and measuring developer experience. This lesson belongs to the **Impact Measurement** chapter and guides how to define, instrument, analyze, and improve the time from request to actual usability.

The events, endpoints, metrics, and data in this lesson are architectural examples. Organizations need to adjust them to their capability types, source system contracts, and operational policies.

> **Principle:** The clock only stops when **the outcome is usable and verified**. Explicitly state start/end events, measure both wait time and processing time, distinguish pending/blocked/failed/unknown states, and do not improve metrics by skipping safety checks.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish request accepted, provisioned, ready, accessible, usable, and value delivered.
2. Define time-to-usable for each IDP capability.
3. Choose start events, end events, observation windows, and eligibility rules.
4. Separate processing time, queue time, approval wait, dependency wait, and user action time.
5. Measure the entire journey and individual stages to locate bottlenecks.
6. Analyze median, p75, p90, p95, tail latency, and time distributions.
7. Handle pending, blocked, failed, cancelled, abandoned, and right-censored journeys.
8. Design event schemas and correlation IDs to link requests with provisioning/deployment/runtime.
9. Use domain events and sources of truth rather than browser clicks to confirm completion.
10. Segment by capability, service class, environment, team, region, and platform version.
11. Set SLOs/targets for time-to-usable while preserving quality/security guardrails.
12. Detect retries, manual interventions, stale statuses, and missing data that distort metrics.
13. Design dashboards, bottleneck analyses, and improvement loops.
14. Evaluate platform changes using cohorts/experiments while avoiding overclaiming causality.
15. Establish metric governance, data quality checks, and privacy controls.

## 2. What Is Time-to-Usable?

**Time-to-usable (TTU)** is the elapsed time from a defined starting milestone in a request journey until the outcome satisfies actual usability criteria.

\[
TTU = t_{\text{usable}} - t_{\text{request-start}}
\]

Examples:
- Database: from valid request submission until a connection/authentication test succeeds.
- Service creation: from request submission until repository, catalog ownership, and scaffold validation are ready for the developer.
- Development environment: from environment request until the developer logs in, accesses dependencies, and runs a smoke test.
- Deployment: from release request submission until the right artifact/config is observed on the target and application health meets its contract.
- Secret binding: from binding request until the workload identity can resolve the authorized secret reference, not merely when the secret record is created.

### 2.1. Usable Is a Capability-Specific Outcome

There is no universal Ready state suitable for every resource. A database can be Ready in the control plane while unreachable from the workload. A repository may be created without team permissions. A deployment may be synced while the application is unhealthy.

Therefore, a usable definition must specify:
- Who or which workload will use it?
- Which resource/capability must work?
- Which access, identity, and network conditions must be met?
- Is a smoke test, connection test, or business check required?
- Which source has authority to confirm?
- Which conditions are mandatory vs. merely advisory?

### 2.2. TTU Differs from API Response Time

An API response may only confirm the request was received and an operation ID was generated. For asynchronous workflows, a request may take seconds while provisioning lasts minutes. Measuring response latency is an API metric; measuring TTU is an end-to-end experience metric.

### 2.3. TTU Differs from Time-to-Value

Time-to-value can be broader than TTU. A developer might have a usable database without yet integrating it into the application or finishing a feature. TTU typically measures usability of a specific capability; time-to-value can measure broader work outcomes or business benefits.

### 2.4. TTU Does Not Necessarily Start at the First Click

A user may read docs, compare templates, and prepare inputs before submitting a request. Choose the start point matching the question:
- Request lead time: when a valid request is submitted.
- Discovery-to-usable: when discovery begins until usable.
- Onboarding-to-usable: when a team is onboarded/granted access until the first usable outcome.
- Approval-to-usable: when a qualifying request begins waiting for approval until usable.

Name the metric accurately for the interval being measured.

## 3. Why Request Accepted Is Not Usable

A self-service workflow typically spans multiple asynchronous systems:

~~~mermaid
flowchart LR
    USER["Developer submits request"] --> API["Request accepted"]
    API --> POLICY["Validation / policy"]
    POLICY --> APPROVAL["Approval if required"]
    APPROVAL --> QUEUE["Queue / scheduler"]
    QUEUE --> PROVISION["Provision resource"]
    PROVISION --> BIND["Identity / network / access binding"]
    BIND --> VERIFY["Connectivity / smoke verification"]
    VERIFY --> USABLE["Developer can use capability"]
~~~

Each step may complete in its own system. A successful request API response only states that the system received the intent. The provisioning controller may report Ready while IAM binding is still Pending. The resource may be accessible from the platform network but not from the workload namespace. The developer may not yet have received connection details or client configuration.

### 3.1. Commonly Confused Milestones

| Milestone | What happened | Can TTU stop here? |
| --- | --- | --- |
| Click submit | User sends intent from UI | Not always the standard start |
| Request accepted | API accepts request and returns ID | No |
| Policy passed | Automated guardrails satisfied | No |
| Approved | Authorized person approves | No |
| Provisioned | Resource created in control plane | Not necessarily |
| Ready | Provider/controller reports ready | Not necessarily |
| Access bound | Identity/network/permission attached | Possibly still not |
| Verified | Capability test from consumer context passes | Usually evidence of usable |
| Developer confirmed | User confirms work is complete | Can supplement, but not always reliable/necessary |

### 3.2. Both Sides Need Visibility into the Result

The platform can confirm technical usability via a connection test; developers can confirm they received the endpoint, instructions, and required permissions. For some journeys, both are needed. For others, one automated authoritative verification suffices.

### 3.3. Do Not Rely Solely on User Confirmation

An "It works" button can be helpful for feedback, but it does not replace backend evidence. Users may forget to click it, or click it by mistake. Use confirmation as a supplementary signal, and state clearly which metrics rely on user confirmation.

## 4. Choosing the Start Event: When Does the Clock Start?

The start event directly impacts TTU. Common options:

| Start definition | Question answered | Pros | Limitations |
| --- | --- | --- | --- |
| First UI interaction | From the start of interaction | Shows discovery friction | Hard to determine real intent |
| Form submit | From when user submits request | Clear and easy to instrument | Can include invalid requests |
| Valid request accepted | From when request passes basic validation | Has canonical ID | Omits form-fixing time |
| Approval requested | From when waiting on approver starts | Measures approval path | Does not reflect whole journey |
| Onboarding start | From when user/team is granted access | Measures onboarding | Can stretch due to lack of immediate need |
| Opportunity identified | From when real need arises | Suits low-frequency tasks | Needs independent opportunity source |

### 4.1. Recommendation for Request Lead Time

For self-service requests, a practical definition is **when the backend accepts a valid request and creates a canonical request ID**. At that moment:
- The caller is authenticated.
- Required fields have passed schema validation.
- The target/capability is resolved.
- The request has a stable ID and timestamp.
- The operation can be tracked to a terminal state.

If you want to measure how long users spend preparing inputs, create a separate metric from form start to submission.

### 4.2. Requests Rejected Early

An invalid request may not start TTU if the start event applies only to valid requests. However, measure validation failure rate and time-to-correct separately. Otherwise, hard-to-use forms disappear from TTU metrics.

### 4.3. Idempotency and Duplicate Submits

A user may double-click or the browser may retry. Use an idempotency key/canonical request identity to avoid creating two journeys and two start timestamps for the same intent. If a user submits two distinct requests, record them separately.

### 4.4. Start Time and Timezones

Store timestamps in UTC with appropriate precision, while keeping `occurredAt` and `ingestedAt`. Do not mix local browser clocks with server clocks if clock skew could produce negative or distorted durations.

## 5. Choosing the End Event: When Is a Capability Truly Usable?

The end event must reflect usability conditions per the capability's contract.

| Capability | Suggested end condition |
| --- | --- |
| Service scaffold | Repository exists, CI bootstrap valid, owner/catalog metadata confirmed |
| Database provisioning | Resource Ready, network/identity binding valid, and connection check from consumer context passes |
| Object storage | Bucket/container exists, policy/identity binding valid, and authorized read/write probe passes |
| Development environment | Environment Ready, user can access it, and required bootstrap/smoke check passes |
| Secret binding | Workload identity can resolve secret reference per policy, without exposing plaintext in analytics |
| Deployment | Target observed digest/config matches, rollout complete, and application health satisfied |
| Service catalog onboarding | Canonical component, owner, repo, support route, and required operational metadata valid |
| API gateway route | Route published, auth policy valid, and synthetic request from client context passes |

### 5.1. Usable Contracts Must Have an Owner

Each capability definition needs an owner specifying:
- Required conditions.
- Verification method.
- Authoritative source.
- Expected freshness.
- Timeout/SLO.
- Failure reason codes.
- Exception/override policy.
- Contract version.

### 5.2. Ready and Usable Can Be Two Separate Metrics

Keep both:
- **Provisioning-to-Ready:** time for the provider/controller to create the resource.
- **Ready-to-Usable:** time to complete access, integration, and verification.
- **Request-to-Usable:** end-to-end experience.

This helps the platform locate bottlenecks instead of blaming the provisioning engine for every delay.

### 5.3. Do Not Wait for Production Traffic Unnecessarily

A database requested for development can be usable as soon as the connection test passes. There is no need to wait for the application to release to production. Choose an end condition aligned with the journey goal.

### 5.4. Do Not Lower End Conditions to Improve Numbers

If the end event used to be a connection test, do not switch it to provider Ready merely to shrink TTU. When changing definitions, create a new version and explain the series break.

## 6. Separating Types of Time Within a Journey

Total TTU can be decomposed as:

\[
TTU = T_{\text{validation}} + T_{\text{approval}} + T_{\text{queue}} +
T_{\text{provision}} + T_{\text{access}} + T_{\text{verification}}
\]

This is a conceptual decomposition. In parallel workflows, total time does not necessarily equal the sum of all stage durations; some stages run concurrently or overlap.

| Time type | Meaning | Example |
| --- | --- | --- |
| Validation time | Request/schema/policy checks | 2 seconds |
| Approval wait | Waiting on approver | 25 minutes |
| Queue time | Waiting on worker/capacity/scheduler | 8 minutes |
| Processing time | Controller/provider execution | 12 minutes |
| Dependency wait | Waiting on IAM/network/registry/provider | 30 minutes |
| User action time | User providing input/confirmation | 5 minutes |
| Verification time | Probe/smoke/integration check | 3 minutes |
| Rework/retry time | Fixing errors and retrying | 15 minutes |

### 6.1. Wall-Clock Duration vs. Active Processing

Wall-clock duration measures actual elapsed time from start to end. Active processing time measures only the time systems are actively working. Developers experience wall-clock time, while the platform needs both to find optimization opportunities.

### 6.2. Queue Time Is Often Missed

A provisioning job might execute for 2 minutes but sit in a worker queue for 20 minutes. Measuring only controller execution duration misses scheduler/capacity bottlenecks.

### 6.3. Separate Approval Wait from Processing

Approval may be an intentional control rather than backend latency. Measure separately: time until an approver is assigned, time waiting for a decision, and time from approval to dispatch.

### 6.4. User Wait Does Not Mean User Delay

If the platform asks the user for additional input, record the input wait as a separate stage. Do not blame the developer for all the delay; the form may have been unclear or the system may have asked for data too late.

### 6.5. Parallel Stages

For instance, database creation and secret binding may run in parallel. End-to-end completion occurs when both finish. Analyze the critical path and overlap; do not sum parallel durations as if they were sequential.

## 7. Journey Model for a Self-Service Request

A request can pass through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected: Invalid request
    Validating --> AwaitingApproval: Approval required
    Validating --> Queued: Valid and auto-approved
    AwaitingApproval --> Queued: Approved
    AwaitingApproval --> Denied: Rejected
    Queued --> Provisioning
    Provisioning --> BindingAccess
    BindingAccess --> Verifying
    Verifying --> Usable: Contract passed
    Provisioning --> Failed: Terminal error
    BindingAccess --> Failed: Binding failed
    Verifying --> NeedsAttention: Verification failed
    NeedsAttention --> Verifying: Retry / remediation
    Queued --> Cancelled: Cancelled
    Provisioning --> Cancelled: Cancellation supported
    Usable --> [*]
    Rejected --> [*]
    Denied --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

### 7.1. Pending Is Not Failed

`AwaitingApproval` or `Queued` can be normal states. Record state age to catch requests waiting too long.

### 7.2. Terminal States Need Clear Definitions

`Usable`, `Rejected`, `Denied`, `Failed`, and `Cancelled` have different semantics. A request `Denied` by policy should not be counted as a provisioning failure; yet it is still a request that did not reach value and needs a reason breakdown.

### 7.3. Retries and Recovery

An operation may fail transiently and then succeed on retry. The journey should keep multiple attempts under one final outcome so that TTU includes the rework time the developer actually waited through.

### 7.4. Unknown and Reconciliation

If the event stream disconnects, it is unknown whether the resource was created. `Unknown` is neither `Failed` nor `Usable`. Query the source of truth and reconcile before closing the journey.

## 8. Defining TTU at Multiple Granularities

A platform may need multiple timing metrics:

| Metric | Start | End | Used for |
| --- | --- | --- | --- |
| Request-to-accepted | Submit | Accepted | API validation/response |
| Request-to-approved | Accepted | Approved | Approval process |
| Request-to-provisioned | Accepted | Resource created | Provisioner |
| Request-to-ready | Accepted | Provider Ready | Resource lifecycle |
| Ready-to-accessible | Ready | Access verified | IAM/network integration |
| Request-to-usable | Accepted | Usable contract passed | Developer experience |
| Onboarding-to-first-value | Team onboarded | First usable capability | Activation |
| Change-to-healthy | Release request | Runtime healthy | Delivery experience |
| Support-request-to-resolved | Support ticket | User can continue | Support effectiveness |

Do not put every metric on the main page. Pick one primary TTU per capability and use stage metrics for diagnostics.

### 8.1. Primary Metric vs. Diagnostic Metrics

The primary metric reflects the outcome the product team commits to. Diagnostic metrics explain why the primary metric shifts. For example:
- Primary: database request-to-usable p90.
- Diagnostic: approval wait p90, provision queue p90, provider execution p90, access binding p90, verification p90.

### 8.2. Do Not Mix Different Capabilities

Database provisioning and service deployment have different stages and targets. A platform-wide aggregate can be misleading. Always show breakdowns by capability/service class.

### 8.3. Compare Within the Same Contract Version

If a capability changes its usable conditions, before/after metrics no longer share the same meaning. Record the version and optionally run old/new definitions in parallel during a transition.

## 9. Percentiles and Time Distributions

TTU is typically right-skewed: many requests are fast, while some wait a very long time. Averages easily hide the tail.

| Statistic | Meaning |
| --- | --- |
| p50 / median | Half of journeys complete in less than or equal to this value |
| p75 | 75% of journeys complete within threshold |
| p90 | Reflects the experience of the slower tail |
| p95 | Useful for tail latency when volume is sufficient |
| p99 | Sensitive to outliers; requires large samples |
| Mean | Arithmetic average, easily pulled by outliers |
| Max | Longest case, unstable as a target |

### 9.1. Example

| Journey | TTU |
| --- | ---: |
| A | 4 min |
| B | 5 min |
| C | 6 min |
| D | 7 min |
| E | 8 min |
| F | 10 min |
| G | 12 min |
| H | 18 min |
| I | 35 min |
| J | 120 min |

The median is the middle of the sample; p90 reflects a tail much larger than the median. A dashboard showing only the average may fail to reveal the group of developers waiting two hours.

### 9.2. Percentiles Require Sample Size

p99 on 12 requests is not very meaningful. Show sample count, confidence/uncertainty, and observation window. When volume is low, use median/p90 over a longer period or report the raw distribution.

### 9.3. Do Not Average Percentiles

Do not take each team's p90 and average them to produce a platform-wide p90. Compute percentiles over the selected population/journey records. To aggregate, query raw durations or valid distributions/histograms.

### 9.4. Histogram Buckets

Buckets can align with SLAs/workflows, for example:
- <= 1 min.
- 1–5 min.
- 5–15 min.
- 15–30 min.
- 30–60 min.
- > 60 min.

Buckets should retain enough detail in critical regions and avoid constant changes that break trend comparisons.

## 10. Cohorts and Segmentation for TTU

Time-to-usable varies by:

- Capability: service create, database, object storage, deployment.
- Service class: stateless API, worker, stateful workload.
- Environment: development, staging, production.
- Risk class: standard, sensitive, critical.
- Approval path: auto-approved, single approval, multiple approvals.
- Team maturity: newly onboarded, mature, migrating.
- Region/cluster/provider.
- Template/golden path version.
- Platform release/version.
- Request size/complexity.
- Business hours/change window.

### 10.1. Compare Like with Like

If Team A only creates development databases while Team B creates production databases with approvals and data controls, comparing TTU directly is unfair. Stratify or adjust by request class.

### 10.2. Cohorts by Platform Version

Track TTU before and after releasing a new template/provisioner. Also record service class, region, team maturity, and workload mix to avoid misattribution.

### 10.3. Team-Level Views

Report p50/p90 and volume by team to spot friction, but enforce a minimum group size and avoid turning metrics into individual leaderboards. The goal is to help teams and the platform improve.

### 10.4. Workload Mix

If this month has more simple requests, overall p90 may drop even if no individual capability improved. Always read metrics alongside mix and breakdowns.

## 11. Pending, Blocked, Failed, and Censored Journeys

A common error is measuring only completed requests. Long-waiting requests vanish from the denominator and TTU appears better than reality.

| State | How to handle in analysis |
| --- | --- |
| Usable | Has complete duration |
| Pending/Queued | No final duration yet; track age |
| Blocked/Approval pending | Track blocked age and resolution |
| Failed | Record time-to-failure and failure reason |
| Cancelled | Record cancellation reason; distinguish user/system |
| Abandoned | Marked only after published timeout |
| Unknown | Reconcile; do not auto-assign success/failure |
| Right-censored | Journey not yet finished at snapshot time |

### 11.1. Right-Censoring

If a request started 10 minutes before the dashboard snapshot and is still pending, we know TTU is greater than 10 minutes, though the final value is not yet known. Do not drop it from all reports. Use survival/time-to-event analysis or report pending age alongside completed-only TTU.

### 11.2. Completed-Only Bias

Computing TTU only on completed journeys can make a slow system look fast if the slowest requests have not finished yet. Report concurrently:
- Completed TTU distribution.
- Pending count/age.
- Failure/cancel/deny rates.
- Time-to-resolution.
- Cohort maturity.

### 11.3. Approval Denied

A denied request will not have a `usable` end event. Do not set TTU to the time until denial and call it successful TTU. Measure time-to-decision separately and keep the denied outcome.

### 11.4. Abandonment

A request with no new events does not automatically mean the user gave up. Webhooks might be lost or the operation might still be running. Mark `Abandoned` only after timeout, reconciliation, and defined rules.

## 12. Stage Timing: Pinpointing Bottlenecks

A journey can include these stages:

1. Request validation.
2. Policy evaluation.
3. Human approval.
4. Queue/scheduling.
5. Provider provisioning.
6. Identity/permission binding.
7. Network/DNS/secret integration.
8. Verification.
9. User notification/handoff.

### 12.1. Stage Duration

For each stage, store:
- `enteredAt`.
- `exitedAt`.
- `owner/system`.
- `outcome/reason`.
- `attempt number`.
- `correlation/operation reference`.

Stage duration is `exitedAt` minus `enteredAt`. Handle parallel stages and reopened stages properly.

### 12.2. Critical Path

If provisioning and DNS binding run in parallel, TTU is governed by whichever stage finishes later. The sum of stage durations can exceed wall-clock TTU. Use a dependency graph to find the critical path.

### 12.3. Stage Ownership

Tag stages with team/system owners so it is clear who can improve them. Do not attribute all of TTU to the platform team if most of it is approval wait from a business workflow; yet the platform can still improve visibility and routing.

### 12.4. Queue Time vs. Service Time

A worker executing a job in 30 seconds after waiting 18 minutes in the queue is a scheduler/capacity issue. A job running for 18 minutes with no queue wait is a provider/API execution issue. They have different fixes.

## 13. Example Time Breakdown for Database Provisioning

Suppose a database request has these timestamps:

| Stage | Start | End | Duration |
| --- | --- | --- | ---: |
| Request validation | 09:00 | 09:01 | 1 min |
| Policy/approval | 09:01 | 09:26 | 25 min |
| Queue wait | 09:26 | 09:34 | 8 min |
| Database provision | 09:34 | 09:46 | 12 min |
| Identity/network binding | 09:46 | 10:20 | 34 min |
| Connection verification | 10:20 | 10:23 | 3 min |
| Handoff/notification | 10:23 | 10:35 | 12 min |

Request-to-usable = 95 minutes. Access binding accounts for 34 minutes; approval takes 25 minutes; handoff/notification takes 12 minutes. Optimizing provider provisioning from 12 down to 6 minutes saves only 6 minutes, whereas improving binding and handoff can save much more.

### 13.1. Do Not Conclude from a Single Request

One example only illustrates the breakdown. Many journeys and per-stage distributions are needed to identify common bottlenecks, tails, and root causes.

### 13.2. Overlaps Must Be Recorded Explicitly

The table above assumes sequential stages. If identity binding runs in parallel with provisioning, do not add both durations to infer wall-clock time. Store dependencies/parent-child spans.

### 13.3. Stage Time vs. User-Perceived Time

Notification/handoff may not affect technical usability if the developer already got the endpoint from the portal. However, if they do not know the resource is ready, that is a usability/handoff delay. Define end conditions and communication events appropriately.

## 14. SLOs for Time-to-Usable

An SLO can define the share of requests reaching usable within a time threshold:

\[
\text{TTU SLO compliance} =
\frac{\text{Eligible requests usable within target}}
{\text{Eligible requests in observation cohort}}
\times 100\%
\]

Illustrative target examples:
- 90% of standard development database requests usable within 15 minutes.
- 90% of service scaffold requests usable within 5 minutes.
- 90% of staging deployments usable within 10 minutes.

These are not universal benchmarks. Targets must be grounded in baselines, user needs, dependency capabilities, and risk classes.

### 14.1. SLOs Are Not Only p90

You can set `p90 <= target`, though percentiles can fluctuate when volume is low. An SLI structured as `good events / eligible events` over a rolling window is often easier to tie to an error budget.

### 14.2. Choosing the Population

An SLO needs to specify:
- Capability and service class.
- Environment/risk class.
- Eligible requests.
- Start/end contract.
- Treatment of cancelled/denied/unknown.
- Observation window.
- Justified exclusions.

Do not exclude every slow request or policy/approval failure; any exclusions must be published and tracked separately.

### 14.3. Latency Error Budgets

If the goal is 90% of requests under 15 minutes, the remaining 10% is the budget for slow requests in the window. When the budget burns rapidly, prioritize reliability/performance work over adding features.

### 14.4. Do Not Incentivize Dropping Guardrails

Do not drop approvals, security scans, or access verification merely to meet TTU targets. Distinguish:
- Necessary control time.
- Waste/avoidable queuing.
- Rework from poor forms/validation.
- Dependency outages.
- Unclear policy friction.

Optimize flow, parallelize, and clarify status before proposing to relax controls.

## 15. Time-to-Usable and Service Class

A sound policy can apply different targets by request class:

| Service/request class | Illustrative target example | What must be preserved |
| --- | --- | --- |
| Standard dev resource | p90 15 min | Quota, identity, network |
| Standard staging deploy | p90 10 min | Artifact/policy/health |
| Production deployment | Separate release/change SLO | Approval, evidence, change window |
| Sensitive data resource | Per security/data workflow | Data owner, residency, audit |
| Stateful database | Per size/backup/HA tier | Data safety, access verification |
| Emergency recovery | Per incident objective | Break-glass governance and audit |

### 15.1. Do Not Compare Targets Across Mismatched Risks

Production requests with approvals and security checks can take longer than staging. Improvements should cut unnecessary waiting, not remove mandatory controls.

### 15.2. Complexity Bands

Small and large databases have different provisioning times. You can band by resource size/HA/region, provided criteria are objective and callers cannot pick a band to game metrics.

### 15.3. Business Hours and Change Windows

A production request submitted outside a change window may wait until the next window. Record calendar wait separately. Wall-clock TTU still reflects the experience; business-hours duration can serve as a supplementary diagnostic metric.

## 16. Event Instrumentation: Recording Timestamps from Authoritative Sources

To measure TTU, a consistent event lifecycle is needed:

| Event | Suggested source | Timestamp |
| --- | --- | --- |
| request.accepted | IDP API | acceptedAt |
| request.validated | Policy/validation service | validatedAt |
| approval.requested | Approval service | approvalRequestedAt |
| approval.decided | Approval authority | decidedAt |
| operation.queued | Scheduler | queuedAt |
| provisioning.started | Controller | startedAt |
| resource.provisioned | Provider/controller | provisionedAt |
| access.binding.ready | IAM/network adapter | bindingReadyAt |
| capability.verification.passed | Verification service | verifiedAt |
| capability.usable | Domain orchestrator | usableAt |
| user.notified | Notification service | notifiedAt |

### 16.1. Prioritize Domain Events

Completion events must come from the orchestrator/domain service after checking required conditions. Browser clicks or toast notifications do not prove a capability is usable.

### 16.2. Illustrative Event Envelope

~~~json
{
  "eventId": "evt-db-001",
  "eventName": "capability.usable",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T10:23:00Z",
  "ingestedAt": "2026-12-01T10:23:02Z",
  "source": "idp-resource-orchestrator",
  "requestId": "req-db-42",
  "journeyId": "jny-db-42",
  "operationId": "op-provision-42",
  "capability": "managed-database",
  "beneficiaryTeamId": "team-rentals",
  "serviceClass": "standard-dev",
  "environmentClass": "development",
  "outcome": {
    "status": "usable",
    "verificationRef": "verification-db-42"
  }
}
~~~

Do not include connection strings, secrets, customer data, or raw queries in analytics events.

### 16.3. Timestamp Semantics

Specify `occurredAt` (when it happened), `ingestedAt` (when analytics received it), and `recordedAt` (when the source persisted it, if different). Do not use ingestion time as start/end if the event pipeline has delays.

### 16.4. Correlation IDs

Carry `requestId` across:
- Parent request.
- Approval workflow.
- Provisioning operation.
- IAM/network binding.
- Verification.
- Notification.

Child operation IDs can exist per adapter. Do not create a new journey at each system.

## 17. Data Model for Computing TTU

A request-level fact table can contain:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: RequestJourneyFact
metadata:
  id: req-db-42
spec:
  capability: managed-database
  beneficiaryTeamId: team-rentals
  componentRef: component:org-rental/booking-api
  serviceClass: standard-dev
  environmentClass: development
  contractVersion: database-usable-v2
  timestamps:
    acceptedAt: "2026-12-01T09:00:00Z"
    approvedAt: "2026-12-01T09:26:00Z"
    queuedAt: "2026-12-01T09:26:00Z"
    provisionedAt: "2026-12-01T09:46:00Z"
    accessReadyAt: "2026-12-01T10:20:00Z"
    usableAt: "2026-12-01T10:23:00Z"
  status:
    terminal: usable
    attemptCount: 1
~~~

### 17.1. One Row per Journey

The journey fact has a grain of one request/journey. The stage fact can have multiple rows per stage/attempt. Do not join raw event tables without deduplicating, as multiple events will multiply journey counts.

### 17.2. Effective-Dated Dimensions

Team ownership, eligibility, service class, and environment mappings can change. Use effective dates or snapshots so history preserves the exact context at request time.

### 17.3. Stage Facts

Store stage name, attempt, `enteredAt`, `exitedAt`, outcome, owner, dependencies, and parent operation. Support parallel stages via a dependency graph or span relationships.

### 17.4. Contract Version

If the usable definition changes, store `contractVersion` on each journey. Compare TTU across versions only when end conditions are equivalent or standardized.

## 18. Computing TTU and Stage Duration in Analytics

Illustrative pseudo SQL:

~~~sql
SELECT
  capability,
  service_class,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (usable_at - accepted_at))
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (usable_at - accepted_at))
  ) AS p90_seconds,
  COUNT(*) AS completed_journeys
FROM request_journey_fact
WHERE terminal_status = 'usable'
  AND accepted_at >= :window_start
  AND accepted_at < :window_end
  AND contract_version = 'database-usable-v2'
GROUP BY capability, service_class;
~~~

Percentile syntax varies across warehouse engines; this is reference SQL.

### 18.1. Completed Cohort vs. Pending Cohort

The query above only counts completed journeys. Dashboards must show pending count/age and failure states for the same period. Otherwise, TTU drops artificially when slow requests have not yet finished.

### 18.2. Cohort Selection by Start Time

To answer "how long did requests started this month take," filter by `acceptedAt`. Filtering by `usableAt` pulls in requests started last month that completed this month, altering the cohort. Both questions are valid, but state which one is being asked.

### 18.3. Calendar Time vs. Business Time

Wall-clock uses elapsed timestamps. Business-time requires calendar/timezone/holiday rules. Do not mix both calculations within the same metric.

### 18.4. Stage Overlap

Do not sum stage durations as TTU when parallelism exists. TTU is `end - start`; stage durations are for diagnostics. To find the critical path, compute it from the dependency graph.

## 19. Retries, Rework, and Manual Intervention

TTU should reflect the time developers actually wait, including retries/rework within the same journey.

### 19.1. Retry Semantics

- Retry same request due to transient error: same journey, new attempt.
- User fixes input and resubmits: per contract, either an attempt within the journey or a new request.
- Request cancelled and a different request created: usually a new journey linked to the old one.
- Provider internal auto-retry: still part of the operation, but log attempts for analysis.

### 19.2. Do Not Reset the Clock to Make Numbers Look Better

If provisioning fails after 20 minutes, the developer fixes the binding, and retries for another 15 minutes, TTU should not count only the 15 minutes of the last attempt. Preserve the original start and total elapsed time; retry-adjusted processing can be reported separately.

### 19.3. Manual Intervention

Record when an operator:
- Performs actions on the developer's behalf.
- Fixes a resource manually.
- Grants permissions outside the workflow.
- Runs a remediation script.
- Intervenes directly in backend state.

Manual intervention can help a user reach usable, but that journey is not fully self-service. Report both TTU and assisted journey rate.

### 19.4. User Input Wait

If user input is required, record an `AwaitingUserInput` state, the input request timestamp, and the response timestamp. Measure user wait to spot form/doc friction, not to assign blame. Gross TTU and platform-controlled TTU can be reported side-by-side.

## 20. Notifications and Handoffs Also Affect Usability

A resource that is usable without the developer knowing cannot yet move work forward. Distinguish:
- **Technical usable:** verification passed.
- **User informed:** notification/handoff delivered.
- **User acknowledged:** user confirmed receipt (if needed).
- **Task resumed:** downstream work started (if appropriately instrumented).

### 20.1. Technical TTU vs. Perceived TTU

Technical TTU stops at capability verification. Perceived TTU can stop when the user receives notification/connection details and can start work. Both can be measured to identify notification gaps.

### 20.2. Notification Delivery Is Not User Awareness

Email sent does not mean the developer read it. Avoid privacy-invasive open tracking; prefer portal inbox/notification states or appropriate user feedback.

### 20.3. Do Not Stretch the End Point Too Far

Do not use "developer's feature released to customers" as the end event for every database request. That is a broader time-to-business-value metric. Choose an endpoint the IDP can influence and verify.

## 21. Bottleneck Analysis: From Metrics to Root Cause

When TTU rises, investigate in order:

1. Did the start/end contract or eligible population change?
2. Is there event ingestion lag or missing events?
3. Did the request mix shift (size, region, risk class)?
4. Did queue time rise due to capacity/scheduler limits?
5. Did approval wait increase due to owner routing/SLA?
6. Is provider execution slow due to APIs/quotas?
7. Is IAM/network binding failing or waiting on sync?
8. Is verification flaking/retrying?
9. Is notification/handoff delayed?
10. Did manual interventions or rework increase?

### 21.1. Pareto by Stage/Reason

Rank total delay by stage and reason code. A stage with low median but very high p90 can be a tail problem. Look at both volume and duration contribution.

### 21.2. Queue Depth and Capacity

Compare queue wait against queue depth, worker utilization, concurrency, rate limits, and provider throttling. Do not raise concurrency if downstream quotas/capacity cannot support it.

### 21.3. Approval Routing

Measure time-to-assign, time-to-first-view, time-to-decision, and approver load. Improve via owner mapping, delegation, notifications, or policy-approved risk-based automation.

### 21.4. IAM/Network Integration

If resources provision fast but binding is slow, inspect propagation delays, policy evaluation, controller reconciliation, and dependency APIs. Parallelize where the dependency graph allows.

### 21.5. Verification Flakiness

Probe timeouts/retries can inflate TTU even when the resource is usable. Check false negatives, test environments, network paths, and verification contracts. Never drop verification just to shorten duration.

## 22. TTU Dashboards for Platform Product and Operators

A dashboard should contain these sections:

### 22.1. Outcome Overview

- Request-to-usable p50/p90/p95.
- % usable within target.
- Completed/pending/blocked/failed/unknown counts.
- Sample size and freshness.
- Breakdown by capability/service class/environment.

### 22.2. Stage Breakdown

- Approval wait.
- Queue wait.
- Provision execution.
- Access binding.
- Verification.
- Notification/handoff.
- Retry/rework/manual intervention.

### 22.3. Tail and Ageing

- Pending requests by age buckets.
- p90/p95 trends.
- Longest active journeys.
- Stale/unknown operations.
- Requests close to breaching SLO.

### 22.4. Segmentation

- Team/capability/service class.
- Region/provider.
- Template/platform version.
- Risk/approval path.
- Resource size/complexity.

### 22.5. Guardrails

- Policy violations/bypasses.
- Failed verifications.
- Access misconfigurations.
- Production incidents.
- Data quality/freshness.
- Manual overrides.
- Developer satisfaction.

### 22.6. Example Dashboard Summary

| Metric | Current period | Previous period | Interpretation |
| --- | ---: | ---: | --- |
| Database request-to-usable p50 | 11 min | 13 min | Median improved |
| Database request-to-usable p90 | 52 min | 41 min | Tail worsened |
| Usable within 15 min | 72% | 78% | SLO compliance dropped |
| Approval wait p90 | 26 min | 18 min | Approver bottleneck |
| Provision queue p90 | 9 min | 8 min | Relatively stable |
| Access binding p90 | 31 min | 17 min | Integration regression |
| Verification failure rate | 3.1% | 2.8% | Slight increase |
| Pending over 1 hour | 14 | 6 | Backlog needs attention |
| Manual assistance rate | 8% | 11% | Fewer manual assists |
| Unknown/stale status | 2.4% | 1.2% | Data reliability concern |

Illustrative numbers. p50 can improve while p90 worsens; always inspect the full distribution.

## 23. Setting Targets and Improving TTU Safely

### 23.1. Baseline Before Targets

Gather sufficient volume and classify requests. Check event quality, sample size, contract version, and request mix. Targets must reflect developer needs and dependency capabilities.

### 23.2. Improvements by Bottleneck

| Bottleneck | Improvements to consider |
| --- | --- |
| Form validation/rework | Early schema validation, controlled defaults, clearer errors |
| Approval wait | Ownership routing, delegated approvers, policy-based auto-approval |
| Queue wait | Capacity planning, worker scaling, fair scheduling |
| Provider execution | API batching, resource profiles, provider quota reviews |
| Access binding | Parallel orchestration, event-driven reconciliation |
| Verification | Reliable probes, test isolation, clear contracts |
| Notification | Portal progress timeline, reliable handoffs |
| Manual work | API coverage, automation, runbooks, capability maturity |

### 23.3. Limits of Parallelization

Running provisioning and access binding in parallel can shrink the critical path, but if binding requires a resource ID, it cannot start beforehand. Draw the dependency graph before optimizing.

### 23.4. Self-Service Automation

Automate approvals or policies only when the risk model allows. Do not turn security reviews into auto-allow just to hit TTU. Optimize routing, evidence gathering, and decision clarity first.

### 23.5. Error Budgets and Reliability

If the TTU SLO is breached due to a provider outage, prioritize reliability. If due to missing user input, improve schemas/help text. If due to valid policy waits, inspect routing/expectations and do not label it a platform failure.

## 24. Experimentation and Evaluating Improvements

A platform change should have a concrete hypothesis.

Example: "Automatically resolving the team owner and displaying the approver as soon as the request is accepted will reduce approval wait p90 from 26 to 15 minutes without increasing unauthorized approvals or policy violations."

### 24.1. Choosing Primary Metrics

- Request-to-usable p90.
- Approval wait p90.
- % usable within target.
- Time-to-unblock.
- Manual assistance rate.

### 24.2. Guardrail Metrics

- Unauthorized actions/approvals.
- Policy bypasses.
- Resource misconfigurations.
- Verification failures.
- Incident rates.
- Data loss/security findings.

### 24.3. Experiment Unit

If teams share templates/workflows, randomize by team or staged rollout. If only changing notification UI, user-cohort testing may work, while avoiding contamination.

### 24.4. Before/After and Confounders

Track request volume, service class, region, resource size, change windows, platform version, and provider incidents. Document uncontrolled factors.

### 24.5. Practical Significance

A 30-second median reduction may not matter on a 2-hour journey; a 20-minute p90 reduction can be very valuable. Choose improvements tied to developer tasks and operational cost.

## 25. Privacy and Responsible Measurement

Time-to-usable can reveal working hours, team activity, and operational behavior. Collect only necessary data.

### 25.1. Data Minimization

Analytics events typically only need:
- Pseudonymous actor or principal type.
- Scoped team/component context.
- Capability/service class.
- Request/journey/operation IDs.
- Timestamps/stage/outcome/reason.
- Platform/template/contract version.

Do not record:
- Secret values/tokens.
- Database connection strings.
- Raw customer payloads.
- Unnecessary source code or command outputs.
- Personal location or unrelated personal data.
- Keystrokes/screen recordings.

### 25.2. Aggregate by Default

Product dashboards should display by capability/team/service class with a minimum group size. Do not use TTU to rank individual productivity.

### 25.3. Purpose and Access

State clearly that analytics aim to improve self-service journeys and reliability. Raw event access requires role, purpose, and auditing. Pseudonymous ID-to-real-identity mappings should reside in a controlled identity system.

### 25.4. Retention

Raw request timing, aggregated metrics, and security audits have different retention needs. Define TTLs, deletion/aggregation strategies, and legal requirements.

## 26. Data Quality: Keeping Clocks Accurate

Key checks:

- Start/end events exist with correct semantics.
- Event IDs are unique/deduplicated.
- `occurredAt` and `ingestedAt` are distinguished.
- Clock skew/negative durations.
- Request ID is preserved across all adapters.
- End events are emitted from authoritative sources.
- Stage transitions are valid.
- Duplicates/retries are distinguished.
- Pending/unknown are not excluded from the denominator.
- Completion contract version is stored.
- Eligibility/request mix is snapshotted.
- Event counts reconcile with source systems.
- Dashboard freshness and late-event corrections are visible.

### 26.1. Clock Skew

Use server-side timestamps and synchronize clocks across systems. If sources are out of sync, do not calculate cross-system durations with untrusted timestamps; use orchestrator transition times or controlled clock correction.

### 26.2. Missing End Events

If the source reports the resource Ready but the usable event is missing, reconcile from authoritative state. Do not substitute ingestion timestamp as end time.

### 26.3. Late Events

A completion event arriving after the dashboard marked a journey Abandoned must be reconciled using `occurredAt` and the contract. Keep a correction history so metrics remain auditable.

### 26.4. Negative or Implausible Durations

Check event ordering, timezones, clock skew, duplicate requests, and bad correlation. Do not clamp every negative duration to 0 without logging a data quality issue.

## 27. Runbooks When TTU Breaches Thresholds

### 27.1. Requests Waiting Too Long in Approval

1. Identify request age and approver role.
2. Check owner resolution/delegation.
3. Check change windows and policy requirements.
4. Notify/escalate per SLA.
5. Do not bypass approval gates.
6. Record reason and time-to-decision.

### 27.2. Provisioning Queue Growing

1. Check queue depth/age and worker utilization.
2. Check provider throttling/quotas.
3. Categorize by request size/priority.
4. Check for retry storms/poison jobs.
5. Scale workers if downstream capacity permits.
6. Monitor queue p90 and error rates.

### 27.3. Resource Ready but Not Usable

1. Check identity binding.
2. Check network/DNS/routes.
3. Check secret references/permissions.
4. Run verification from consumer context.
5. Identify the adapter/dependency owner.
6. Emit the usable event only after the contract passes.

### 27.4. Dashboard TTU Drops Unexpectedly

1. Check if the start/end contract changed.
2. Check for event loss/ingestion lag.
3. Compare completed, pending, and unknown counts.
4. Inspect request mix and eligibility snapshots.
5. Reconcile with sources of truth.
6. If caused by a data issue, annotate/hold the metric rather than reporting an improvement.

### 27.5. p50 Improves While p90 Worsens

1. Segment by capability/team/region/risk.
2. Inspect queue/approval/access binding tails.
3. Check resource complexity and traffic mix.
4. Check retries/manual interventions.
5. Identify new cohorts or dependency regressions.
6. Prioritize bottlenecks affecting many users and the tail.

## 28. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Stopping clock on API HTTP 202 | Artificially fast reporting | End at usable contract |
| Using provider Ready as usable for all resources | Misses access/integration | Capability-specific verification |
| Measuring only completed requests | Slow pending requests vanish | Pending age/censoring |
| Using only average | Hides tail | p50/p90/p95 + distribution |
| Averaging team p90s | Wrong overall percentile | Calculate from raw population |
| Resetting timer on every retry | Artificially low TTU | Preserve original journey start |
| Not separating queue and processing | Misidentified bottleneck | Stage timing |
| Summing parallel stages sequentially | Wrong duration | Critical path/dependency graph |
| Using browser click as completion | False success | Backend authority |
| Using ingestion time as occurrence | Event lag counted into TTU | Preserve source timestamps |
| Mixing production and staging | Unfair comparisons | Segment by environment/risk |
| Dropping approvals to hit targets | Weakened guardrails | Optimize routing/policy-safe automation |
| Not recording manual interventions | Fake self-service rate | Assisted journey events |
| Treating Unknown as Failed or Success | Skewed metrics | Reconcile and report separately |
| Window too short | False timeouts | Workflow-specific observation |
| Silently changing end conditions | Loss of comparability | Contract/metric versioning |
| Not snapshotting eligibility | Historical denominator shifts | Effective-dated population |
| Optimizing only median | Tail remains poor | p90/p95 and ageing |
| Omitting notification/handoff | User unaware of result | Technical vs. perceived TTU |
| Dashboard lacks freshness | Decisions on stale data | Show data timestamp/quality |
| Measuring individuals for ranking | Privacy/trust harm | Aggregate product analytics |
| No owner per stage | Bottleneck goes unresolved | Stage ownership/action loop |

## 29. Lab Exercise: Measuring TTU for Database Self-Service

**Context:** Rental App provides a database self-service capability for developers. In one week there are 100 valid requests. 82 reach usable verification; 8 are pending, 5 were denied by policy, 3 failed, and 2 were cancelled. Across the 82 completed requests:
- Request-to-accepted: start timestamp.
- Approval wait p90: 24 min.
- Queue wait p90: 10 min.
- Provider provisioning p90: 14 min.
- Access binding p90: 28 min.
- Verification p90: 4 min.
- Request-to-usable p50: 12 min.
- Request-to-usable p90: 58 min.

Some requests became Ready in 10 minutes but took an additional 40 minutes for IAM/network binding to complete.

### 29.1. Task A — Metric Contract

1. Define the start event and end event for database TTU.
2. Distinguish request-to-ready and request-to-usable.
3. Determine the eligible population and outcome breakdown.
4. Specify how to handle denied, failed, cancelled, pending, and unknown.
5. Define the contract version and verification authority.

### 29.2. Task B — Bottleneck Analysis

1. Explain why provider provisioning p90 of 14 minutes is not the only bottleneck.
2. Determine how access binding and approval can affect the tail.
3. Check whether stage durations overlap before summing.
4. Propose three changes to reduce TTU without dropping guardrails.
5. Propose how to monitor pending > 1 hour.

### 29.3. Task C — Instrumentation

1. Design an event envelope with `requestId`, `operationId`, `stage`, `occurredAt`, and `source`.
2. Identify which events are emitted by the IDP API, scheduler, provider, IAM adapter, and verifier.
3. Design reconciliation when the usable event is lost.
4. Handle duplicates/retries and clock skew.
5. Separate technical usable from user notified.

### 29.4. Task D — SLO and Dashboard

1. Propose an SLO target grounded in baseline, without claiming it as a universal standard.
2. Choose primary TTU and diagnostic metrics.
3. Pick p50/p90/p95 appropriate for sample size.
4. Define guardrails for policy, access correctness, and verification.
5. Write a hypothesis to improve access binding p90.
6. Propose privacy-safe segmentation.

### 29.5. Reference Solutions

**Start:** backend accepted event of a valid request, with a canonical request ID. **End:** verifier confirms the database is reachable from the consumer context with the right identity/network contract. **Request-to-ready:** stops at provider Ready; **request-to-usable:** stops after access binding and verification.

The outcome breakdown must preserve all 82 usable, 8 pending, 5 denied, 3 failed, and 2 cancelled. TTU p50/p90 only describe the 82 completed; dashboards must still display pending age and terminal outcome rates. Do not label denied as a provisioning failure.

Access binding p90 of 28 minutes exceeds provider execution p90 of 14 minutes, making it a high-priority investigation area. However, do not sum stage p90s to derive TTU p90 because stage percentiles do not necessarily occur on the same requests and stages may overlap. Analyze per-journey spans/critical paths.

An illustrative SLO could be the share of standard development database requests usable within 30 minutes, validated against baseline and developer needs. Guardrails include unauthorized bindings, policy bypasses, failed connection verifications, and security incidents. An improvement hypothesis could be event-driven binding and parallelization where dependencies allow; verify access correctness before declaring usable.

## 30. Self-Check Questions

**Question 1.** Does an HTTP 202 response from the request API mean the resource is usable?  
**Answer:** No. It only confirms the request was received.

**Question 2.** Should TTU stop when the provider reports Ready?  
**Answer:** Only if Ready itself is the capability's usable contract; access/integration verification usually remains.

**Question 3.** Why is a clear start event needed?  
**Answer:** So journeys share the same starting point and denominators remain meaningful.

**Question 4.** Why are capability-specific end events needed?  
**Answer:** Because usability conditions differ for databases, repositories, and deployments.

**Question 5.** Is TTU the same as API latency?  
**Answer:** No. TTU is end-to-end wall-clock time to a usable outcome.

**Question 6.** Should pending requests be removed from dashboards?  
**Answer:** No. Track pending count/age and censoring.

**Question 7.** Should denied requests be counted as successful completions?  
**Answer:** No. Measure time-to-decision and denial reasons separately.

**Question 8.** Why is p90 useful?  
**Answer:** It reflects the tail and requests slower than the median.

**Question 9.** Can you average each team's p90 to get the platform-wide p90?  
**Answer:** No. Compute on the appropriate raw distribution.

**Question 10.** Does a retry reset TTU?  
**Answer:** No if it belongs to the same journey; keep the original start and attempts.

**Question 11.** How does queue wait differ from processing time?  
**Answer:** Queue wait is waiting to be processed; processing is worker/provider execution time.

**Question 12.** Can you sum durations of two parallel stages?  
**Answer:** Not to derive wall-clock TTU; use the critical path.

**Question 13.** Can event ingestion time replace `occurredAt`?  
**Answer:** No. Distinguish when an event occurred from when analytics received it.

**Question 14.** Is a browser toast sufficient to confirm usability?  
**Answer:** No. An authoritative backend/verification event is needed.

**Question 15.** Why is stage ownership needed?  
**Answer:** To identify which team/system can address the bottleneck.

**Question 16.** Is a long approval wait always a platform failure?  
**Answer:** No; distinguish valid control time from unnecessary routing/friction.

**Question 17.** Should security scans be skipped to hit TTU targets?  
**Answer:** No. Improve orchestration and evidence flow while keeping guardrails.

**Question 18.** Are technical usable and user notified the same?  
**Answer:** No. They can be measured separately to uncover handoff delays.

**Question 19.** What does it mean when p50 improves but p90 worsens?  
**Answer:** Most requests may be faster while the tail is degrading; segmentation/stage analysis is needed.

**Question 20.** Do TTU metrics need versioning?  
**Answer:** Yes. Changing start/end contracts alters comparability.

## 31. Checklist for Tracking Time-to-Usable

- [ ] TTU is defined by capability and user outcome.
- [ ] Start event is canonical with a request/journey ID.
- [ ] End event confirms usability through an authoritative source.
- [ ] Request accepted, provisioned, Ready, accessible, and usable are distinguished.
- [ ] Technical TTU and perceived/handoff TTU are separated when needed.
- [ ] Contract version, owner, and verification method are stored.
- [ ] Queue, processing, approval, dependency, user wait, and verification are separated.
- [ ] Parallel stages are analyzed via critical path.
- [ ] Retries/rework do not reset the original journey clock.
- [ ] Pending/blocked/failed/cancelled/abandoned/unknown are separated.
- [ ] Right-censored requests and pending age appear on dashboards.
- [ ] p50/p90/p95 include sample size and observation window.
- [ ] Aggregate percentiles are never created by averaging group percentiles.
- [ ] Cohorts/segmentation control for service class, environment, risk, and workload mix.
- [ ] SLOs specify eligible population, target, window, and clear exclusions.
- [ ] Guardrails protect policy, security, access correctness, and health.
- [ ] Domain events come from authoritative backend/provider/IAM/verifier sources.
- [ ] `occurredAt`, `ingestedAt`, and source clocks are distinguished.
- [ ] Correlation IDs link request, approval, provision, binding, and verification.
- [ ] Deduplication, late-event reconciliation, and clock-skew checks are implemented.
- [ ] Manual interventions and user input wait are measured separately.
- [ ] Dashboards include outcomes, stage breakdowns, tails, pending age, and freshness.
- [ ] Privacy, purpose, aggregation, access, and retention are defined.
- [ ] Metric changes are versioned/effective-dated without silently rewriting history.
- [ ] Improvement hypotheses have primary metrics and guardrails.
- [ ] TTU is used to improve experience, not incentivize dropping controls.
- [ ] STEP 4/readback does not equate to deployed TTU telemetry/SLOs or academic QA.

## 32. Summary

**Tracking time from request to actual usability** measures how long developers wait to receive a capability they can genuinely use. Request accepted, resource provisioned, or provider Ready are intermediate milestones; the end event must reflect a concrete usable contract, such as a connection test from the consumer context, valid access bindings, or a deployment observed at the target revision and healthy.

A reliable metric requires start/end semantics, eligible populations, journey identity, stage timestamps, authoritative event sources, and handling for pending/failed/unknown states. Analyze wall-clock time, queuing, approvals, provider execution, access binding, verification, retries, and manual interventions. Use p50/p90/p95 and pending age to observe the tail; never rely solely on averages or completed-only durations.

TTU helps locate bottlenecks and set SLOs, but it is never a reason to drop security, approvals, access verification, or data controls. The goal is to reduce unnecessary queues, fix routing, parallelize valid dependencies, improve feedback, and automate safe steps. When time-to-usable drops while verification quality, policy correctness, and developer satisfaction hold steady, the platform is delivering genuine improvement.

When the service catalog and self-service APIs create requests with clear identity/ownership, provisioning workflows emit domain events, IAM/network/verification have stage contracts, analytics stitch the full journey, and dashboards turn tail latency into owner-backed actions, **the Internal Developer Platform becomes an internal product that can prove developers receive the capabilities they need on time and can use them in real work**.
