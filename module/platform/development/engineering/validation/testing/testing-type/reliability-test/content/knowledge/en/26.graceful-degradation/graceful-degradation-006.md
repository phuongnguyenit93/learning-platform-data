# Read-Only Mode or Deferring Side-Effecting Operations

When a critical dependency degrades, a system does not necessarily have to shut down all functionality. An online store may still allow users to browse the catalog and view order history when the payment provider experiences an outage. However, the system must prevent creating payments or confirming orders in an invalid state. A data service may continue serving queries when the primary database cannot accept writes, but it must make clear how stale the data can be.

Two common mechanisms to maintain safe functionality are **read-only mode** and **deferring side-effecting operations (deferred operations)**. Read-only mode restricts the system to operations that do not mutate business state. Deferred operations accept requests under an explicit contract, persist them durably, and process them later once dependency conditions permit. Both mechanisms can be combined, provided a pending request is never misrepresented as a completed result.

In the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, this is a form of graceful degradation used to keep essential journeys within SLI/SLO bounds when dependencies fail or overload. This lesson explains how to classify operations, design pending states, guarantee idempotency and processing order, and verify recovery with data evidence.

## 1. When to Use Read-Only Mode or Deferred Operations

A system usually has many features with varying dependency levels. When one component fails, shutting down the entire service can cause unnecessary disruption. Yet continuing all operations normally can produce corrupt data, duplicate transactions, or irreconcilable state.

Read-only mode is suitable when:

- The read path remains safe and can be served from healthy data sources or caches within freshness bounds.
- The write path relies on a database, quorum, payment provider, or another service that is not meeting requirements.
- The system needs to prevent state mutations during maintenance, recovery, or consistency investigations.
- It is possible to clearly communicate which features remain operational and how stale read data may be.

Deferred operations are suitable when:

- Requests can be accepted without needing immediate execution.
- The system has durable storage for requests and supports querying status afterward.
- Tasks can be safely reprocessed via idempotency, deduplication, and ordering rules.
- Users or callers understand the request is pending, not yet a final business outcome.
- Queues have defined age limits, capacity limits, priorities, and expiration policies.

Not every operation can be deferred. An operation requiring immediate confirmation, relying on current state, or having a very short business deadline may need to be explicitly rejected. Never accept requests if the system cannot store them durably or cannot guarantee correct processing after recovery.

## 2. Classifying Operations by Effect and Risk

An HTTP method name is not enough to determine whether an operation is safe. A `GET` may inadvertently update a last-seen timestamp, create an audit record, or trigger an action. Conversely, a `POST` command might merely create an async processing request. Classify by actual business effect and contract.

| Operation group | Examples | Behavior when degraded |
|---|---|---|
| Reads that do not mutate business state | Browse catalog, read profile, query status | Can continue if read source meets freshness and access permissions |
| Reads with technical side effects | Update last-access, write audit, populate cache entry | Evaluate separately; disable/defer the write part if tied to failing component |
| Deferrable writes | Submit support ticket, create background task, deferred update requests | Accept only when durably persisted with ID and clear pending status |
| Writes needing immediate outcome | Charge money, reserve time-limited stock, transfer funds, grant immediate access | Reject or return unknown status per contract; never pretend success |
| Operations unsafe to repeat | Send notification without dedup key, issue one-time physical command | Do not auto-retry/defer without duplicate-prevention mechanisms |
| Administrative/emergency operations | Revoke permissions, lock account, halt transactions | Needs separate policy; do not blindly block all commands solely for read-only mode |

For each operation, document: which state mutates, which dependencies are needed, how long it can be deferred, whether it can be cancelled, whether ordering is required, and who is authorized to execute it. Specifically separate "request accepted" from "business effect occurred."

## 3. Designing Read-Only Mode as a Controlled State

Read-only mode should be an explicit state of the service or capability, not flags scattered across code branches. A simple model:

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> ReadOnly: dependency/write path degraded
    ReadOnly --> RecoveryCheck: dependency reports healthy
    RecoveryCheck --> ReadOnly: validation fails
    RecoveryCheck --> Normal: write path and invariants verified
    Normal --> Maintenance: planned operation
    Maintenance --> RecoveryCheck: maintenance complete
```

States to define:

- **Normal:** read and write operations are permitted per normal policy.
- **ReadOnly:** only read capabilities are permitted; all write paths must be blocked at an authoritative enforcement point.
- **RecoveryCheck:** the dependency signals health, yet the system still verifies quorum, replication, queues, write permissions, and consistency.
- **Maintenance:** intentional maintenance state; scope and expected duration are disclosed.

Do not return to `Normal` solely because a health endpoint returns OK. `RecoveryCheck` must verify the dependency can handle load, data is sufficiently fresh, replicas have converged, and the write path is safe. If verification fails, return to `ReadOnly` and preserve evidence.

### Placing Enforcement at Authoritative Boundaries

Hiding the "Save" button in the UI does not make the system read-only. Other callers can still invoke APIs directly, workers can continue processing messages, or internal services can write via other paths.

Enforcement must sit at authoritative state boundaries: API/service policy, command handlers, transaction boundaries, database permissions, or workflow engines as appropriate. Multiple layers can provide defense in depth, backed by one consistent policy source. Every write path must check degraded state right before commit to avoid races between request intake and transitioning into `ReadOnly`.

If read-only mode is triggered by a specific dependency, scope it by capability. For instance, a payment outage does not necessarily require disabling catalog reads. Conversely, if the primary database loses quorum, multiple write features may be blocked together. Mode scope should reflect the dependency graph and actual blast radius.

## 4. Reading Data When the Primary Source Degrades

Read-only does not mean all read results are accurate or fresh. When reading from replicas, caches, or snapshots, the system must define freshness and consistency limits.

Before continuing to serve reads, determine:

- Is the read source still available and complete enough for that journey?
- What is the current replica lag or cache age?
- Does the journey require read-after-write or linearizable reads?
- Could stale data cause wrong business decisions?
- Can timestamps/versions be attached to results so callers know freshness?
- When exceeding the freshness threshold, should the system return a temporary error or data labeled stale per contract?

For example, the catalog may tolerate data a few minutes old, whereas account balances or payment statuses may not be served from lagging replicas without explicit notice. Choosing fallbacks must be driven by business semantics, not merely whether the read endpoint responds.

Do not use stale cache for permission, balance, or inventory checks if staleness can create unsafe behavior. Informational queries may continue, provided "current verified data" is distinguished from "latest snapshot."

## 5. Deferred Operations: Accepting Without Executing Immediately

Deferred operations decouple when a caller submits a request from when the system executes the business effect. Upon accepting a request, the system must store a durable record sufficient for later processing.

A deferred command typically needs:

- `operation_id`: stable identifier for caller lookup.
- `idempotency_key`: key preventing duplicate effects on caller resubmission.
- `operation_type` and validated/normalized payload.
- Requesting principal, tenant, permission scope, and correlation ID.
- `created_at`, `expires_at`, or business deadline.
- Current state and state transition history.
- Attempt count, last attempt timestamp, and safely disclosable error details.
- Execution conditions, ordering, or dependencies across operations.

Only confirm acceptance after the request is durably stored under committed durability guarantees. If the queue or outbox write fails, return an appropriate error; never return a fake `pending` status when the request could be lost.

States can include:

| State | Meaning |
|---|---|
| `PENDING` | Durably persisted, waiting for execution conditions |
| `PROCESSING` | Worker claimed and currently executing |
| `SUCCEEDED` | Business effect completed and verified |
| `RETRY_WAIT` | Attempt failed, waiting for retry per policy |
| `FAILED` | Cannot complete per policy; requires notification or follow-up |
| `EXPIRED` | Passed deadline, will no longer execute |
| `CANCELLED` | Validly cancelled before irreversible side effects occurred |
| `REQUIRES_REVIEW` | Requires reconciliation or manual decision due to unknown outcome |

Never use `SUCCEEDED` when the command was merely written to a queue. If the API returns HTTP 202, the response should include the operation ID and status lookup path; callers must understand this is accepted/pending, not completed.

## 6. Idempotency, Deduplication, and Handling Unknown Outcomes

A worker can execute a task yet lose connectivity before recording the outcome. The queue redelivers the message; another worker claims the same operation. This is normal behavior in distributed systems.

To prevent duplicate effects:

- Use a stable idempotency key for the same business intent.
- Persist execution results alongside the key within a transaction or equivalent guarantee.
- When receiving an already completed command again, return the prior result instead of re-executing side effects.
- Enforce unique constraints or deduplication stores for operation IDs/event IDs.
- Define key retention long enough to cover retry windows and delayed processing.
- For external providers, forward idempotency keys if supported by their API and establish status lookup workflows when responses are ambiguous.

Idempotency does not automatically make any arbitrary operation safe. Define key scoping, handling of differing payloads sharing a key, retention duration, and transaction boundaries. If an external provider lacks idempotency support and the response is lost after sending a command, the system may need to transition to `REQUIRES_REVIEW` for reconciliation before resending.

## 7. Ordering, Expiration, and Queue Policies

Not all deferred operations can execute in arbitrary order. For example, "cancel order" must not run before "create order" if both commands belong to the same aggregate and cancellation depends on the created order state. State-transition requests may require sequences or optimistic concurrency checks.

Policies to define:

- **Ordering:** global FIFO, per tenant, per entity/aggregate, or unordered?
- **Expiration:** are expired commands skipped, transitioned to `EXPIRED`, or do users need to resubmit?
- **Retry:** which transient errors are retried, with what backoff/jitter and maximum attempts?
- **Dead-letter:** where do unprocessable commands go, who owns them, and how are they replayed?
- **Capacity:** queue limits by item count, size, tenant, and backlog age.
- **Priority:** are urgent operations prioritized without starving other groups?
- **Cancellation:** up to what point can callers cancel; does cancelling after an external side effect require compensation?
- **Authorization:** are permissions checked at intake and re-checked at execution?

Access permissions can change while a command waits. Therefore, define policy: are permissions snapshotted at acceptance or re-verified at execution? For sensitive actions, re-verifying identity, permissions, account status, and business conditions before commit is usually necessary.

## 8. API Contracts and Caller Communication

Callers need to know the exact mode the system is in and what happened to their request. An API contract can specify:

- Read-only endpoints continue returning results per freshness policy.
- Disallowed commands return clear errors such as service unavailable or conflict per contract.
- Queued commands return `202 Accepted`, `operation_id`, `PENDING` status, and a status lookup URL.
- Status APIs return `PENDING`, `PROCESSING`, `SUCCEEDED`, `FAILED`, `EXPIRED`, or `REQUIRES_REVIEW` with timestamps.
- Responses may include `Retry-After` when callers should wait before trying again.

Illustrative response example:

```json
{
  "operation_id": "op-8f21",
  "status": "PENDING",
  "accepted_at": "2026-12-10T04:15:00Z",
  "expires_at": "2026-12-10T04:45:00Z",
  "status_url": "/operations/op-8f21",
  "message": "Request has been saved and will be processed once the dependent service is available."
}
```

Messages must reflect actual state. Never display "Paid," "Order placed," or "Updated" if only the command was persisted. Callers must also avoid auto-retrying a new command with a fresh idempotency key without first checking the old operation.

## 9. Recovery and Controlled Replay

When dependencies return, do not release the entire deferred queue at once. Replay can create sudden load spikes, overloading the newly recovered dependency and triggering another degradation cycle.

A controlled recovery process:

1. Verify dependency health across multiple signals, not a single health check.
2. Check quorum, replication lag, schema/version, and access permissions.
3. Keep read-only/degraded mode active until the write path is proven safe.
4. Run a small set of test commands or a canary to verify.
5. Open replay under batch/rate limits while monitoring error rates, latency, queue age, and resources.
6. Enforce idempotency/deduplication during reprocessing; preserve per-aggregate ordering.
7. Gradually increase replay rate if the dependency stays stable and headroom remains.
8. Reconcile outcomes, handle dead-letter/`REQUIRES_REVIEW` items, and communicate final statuses.
9. Transition to `Normal` when SLIs/SLOs, queues, data, and invariants meet criteria.

If the dependency degrades again, pause or throttle replay per policy, return the capability to degraded state, and keep unprocessed operations intact. Never wipe queues just to make dashboards look clean.

## 10. SLIs/SLOs for Read-Only and Deferred Operations

When a system enters degraded mode, a single aggregate SLO can hide that reads are healthy while commands stall indefinitely. Measure per capability and state.

| Group | Suggested metrics | Question |
|---|---|---|
| Read path | Read success rate, p95/p99, cache/replica age | Are reads still responsive and sufficiently fresh? |
| Write protection | Blocked write count, policy enforcement failures | Did any write slip past read-only mode? |
| Acceptance | Accepted command count, durable enqueue success rate | Are pending requests durably persisted? |
| Queue health | Queue depth, oldest operation age, enqueue/dequeue rate | Is backlog growing and are items expiring? |
| Processing | Completion rate, retry count, failure rate, processing latency | Do commands complete accurately and under control? |
| Correctness | Duplicate side effects, reconciliation mismatches, expired commands executed | Were there duplicate effects or expired executions? |
| Recovery | Time to read restore, write restore, queue drain, and data reconciliation | How quickly does each capability recover? |

Define SLI denominators and windows clearly. For example, durable enqueue success rate counts only valid commands accepted by the system; exclude validation rejections. Queue age should track oldest operation age and percentiles, not just queue depth. A small queue can still hold a critical request waiting far too long.

Do not set an SLO of "100% of deferred operations eventually succeed" if items can expire, be cancelled, or become invalid. Measure completion by outcome category and separate dependency failures, business expirations, permission denials, and data errors.

## 11. Designing Reliability Tests for Read-Only and Deferred Mode

A test can start from a hypothesis: "When the payment dependency is unavailable, the system continues serving catalog reads within SLO; payment commands are not executed; requests are durably accepted into a queue with `PENDING` status; upon dependency recovery, replay produces no duplicate payments and completes within defined limits."

Execution steps:

1. **Select journey:** identify read capabilities, write capabilities, and relevant dependencies.
2. **Record baseline:** measure read/write SLIs, queues, latency, transaction counts, and data state.
3. **Inject fault:** make the dependency unavailable or lose quorum in a controlled scenario.
4. **Verify read-only:** call APIs directly and via other callers; verify all write paths are blocked per policy.
5. **Verify deferred:** send valid commands; verify durable enqueue, operation ID, `PENDING`, and status queries.
6. **Verify boundaries:** full queue, expired commands, revoked permissions, invalid payloads, and caller resending the same idempotency key.
7. **Recover:** restore the dependency; verify `RecoveryCheck`, canary, replay rate, and queue drain.
8. **Reconcile:** verify business effects occurred exactly once, ordering held, expired commands did not execute, and data is consistent.
9. **Conclude:** compare SLIs/SLOs, RTO/RPO, and invariants against defined criteria.

Key scenarios:

| Scenario | Expected outcome |
|---|---|
| Write dependency lost while read replica stays healthy | Reads continue within freshness limits; writes blocked or deferred per policy |
| Queue cannot persist durably | No fake accepted/pending returned; caller receives clear error |
| Caller resends with same idempotency key | Only one operation created; response references the same operation ID |
| Worker crashes after external side effect occurred | Replay creates no second effect; status is reconciled |
| Dependency recovers with large queue backlog | Replay is rate-limited; read/write SLIs are not degraded further by the queue |
| Command expires while waiting | Transitions to `EXPIRED`; no side effects executed past deadline |
| User permissions revoked while command is pending | Policy revalidation applied before execution |
| One aggregate has multiple order-dependent commands | Commands execute in sequence; business order is not inverted |

## 12. Practical Example: Payment Provider Degradation

Suppose an online store uses a payment provider to collect charges. When the provider times out, the catalog and order history remain readable, yet payments cannot confirm outcomes immediately.

**Degraded mode:**

- Allow catalog and order history reads from sources meeting the freshness policy.
- Block unsafe or non-idempotent write operations.
- If business rules allow, accept payment requests as pending only after durably saving the command and returning an operation ID.
- Do not create `PAID` or `ORDER_CONFIRMED` states when the provider has not confirmed.
- Provide a status lookup endpoint and clearly state the request is awaiting processing.

**When the provider recovers:**

- Verify endpoints, credentials, quotas, and processing capability before starting replay.
- Replay under rate limits, retaining idempotency keys and checking transaction status before resending if prior outcome was unknown.
- Reconcile internal operations against provider transaction IDs.
- Transition an operation to `SUCCEEDED` only with proof payment completed per contract.
- Mark `FAILED`, `EXPIRED`, or `REQUIRES_REVIEW` when safe completion is impossible.

If the caller saw a timeout yet the provider had already charged, resending with a new key can create a second charge. Here, query the provider or reconcile before retrying. Returning `pending` is only safe when the system can preserve and track that state.

## 13. Policy and Workflow Template

The YAML sample below illustrates a per-capability policy. Values must be tailored to real business contracts and architecture.

```yaml
graceful_degradation:
  mode: read_only_with_deferred_commands
  trigger:
    dependency: payment-provider
    condition: unavailable_or_unhealthy
  capabilities:
    catalog_read:
      action: allow
      max_data_age: approved_freshness_limit
    order_history_read:
      action: allow
      consistency: approved_read_policy
    payment_command:
      action: defer
      durable_acceptance_required: true
      idempotency_required: true
      expires_after: approved_business_window
      status_states:
        - PENDING
        - PROCESSING
        - SUCCEEDED
        - FAILED
        - EXPIRED
        - REQUIRES_REVIEW
  replay:
    canary_required: true
    max_rate: approved_replay_rate
    preserve_order_by: order_id
    stop_on:
      - dependency_degraded
      - duplicate_side_effect_detected
      - reconciliation_mismatch
  recovery_exit:
    require_dependency_healthy: true
    require_queue_within_limit: true
    require_data_reconciliation: true
    require_sli_within_slo: true
```

## 14. Criteria for PASS, FAIL, and INCONCLUSIVE

**PASS** when:

- Read-only policy blocks all write paths in scope and permits approved read capabilities.
- Read data stays within defined freshness/consistency limits.
- Deferred commands are confirmed only after durable storage; callers receive clear pending status.
- Idempotency, ordering, expiration, authorization, and retry policies work properly.
- Upon dependency recovery, replay is bounded and causes no secondary overload.
- No duplicate, lost, or post-expiration side effects occur; reconciliation passes.
- SLIs/SLOs and recovery targets pass within the confirmation window.

**FAIL** when any violation is verified: a write slips past read-only, pending is falsely reported as success, an accepted command is lost, duplicate business effects occur, an expired command executes, permissions go unchecked, or replay degrades the dependency again.

**INCONCLUSIVE** when durable enqueue cannot be verified, an authoritative source is missing to reconcile external side effects, load/telemetry is invalid, or the environment fails to accurately reproduce the dependency fault; and no other mandatory failure was verified.

Good metrics cannot compensate for violated data invariants. If a payment was charged twice with reconciliation proof, the result is `FAIL` even if read SLOs passed.

## 15. Common Mistakes

- **Only hiding write buttons in the UI.** APIs, workers, or internal services can still write via other routes.
- **Assuming every read is safe.** Reads may return stale data or trigger technical side effects.
- **Reporting success right on enqueue.** Callers assume the command finished and may take wrong next steps.
- **Accepting commands when the queue is non-durable.** Requests can be lost after the API returned accepted.
- **Retrying with a new idempotency key.** Can create duplicate operations or transactions.
- **Replaying the entire backlog at once.** Newly recovered dependencies can overload again.
- **Skipping re-checks on permissions and business state.** Commands may no longer be valid when executed late.
- **Omitting expiration.** Old tasks may run after business conditions or windows closed.
- **Ignoring ordering and deduplication.** Commands on the same entity may run out of order or duplicate effects.
- **Exiting read-only based solely on health checks.** Write paths, replication, and data may not yet be safe.

Read-only mode and deferred operations help systems preserve safe functionality when dependencies degrade. Read-only protects state from unverifiable mutations; deferred operations hold requests for later processing when backed by durability, idempotency, expiration, and transparent status. During recovery, the system must reopen capabilities gradually based on evidence, controlled replay, and business-effect reconciliation. This approach preserves essential user experience without sacrificing data correctness or producing false success.
