# Analyzing Wait Times, Handoffs, and Failure Points in Current Workflows

## 1. Viewing Workflows from the Outcomes Developers Need to Achieve

An **Internal Developer Platform (IDP)** is designed as an internal product: developers can discover services via a service catalog, initialize them using templates, provision resources through self-service APIs, and deploy via *golden paths*, while guardrails and operational accountability remain enforced. Before designing a new experience, the platform team must understand where the **current workflow** spends time, across whom accountability is transferred, and why users end up doing rework.

For example, a developer needs to add a database for a service. They might fill out a form in 10 minutes, wait two days for permission review, wait for another provisioning round, and then discover that the connection guide is outdated. If the platform team only measures "database creation time" in the infrastructure system, they may mistakenly conclude the workflow is fast. The user's job ends only when they **can use the resource with the right permissions, compliant policies, and verified connectivity**.

This lesson focuses on three common forms of friction during IDP user-needs discovery:

1. **Wait time:** time when work makes no progress due to queues, permissions, approvals, dependencies, or missing information.
2. **Handoffs:** moments when a person, team, or system transfers responsibility to another party, often introducing lost context and waiting.
3. **Failure points:** steps that produce technical, process, or informational errors causing tasks to fail, retry, or take workarounds.

The goal is to build an **evidence-backed current-state map**, complete with timing data and root causes, to prioritize IDP capabilities based on real outcomes later. This is a product and operational analysis exercise; do not assume every problem must be solved with a portal or automation.

## 2. Properly Defining the Job, Start Point, and End Point

The unit of analysis must be an **end-to-end work item/case**, such as "create a new API in a test environment," "add a database to an existing service," or "deploy a bugfix to production." Each case needs a correlation identifier spanning tickets, repositories, pipelines, and provisioning APIs.

### 2.1. Using Jobs-to-be-Done to Bound Scope

One way to frame it:

> When a service needs data storage, I want a database provisioned with standard permissions, connectivity, and monitoring so I can implement new functionality without manually coordinating across multiple teams.

From there, define:

| Component | Example: Database Provisioning Analysis |
| --- | --- |
| Initiator | Developer responsible for the service |
| Start event | User has a need and initiates the resource request workflow |
| Successful completion | Successful connection to a policy-compliant resource with owner, guidance, and required operational signals |
| Unsuccessful completion | Request is rejected, canceled, or expired, with an identifiable reason |
| Channel scope | Tickets, support chat, portal, API, pipeline, config stores, and manual actions |
| Involved groups | Developers, tech leads, platform engineers, security, and resource operators |
| Exclusions | Duplicate requests, invalid load tests, work canceled before submission, if statistical handling is agreed upon |

**Do not move the endpoint just to make metrics look better.** If developers must manually wire the resource or fix permissions after the API reports "provisioned," measuring only up to provisioning misses the remaining work. You can add sub-milestones like `resource_ready` and `connection_verified` to see how long before the user finishes the system completes its part.

### 2.2. Separating Types of Time

To avoid confusion, use the following definitions:

| Concept | Definition | Example |
| --- | --- | --- |
| **Job lead time** | Elapsed time from start to the defined end state | 08:00 to 15:45 same day = 7 hours 45 minutes |
| **Active / touch time** | Duration when humans or systems are actively processing the work | Filling out request, reviewing, provisioning, testing |
| **Waiting / queue time** | Duration with no useful processing because work is waiting on conditions or resources | Waiting for approval, waiting for worker, waiting for owning team reply |
| **Handoff latency** | From when the sender transfers an actionable request to when the receiver begins execution | Ticket assigned at 09:00, handler starts at 11:00 |
| **Rework time** | Additional active time spent fixing or redoing work that should have succeeded the first time | Fixing manifests because the template used stale configs |
| **Step cycle time** | Time spent passing through a specific step per agreed boundaries, which may include both active and wait time | From when a request enters the provisioning queue to when a result is produced |

For a **sequential workflow with non-overlapping, completely categorized states**, we have:

\[
T_{\text{lead}} = T_{\text{active}} + T_{\text{wait}}
\]

If multiple steps run in parallel, one person waits while another system processes, or data is only partially recorded, **do not simply sum all sub-task durations**: the sum can exceed actual wall-clock time. Instead, calculate lead time from start/end milestones and analyze branches or the *critical path* separately. Also distinguish **calendar hours** from **business hours**: waiting overnight is real time the user is blocked, even if it is not support staff working time.

## 3. Mapping the Current State Before Assigning Causes

Do not start with a list of "we should automate X." Observe two to three recent cases for each path type, including successes, failures, and exceptions; continue sampling until the main variations are clear. Sample across diverse workloads, teams, and policies rather than generalizing from one particularly experienced team.

### 3.1. Minimum Information for Each Step

Record **who does it, what they do, where, what inputs are required, when it starts/ends, what the handoff conditions are, and what evidence exists**. Distinguish the *documented* process from the *observed* process. For instance, an architecture diagram might state users request environments via API, whereas in reality many still message the on-call engineer directly.

| Step Field | Example |
| --- | --- |
| Activity | Review permission to use test database |
| Owner at step start | Security or resource-owning team per policy |
| Channel / system | Ticket, IAM, chat, approval system |
| Required inputs | Service ID, environment, workload identity, owner group, permission request |
| Exit criteria | Approval/rejection decision with rationale and audit trail |
| Impact on failure | Ticket bounced back; developer cannot begin integration |

### 3.2. Swimlane Diagram of a Common Flow

The following diagram illustrates the state **before full self-service**. Every `Wait` and `Fix request` loop must be measured with real timestamps.

```mermaid
flowchart TD
    subgraph DEV[Developer]
      A[Resource need arises] --> B[Find guidance and submit request]
      J[Receive resource details] --> K[Test connection and configure app]
    end
    subgraph APPROVER[Permission Review Group]
      C[Review queue] --> D{Request has complete info?}
      D -->|Yes| E[Review permissions and policy conditions]
      D -->|Missing| F[Request additional info]
    end
    subgraph PLATFORM[Platform Team / Infrastructure System]
      G[Provisioning queue] --> H[Provision resource]
      H --> I[Verify and record metadata]
    end
    B --> C
    F --> B
    E -->|Approved| G
    E -->|Denied| R[End with rejection reason]
    I --> J
    K --> L{Usable for intended purpose?}
    L -->|Yes| M[Complete job]
    L -->|No| N[Investigate error, update, and retry]
    N --> K
```

This diagram prompts questions: "Who receives the request after B?", "Why does C have to wait?", "How many times does F loop back?", "Did K fail due to provisioning, connection permissions, or documentation?". Do not conclude causality just because an arrow looks long; verify against data.

### 3.3. Combining Multiple Observation Sources

- **Event-based interviews:** ask users to recount or walk through the *most recent time* they did the job, including steps where they had to ask others.
- **Tickets / change records:** examine creation, assignment, status transitions, bounce-backs, work start, and closure timestamps.
- **CI/CD, Git, API, and audit logs:** inspect actual command runs, failed steps, retries, and approving users/groups.
- **Telemetry and event traces:** capture timestamps when requests enter queues, workers start, provisioning completes, and verification succeeds.
- **Observing newcomers:** surface tacit knowledge missing from an experienced engineer's diagram.

Tools may use different timestamps, time zones, identifiers, and status conventions. Before computing metrics, normalize timestamps (prefer UTC in logs), establish event ordering, and define data joins. Do not assume ticket closure time always equals when the developer successfully uses the resource.

## 4. Analyzing Wait Time with a Concrete Timeline

Suppose an **illustrative** test database provisioning case goes through these milestones on the same day with no parallel steps:

| Time Interval | Classification | Activity / State | Minutes |
| --- | --- | --- | ---: |
| 08:00–08:15 | Active | Developer prepares and submits complete request | 15 |
| 08:15–10:15 | Wait | In permission review queue | 120 |
| 10:15–10:35 | Active | Authorized reviewer checks and approves | 20 |
| 10:35–13:05 | Wait | Request approved, waiting for provisioning capacity | 150 |
| 13:05–13:50 | Active | Platform system/team provisions and checks output | 45 |
| 13:50–14:50 | Wait | Waiting for workload identity config to sync | 60 |
| 14:50–15:30 | Active | Developer integrates, tests connection, and verifies permissions | 40 |
| 15:30–15:45 | Active | Confirm completion criteria, update status | 15 |

Direct calculations from the milestones above:

- **Lead time:** 08:00 to 15:45 = **465 minutes (7 hours 45 minutes)**.
- **Active processing:** 15 + 20 + 45 + 40 + 15 = **135 minutes (2 hours 15 minutes)**.
- **Wait time:** 120 + 150 + 60 = **330 minutes (5 hours 30 minutes)**.
- **Wait share:** 330 / 465 ≈ **71%** of lead time.
- **Largest wait segment:** provisioning queue, **150 minutes**; not yet enough evidence to say whether the root cause is server shortage, quota, or on-call schedule.

Notably, automating the developer's request form from 15 minutes down to 5 minutes would reduce lead time in this example by at most 10 minutes if everything else stayed the same. Meanwhile, investigating the 150-minute provisioning wait and 120-minute approval wait could unlock much larger gains. This is an illustrative calculation for **a single case**, not an organization-wide impact forecast.

### 4.1. Distinguishing Types of Waits

| Wait Type | Signs | Questions to Investigate |
| --- | --- | --- |
| Waiting for approver | Unassigned or large approval backlog | Is approval required for this request type? Do reviewers know it's waiting? |
| Waiting for capacity | Workers, quota, environments, or on-call unavailable | Is it a capacity shortage or inefficient scheduling? |
| Waiting for information | Request bounced back for missing metadata, permissions, or criteria | Do forms/templates provide complete guidance upfront? |
| Waiting for dependent systems | IAM, network, registry, CI/CD incomplete | Can dependency status and timeouts be measured? |
| Waiting for coordination | Team A finished, Team B hasn't picked up the work | Is there a clear owner/handoff point? |
| Intentional wait | Change windows, safety gates, release limits | Can it be scheduled ahead of time or give an expected completion time? |

Not all wait time is "waste." Waiting for safety checks, policy verification, or release windows can be necessary controls. Analysis aims to distinguish **waiting due to valid principles from waiting due to poor execution**, then find ways to reduce friction without dropping safeguards.

## 5. Locating Handoffs and Measuring Information Loss

A **handoff** occurs when responsibility for advancing work transfers to another person, team, tool, or system. A handoff is not just "ticket sent": the receiver must know what task they own, have enough information to start, and have a way to return results.

### 5.1. Recording Pre- and Post-Handoff Boundaries

Example handoff from developer to platform team during database provisioning:

| Component | Verification Question |
| --- | --- |
| Sender / receiver | Who sends the request? Who takes over next? |
| Input data | Are service ID, owner, environment, workload type, quota, and required permissions included? |
| Acceptance criteria | Which requests qualify for the queue, and which must be returned? |
| Status and timestamps | Are sent, received, acknowledged, work-started, and completed times recorded separately? |
| Feedback | Does the requester see errors, rejection reasons, and next steps? |
| Escalation path | When exceeding target time or hitting unclear errors, who is paged for support? |

**From assignment to work start** is *handoff latency*; **from submission to confirmed receipt** is *acknowledgment latency*. The two are not the same. A bot replying "request received" immediately does not mean work has started.

### 5.2. High-Risk Handoff Patterns

- **Contractless handoff:** the sender does not know what information to provide, causing multiple bounce-backs.
- **Untraceable-channel handoff:** requests sent via direct messages are hard for others to take over when the handler is absent.
- **Ownerless handoff:** both teams assume the other is responsible; work stalls.
- **Context-stripped handoff:** ticket contains a resource ID but lacks service ID or error logs; the receiver has to ask again.
- **Mismatched-status handoff:** API reports completed while application connectivity or permissions are still unusable.
- **Policy-drift handoff:** a request was approved under an old policy version and needs clarity on whether re-review is required.

You do not need a goal of "zero handoffs" at all costs. Some steps require transferring ownership. A better goal is to **eliminate unnecessary handoffs and give remaining handoffs clear contracts, status, and accountable owners**.

### 5.3. Measuring Handoffs with Data

Useful metrics include:

| Metric | Calculation / Perspective |
| --- | --- |
| Handoffs per case | Number of owner or responsible-group transfers per task |
| Pickup wait time | `started_at - assigned_at`, when both timestamps are valid |
| Bounce-back rate | Resubmissions due to missing/incorrect info divided by total corresponding handoffs |
| Unprocessed reassignments | Count of owner changes with no resolution action in between |
| Unknown-owner rate | Share of stalled requests without a valid assigned person/group |
| Exception handling time | From when an exception is identified to when a decision and next action occur |

When interpreting, compare within **equivalent task cohorts**. A production request with mandatory policy review cannot be directly compared to a small test database request.

## 6. Classifying Failure Points, Rework, and Workarounds

Failure points are not just exceptions in logs. For IDP users, "could not find the right template," "don't know which team owns the service," "provisioned but cannot connect," and "pipeline retried three times" are all forms of job failure.

### 6.1. Error Taxonomy by Verifiable Cause

| Error Category | Examples | Evidence to Collect |
| --- | --- | --- |
| **Discovery & docs** | Template not found, docs describe outdated workflow | Catalog search queries, doc links, task observation |
| **Inputs & contracts** | Service missing owner, wrong environment name, unclear quota | Validation errors, ticket bounce counts, actual schemas |
| **Identity & permissions** | Workload not allowed to read secret / write resource | IAM/policy decisions, denial audit events, sync timestamps |
| **Infra / dependencies** | Worker stuck in queue, registry or network error, resource out of quota | Error logs with correlation ID, queue metrics, dependency status |
| **Automation & templates** | Non-idempotent script, incompatible pipeline change | Pipeline runs, template versions, config diffs |
| **Handoffs & support** | Routed to wrong team, unclear handler, ticket closed prematurely | Assignment history, discussions, pickup and closure timestamps |
| **Observability & verification** | Resource says ready yet app cannot connect; missing logs | Health checks, app logs, task completion traces |
| **Process / exceptions** | Valid request falls outside golden path with no handling path | Exception reasons, decision times, execution outcomes |

Establish consistent error codes, e.g., `INVALID_REQUEST`, `POLICY_DENIED`, `CAPACITY_UNAVAILABLE`, `DEPENDENCY_TIMEOUT`, `TEMPLATE_MISMATCH`, `OWNER_UNKNOWN`, `VERIFICATION_FAILED`. An error can have different **symptoms** and **root causes**; do not assign root cause solely from a surface error code.

### 6.2. Distinguishing Failure, Retry, Rework, and Abandonment

A case may retry the provisioning step due to a timeout and still finish successfully. Therefore, define:

- **Failure event:** a single execution attempt that does not achieve the required outcome.
- **Retry:** re-executing the same step after an error or uncertain state.
- **Rework:** redoing work to fix faulty or incomplete outputs; may spawn multiple new steps.
- **Reopen:** a request marked complete that must be reopened because it was not truly resolved.
- **Abandonment:** the user gives up before reaching the outcome, potentially switching to an out-of-band workaround.
- **First-pass success:** a case reaching the end-to-end outcome on its first pass through the standard workflow without fixes/retries per agreed definition.

Do not count each retry as a "new request," as doing so corrupts both the denominator and success rate conclusions. Record `case_id` for the job and `attempt_id` for each execution attempt.

### 6.3. Blameless Root-Cause Investigation

Example observation: "40% of database provisioning tickets are bounced back for missing owner info." This is an **illustrative assumption**, to be replaced by real data. You can ask sequentially:

1. Why was the ticket bounced back? Missing a valid owner.
2. Why didn't the developer enter the owner? The form didn't enforce picking a registered service.
3. Why didn't the form use service IDs? Ticketing and the service catalog weren't integrated.
4. Why weren't they integrated? Catalog data lacked an owner and a stable API contract.
5. Where should the fix land? Sync service identities and input validation, then verify whether bounce-backs drop.

This *5 Whys* chain is only an investigation guide; verify with data and discussions with system maintainers. Multiple causes may contribute simultaneously: hard-to-find docs, stale catalog data, wrong schemas, or unclear permissions. Represent complex issues as a cause tree and prioritize actionable causes.

## 7. Designing Event Data to Reconstruct Workflows

Reliable measurement requires **correlating events belonging to the same job**, even as it spans multiple tools. A minimal event model includes:

| Field | Purpose |
| --- | --- |
| `case_id` | Stable identifier of the end-to-end job |
| `event_id` | Deduplicate events during ingestion |
| `occurred_at` | Timestamp when the event actually happened, with time zone |
| `event_type` | E.g., `requested`, `assigned`, `started`, `waiting`, `rejected`, `retried`, `verified`, `completed` |
| `stage` | Current stage: `approval`, `provision`, `connection_check`, etc. |
| `owner_group` | Group accountable at that point in time |
| `state` | Current processing state, e.g., `active`, `waiting`, `finished` |
| `reason_code` | Standardized reason for wait/error/rejection |
| `attempt_id` | Distinguish execution attempts and retries |
| `service_id`, `environment` | Segment by workload and environment |
| `correlation_id`, `source_system` | Link tickets, pipelines, APIs, and audit logs |

**Illustrative** event example:

```json
{
  "event_id": "evt-5c81",
  "case_id": "case-1042",
  "occurred_at": "2026-11-10T03:35:00Z",
  "event_type": "waiting",
  "stage": "provision",
  "state": "waiting",
  "owner_group": "platform-operations",
  "reason_code": "CAPACITY_QUEUE",
  "attempt_id": "attempt-1",
  "service_id": "payments-api",
  "environment": "staging",
  "correlation_id": "trace-7f2a",
  "source_system": "provisioning-api"
}
```

`case_id` and `correlation_id` serve different purposes: one case can trigger multiple API calls/pipeline traces. Relying solely on per-HTTP-request trace IDs cannot reconstruct the full user journey. When multiple events share the same timestamp, add a monotonic sequence or tie-breaking rule to reliably reconstruct timelines.

### 7.1. States Must Have Clear Semantics

Do not collapse all unfinished states into `pending`. Separate them into:

- `queued`: valid request has entered the queue without an assigned worker/handler yet.
- `blocked`: missing input or dependency needing resolution by another party.
- `active`: actively being processed according to each system's definition.
- `awaiting_approval`: waiting for a control decision.
- `verifying`: preliminary output exists but end-to-end verification is incomplete.
- `completed`, `rejected`, `cancelled`: terminal states, with distinct criteria.

Every state has a start timestamp and must have an end event or a rule for handling **open intervals** at reporting time. For parallel work, store states per **branch** and compute duration along the critical path rather than forcing everything into one simple sequence.

### 7.2. Example Analysis from State Transition Records

Suppose the table `workflow_state_transitions` stores **one row per start of a new state** with `case_id`, `stage`, `state`, `occurred_at`, `sequence_no`; within each case only one state is active at a time. The following PostgreSQL query sums durations between consecutive transitions:

```sql
WITH intervals AS (
    SELECT
        case_id,
        stage,
        state,
        occurred_at AS interval_start,
        LEAD(occurred_at) OVER (
            PARTITION BY case_id
            ORDER BY occurred_at, sequence_no
        ) AS interval_end
    FROM workflow_state_transitions
)
SELECT
    stage,
    state,
    COUNT(DISTINCT case_id) AS case_count,
    ROUND(
        SUM(EXTRACT(EPOCH FROM interval_end - interval_start)) / 60.0,
        1
    ) AS total_minutes
FROM intervals
WHERE interval_end IS NOT NULL
  AND interval_end >= interval_start
GROUP BY stage, state
ORDER BY stage, state;
```

This query does **not** automatically handle open cases, late-arriving events, parallel branches, missing timestamps, retries without new states, or unlogged gaps. Those issues must be addressed in the data pipeline or analytical rules before using results for decisions. Focus on verifying event log accuracy rather than treating summed minutes as absolute truth.

### 7.3. Privacy and Observation Boundaries

Record only the team and resource identifiers necessary for measurement; minimize personal data, source code contents, secrets, and access credentials. Logs must not contain tokens, passwords, sensitive connection strings, or user payloads. Only authorized groups should view case-level events; management reporting should prioritize aggregated data and avoid turning friction measurement into individual performance rankings.

## 8. Core Metrics and How to Read Them Correctly

To locate bottlenecks, inspect a **set of metrics** segmented by job type and user group:

| Metric | Definition | Answers |
| --- | --- | --- |
| End-to-end lead time | `completed_at - started_at` for cases completed per definition | How long does it take to reach the user outcome? |
| P50/P90 lead time | Median and 90th percentile lead time for the same cohort | What do typical users and long-wait users experience? |
| Total waiting time / wait share | Sum of wait state intervals; `wait / lead` when validly partitioned | At which step is most time lost? |
| Handoff latency | Time from task assignment to when the receiver starts work | Which handoffs create queues? |
| Handoffs per case | Count of responsible group transfers | How many boundaries does the workflow cross? |
| Completion rate | Successful cases / total valid started cases in the same observation window | How many jobs actually finish? |
| First-pass success rate | Cases succeeding without rework/retry per definition / eligible cases | Which steps routinely require rework? |
| Retry / reopen rate | Cases with retries/reopens / relevant cases | Are failures hidden by premature completion statuses? |
| Time from failure to recovery | From when failure is detected until work resumes or ends | Do teams resolve obstacles effectively? |
| Support tickets per task | Related tickets / end-to-end cases | Does self-service genuinely reduce help requests? |

### 8.1. Avoiding Common Statistical Pitfalls

**Averages hide long tails.** Many requests finish in 15 minutes while a few take days. Also report P50, P90, threshold breach rates, and distribution charts. Compute percentiles **per case** before aggregating; do not sum step-level P90s to derive end-to-end P90.

**Cohorts must be comparable.** Compare staging work with staging work, similar workload types, and equivalent policies. If this week had more complex data migrations, overall lead time may rise even if every individual workflow improved.

**Be careful with unfinished work.** Sampling only completed cases biases results toward fast tasks. Separately report backlog age, open case counts, blocked time, and how *censored* cases are handled. For before/after comparisons, keep the observation window and completion criteria consistent.

**Do not incentivize premature ticket closure.** If teams are rewarded for ticket closure time, systems may mark "completed" before the developer has tested connectivity. Also measure user verification outcomes and reopen rates.

### 8.2. Queues, Throughput, and Capacity Limits

In a relatively stable system, **Little's Law** gives the approximate relationship:

\[
L = \lambda W
\]

Where `L` is the average number of work items in the system, `λ` is the average completion rate, and `W` is the average time an item spends in the system, under the same measurement boundaries and stability assumptions. If incoming work stays steady while backlog grows, examine processing capacity, prioritization mechanisms, and wait steps; simply adding more ticket intake channels does not guarantee higher throughput.

Note that this relationship does not identify root causes, does not apply directly to very short samples or rapidly changing systems, and does not replace variance analysis and per-task safety checks.

## 9. Finding Bottlenecks from Data, Not Just Diagrams

A **bottleneck** is a step or resource limiting workflow throughput within the scope under consideration. It can be processing capacity, approval policy, input quality, or technical dependencies. Do not assume the longest-duration step is always the overall bottleneck, because parallel branches exist and different jobs can hit different critical paths.

### 9.1. A Repeatable Analysis Workflow

1. **Select cohort:** e.g., "staging database requests across both portal and tickets in the last four weeks."
2. **Reconstruct per-case timelines:** stitch events, flag missing data, and deduplicate records.
3. **Segment:** split by request type, user group, environment, complexity, and exceptions.
4. **Aggregate:** compute P50/P90 lead time, wait time per step, handoff counts, retries, and abandonment rates.
5. **Cross-check with observation:** read long-tail cases, interview doers and handoff receivers to learn why.
6. **Formulate hypotheses:** state a testable bottleneck mechanism; avoid claiming "Team A is slow" without data.
7. **Pick one small change:** improve guidance, data contracts, queues, automation, or status visibility; re-measure full outcomes and guardrails.

### 9.2. Improvement Opportunity Template

| Field | Illustration |
| --- | --- |
| Job | Create staging database for a registered service |
| Observation | In many cases, waiting for an approver takes longer than provisioning |
| Evidence needed | Distribution of `assigned → decision` duration, share eligible under standard policy, reason codes |
| Hypothesis | For low-quota requests from authorized teams, decisions can be automated via policy |
| Pilot intervention | Self-service API enforcing standard permissions and quotas, recording audit; exceptions still reviewed |
| Expected outcome | Reduced lead time and handoffs for the eligible cohort |
| Guardrails | No increase in misgranted permissions, quota overruns, or ownerless resources |
| Verification method | Compare same cohort before/after or pilot with an appropriate comparison group |

An improvement opportunity may simply be **surfacing status** and remediation hints right where users work. Even before a job's runtime can be shortened, removing status ambiguity can reduce status-check messages, futile retries, and increase trust in the platform.

## 10. Translating Findings into IDP Design

Once evidence is gathered, map bottlenecks to platform capabilities while keeping the **end-to-end outcome** as the acceptance criterion:

| Current-Workflow Finding | Product Direction to Test | What to Measure Post-Change |
| --- | --- | --- |
| Time lost finding owners and service creation standards | Service catalog, owner metadata, and workload guidance | Time to find info, wrong-team inquiries, owner accuracy |
| Copy/paste initialization causes config errors | Versioned software templates with upfront validation | First-pass success rate, config errors, time to first deploy |
| Resource requests rely on manual tickets | Self-service API for standard requests with automated quota and permission checks | Lead time, success rate, tickets per 100 tasks, policy violations |
| Divergent team pipelines hard to debug | CI/CD golden path, contextual errors, rollback path | Time to verified deploy, retry and error recovery rates |
| Approval waits lack progress visibility | Workflow status, transparent criteria, owner, and notifications | Handoff latency, support inquiries, open request age |
| Late policy checks cause heavy rework | Policy as code, early checks in templates/pipelines | Errors caught per stage, rework time, audit results |
| Resource says ready but is unusable | Output contract checks, secret references, and health verification | Connection verification rate, reopens, post-provisioning operational errors |

A golden path should cover **the full sequence of frequently executed actions** from when a user need arises to a verifiable outcome. Advanced users can invoke APIs/CLIs; newcomers can discover via the portal. Choose channels suited to the job rather than using screen count as a success measure.

### 10.1. Self-Service Still Requires Guardrails

A well-designed self-service request can branch as follows:

```mermaid
flowchart TD
    A[Developer submits request via portal / CLI / API] --> B[Validate data and identity]
    B --> C{Valid and within standard policy?}
    C -->|Invalid| D[Return error with remediation guidance]
    C -->|Needs exception| E[Approval flow with owner and status]
    C -->|Yes| F[Provision with status tracking]
    E -->|Approved| F
    E -->|Denied| G[Return reason and next steps]
    F --> H[Verify resource, permissions, and metadata]
    H --> I{Outcome meets requirements?}
    I -->|Yes| J[Complete and provide operational guidance]
    I -->|No| K[Notify error, safe retry, or rollback]
```

Automated flows need permission boundaries, quotas, idempotency, audit logs, error states, recovery mechanisms, and handling for uncertain outcomes. Removing an approval step is justified only when **conditions are guaranteed by appropriate controls**; never use speed as an excuse to drop safety guardrails.

## 11. Measuring Post-Intervention Impact and Avoiding Local Optimization

An improvement experiment should specify a **baseline**, eligible cohort, planned change, success criteria, guardrail metrics, and observation window. Example:

| Item | Experiment Example |
| --- | --- |
| Target segment | Developers provisioning staging databases within standard quota |
| Change scope | Automate standard requests, expose status and error remediation steps |
| Primary metric | P50/P90 time from request start to verified connection |
| Secondary metrics | Handoff count, rate of requests needing extra info, support tickets per case |
| Guardrails | Misgranted permission rate, quota overruns, orphaned resources, provisioning failures, and reopens |
| Separate analysis | Exception requests, newly onboarded teams, major workload or policy shifts |

**Measure the entire journey**, not just self-service API response latency. An API can return `202 Accepted` in milliseconds while provisioning still waits a long time and the developer lacks usable connectivity. API response latency is a separate technical metric; the user experience metric must extend to the verified outcome.

When an automated step becomes faster, check whether the queue simply **shifted** downstream: higher request volume might turn IAM, DB quotas, or the SRE team into the new bottleneck. Also account for failed and abandoned cases; measuring only completed successes inflates results.

### 11.1. Distinguishing Efficiency from Operational Accountability

A good intervention increases developer autonomy **while** reducing repetitive support and preserving reliability. If tickets shift from the platform team to the security team, total support cost may not drop. If provisioning is fast yet resources lack owners or revocation, cost and risk may climb. Therefore, also measure cross-team support load, metadata completeness, policy results, and resource lifecycles.

Do not use these measurements to rank individuals by ticket count or handling time. The purpose of an IDP is to diagnose issues in the **work system**, handoff conditions, and user experience to improve the product.

## 12. Practice Exercise: Investigating a Journey Before Designing a Golden Path

**Scenario:** a team wants to reduce the time to "create a new HTTP service with a staging deployment pipeline and dashboard." Currently the process spans a repository template, CI, deploy permission requests, environment configuration, and observability linking.

Follow these steps:

1. **Define case and outcome:** from when a developer starts initialization to when the service deploys to staging successfully, has an owner, and exposes logs/metrics.
2. **Sample:** pick several recent journeys from different teams and experience levels; include failure cases or manual fallbacks.
3. **Map current state:** list steps, systems, owners, inputs, timestamps, handoffs, and rework loops; note missing data.
4. **Build timeline table:** for each case, compute lead time, active/waiting intervals, team transfer counts, retries, and verified completion time.
5. **Pick two suspected points:** e.g., waiting on deploy permissions and wrong configuration docs; gather evidence to confirm or refute.
6. **Propose an experiment:** e.g., a new template checking owner upfront or automated staging permissions within standard policy; state expected impact and guardrails.
7. **Define evaluation:** P50/P90 end-to-end lead time, first-pass success rate, support requests, and policy/permission error rate post-change.

### Ready-to-Use Results Table Template

| Case | Cohort | Lead Time | Largest Wait | Handoffs | Errors / Rework | Final Outcome | Data Confidence |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| A | New developer, staging | 8 hours | Deploy permission wait | 4 | Missing owner | Verified success | Medium: missing review start timestamp |
| B | Experienced developer, staging | 2 hours | Runner wait | 2 | None | Verified success | High: pipeline and ticket logs available |
| C | New developer, staging | Unfinished | Ticket reply wait | 3 | Template config error | Open | Medium: only verbal account for initial steps |

Numbers in the table are **illustrative data**, not a real company baseline. Do not average lead time across the three cases as though C had finished; case C must be represented as open work with its age analyzed separately.

## 13. Current-State Analysis Output Checklist

A discovery round ready for decision-making should include:

- [ ] One or more **clear JTBDs**; start/end points tied to the outcome developers need.
- [ ] An **observed process map**, including manual channels, exceptions, and parallel branches.
- [ ] An event table with `case_id`, timestamps, states, owners, wait/error reasons, and missing data flagged.
- [ ] Statistics for **lead time, wait time, handoffs, retries/rework, and completion** across comparable job cohorts.
- [ ] Long-wait or failed cases reviewed with logs and conversations with involved people.
- [ ] Each bottleneck backed by **evidence, root-cause hypotheses, and confidence level**.
- [ ] Prioritized improvement opportunities with **expected impact, reach, dependencies, costs, and guardrails**.
- [ ] A before/after measurement plan across the **entire journey**, including failed and open cases.

For **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, analyzing wait times, handoffs, and failure points bridges developer needs to design decisions for the **service catalog, templates, self-service APIs, guardrails, and golden paths**. Only by measuring from genuine need to verified outcome can the platform team distinguish which steps truly cause friction, which improvements create value, and whether productivity rises while preserving operational accountability.
