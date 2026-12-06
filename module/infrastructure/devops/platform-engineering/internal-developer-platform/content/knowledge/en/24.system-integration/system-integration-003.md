# Choosing API Calls, Webhooks, Events, or Periodic Reconciliation by Problem

A good **Internal Developer Platform (IDP)** enables developers to create services, provision resources, and deploy via standard golden paths without having to understand Git provider, CI, Kubernetes, or cloud internals. Behind a **Create service** or **Deploy** button, the platform must request external systems to perform changes, receive status signals, notify multiple components, and verify whether real resources have reached the desired conditions.

Four common mechanisms are **API calls (request/response)**, **webhooks**, **events via a broker or stream (event-driven messaging)**, and **periodic reconciliation**. They differ in who initiates communication, delivery guarantees, latency, coupling, and how results are verified. Picking the wrong mechanism can leave jobs stuck when a worker restarts, lose signals when webhooks never arrive, create duplicate databases on retry, or report Deploy succeeded while the application is not yet running the target version.

This lesson belongs to the **System Integration** chapter of the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module. In the context of designing an IDP **as an internal product**, the goal is to use the service catalog, templates, self-service API, policy guardrails, and operational processes to integrate underlying systems in a **predictable, secure, observable, and recoverable** way. This lesson explains how to pick each mechanism based on business requirements, and how to combine them when a single mechanism does not provide sufficient guarantees.

## 1. Choose by Job Semantics, Not by Familiar Technology

The same entity `orders-api` can give rise to different integration needs:

| Need | Nature | Mechanism to Consider |
| --- | --- | --- |
| Developer requests creating a repository | **Command:** authorized change request | API call via Git adapter |
| Portal needs to see if a database exists yet | **Query:** read authoritative state | Direct read API or projection with freshness |
| CI reports build run finished | **Notification:** external system notifies | Authenticated webhook |
| Service registered and multiple consumers need to know | **Domain event:** committed business fact | Transactional outbox and broker |
| Worker times out after calling CreateDatabase | **Unknown outcome:** side effect may have occurred | Observe API + reconciliation |
| Controller needs to keep Deployment at desired revision | **Desired/observed convergence** | Watch/event to wake and reconcile |
| Catalog projection missed an owner-change event | **Repair:** recover from primary source | Periodic reconciliation |

**Key point:** APIs, webhooks, events, and reconciliation **are not four mutually exclusive choices**. A workflow can call an API to submit, receive a webhook to learn early, use events for internal fan-out, and periodically reconcile to verify actual state when notifications are lost.

### Commands, Events, and Observations Differ

- **Command** requests an action such as `ProvisionDatabase`, with target, requester, permissions, deadline, and acceptance status.
- **Event** expresses a fact that already happened at an authoritative source, such as `ServiceRegistered` after the catalog commits successfully.
- **Observation** is evidence of a resource state being read, such as a database `CREATING` or a Deployment with `observedGeneration=12`.

Do not emit `DatabaseReady` when the provider has only returned `202 Accepted` and is still creating the resource. Event names and workflow states must reflect conditions genuinely achieved.

## 2. Comparing the Four Mechanisms Against Shared Criteria

| Criterion | API Call | Webhook | Broker / Event Stream | Periodic Reconciliation |
| --- | --- | --- | --- | --- |
| Who initiates? | Caller | External system pushes | Producer publishes after change | Scheduler/controller re-reads |
| Communication style | Request → response | HTTP callback to ingress | Publish → broker → consumer | Read/compare, optionally repair |
| Best suited for | Commands, queries, checks | Provider notifications | Decoupling, fan-out | Convergence, drift, recovering lost signals |
| Latency | Per request | Per provider delivery | Per producer/broker/consumer lag | Per scan interval |
| Runtime coupling | Caller depends on target source | Receiving endpoint depends on sender | Decouples producer from consumers | Depends on authoritative read API |
| Duplicates/retries | Caller can resend | Provider can resend | Brokers usually redeliver | Every scan sees the same state again |
| Ordering | Single independent request | Not guaranteed by default | Possible per key/partition | Based on state at observation time |
| Current data | Yes if API reads authoritatively | Notification only | Event history needs projection | Great if observe API is trustworthy |
| Main risk | Ambiguous timeouts, coupling | Replay/spoofing/lost webhooks | Schemas/backlogs/ordering | Poll storms, eventual consistency |

This table describes typical behavior. **Never assume** every provider has reliable webhooks, every broker guarantees global ordering, or every read API has strong consistency. Inspect the real contract of the underlying system and publish adapter limitations.

## 3. Decision Questions Before Integrating

For each integration point with Git, CI, cloud, or Kubernetes, answer:

1. **Do we need to command or merely know?** Command, query, notification, event, or desired-state convergence?
2. **Who holds authority?** Catalog for service owner, Git/CRD for desired revision, Kubernetes/cloud for observed state?
3. **Who initiates?** Does the IDP issue a command, or does the provider report a change at an unpredictable time?
4. **How fast is the result needed?** Seconds for validation or minutes for a resource to become Ready?
5. **What if a notification is lost?** Is there an API to look up current state?
6. **Is resending the command safe?** Are there idempotency tokens, stable resource keys, and owner/version preconditions?
7. **How many consumers need fan-out?** One workflow or multiple projections/compliance/analytics?
8. **What does the source support?** Webhooks, status polling, watch/change cursors, pagination, sequences, rate limits?
9. **What is the side-effect risk?** Read-only or production deploy/database delete?
10. **How does recovery work?** Durable inbox/outbox, job store, retries, deadlines, and operator actions?

~~~mermaid
flowchart TD
    A["Identify need"] --> C{"Direct command or query?"}
    C -->|Yes| API["API via adapter"]
    C -->|No| N{"Source supports push notifications?"}
    N -->|Yes| WH["Webhook ingress: verify + durable inbox"]
    N -->|No| POLL["Polling/watch per source contract"]
    API --> L{"Async write or unclear outcome?"}
    L -->|Yes| VER["Verify/reconcile observed state"]
    L -->|No| RES["Evaluate completion contract"]
    WH --> BUS["Normalize + broker if fan-out needed"]
    POLL --> VER
    BUS --> VER
    RES --> DONE["Persist outcome + audit"]
    VER --> DONE
~~~

This is an **initial selection guide**, not an absolute rule. A provider with webhooks may still need reconciliation; a quick query does not necessarily need a broker.

## 4. API Calls: Right for Commands, Queries, and Clear Preconditions

Request/response APIs are the natural choice when:
- A developer submits a self-service request.
- A workflow needs to call `EnsureRepository` or `ProvisionDatabase`.
- An adapter needs `DescribeResource` to verify owner/UID/state.
- A step needs to validate schema, capabilities, or quota.
- A write requires expected version, ETag/CAS, idempotency, and clear permissions.

Example request intake:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-api-71
Content-Type: application/json

{
  "serviceId": "billing-api",
  "template": "http-service",
  "environment": "dev"
}
~~~

The API persists the job, step state, and outbox in a transaction before returning:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-71
Content-Type: application/json

{
  "operationId": "op-71",
  "status": "ACCEPTED"
}
~~~

**`202 Accepted` does not mean the repository/database is created or the deployment is Ready.** It should only be returned once the IDP has durably accepted the intent; workers and observers handle execution and verification afterward.

### Synchronous and Asynchronous Are Two Different Contracts

| Style | Example | Appropriate Behavior |
| --- | --- | --- |
| Synchronous query | `GET /repos/{id}` | Short timeout, proper authz, clear freshness |
| Synchronous validation | Check profile/owner/policy | Clear errors, no side effects |
| Synchronous write | Update catalog with CAS | Commit before response and versioned |
| Asynchronous write | `CreateDatabase → 202 + requestId` | Store request ID, observe until completion |
| Long-running rollout | Deploy via GitOps | Write desired revision then check rollout; do not hold HTTP open |

A provider may accept a command immediately yet finish minutes later. The IDP contract should separate `submit` from `observe` instead of holding HTTP connections open until Ready.

## 5. API Timeouts: A Failed Response Does Not Prove No Side Effect Occurred

For example:

~~~text
09:00:00  IDP -> Cloud API: CreateDatabase(opKey=op71:db)
09:00:02  Cloud accepts command and begins creating database
09:00:05  Response lost due to network timeout
09:00:30  Provider completes database creation
09:01:00  Retrying with a different name could create a second database
~~~

Therefore, after a write command times out, the worker must persist `UNKNOWN_OUTCOME/VERIFYING` and query the provider using the operation key, resource ID, or request ID. Never append random suffixes upon hitting `AlreadyExists`; check the owner, account, region, and spec of the existing resource.

Timeout layers must be kept distinct: API admission, provider call, step deadline, operation deadline, resource readiness deadline, and lease/visibility timeout. An expired lease does not mean the cloud canceled DB creation.

### API Writes Need Concurrency Control

If two operations concurrently edit a catalog entity or desired deployment, use expected version/ETag/CAS or resource serialization. `409 Conflict` must not be treated as a network error to retry until it succeeds. Re-read the **current intent** and policy to prevent stale jobs from overwriting newer jobs.

## 6. Webhooks: Letting External Systems Deliver Timely Signals

Webhooks fit when underlying systems proactively notify:
- A Git provider has PR/repository updates.
- A CI service reports pipeline/build completion.
- A cloud provider sends a long-running operation callback.
- An approval/identity system reports a decision or group membership change.
- A governance SaaS sends status changes at times hard for the IDP to predict.

~~~mermaid
sequenceDiagram
    participant CI as CI provider
    participant IN as IDP webhook ingress
    participant DB as Durable inbox
    participant W as Event consumer
    participant JOB as Workflow store
    participant P as CI API

    CI->>IN: POST build completed + signature
    IN->>IN: Verify sender, signature, schema, limits
    IN->>DB: Commit event ID + correlation + safe payload
    DB-->>IN: Commit OK
    IN-->>CI: 2xx ACK
    W->>DB: Claim pending event
    W->>JOB: Match runId, operation, attempt
    W->>P: Verify current run if needed
    P-->>W: Status + artifact digest
    W->>JOB: Conditional transition + outbox
~~~

**Ingress should ACK only after durably persisting the signal**, not merely after parsing JSON in RAM. An HTTP 2xx from ingress may mean only **notification accepted**; consumers handle business processing in a subsequent phase.

## 7. Webhooks Are Untrusted Input Until Verified

A webhook can self-declare `operationId=op-71` and `status=SUCCEEDED`. If trusted blindly, the IDP could unlock an unauthorized production deploy step.

Controls:
1. Verify HMAC signatures, mTLS, or provider mechanisms.
2. Verify integration binding/tenant/account/repository/project.
3. Defend against replay using event IDs and timestamps/nonces if provided by the contract.
4. Validate schema/version, Content-Type, size limits, and event type.
5. Correlate provider request ID/run ID to stored operations; never trust self-declared job IDs.
6. Check **source authority**: a Git webhook has no authority to change the catalog owner when catalog governance is the primary source.
7. Redact tokens, passwords, and sensitive payloads in logs.
8. Separate the ingress role (receive/persist only) from the worker role (create/delete resources).
9. Enforce rate/size limits to prevent overload and anomalous ingest costs.
10. Audit events that are applied, ignored, deduplicated, or quarantined.

**Authenticity differs from authority:** a signature verifies the sender, not authority to dictate every piece of data the payload mentions. Nor should webhooks specify arbitrary URLs for workers holding cloud credentials to fetch, avoiding SSRF/confused deputy risks.

## 8. Duplicate Webhooks, Late Callbacks, and Out-of-Order Delivery

A single run can emit signals such as:

~~~text
e-12: pipeline RUNNING
e-14: pipeline SUCCEEDED
e-13: pipeline FINISHING (arrives after e-14)

Must not transition SUCCEEDED back to RUNNING just because e-13 arrived later.
~~~

Solutions:
- Inbox key `(integrationId, source, eventId)` when event IDs are reliable.
- Correlate run ID, request ID, step attempt, and desired revision.
- Never use arrival time as business ordering.
- If a reliable sequence is missing, read the API to fetch current state.
- State machines block backward terminal transitions.
- Callbacks for canceled/superseded jobs can still serve as side-effect evidence, without reviving the job.
- Schedule resyncs when callbacks are dropped or provider retry windows expire.

~~~sql
CREATE TABLE webhook_inbox (
    integration_id       TEXT NOT NULL,
    source               TEXT NOT NULL,
    event_id             TEXT NOT NULL,
    event_type           TEXT NOT NULL,
    schema_version       TEXT,
    provider_request_id  TEXT,
    received_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    event_payload        JSONB NOT NULL,
    processing_status    TEXT NOT NULL DEFAULT 'RECEIVED',
    processed_at         TIMESTAMPTZ,
    PRIMARY KEY (integration_id, source, event_id)
);
~~~

This is an **illustrative** schema; production requires tenant isolation, retention, claiming/fencing, indexes, payload limits, and data security. An inbox alone prevents duplicate delivery; it does not automatically handle stale generations or authorization.

## 9. Event Broker / Stream: Fan-Out Committed Facts

When a business change has **committed** and multiple systems need to know, an event broker fits better than service A calling B, C, and D sequentially over HTTP:

- Service registered: portal search, docs index, compliance, and analytics receive notification.
- Release approved: deployment scheduling, audit, and notifications update together.
- Resource provisioned: inventory, cost attribution, and dashboards need to know.
- Ownership transfer committed: policy projection, Git/CI permission sync, and on-call automation receive signals.

~~~mermaid
flowchart LR
    AUTH[("Authoritative IDP state")] --> OUT[("Transactional outbox")]
    OUT --> RELAY["Outbox relay"]
    RELAY --> BUS[("Event broker / stream")]
    BUS --> CAT["Catalog index"]
    BUS --> INV["Resource inventory"]
    BUS --> AUD["Audit/compliance"]
    BUS --> UI["Notification / portal"]
    BUS --> MET["Analytics"]
~~~

Brokers reduce coupling because producers do not wait on every consumer. However, they add responsibilities: schema evolution, consumer lag, retention, ordering, DLQs, ACLs, replay, and monitoring.

### Name Events After Proven Facts

Emit `ServiceRegistered` after the catalog authority commits. If only requested so far, use `ServiceRegistrationRequested` or `Accepted`. Emit `DatabaseReadyVerified` only after provider/owner/spec conditions are verified; never emit it upon receiving HTTP 202.

## 10. Event Envelopes, Scope, and Schemas

Internal event example:

~~~json
{
  "eventId": "evt-8fb",
  "eventType": "platform.service.registered",
  "eventVersion": 2,
  "producer": "idp-service-catalog",
  "tenantId": "tenant-a",
  "aggregateType": "Service",
  "aggregateId": "billing-api",
  "aggregateRevision": 17,
  "occurredAt": "2026-12-01T09:00:00Z",
  "correlationId": "corr-op-71",
  "causationId": "op-71",
  "data": {
    "serviceId": "billing-api",
    "ownerTeamId": "team-payments",
    "catalogRevision": "cat-r17"
  }
}
~~~

**Hypothetical** schema, not a universal format across brokers. Important fields:
- `eventId` for dedup; `eventType/version` as the consumer contract.
- `aggregateId/revision` to recognize per-entity ordering when authority issues revisions.
- `occurredAt` for investigation, not for ordering when clocks skew.
- `correlationId/causationId` to trace golden paths across systems.
- `tenantId` to support isolation, though source and permissions must still be verified.
- Minimal `data`; never emit tokens, secrets, passwords, or entire SDK payloads.

When evolving schemas, run compatibility tests and versioning procedures. Never silently shift the meaning of `ResourceCreated` from "provider accepted" to "application is Ready." Older consumers may misbehave even if JSON structure stays identical.

## 11. Transactional Outbox Prevents Commit-Then-Crash-Before-Publish Gaps

Anti-pattern:

~~~text
1. INSERT service into database.
2. COMMIT.
3. Publish ServiceRegistered to broker.
If the process dies between step 2 and step 3, the service exists but the event is lost.
~~~

Solution: write state and outbox in the **same transaction**:

~~~sql
BEGIN;

INSERT INTO services (tenant_id, service_id, owner_team_id, revision)
VALUES (:tenant_id, :service_id, :owner_team_id, 1);

INSERT INTO outbox_events (
    id, aggregate_type, aggregate_id, event_type, payload, created_at
)
VALUES (
    :event_id, 'Service', :service_id,
    'ServiceRegistered', :event_payload, now()
);

COMMIT;
~~~

A relay then publishes unsent outbox events. If publish succeeds yet the relay dies before marking published, the message may be emitted twice. **Outbox does not provide end-to-end exactly-once**; consumers must handle duplicates.

~~~sql
BEGIN;

INSERT INTO consumed_events (consumer_name, event_id)
VALUES (:consumer, :event_id)
ON CONFLICT DO NOTHING;

-- Process projection update only if the event was claimed first,
-- holds authority for the field, and matches the right aggregate revision.

COMMIT;
~~~

SQL illustrates the idea only; production needs row-count checks, transaction isolation, DB conflict retries, and tenant constraints.

## 12. Event Ordering Is Scoped, Never Global Across All Sources

Suppose the catalog emits:
- `OwnerChanged(service=orders-api, revision=41, owner=A)`
- `OwnerChanged(service=orders-api, revision=42, owner=B)`

If a consumer receives revision 42 and then 41, **do not revert owner back to A**. You can choose partition key `tenantId/serviceId` if the broker guarantees per-partition/message-group ordering. Still:

- Multiple producers do not necessarily publish in exact commit order.
- Redelivery/replay can deliver older events later.
- Concurrent consumers can apply data out of order without guards.
- Callbacks across cloud/Git/K8s have no shared global sequence.
- Git commit SHAs have no string greater-than/less-than ordering; Kubernetes `resourceVersion` tokens must not be arbitrarily compared outside API semantics.

When a source lacks a trustworthy comparator, events should act as **invalidation/wake-up signals** prompting consumers to re-read authoritative state. Never use `last event received wins` for catalog owner, desired revision, or permissions.

## 13. Events Are Evidence Only Within Their Source's Authority

| Event | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `BuildSucceeded` | CI run completed per CI | Artifact is approved for production deploy |
| `ReleaseApproved` | Approval committed per policy | Approval is still valid at worker execution time |
| `DesiredRevisionCommitted` | Desired state was written | Cluster has synced and is Ready |
| `DeploymentReadyObserved` | Observer once saw a revision Ready | Current revision is still Ready |
| `DatabaseProvisioningAccepted` | Provider accepted operation | Database is usable |
| `ServiceOwnerChanged` | Catalog authority changed owner | Git/cloud IAM has synced |
| `PreviewExpired` | TTL reached | Authorized to delete data-bearing resources |

A notification or event can wake a workflow, yet **policy and completion contracts** must be verified at the appropriate execution/verification point. Do not use a `PreviewExpired` event as a blank check to delete any namespace by name.

## 14. Periodic Reconciliation: Finding Truth When Signals Are Lost or State Drifts

Periodic reconciliation reads desired state, catalog/resource inventory, and observed state to detect:
- Has the resource with the right owner and version been created?
- Has the Deployment reached desired generation/Ready?
- Are `VERIFYING` jobs holding unverified provider requests?
- Were any webhooks lost while ingress/broker was down?
- Is the catalog projection stale compared to the authority?
- Do resources exist at the provider without linked operations/owners?
- Is there drift from out-of-band actions or other controllers?

~~~mermaid
flowchart TD
    TIMER["Durable resync timer"] --> SCAN["Bounded scan of resource keys"]
    SIGNAL["Webhook/event/watch"] --> SCAN
    SCAN --> DES["Read desired state + owner/policy"]
    DES --> OBS["Observe authoritative provider state"]
    OBS --> CMP{"Compare per completion contract"}
    CMP -->|Matched/Ready| OK["Persist evidence / no-op"]
    CMP -->|Converging| WAIT["Schedule next check"]
    CMP -->|Unclear outcome| VERIFY["Verify request ID + resource UID"]
    CMP -->|Repairable drift| GUARD{"Owner/rights/version valid?"}
    GUARD -->|Yes| APPLY["Guarded reconcile"]
    GUARD -->|No| BLOCK["Needs action / quarantine"]
    CMP -->|Unknown owner or sensitive data| BLOCK
    APPLY --> WAIT
~~~

**Reconciliation does not automatically mean mutating.** Often it only reads and compares. For fields not owned by the IDP, or deleting resources holding data/backups, the right action may be reporting drift and waiting for approval.

## 15. Polling, Watch, and Adaptive Resync

| Observation Mechanism | Strengths | Limitations |
| --- | --- | --- |
| Poll per resource | Simple, easy retry bounds | Many API calls if resource count is high |
| List + pagination | Fits inventory/full resync | Snapshot lag, quota, and pagination handling |
| Watch/change stream | Fast change signals | Reconnect/relist on dropped connections/compaction |
| Webhook + targeted read | Early signal, verified state | Duplicate/late/missed callbacks |
| Periodic full resync | Catches drift/orphans without events | Costs quota; needs batching, rate budgets |

Kubernetes watch is a prime example: clients receive resource change events yet must handle reconnect/relist and dropped/compacted events per API semantics. Do not build separate webhooks for every Pod event if watches and controllers already solve it; add components only when cross-system fan-out demands it.

### Adjusting Frequency by Phase

Right after submitting CreateDatabase, the verifier can check more frequently; once Ready and handed to a lifecycle controller, polling can slow down. When the provider returns `429/503`, reduce frequency, apply backoff/jitter, and honor `Retry-After`. Never configure a cron "scan every resource every second" across an entire cloud account.

An HTTP `404` immediately after create is not proof that the provider never received the command: **eventual consistency** causes write paths and read views to update at different times. Use provider operation-status APIs and idempotency semantics to distinguish `NOT_FOUND_PENDING` from `CONFIRMED_NOT_APPLIED`.

## 16. Verification Schedules Must Be Durable Rather Than Sleeping in Workers

Never hold a worker in a multi-minute sleep loop:

~~~python
# Anti-pattern: primary state lives inside process memory.
while not provider_is_ready():
    await sleep(10)
~~~

Instead, persist verification state:

~~~json
{
  "operationId": "op-71",
  "stepKey": "provision_database",
  "status": "VERIFYING",
  "providerRequestId": "req-1009",
  "resourceKey": "tenant-a/billing-api/dev/database",
  "desiredGeneration": 7,
  "nextVerifyAt": "2026-12-01T09:10:15Z",
  "verificationDeadlineAt": "2026-12-01T09:20:00Z",
  "attempts": 4,
  "lastObservation": {
    "state": "CREATING",
    "observedAt": "2026-12-01T09:10:00Z"
  }
}
~~~

Schedulers pick due batches; verifiers claim with lease/fencing and read the provider. Across restarts, `nextVerifyAt` survives in the database:

~~~sql
SELECT operation_id, step_key, resource_key
FROM verification_tasks
WHERE status IN ('VERIFYING', 'WAITING_CONVERGENCE')
  AND next_verify_at <= now()
  AND deadline_at > now()
ORDER BY next_verify_at
FOR UPDATE SKIP LOCKED
LIMIT 100;
~~~

Sketch SQL: requires transactions/claims, indexes, tenant permissions, timeouts, and batch size caps. After an outage, never fire thousands of requests simultaneously just because all of them became due.

## 17. Combined Pattern: API Submit, Webhook Wake, Reconcile Verify

This is a common pattern for **long-running cloud operations**:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant DB as Job + outbox
    participant W as Worker/adapter
    participant P as Cloud provider
    participant H as Webhook ingress
    participant V as Verifier/reconciler
    participant UI as Portal

    Dev->>API: Provision database
    API->>DB: Commit job + intent
    API-->>Dev: 202 + operationId
    DB-->>W: Dispatch via outbox/queue
    W->>P: CreateDatabase(opKey=stable)
    P-->>W: 202 + providerRequestId
    W->>DB: SUBMITTED/VERIFYING + nextVerifyAt
    P-->>H: Provider event, if supported
    H->>DB: Verify + durable inbox
    DB-->>V: Wake verification
    V->>P: Describe operation/resource
    P-->>V: AVAILABLE + owner/tier/region
    V->>DB: Commit verified READY + outbox
    UI->>DB: GET operation status
    DB-->>UI: SUCCEEDED + evidence
~~~

If the webhook never arrives, the durable timer still runs. If a callback arrives before the provider converges, the verifier waits and re-reads. If the Create response is lost, the stable operation key and resource identity enable lookup. This pattern **uses push to reduce latency and pull to verify and recover**.

### Not Every Step Needs All Four

A simple API query needs no broker. An internal post-commit audit event needs no webhook. A controller already using watch and resync needs no extra webhook proxy. Add mechanisms only when fan-out, latency, authorization, recovery, or freshness needs justify them.

## 18. IDP Example 1: Creating a Repository and Registering in the Service Catalog

Illustrative `CreateService` path:

1. API accepts intent, checks identity, catalog owner, template revision, and idempotency.
2. Workflow calls Git adapter `EnsureRepository` with stable repository key, owner, and template commit.
3. Git API returns repo ID or conflict/`AlreadyExists`.
4. Adapter reads actual repo, verifies owner, template revision, default branch, and required guardrails.
5. Workflow persists resourceRef/evidence and calls catalog authority to register the entity.
6. Catalog transaction commits entity together with outbox `ServiceRegistered`.
7. Broker distributes event to search index, portal notifications, compliance, and analytics.
8. Periodic reconciliation checks catalog entity ↔ Git repo ID/owner/URL and detects drift.

| Task | Primary Mechanism | Why |
| --- | --- | --- |
| Create repository | API via adapter | Command with preconditions and explicit outcome |
| Out-of-band repo permission/branch change | Git webhook if available | Fast signal from provider |
| Catalog entity committed | Domain event via outbox | Multiple consumers update |
| Repo deleted, webhook lost | Periodic reconciliation | Re-reads authority and real resource |

**Avoid unowned bidirectional sync.** If the catalog is authoritative for `ownerTeamId`, Git webhooks must not overwrite that field; they only raise drift/proposals. If Git metadata is the chosen authority, the portal must open a PR/wait for ingestion rather than editing the catalog database directly.

## 19. IDP Example 2: CI Pipelines, Artifacts, and Release Approvals

~~~mermaid
flowchart LR
    G["Git commit"] --> CI["CI build/test/scan"]
    CI --> WH["BuildCompleted webhook"]
    WH --> IN[("Inbox + verification")]
    IN --> V["GET CI run + artifact digest"]
    V --> EV["BuildVerified event"]
    EV --> AP["Release policy/approval"]
    AP --> DS[("Desired release")]
    DS --> CTRL["Deployment controller"]
    CTRL --> OBS["Runtime observed state"]
~~~

Mechanism choices:
- **API:** trigger pipeline runs or read build run/artifact by run ID.
- **Webhook:** CI notifies completion to avoid overly frequent polling.
- **Domain event:** IDP emits `BuildArtifactVerified` after verifying run ID, commit, digest, and provenance; downstream consumers proceed per policy.
- **Reconciliation:** catch lost webhooks, inspect pipeline config and actual artifacts.

**Never let a `BuildSucceeded` webhook auto-deploy to production just because it contains a service name.** Verify artifact digest, release approval, and desired revision. A passing pipeline does not mean the Deployment is Ready.

### Why Artifact Digest Instead of Tag?

Tags can be repointed; digests identify artifact contents as provided by the registry. Approved artifacts must bind commit, build run, provenance, and digest; release desired state uses approved digests; observers check running revision/digest. Each step has its own authoritative source.

## 20. IDP Example 3: Kubernetes/GitOps — Watch for Speed, Reconcile for Correctness

Kubernetes controllers typically operate via desired-state reconciliation: read desired state, observe actual state, and apply controlled adjustments. Watches yield fast reactions, yet controllers still need relist/resync when connections drop or events are skipped.

A golden path:
1. Developer submits Deploy via self-service API; policy checks service owner, environment, artifact, and approval.
2. Workflow writes desired revision into a versioned Git/CRD/release store.
3. GitOps/controller receives watch/event or rescans desired state.
4. Controller updates Kubernetes resources within its field ownership.
5. Verifier checks desired image/digest, observed generation, ReplicaSet/Pod readiness, and endpoints if contract requires.
6. When conditions match, job persists verified evidence and notifies.
7. Lifecycle reconciler continues checking for drift afterward.

~~~mermaid
flowchart TD
    APP["IDP Deploy command"] --> REV[("Desired revision 42")]
    REV --> WATCH["Watch/event wake"]
    WATCH --> REC["Reconciler reads latest desired"]
    RESYNC["Periodic resync"] --> REC
    REC --> K["Kubernetes Deployment"]
    K --> OBS["Observed generation/image/conditions"]
    OBS --> CMP{"Matches revision 42 and Ready?"}
    CMP -->|Yes| DONE["Verified deploy"]
    CMP -->|No| WAIT["Continue waiting / investigate"]
~~~

### Why Not Rely Solely on Kubernetes Watch?

Watches can disconnect, events can arrive late, or multiple versions may appear. On restart, relist and verify state per API semantics; never treat event arrival time as desired generation. Matching `Deployment.status.observedGeneration` and sufficient `readyReplicas` are important evidence, yet if the IDP promises a **reachable URL**, Ingress/Service/TLS/health must also be checked.

### Avoid Two Writers on the Same Field

If GitOps owns `spec.image`, the workflow must not simultaneously patch the Deployment directly with another adapter. Two writers will fight. Choose one desired-state source and field owner, use version/resourceVersion/SSA per real Kubernetes capabilities, and compare desired generation before writing.

## 21. IDP Example 4: Cloud Database Without Webhook Support

Suppose a cloud provider only exposes `CreateDatabase`, `GetOperation`, and `DescribeDatabase`.

Appropriate design:
- Submit API returns a provider request ID.
- Durably persist `SUBMITTED/VERIFYING`, deadline, and `nextVerifyAt`.
- Scheduler polls status APIs with intervals/backoff, rate limits, and per-account concurrency.
- Once provider reports `AVAILABLE`, check account, region, tier, owner, and secret/network bindings per completion contract.
- Save evidence and emit `DatabaseReadyVerified` if inventory/portal/cost attribution all need it.
- Periodic inventory reconciliation finds orphaned databases from crashes or absent callbacks.

**Do not build a "fake webhook" where an application posts HTTP to itself.** Polling is a valid choice when a provider lacks reliable push APIs. If provider reads return `404` right after a timeout, still account for eventual consistency and operation status before retrying writes.

## 22. IDP Example 5: Identity, Entitlements, and Service Ownership

An IDP must authorize production deploys and manage team/service lifecycles.

| Need | Mechanism | Meaning |
| --- | --- | --- |
| Login | OIDC/SAML with IdP | Authentication and token/session |
| Authorize production deploy | PDP with identity/catalog/approval facts | Authorization per current scope and policy |
| Sync account creation/disablement | SCIM/directory integration | User/group lifecycle with latency |
| Notify group membership change | Event/webhook if source supports | Fast projection updates |
| Fix missed deprovisioning | Periodic reconciliation | Reconcile directory authority |
| Transfer service ownership | Catalog authoritative API/change workflow | Never auto-edit from token group claims |

A `GroupChanged` webhook does not directly grant privileges. Ingress authenticates the source; projections sync by version; policy evaluates permissions when needed. Already-issued tokens may carry stale groups until expiry/revocation, so sensitive environments require dedicated freshness and revocation strategies.

## 23. Designing Choices by SLA, Volume, Latency, and Acceptable Lag

A way to reason about trade-offs:

| Criterion | API | Webhook | Event Broker | Reconciliation |
| --- | --- | --- | --- | --- |
| Initial responsiveness | Good for short commands/queries | When provider sends | Per event lag | Per schedule/scan |
| Fan-out | Suboptimal if chained | Single receiving endpoint | Well suited | Not a primary fan-out channel |
| Current data | Good when API is authoritative | Signal only | Requires projection or replay | Good for observed state |
| Recovery on lost signals | Retry/query | Inbox + provider retry + resync | Retention/replay + resync | Re-scan source |
| Operational cost | API rate, timeouts, coupling | Ingress, signatures, monitoring | Broker, schema registry, consumer lag | Polling budget, scans, drift |
| Privilege protection | Authz/adapter | Verify source + isolate ingress | ACL/topic/tenant | Read-only verifier, separate mutate worker |
| Long-running outcomes | Needs observe | Callbacks help detect early | Can emit progress | Verifies real state |
| Long-term lifecycle drift | Not automatic | Only emitted events | Only if producer covers it | Foundational mechanism |

For instance, product SLOs might require "build completion appears in portal near real-time" → webhooks/events; "database provisioned over minutes with accurate state" → submit+reconcile; "production drift caught quickly" → watch/events plus resync. **There are no universal default thresholds**; pick numbers from provider metrics, UX expectations, and risk level.

## 24. Separating Ingress, Scheduler, and Workers by Privilege and Responsibility

~~~mermaid
flowchart LR
    USER["Developer/CI"] --> API["IDP API + policy"]
    EXT["External webhook"] --> ING["Ingress: auth + durable inbox"]
    API --> JOB[("Job/intent store + outbox")]
    ING --> JOB
    JOB --> SCHED["Scheduler + quotas"]
    SCHED --> WORK["Restricted execution workers"]
    WORK --> GIT["Git"]
    WORK --> K8S["Kubernetes"]
    WORK --> CLOUD["Cloud"]
    JOB --> VER["Read-only verifier"]
    VER --> GIT
    VER --> K8S
    VER --> CLOUD
~~~

- **Ingress** receives and persists signals; has no permission to delete databases.
- **Event consumers** update projections within authority scope; never assume admin privileges.
- **Execution workers** hold workload identities scoped by account/namespace/action.
- **Verifiers** read reality with least privilege.
- **Mutating reconcilers** use a dedicated identity, policy, owner/UID/version checks, and max affected resource caps.
- **Schedulers** enforce rate/concurrency/retry budgets, never treating webhook bodies as authorization.

Separating privileges prevents **confused deputy** attacks: an external source cannot "borrow" the IDP's cloud permissions via forged notifications or tampered payloads.

## 25. Unified Integration Contract for Adapters

Workflows should understand a stable set of states and errors rather than provider-specific HTTP/SDK details:

~~~typescript
type DeliverySignal = {
  source: string;
  eventId: string;
  correlationId: string;
  providerRequestId?: string;
  resourceRef?: string;
};

type Submission =
  | { kind: "APPLIED"; resourceRef: string }
  | { kind: "ACCEPTED"; providerRequestId: string }
  | { kind: "UNKNOWN_OUTCOME"; operationKey: string }
  | { kind: "REJECTED"; code: string };

type Observation =
  | { kind: "MATCHED_READY"; evidenceRef: string }
  | { kind: "MATCHED_NOT_READY"; nextCheckHint?: string }
  | { kind: "NOT_FOUND_PENDING" }
  | { kind: "OWNERSHIP_CONFLICT" }
  | { kind: "CONFIG_CONFLICT" }
  | { kind: "OBSERVATION_UNAVAILABLE"; code: string };

interface ResourceIntegration<TIntent, TLookup> {
  submit(intent: TIntent, operationKey: string): Promise<Submission>;
  observe(lookup: TLookup): Promise<Observation>;
}
~~~

This is **illustrative** TypeScript, not a production SDK. Real implementations need scope/tenant, actor, policy decision references, deadlines, expected versions, provider capabilities, and typed resource refs.

**Adapters** know provider APIs/statuses/errors. **Workflows** decide ordering, approvals, deadlines, retries/compensation. **Policy** decides who can do what. **Verifiers/reconcilers** compare desired vs. observed. Do not turn an adapter into both a workflow engine and a policy engine.

## 26. When API, Webhook, and Polling Report Conflicting States

Scenario:
- Webhook reports `DatabaseReady`.
- Immediate poll reads `CREATING` due to read-view lag.
- Another callback reports `AVAILABLE`.
- An older worker attempt subsequently returns `TIMEOUT`.

If "last response wins," the step could regress from `READY` back to `CREATING` or `FAILED`. Safe rules:

1. Identify the authoritative source for observed state.
2. Compare resource ID/UID, account, owner, and provider request ID.
3. Compare current desired generation/attempt.
4. Check freshness/version; re-read authority on conflicts.
5. Allow valid transitions only; never let old callbacks revive canceled jobs.
6. Separate **historical job success** from **current resource health**.
7. Record evidence and audits of observation conflicts.

**Wake-then-read** pattern:

~~~python
async def on_provider_notification(event):
    await verify_signature_schema_and_scope(event)

    # Operation mapping must come from IDP registry; never trust self-declared job IDs.
    operation = await request_registry.resolve(
        provider_request_id=event.provider_request_id,
        source=event.source,
    )

    if not await inbox.insert_if_new(event, operation):
        return "DUPLICATE_IGNORED"

    await scheduler.wake_verification_if_current(
        operation_id=operation.id,
        provider_request_id=event.provider_request_id,
    )
    return "ACCEPTED_FOR_VERIFICATION"
~~~

Pseudocode. In production, inbox commits and dispatch/wake need transactions/outbox or equivalent recovery. Notifications **wake verification** rather than unilaterally declaring Ready.

## 27. Retries and Backpressure: All Four Mechanisms Can Amplify Load

A single preview-creation request can trigger:
- Client retrying the API after timeout.
- Provider retrying webhooks due to missing ACK.
- Broker redelivering after consumer crashes before ACK.
- Reconciler polling aggressively because the resource isn't visible yet.

Without bounds, a single resource can be read or created hundreds of times.

| Safeguard | Goal |
| --- | --- |
| Stable idempotency keys at API/side effects | Prevent duplicates |
| Inbox dedup and conditional state transitions | Prevent reprocessing callbacks |
| Provider token buckets | Limit requests/second |
| Concurrency pools per tenant/provider | Cap outstanding requests |
| Bounded retries/deadlines | Prevent infinite retries |
| Exponential backoff + jitter | Avoid retry storms |
| Circuit breakers | Shed load on failing dependencies |
| Bounded reconciliation batches | Scan inventory within quota |
| Conditional DLQ/re-drive | Prevent replaying under stale rights/versions |
| Queue age/capacity | Clear backpressure signals to developers |

**Retries are not exempt from quotas just because they are recovery.** During webhook storms or broker backlogs, prioritize critical tasks while respecting rate limits, fairness, and provider health.

### A DLQ Is Not a Place to Delete Business Errors

Schema-incompatible events or unmapped items can move to quarantine/DLQ with evidence. Re-driving after fixes must recheck event version, current job state, owner, idempotency, and policy. Never dump an entire DLQ back into a broker via an admin command and call it done.

## 28. Security by Integration Channel

| Mechanism | Threat | Control |
| --- | --- | --- |
| API calls | Leaked credentials, SSRF, over-privileged clients | Workload identity, TLS, endpoint allowlists, redaction |
| Webhooks | Forgery/replay, forged correlation, oversized payloads | Signature/mTLS, schemas, inboxes, rate/size limits |
| Event brokers | Cross-tenant leaks, over-privileged consumers | Topic ACLs, isolation, minimal events, encryption |
| Reconciliation | Overbroad read access, mistaken auto-deletes, poll storms | Read-only verification, UID/owner/version, bounded batches |
| Identity events | Stale group claims becoming new rights | Canonical principals, authoritative lookups/freshness |
| Audit/projections | Long-term PII/secret copying | Data minimization, access control, retention, redaction |

Never send kubeconfigs, cloud tokens, or database passwords in event payloads. A validly signed event does not grant permission to change ownership or delete data-bearing resources.

## 29. Observability: Separating Signal Arrival, Processing, and Convergence

| Metric | Operational Question |
| --- | --- |
| `integration_api_requests_total{provider,operation,result}` | Which API is timing out or returning 429/503? |
| `integration_api_latency_seconds{provider,operation}` | How long do provider calls take? |
| `webhook_received_total{source,type}` | Are webhooks arriving? |
| `webhook_auth_failures_total{source}` | Are signatures/endpoints failing? |
| `webhook_inbox_age_seconds{source}` | Received yet slow to process? |
| `webhook_duplicates_total{source}` | Is the provider retrying heavily? |
| `outbox_publish_lag_seconds{event_type}` | How long from commit to publish? |
| `broker_consumer_lag{group}` | Are consumers keeping up with streams? |
| `event_stale_ignored_total{event_type}` | Are many old callbacks arriving? |
| `reconcile_duration_seconds{resource_type}` | Is reconciliation lagging? |
| `reconcile_drift_total{reason}` | How many resources diverge from desired? |
| `reconcile_observation_age_seconds{type}` | Is real evidence growing stale? |
| `unknown_side_effects_total{provider}` | How many writes remain unverified? |
| `idp_time_to_verified_ready_seconds{template}` | When do developers receive usable outcomes? |

Metric labels should stay low-cardinality; never put operation IDs, user IDs, or resource UIDs in labels. Authorized logs/traces can contain correlation IDs, event IDs, provider request IDs, desired revisions, and resourceRefs—never secrets.

### Three Latencies to Measure Independently

1. **Delivery latency:** provider emits event → inbox commit.
2. **Processing latency:** inbox commit → job/projection transition.
3. **Convergence latency:** intent commit → resource satisfies completion contract.

Fast webhooks do not make databases provision faster. Fast providers paired with large consumer lag still make portals update slowly. Separating metrics reveals the true bottleneck.

## 30. Runbook: Pipeline Green Yet Portal Still Shows RUNNING

1. Retrieve operation ID, expected revision, and completion contract. `BuildSucceeded` does not prove Deploy Ready.
2. Inspect durable job/step store: is the step `WAITING_EXTERNAL`, `VERIFYING`, `RETRY_WAIT`, or `SUBMITTED`?
3. Inspect webhook ingress: did the event arrive, was the signature valid, was the inbox committed?
4. Inspect outbox/broker: was `StepReady` published, is consumer lag/DLQ growing?
5. Read authoritative state: CI run, Git desired revision, Kubernetes observed generation/Pod image, cloud resource status.
6. Compare owner/resource UID/version: does the callback belong to an older attempt or generation?
7. Trigger a controlled **read-only reconcile**, never blindly replaying Create/Deploy.
8. Check policy/quota/rates: is the worker legitimately blocked on permissions or hitting provider 429/503?
9. Fix the right layer: ingress, consumer schema, adapter, desired config, or runtime issue.
10. Persist fresh evidence and update the portal with waiting reasons/next actions; never delete history to "prettify" status.

Never use "delete all resources and recreate" as the first investigation step. Production/databases require retention, backups, approvals, and owner validation.

## 31. Test and Fault Injection Matrix

| Scenario | Required Outcome |
| --- | --- |
| Client POST CreateService times out after DB commit | Idempotency key returns original operation |
| Provider 202 while resource not yet Ready | Status `SUBMITTED/VERIFYING`, no premature success |
| Worker dies after CreateDB before saving resource ID | Observe via key/request ID, no duplicate create |
| Webhook arrives, ingress dies before inbox commit | No false ACK; retry/resync recovers |
| Inbox commits yet ingress dies before ACK | Duplicate is deduplicated |
| Webhook invalid signature | Reject/quarantine, no side effects |
| Webhook valid signature, wrong tenant/resource | Never applied to another tenant's job |
| `Succeeded` callback arrives before `Running` | Terminal state never regresses |
| Callback belongs to older generation | Does not complete current revision |
| `ServiceRegistered` event delivered twice | Idempotent consumer, no corrupted projection |
| Outbox relay dies after publish before marking sent | Redelivery does not multiply side effects |
| Producer commits state then dies before publish | Outbox relay recovers event |
| Broker retention expires before consumer recovers | Resync/backfill from authority |
| New event schema incompatible with consumers | Contract tests/migrations block rollout |
| Git webhook owner differs from catalog authority | Drift/proposal; does not overwrite owner |
| CI reports build success yet artifact missing | API check catches it and avoids emitting invalid BuildVerified |
| Git desired B, Kubernetes still running image A | Job not Ready, reconciles toward B |
| Kubernetes watch disconnects/compacts | Relist/resync, never misses state |
| Provider GET returns 404 right after create | Does not conclude definitely uncreated |
| Provider 429 during polling | Rate limit, jitter, Retry-After, and retry budget |
| 10,000 verification tasks due simultaneously after outage | Bounded batches, fairness, and quotas |
| Same-named resource gets new UID | Never misidentified as old job's resource |
| Preview expired yet DB has retention | Policy blocks auto-delete |
| Owner/approval revoked while job awaits webhook | Rechecked before mutation |
| Tenant A guesses Tenant B operation ID | No cross-tenant leak or write |
| Re-driving DLQ after workflow upgrade | Verifies schema/version/owner/idempotency |

**PASS criteria** must validate real resources and permissions, not just ingress HTTP 200 or broker ACKs. Test crashes at commit/publish/ACK boundaries, provider timeouts, duplicate events, and out-of-order arrivals.

## 32. Scenario Exercises

### Exercise 1 — Cloud API Without Webhooks

A cloud provider exposes `CreateDatabase` and `GetDatabase`; databases take 5–12 minutes to become Ready. Which architecture fits?

**Hint:** API submit + durable job/verification state + bounded polling and API observation + internal event once Ready is verified. Do not hold HTTP requests open for minutes, and do not build fake webhooks.

### Exercise 2 — Lost CI Webhook

CI sends `BuildCompleted`, but IDP ingress is down past the retry horizon; the portal stays stuck at `WAITING_BUILD`.

**Hint:** periodic reconciliation or scanning CI run status by run ID; webhooks optimize speed, not exclusive truth for outcomes.

### Exercise 3 — Broker Duplicate Delivery

The relay publishes `ServiceRegistered` twice after a crash; the consumer sends two welcome emails.

**Hint:** stable event ID, inbox idempotency, and a dedicated side-effect idempotency key for notifications. Outbox does not automatically guarantee exactly-once at the email provider.

### Exercise 4 — Git Webhook Alters Owner

Catalog governance decides `orders-api` belongs to team B, yet a Git webhook has `owner=team A` and the consumer updates the catalog.

**Hint:** wrong authority source. Webhooks can raise drift/proposals, never overwrite `ownerTeamId` when the catalog is authoritative.

### Exercise 5 — Out-of-Order Events

A pipeline emits `run-71:RUNNING` then `run-71:SUCCEEDED`; the broker delivers `SUCCEEDED` first.

**Hint:** use event sequences/versions if available; otherwise read current run state, allow only valid state machine transitions, never last-arrival-wins.

### Exercise 6 — Deployment Ready Yet URL Fails

Kubernetes reports 3 Ready replicas, yet Ingress returns 502. The golden path promises a working URL.

**Hint:** completion contract is unmet; beyond Deployment, check Service/Ingress/TLS or appropriate health probes. Watch is only a signal; verified readiness is the goal.

### Exercise 7 — Using Webhooks for Every State

The platform team wants every Git/CI/cloud/Kubernetes webhook to directly set `job=SUCCEEDED`.

**Hint:** risks wrong authority, duplicate/late callbacks, missed events, unready resources, owner mismatches, and missing policy rechecks. Requires normalization, inbox, workflow transitions, authoritative reads, and reconciliation.

### Exercise 8 — Polling Causes Overload

After an outage, 8,000 database jobs become due for polling simultaneously; the provider returns 429.

**Hint:** batching, per-account rates/concurrency, backoff/jitter, deadlines, fair scheduling, and circuit breakers; never dump the whole backlog at once.

### Exercise 9 — Delete Returns 202 Yet Resource Persists

Namespace cleanup is accepted by Kubernetes yet stalls on a finalizer.

**Hint:** submit API transitions to `DELETING`, verifier observes UID/finalizers until completion policy is met, then marks `REMOVED`; 202 does not prove the resource is gone.

## 33. Integration Mechanism Selection Checklist for an IDP

1. **Classify properly:** command, query, notification, domain event, or convergence.
2. **Define authority:** where identity, owner, desired revision, and observed resource are decided.
3. **Pick primary mechanism:** API for commands/queries; webhooks for external signals; brokers for fan-out; reconciliation for final truth.
4. **Combine when needed:** API submit → webhook/event wake → authoritative read → verified completion.
5. **Define completion contracts:** `ACCEPTED, APPLIED, READY, REMOVED` carry distinct meanings.
6. **Durable execution:** job/step/effect, outbox, inbox, nextVerifyAt, and deadlines survive restarts.
7. **Strong identity:** operation keys, provider request IDs, tenant/service/env, resource UIDs, desired generations.
8. **Prevent duplicates/reordering:** idempotency, inbox dedup, revisions/CAS, and state machines.
9. **Webhook security:** verify sender, replay protection, schemas, source scope, and correlation.
10. **Event governance:** schemas/versions, producer authority, retention, tenant ACLs, and consumer tests.
11. **Do not treat callbacks as absolute Ready:** observe real resources and record evidence.
12. **Bound polling/resync:** provider rates, concurrency, backoff/jitter, circuit breakers, batching.
13. **Recheck policy/approvals:** before privileged side effects; never trust stale caches.
14. **Separate worker roles:** ingress, consumers, verifiers, and mutating reconcilers with least privilege.
15. **Respect eventual consistency:** `NOT_FOUND_PENDING` differs from `CONFIRMED_NOT_APPLIED`.
16. **Protect secrets:** never place credentials in messages or raw logs.
17. **Monitor end-to-end:** delivery lag, processing lag, observation age, time-to-verified-ready.
18. **Runbooks and DLQs:** re-drive checks schema, owner, version, and idempotency.
19. **Regular fault testing:** timeouts, lost webhooks, duplicates/out-of-order, broker downtime, restarts, stale generations.
20. **Transparent UX:** developers see created resources, waiting reasons, last observed state, and next actions.

## Key Takeaways

**APIs, webhooks, events, and periodic reconciliation are four complementary tools, not four tech labels to pick by preference.** APIs fit direct-contract commands and queries; webhooks bring fast signals from external systems; events let multiple consumers react to committed facts without tight coupling; reconciliation reads real sources, detects drift, and recovers lost signals.

For an Internal Developer Platform, a reliable pattern is **accept intent and commit job → call adapter/provider with a stable idempotency key → wake via webhook/event → observe authoritative source → declare complete only when the completion contract passes**, paired with periodic resync to repair discrepancies. When roles are assigned properly, self-service can be **fast without false success, flexible without losing control, and resilient even when underlying systems degrade**.
