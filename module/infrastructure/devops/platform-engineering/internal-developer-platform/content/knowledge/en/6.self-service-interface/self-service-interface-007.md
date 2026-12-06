# Providing Progress Status, History, and Resumption When Operations Are Interrupted

## 1. Opening Scenario: A Request Keeps Running After the User Leaves the Screen

A developer opens an **Internal Developer Platform (IDP)** to provision a database for `team-commerce/orders-api` in staging. After submitting, the portal displays "Creating resource." The developer joins a meeting and loses network connectivity. Twenty minutes later, they return to the portal and the screen they were viewing is gone. They do not know if the request was accepted, whether they should resubmit, whether the database finished creating, or whether it hit a partial failure.

Without **durable state, traceable history, and clear resumption paths**, a self-service action easily turns into a ticket pinging the platform team. Closing tabs, switching devices, expired login sessions, or hopping to a CLI are normal behaviors; none of them should erase workflow tracking.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is built as an **internal product** helping developers scaffold services, provision resources, and deploy via *golden paths*, powered by a service catalog, templates, APIs, guardrails, and developer experience metrics. Accordingly, a **self-service interface** must always let users answer four questions:

1. **Where is my work right now?** Current milestone, who or which system is holding it, and last-updated timestamp.
2. **What has happened so far?** Completed steps, approval decisions, retries, errors, and created resources.
3. **What should I do next?** Wait, supply missing input, open a PR, revise the request, retry an eligible step, cancel, or contact support.
4. **If the screen or connection is interrupted, how do I get back?** Look up via service/request/operation ID, durable deep links, and session-independent state.

**Core principle:** progress belongs to **durable platform workflows**, while portal, CLI, API, and Git are merely windows into and triggers for it. Closing a window does not cancel work; refreshing a page must not resubmit requests.

### Learning Objectives

After this lesson, you will be able to:

- Design meaningful progress timelines separating **operation**, **step**, **approval**, and **resource health**.
- Store and query state-transition history with IDs, timestamps, actors, and causes.
- Design **resume/handoff** across page refreshes, disconnects, device switches, CI timeouts, and PR reviews.
- Choose appropriate polling, event streaming, webhooks, and reconciliation mechanisms.
- Distinguish **resume viewing**, **resume paused workflow**, **retry**, **cancel**, and **new request**.
- Enforce permissions, prevent duplicate side effects, and measure self-recovery effectiveness.

## 2. Three Information Layers: Current Status, History, Next Actions

A useful status screen does more than show a single `RUNNING` badge. It combines three layers:

| Layer | Question | Example |
| --- | --- | --- |
| **Current status** | What stage is the workflow in right now? | "Configuring database connection permissions" |
| **History / timeline** | Which events happened and when? | "14:05 DB created; 14:06 secret reference added; 14:07 configuring binding" |
| **Next actions** | Who needs to do what to move forward? | "No action needed; platform running" or "Add owner approval on PR #42" |

All three share **one operation identifier** and can be read across different channels. After workflow completion, history remains valuable for auditing and investigation; while the resource lives on, **resource health** is observed separately.

### Contrasting Phrasing Examples

**Vague:**

> Processing...

**Actionable:**

> **Provisioning database** for `orders-api` in staging. Current step: configuring service binding. Completed database creation and secret reference setup. Last updated at 14:07. Operation ID: `op-2042`. You may leave this page; continue tracking under Service Catalog → Orders API → Activity.

If latest status cannot be verified, **never flip "in progress" to "failed."** Report source status, last update time, and connectivity disruption separately.

## 3. Domain Model: Request, Operation, Step, Resource, and Event

An IDP manages several distinct objects; separating them keeps history coherent.

| Object | Role | Key IDs / Attributes |
| --- | --- | --- |
| **Request** | Intent to create, modify, deploy, or decommission | `requestId`, actor, target, input version, `createdAt` |
| **Operation** | Execution run with defined lifecycle and outcome | `operationId`, type, state, workflow version, parent request |
| **Step** | Individual stage inside an operation | `stepId`, state, attempt, `startedAt`, `completedAt`, output/error |
| **Event** | Historical record of an occurrence | `eventId`, sequence, `occurredAt`, type, actor, `correlationId` |
| **Resource** | Persistent managed asset independent of operations | `resourceId`, desired state, observed state, health |
| **Approval** | Decision required from an authorized person/group | `approvalId`, reviewer, decision, reason, timestamps |
| **Change/PR** | Declarative change proposal with review and commits | `changeId`, PR URL, commit, applied revision |
| **Recovery operation** | Authorized repair, retry, or cleanup execution | New `operationId` or attempt, linked via `causedBy` |

A single request might trigger a "generate PR" operation followed by "reconcile" and "verify" operations. Using one long-lived ID for the full journey is also viable, provided the system publishes clear **operation types and completion contracts** so "PR created" is never mistaken for "production ready."

### Linkage Diagram

~~~mermaid
flowchart TD
    U["User / CI"] --> R["Request req-2042"]
    R --> O["Operation op-2042"]
    O --> E["Timeline events"]
    O --> S1["Step: validate"]
    O --> S2["Step: provision"]
    O --> S3["Step: bind service"]
    O --> S4["Step: verify"]
    S2 --> DB["Database resource"]
    S3 --> Bind["Service binding"]
    O --> A["Approval / PR if needed"]
    O --> Next["Next-action resolver"]
    DB --> H["Runtime health"]
    E --> View["Portal / CLI / API"]
    H --> View
    Next --> View
~~~

The **service catalog** helps rediscover journeys by service and owner; the **operation store** retains execution history; **runtime/observability** supplies live health. Never rely solely on CI logs or a portal-local database as the system-wide source of truth.

## 4. Defining States per Object Type

Words like "succeeded," "processing," and "ready" vary in meaning. Good design starts from **state contracts and transition conditions**.

### Reference Operation States

| State | Meaning | User Action |
| --- | --- | --- |
| `RECEIVED` | Request assigned tracking ID | Monitor; do not treat resource as ready |
| `VALIDATING` | Checking inputs, permissions, policies, quotas | Monitor or revise if rejected |
| `WAITING_APPROVAL` | Awaiting reviewer/approval | Open PR, inspect approver group and criteria |
| `WAITING_INPUT` | Needs more details or a decision from requester | Supply info via supported action |
| `QUEUED` | Eligible and queued for execution | Monitor; view queue reason if known |
| `RUNNING` | Automated steps actively executing | Inspect current step and recent updates |
| `RETRYING` | Retrying a step after transient failure | Monitor attempt count and retry cap |
| `VERIFYING` | Core resources applied; verifying usability | Do not assume capability is `READY` |
| `SUCCEEDED` | Operation satisfied its completion contract | Open resource/PR/deployment of matching type |
| `FAILED` | Workflow missed contracted outcome | Inspect partial creations, error, and recovery path |
| `REJECTED` | Denied by validation, policy, or reviewer | Adjust input or request permissions if eligible |
| `CANCELLING` | Cancellation requested; resolving side effects | Monitor; do not assume already cancelled |
| `CANCELLED` | Cancellation finished per published guarantees | Inspect remaining resources and cleanup |
| `EXPIRED` | Request/approval timed out before execution | Check whether renewable or resubmit needed |

These are design examples, not mandatory enums for every IDP. Individual operations may use fewer states. Adding new states requires compatibility rules so CLIs and automation gracefully handle unknown values.

### Step States

`PENDING` → `RUNNING` → `SUCCEEDED` / `FAILED` / `SKIPPED`, optionally `RETRYING`. **Step retry count** differs from how many times a user resubmitted a request. Store attempts with timestamps and causes for auditability.

### Resource States

Resources can be `CREATING`, `ACTIVE`, `UPDATING`, `DELETING`; health can be `READY`, `DEGRADED`, `UNAVAILABLE`, or `UNKNOWN`. An upgrade operation `RUNNING` **does not necessarily revoke `READY`**. Yesterday's creation operation `SUCCEEDED` **does not guarantee the resource is healthy today**.

### Operation State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: invalid / denied
    VALIDATING --> WAITING_APPROVAL: review required
    VALIDATING --> QUEUED: accepted for execution
    WAITING_APPROVAL --> WAITING_INPUT: details requested
    WAITING_INPUT --> WAITING_APPROVAL: details supplied
    WAITING_APPROVAL --> REJECTED: review denied
    WAITING_APPROVAL --> QUEUED: approved
    QUEUED --> RUNNING
    RUNNING --> RETRYING: transient failure
    RETRYING --> RUNNING: retry scheduled
    RUNNING --> VERIFYING: steps applied
    VERIFYING --> SUCCEEDED: completion criteria passed
    RUNNING --> FAILED: terminal error
    VERIFYING --> FAILED: verification failed
    WAITING_APPROVAL --> EXPIRED: request timed out
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
~~~

This diagram omits some cancel/rollback branches. Production systems must define every valid transition, who is authorized to trigger each, and how late events are handled.

## 5. Showing Progress via Real Milestones, Not Imaginary Percentages

A database provisioning workflow spans steps of vastly different durations. Assigning 10% per step creates a **progress bar unrelated to remaining time**.

### Meaningful Milestones

| Milestone | Info to Display | On Failure |
| --- | --- | --- |
| Recorded | Request ID, `createdAt` | If response lost, safe lookup |
| Input checks | Field/schema/policy validation | Pin error to fixable field or permission |
| Approval | Approver group, PR link, `updatedAt` | Show denial reason or requested info |
| Queued | Enqueued status, wait reason if known | Never invent queue rank/ETA without measurement |
| Create resource | Resource type and active step | Show step error and side effects |
| Attach dependencies | IAM, network, secret reference, binding | Show unmet precondition |
| Verify | Mandatory readiness/health checks | Never mark `READY` if checks fail |
| Handover | Resource ID, links, usage guides | Hand over partial creations and recovery path |

### When to Show Percentages?

Show `%` only for **bounded, measurable workloads**: upload `bytesSent/totalBytes`, data migrations with verified total row counts, or rollouts tracking healthy/desired targets under clear criteria.

When total work is unknown, show:

- **Timeline/milestones:** completed, in progress, not started.
- **Step name and description:** "Checking application connectivity."
- **Last update timestamp:** "Last updated at..."
- **Elapsed wait time:** helps users judge whether work is stalled.
- **Condition status:** "Waiting for reviewer" instead of a spinner.
- **Investigation path:** authorized links to logs/runbooks if unexpectedly slow.

If historical percentiles or SLOs exist, show them clearly labeled as reference benchmarks. **Never turn historical statistics into a guaranteed countdown timer for a live request.**

## 6. Timelines Must Clarify "Who Is Waiting on Whom"

A log reading only "Started / Updated / Finished" hides bottlenecks. Timelines should highlight **state and responsible actor**.

Example:

~~~text
Request: Create database orders-db for orders-api / staging
Operation: op-2042

14:00  RECEIVED                 Submitted by: developer in team-commerce
14:00  VALIDATED                Schema, permissions, policy, quota: PASS
14:01  QUEUED                   Platform scheduling execution
14:02  DATABASE CREATED         Resource: team-commerce/staging/orders-db
14:04  SECRET CONFIGURED        Reference created; secret value hidden
14:05  CONFIGURING BINDING      Platform granting connection access
       CONNECTION CHECK PENDING Next step once binding completes
~~~

When approval is required, separate clearly:

~~~text
09:10  REQUEST ACCEPTED
09:11  POLICY REVIEW REQUIRED
09:12  PR #42 CREATED
09:13  WAITING APPROVAL — production owner group
       NEXT ACTION — reviewer inspects changes on PR #42
~~~

Avoid styling pending milestones as errors. When user input is required, **assign ownership to the exact actor** and provide the button/link right there. Requesters should never guess whether to reply on a PR, file a ticket, or edit a form.

### Keep Detail Level Aligned With Permissions

A developer may view "configuring network" and an error code while lacking permission to view internal subnet IDs. Deep operator logs must stay protected. Clear timelines never require leaking infrastructure internals or secrets.

## 7. History Differs From Technical Logs and Audit Trails

Three datasets serve distinct audiences:

| Type | Primary Audience | Content |
| --- | --- | --- |
| **User-facing activity history** | Developers / service owners | Business-meaningful milestones, reasons, links, next actions |
| **Diagnostic logs/traces** | Platform / on-call | Execution internals, durations, exceptions, provider request IDs |
| **Audit trail** | Security / compliance / authorized owners | Actor, permissions/policies evaluated, changes, timestamps, approvals, outcomes |

One action can carry the same operation ID and correlation ID across all three, while **granularity and access permissions** differ. Never copy raw stack traces into the user activity feed.

### Minimal Historical Event Schema

Each event can include:

- Unique `eventId`; matching `operationId` and `requestId`.
- Monotonic `sequence` per operation or version for logical ordering.
- Stable `type` and `stepId`, e.g., `operation.step.completed`.
- `occurredAt` (when event happened); `recordedAt` (when persisted) if needed.
- `actorType`, `actorId`, or service identity within permitted visibility.
- `fromState`, `toState`, `attempt`, and transition reason.
- `resourceRefs`, PR/commit links, and authorized log links.
- `messageCode`, redacted `details`, and `correlationId`.
- `workflowVersion`/`templateVersion` when relevant to decisions.

Illustrative event example:

~~~json
{
  "eventId": "evt-2042-005",
  "operationId": "op-2042",
  "requestId": "req-2042",
  "sequence": 5,
  "type": "operation.step.completed",
  "stepId": "provision-database",
  "attempt": 1,
  "fromState": "RUNNING",
  "toState": "SUCCEEDED",
  "occurredAt": "2026-12-01T07:02:15Z",
  "recordedAt": "2026-12-01T07:02:16Z",
  "resourceRefs": ["team-commerce/staging/orders-db"],
  "correlationId": "trace-example-2042",
  "messageCode": "DATABASE_PROVISIONED"
}
~~~

Names and timestamps are **example data**, not a mandatory IDP protocol.

### Durable and Queryable

History must reside in durable storage or derive from a trusted event/audit store—**never only in browser memory**. Use append-only events paired with a current snapshot for fast queries, or a workflow engine with reliable transition history. Choose an architecture fitting your scale and audit needs; you do not need full event sourcing just to power a timeline.

## 8. Event Ordering, Duplicates, and Late Arrivals

Distributed systems may deliver events to the portal, API projections, and webhooks at different times. Applying whichever event **arrives last** can cause the UI to regress from `VERIFYING` back to `RUNNING` when an old event arrives late.

### Helpful Rules

1. Use **per-operation sequence/version numbers** for logical order; cross-host wall-clock timestamps are rarely sufficient.
2. Give events IDs for **deduplication**, since webhooks and queues may deliver duplicates.
3. Update state records only via **valid transitions** and optimistic compare-and-swap versioning.
4. Push-event clients must check version, ignore stale events, or re-fetch the snapshot from the status API.
5. On stream disconnects, use a **cursor** or `lastEventId` to fetch missed events if supported, then reconcile against the snapshot.
6. A stale event must never erase a newer failure or revert `FAILED` back to `RUNNING`.
7. Across multi-system views, show source/`observedAt`; "updated at" on one component does not prove everything synced.

~~~mermaid
sequenceDiagram
    participant W as Workflow
    participant E as Event store
    participant UI as Portal
    W->>E: Event seq=10 RUNNING
    W->>E: Event seq=11 VERIFYING
    E-->>UI: seq=11 VERIFYING
    E-->>UI: seq=10 RUNNING arrives late
    Note over UI: Ignore stale seq=10
    UI->>E: Read current snapshot if unsure
    E-->>UI: seq=11 VERIFYING
~~~

This diagram covers **a single operation**. When multiple operations touch one resource, add resource versioning and concurrency rules; never compare local sequences across two operations as a global order.

## 9. Current Status Should Summarize a Reconcilable History

`GET operation` must quickly return current status, while paginated event history may be long. Both must **stay consistent on identifiers and versions**.

Status response example:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "RUNNING",
  "stateVersion": 11,
  "currentStep": {
    "id": "configure-service-binding",
    "label": "Configuring access for orders-api",
    "state": "RUNNING",
    "attempt": 1
  },
  "target": {
    "serviceId": "team-commerce/orders-api",
    "environment": "staging"
  },
  "resourceRefs": ["team-commerce/staging/orders-db"],
  "createdAt": "2026-12-01T07:00:00Z",
  "updatedAt": "2026-12-01T07:05:00Z",
  "nextActions": [
    {"type": "WAIT", "label": "Wait for system completion"}
  ],
  "links": {
    "self": "/v1/operations/op-2042",
    "events": "/v1/operations/op-2042/events",
    "portal": "/operations/op-2042"
  }
}
~~~

Publish clear distinctions between:

- `updatedAt`: when operation state was recorded/updated.
- `observedAt`: when an external component was observed.
- `heartbeatAt`: last time worker/controller confirmed liveness, if tracked.
- `completedAt`: when operation reached a terminal state, if finished.

If heartbeats go silent for a while, never auto-fail the operation without timeout/reconciliation rules. Show "No recent updates; platform checking status" and provide support links once operational thresholds pass.

## 10. API Contract for Progress, History, and Resumption Actions

To support tracking across all channels, the API should expose:

| Purpose | Illustrative Endpoint | Meaning |
| --- | --- | --- |
| Submit request | `POST /v1/capability-requests` | Returns request/operation ID |
| View status | `GET /v1/operations/{id}` | Latest permitted snapshot |
| View history | `GET /v1/operations/{id}/events` | Paginated/cursor-based events |
| List by service | `GET /v1/services/{id}/operations` | Rediscover work when ID is forgotten |
| List my work | `GET /v1/operations?requestedBy=me` | Personal activity page |
| View available actions | Via `nextActions` or capability endpoint | Avoid guessing permissions in UI |
| Supply missing input | Dedicated action endpoint, versioned & authorized | Resumes from `WAITING_INPUT` |
| Retry/cancel if valid | Dedicated action endpoints | Prevents duplicates or accidental deletion |

These are **illustrative API designs**, not endpoints of a specific product. Use versioned contracts, published schemas, actor-scoped authorization, and strict cross-team isolation.

### Paginated History

~~~http
GET /v1/operations/op-2042/events?limit=20
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response:

~~~json
{
  "operationId": "op-2042",
  "events": [
    {
      "eventId": "evt-2042-010",
      "sequence": 10,
      "type": "operation.step.started",
      "stepId": "configure-service-binding",
      "occurredAt": "2026-12-01T07:04:00Z"
    },
    {
      "eventId": "evt-2042-011",
      "sequence": 11,
      "type": "operation.progress.updated",
      "stepId": "configure-service-binding",
      "occurredAt": "2026-12-01T07:05:00Z"
    }
  ],
  "nextCursor": "opaque-cursor-example",
  "snapshotVersion": 11
}
~~~

Cursors should be **opaque strings** so clients do not hardcode pagination assumptions. Publish sort order, page limits, handling of concurrent new events during pagination, and data retention windows. Some APIs paginate newest-first; consistency and zero missed events matter most.

### Receiving Status Post-Submit

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Idempotency-Key: create-orders-db-staging-001
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "name": "orders-db"
}
~~~

Response while processing:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Content-Type: application/json

{
  "requestId": "req-2042",
  "operationId": "op-2042",
  "state": "RECEIVED",
  "message": "Request accepted; resource provisioning continues.",
  "links": {
    "status": "/v1/operations/op-2042",
    "history": "/v1/operations/op-2042/events"
  }
}
~~~

`202 Accepted` does not mean the resource is `READY`. APIs may run fast pre-checks and reject immediately while deferring other checks to the workflow; document which validations happen at each stage.

## 11. Returning After Closing a Tab or Refreshing the Page

The primary meaning of "resume" is **resuming observation of the exact operation**, not necessarily restarting execution.

### Design Requirements

1. Once accepted, persist request/operation IDs on the backend alongside actor and target.
2. Return **stable deep links**, e.g., `/operations/op-2042`; never include bearer tokens or secrets in URLs.
3. Under **Service Catalog → Service → Activity**, allow filtering operations by service, environment, action type, and time.
4. Provide a **My Requests** page scoped to the current identity covering active, pending-my-action, and retained completed tasks.
5. On reload, **re-fetch the snapshot from the backend**; pre-close frontend state is never authoritative.
6. If sessions expire, prompt re-authentication and redirect back to the same resource if still authorized.
7. UI may cache view filters/steps locally, but must never rely on browser storage as the sole history store.

### Journey Simulation

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal
    participant API as Platform API
    participant WF as Workflow
    Dev->>Portal: Submit create database
    Portal->>API: Request with idempotency key
    API-->>Portal: 202 + op-2042
    Portal-->>Dev: Show deep link /operations/op-2042
    Dev->>Portal: Close browser / lose connection
    WF->>WF: Continue steps independently
    Dev->>Portal: Sign in again, open Activity
    Portal->>API: GET op-2042
    API-->>Portal: Current state + next actions
    Portal-->>Dev: Restore timeline and context
~~~

A **"Resume tracking"** button should reopen the status page, whereas **"Continue action"** appears only when the workflow genuinely needs user input or a decision.

## 12. Network Drop or Refresh Right When Clicking Submit: The Critical Edge Case

Users do not always receive the operation ID. Suppose the backend accepted the request, yet the HTTP response dropped in transit. If the frontend says "Submission failed" and the user clicks again, duplicates can occur.

### Deduplication Mechanisms

- **Submission ID / idempotency key:** generated by the frontend before sending and kept stable for the same intent within published bounds.
- **Key lookup/retry:** if a response is lost, resend with the same key and payload to retrieve the original operation, or perform an authorized lookup by submission ID.
- **Unique resource identity:** backend prevents two concurrent requests from creating the same resource via naming locks and concurrency control.
- **Never regenerate the idempotency key on HTTP retries** for the same unconfirmed submission.
- **Define scope and retention:** bind keys to actor/team/action/payload hash; never promise deduplication past expiry.
- **Never ignore prior workflow runs:** if an operation `FAILED` partially, inspect existing resource state before proposing retry.

### UI Handling Table

| Situation | What Is Known | How to Respond |
| --- | --- | --- |
| Submit returns `202` | Operation recorded | Navigate to timeline with operation ID |
| Client timeout, no response | Unknown if server received | "Submission unconfirmed"; lookup/retry idempotently |
| User double-clicks | Likely same intent | Disable button while sending; backend deduplicates |
| Refresh mid-submit | Browser may lose response | Recover via submission ID or check recent requests |
| Device switch post-submit | No local browser state | Check `My Requests` or service activity on backend |
| User intentionally creates a second resource | Distinct intent | Fresh request and distinct ID; still enforce policy |
| Old request `FAILED` with leftover resource | Side effects exist | Open old operation, inspect retry/cleanup; do not duplicate |

**Copy principle:** never say "Request was not sent" solely because an HTTP request timed out. Accurate wording is **"Unable to confirm submission"** until confirmed by the backend.

## 13. Resuming After Waiting on Users or Reviewers

An operation may **pause intentionally**: awaiting production approval, cost confirmation, or data-compatibility input. States like `WAITING_APPROVAL` and `WAITING_INPUT` must stand apart from system errors.

### Waiting-for-Input Flow

~~~mermaid
flowchart TD
    Op["Running operation"] --> Need{"Needs decision or data?"}
    Need -- "No" --> Run["Continue execution"]
    Need -- "Needs approval" --> Review["WAITING_APPROVAL"]
    Need -- "Needs user input" --> Input["WAITING_INPUT"]
    Review --> Approved{"Approved?"}
    Approved -- "Yes" --> Revalidate["Revalidate plan, policy, and versions"]
    Approved -- "No" --> Rejected["REJECTED + reason"]
    Input --> Supplied["User supplies versioned info"]
    Supplied --> Revalidate
    Revalidate --> Run
    Revalidate --> Stale["Plan changed: require re-review"]
~~~

### Information to Display

| State | What to Display | Available Actions |
| --- | --- | --- |
| `WAITING_APPROVAL` | Pending group/role, reason, PR link, request timestamp | View PR, add context, cancel if allowed |
| `WAITING_INPUT` | Question to answer, target fields, deadline if any | Edit and supply info; never open a separate request |
| `REJECTED` | Denial decision, disclosable reason | Revise request or open policy exception |
| `EXPIRED` | Why it expired, which draft data remains reusable | Start fresh from draft or re-request review |
| `REVALIDATING` | Rechecking changes after wait | Monitor; inspect new plan if differences appear |

Never "resume" by blindly applying a production plan whose conditions shifted during the wait without rechecking quotas, policies, permissions, and source revisions. When a review covered specific content, editing the payload must re-evaluate approval per process.

### Preserving Context Across PR Handoffs

The operation page should link to the PR, reviewers, manifest diff, policy checks, and post-merge execution operation. Conversely, the PR should carry the operation/request ID so developers can jump back to the portal after review.

## 14. Resuming After Partial Failure: Retry, Repair, Cancel, or Start Over?

An interrupted task may stem from a **user disconnect** or an **actual workflow failure**. Both require distinct actions.

| Action | When Used | Risks to Control |
| --- | --- | --- |
| **Resume viewing** | User returns after disconnect | Must never re-run resource creation commands |
| **Resume workflow** | Operation is `WAITING_INPUT` and user supplies valid data | Revalidate and version inputs |
| **Retry step** | Step hit transient error and supports idempotent rerun | Must not duplicate resources/bindings |
| **Retry operation/recovery** | Multi-step failure needing dedicated recovery workflow | Link history and account for prior side effects |
| **Repair manually** | Operator intervention needed for unrecoverable errors | Assign owner, runbook, audit, and updated state |
| **Cancel** | Work still cancellable and policy permits | Cancel does not always imply rollback/cleanup |
| **Rollback/compensate** | Valid recovery plan exists | Never promise reverting irreversible data changes |
| **New request** | User changed intent or old request ended | Never blindly reuse old names/keys/permissions |

### Partial Database Failure Example

Database creation comprises: provision resource, configure secret reference, bind service, and verify connection. During binding, the IAM API fails.

~~~text
Operation op-2042: FAILED (PARTIAL EFFECTS)
- provision-database:      SUCCEEDED
- create-secret-reference: SUCCEEDED
- bind-service-identity:   FAILED (temporary dependency error)
- verify-connection:       NOT_STARTED

Resource exists: team-commerce/staging/orders-db
Capability ready: NO
Available next action: Retry binding step (authorized)
Alternative: Open platform support runbook
~~~

The **Retry binding** button must carry operation ID, failed step, attempt, and real resource state. It must never re-invoke **create database** from scratch. If provider responses leave resource existence ambiguous, reconcile before retrying.

### Actionable Error Display

> **Unable to complete database connection.** The database was provisioned, but service binding failed on its second attempt. The resource is not yet ready for the application. You can retry the binding step or open a support request. Operation ID: `op-2042`.

Never use auto-dismissing toast banners as the sole home for important errors.

## 15. Orchestrating "Continue" Actions by State and Permissions

Do not create a single **Resume** button that behaves identically in every state. Use a **next-action resolver** governed by state, policy, actor, and side effects.

| Operation State | Default Action | Checks Required |
| --- | --- | --- |
| `RECEIVED` / `VALIDATING` | View progress | Prevent duplicate submissions |
| `WAITING_APPROVAL` | View review/PR | Who can approve, did payload change? |
| `WAITING_INPUT` | Supply details | Who can edit, are schema/plan still valid? |
| `QUEUED` / `RUNNING` | Monitor | Is cancellation allowed, is heartbeat alive? |
| `RETRYING` | Inspect attempts and caps | Avoid unnecessary manual attempts |
| `VERIFYING` | Monitor readiness | Never label `READY` prematurely |
| `FAILED` | Inspect error and recover | Retryable? Resource exists? Who may retry? |
| `REJECTED` | Edit/re-propose if valid | Denial reason and review policy |
| `CANCELLED` | Inspect cleanup result | Any leftover side effects? |
| `SUCCEEDED` | Open deliverables and docs | Is current resource still healthy? |

**Actions may be absent** if the user lacks permissions or the workflow forbids them. The backend must authorize every action independently of whether the portal hid a button.

### Suggested Next-Actions Response

~~~json
{
  "operationId": "op-2042",
  "state": "WAITING_INPUT",
  "stateVersion": 17,
  "nextActions": [
    {
      "type": "PROVIDE_INPUT",
      "label": "Supply connection details",
      "actionId": "act-17-input",
      "targetStep": "review-connection",
      "requiredFields": ["approvedServiceRef"]
    },
    {
      "type": "CANCEL",
      "label": "Cancel request",
      "actionId": "act-17-cancel"
    }
  ]
}
~~~

This is a **contract example** only. Real implementations must enforce authorization, state versioning, and single-execution guarantees. `actionId` or `stateVersion` detects clicks made on stale cached views.

## 16. API for Continuation Actions: Preventing Race Conditions and Replays

Actions taken after a workflow pauses can also suffer duplicate clicks or concurrent edits by two users. Enforce optimistic concurrency, idempotency, and audits.

Example supplying input to an operation in `WAITING_INPUT`:

~~~http
POST /v1/operations/op-2042/actions/provide-input
Authorization: Bearer <access-token>
Idempotency-Key: op-2042-provide-input-v17
If-Match: "17"
Content-Type: application/json

{
  "approvedServiceRef": "team-commerce/orders-api",
  "actionId": "act-17-input"
}
~~~

Illustrative response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Content-Type: application/json

{
  "operationId": "op-2042",
  "state": "VALIDATING",
  "message": "Additional information received; revalidating."
}
~~~

If the operation was cancelled or `stateVersion` shifted while the user edited the form, return `409 Conflict` or `412 Precondition Failed` per contract. The UI should state **"Status changed; reload progress before continuing"** while preserving entered inputs if possible.

Never treat `If-Match` as a security control; authorization still validates actor and resource.

### Cancellation and Rollback

`Cancel` must communicate **real side effects**: the operation stops at the next safe point, already-created resources may linger awaiting cleanup, and some steps may be irreversible. For database deletions or data migrations, mid-flight cancellation needs explicit policies; never promise returning to the original state without verified guarantees.

## 17. Polling, Long Polling, SSE, and Webhooks: Progress Update Mechanisms

Not every system needs complex real-time streaming. Match transport to request load, latency needs, and reliability.

| Mechanism | Strengths | Tradeoffs / Requirements |
| --- | --- | --- |
| **Periodic `GET` polling** | Simple to build, easy refresh recovery | Wasteful if too frequent; needs backoff/rate limits |
| **Long polling** | Fewer empty responses, simpler client than streams | Holds server connections; needs timeouts and reconnects |
| **Server-Sent Events (SSE)** | Good one-way push updates for portals | Needs auth, reconnect, cursor/replay or snapshot fallback |
| **WebSocket** | Bi-directional, suits complex interactions | Harder connection management, auth, scaling, recovery |
| **Webhooks for CI/external systems** | Avoids continuous pipeline polling | Delivery can duplicate/drop/lag; needs signing, retry, idempotency |
| **Git/PR status checks** | Visible directly during code review | May not cover full workflow; must link to unified status |

### Default Selection Rule

For an IDP MVP, **polling with backoff backed by a durable status endpoint** is usually enough to start. As UX demands and scale grow, add SSE or webhooks—**never discard the snapshot source needed for recovery**.

### Reconnecting After Disconnect

1. Client retains operation ID and last processed sequence/cursor if any.
2. Once network returns, refresh auth session if expired.
3. Fetch current snapshot from the status API.
4. Fetch events newer than the cursor if supported.
5. Discard duplicates/stale events and rebuild timeline in logical order.
6. If the cursor expired, reload paginated history as available.
7. Never re-trigger resource creation simply because an update stream dropped.

**Important:** push notifications optimize display latency; they never replace durable history storage.

## 18. Webhooks and Events: Design for At-Least-Once Delivery, Never Assume Exactly-Once

When CI needs to know a resource is `READY` before running migrations or smoke tests, the platform can emit a completion event:

~~~json
{
  "eventId": "evt-ready-2042",
  "eventType": "platform.operation.completed",
  "operationId": "op-2042",
  "operationType": "managed-database.provision",
  "state": "SUCCEEDED",
  "resourceId": "team-commerce/staging/orders-db",
  "resourceReadiness": "READY",
  "occurredAt": "2026-12-01T07:08:00Z",
  "sequence": 23
}
~~~

Event consumers must:

- Verify sender identity/signature and permissions.
- Deduplicate by `eventId` or a stable key per event type.
- Re-read status when events may be stale or out of order.
- Launch dependent tasks only when **completion/readiness contracts** pass.
- Implement retry/backoff, dead-letter queues, or failure diagnostics.
- Never assume webhooks deliver exactly once; design for at-least-once and reconciliation.
- Exclude secrets and unnecessary sensitive data from payloads.

If a consumer misses a webhook, it can still query by operation ID or search by correlation/request ID within permitted scope.

## 19. Service Catalog and "My Requests" as Recovery Anchors

Users forget operation IDs. Provide **two discovery paths** alongside deep links.

### From the Service Catalog

Service pages include an **Activity / Changes** tab filterable by:

- Environment: dev, staging, production, preview.
- Job type: create service, provision resource, deploy, grant access, decommission.
- Status: running, waiting approval, needs input, failed, completed.
- Timeframe: recent, date range, or commit/PR.
- Actor and team when viewer is authorized.
- Related resources, operation ID, PR ID, and outcomes.

### From My Requests

Personal views should prioritize three buckets: **needs my action**, **waiting on system/others**, and **completed/needs review**. In enterprises with many services, this lets users locate work after switching machines without relying on browser history.

Summary table example:

| Request | Status | Last Updated | Action Needed |
| --- | --- | --- | --- |
| Create DB for `orders-api` / staging | `RUNNING` | 14:07 | Monitor |
| Increase memory `payments-api` / production | `WAITING_APPROVAL` | 13:20 | Open PR #42 |
| Create preview PR #184 | `FAILED` | 11:05 | Inspect image pull error |
| Decommission preview PR #172 | `SUCCEEDED` | Yesterday | View cleanup history |

Entries and times above are illustrative. The "Action Needed" column must come from **next-action policy**, never guessed solely from status labels.

## 20. Handoffs Between Portal, CLI, API, and Git Must Not Drop the Journey

A developer might start in the portal, check progress in a terminal, review a PR in Git, and get notified by CI. Every touchpoint needs **consistent IDs and status language**.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal
    participant API as Platform API
    participant CLI
    participant Git as PR / GitOps
    Dev->>Portal: Request change for production
    Portal->>API: Submit intent
    API-->>Portal: op-3401, review required
    Portal-->>Dev: Deep link + PR reference
    Dev->>Git: Review PR and provide comment
    Git->>API: Approval event
    Dev->>CLI: idp operations get op-3401
    CLI->>API: Read operation and events
    API-->>CLI: RECONCILING / current step
    CLI-->>Dev: Same IDs and next action
~~~

### Standard Handoff Payload

- `serviceId` / `resourceId` and environment.
- `requestId`, `operationId`, `correlationId`.
- PR URL, commit SHA, and desired/applied revision when applicable.
- Operation type, current state, next actions, and `updatedAt`.
- Authorized links back to portal/status API, runbooks, and dashboards.
- Zero tokens or credentials inside URLs or copyable commands.

### CLI Remains Usable After the Portal Closes

~~~bash
# Illustrative syntax, not an actual CLI
idp operations list --service team-commerce/orders-api --status active
idp operations get op-2042 --output json
idp operations history op-2042 --limit 50
idp operations wait op-2042 --until terminal --timeout 15m
~~~

A timed-out `wait` command **does not cancel the workflow**. The CLI must print the operation ID, last observed status, and re-check instructions. A `request` command's exit code may report successful submission while the resource is not yet `READY`; docs must spell out that distinction.

## 21. GitOps: PR History Cannot Replace Rollout History

With declarative Git configuration, at least four milestones exist:

1. **PR_CREATED:** change proposal opened for review.
2. **PR_MERGED:** desired state approved on a new commit.
3. **RECONCILED/APPLIED:** controller applied the revision or is syncing.
4. **READY/HEALTHY:** deployment/resource passes live criteria.

A "create PR" operation can mark `SUCCEEDED` after step 1, while deployment continues onward. User timelines must **link operations together**, explicitly stating completion contracts and rollout timing.

### Example When Interrupted

A PR is approved and merged at 10:00; the GitOps controller loses connectivity at 10:01. The developer returns at 10:10 and sees the PR merged. If the portal reads only PR state, it reports completion falsely. Instead:

> **PR merged, awaiting infrastructure sync.** Desired revision: `abc123`; observed revision: `older456` (last updated 10:01). Workload is not yet confirmed `READY`. Inspect operation `op-3401` to track reconciliation.

When the controller reconnects, it reconciles and emits events; portal/CLI reflect the new revision, health, and outcome. If rollout fails, status links to logs, runbooks, and appropriate rollback/revert procedures.

## 22. Ambiguous States: UNKNOWN, STALE, and Suspected Stalls

Progress UIs must avoid two mistakes: **assuming no updates equals failure** and **assuming no errors equals healthy**.

### Scenarios to Distinguish

| Scenario | Meaning | UI Behavior |
| --- | --- | --- |
| Worker running with heartbeats | Evidence of active execution | Show current step and last update time |
| Slow step within timeout | No final conclusion yet | Show elapsed time and reference SLO if available |
| Worker missed heartbeats | Workflow not necessarily failed | Show "checking status," trigger reconciliation/escalation per policy |
| Status API unreachable | UI lacks fresh state | Show last snapshot labeled `STALE`, timestamp, and retry button |
| Provider timed out | Uncertain if resource created | Flag reconciliation needed; do not blindly retry creation |
| Event stream dropped | Intermediate events may be missed | Fetch snapshot, catch up missed events via cursor |
| Catalog lagging | Resource may already be `READY` at runtime | Explain source/sync lag; offer authorized direct link |

**Never transition an operation to `FAILED` client-side merely because connectivity dropped.** Terminal states belong to the workflow/controller under published rules, backed by live reconciliation.

### Example Message

> **Unable to verify latest progress.** Last successful update: 14:07, status at that time: `RUNNING`. Provisioning may still be continuing on the platform. Refresh status; if operational thresholds pass, open support with ID `op-2042`.

Do not show only a "Recreate" button when state is ambiguous, as that invites duplicate resources.

## 23. Retention and Revisitability of History

History must persist long enough for users to return the next day or for platform teams to investigate incidents, without retaining every log and sensitive payload forever.

### Decisions to Publish

- **Operation history retention:** retention period for events, errors, steps, and outputs.
- **Audit retention:** separate legal/compliance policy, often longer than UI history.
- **Diagnostic log retention:** granularity limits and correlation ID searchability.
- **Cursor/event replay retention:** how long events remain replayable for SSE/webhook reconnects.
- **Archived/deleted operations:** how the UI behaves once history archives or expires.
- **Resource lifecycle:** resources often outlive archived creation operation histories.
- **Personal data minimization:** store only necessary actors/fields; strip secret payloads.
- **Access control:** users switching teams/roles see only history permitted by current policy.

Never promise "accessible forever" if history expires after 30 days. State retention windows and audit/support paths for archived records.

### Useful History Invariants

- Every significant state transition records an event.
- Never rewrite past events to "clean up" a timeline; record operational corrections as new events with provenance.
- Events record **what happened**, not speculative predictions.
- Request and operation IDs stay immutable across retention; renaming a service never breaks links.
- Permission-redacted fields are handled cleanly without leaking through previews or errors.
- Timestamps use machine-readable standards (e.g., ISO 8601), localized to user time zones in UI.

## 24. Security and Authorization Across Status, History, and Recovery

An operation ID is an identifier, **not an access token**. Knowing an ID does not authorize viewing timelines, logs, or clicking retry.

Distinguish permissions:

| Permission | Scope |
| --- | --- |
| **View own operation** | Read status of own requests with permitted fields |
| **View service activity** | View team/service history within assigned scope |
| **View diagnostics** | View operator-level logs/traces/provider errors |
| **Approve/reject** | Make review decisions per policy |
| **Provide input** | Update fields while waiting and still valid |
| **Retry/repair** | Run defined recovery steps or workflows |
| **Cancel/rollback** | Stop or revert per rules and impact |
| **Export audit** | View/export full history per audit permissions |

Enforce backend authorization on both status `GET` and action `POST` endpoints. Avoid:

- Sequential guessable IDs behind unauthenticated/unscoped endpoints.
- Embedding bearer tokens or secrets in deep links, PR comments, or notifications.
- Leaking credential-bearing stack traces into user-facing history.
- Letting regular users read logs exposing another team's topology, network IDs, or private data.
- Treating submit-time permissions as permanent after access is revoked.
- Triggering retry/cancel via `GET`; state-changing actions require authenticated, audited APIs.

For CI, use scoped workload identities and short-lived tokens. When webhooks push status externally, verify recipients are authorized for the payload data.

## 25. Discoverability and Support: Never Leave Users Stranded When Self-Service Stops

Even with great UX, some errors cannot be self-fixed: provider outages, locked resources, complex drift, or data restoration.

### Escalation Interface Essentials

- **Plain explanation:** "Network permission step failed; platform inspection needed."
- **Operation ID and service ID:** sufficient identifiers for support lookup.
- **Timeline and failed step:** spare users from recounting every click.
- **Correlation ID:** lets operators locate traces/logs immediately.
- **Responsible owner/group:** platform support/on-call/capability owner per catalog.
- **Impact scope:** production vs. dev, whether partial resources exist.
- **Safe actions:** open context-filled ticket, read runbook, retry when permitted.
- **Support status:** if a ticket/incident exists, link back to the operation.

Contacts and links must come from live configuration; never display placeholder emails or nonexistent support channels.

### Appropriate Handover Message

> Step `configure-service-binding` failed after permitted automatic retries. The database exists, yet the application cannot use it. Platform team inspection is needed. When opening support, IDs `op-2042` and `trace-example-2042` provide full context; do not recreate the database.

## 26. Measuring Resumption Experience via End-to-End Journeys

Counting status-page views or emitted events **does not tell you whether developers overcome interruptions**.

| Metric | Suggested Definition | Question Answered |
| --- | --- | --- |
| **Resume success rate** | Share of users returning and locating the right operation post-interruption | Are deep links/activity/history working? |
| **Time to recover context** | From reopening to recognizing status and next action | Is the status screen clear? |
| **Operation completion rate** | Ratio of workflows reaching completion contract | Are golden paths reliable? |
| **Time to usable capability** | From request to resource/operation `READY` per contract | Does self-service deliver outcomes? |
| **Time in waiting states** | Duration in approval/input/queue | Who/where is blocking users? |
| **Status freshness lag** | Gap between event source and UI/API snapshot | Are updates timely? |
| **Duplicate request rate** | Duplicate requests from reloads/network retries | Are idempotency and submit feedback solid? |
| **Recovery success rate** | Share of `FAILED`/`PARTIAL` repaired cleanly without duplicates | Are retry/cleanup paths safe? |
| **Manual escalation rate** | Share requiring platform team help, by error code | Where does self-service break down? |
| **Abandoned waiting rate** | Requests waiting on input/approval that expire or stall | Are notices and next actions easy to find? |
| **History lookup success** | Success locating past operations from service/My Requests | Is discoverability sufficient? |
| **Developer satisfaction** | Post-journey surveys and failure interviews | Do users trust statuses? |

**Segment by capability, environment, workflow version, and channel** so dev previews are never conflated with production database changes. An operation slowed by approvals will not be fixed by scaling worker CPUs; fix the review bottleneck.

### Illustrative Telemetry Event

~~~json
{
  "event": "platform.operation.view_resumed",
  "operationId": "op-2042",
  "serviceId": "team-commerce/orders-api",
  "entryChannel": "portal",
  "previousChannel": "cli",
  "lastKnownState": "RUNNING",
  "currentState": "VERIFYING",
  "interruptionType": "session-ended",
  "hasNextAction": false
}
~~~

Never log sensitive payloads, tokens, or unnecessary user details. For repeatable events, deduplicate or define sample windows to avoid inflating metrics.

## 27. Acceptance Testing Matrix for Status, History, and Resumption

| Scenario | Expected Outcome |
| --- | --- |
| Submit succeeds, API returns `202` | Returns operation ID and link; UI states "accepted," not `READY` |
| Tab closed mid-workflow | Backend continues; deep link reopens exact operation |
| Session expires | Prompts login and redirects back; state preserved |
| Operation ID forgotten | Found via service catalog/My Requests within permissions |
| API response lost after submit | Queryable/retriable via key without duplicate resources |
| User clicks Submit repeatedly | Backend idempotent, returns same operation per contract |
| Workflow requires approval | Timeline shows pending group, PR link, and next action |
| Workflow awaits input | Clearly identifies fields needed; form retains context |
| User edits input while state changes | Reports conflict/version mismatch; never overwrites newer state |
| Worker crashes mid-provisioning | Durable operation history survives; retry reconciles resources |
| Step fails partially | Lists created resources, error code, and repair/cleanup path |
| Out-of-order push events | UI ignores stale events; snapshot never regresses |
| SSE/webhook interrupted | Reconnects via cursor/snapshot without losing progress |
| Status lagging/unavailable | Shows timestamp, source, and `STALE`/`UNKNOWN` notice |
| PR merged before GitOps applies | Timeline separates PR merge, reconcile, rollout, and `READY` |
| Resource health degrades post-creation | Creation operation remains `SUCCEEDED`; resource health updates |
| User unauthorized to read operation | API and portal filter/withhold sensitive metadata |
| Retry action triggered twice | Idempotency/versioning prevents conflicting recovery workflows |
| Cancelled after partial creation | Discloses remaining side effects; never claims cleanup done until verified |
| History past retention | Shows retention notice and authorized audit path |

### Given–When–Then Criteria Examples

**Given** a developer received `op-2042`, **when** they close the browser during provisioning, **then** the workflow continues; returning via Service Catalog surfaces latest status and history.

**Given** a network timeout after submit, **when** resending the same valid idempotency key and payload, **then** the backend returns the existing operation or runs once without creating a second database.

**Given** an operation is `WAITING_INPUT`, **when** the user supplies requested info with a matching state version, **then** the workflow revalidates and resumes; history records actor, timestamp, and authorized field changes.

**Given** a database was created while binding failed, **when** the user returns a day later, **then** the timeline still shows the existing resource, failed step, and repair action; retrying never creates a new database.

**Given** a newer `VERIFYING` event arrives before an older `RUNNING` event, **when** the portal processes both, **then** the current snapshot does not regress to `RUNNING`.

**Given** a user's service permissions were revoked, **when** opening an old deep link, **then** the backend enforces current permissions and leaks no unauthorized diagnostics.

## 28. Case Study: Preview Environment Interrupted Mid-Creation

**Context:** a developer requests a preview environment for `orders-api` pull request `#184` with a 24-hour TTL.

Actual backend timeline:

~~~text
10:00  POST request accepted; operation op-3105 created
10:01  Namespace created
10:02  GitOps manifest committed
10:03  Reconciler started
10:04  Developer closed browser
10:05  Image pull failed, retry scheduled
10:08  Retry succeeded, pods created
10:09  Readiness checks passed
10:10  Preview endpoint available; READY
10:12  Developer signed in from another device
~~~

The legacy portal saved no operation link and showed only an in-tab spinner. At 10:12, the developer assumed the request vanished and created a second environment.

### New Design

1. At 10:00, the portal displays `op-3105` and its deep link, adding the operation to `orders-api`'s Activity log.
2. Backend stores sequenced events per step, including the image-pull retry and outcome.
3. Closing the tab never cancels the workflow.
4. At 10:12, the user checks My Requests or Service Activity; the UI loads current snapshot and history from the backend.
5. UI displays `SUCCEEDED` with preview `READY`, URL, commit/PR, TTL, and expiration time.
6. If the developer re-submits the same intent out of uncertainty, idempotency/deduplication returns the original operation per contract.
7. At TTL expiration, a separate cleanup operation tracks until the resource is genuinely reclaimed.

### Self-Assessment Questions

1. Which events belong in the operation's history?
2. If image pull fails three times before recovering, how should the timeline display it without looking terminally `FAILED`?
3. When the user returns 12 minutes later, what data restores full context?
4. If a push `RUNNING` event arrives after `READY`, how must the client handle it?
5. If the user loses repository access, should they still view the old operation? Why or why not?
6. If TTL cleanup fails, what statuses should the resource and initial creation operation display?
7. When is a **Retry** button appropriate vs. only **View results**?

A passing design proves users **never need an open browser connection** to track and resume work safely.

## 29. Practical Implementation Roadmap for Platform Teams

Without a unified operation system yet, start with **one complete journey** rather than building pretty timeline dashboards across disconnected workflows.

1. **Choose a high-value capability:** standard service creation, database provisioning, or preview environment.
2. **Define the completion contract:** what `SUCCEEDED` means for the operation and `READY` for the resource; separate approval/GitOps/deployment.
3. **Standardize IDs and state machines:** request ID, operation ID, resource ID, step IDs, and terminal states.
4. **Persist durable workflow state:** survive restarts, crashes, retries, and history lookups independently of open tabs.
5. **Build status + event APIs:** snapshot, timeline, pagination, authorization, timestamps, versions, and errors.
6. **Add deep links and Activity views:** searchable from service catalog, My Requests, and operation ID.
7. **Implement a next-action resolver:** pending states, input prompts, retries, cancellations, and support scoped by permissions and side effects.
8. **Add idempotency/reconciliation:** prevent duplicates, reconcile providers post-timeout, and support safe step retries.
9. **Layer in push/webhooks as needed:** keep snapshot APIs as recovery bedrock; handle late/duplicate events.
10. **Test real interruptions:** tab reloads, logouts, post-submit disconnects, worker crashes, PRs merged before rollout, provider timeouts.
11. **Observe and iterate:** monitor resumption rates, history discovery, error recovery, time to usable resources, and tickets.

**Clear ownership:** the IDP product owner owns end-to-end UX; capability owners define completion/readiness; the workflow/platform team owns state transitions and history; security owns permissions and audits; operators provide runbooks/health/incident status. When split across teams, designate one maintainer for the shared status contract.

## 30. Checklist for Publishing Status and Resumption

- [ ] Every accepted async request receives a stable request/operation ID and deep link.
- [ ] Portal, CLI, API, and Git distinguish accepted, processing, awaiting approval, and final outcomes.
- [ ] Operation state is separate from resource lifecycle, readiness, and runtime health.
- [ ] Every workflow publishes its state machine, step labels, and completion criteria.
- [ ] Current status carries timestamps/source; stale data is flagged when relevant.
- [ ] Timeline captures historical events, attempts, failed steps, responsible parties, and links.
- [ ] History survives reloads, logouts, device switches, and controller restarts.
- [ ] My Requests and Service Activity allow finding operations without remembering IDs.
- [ ] Clients reconnect after stream drops via snapshots/cursors without re-triggering side effects.
- [ ] Submit and retries are idempotent; backend prevents duplicates if responses are lost.
- [ ] Next actions match `WAITING_APPROVAL`, `WAITING_INPUT`, `FAILED`, `CANCELLED`, and current permissions.
- [ ] Retry step, retry operation, resume viewing, and new request have distinct semantics.
- [ ] Partial failures list existing resources, recovery status, and cleanup paths.
- [ ] Cancel is never confused with completed rollback/cleanup.
- [ ] PR merge, reconcile, rollout, and `READY` are cleanly linked and reported independently.
- [ ] Duplicate/out-of-order events never regress timelines or re-run actions.
- [ ] Status, events, logs, next-action endpoints, and webhooks enforce authorization.
- [ ] Timelines and notifications never leak secrets, credentials, or sensitive details.
- [ ] Retention policies, log/audit links, and expired-history behavior are defined.
- [ ] Tests cover network drops, session expiry, provider timeouts, worker crashes, and permission changes.
- [ ] Metrics measure resume success, time to recover context, time to `READY`, and support escalations.

## 31. Conclusion

An IDP with trustworthy self-service **never ties execution progress to the lifespan of a browser tab**. The platform must persist requests and execution states, expose clear historical trails, identify who or what is waiting on whom, and always offer the right next step.

When **progress status, history, and continuation actions** share a single contract across the service catalog, portal, CLI, API, and Git, developers can lose connectivity, close their laptops, switch tools, or hit partial failures and still recover their exact work safely. That capability is central to operating an Internal Developer Platform as **a true internal product**, lowering manual support overhead and speeding up time from request to usable outcome.
