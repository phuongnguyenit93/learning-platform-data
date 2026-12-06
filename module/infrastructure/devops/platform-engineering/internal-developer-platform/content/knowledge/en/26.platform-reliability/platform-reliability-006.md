# Displaying Degraded States Instead of Asserting Unverified Outcomes

A developer clicks the button to create a database in the Internal Developer Platform (IDP). The API sends a request to the cloud provider, yet the connection times out before receiving a response. The portal displays "Database creation failed" and enables the Create button again. The developer retries; the provider had actually created the database on the first attempt, so the second attempt creates an extra resource. Another scenario: the provider reports the database as Ready, yet the catalog and secret binding have not updated. The portal displays "Service ready" even though the application still cannot connect. In both cases, the problem lies in how the platform communicates what it knows.

A reliable system does not always know actual state instantaneously. Network partitions, timeouts, stale caches, delayed events, provider outages, and asynchronous workflows can all leave evidence incomplete. When that happens, UIs and APIs must represent **what is verified, what is pending, what is degraded, and what is unknown**. An UNKNOWN state does not mean the operation definitely failed; it means the system lacks sufficient evidence to assert success or failure.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP helps developers self-serve service creation, resource provisioning, and deployment via golden paths. Users rely on the portal, self-service APIs, service catalog, workflow statuses, and deployment statuses to decide next steps. If the platform falsely reports green, developers may continue acting on nonexistent state; if it falsely reports red, they may retry and create duplicate side effects. This lesson covers honest status models, separating operation state from data freshness, designing APIs/UIs for degraded mode, handling unknown outcomes, safe retries/cancellations, status aggregation, observability, runbooks, and testing.

Statuses, schemas, messages, and examples in this lesson are reference models. Organizations must define semantics around their workflows, provider contracts, security policies, and developer expectations. No single status label fits every resource type or every journey.

## 1. Why Display Degraded States?

An IDP encounters many situations with incomplete evidence:
- The API accepted the request yet the workflow has not started.
- The provider executed a side effect yet the response was lost.
- The resource is Ready at the provider yet the catalog has not reconciled.
- Secrets were issued yet the workload has not received them.
- The dashboard query backend is unavailable, so displayed data is an older snapshot.
- Events arrive late or out of order.
- The control plane is unreachable while existing workloads keep running.
- A dependency is partially operational, affecting only specific operations/regions.

If a UI offers only green/red states, it forces a distributed system to jump to premature conclusions. Labels like "Success" and "Failed" demand strong evidence and explicit definitions.

### 1.1. Consequences of Dishonest Statuses

| Dishonest display | Likely user behavior | Risk |
|---|---|---|
| Showing Success upon request acceptance | Developer proceeds to deploy or send traffic | Using an unready resource |
| Showing Failed on timeout when provider created resource | Developer resubmits | Duplicate resources and cost |
| Showing Healthy from stale cache | On-call ignores incident | Decisions based on stale data |
| Showing Degraded without naming affected parts | Developer halts all work | Unnecessary disruption |
| Showing Unknown as a terminal error | Developer deletes or recreates | Lost track of side effects |
| Showing Green when evaluator lacks data | Team believes SLO is met | False confidence |
| Showing Pending indefinitely | User waits with no actionable step | Abandoned workflows |

### 1.2. Core Principles

1. Only assert what has evidence and matches scope.
2. Separate operation state from observed state.
3. Show the timestamp and source of the last verification.
4. UNKNOWN is a valid state; never silently convert it to success or failure.
5. State clearly which capabilities remain usable and which are restricted.
6. Offer retry/cancel actions only when the backend knows they are safe.
7. When data is stale or missing, never use it to expand permissions or verify security conditions.
8. When new evidence arrives, update versioned state and preserve transition history.

## 2. Separating Status Dimensions Instead of Cramming Everything into One Enum

A common design flaw uses a single status field to represent everything. For example, READY, DEGRADED, STALE, UNKNOWN, FAILED, and RUNNING get placed side by side even though they describe different aspects.

Separate at least four dimensions:

- **Operation state:** Which step is the task or resource currently in?
- **Capability availability:** Which functions can users currently perform?
- **Freshness:** How recently was the evidence updated?
- **Confidence/verification:** By which source and to what degree was the conclusion verified?

For example, a database might report:
- Operation state: SUCCEEDED.
- Observed resource state: READY.
- Catalog sync: PENDING.
- Freshness: FRESH.
- Overall capability: DEGRADED because secret binding is incomplete.

Or a workload might report:
- Last observed state: HEALTHY.
- Freshness: STALE.
- Confidence: LOW.
- Current state: UNKNOWN because the control plane lost connectivity.

### 2.1. Operation State

| State | Meaning | Terminal? |
|---|---|---|
| ACCEPTED | Request received and assigned an identity | No |
| QUEUED | Waiting for worker/dependency | No |
| RUNNING | Executing | No |
| WAITING_APPROVAL | Waiting on an authorized decision | No |
| VERIFYING | Side effect occurred; verifying postconditions | No |
| SUCCEEDED | Final outcome verified per contract | Yes |
| FAILED | Evidence of terminal error; no further automatic retries | Yes |
| CANCELLED | Safely cancelled per workflow semantics | Yes |
| EXPIRED | Request exceeded deadline/TTL per policy | Yes |
| NEEDS_ATTENTION | Partial side effect occurred; requires human/process intervention | Yes or intervention state |
| UNKNOWN | Insufficient evidence to determine current outcome | Not necessarily; needs reconciliation |

UNKNOWN can be a temporary observation state rather than a workflow terminal state. If the workflow store is lost or unreachable, the UI may know the request ID without being able to assert the task stopped.

### 2.2. Capability Availability

| State | Meaning | Example |
|---|---|---|
| AVAILABLE | Capability operates per contract | Catalog reads and service creation normal |
| DEGRADED | Subset of functions restricted | Cloud provisioning queued while Git still works |
| READ_ONLY | Readable but writes blocked | Catalog snapshot during API outage |
| UNAVAILABLE | Capability cannot be served | Identity API cannot authenticate new sessions |
| MAINTENANCE | Paused per schedule or operational decision | Provisioning under maintenance |
| UNKNOWN | Insufficient telemetry to determine | Health evaluator not updating |

### 2.3. Freshness and Verification

| State | Meaning |
|---|---|
| FRESH | Data within freshness budget |
| AGING | Data approaching stale threshold |
| STALE | Data exceeded freshness budget |
| MISSING | Required data absent |
| UNKNOWN | Freshness or source cannot be determined |

Freshness is a property of evidence. A resource may genuinely be READY while the status projection is stale; conversely, a resource may have failed while an old snapshot still says READY. Never flip operation state to FAILED merely because data went stale.

Confidence should be expressed through concrete evidence such as authoritative source, successful verification, version match, and timestamps. Avoid displaying fabricated confidence percentages without an explainable statistical model.

## 3. Building a Status Model for a Workflow

A provisioning workflow can use the following state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> REJECTED: Policy/input denied
    VALIDATING --> QUEUED: Valid request
    VALIDATING --> RUNNING: Immediate execution
    QUEUED --> RUNNING: Worker claims job
    RUNNING --> VERIFYING: Provider operation completed
    RUNNING --> RETRY_WAIT: Retryable failure
    RETRY_WAIT --> RUNNING: Retry budget remains
    VERIFYING --> SUCCEEDED: Postconditions verified
    VERIFYING --> NEEDS_ATTENTION: Partial state or reconciliation failed
    RUNNING --> UNKNOWN: Outcome cannot be observed
    UNKNOWN --> VERIFYING: Reconciliation resumes
    UNKNOWN --> NEEDS_ATTENTION: Cannot resolve safely
    RUNNING --> FAILED: Terminal error
    ACCEPTED --> CANCELLED: Safe cancellation
    QUEUED --> CANCELLED: Cancel before execution
    RETRY_WAIT --> EXPIRED: Deadline passed
~~~

State names are illustrative. Every transition needs:
- Valid source state and target state.
- Acting user/system.
- Event ID and workflow ID.
- Timestamp and version.
- Reason code.
- Evidence/source.
- Idempotency/attempt reference.
- Preconditions for retry, cancel, or terminal states.

### 3.1. Disallow Arbitrary Transitions

Examples:
- SUCCEEDED must never revert to RUNNING merely because an old event arrived late.
- CANCELLED may only be emitted once side effects have stopped or the workflow verifies no operation is running.
- FAILED may only be emitted once the outcome is determined and the retry policy is exhausted.
- UNKNOWN can transition to VERIFYING when reconciliation starts.
- NEEDS_ATTENTION requires an owner and a next action.

Use optimistic concurrency or state versions to reject stale events. An event with a sequence/version lower than the current state must never overwrite newer state.

### 3.2. Distinguishing Workflow State and Resource State

A workflow may have SUCCEEDED while the resource is later deleted or degraded. A resource may be READY in the provider while the workflow remains VERIFYING because secret binding or catalog sync has not finished. Both entities need separate status models linked via resource ID/workflow ID.

## 4. Evidence Model: Status Must Be Grounded in Proof

A useful status answers:
- Who or which system observed it?
- What was observed?
- When?
- Based on which version?
- Is the evidence still within the freshness window?
- Do any other sources conflict?
- When did the last successful reconciliation occur?

An evidence record can include:
- subject/resource/workflow ID.
- observed state and normalized reason.
- source/provider.
- `observedAt` and `ingestedAt`.
- source revision/ETag/version.
- verification method.
- freshness TTL.
- correlation/operation ID.
- evidence quality: verified, inferred, stale, missing.
- owner and runbook reference.

### 4.1. Timestamps Need Clear Semantics

Distinguish:
- **event time:** when the event occurred at the source.
- **observed time:** when the controller read the state.
- **ingest time:** when the system received the event.
- **last successful sync:** last completed synchronization.
- **last attempted sync:** latest attempt, which may have failed.

Never show "Updated just now" merely because the UI just read a cache. Show when the source itself was observed, not only when the API returned a response.

### 4.2. Evidence Sources and Precedence

An example precedence:
1. Authoritative provider API/transaction result.
2. Provider operation status with ID and terminal evidence.
3. Runtime health/smoke test verifying usability.
4. Reconciled catalog projection.
5. Event/queue state.
6. Cache or dashboard snapshot.

Actual precedence depends on data type. The catalog is authoritative for owner metadata; the cloud provider is authoritative for resource existence; application smoke tests provide evidence of usability. No single source answers every question.

### 4.3. Do Not Turn Inference into Fact

If a worker disappears from a queue, that does not prove the workflow failed. If a provider API times out, that does not prove the resource was not created. If a pod does not appear in the catalog, that does not prove the deployment is not running. Record what was actually observed and mark the outcome UNKNOWN until reconciled.

## 5. Freshness Budgets and Stale Statuses

Each data type has a different tolerance for staleness. Search suggestions can lag by minutes; authorization or credential revocation may require far faster propagation.

| Data type | Illustrative freshness requirement | When threshold exceeded |
|---|---|---|
| Service owner/catalog metadata | 1–5 minutes | AGING/STALE; restrict destructive changes |
| Workflow progress | 15–60 seconds | Status may be stale; retain last known state |
| Provider resource state | Per provider polling contract | UNKNOWN if unverified |
| Deployment rollout state | Per controller sync interval | STALE/UNKNOWN |
| Policy/authorization bundle | Per security revocation contract | Fail-safe per action |
| Secret/certificate validity | Based on expiry/rotation budget | Alert before expiration |
| Cost analytics | Hours or per batch | Display last refresh |
| Observability dashboards | Per ingest/query SLO | STALE or PARTIAL |

These are example thresholds, not defaults. Freshness budgets must reflect the impact of acting on old data.

### 5.1. Displaying Data Age

Instead of just showing a green dot, write:
- "Verified from cloud provider at 10:42 UTC."
- "Catalog out of sync; last successful sync at 10:39 UTC."
- "Current state unverified; last observed 8 minutes ago."
- "Dashboard showing data as of 10:40 UTC."

Do not use the word "current" when evidence has exceeded its freshness budget.

### 5.2. Stale Does Not Mean Unavailable

If the catalog API is down yet a 2-minute-old snapshot remains within budget, offer READ_ONLY with freshness FRESH. If a snapshot is 2 hours old while owner metadata requires rapid updates, capability must report DEGRADED/STALE. The UI must display both availability and freshness.

## 6. Handling Unknown Outcomes After Timeouts

This case demands the strictest semantics.

Suppose the IDP sends a POST to create a database:
1. Provider receives the request.
2. Provider creates the database.
3. The response drops on the network.
4. The IDP times out and does not know whether the operation finished.

If the IDP returns FAILED and allows retrying with a new key, it can create a second database. If it returns SUCCEEDED, it may lie because creation is unconfirmed. The proper initial state is UNKNOWN or VERIFYING.

### 6.1. Reconciliation Procedure

1. Keep the same logical request ID and idempotency key.
2. Look up the provider operation ID if received.
3. Search for the resource using deterministic tags/names/correlation metadata.
4. Verify tenant, owner, region, and desired configuration.
5. If the resource exists and postconditions are met, update the workflow.
6. If the provider confirms no operation/resource exists, retry within budget.
7. If evidence conflicts or is insufficient, transition to NEEDS_ATTENTION.
8. Only show SUCCEEDED once the final outcome is verified.

### 6.2. Retry and Resubmit Are Different Actions

- **Retry same operation:** continue the same logical request with the same idempotency key.
- **Reconcile:** check whether the side effect already occurred.
- **Resubmit new request:** create a new logical operation, potentially creating a new resource.
- **Cancel:** request stopping the operation, with no guarantee side effects halted immediately.

The UI must use precise wording. A "Retry" button must never silently create a new request while the backend has not resolved the previous one.

### 6.3. Example Status Response for Unknown Outcomes

~~~json
{
  "operationId": "op-2042",
  "state": "UNKNOWN",
  "outcome": "UNVERIFIED",
  "reason": "PROVIDER_RESPONSE_TIMEOUT",
  "message": "Unable to verify whether the database has been created.",
  "lastObservedAt": "2026-12-01T10:42:00Z",
  "freshness": "STALE",
  "nextAction": {
    "type": "RECONCILE",
    "label": "Reconciling with provider",
    "userCanResubmit": false
  },
  "retry": {
    "allowed": false,
    "reason": "PREVENT_DUPLICATE_RESOURCE"
  }
}
~~~

This response is illustrative. APIs must protect operation/resource references and never leak account IDs, secrets, or raw provider payloads.

## 7. Designing an Honest Status API

Status APIs should return both state and evidence metadata—not just a bare READY string.

~~~json
{
  "resourceId": "db-billing-staging",
  "operation": {
    "id": "op-2042",
    "state": "SUCCEEDED",
    "completedAt": "2026-12-01T10:39:00Z"
  },
  "observedResource": {
    "state": "READY",
    "source": "cloud-provider",
    "observedAt": "2026-12-01T10:42:00Z",
    "revision": "provider-rev-81"
  },
  "integrations": {
    "catalog": {
      "state": "PENDING",
      "lastSuccessfulSyncAt": "2026-12-01T10:39:00Z"
    },
    "secretBinding": {
      "state": "READY",
      "verifiedAt": "2026-12-01T10:41:30Z"
    }
  },
  "capability": {
    "state": "DEGRADED",
    "usable": false,
    "reason": "CATALOG_RECONCILIATION_PENDING"
  },
  "freshness": "FRESH",
  "lastEvaluatedAt": "2026-12-01T10:42:05Z"
}
~~~

In this example, a READY provider resource does not mean the journey is ready. Catalog sync is PENDING, so the capability is not yet usable per contract.

### 7.1. Status API HTTP Status vs. Resource Status

Keep two things separate:
- HTTP status indicates whether the request to read the status API succeeded.
- Payload state indicates the state of the resource/workflow.

If the status API succeeds and returns a payload state of UNKNOWN, HTTP 200 can be appropriate because the query succeeded and UNKNOWN is meaningful data. If the status service itself is unavailable and cannot build a trustworthy response, return an appropriate transport/5xx error. Never return HTTP 200 with a fake READY payload just to avoid frontend errors.

### 7.2. Recommended API Fields

- `resourceId`/`operationId`.
- `operationState`.
- `observedState`.
- `capabilityAvailability`.
- `freshness`.
- `observedAt`/`lastSuccessfulSyncAt`.
- `reasonCode` and safe message.
- `source`/`version`.
- `nextAction`.
- `retryAllowed`/`retryAfter`.
- `owner`/`runbook` reference if the caller is authorized.
- correlation ID.

Use enums and versioned schemas; never force clients to parse free-form message text.

## 8. UI Status Patterns: Saying Clearly What Is Happening

Good status messages have three parts:
1. **Current state:** waiting, degraded, or unverified.
2. **Impact:** what the user can or cannot do right now.
3. **Next step:** what the system is doing and whether the user needs to act.

| Situation | Appropriate message | Avoid |
|---|---|---|
| Request accepted, not started yet | "Accepted; waiting for worker processing." | "Creating successfully" |
| Provider timeout, unclear outcome | "Unable to verify whether resource was created; reconciling." | "Creation failed, try again" |
| Resource Ready, catalog pending | "Provider created resource; catalog not synced yet, so service is not ready." | "Service Ready" |
| Dashboard query stale | "Displaying data as of 10:40 UTC." | "Live status" |
| Provider create operation unavailable | "Resource creation temporarily disrupted; catalog features remain available." | "IDP is broken" |
| Single region degraded | "Provisioning in region A is restricted; region B remains operational." | "Cloud provider unavailable" |
| Evaluator lacks data | "Insufficient data to determine status." | "Healthy" |
| Partial workflow | "Repository created; database requires further action." | Generic "Failed" |

### 8.1. State Concrete Impact

"Degraded" alone is insufficient. State:
- Which functions are impacted?
- Which functions still work?
- Which data is stale?
- Is the current request still progressing?
- Should the developer wait, retry, or contact an owner?

### 8.2. Avoid Blaming Language

Messages should describe system state and next steps without blaming developers or providers lacking evidence. For example, "Unable to verify permissions with identity service" is clearer than "You do not have permission" when the true cause is unknown.

## 9. Status Aggregation: Do Not Average Colors

A service may span multiple capabilities:
- Catalog metadata: AVAILABLE.
- Repository: READY.
- Database: READY at provider.
- Secret binding: READY.
- Catalog reconciliation: PENDING.
- Deployment: NOT_STARTED.

You cannot average these and conclude the service is READY. Define required dependencies per outcome.

### 9.1. Capability-Specific Aggregation

Examples:
- "Repository created" requires Git provider evidence and repo identity.
- "Database provisioned" requires provider resource state.
- "Service usable" requires resource, network, credentials, catalog mapping, and smoke tests.
- "Production ready" may additionally require policies, deployments, SLOs/dashboards, and owner/on-call.

Every aggregate status needs explicit rules and versioning.

### 9.2. Critical vs. Optional Dependencies

If the recommendation service fails, service creation can still be usable. If policy validation or secret binding fails, the service may not be ready. Do not let optional dependencies fail an entire journey; conversely, do not skip critical dependencies to report success.

### 9.3. Status Hierarchy

An aggregate example:
- READY: all required postconditions verified.
- DEGRADED: core functions usable, yet certain capabilities are limited.
- BLOCKED: requires a precondition or action before proceeding.
- UNKNOWN: insufficient evidence to conclude.
- UNAVAILABLE: capability cannot be used.
- FAILED: verified terminal operation failure.

Freshness remains a separate dimension. An aggregate READY that is stale must be presented as last-known READY, current state UNKNOWN/STALE.

## 10. Read-Only Mode and Cached Snapshots

When the service catalog API is temporarily unavailable, the IDP can serve read-only snapshots if:
- The snapshot has source/version/timestamp.
- Freshness is within the allowed budget.
- Read permissions are verified without loosening tenant scope.
- Editing owners, lifecycles, policies, or resource bindings against stale data is blocked.
- The UI explicitly marks snapshot mode.
- When the backend recovers, state reconciles and updates.

### 10.1. Do Not Use Snapshots as Authority for Sensitive Actions

A snapshot helps find a service or read a runbook, yet should never serve as authority to:
- Grant new permissions.
- Delete resources.
- Transfer ownership.
- Approve production changes.
- Revoke/rotate credentials.
- Certify policy compliance.

These actions require authoritative sources of truth and proper authorization paths.

### 10.2. Cache Freshness States

- FRESH: within TTL.
- AGING: nearing TTL expiry.
- STALE: past TTL.
- EXPIRED: no longer permitted for that purpose.
- UNKNOWN: timestamp/source cannot be determined.

Never extend TTLs automatically just because the backend is unavailable. Separate grace policies may exist, yet require explicit owners, action scopes, and audits.

## 11. Statuses for Degraded Integrations and Provider Outages

Each dependency should expose status by operation, region, and capability. For example, a cloud provider:
- Read resource: AVAILABLE.
- Create database: DEGRADED.
- Delete database: AVAILABLE.
- Rotate key: UNKNOWN.
- Region A: UNAVAILABLE.
- Region B: AVAILABLE.

### 11.1. Dependency Health Is Not Automatically Journey Health

A provider status page may report healthy while one tenant hits quota throttling. The provider API may be reachable while database creation fails. Conversely, the provider health endpoint may fail while running resources stay unaffected.

Combine multiple signals:
- Provider health feeds.
- Synthetic operation probes.
- Real request outcomes.
- Queue age and completion.
- Resource reconciliation.
- User-facing journey SLIs.

### 11.2. Degraded Capability Matrix

The portal should show developers:
- Can repositories be created?
- Can databases be provisioned?
- Can existing workloads be deployed?
- Can catalogs/dashboards be read?
- Can rollbacks execute?
- Will pending requests continue automatically?

A capability matrix helps users find working paths instead of halting all work.

## 12. Retries, Cancellations, and Next Actions Must Be Safe

Action buttons are part of the reliability contract. Even an accurate message paired with a dangerous retry button can trigger an outage.

### 12.1. Retry Decisions

| State | Is retry safe? | UI action |
|---|---|---|
| QUEUED | Usually unnecessary | Monitor status |
| RUNNING | Do not create a new request | Continue monitoring |
| RETRY_WAIT | System retries automatically | Show next attempt time |
| UNKNOWN | Not until reconciled | Reconcile first |
| Terminal FAILED, no side effect | Potentially yes | Retry same/new operation per contract |
| NEEDS_ATTENTION | Not automatically | Route to owner for handling |
| SUCCEEDED | No | Block duplicate submissions |
| Verified CANCELLED | Can create new request if needed | State clearly this is a new operation |

### 12.2. Cancel Does Not Mean Side Effects Stopped

If a provider operation was already dispatched, cancelling may only stop subsequent steps. APIs should distinguish:
- CANCEL_REQUESTED.
- CANCELLING.
- CANCELLED_VERIFIED.
- CANNOT_CANCEL.
- UNKNOWN_OUTCOME.

Never display "Cancelled" when only the cancel request was received.

### 12.3. Retry-After and Safe-to-Retry

APIs can return:
- `retryAllowed`.
- `retryAfter`.
- `safeToRetrySameOperation`.
- idempotency key reference.
- `reasonCode`.

Never return raw idempotency keys or secrets if risky; use references/tokens appropriate for your security model.

## 13. Partial Success and NEEDS_ATTENTION

Multi-step workflows often produce partial side effects. A generic FAILED label fails to tell developers what already succeeded.

Example service creation:
- Catalog record: CREATED.
- Git repository: CREATED.
- CI pipeline: CONFIGURED.
- Database: UNKNOWN.
- Secret binding: NOT_STARTED.
- Initial deployment: BLOCKED.

Overall state can be NEEDS_ATTENTION/DEGRADED. Show each step, evidence, owner, and next action.

### 13.1. Partial Success Contract

Each step should carry:
- State.
- Started/completed timestamps.
- Attempt count.
- Output reference.
- Retryability.
- Compensation action.
- Owner.
- Dependency.
- Reason code.

### 13.2. Compensation and Cleanup

Do not automatically delete succeeded steps merely because a later step failed. Know whether the resource is already in use, holds data, who owns it, and whether compensation is safe. Some workflows should retain partial state so developers can resume; others require full rollback per contract.

### 13.3. Displaying Composite Status

A status panel might display:
- "Service not ready yet."
- "Repository created."
- "Database unverified."
- "Secret binding pending."
- "System reconciling with cloud provider."
- "Do not submit a new creation request during reconciliation."

This is far more useful than a single red "Failed" badge.

## 14. Status Propagation and Event Ordering

Many components emit status events:
- Provider adapters.
- Workflow orchestrators.
- Workers.
- Catalog controllers.
- Deployment controllers.
- Observability onboarding.
- Portal status projections.

Events can arrive duplicated, delayed, or out of order.

### 14.1. Event Envelope

~~~json
{
  "eventId": "evt-9002",
  "subjectId": "op-2042",
  "subjectType": "provisioning-operation",
  "state": "VERIFYING",
  "stateVersion": 8,
  "reasonCode": "PROVIDER_OPERATION_COMPLETED",
  "source": "cloud-adapter",
  "eventTime": "2026-12-01T10:42:00Z",
  "observedAt": "2026-12-01T10:42:02Z",
  "correlationId": "journey-2042"
}
~~~

### 14.2. Versioning and Dedup

- Unique event IDs for deduplication.
- Monotonically increasing state version per subject.
- Old events never overwrite newer versions.
- Terminal states enforce transition rules.
- Event sources carry identities and trust boundaries.
- Out-of-order events are retained as evidence without overwriting newer current state.
- Projections can be rebuilt from events/sources of truth.

### 14.3. Status Projection Failures

If the event stream works while the projection worker fails, the UI status turns stale. Monitor projection lag and last successful apply. Never assume publishing a message means the UI updated.

## 15. API Semantics When the Status Service Is Unavailable

The status service itself may become unreachable. UIs must distinguish:
- No status record exists.
- Status record exists yet evidence is stale.
- Status query timed out.
- Authorization denied.
- Projection service unavailable.
- Resource does not exist.

### 15.1. HTTP Status and Payloads

| Situation | Suggested HTTP/API behavior | Payload/UI |
|---|---|---|
| Query succeeded, operation running | 200 | RUNNING + `observedAt` |
| Query succeeded, outcome unverified | 200 | UNKNOWN + reason |
| Query succeeded, stale snapshot | 200 | Last-known state + STALE |
| Request accepted to run async | 202 | `operationId` + ACCEPTED |
| Resource does not exist | 404 | NOT_FOUND within scope |
| Caller unauthorized | 403 | Access denied without leaking resource existence |
| Status service cannot serve | 503/5xx | Status unavailable; never guess |
| Rate limited | 429 | Retry guidance per contract |

Never use HTTP 200 to mask status service errors. Conversely, never return HTTP 500 just because a resource is FAILED; the status read request itself succeeded.

### 15.2. No Data Is Different from Zero

If no events or metrics exist:
- Perhaps no workload was expected.
- Perhaps the producer stopped emitting.
- Perhaps the pipeline dropped data.
- Perhaps the query/evaluator failed.

Never turn absence into healthy. APIs should return explicit states such as NOT_EXPECTED, NO_DATA, UNKNOWN, or UNAVAILABLE per semantics.

## 16. Accessibility and Status Comprehensibility

Status must never rely on color alone. Users may use screen readers, low-contrast themes, or have color vision deficiencies.

Practices:
- Use clear text labels such as "Processing", "Unverified", and "Stale data".
- Pair icons with text rather than relying on color alone.
- Keep messages concise and include the next action.
- Update live status without stealing keyboard focus.
- Use `aria-live`/status announcements sparingly for meaningful state changes.
- Avoid re-announcing on every poll when state has not changed.
- Display timestamps with explicit timezones.
- Never auto-dismiss critical alerts/status messages before users can read them.
- Provide permission-scoped links to details/runbooks.

### 16.1. Polling and Progress

- Use polling intervals with backoff when the backend is degraded.
- Use server-sent events/websockets where appropriate while maintaining reconnect semantics.
- Display last updated time and connection status.
- Avoid flickering back and forth between UNKNOWN and READY due to delayed events.
- Retain last-known state with a stale marker on disconnect.
- Apply newer versions cleanly once received.

## 17. Status Aggregation for Service Readiness

A service combines multiple capabilities. Define readiness by profile and workload type.

| Profile | Example required checks | Optional checks |
|---|---|---|
| HTTP API | Catalog owner, repository, CI, deployment, health probe | Recommendations, cost reports |
| Async worker | Queue identity, consumer deployment, terminal job metrics | Custom UI dashboard |
| Batch job | Schedule, credentials, output location, freshness checks | Live request endpoint |
| Preview environment | Namespace, deployment, smoke test, TTL | Production SLOs |
| Production database | Resource Ready, network, secret, backup policy, owner | Search suggestions |

A service status might summarize:
- Provisioned.
- Configured.
- Deployable.
- Serving.
- Observable.
- Operationally ready.

Do not collapse these stages into a single "Ready" word when developers need to see which condition is still missing.

### 17.1. Versioned Required Checks

If profiles evolve, readiness rules must be versioned. Existing services should not flip from READY to NOT_READY overnight solely because a new policy was added without a migration plan. States can include:
- READY under profile v2.
- NEEDS_UPGRADE_TO_PROFILE_V3.
- DEGRADED due to deprecated dependency.

## 18. Observability for Status Correctness

Measure not only API availability, but also status accuracy and freshness.

Metrics can include:
- status projection lag.
- age of last successful provider observation.
- count of UNKNOWN outcomes.
- duration spent in each state.
- transitions rejected due to stale versions.
- duplicate/out-of-order events.
- count of NEEDS_ATTENTION.
- reconciliation successes/failures.
- stale statuses displayed to users.
- false-success/false-failure findings from incident reviews.
- status API availability and latency.

### 18.1. SLIs for Status Services

Examples:
- Ratio of status queries returning valid schemas and scopes.
- Ratio of status records within freshness budgets.
- p95 time from source event to UI projection.
- Ratio of terminal workflow outcomes backed by complete evidence.
- Ratio of unknown outcomes reconciled within deadline.
- Ratio of retry actions verified safe before UI enablement.

A status API with 99.99% uptime yet hours-old stale data fails its user experience goal.

### 18.2. Measuring False Certainty

After incidents, examine:
- Did any status report success before postconditions held?
- Did any status report failed when side effects actually occurred?
- Was any stale state shown without a marker?
- Did any user retry cause a duplicate?
- Was any action enabled from a stale snapshot?
- Did any alert report healthy while the evaluator dropped data?

Use these findings to tighten contracts and tests, not merely to tweak dashboard colors.

## 19. Alerting and Escalation for UNKNOWN/DEGRADED

Not every UNKNOWN requires paging. Triage by criticality, duration, and impact.

| Condition | Suggested action |
|---|---|
| Brief UNKNOWN after provider timeout | Auto-reconcile, show notice, keep retry disabled |
| UNKNOWN exceeding deadline | Alert workflow owner, move to NEEDS_ATTENTION if appropriate |
| Stale catalog projection | Alert catalog owner if past freshness budget |
| Status evaluator unavailable | Alert observability/status platform owner |
| DEGRADED provider operation affecting many tenants | Open incident scoped to provider failure domain |
| Runtime health UNKNOWN in production | Use independent probes and route to service on-call |
| Certificate/credential state UNKNOWN near expiry | Escalate to identity/security owner |
| Partial resource state un-cleanable | Ticket/incident sized to cost/security impact |

### 19.1. Alerts Must State the Evidence Gap

A good alert states:
- Subject/workflow/service ID.
- Last verified state and timestamp.
- Which source stopped responding.
- How long the freshness budget has been exceeded.
- Which side effects may have occurred.
- Whether retry/cancel is safe.
- Owner and runbook.

## 20. Runbook: Handling UNKNOWN Status After Provider Timeout

1. Preserve the operation ID and idempotency key.
2. Block the UI/API from creating a new request for the same logical operation.
3. Identify provider, region, account, and operation ID.
4. Query provider operation status over a safe read path.
5. Search for resources by correlation tags/deterministic identifiers.
6. Verify tenant, owner, and desired configuration.
7. Compare provider state against workflow/catalog state.
8. If the resource exists and postconditions pass, reconcile to SUCCEEDED.
9. If the provider confirms no side effects exist, retry within budget.
10. If evidence conflicts, move to NEEDS_ATTENTION and assign an owner.
11. Update status projection with a new version.
12. Verify the UI no longer allows unsafe resubmissions.
13. Record audit trail/evidence and timeout root cause.

Never clear UNKNOWN just to close a ticket. Preserve history and evidence so anyone can explain how the final conclusion was reached.

## 21. Runbook for Stale Status and Degraded Mode

1. Identify status source and last successful observation.
2. Check event/queue lag and projection workers.
3. Check provider API/query paths.
4. Determine freshness budget and affected capabilities.
5. Transition status to AGING/STALE/UNKNOWN appropriately.
6. Disable actions relying on stale data if unsafe.
7. Keep read-only snapshots up if permissions and TTLs allow.
8. Communicate which capabilities remain usable.
9. Restore source/projection and reconcile.
10. Update status with a new version and `observedAt`.
11. Verify user-facing messages and action buttons.
12. Exit degraded mode after a verification window.

## 22. Testing Status Semantics and User Actions

| Test | Scenario | Expected outcome |
|---|---|---|
| Accepted vs. completed | API returns 202, worker not started | ACCEPTED/QUEUED, never Success |
| Provider timeout after create | Side effect may have occurred | UNKNOWN, retry disabled, reconcile |
| Provider confirmed absent | No resource/operation found | Retry same operation per contract |
| Provider resource ready | Provider confirms Ready | Journey not yet usable if bindings missing |
| Catalog lag | Resource Ready, projection pending | DEGRADED/partial, clear timestamps |
| Secret binding pending | Provider Ready, secret unbound | Service not yet usable |
| Stale snapshot | Cache past TTL | STALE, read-only per policy |
| Status API outage | Cannot read state | Status unavailable, never green |
| No events | Evaluator lacks data | UNKNOWN/NO DATA, never 100% |
| Out-of-order event | Version 7 arrives after version 8 | Does not overwrite newer state |
| Duplicate event | Same event ID sent twice | Deduplicated |
| Cancel while provider running | Cancel arrives mid-operation | CANCELLING/UNKNOWN until verified |
| Cancel confirmed | Provider confirms stopped | CANCELLED_VERIFIED |
| Partial workflow | Repo created, DB failed | NEEDS_ATTENTION with step states |
| Optional dependency outage | Recommendations fail | Core journey remains AVAILABLE |
| Critical dependency outage | Policy/secret binding fails | Capability DEGRADED/BLOCKED |
| Region-specific outage | One region fails | Only that region/cohort degraded |
| Freshness boundary | Data just crosses TTL | AGING/STALE per rules |
| Recovery after outage | Provider recovers | Reconcile before updating version |
| Retry button | Outcome UNKNOWN | Disallows new resubmission |
| Safe retry | FAILED prior to side effects | Retry button has clear semantics |
| Screen reader status | RUNNING transitions to UNKNOWN | Concise announcement, no spam |
| Polling disconnect | Portal loses connection | Last-known state + stale marker |
| Aggregate readiness | One required check unfinished | Never shows READY |
| Status history | Multiple state transitions | Timeline retains actor, reason, timestamp |

### 22.1. Contract Tests

- Test all valid/invalid state transitions.
- Test schema versions and enum compatibility.
- Test reason code mappings.
- Test freshness/TTL boundaries.
- Test status API HTTP behavior vs. payload state.
- Test safe retry/cancel rules.
- Test projection lag and event ordering.
- Test authorization scoping on stale snapshots.
- Test aggregation by workload profile.
- Test status messages for timestamps, impact, and next actions.

### 22.2. End-to-End Fault Injection

In staging:
- Drop provider responses after the provider creates a resource.
- Delay catalog events.
- Stop status projection consumers.
- Make the status API unavailable.
- Send duplicate/out-of-order events.
- Push caches past TTL.
- Disconnect the identity provider while tokens remain valid.
- Force partial secret binding failures.
- Stop workers between two side effects.
- Recover dependencies and verify reconciliation.

Do not inject faults into production without scope, approvals, abort conditions, and blast-radius controls.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| One enum for operation, availability, and freshness | Ambiguous semantics | Separate status dimensions |
| Showing timeouts as Failed | Retries can create duplicates | UNKNOWN + reconciliation |
| Treating HTTP 202 as Success | Developers use unready resources | ACCEPTED vs. terminal outcomes |
| Treating Provider Ready as service Ready | Secrets/catalog/networking may be incomplete | Required postconditions |
| Showing stale caches as green | False confidence | Timestamps, TTLs, and stale markers |
| Treating UNKNOWN as terminal failure | Wrongful deletes/resubmits | Reconcile before acting |
| Infinite Pending | Users have no next step | Deadlines, escalation, terminal states |
| Treating cancel request as completed cancel | Side effects continue running | CANCELLING/CANCELLED_VERIFIED |
| Returning HTTP 200 to hide status service outage | Clients trust payload | Separate transport vs. resource state |
| Unversioned events/state | Stale events overwrite new state | Monotonic versions and dedup |
| Averaging status colors | Reports green while required dependency broken | Capability-specific readiness |
| Using fallback snapshots for authorization | Stale permissions/expanded tenant scope | Read-only scope and fail-safe |
| Missing next actions | Developers retry manually | Safe action contracts |
| Color-only statuses | Poor accessibility | Text labels and timestamps |
| Polling spam | Overloads UI and backends | Backoff, event updates, no-change suppression |
| Treating no data as zero errors | Fake green SLOs | UNKNOWN/no-data semantics |
| Relying solely on provider status pages | Misses tenant/region failures | Synthetics and real outcome evidence |
| Not preserving history | Cannot explain past decisions | Audit timelines and evidence |

## 24. Honest Status Design Checklist

Before shipping a status API or UI for a capability, confirm:

1. **Subject:** Does status describe an operation, resource, service, or capability?
2. **State dimensions:** Are operation, availability, freshness, and verification separated?
3. **Evidence:** Are source, `observedAt`, version, reason, and correlation complete?
4. **Authority:** Which source governs resource state, journey outcomes, and owner metadata?
5. **Freshness:** TTLs/budgets per data class and action?
6. **Unknown:** How are timeouts/partitions/missing events represented?
7. **Partial:** Does every workflow step expose state, owner, and next action?
8. **Transitions:** Versioning, dedup, ordering, and terminal rules?
9. **API:** Is HTTP transport status separated from payload resource state?
10. **Retry:** Safe-to-retry, same idempotency key, and retry-after?
11. **Cancel:** Is cancel requested distinguished from confirmed cancellation?
12. **Aggregation:** Required vs. optional dependencies and readiness profiles?
13. **Degraded mode:** Do read-only snapshots carry scopes, TTLs, and stale markers?
14. **Security:** Does stale data never grant permissions or bypass policies?
15. **UX:** Do messages state state, impact, timestamp, and next action?
16. **Accessibility:** Text labels, screen readers, and update behavior?
17. **Observability:** Projection lag, UNKNOWN duration, false certainty, and freshness?
18. **Alerting:** Duration/impact thresholds, owners, and runbooks?
19. **Testing:** Timeout-after-side-effect, stale caches, duplicates/out-of-order, and recovery?
20. **Governance:** Does the state contract have an owner, version, and migration policy?

### Hands-On Exercise: Designing a Status Model for a Provisioning Workflow

An IDP offers a service creation workflow consisting of:
- Creating a service catalog record.
- Creating a Git repository.
- Provisioning PostgreSQL.
- Binding secrets.
- Deploying the initial workload.
- Running smoke tests and enabling dashboards.

During an incident, the Git repository was created, the cloud provider may have created the database before the response timed out, secret binding has not run, and the status projection is lagging by 3 minutes. The portal still displays "Creating..." and the "Create another" button remains active. Developers need to know whether to resubmit their request.

Design:

**A — State model:** Separate operation state, resource state, capability availability, freshness, and verification; define ACCEPTED, QUEUED, RUNNING, VERIFYING, UNKNOWN, NEEDS_ATTENTION, SUCCEEDED, and FAILED.

**B — Evidence contract:** Define authoritative sources, event/observed/ingest timestamps, provider operation IDs, state versions, correlation IDs, and freshness budgets.

**C — API contract:** Design responses for provider timeout-after-create, catalog lag, status API outages, and partial success; separate HTTP transport status from payload state.

**D — UX copy:** Write messages for every state specifying impact, next actions, and whether retry/resubmit is safe.

**E — Action semantics:** Specify retry same operation, reconcile, resubmit new request, cancel request, and confirmed cancellation.

**F — Aggregation:** Define when repository-created, database-provisioned, service-usable, and production-ready hold; separate required/optional checks.

**G — Degraded mode:** Design read-only snapshots, stale markers, tenant scoping, and behavior when identity/policy/catalog are unavailable.

**H — Observability:** Select metrics for unknown duration, projection lag, freshness, duplicate/out-of-order events, false successes, and reconciliation.

**I — Validation:** Write at least fifteen tests covering timeout-after-side-effect, stale caches, 202s, duplicates, out-of-order events, cancellations, partial workflows, no-data, provider outages, status API outages, safe retries, accessibility, and recovery.

Deliverables should include a state machine, status schema, API examples, UI message matrix, evidence/freshness policy, action rules, alerts/runbooks, and a test matrix. Success is achieved when developers always know **what has been verified, what remains unknown, which capabilities are degraded, and whether the next action is safe**.

**Honest status is part of the reliability contract.** When an IDP separates operation state from availability and freshness, grounds every conclusion in evidence, explicitly surfaces UNKNOWN and DEGRADED states, reconciles before retrying, and reports READY only once postconditions are verified, developers can make safe decisions even while parts of the platform or providers are failing.
