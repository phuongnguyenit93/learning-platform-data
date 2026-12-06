# Handling Duplicate, Out-of-Order, and Redelivered Events and Results

In an **Internal Developer Platform (IDP)**, a **Create service**, **Provision database**, or **Deploy** request typically passes through an API, job store, queue, worker, workflow engine, and target systems. Externally, the developer sees a single operation; internally, the same event may be delivered multiple times, events may arrive out of emission order, and result callbacks may be resent after a worker has already moved on to another attempt.

For example, a user creates the `billing-api` service from a standard template. The IDP requests repository creation, sets up a pipeline, and deploys an image. During execution:

- The outbox relay publishes `RepositoryProvisionRequested` twice after missing the broker acknowledgment.
- The pipeline emits `BuildSucceeded`, and a `BuildStarted` event emitted earlier arrives at the consumer afterward.
- A worker calls the provider to create a namespace and loses connection before receiving the response; the provider sends the "created" callback twice, even after the job started a new attempt.

If the IDP treats every incoming message as a brand-new command, it can create duplicate resources, regress `SUCCEEDED` back to `RUNNING`, deploy an older image, or overwrite a newer step's outcome. This is a challenge of **event processing semantics, intent identity, state versioning, and recoverability**, not merely queue settings.

This lesson belongs to the **Asynchronous Execution** chapter of the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, where the platform is designed as **an internal product**: self-service APIs must be reliable, the service catalog and templates must preserve ownership, workers run with least privilege, policies are evaluated at the right moment, and developers see explainable progress and outcomes.

## 1. Distinguishing three scenarios: duplicate, out-of-order, and late results

Three phenomena can look alike in logs yet require different handling:

| Phenomenon | Example | Question to answer | Primary control |
| --- | --- | --- | --- |
| **Duplicate delivery** | Broker delivers `StepReady(job42, deploy)` twice | Do both messages represent **the exact same event/intent**? | Inbox dedup, idempotency, conditional claim |
| **Out-of-order event** | `BuildSucceeded(seq=8)` arrives before `BuildStarted(seq=7)` | What ordering actually matters for this entity? | Per-aggregate version/sequence, conditional state, gap handling |
| **Redelivered or late result** | Callback `ProvisionSucceeded(attempt=1)` arrives after `attempt=2` | Does the result still belong to **the active attempt and job generation**? | Correlation/attempt ID, fencing, side-effect verification, reconciliation |

A duplicate message can typically be ignored once its result is recorded. An **out-of-order** message might still carry unprocessed facts and cannot always be discarded blindly. A **late** callback may reflect a real side effect that actually occurred; blocking a stale callback from overwriting state does not mean you can forget the external resource.

### How incidents unfold

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP API
    participant DB as Job store + outbox
    participant Queue as Broker
    participant Worker as Worker
    participant Provider as Git/CI/Cloud provider

    Dev->>API: Create service billing-api
    API->>DB: Commit job + outbox
    DB->>Queue: Publish StepReady
    Note over DB,Queue: Relay misses ACK so republishes
    DB->>Queue: Republish same event
    Queue->>Worker: Delivery 1
    Queue->>Worker: Delivery 2 (duplicate)
    Worker->>DB: Claim step by status/version
    Worker->>Provider: Request with stable operationKey
    Provider-->>Worker: Timeout, outcome unclear
    Note over Worker,Provider: Provider may have created resource
    Provider-->>API: Callback SUCCEEDED old attempt
    Provider-->>API: Callback SUCCEEDED resent
    API->>DB: Verify event, attempt, state, then commit
~~~

The invariant to preserve is: **each accepted intent has an explicit identity; every state change has valid preconditions; external side effects are identifiable and reconcilable even when messages arrive out of ideal order**.

## 2. Why assume messages can arrive multiple times?

In asynchronous architectures, common sources of duplication include:

1. **Broker redelivery after worker crash.** A worker finishes processing and dies before acking; the broker does not know it finished and redelivers.
2. **Outbox relay republishing.** The relay publishes successfully but crashes before recording `published_at`; on restart, it sends the same event again.
3. **Provider webhook retries.** External systems resend callbacks when they do not receive HTTP 2xx or per their retry schedule.
4. **Client request retries.** Portal/CLI loses an HTTP response and resends `POST`; without an idempotency key, multiple jobs are created.
5. **Operator replays.** Events need reprocessing after fixing a consumer bug or recovering data.
6. **Infrastructure shifts.** Consumer rebalances, timeouts, network partitions, or failovers hand an in-flight message to another instance.

Many queues provide **at-least-once** delivery. Even when a broker offers an "exactly-once" feature scoped to its internal transactions, that **does not guarantee** a repository creation, email send, or database creation in an external system runs only once.

**Safe design:** expect duplicates, detect them early, and make business effects safe to repeat.

## 3. Identifying entities: event ID, operation ID, and business key

To deduplicate properly, distinguish the identifiers that answer different questions:

| Field | Meaning | Used for |
| --- | --- | --- |
| `eventId` | Immutable identity of **one emitted event** | Inbox deduplication when the same event arrives repeatedly |
| `operationId` / `jobId` | Identity of an accepted **self-service request** | Status lookups, auditing, grouping steps |
| `stepKey` | Step name within an operation | Identifying activity and dependencies |
| `attemptId` | Identity of **one execution attempt** of a step | Distinguishing stale vs. current callbacks |
| `businessKey` | Resource or business intent identifier | Preventing duplicate resource creation |
| `correlationId` | Links logs/events across one end-to-end flow | Investigation, distributed tracing |
| `aggregateId` | Entity within which event order is meaningful | Partitioning and sequence numbering |
| `aggregateVersion` / `sequence` | Ordered version **within an aggregate** | Blocking stale overwrites, detecting gaps |
| `schemaVersion` | Event payload schema version | Decoding and consumer compatibility |
| `producerId` / `source` | Event emitter identity | Namespacing event IDs, authenticating sources |

Example IDP event envelope:

~~~json
{
  "eventId": "evt_18a9",
  "eventType": "StepCompleted",
  "schemaVersion": 1,
  "producer": "idp-workflow",
  "aggregateType": "Operation",
  "aggregateId": "op_billing_41",
  "aggregateVersion": 7,
  "operationId": "op_billing_41",
  "stepKey": "ensure_repository",
  "attemptId": "attempt_2",
  "businessKey": "tenant-a/billing-api/dev",
  "occurredAt": "2026-12-01T09:10:02Z",
  "correlationId": "corr_7f3",
  "payload": {
    "repositoryId": "repo_742",
    "result": "SUCCEEDED"
  }
}
~~~

This is an **illustrative schema**. Ordering via `aggregateVersion` must be assigned by the stateful source guaranteeing monotonic increments within the aggregate—**never rely solely on timestamps**. Uncoordinated counters across separate producers do not produce a single comparable sequence.

### Do not use one key for every kind of duplication

- Two broker deliveries with the same `eventId` are a **delivery duplicate**.
- Two events with different `eventId`s for the same `operationId/stepKey` may be two genuine status updates, or two callbacks describing the same outcome.
- Two requests with different `operationId`s sharing a `businessKey` may be two legitimate intents to **update** the same service, or a duplicate resource creation. Apply versioning, owner, and intent rules.
- A callback with an old `attemptId` may carry evidence of a side effect needing cleanup or reconciliation, even though it may no longer close the active attempt.

Avoid hashing payloads and treating identical payloads as duplicates across the board. Two independent jobs requesting scans of the same image digest are two valid business tasks; conversely, the same event re-serialized slightly differently still represents one single outcome. **Deduplication keys must match business semantics.**

## 4. Inbox pattern: recording processed events atomically

A message consumer can use an **inbox**—a table tracking received/applied events—to avoid applying the same event twice. When all state changes live in the **same database**, write the inbox row and state transition in a single transaction.

Condensed PostgreSQL example:

~~~sql
CREATE TABLE consumed_events (
    consumer_name TEXT NOT NULL,
    source        TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    operation_id  TEXT,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, source, event_id)
);

CREATE TABLE operation_steps (
    operation_id   TEXT NOT NULL,
    step_key       TEXT NOT NULL,
    status         TEXT NOT NULL,
    current_attempt TEXT,
    version        BIGINT NOT NULL DEFAULT 0,
    result_ref     TEXT,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation_id, step_key)
);
~~~

This is an illustrative schema; production needs tenant protections, constraints, auditing, indexes, and retention. The composite key `(consumer_name, source, event_id)` avoids cross-source ID collisions and isolates independent consumers.

Illustrative transactional SQL:

~~~sql
BEGIN;

-- Returns 0 rows if this consumer already committed processing this event.
INSERT INTO consumed_events
    (consumer_name, source, event_id, operation_id)
VALUES
    ('operation-state', :source, :event_id, :operation_id)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- If INSERT returns no row:
--   ROLLBACK or COMMIT without changing state, then ACK message.
-- If INSERT succeeds:
--   Lock and verify transition, attempt, aggregateVersion.
SELECT status, current_attempt, version
FROM operation_steps
WHERE operation_id = :operation_id AND step_key = :step_key
FOR UPDATE;

-- Apply valid transition via conditional UPDATE;
-- write audit/outbox for any follow-up effects in the SAME transaction.

COMMIT;
~~~

**Core requirement:** writing the inbox in one transaction and updating state in another risks crashing in between, marking the event "processed" without applying the effect. The inbox write must commit alongside the state mutation it guards, or use an explicit inbox state machine (`RECEIVED → PROCESSING → PROCESSED`) with leases and recovery.

Only ACK the message after `COMMIT`. If the ACK is lost, redelivery hits the inbox and is safely deduplicated. If the transaction rolls back, the inbox insert rolls back too, allowing redelivery to retry.

### Should every event ID be kept forever?

Not necessarily. Choose **retention** at least as long as your redelivery, replay, archive, and audit windows. Purging the inbox too early lets an old event reappear as brand new. Options include:

- Storing the highest aggregate version/sequence alongside terminal state to block stale updates.
- Retaining tombstones or business operation records aligned with resource lifecycles.
- Separating long-term audit storage from short/medium-term deduplication inboxes.
- Re-driving historical data through version-checked pipelines rather than truncating dedup tables and replaying everything as new.

**An inbox deduplicates individual events**, but does not replace transition validation or idempotency outside the database.

## 5. Two layers of idempotency: message and business effect

Suppose a consumer receives two events with different IDs both asking to scaffold a repository for `billing-api`. The inbox admits both because their `eventId`s differ. Calling `CreateRepository` with a new name each time still creates duplicates.

Therefore, enforce two layers:

1. **Message deduplication:** already-processed events do not re-apply state transitions.
2. **Business idempotency:** the same resource creation/modification intent produces **the same business outcome** on the target system, or confirms the existing resource matches the expected owner.

Pseudocode example:

~~~python
async def ensure_repository(intent, operation_key):
    existing = await git_provider.find_by_service_id(
        tenant=intent.tenant,
        service_id=intent.service_id,
    )

    if existing is not None:
        verify_owner_and_template(existing, intent)
        return existing.repository_id

    try:
        created = await git_provider.create_from_template(
            service_id=intent.service_id,
            template_version=intent.template_version,
            idempotency_key=operation_key,  # Only if provider supports it.
        )
        return created.repository_id
    except RepositoryAlreadyExists:
        existing = await git_provider.find_by_service_id(
            tenant=intent.tenant,
            service_id=intent.service_id,
        )
        verify_owner_and_template(existing, intent)
        return existing.repository_id
~~~

`find → create` is non-atomic under concurrent requests unless the provider enforces uniqueness or idempotency keys. Use stable identifiers, provider-side unique constraints, or serialization per `(tenant, service)`. When retrying after a timeout, **never change the operation key** for the already-submitted action.

### Three scopes to evaluate separately

| Layer | What it can guarantee | What you must not infer |
| --- | --- | --- |
| Broker | Delivery semantics per broker contract; may redeliver | Side effects in Git/cloud happened only once |
| Database + inbox | An event record applies to DB state at most once via unique key and transaction | External API calls outside the DB ran only once |
| Target API / idempotent activity | Same operation key returns the matching resource or outcome | All callbacks arrive in order or policies are still valid |

**"Exactly once" is always scoped.** A broker transaction cannot merge three external systems into a single distributed transaction.

## 6. Out-of-order events: ordering of what, and within what scope?

A broker may preserve message order **within a partition, from one producer, or per key group**, depending on configuration; that does not create a global total order across the entire IDP. Even when published in order, multiple consumers/workers, retries, webhooks, network delays, and independent pipelines can deliver events out of order.

Consider a pipeline sequence:

~~~text
1. BuildQueued   (sequence=10)
2. BuildStarted  (sequence=11)
3. BuildPassed   (sequence=12)
~~~

Consumer observes:

~~~text
Arrives 09:00:02: BuildPassed  (sequence=12)
Arrives 09:00:03: BuildQueued  (sequence=10)
Arrives 09:00:06: BuildStarted (sequence=11)
~~~

If the handler blindly executes `status = event.status`, the final status regresses to `RUNNING` even though the build passed. You need an **authoritative version source and state monotonicity**, never treating arrival order as business order.

### Choosing the aggregate scope

Many IDP operations partition order cleanly by key:

- `operationId`: state ordering for a single self-service request.
- `(operationId, stepKey)`: versions/attempts of one step.
- `(tenant, service, environment)`: deploy ordering for one service in one environment.
- `resourceUid`: desired-state generations of a controller-managed CRD/resource.

You can partition queues by `aggregateId` to preserve processing order for an entity **if your broker and consumer setup guarantees it**. Even then, keep version checks because replays, failovers, multiple producers, and external callbacks still break arrival-order assumptions.

## 7. Three strategies for handling out-of-order events

No single strategy fits every event type. Choose based on whether the event carries a **snapshot**, a **history-sensitive delta**, or a **wake-up signal to read latest state**.

| Event kind | Example | Suitable strategy |
| --- | --- | --- |
| **Versioned snapshot / desired state** | `DeploymentDesiredChanged(generation=8)` | Apply only newer versions; older events never overwrite |
| **Strict history-dependent delta** | `QuotaReserved(+2)`, `QuotaReleased(-2)` | Process exact sequence/integrity, bounded gap buffer, or resync snapshot |
| **"Something changed" signal** | `ServiceCatalogChanged(serviceId)` | Read latest state from source of truth and reconcile; event need not carry full payload |
| **Step/attempt outcome** | `BuildSucceeded(attemptId)` | Check active attempt, terminal state, and side effect |
| **Access-control event** | `AccessRevoked` | Verify live authorization state; never ignore just because an unrelated stream had a higher version |

### Strategy A: reject stale versions with compare-and-set

For state snapshots from a **single reliable sequenced emitter**, apply only when `incoming.version > stored.version`:

~~~sql
UPDATE resource_projection
SET desired_config = :config,
    source_version = :incoming_version,
    updated_at = now()
WHERE resource_id = :resource_id
  AND source_version < :incoming_version;
~~~

Requires an initial row or proper upsert/locking. This **discards stale snapshots**. It does not work when every event is a mandatory delta or when multiple producers assign independent version numbers.

### Strategy B: contiguous sequence processing and gap detection

For deltas that must apply in strict order, the consumer processes only `seq = lastAppliedSeq + 1`.

~~~mermaid
flowchart TD
    I["Receive event with seq = n"] --> C{"Compare n vs lastAppliedSeq?"}
    C -->|n <= last| D["Old or duplicate: check event ID and audit"]
    C -->|n = last + 1| A["Apply state transition in transaction"]
    C -->|n > last + 1| G["Gap detected: bounded buffer and fetch missing"]
    A --> N["last = n; drain contiguous buffer"]
    G --> T{"Missing events arrive before deadline?"}
    T -->|Yes| A
    T -->|No| R["Fetch snapshot/resync or escalate for intervention"]
~~~

Example:

~~~python
def classify_sequence(last_applied, incoming):
    if incoming.sequence <= last_applied:
        return "OLD_OR_DUPLICATE"
    if incoming.sequence == last_applied + 1:
        return "NEXT"
    return "GAP"
~~~

`lastAppliedSeq` must belong to the exact `(producer, aggregate)` or well-defined ordered stream. Sequence collisions from two producers break this assumption; design sequence allocation before relying on this algorithm.

**Bounded gap management:** buffers need TTLs, max sizes, and deadlines. One permanently lost event must not stall a service forever. Pull missing events from the source API, fetch a versioned snapshot and replay subsequent deltas, or escalate to manual investigation. Never "skip over" a gap when semantics require every delta.

### Strategy C: events only wake a reconciler

For many IDP resources, events can carry just `resourceId`. The controller/reconciler reads current **desired state** and **observed state**, then computes required actions.

~~~python
async def on_resource_changed(event):
    key = parse_resource_key(event)
    await reconcile_queue.enqueue_unique(key)

async def reconcile(key):
    desired = await catalog_or_api.get_desired_state(key)
    observed = await infrastructure.observe(key)
    await ensure_convergence(desired, observed)
~~~

This reduces sensitivity to message ordering because **what matters is the resource's converged final state**. Still enforce versioning/ownership and idempotency so an older worker cannot overwrite after a newer desired state is saved. For authorization or financial events, never blindly collapse events into "latest snapshot only" if audit or delta completeness is required.

## 8. State machines prevent stale callbacks from regressing progress

An operation progresses through `QUEUED → RUNNING → SUCCEEDED/FAILED`; a step may enter `RETRY_WAIT` and be claimed multiple times. If a `RUNNING` callback arrives after `SUCCEEDED`, the state machine must not regress to `RUNNING`.

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Claim matching attempt
    RUNNING --> WAITING_EXTERNAL: Request sent, awaiting callback
    WAITING_EXTERNAL --> SUCCEEDED: Callback matching attempt, result verified
    WAITING_EXTERNAL --> RETRY_WAIT: Retryable transient failure
    RETRY_WAIT --> RUNNING: New attempt claimed
    RUNNING --> FAILED: Terminal error
    WAITING_EXTERNAL --> FAILED: Definitive failure callback
    SUCCEEDED --> [*]
    FAILED --> [*]
~~~

Once `SUCCEEDED`, a late `Started` or `Running` callback for that attempt is recorded as **stale** and not applied. After `FAILED`, a late `Succeeded` callback requires semantic investigation: the side effect may have actually succeeded even though the job failed, so neither apply it blindly nor ignore it completely.

### Use conditional transitions

Example callback reporting `StepSucceeded` for `attempt_2`:

~~~sql
UPDATE operation_steps
SET status = 'SUCCEEDED',
    result_ref = :verified_result_ref,
    version = version + 1,
    updated_at = now()
WHERE operation_id = :operation_id
  AND step_key = :step_key
  AND current_attempt = :attempt_id
  AND status = 'WAITING_EXTERNAL'
  AND version = :expected_version;
~~~

Update only when **operation, step, attempt, state, and version all match**. If zero rows change, distinguish duplicate event, stale attempt, terminal step, version race, or invalid input. Record audit/metrics accordingly before deciding to ACK, retry, or investigate.

**Never impose a universal precedence like `FAILED > SUCCEEDED > RUNNING`.** A step can fail and later succeed on a **new attempt**; a failure callback arriving after success on the same attempt must not overwrite success; a canceled job might still leave resources behind. Transitions must evaluate both attempt identity and business semantics.

## 9. Late results from an old attempt after a new attempt starts: fencing and reconciliation

This scenario is tricky because the old callback may prove a real side effect occurred.

Suppose:

1. Worker `W1` claims namespace creation with `attempt=1`, `fence=11`.
2. `W1` calls the provider to create the namespace and disconnects before committing.
3. The lease expires; the scheduler lets `W2` claim `attempt=2`, `fence=12`.
4. The provider sends callback `ProvisionSucceeded(attempt=1)`.
5. `W2` may already be processing the same intent.

~~~mermaid
sequenceDiagram
    participant W1 as Worker W1
    participant Store as Step/job store
    participant Prov as Cloud/Kubernetes API
    participant W2 as Worker W2
    participant CB as Callback consumer

    W1->>Store: Claim attempt1, fence11
    W1->>Prov: Ensure namespace (stable operationKey)
    Prov--xW1: Response lost
    Note over Store: attempt1 lease expires
    W2->>Store: Claim attempt2, fence12
    Prov->>CB: Success callback attempt1
    CB->>Store: Check active attempt = attempt2
    Store-->>CB: attempt1 is stale, do not overwrite
    CB->>Prov: Lookup namespace by resource key/owner
    Prov-->>CB: Namespace exists matching intent
    CB->>Store: Record evidence/reconcile event
    W2->>Prov: Verify state instead of creating blindly
    W2->>Store: Commit result if still holding fence12
~~~

**A fencing token in the job store only stops stale workers from updating the database.** It does not stop the target API from finishing an earlier command. Layer target-level safeguards: stable operation keys, unique resource identities, optimistic concurrency/`resourceVersion`, owner markers, and reconciliation paths.

### What should handling a stale-attempt callback do?

- Never let a stale callback directly set `currentAttempt=SUCCEEDED`.
- Record the event/evidence with correlation and "stale attempt" reason within retention/audit limits.
- Reconcile the target resource to check whether the effect occurred; update the **resource inventory** or trigger reconciliation under valid ownership.
- If the resource matches the intent and the active attempt can verify it, the active worker completes via a transition for **the active attempt**.
- If the resource conflicts with intent or was duplicated, route to controlled cleanup/compensation. Never delete data when ownership is unclear.

When a callback arrives for an **older workflow version** or **older generation** of a service, always check current desired state before acting. A late rollout success for image `A` has no right to revert the service to `A` after desired image became `B`.

## 10. Callbacks and webhooks: preventing replays, spoofing, and cross-tenant spoofing

Internal queue messages differ from external provider callbacks: webhooks/callbacks cross a **trust boundary**. Beyond handling duplicates and reordering, you must authenticate the sender and bound the target.

Minimum requirements:

| Control | Purpose |
| --- | --- |
| **Source authentication** | Provider-configured HMAC signature, mTLS, dedicated token, or supported auth mechanism |
| **Replay protection** | Validate timestamp/nonce per contract; record processed event ID and time |
| **Correlation check** | Callback must match a registered `providerRequestId` or operation key |
| **Tenant/resource authorization** | Prevent an arbitrary callback from targeting another tenant's operation |
| **Schema validation** | Reject dangerous extra fields, unknown enums, and incompatible versions |
| **History and audit** | Log source, event ID, decision status, timestamp, and correlation |
| **Data safety** | Never log secrets, raw credentials, kubeconfigs, or sensitive payloads |
| **Rate limiting** | Defend against floods, webhook retry storms, and misbehaving sources |

**Never trust a self-declared `operationId` in a webhook body without authenticating and matching it against a registered provider request.** A webhook claiming "operation op_123 succeeded" is not sufficient proof without a trusted binding to the provider, tenant, and attempt.

### Separating "callback received" from "outcome applied"

You may return HTTP 2xx once the callback is **durably persisted** (inbox or authoritative ingress queue) to prevent unnecessary provider retries. Never mark invalid signatures/schemas as valid callbacks. If the database is temporarily unable to persist, return a transient error per provider contract so the provider retries.

A system may persist the callback on ingress and process it asynchronously. In that design, the inbox needs its **own processing states** and retries on failure; `202/200` to the provider must not be equated with "business work succeeded."

## 11. Callback handler pattern with dedup and durable transitions

Suppose a provider sends `BuildSucceeded`. The consumer executes these logical steps:

1. Authenticate webhook, validate schema, extract `source/eventId/providerRequestId`.
2. Look up the registered provider request in the IDP to derive `tenant/operation/step/attempt`.
3. In one transaction, insert into inbox by unique key, lock the step row, or apply compare-and-set.
4. If duplicate, ACK successfully without re-applying the transition.
5. If matching attempt and valid transition, verify needed outcomes, update step/result/audit, and write outbox events for successors.
6. If stale callback, do not apply to the active step; record evidence and trigger reconciliation if side effects may exist.
7. Commit, then ACK. If commit fails, let the provider/broker redeliver per contract.

~~~python
async def receive_build_callback(raw_payload, headers):
    event = verify_signature_and_parse(raw_payload, headers)
    bound = await provider_requests.lookup(
        provider=event.source,
        provider_request_id=event.provider_request_id,
    )
    if bound is None:
        raise UnknownCorrelationError()

    # Tenant/operation/step come from the stored binding,
    # never trust arbitrary operation IDs in the event body.
    async with db.transaction() as tx:
        is_new = await tx.try_insert_inbox(
            consumer="build-callbacks",
            source=event.source,
            event_id=event.event_id,
        )
        if not is_new:
            return "DUPLICATE_ACK"

        step = await tx.lock_step(
            bound.tenant_id, bound.operation_id, bound.step_key
        )

        if step.current_attempt != bound.attempt_id:
            await tx.record_stale_result(step, event, bound)
            await tx.enqueue_reconciliation_if_needed(step, bound)
            return "STALE_RECORDED"

        if step.status == "SUCCEEDED":
            await tx.record_redundant_result(step, event)
            return "ALREADY_SUCCEEDED"

        if step.status != "WAITING_EXTERNAL":
            await tx.record_invalid_transition(step, event)
            return "NOT_APPLIED"

        result = validate_result_reference(event, bound)
        changed = await tx.succeed_step_if_current(
            step, expected_version=step.version, result=result
        )
        if not changed:
            raise RetryTransactionConflict()

        await tx.unlock_successors_if_ready(step.operation_id)
        await tx.write_outbox_for_newly_ready_steps(step.operation_id)

    return "APPLIED_ACK"
~~~

**Pseudocode intentionally simplified.** For callbacks reporting complex side effects, reading the provider to verify may need to happen **before/after the transaction** using an intermediate state rather than holding DB locks across slow HTTP calls. When persisting a callback first and verifying asynchronously, implement a crash-recoverable inbox flow like `RECEIVED → VERIFYING → APPLIED/IGNORED`.

Note that returning early inside `async with` assumes the context manager commits properly; verify actual library behavior in real implementations. Across multi-table updates, enforce proper concurrency control so an inbox insert never commits while the state transition rolls back. Security-invalid callbacks should be rejected by ingress policy, **never inserted into the inbox as verified events**.

## 12. Transitioning state and emitting events via transactional outbox

Avoid "commit job success, then publish next event" as two unlinked actions with no recovery path. Crashing between them leaves successors stuck forever. A **transactional outbox** writes follow-up events in the same transaction as the state transition.

~~~sql
BEGIN;

UPDATE operation_steps
SET status = 'SUCCEEDED',
    result_ref = :result_ref,
    version = version + 1
WHERE operation_id = :operation_id
  AND step_key = :step_key
  AND current_attempt = :attempt_id
  AND status = 'WAITING_EXTERNAL';

-- Only when UPDATE transitions the expected row, unlock steps
-- whose dependencies all succeeded; write StepReady to outbox.
INSERT INTO outbox_events
    (id, aggregate_id, event_type, payload)
VALUES
    (:new_event_id, :operation_id, 'StepReady', :payload);

COMMIT;
~~~

This SQL is a **conceptual sketch**, not copy-paste production code: check updated row counts, compute eligible successors, guard against duplicate outbox rows, and run everything under proper locking/isolation. The outbox relay may publish multiple times, so downstream consumers need inboxes/idempotency.

~~~mermaid
flowchart LR
    P["Producer/API or worker"] --> T["Single DB transaction"]
    T --> S[("Job / step state")]
    T --> O[("Outbox events")]
    O --> R["Outbox relay"]
    R --> Q[("Queue")]
    Q --> C["Consumer"]
    C --> I[("Inbox + conditional state")]
    I --> N["Outbox next event"]
    N --> Q
~~~

Multi-step workflows naturally form loops through this pipeline. The boundary to protect is **semantic exactly-once execution** of transitions and side effects, even when events duplicate or consumers restart.

## 13. Distinguishing fact events, commands, and desired state

Another common design flaw is calling every message an `event`. An IDP should separate:

| Type | Example | Semantics | Duplicate/out-of-order handling |
| --- | --- | --- | --- |
| **Command/intent** | `DeployImageRequested` | Requests an action if permitted | Idempotency key, policy check, version/concurrency |
| **Fact/event** | `DeploymentReadyObserved` | Reports something observed | Never repeat side effect; verify version/source before updating projection |
| **Desired state** | `AppService.spec.image = digestB` | State the system must maintain | Reconciler reads latest desired generation |
| **Result/callback** | `ProvisionSucceeded(requestId)` | Outcome of an external activity | Correlate attempt/resource, verify side effect |
| **Notification** | `EmailNotificationRequested` | Delivery task to users | Delivery key/semantic dedup, prevent duplicate sends per policy |

If an event reports "database was created," a consumer must not interpret it as a command "create a database." If `ServiceChanged` is just a wake-up signal, the consumer should load the latest catalog state instead of overwriting with a stale snapshot from the message.

**Audit events** must record significant facts per contract even when projections only keep the latest version. Never discard important evidence merely because it arrived late.

## 14. Multi-source ordering and causality

Per-aggregate ordering helps, yet does not solve entire cross-system workflows. For instance, deployment may start only after:

- The repository exists with the right owner.
- The build artifact finished and the digest is approved.
- The namespace and quota are `Ready`.
- Current production policy permits deployment.

Events from the Git provider, CI, Kubernetes, and policy engine **share no common sequence**. Instead of chasing a global total order, the IDP should persist durable state per dependency and unlock steps via the DAG.

~~~mermaid
flowchart TD
    R["RepoReady from Git provider"] --> J{"All preconditions met?"}
    B["BuildApproved from CI/policy"] --> J
    N["NamespaceReady from controller"] --> J
    P["Approval still valid"] --> J
    J -->|Not yet| W["Keep Deploy BLOCKED / WAITING"]
    J -->|Met| D["Claim Deploy and recheck policy"]
    D --> X["Apply desired image with version/ownership"]
~~~

`RepoReady` arriving before `NamespaceReady` is not an error: they represent two independent dependencies. What matters is that **Deploy never runs before all preconditions commit successfully**. Unlocking `BLOCKED → READY` must use transactions/conditional updates so two concurrent callbacks cannot unlock twice.

When one event causally depends on another (e.g., `BuildStarted` requires a repo ID), preserve correlation and validate preconditions. Never infer causality from wall-clock timestamps, as clocks drift and networks delay messages.

## 15. Concurrency and stale outcomes overwriting newer deploys

Two developers may request deploying images `A` and `B` closely together on `orders-api/dev`. The older job `A` sometimes finishes after newer job `B`:

~~~text
09:00  operation op-A wants image A; starts rollout
09:01  operation op-B wants image B; policy approves updating desired state
09:02  op-B confirms image B is Ready
09:03  op-A callback reports image A rollout finished
~~~

If `op-A`'s callback sets "current image=A", the portal and service catalog regress. If `op-A`'s worker patches the Deployment after `B` became desired state, even live infrastructure can be overwritten.

Enforce **concurrent change control**:

1. Increment `desiredGeneration`/resource version whenever a new request updates desired state.
2. When a worker applies a side effect, bind to the generation or use compare-and-set/field ownership.
3. Callbacks record **which generation they observed**; never declare the current generation Ready blindly.
4. The controller/reconciler compares desired vs. observed; if `A` finished late while desired is `B`, it converges back to `B` per policy.
5. If the platform chooses to **serialize deploys per environment**, enforce key locks/queues, stale lease handling, and explicit supersede/cancel rules.

Example condition:

~~~yaml
spec:
  image: "registry.example.internal/orders@sha256:<digest-B>"
status:
  observedGeneration: 12
  observedImage: "registry.example.internal/orders@sha256:<digest-B>"
  conditions:
    - type: Ready
      status: "True"
      observedGeneration: 12
~~~

This illustrates a Kubernetes CRD pattern. `Ready=True` for generation 11 does not prove generation 12 succeeded. For native Kubernetes Deployments, check the exact semantics of `status.observedGeneration` and rollout conditions—do not assume all resources behave identically.

## 16. Duplicate event IDs with differing data: anomaly signals

Two callbacks sharing **the same `eventId`** with different payloads indicate a contract violation, spoofing attempt, or misconfiguration. A naive inbox checking only unique IDs silently drops the second one; track **payload digest/source** to flag anomalies.

Similarly, two callbacks for the same `providerRequestId/attemptId` where one reports `SUCCEEDED` and the other reports `FAILED` cannot be resolved by "last arrival wins."

| Case | Safe action |
| --- | --- |
| Same event ID, same payload | ACK duplicate, do not reapply |
| Same event ID, different payload | Emit metric/audit and flag contract violation; do not apply blindly |
| Two different event IDs reporting same status for one attempt | Semantic dedup and conditional state transitions |
| `FAILED` arrives after `SUCCEEDED` on same attempt | Do not downgrade terminal state; inspect provider and conflict reason |
| `SUCCEEDED` arrives after terminal timeout failure | Record evidence, reconcile side effect; follow state-fix/cleanup flow |
| Callback for old generation when newer generation exists | Do not alter active desired state; reconcile observed/desired |
| Unmappable callback without matching provider request | Reject/quarantine and alert as needed; never guess operation |
| Duplicate arrives outside inbox retention window | Rely on versioning/business idempotency or governed replay |

In resource-management systems, a "late callback" is sometimes accurate proof that a resource was provisioned and must be tracked in inventory/billing/cleanup even though the old operation closed. Ignoring it outright creates **orphan resources** and undetected costs.

## 17. Response workflow for gaps or conflicting results

The platform needs a bounded workflow when a consumer cannot determine state on its own.

~~~mermaid
flowchart TD
    E["Event gap or conflict"] --> V["Verify source, tenant, correlation"]
    V --> I{"Can read source of truth?"}
    I -->|Yes| R["Fetch snapshot/observed state + version"]
    R --> C{"Can confirm state transition?"}
    C -->|Yes| A["Apply via conditional update + audit"]
    C -->|No| H["Persist state awaiting reconciliation"]
    I -->|No| H
    H --> B{"Deadline/limit exceeded?"}
    B -->|No| W["Backoff, wait for event or re-query"]
    B -->|Yes| O["NEEDS_PLATFORM_ACTION / quarantine"]
    W --> V
~~~

Notes:

- **Gaps** should track `firstSeenAt`, `lastExpectedSequence`, `highestObservedSequence`, buffered event count, and deadline.
- **Quarantine/DLQ** is not a dumping ground; require an owner, runbook, retention, and re-drive flow.
- Never replay dangerous events (DB creation, resource deletion) as fresh commands without verifying idempotency.
- After fixing code/schemas/permissions, re-drives must evaluate **current policy**, versions, tenants, and prior side effects.
- During prolonged provider outages, throttle polling with backoff/jitter to avoid retry storms.

## 18. Developer experience: status must never jump backward confusingly

Users should never have to understand broker internals. The portal/CLI can expose a unified operation contract:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-access-token>
Idempotency-Key: create-billing-api-20261201
Content-Type: application/json

{"serviceName":"billing-api","template":"http-service","environment":"dev"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_billing_41
Content-Type: application/json

{"operationId":"op_billing_41","status":"RUNNING"}
~~~

Resending the same idempotency key with **the same payload** within scope returns the same operation; reusing the key with a different payload must return a conflict error instead of silently altering intent. Operation reads must enforce tenant/team and per-resource authorization; hard-to-guess IDs are not security.

Example status after receiving a stale callback:

~~~json
{
  "operationId": "op_billing_41",
  "status": "RUNNING",
  "phase": "Waiting for approved deployment",
  "currentStep": "deploy",
  "currentAttempt": "attempt_2",
  "lastProcessedResult": {
    "code": "STALE_RESULT_RECONCILED",
    "message": "A result from an earlier execution attempt was checked; current progress continues.",
    "actionRequired": false
  },
  "links": {
    "self": "/v1/operations/op_billing_41"
  }
}
~~~

This is an illustrative schema; technical attempt details do not always need to be exposed to every user. What matters is that `SUCCEEDED` never regresses to `RUNNING` due to a stale message, and infrastructure outcomes reconcile to the right version. Detailed history can live under **Activity/Audit** with appropriate read permissions.

### Public status semantics

| Status | Meaning for developers |
| --- | --- |
| `QUEUED` | Request durably persisted, waiting for worker |
| `RUNNING` | Executing valid step |
| `VERIFYING` | Verifying external side effects or uncertain outcome |
| `WAITING_EXTERNAL` | Waiting on provider/approval/ready condition; no worker slot held |
| `RETRY_WAIT` | Transient error; platform scheduled retry |
| `NEEDS_PLATFORM_ACTION` | Persistent conflict/gap or needs operator investigation |
| `SUCCEEDED` | Outcome verified for the operation's version/intent |
| `FAILED` | Operation ended with an explainable reason |

Never equate `message processed` with `resource ready`. A `ProvisionSucceeded` callback might only mean the provider accepted the request; require an explicit `Ready` check whenever the portal promises a usable resource.

## 19. Logging, metrics, and alerting

To evaluate duplicate/out-of-order resilience, measure event-stream quality alongside job success rates.

| Metric | Meaning | What to inspect on spike |
| --- | --- | --- |
| `events_consumed_total{source,type}` | Event volume per source | Traffic shifts |
| `event_duplicates_ignored_total{consumer,source}` | Duplicate events blocked | Lost ACKs, relay republishing, webhook retries |
| `event_sequence_gaps_total{source,type}` | Ordering gaps detected | Dropped events, partitioning, producer sequence bugs |
| `event_gap_age_seconds` | Wait duration for missing events | Consumer stuck on permanent gap |
| `stale_results_total{operation_type}` | Callbacks from old attempts/versions | Retry timeouts, races, slow providers |
| `conflicting_results_total{source}` | Conflicting outcomes for same request | Provider contract, corruption, or bug |
| `inbox_transaction_failures_total` | Event + state commit failures | DB availability, locking, schema |
| `outbox_publish_lag_seconds` | Outbox publish delay | Relay/broker bottleneck |
| `reconciliation_required_jobs` | Jobs needing side-effect reconciliation | Orphan resource risk |
| `time_to_service_ready_seconds` | Time until developer receives usable service | End-user impact |

Keep metric labels low-cardinality (`source`, `operation_type`, `error_code`). Never put `eventId`, `jobId`, or user IDs into metric labels; log/trace them with proper access control instead.

Useful log/trace fields include `correlationId`, `source`, `eventId`, `operationId`, `stepKey`, `attemptId`, `aggregateVersion`, `consumerDecision` (`APPLIED`, `DUPLICATE`, `STALE`, `GAP`, `QUARANTINED`), `resourceRef`, and commit timestamp. Never log tokens, raw secrets, or sensitive payload bodies.

**An important product metric:** how many operations developers had to re-run manually simply because the portal showed wrong state or jobs got stuck on duplicates/gaps. Reducing this number can matter far more than shaving a few milliseconds off broker latency.

## 20. Testing failure boundaries and event ordering

A test that "sends one event and asserts the handler returns success" proves nothing about duplicate or race tolerance. Test against durable state and external effects.

| Scenario | Required behavior |
| --- | --- |
| Broker delivers `StepReady` with same event ID twice | One valid transition; inbox/claim blocks duplicate |
| Worker commits state then dies before ACK | Redelivery neither repeats side effect nor regresses state |
| Relay publishes outbox event twice | Consumer deduplicates and downstream stays accurate |
| Two distinct event IDs report `StepSucceeded` for one attempt | Only one completion takes effect; extra callback recorded |
| `BuildSucceeded(seq=12)` arrives before `BuildStarted(seq=11)` | State does not regress from success to running |
| `seq=12` arrives before `11` for mandatory delta | Bounded buffer fetches missing event; never skips silently |
| Two sources emit the same `seq=7` | Not merged into one stream without a global sequencer |
| Callback for attempt 1 arrives after attempt 2 | Does not mutate attempt 2 state; reconciles side effect |
| Old worker with expired lease submits result | Fencing blocks stale DB write |
| Callback with same event ID but different payload | Reports conflict, audits, does not apply blindly |
| Spoofed callback or mismatched provider request | Does not update job; blocked by ingress policy |
| Callback saved to inbox, then process dies before follow-up | Inbox state machine/transaction allows clean recovery |
| Two events complete dependencies simultaneously | Successor unlocks at most once |
| Deploy B Ready before deploy A callback | Desired image B does not regress to A |
| DB creation times out after provider created DB | No second DB created; lookup by owner/resource |
| Event reappears after inbox retention expires | Versioning/business idempotency or replay policy still protects |
| Re-driving DLQ after permissions revoked | Rechecks policy; refuses unauthorized execution |
| Event carries unsupported `schemaVersion` | Quarantined or handled compatibly; never decoded silently wrong |
| Tenant A sends callback targeting operation B | Blocked by correlation/tenant authorization |
| Broker drops message while desired state saved | Reconciliation/resync recovers progress |

### Scenario exercises

**Exercise 1: Redelivery after lost ACK.** A worker receives `CreateRepository`, creates `billing-api`, commits `SUCCEEDED` to the DB, and dies before acking. The broker redelivers the message. What controls are needed?  
**Hint:** Inbox/claim detects the event/step is already done; business key and `ensure_repository` prevent creating a second repo. ACK after confirming durable state.

**Exercise 2: Out-of-order events.** A consumer receives `BuildSucceeded(seq=12)` before `BuildStarted(seq=11)`. Name two acceptable patterns.  
**Hint:** If events are reliably versioned snapshots, apply newer and ignore `seq=11`. If events are mandatory deltas, buffer `seq=12`, fetch `seq=11`, and apply in order; both require bounded gap handling.

**Exercise 3: Late callback after retry.** A callback reports DB creation for `attempt1` succeeded after `attempt2` already claimed the step. May `attempt2` be marked succeeded automatically?  
**Hint:** Not solely from `attempt1`'s callback. Reconcile the resource and owner; `attempt2` completes only via `attempt2`'s own verification and fencing, ensuring no duplicates exist.

**Exercise 4: Two deploys across generations.** Operation A picks image A; B picks image B. B finishes first; then A's result arrives. How do you prevent an unintended rollback?  
**Hint:** Persist desired generation/version and validate which version callbacks belong to; controller/reconciler maintains B while A's callback stays historical audit data.

**Exercise 5: Inbox truncated to "clean up," then replayed.** A provider resends an old callback past retention. What can happen?  
**Hint:** The event may look brand new. Maintain adequate retention, state versioning, business idempotency, and controlled replay procedures—especially for writes.

## 21. IDP implementation checklist

1. **Classify messages:** command, fact, snapshot, delta, desired state, or callback; each has distinct semantics.
2. **Define identifiers:** event ID, operation ID, step, attempt, business key, aggregate/version, and correlation; never overload one ID.
3. **Expect duplicates:** design inboxes and conditional claims; ACK only after committing state.
4. **Guard side effects:** stable operation keys, unique constraints, idempotent activities, or provider reconciliation.
5. **Scope required ordering:** identify aggregates and sequence emitters; never assume timestamps create total order.
6. **Handle gaps with deadlines:** bounded buffers, fetch missing events/snapshots, and escalate unrecoverable gaps.
7. **Block stale callbacks:** correlate provider request/attempt, enforce fencing, and guard state transitions.
8. **Prevent conflicting overwrites:** retain audit/evidence; never use "last event wins" without trusted versions.
9. **Secure ingress:** verify webhooks/signatures, tenant authorization, schema validation, replay windows, and secret hygiene.
10. **Outbox for follow-up events:** state transition and emission intent share one commit boundary.
11. **Reconcile against desired state:** protect long-lived resources when events drop, reorder, or arrive late.
12. **Recovery and re-drive:** define inbox/outbox retention, DLQ ownership, and policy checks on replay.
13. **Clear UX:** portal shows real operation/version, never regresses on old messages, and displays `VERIFYING` when needed.
14. **Observe and test:** track duplicates, gaps, stale results, conflicting results, convergence time; test restarts/races/late callbacks.

## Key takeaways

**Queues and webhooks transport signals; the job store, workflow state, and desired state define what those signals mean.** A reliable IDP does not assume every event arrives once, in order, and on time. It uses an inbox to block duplicate deliveries, idempotency and resource identities to protect side effects, versions/sequences to enforce order, attempts/fencing to reject stale results, and reconciliation to handle effects already applied externally. As a result, golden paths preserve **accurate state, privilege boundaries, recoverability, and predictable UX** even when infrastructure retries, delays, or replays messages.
