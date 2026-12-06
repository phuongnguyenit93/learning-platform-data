# Identifying Critical Journeys to Measure Availability and Response Time

A developer needs to create a new service before a review meeting. They open the Internal Developer Platform (IDP), find a suitable template, register the service in the catalog, create a repository, provision a database, deploy to staging, and then check the dashboard. The home page still opens quickly and the control plane pods are all Ready, yet the database creation operation keeps spinning in the Pending state. Another day, the developer can create a service, but cannot fetch credentials or deploy because the policy engine responds slowly. Individual components may report healthy while **the journey the user needs to complete is failing**.

Measuring portal uptime or control plane CPU does not answer the key question: can developers complete their work within a reasonable time? An IDP is an internal product that enables developers to self-serve service creation, resource provisioning, and deployment through golden paths. Therefore, platform reliability must be viewed through real journeys: discovering capabilities, creating services, provisioning resources, deploying, accessing secrets, observing, recovering, and retiring resources.

In the **Platform Reliability** chapter, this lesson identifies the critical journeys to measure, decomposes them into steps and dependencies, builds availability and response time SLIs, selects percentiles, defines SLOs and error budgets, and designs synthetic checks, dashboards, alerts, and end-to-end testing. Example metrics, thresholds, APIs, and configurations are learning models; they must be tuned to the service catalog, architecture, user population, and criticality of your actual IDP.

## 1. Measure User Journeys Instead of Only Component Status

An IDP typically has many components: portal, API gateway, identity provider, service catalog, template renderer, Git provider, policy engine, workflow orchestrator, secret manager, cloud/Kubernetes provider, deployment controller, and observability backend. Each component can have its own dashboard, but developers do not buy or use individual components independently. They want to **complete a task with a clear outcome**.

| Measurement perspective | Example | Question answered |
|---|---|---|
| **Component health** | API pod Ready, database CPU, queue depth | Does a component show signs of abnormal operation? |
| **API availability** | Ratio of endpoint requests returning a valid response | Does the API accept and process requests? |
| **Workflow availability** | Ratio of database creation requests reaching terminal success within deadline | Can the developer complete the job? |
| **Journey availability** | Ratio of journeys reaching the expected outcome from start | Do users achieve the end-to-end outcome? |
| **Journey latency** | Time from initiating action to usable outcome | How long do users have to wait? |
| **Business/product outcome** | Time from idea to first running service | Does the IDP help developers work faster? |

An API returning HTTP 202 Accepted may have accepted the request while the resource has still not been provisioned. A portal page returning HTTP 200 may only load the shell while the service catalog data fails. A deployment controller may operate normally while the pipeline cannot pull an artifact. Therefore, **component availability is necessary evidence, but it does not replace journey outcome**.

### 1.1. Start from the Job the Developer Wants to Complete

Describe each journey with an action verb and an observable outcome:

- Find a suitable service or template and understand who owns it.
- Create a new service with the right repository, metadata, and access permissions.
- Provision a database, queue, bucket, or namespace according to policy.
- Deploy a new version to a chosen environment.
- View rollout status and verify the serving version.
- Find a service's logs, metrics, traces, and runbooks.
- Perform an authorized rollback or remediation.
- Clean up preview environments and temporary resources at end of lifecycle.

A journey needs a **starting point, eligibility criteria, final outcome, deadline, failure scope, and actor**. Without defining the outcome, meaningful SLIs cannot be computed.

### 1.2. Three Types of Health Must Not Be Mixed

1. **Platform health:** Are the IDP and shared dependencies operating?
2. **Journey health:** Did the actor complete the task within the committed scope and time?
3. **Workload health:** Is the service created by the developer working well for end users?

The IDP can be healthy while a newly deployed workload fails; a workload can be healthy while the IDP portal is experiencing an outage. Dashboards must keep these three perspectives separate and link them via service identity, deployment ID, workflow ID, and timestamps.

## 2. Building an Inventory of Critical Journeys

Not every operation has the same level of criticality. A request to view the template list does not have the same impact as provisioning a production database or deploying an emergency fix.

### 2.1. Common IDP Journeys

| Journey | What the user wants to achieve | Measurable final outcome |
|---|---|---|
| **Discover service/template** | Find capability, owner, and documentation | Relevant results load and can be opened |
| **Create service** | Initialize a new service | Catalog record and repository created, valid permissions/owner |
| **Provision resource** | Provision database, queue, storage, namespace | Resource Ready, catalog synced, secure credentials issued |
| **Configure service** | Set policies, secrets, environment, and dependencies | Configuration validated and effective |
| **Build and deploy** | Deliver artifact to an environment | Rollout succeeded, desired version verified |
| **Promote release** | Move version across environments/approvals | Promotion approved and workload serving right version |
| **Observe service** | Open dashboards/logs/traces | Data properly scoped, fresh, and accessible |
| **Recover service** | Roll back or run authorized action | Workload recovered and SLIs verified |
| **Retire service** | Delete or archive service/resources | Cleanup completed, no orphaned resources left |
| **Create preview** | Obtain temporary environment for a pull request | Preview ready before deadline and cleaned up per TTL |

### 2.2. Selecting Critical Journeys by Criteria

Evaluate each journey based on:

- **Frequency:** How many developers/teams use it?
- **Impact:** If it fails, how many people are blocked and what work stops?
- **Urgency:** Is it tied to incidents, releases, or business deadlines?
- **Substitutability:** Is there a safe, supported alternative path?
- **Blast radius:** Does a failure here affect one service or an entire tenant/organization?
- **Tolerance time:** How long can users wait before their work is significantly disrupted?
- **Recoverability:** Is retrying safe, or does it risk creating duplicate resources/costs?

An initial prioritization matrix:

| Journey | Frequency | Impact on failure | Suggested criticality level |
|---|---|---|---|
| Login/identity | Very high | Blocks almost all operations | Tier 0 |
| Service catalog read | High | Hinders onboarding and discovery | Tier 1 |
| Create service | High | Blocks initializing new work | Tier 1 |
| Provision resource | High | Blocks service readiness | Tier 1 |
| Deploy/rollback | Very high during release/incident | Blocks changes or recovery | Tier 0/1 |
| Observe service | High, especially during incidents | Loss of diagnostic capability | Tier 1 |
| Preview environment | Medium/high | Affects developer workflow | Tier 2 |
| Retire service | Lower, but carries risk | Resource leak or data loss | Tier 1/2 |
| Read documentation | High | Workarounds may exist | Tier 2 |

Tiers are only an internal classification method. Criteria and support hours must be defined per tier; do not infer SLOs solely from the tier name.

## 3. Defining Personas, Starting Points, and Final Outcomes

One journey can be used by multiple personas with different permissions and expectations.

| Persona | Goal | Common journeys |
|---|---|---|
| **Application developer** | Create services and deploy quickly | Discover → Create → Provision → Deploy |
| **Service owner** | Manage metadata, policies, and readiness | Catalog → Configure → Observe → Retire |
| **On-call engineer** | Restore service | Login → Find service → Diagnose → Rollback |
| **Platform operator** | Operate control plane and provider integrations | Platform dashboard → Triage → Mitigate |
| **Security approver** | Review sensitive permissions/approvals | Review request → Approve/deny → Audit |
| **Engineering manager** | Track onboarding, reliability, and adoption | Catalog reports → Journey metrics → SLO review |

The same journey may have different SLIs depending on the actor. For example, a developer with staging permissions can create a database automatically; a production database requires approval. If both are aggregated together without grouping, latency will reflect both human approval wait time and platform provisioning performance.

### 3.1. Defining a Journey Contract

Each journey needs a minimal contract:

~~~yaml
journey:
  id: provision-managed-database
  owner: developer-platform
  primaryActor: application-developer
  startEvent: resource.request.accepted
  successEvent: resource.ready-and-catalog-synced
  failureEvents:
    - resource.provision.failed
    - resource.provision.timed-out
    - resource.provision.cancelled
  expectedScope:
    environments: [development, staging, production]
    resourceTypes: [postgresql]
  deadlineSeconds:
    development: 300
    staging: 600
    production: 1800
  exclusions:
    - request-rejected-by-user-policy-before-acceptance
    - explicitly-cancelled-by-requester
  dimensions:
    - environment
    - resource_type
    - region
~~~

This is a pseudo-schema. The platform must define event semantics, versions, timestamp authority, retry/dedup behavior, and how cancelled requests or requests requiring approval are handled.

### 3.2. Choosing a Fair Starting Point

You can measure from:
- The moment the user clicks Submit.
- The moment the API authenticates and accepts the request.
- The moment the workflow is enqueued.
- The moment a worker starts execution.

Do not choose a start time just because it makes latency look better. For user experience, you generally need to measure from **user action/accepted request**; for provisioning engine performance, queue wait and execution duration can be measured separately.

## 4. Decomposing a Journey into Steps and Dependencies

An IDP journey is a sequence of synchronous and asynchronous steps. Diagramming helps identify measurement points, where timeouts can occur, and dependencies that can increase latency.

### 4.1. Example Service Creation Journey

~~~mermaid
flowchart LR
    A["Developer submits request"] --> B["Authenticate and authorize"]
    B --> C["Validate template and policy"]
    C --> D["Create catalog entity"]
    D --> E["Create repository"]
    E --> F["Configure CI and secrets"]
    F --> G["Generate initial deployment"]
    G --> H["Run smoke checks"]
    H --> I["Service ready and discoverable"]
~~~

If each step takes time \(t_i\), total end-to-end time is:

\[
T_{\text{journey}} = \sum_{i=1}^{n} t_i + \sum_{j=1}^{m} w_j
\]

Where \(w_j\) is wait time for queues, approvals, providers, or retries. Queue wait and approval wait must not be dropped from the overall experience just because they do not consume CPU.

### 4.2. Classifying Each Step

| Step | Type | Measurement point | Owner/Dependency |
|---|---|---|---|
| Authenticate | Sync | Auth duration, failure rate | Identity provider |
| Validate policy | Sync | Decision latency, deny reason | Policy engine |
| Create catalog entity | Sync/async | API + persistence completion | Catalog |
| Create repository | Async | Queue wait, provider duration, outcome | Git provider |
| Provision resource | Async | Queue wait, provider operation, Ready time | Cloud/Kubernetes provider |
| Deploy | Async | Build, scheduling, rollout, health check | CI/CD + runtime |
| Verify outcome | Sync/async | Smoke check and catalog reconciliation | Service/platform |

Steps can run in parallel; in that case, total latency is not simply the sum of all durations. Journey traces should represent the dependency graph and critical path to find the segment that governs completion time.

### 4.3. Critical Path and Fan-Out

If service creation concurrently creates a repository, secret namespace, and CI pipeline, the journey may wait for all branches. Completion time is dominated by the slowest branch plus sequential steps. Measure:
- Total elapsed time.
- Per-step duration.
- Queue wait.
- Provider execution.
- Retry/backoff.
- Critical-path duration.
- Reconciliation time after the provider reports success.

This prevents optimizing a 100 ms API while users wait 8 minutes on a provider.

## 5. Defining Journey Availability

Availability must answer whether a valid request can reach its outcome within a published duration/deadline.

A simple definition:

\[
\text{Journey availability} =
\frac{\text{Eligible journeys reaching outcome within deadline}}
{\text{Total eligible journeys started}}
\]

The denominator must be defined carefully. Do not count requests validly rejected by policy before the platform assumes execution responsibility as platform failures; however, do not exclude authorization errors caused by platform misconfiguration when the user should have had permission.

### 5.1. Good, Bad, and Excluded Outcomes

| Outcome | Suggested accounting |
|---|---|
| Completed expected outcome within deadline | Good |
| Platform/internal error | Bad |
| Timeout due to platform-managed dependency | Bad per journey contract |
| Valid request stuck unprocessed in queue | Bad |
| Provider reports success but resource unusable | Bad |
| Policy rightly denies based on actor permissions | Excluded or separate policy outcome |
| Policy engine outage blocks valid request | Bad |
| User cancels before platform execution | Excluded per explicit rule |
| Duplicate request from retry with same idempotency key | Single logical journey |
| Request abandoned by user while workflow still runs | Per contract; do not auto-exclude |

### 5.2. HTTP Success Is Not Journey Success

An API can return 202 Accepted. This only confirms the request was received. A journey only succeeds when the final outcome is verified, for example:
- The database exists and is Ready.
- The catalog contains the correct resource mapping.
- Credentials are securely issued/authorized.
- The developer can connect using a smoke test.
- The workflow terminal state is SUCCEEDED.

Similarly, a deploy request returning 200 does not mean rollout succeeded. Check desired version, available replicas, traffic readiness, and smoke tests.

### 5.3. Separating Acceptance SLI and Completion SLI

Two separate indicators can be measured:

- **Request acceptance availability:** Does the API accept valid requests?
- **Journey completion availability:** Do accepted requests complete their outcome within deadline?

Both are useful. Acceptance measures control-plane responsiveness; completion measures the value developers receive. Do not use one indicator to replace both.

## 6. Defining Response Time for Synchronous and Asynchronous Operations

"Response time" has multiple meanings. For a synchronous API, it is usually the time from request arrival until the server returns a response. For an asynchronous workflow, the first response can be very fast while the actual task takes many minutes.

| Metric | Start | End | Used for |
|---|---|---|---|
| **API latency** | Request accepted at gateway | Response sent | Measuring HTTP responsiveness |
| **Queue wait** | Job enqueued | Worker claims job | Measuring backlog/scheduling |
| **Execution time** | Worker starts | Provider operation completes | Measuring processing |
| **Reconciliation time** | Provider reports success | Catalog/state verified | Measuring consistency |
| **Time to ready** | User submits request | Resource usable | Measuring outcome |
| **Time to first useful state** | User starts journey | Portal shows actionable progress | Measuring feedback |
| **Time to recover** | Incident action begins | User-facing SLI recovers | Measuring remediation outcome |

### 6.1. First Response Is Not Completion Time

Example database provisioning request:
- POST returns 202 after 180 ms.
- Queue wait takes 22 seconds.
- Provider creates database in 4 minutes.
- Secret binding takes 15 seconds.
- Catalog reconciliation takes 8 seconds.
- Connection smoke test takes 10 seconds.

API latency is 180 ms, yet time-to-ready is nearly 5 minutes. If dashboards only measure POST latency, the platform can report fast while developers remain blocked.

### 6.2. Progress Feedback Is Part of the Experience

A long workflow can be acceptable if users see accurate status:
- Accepted.
- Queued.
- Waiting for approval.
- Provisioning.
- Configuring.
- Verifying.
- Ready or Failed with next action.

Measure **time to first useful state** and status update freshness. A "Loading..." state for 5 minutes is not equivalent to transparent progress, even if the backend is working.

## 7. Percentiles and Latency Distribution

Average latency can hide the experience of slow user cohorts. Journey latency is typically right-skewed due to providers, retries, and queueing.

| Statistic | Meaning | Usage |
|---|---|---|
| **p50** | Half of journeys are faster than this value | Typical experience |
| **p90** | 90% of journeys complete faster | Tracking the slower tail |
| **p95** | 95% of journeys complete faster | Common latency SLO |
| **p99** | Very slow tail | Detecting tail latency/queue outliers |
| **Max** | Slowest instance | Incident investigation, not sole SLO |
| **Mean** | Total duration divided by sample count | Supplementary, easily skewed by outliers |

Do not calculate percentiles by averaging per-pod/per-worker p95 values. Use histogram buckets or distribution data that can be properly aggregated.

### 7.1. Deadline-Based Latency SLO

For journeys with a deadline, a clear SLI can be:

\[
\text{Latency SLI} =
\frac{\text{Eligible journeys completing within } T_{\text{target}}}
{\text{Eligible journeys completed or past deadline}}
\]

Define how incomplete journeys are handled:
- If the deadline has passed, count as bad.
- If the deadline has not passed, exclude from the completed denominator or track under open cohorts.
- If the workflow was validly cancelled, apply published exclusions.
- If a request remains Pending indefinitely, enforce a timeout/terminal policy so it does not vanish from statistics.

### 7.2. Latency Grouping

Break down by environment, resource type, region, workload profile, and operation class. Avoid high-cardinality labels like user ID or request ID. If a small group has vastly different latency, a drill-down dashboard per service/team with appropriate permissions may be needed.

## 8. Selecting Critical Journeys by Tier and User Impact

A tiering framework helps determine measurement depth and response approach.

| Tier | Example journeys | Suggested measurement |
|---|---|---|
| **Tier 0 — Recovery/access foundation** | Login, authorization, deploy rollback, platform status | Continuous synthetics, tight availability/latency, paging alerts |
| **Tier 1 — Core developer flow** | Create service, provision production resource, deploy | E2E completion SLI, p95/p99, workflow age |
| **Tier 2 — Important productivity** | Discover template, preview environment, dashboard access | Journey completion, latency, and business-hour expectations |
| **Tier 3 — Convenience** | Documentation search, recommendations, noncritical reports | Best-effort availability, feedback/product analytics |

Base tiering on:
- Number of affected users.
- Ability to block development or production recovery.
- Existence of supported workarounds.
- Shared dependency criticality.
- Disruption tolerance duration.

An admin endpoint may have low traffic yet be critical if used to revoke compromised credentials. Never assign tiers based purely on request volume.

## 9. Building SLIs/SLOs for a Real Journey

Example: journey to provision a managed database for a new service.

**Start:** API accepts valid request and generates request ID.

**Good outcome:** Database in Ready state, policy/network binding valid, catalog synced, and connection smoke test succeeds before deadline.

**Eligible population:** Valid accepted staging/production requests, excluding requests cancelled by users before the platform starts provisioning per published rules.

**Illustrative targets:**
- 99.5% of staging journeys complete within 10 minutes.
- 99.0% of production journeys complete within 20 minutes, excluding external approval wait if explicitly separated by contract.
- 99.9% of request acceptance API calls return a valid response within 1 second.

Targets are illustrative; use baselines, provider contracts, user expectations, and error budget costs to choose actual numbers.

### 9.1. Time Breakdown

~~~text
journey_id = req_2042

request accepted       09:00:00.000
policy validation      09:00:00.120
queue enqueued         09:00:00.250
worker claimed         09:00:12.000
provider provisioned   09:04:30.000
secret binding ready   09:04:42.000
catalog reconciled     09:04:48.000
connection verified    09:04:58.000

API acceptance latency: 250 ms
Queue wait:             11.75 s
Provision execution:    4m18s
Post-provision checks:  28 s
Time to ready:          4m58s
~~~

Store timestamps from the same trusted time source or measure duration with an in-process monotonic clock; do not subtract two wall-clock timestamps from hosts with significant clock skew without checking.

### 9.2. Journey SLIs Must Not Double-Count Retries

A request may retry a provider operation multiple times. It remains **one logical journey**, even with multiple attempts. SLIs count the journey outcome; diagnostic metrics count attempts, retries, and provider errors. Idempotency keys and correlation IDs link events without inflating good journey counts.

## 10. Measuring Journeys via Event Model and Correlation

Emit events with consistent semantics rather than inferring state from text logs.

An illustrative event envelope:

~~~json
{
  "eventName": "idp.journey.step.completed",
  "journeyId": "journey_2042",
  "requestId": "req_2042",
  "stepId": "database.catalog.reconcile",
  "serviceId": "svc_billing_01",
  "actorType": "human",
  "environment": "staging",
  "resourceType": "postgresql",
  "attempt": 1,
  "outcome": "success",
  "eventTime": "2026-12-01T09:04:48Z",
  "durationMs": 8000,
  "contractVersion": "provision-db-v2"
}
~~~

Do not include email, raw user IDs, or secrets in events. Actor identity can be pseudonymized or linked to an audit system with separate permissions. Metric labels need bounded dimensions; journey/request IDs belong in logs/traces or event stores, not as time-series labels.

### 10.1. Minimum Events

- journey.started
- request.accepted/rejected
- step.started/completed/failed
- approval.requested/approved/denied
- retry.scheduled/exhausted
- resource.created/ready
- catalog.reconciled
- deployment.rolled-out
- smoke-check.completed
- journey.succeeded/failed/cancelled/timed-out

Event semantics must define idempotency, ordering, duplicate handling, and terminal states. If a success event is emitted before postconditions are verified, SLIs will overstate reliability.

### 10.2. Journey Traces

Create a root span for the journey and child spans for steps, carrying the journey ID in controlled trace context. However, multi-hour workflows should not hold a single span open continuously. Connect trace segments using trace links/correlation IDs and store a workflow event timeline.

## 11. Availability and Latency SLIs per Journey

Examples:

| Journey | Availability outcome | Latency measurement |
|---|---|---|
| Login | Valid actor obtains session and required claims | Submit credentials → session usable |
| Catalog discovery | Search/list returns properly scoped data, not stale beyond policy | Search submit → results actionable |
| Create service | Repo + catalog + baseline CI created | Submit → service ready for first deploy |
| Provision resource | Resource Ready + binding + catalog reconciliation | Submit → resource usable |
| Deploy | Desired version rolled out and smoke checks pass | Deploy accepted → version serving |
| Rollback | Target version restored and traffic verified | Rollback accepted → SLI recovered |
| Observe service | Dashboard/query properly scoped and fresh | Open view → first useful data rendered |
| Retire service | Cleanup and catalog state completed | Retire accepted → resources reconciled |

### 11.1. Cohort-Based Availability

For async workflows, group cohorts by request accepted timestamp. For example, all requests started in a day are evaluated only after their deadlines have passed. Evaluating newly created requests immediately shifts both the denominator and good count over time, destabilizing the SLI.

### 11.2. Multi-Outcome Journeys

Provisioning a resource can have states:
- READY: succeeded.
- FAILED: error.
- CANCELLED: user cancelled.
- REJECTED: policy denied.
- TIMED_OUT: exceeded deadline.
- NEEDS_ATTENTION: provider created resource but reconciliation/cleanup failed.

Do not lump NEEDS_ATTENTION into READY just because the cloud provider reported success. The outcome must reflect whether the resource can be safely used.

## 12. Synthetic Monitoring: Measuring Journeys from the User Perspective

Synthetic checks simulate a journey or a critical part of it on a schedule, using managed test actors and data.

### 12.1. Example Synthetic Journeys

- Log in with a synthetic identity and load the service catalog.
- Search for a sample template and verify results.
- Create a preview service in a test tenant.
- Provision an ephemeral database or simulated resource.
- Deploy a sample workload.
- Run a smoke test and open the dashboard.
- Clean up the resource/preview to prevent ongoing cost.

Do not run continuous production synthetic provisioning if it creates real resources, real data, or significant cost. Use a sandbox, provider test mode, or TTL-bounded resources with verified cleanup.

### 12.2. Synthetics Do Not Replace Real-User Monitoring

| Synthetic | Real-user monitoring (RUM) |
|---|---|
| Runs on a fixed schedule and scenario | Measures actual user experience |
| Detects outages even during low traffic | Reflects diverse devices, networks, and behaviors |
| Controls test actors and data | Can be affected by consent/privacy and sampling |
| Does not represent all personas/permissions | Reflects real cohorts |
| Good for critical path smoke checks | Good for real latency and usability analysis |

Combine synthetics, RUM, server-side workflow events, and reconciliation to eliminate blind spots.

### 12.3. Synthetic Identities Must Have Least Privilege

Synthetic accounts should only hold permissions needed for journey tests, isolated test data, secret rotation, audit logging, and cost caps. Never use shared production admin accounts. For deployment tests, only deploy sample artifacts into isolated environments.

## 13. Journey Response Time and Frontend Experience

A portal may have fast APIs yet feel slow due to JavaScript, rendering, polling, or dependency waterfalls.

Measure:
- Time to first meaningful content.
- Time to interactive for critical operations.
- Time to first useful status.
- API latency and client-side network time.
- Polling interval and status updates.
- Browser error/retry counts.
- Dashboard load time and initial data render.

Do not rely solely on synthetic browser page load. A fast shell where the submit button hangs or status never updates is still a failed journey.

### 13.1. Distinguishing Frontend and Backend Duration

Example:
- Browser submits at 09:00:00.
- Gateway receives at 09:00:00.100.
- API returns 202 at 09:00:00.300.
- Portal displays Queued status at 09:00:00.600.
- Resource becomes Ready at 09:05:00.
- Portal updates to Ready at 09:05:03.

There are at least three experiences: 200 ms API response, 600 ms first useful feedback, and 5m03s task completion. Measure all three to know whether developers are waiting on the platform or the UI.

## 14. Error Budgets and SLOs for Journeys

SLOs turn expectations into manageable targets. With a 99.5% availability SLO over a 30-day window, the error budget is 0.5% of eligible journeys. For latency SLOs, the budget can be the allowed fraction of journeys exceeding the deadline.

### 14.1. Error Budget for Async Workflows

If there are 2,000 eligible provisioning journeys in a period and 1,980 finish within deadline:

\[
\text{SLI} = \frac{1980}{2000} = 99\%
\]

If the target is 99.5%, the budget is exceeded by 10 journeys (20 bad vs. an allowance of 10). Analysis should distinguish:
- Platform queue delay.
- Provider quota/rate limit.
- Approval wait.
- User cancellation.
- Policy rejection.
- Resource created but verification failed.

Do not exclude provider errors from the SLI if the provider is a dependency the IDP commits to integrating. Track dependency attribution separately, but the developer experience still failed.

### 14.2. Error Budget Policy

- When budget is healthy: continue rollouts and feature improvements.
- When burn increases: prioritize reliability work, reduce risky changes.
- When exhausted: restrict feature rollouts or increase safeguards per policy.
- Do not use budgets to punish teams; use them to guide reliability/feature trade-offs.

### 14.3. Do Not Create SLOs for Every Button

Pick critical journeys with clear user impact and sufficient volume to measure. For very rare or administrative actions, use operational readiness checks, synthetic canaries, timeout objectives, or incident reviews instead of statistically underpowered SLOs.

## 15. Measuring Approval Wait and External Dependencies

A production workflow may wait on a human approver. Maintain transparency over total user wait time while separating what belongs to the platform.

Measure two metrics:
- **End-to-end elapsed time:** from submit to final outcome, including approval wait.
- **Platform-controlled processing time:** total queue/execution/reconciliation time controlled by the platform.

You can further split:
- Approval wait.
- External provider wait.
- User action wait.
- Retry/backoff.
- Platform processing.

Do not exclude approval wait from all reports, as it remains part of perceived user wait time. Report both the total journey and the breakdown by control boundary. If the approval service is operated by another team, the dependency owner should still be visible.

## 16. Dashboards for Critical Journeys

Platform-level dashboards should show which critical tasks developers can complete, not just CPU and pod counts.

| Panel | Content |
|---|---|
| Journey availability | Good/eligible journeys by profile and tier |
| Journey latency | p50/p90/p95/p99 and deadline attainment |
| In-flight workflows | Request counts by state |
| Oldest pending age | Longest-waiting workflow |
| Step duration | Queue, provider, policy, reconciliation |
| Failure reasons | Errors by normalized reason code |
| Dependency health | Git, IAM, cloud provider, Kubernetes, secrets |
| Progress freshness | Time from last event to UI status |
| Synthetic checks | Last result, region, journey, actor |
| Error budget | Remaining budget and burn rate |
| Cohort breakdown | Environment, region, resource type, workload profile |
| Ownership | Service/platform owner, on-call, runbook |

### 16.1. Show Latency Distribution, Not Just Average

Dashboards should display histograms/percentiles and sample counts. At low traffic, p99 can be unstable; display sample count and time range. Do not merge staging and production if targets and providers differ.

### 16.2. Dashboards Should Show Where Time Is Spent

A total time-to-ready panel shows user experience; step breakdown reveals the cause. For instance, p95 increases due to a 4-minute queue wait while provider execution is normal. That is evidence of a capacity/scheduling issue—no need to scale provider resources before checking worker concurrency.

## 17. Alerting by Journey and Workflow State

Alerts should fire when there is reliable signal of impact or deadline breach risk.

| Alert | Example trigger | Owner |
|---|---|---|
| Journey completion SLO burn | Provision/deploy completion rate within deadline drops | Journey owner |
| Oldest workflow too old | Pending age exceeds hard deadline | Workflow/platform owner |
| Queue saturation | Queue depth/oldest age increases | Platform operations |
| Provider failures | Quota/API errors exceed threshold | Integration owner |
| Reconciliation backlog | Resource created but catalog not synced | Catalog/platform owner |
| Login failure spike | Identity journey failures increase | Identity owner |
| Dashboard query degraded | Observe journey latency/errors increase | Observability platform |
| Rollback journey failure | Recovery workflow fails to reach outcome | Deployment platform/on-call |

### 17.1. Do Not Page on Single Failed Requests

A single failed provisioning request may warrant a ticket or requester notification. Page when there is systemic impact, SLO burn, or high risk to multiple developers or incident recovery. Group alerts by journey type, dependency, region, and reason code.

### 17.2. Pending Workflows Need Timeouts and Owners

A request must not remain in Pending indefinitely. Enforce deadlines, retry budgets, terminal states, or escalation. Dashboards must display oldest age and owner. If user action is required (approve, update quota, fix config), the status must state it clearly.

## 18. Failure Modes: Journeys Can Fail Even When Components Are Alive

| Failure mode | Why component dashboard stays green | Journey evidence |
|---|---|---|
| Policy engine returns false denies | API and pods remain healthy | Valid requests cannot provision |
| Queue worker fails to claim jobs | Queue service healthy, worker process Ready | Oldest pending age increases |
| Provider creates resource, catalog fails to reconcile | Cloud API succeeds | Resource not discoverable/usable |
| Secret binding fails | Resource Ready | Developer cannot connect |
| Git provider rate limited | Portal/API healthy | Create service fails to finish |
| CI runner out of capacity | Pipeline API up | Deploy time-to-ready misses deadline |
| Deployment rollout stuck | Controller healthy | Desired version not serving |
| Wrong dashboard query permissions | Backend healthy | Observe journey returns 403 |
| Stale alert routing owner | Alert engine healthy | On-call misses notification |
| Cleanup finalizer stuck | API returns accepted | Resource persists and incurs cost |
| Stale status cache | Workflow completed | Portal still shows Pending |
| Single-region dependency outage | Overall average health looks stable | That region's cohort fails |

The common thread: **journey outcomes must be verified where users consume the result**. Provider creation success is not enough if catalog sync, secret binding, or smoke tests fail.

## 19. Dependency Graph and Blast Radius

One journey can depend on multiple shared services. Maintain a catalog dependency map to assess impact and route alerts.

~~~mermaid
flowchart TD
    P["IDP Portal"] --> G["API Gateway"]
    G --> I["Identity / Authorization"]
    G --> C["Service Catalog"]
    G --> W["Workflow Orchestrator"]
    W --> Q["Queue / Worker"]
    W --> R["Policy Engine"]
    Q --> K["Kubernetes / Cloud Provider"]
    Q --> Git["Git Provider / CI"]
    Q --> S["Secret Manager"]
    K --> O["Runtime workload"]
    O --> Obs["Observability Pipeline"]
    C --> D["Developer Dashboard"]
    Obs --> D
~~~

### 19.1. Dependency Classification

- **Critical synchronous:** identity, policy decision, catalog reads on mandatory paths.
- **Critical asynchronous:** queue, worker, provider operations.
- **Optional/degraded:** recommendations, analytics, noncritical docs.
- **Recovery-critical:** rollback, secret revocation, incident diagnostics.
- **Data consistency:** catalog reconciliation, status projections, audit event stores.

A dependency may not sit on the service creation path yet sit squarely on the recovery path. Therefore, the critical journey inventory must include **failure/recovery journeys**, not just happy-path onboarding.

### 19.2. Dependency SLOs and Journey SLOs

Dependency owners have their own API/provider SLOs. Journey owners have end-to-end SLOs. If the Git provider meets its global SLO yet rate-limits a single tenant, the create-service journey can still fail. Maintain both dependency attribution and journey outcomes.

## 20. Instrumentation and Metrics for Journeys

Platforms need a consistent event model without turning every request ID into a metric label.

### 20.1. Conceptual Metrics

~~~text
idp_journey_started_total{
  journey_type,
  environment,
  tier
}

idp_journey_completed_total{
  journey_type,
  environment,
  outcome
}

idp_journey_duration_seconds_bucket{
  journey_type,
  environment,
  outcome,
  le
}

idp_workflow_inflight{
  journey_type,
  environment,
  state
}

idp_workflow_oldest_pending_age_seconds{
  journey_type,
  environment
}

idp_journey_step_duration_seconds_bucket{
  journey_type,
  step_type,
  environment,
  le
}
~~~

Labels must have bounded value sets. Never add user IDs, request IDs, dynamic resource names, raw errors, or arbitrary Git branches. Detailed IDs belong in logs/traces/event stores for authorized investigation.

### 20.2. Completion Metrics and Denominator

While a workflow is non-terminal, you cannot rely on completed counters alone to determine availability. Use a cohort evaluator:
- Create a cohort entry when the journey starts.
- Track its deadline.
- Record the outcome on terminal success/failure or deadline expiration.
- Exclude per published contract.
- Reconcile duplicates/retries.
- Emit SLI series by journey type/environment.

The evaluator itself must be monitored; if the evaluator stops, SLIs must not retain stale green values.

### 20.3. Illustrative PromQL for Completion Ratio

Assuming metrics are emitted by cohort windows and only count journeys eligible for evaluation:

~~~promql
sum(
  increase(idp_journey_completed_total{
    journey_type="provision-resource",
    environment="production",
    outcome="success"
  }[30d])
)
/
sum(
  increase(idp_journey_evaluated_total{
    journey_type="provision-resource",
    environment="production"
  }[30d])
)
~~~

This is a conceptual example. Do not divide 30-day completed counts by 30-day started counts if requests near the end of the window have not reached their deadlines; cohort alignment is required to avoid skew.

### 20.4. PromQL for Latency Histograms

~~~promql
histogram_quantile(
  0.95,
  sum by (le, journey_type, environment) (
    rate(idp_journey_duration_seconds_bucket{
      journey_type="provision-resource",
      environment="production",
      outcome="success"
    }[15m])
  )
)
~~~

The percentile above only covers successful journeys. Track failed/timed-out journeys separately; measuring only success latency can make a system appear faster if slow requests fail before recording duration. Alternatively, record duration histograms for all terminal outcomes and analyze by outcome.

## 21. Idempotency, Retries, and Consistent State

End-to-end journey measurement must handle retries and duplicate events properly.

- **Idempotency key:** one logical request does not create two resources on client retry.
- **Attempt ID:** distinguishes each worker/provider attempt.
- **Journey ID:** links all steps/attempts.
- **Terminal state:** success/failure/cancelled/timed out/needs attention.
- **Compensation:** cleanup or rollback when a later step fails.
- **Reconciliation:** checks provider state against catalog state.
- **Deadline:** prevents workflows from waiting indefinitely.
- **Status freshness:** UI knows when state was last updated.

A request may create a database successfully while secret binding fails. Retrying the whole workflow without idempotency could create a second database. SLIs should only mark success after final outcome and reconciliation; retry metrics help pinpoint latency causes.

## 22. Measuring Recovery and Rollback Journeys

A reliable IDP must help developers recover when releases break. Recovery is a distinct critical journey that may require tighter SLOs than service creation.

### 22.1. Rollback Journey

- Actor is authenticated and authorized.
- Target deployment/version is verified.
- Policy/approvals are enforced.
- Action is accepted and executed.
- Runtime serves the target version.
- Synthetic/business SLIs confirm impact dropped.
- Audit records actor, request, executor, and result.

Measure:
- Rollback request acceptance latency.
- Approval wait (if any).
- Execution duration.
- Time to serving previous version.
- Time to user-facing recovery.
- Rate of failed/unsafe rollbacks.

### 22.2. Do Not Equate Action Success with Recovery Success

A rollback API may return SUCCEEDED while traffic still fails due to an incompatible database migration. A recovery journey succeeds only when **user-facing outcomes are verified**, or the runbook transitions to another explicitly owned state.

## 23. Access Permissions and Cohort Fairness

Not every developer has the same permissions or provider quotas. Journey metrics must group appropriately to separate platform failures from valid policy decisions.

Examples:
- Production resources require approval, staging does not.
- New teams without assigned quota may be rejected by policy.
- One region has low provider capacity.
- Synthetic identities have different permissions than real users.
- Users lack required roles yet the UI still lets them submit.

Measure separately:
- Valid policy rejections.
- Policy engine errors/latency.
- Approval wait.
- Provider throttling.
- Platform execution failures.
- Client misuse/invalid input.

Do not exclude all authorization failures from SLIs. If an error occurs because the platform failed to sync groups/roles or the policy service went down, it remains an IDP experience failure. Maintain a transparent reason taxonomy and inclusion/exclusion rules.

## 24. Journey Ownership and RACI

Each journey needs one owner accountable for the outcome and several dependency owners. The Platform Team may own the orchestrator, while service catalog, policy, or provider teams also participate.

| Activity | Developer Platform | Identity/Policy | Provider integration | Service team/consumer |
|---|---|---|---|---|
| Journey definition | A/R | C | C | C |
| Portal/API availability | A/R | C | I | I |
| Identity decision | C | A/R | I | C |
| Workflow orchestration | A/R | C | R | I |
| Provider execution | C | I | A/R | I |
| Catalog reconciliation | A/R | C | R | C |
| Business readiness of created service | C | I | C | A/R |
| Journey SLI computation | A/R | C | C | C |
| Service workload SLI | I | I | C | A/R |
| Incident coordination | R/C | R/C | R/C | A/R per journey |

RACI is a starting point; assign one final Accountable owner for each journey in the catalog/operating model. Shared dependency incidents may require a dedicated incident commander.

## 25. End-to-End Testing of Critical Journeys

Unit tests and component health checks are insufficient. Test complete journeys with test identities, data, and cleanup.

| Journey test | Expected outcome | Measurement |
|---|---|---|
| Login + catalog browse | Actor logs in and sees permitted services | Availability, p95 |
| Search template | Results match profile and permissions | Search latency |
| Create sample service | Repo + catalog + baseline CI ready | Time to ready |
| Provision ephemeral DB | Ready + secret + catalog + smoke test | Completion SLI |
| Provider throttling | Retry with backoff, deadline, and clear status | Failure/retry/latency |
| Duplicate POST retry | Single logical resource | Idempotency |
| Policy engine unavailable | Fail-safe, no unauthorized resource created | Journey availability |
| Approval pending | Clear status and approval wait tracked | Progress freshness |
| Deploy sample workload | Version serving and smoke check passes | Deploy latency |
| Rollout stuck | Alerts right owner with runbook | Oldest rollout age |
| Rollback | Previous version serving, SLI recovers | Time to recovery |
| Dashboard access | Scoped query, fresh, authorized | Observe journey latency |
| Telemetry backend degraded | Shows blind spot, no false healthy status | Data freshness |
| Catalog reconciliation delay | Does not mark journey ready prematurely | Reconcile duration |
| Secret binding failure | Terminal needs-attention, no leaked secrets | Outcome correctness |
| Preview expiry | Cleanup completes and catalog updated | Cleanup completion |
| Resource deletion partial failure | Orphan finding and retry/compensation | Time to clean |
| Region outage | Regional cohort shows isolated failure | Regional availability |
| Synthetic test account expired | Test failure categorized as identity/test | Synthetic health |
| Workflow evaluator down | SLI state unknown, alerts evaluator owner | Evaluator freshness |

### 25.1. Chaos/Fault Injection

In staging environments:
- Increase policy engine latency.
- Stop queue workers or reduce concurrency.
- Simulate provider 429/5xx responses.
- Make catalog API unavailable after resource creation.
- Force secret manager timeouts.
- Stop CI runners or prolong rollouts.
- Make dashboard query backends return 403/timeout.
- Send duplicate/out-of-order workflow events.
- Make status projection caches stale.
- Restore dependencies and verify workflow resume/reconciliation.

Do not inject faults directly into production critical journeys without scope, approval, blast-radius controls, and a rollback plan.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only portal uptime | Workflows can fail after the page loads | Journey completion SLI |
| Counting HTTP 202 as success | Unready resources appear successful | Terminal outcome verification |
| Measuring only API latency | Ignores queue/provider/approval waits | End-to-end time to ready |
| Using average latency | Masks tail latency and slow cohorts | Histogram p50/p95/p99 |
| Omitting pending workflows from denominator | Artificially inflated SLIs | Deadline-aware cohort evaluator |
| Counting retries as separate requests | Skewed denominator and outcomes | Logical journey ID/idempotency |
| Excluding all provider failures | Masks real developer experience | Journey SLI + dependency attribution |
| Not separating policy reject vs. policy outage | Distorted SLIs | Normalized reason codes |
| Synthetics checking only login | Provision/deploy paths still break | Critical journey synthetic coverage |
| Synthetics using shared admin accounts | Security risk and unrepresentative results | Least-privilege synthetic identities |
| Not measuring status freshness | UI stuck on Pending after completion | Progress update lag |
| Dashboards with only component metrics | Unclear which tasks are blocked | Journey dashboards and dependency graphs |
| Measuring only happy paths | Missed rollback/cleanup failures | Failure/recovery journeys |
| Single SLO across all resource types | Unrealistic deadlines | Profile-specific objectives |
| Counting success before reconciliation | Catalog/resource mismatches hidden | Verify usable outcome |
| Not tracking oldest pending age | Workflows hang indefinitely | Deadlines, escalation, terminal states |
| Paging on every failed request | Alert fatigue | SLO burn/systemic impact |
| Optimizing p95 by dropping slow requests | Availability drops while latency looks good | Measure completion and failures together |

## 27. Journey Definition Checklist Before Publishing SLOs

For each critical journey, answer:

1. **Actor:** Who executes it—which role, tenant, or environment?
2. **Intent:** What task is the user trying to complete?
3. **Start event:** Which action starts the clock?
4. **Success event:** What outcome proves the task is usable?
5. **Failure states:** How are failed, timed out, needs attention, cancelled, and rejected distinguished?
6. **Eligibility:** Which requests belong in the denominator, which are excluded, and why?
7. **Deadline:** What response/completion time aligns with expectations?
8. **Steps:** What are the sync/async steps, queue waits, retries, and critical path?
9. **Dependencies:** IAM, policy, catalog, provider, Git, CI, secrets, runtime, observability?
10. **Metrics:** Availability, latency, pending age, step duration, retries, and progress freshness?
11. **Dimensions:** Are environment, resource type, region, and workload profile bounded?
12. **Ownership:** Who are the journey owner, dependency owners, on-call, and fallback?
13. **SLO:** Target, window, error budget, and burn-rate policy?
14. **Synthetic/RUM:** Which journeys are simulated, with which actor, data, and test cleanup?
15. **Dashboard/alert:** Do they show outcome, percentiles, sample count, state, owner, and runbook?
16. **Recovery:** Are rollback, retry, compensation, reconciliation, and cleanup measured?
17. **Data/access:** Do events contain secrets/PII? Are queries tenant-scoped and audited?
18. **Validation:** Do E2E/fault injection tests prove both success and failure semantics?

### Hands-On Exercise: Selecting Critical Journeys for an IDP

An IDP serves 40 development teams with these capabilities:
- Login/SSO and service catalog.
- Service creation from templates.
- PostgreSQL and message queue provisioning.
- Build/deploy to staging and production.
- Opening dashboards/logs/traces.
- Release rollback.
- Preview environment creation and TTL-based cleanup.

During a release, developers report: service creation takes 12 minutes; the API returns 202 in 150 ms; queue workers wait 4 minutes; the Git provider rate-limits twice; catalog reconciliation adds 90 seconds of lag. At the same time, a production rollback needs to complete quickly while the dashboard query backend is degraded.

Perform the following:

**A — Inventory:** Catalog at least eight critical journeys with actor, intent, start event, success event, deadline, and owner.

**B — Prioritization:** Classify Tier 0–3 based on impact, frequency, workarounds, blast radius, and recovery value.

**C — Decomposition:** Map the dependency/critical path for create-service, provision-resource, deploy, and rollback; separate queue wait, provider time, approvals, and reconciliation.

**D — SLI/SLO:** Define journey availability, API acceptance, time-to-ready, p95 latency, and deadline attainment; document numerator/denominator/exclusions.

**E — Instrumentation:** Propose a journey event envelope, bounded metric labels, trace correlation, and logical journey ID/idempotency.

**F — Synthetic:** Select journeys safe to run continuously, least-privilege test identities, sandbox resources, TTLs, and cleanup verification.

**G — Dashboard/alert:** Design panels for completion, latency distribution, oldest pending, step duration, dependency health, progress freshness, and error budget.

**H — Incident drill:** Simulate a stuck queue worker while the portal stays healthy; identify the owner, evidence, alerts, mitigation, and recovery criteria.

**I — Validation:** Write at least fifteen E2E/fault-injection tests covering duplicate requests, policy outages, provider 429s, catalog lag, secret binding failures, stuck rollouts, dashboard outages, rollbacks, and cleanup.

Deliverables should include a journey catalog, one journey contract YAML, a critical path diagram, SLI/SLO definitions, event/metric examples, a dashboard layout, a routing matrix, and a test matrix. Success is achieved when the platform team can answer **which developers are blocked, which journeys are failing, which step is slowing things down, which outcomes are unmet, and which owner must act**.

**IDP reliability must be measured by developers' ability to complete critical tasks consistently and on time.** When a platform defines journeys from intent to outcome, measures both end-to-end availability and latency, breaks down queue/provider/reconciliation stages, validates with synthetic and real-user evidence, and pairs each journey with an owner and runbook, reliability indicators will truly reflect the value the platform delivers.
