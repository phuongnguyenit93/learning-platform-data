# Testing Retries, Concurrency, and Recovery of Interrupted Work

## Learning Objectives

After this lesson, you can:

1. Explain why requests, messages, and provider operations can be submitted or executed multiple times, even when a client sends only once.
2. Distinguish retries, redeliveries, duplicate submissions, replays, and concurrent executions; identify side-effect risks in each situation.
3. Design idempotency contracts for self-service APIs and provisioning workflows, including key scopes, request fingerprints, response replay, retention, and conflict behavior.
4. Test optimistic concurrency, compare-and-swap, database constraints, atomic quota reservations, leases, and fencing tokens to prevent race conditions.
5. Verify durable workflows can resume after worker crashes, pod restarts, queue redeliveries, network timeouts, or lost provider responses.
6. Design retry policies with error classification, exponential backoff, jitter, deadlines, retry budgets, and circuit breakers; prevent retry storms and duplicate resources.
7. Test outbox/inbox patterns, message acknowledgments, deduplication, ordering, poison messages, and dead-letter queues.
8. Handle partial failures using sagas, compensating actions, and reconciliation; preserve operation/resource ownership and cleanup obligations across restarts.
9. Build deterministic concurrency tests, fault-injection scenarios, and bounded chaos experiments for an IDP.
10. Integrate reliability tests into CI/CD and monitor duplicate side effects, retry amplification, conflict rates, recovery times, and orphaned resources.

## 1. Context: One Request Can Create Two Resources

A developer clicks "Create workspace" once. The portal sends a request to the self-service API, but the response times out on the return path. Unsure whether the request was processed, the developer clicks again. The API receives two requests, and two workers provision two workspaces. One workspace is recorded in the catalog, while the other is forgotten yet continues incurring charges.

Similar situations:
- A gateway retries a `POST` after the upstream already committed, before the response returned.
- A queue redelivers a message because the worker finished processing but died before acknowledging.
- A worker restarts after the provider created a database but before persisting the provider resource ID.
- Two workers pick up the same operation because the visibility timeout is shorter than execution duration.
- Two developers simultaneously request the same service name in the same namespace.
- Two requests concurrently read remaining quota of one slot and both provision resources.
- An older event arrives after a newer event and overwrites current state.
- The provider SDK automatically retries requests while the adapter also runs its own retry loop.
- A scheduler re-runs a job whose lease expired while the old worker is still alive and performing side effects.
- Delete and update run concurrently, causing a resource to be recreated after deletion.
- Retrying non-idempotent operations such as allocating an IP, creating a secret version, or sending notifications.
- Compensation runs twice and accidentally deletes a resource already claimed by a new operation.
- An operation is cancelled, yet a late `READY` event causes the portal to show success.
- A database transaction commits, yet the outbox event is not published due to a process crash.
- A worker publishes an event, yet the transaction storing the inbox/deduplication record has not committed, causing the message to be reprocessed.

These situations are normal in distributed systems. A network timeout does not tell you whether the server executed the work. Message queues typically guarantee at-least-once delivery, not that a handler runs strictly once. Workers can crash at any boundary between two side effects. Retries are necessary to improve completion rates, yet retries without idempotency and concurrency control turn transient faults into duplicate resources, quota leaks, or data corruption.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, self-service APIs and orchestrators manage long-running workflows: creating repositories, workspaces, databases, network bindings, secret references, deployments, and catalog entries. These workflows span multiple providers and asynchronous steps. Therefore, reliability testing must prove that retries, concurrent execution, and recovery from interruptions do not corrupt the final outcome.

> **Principle:** you cannot assume a request executes only once. Design so the same logical operation can be safely retried, coordinated under controlled concurrency, and recovered from durable state.

## 2. Distinguishing Retries, Redeliveries, Duplicates, and Replays

These phenomena are often lumped together as "retries," yet their causes and testing strategies differ.

| Phenomenon | Source | Example | What to Verify |
|---|---|---|---|
| Client retry | Client/gateway resends | `POST` timeout, browser resubmit | Idempotency key and response consistency |
| SDK retry | SDK resends request | HTTP `503`, connection reset | Total retry budget and side effects |
| Queue redelivery | Broker redelivers message | Worker fails to ACK in time | Inbox/deduplication and handler idempotency |
| Duplicate submission | User resends logical request | Double-click or refresh | Request fingerprint and conflicts |
| Event replay | Historical event replay | Rebuilding consumer state | Event versions, ordering, and side effects |
| Concurrent execution | Multiple workers process together | Lease expires while old worker runs | Fencing tokens/atomic claims |
| Scheduled rerun | Scheduler re-runs job | Timed-out job retried | Job identity and checkpoints |
| Provider retry | Provider/SDK re-executes operation | Retrying create after lost response | Provider idempotency or reconciliation |

### 2.1. A Timeout Does Not Prove an Operation Failed

A request may never have reached the server; may have arrived without starting; may be in progress; may have committed to the database; may have called a provider and created a resource; may have finished with its response lost; or may have sent a response the client never received.

Clients typically observe only a timeout. You cannot infer side-effect state from a timeout. You need operation IDs, idempotency keys, and status endpoints so clients can query outcomes.

### 2.2. At-Least-Once Is the Practical Assumption

Queues and retry mechanisms generally prioritize never losing messages. Any message can be delivered multiple times. Design handlers for at-least-once delivery:
- Each message carries a message/event ID.
- Consumers durably record processed items.
- Side effects use idempotency keys.
- Duplicate deliveries return equivalent outcomes.
- Event ordering is enforced per aggregate/version.
- Poison messages are quarantined rather than retried endlessly.

Never claim end-to-end exactly-once semantics just because a broker offers a narrow exactly-once feature. Databases, queues, provider APIs, and networks rarely share one atomic transaction.

## 3. Logical Operations and Idempotency Contracts

### 3.1. What Is Idempotency?

An idempotent operation can be executed multiple times with the same logical intent while leaving the final state equivalent to executing it once.

Examples:
- "Set desired replicas = 3" can be idempotent.
- "Increase replicas by 1" is not idempotent if resent.
- "Ensure workspace named X exists" can be idempotent if scope and ownership are defined.
- "Create a new workspace" is not idempotent if each call allocates a new ID.

Idempotency does not require byte-for-byte identical responses every time. It means a logical operation creates no extra side effects beyond the contract; the API should return the same operation reference or a consistent representation.

### 3.2. Idempotency Keys

Clients generate a unique key per logical request and keep the same key across all retries. The server stores a mapping among the key, principal/scope, request fingerprint, and operation outcome.

Example header:

~~~http
POST /api/workspaces
Idempotency-Key: 7f1d9c2a-6b4e-4f45-a9c4-9e2f0f1a1234
Content-Type: application/json
~~~

This key is illustrative. In production, clients must generate sufficiently random keys and never reuse them for different intents.

### 3.3. Key Scope

Idempotency keys should be scoped by tenant/organization, principal or authorized client, operation/endpoint, resource type or logical aggregate, and retention period.

If a key is globally unique without binding to principal/scope, another caller might guess or reuse a key to retrieve someone else's operation result. If the scope is too broad, an accidentally reused key on a different endpoint can collide.

### 3.4. Request Fingerprints

Store a hash of the normalized request payload and attributes affecting semantics:
- Component/service reference.
- Resolved owner/team.
- Template/profile version.
- Environment/region.
- Resource options.
- Desired configuration.
- API contract version.

Never put raw secret values into fingerprints or logs. You may fingerprint a secret reference/version ID or an allowed immutable marker.

Same key and same fingerprint: return the existing operation/result. Same key with different payload: return a conflict—never silently treat it as a new request or mutate the original payload.

### 3.5. Idempotency State Machine

| Key State | Incoming Request | Expected Behavior |
|---|---|---|
| Non-existent | New key | Atomically claim key and create operation |
| `IN_PROGRESS` | Same key/payload | Return operation ID and current state |
| `COMPLETED` | Same key/payload | Return stored result or resource reference |
| `FAILED_RETRYABLE` | Same key/payload | Resume/reconcile per contract |
| `FAILED_FINAL` | Same key/payload | Return final error result |
| Any | Same key, different payload | Conflict |
| Expired | Key past retention | Handle per retention contract; avoid dangerous reuse |

Do not purge idempotency records prematurely while provider operations are still running or resources remain alive. Retention must exceed any possible retry/replay window and match the business lifecycle.

### 3.6. Atomic Claims

Two requests with the same key can arrive simultaneously. Creating the idempotency record and operation must enforce an atomic uniqueness guarantee—such as a unique constraint on scope, endpoint, and key. Never implement "SELECT first, if absent then INSERT" without transactions/constraints, as both requests may observe absence simultaneously.

## 4. API Behavior on Repeated Requests

### 4.1. Response Contract

An asynchronous API may return:
- First request: `202 Accepted`, operation ID, and status URL.
- Retry with same key while running: same operation ID and current state.
- Retry with same key once complete: same logical result/resource reference.
- Same key with different payload: `409 Conflict`.
- Missing key when required by policy: `400 Bad Request`.
- Expired key: documented behavior; never silently create a new resource if prior side effects might persist.

### 4.2. Response Replay

Store the response envelope or enough data to reconstruct a consistent response:
- HTTP status/operation state.
- Operation ID.
- Resource reference.
- Created timestamp.
- Result version.
- Error category on terminal failure.

You do not need to replay sensitive headers or transient tracing headers verbatim. Status URLs must verify authorization on every access; an idempotency key is not a bearer credential.

### 4.3. Double-Clicks and Browser Refreshes

UI test:
1. Developer clicks Create twice rapidly.
2. Browser sends the same logical idempotency key.
3. UI displays a single operation.
4. Reload the page.
5. UI queries the existing operation.
6. No second resource exists in provider inventory.

If the user alters inputs and clicks Create again, that is a new intent; the UI must generate a new key. Never reuse an old key with a modified payload.

### 4.4. Multi-Layer Idempotency

An API idempotency key does not automatically protect downstream provider side effects. The orchestrator, adapters, and provider calls must preserve stable logical step keys:
- API operation key.
- Workflow step ID.
- Provider request idempotency token if supported.
- Deterministic resource reference/metadata.
- Reconciliation lookup if the provider lacks key support.

Each layer needs an explicit contract to avoid generating fresh keys on each retry.

## 5. Designing Idempotency for Provisioning Workflows

### 5.1. Operation ID and Step IDs

One logical operation may contain multiple steps:
- `op-123`: create workspace.
- `step-network`: create network binding.
- `step-db`: create database.
- `step-compute`: create compute.
- `step-secret`: create secret binding.
- `step-ready`: run readiness check.

Each step tracks a stable step ID, input fingerprint, attempt number, state, provider operation/resource IDs, last error category, retry deadline, output reference, and compensation status.

Retrying a step preserves the same logical step identity. Attempt IDs may increment, but step IDs and idempotency semantics must stay constant.

### 5.2. Durable State Before Side Effects

Before calling a provider:
1. Persist operation/step intent.
2. Persist idempotency key and input fingerprint.
3. Atomically claim step ownership/lease.
4. Call the provider.
5. Persist provider response/resource ID.
6. Update step state.

Crashes can still occur between steps 4 and 5. Thus durable intent alone is insufficient; provider idempotency or reconciliation is required to discover already-executed side effects.

### 5.3. Providers Without Idempotency Key Support

Some provider create APIs do not accept client tokens. You can use:
- Deterministic resource names within scope.
- Unique tags/labels carrying the operation reference.
- Search/describe queries by metadata.
- Provider request/operation IDs if returned.
- Reconciliation before retrying.
- Locks/leases keyed by resource identity.
- Manual review if side effects remain indeterminate.

Do not treat unique resource names as an absolute guarantee if the provider is eventually consistent or allows renaming/reuse. Test behavior inside the consistency window.

### 5.4. Exactly-Once Is Not a Realistic Promise

You can achieve effectively-once side effects within a bounded scope via idempotency, atomic state, deduplication, and reconciliation. However, when databases, queues, and cloud providers do not share a single transaction, you cannot assume system-wide exactly-once execution. Define realistic guarantees per boundary.

## 6. Retry Policies: Retry Only Recoverable Failures

### 6.1. Error Classification

| Error Type | Example | Retry? |
|---|---|---|
| Validation | Invalid input, missing profile | No |
| Authorization | `401`/`403`, policy deny | No; requires fixing permissions |
| Conflict | Resource name taken, version mismatch | Reconcile or caller fixes |
| Quota | Quota exhausted | Do not retry immediately; wait for quota/capacity |
| Rate limit | `429`, throttled | Yes, bounded backoff |
| Transient provider | `502`/`503`, temporary unavailability | Yes |
| Network reset/timeout | Unclear side effect | Reconcile/verify idempotency first |
| Credential expired | Token expired | Refresh per policy then bounded retry |
| Permanent provider error | Unsupported region/engine | No |
| Unknown | Unclassified error | Do not retry endlessly; triage |

### 6.2. Exponential Backoff and Jitter

Base delay grows with attempt count, then jitter spreads retries so multiple workers do not retry at the exact same instant.

~~~text
baseDelay = min(maxDelay, initialDelay * 2^attempt)
sleep = random(0, baseDelay)
~~~

Variants include full jitter, equal jitter, and decorrelated jitter. Pick one consistent algorithm and test boundaries. Respect `Retry-After` when providers send it; never exceed total deadlines.

### 6.3. Retry Budgets

Bound max attempts per step, max total elapsed time, max concurrent retries, retry budgets per provider/account, per-operation deadlines, per-request deadlines, and overall workflow deadlines.

Retries should not stretch indefinitely while holding quotas or resource leases forever. Once the budget is exhausted, move the operation to an investigable/reconcilable state rather than continuing background retries.

### 6.4. Avoid Nested Retries

An SDK might retry 3 times, the adapter 4 times, and the orchestrator step 3 times. Total provider calls multiply rapidly. Enforce a combined retry budget or track attempts explicitly across layers. Test SDK defaults together with adapter retries.

### 6.5. Retry Only Idempotent or Reconciled Operations

For creates:
- Reuse the same idempotency key if supported by the provider.
- Otherwise, query operation/resource metadata before resending.
- If status is unknown, route to reconciliation.
- Never issue a new request with a fresh key simply due to a timeout.

For deletes:
- A second delete should return deleted/not-found per contract.
- Distinguish not-found due to eventual consistency from an actually deleted resource.
- Never retry deletes using wildcards.

## 7. Testing Concurrent Requests and Race Conditions

### 7.1. Common Race Conditions

- Two creates with the same idempotency key.
- Two creates with different keys but the same unique resource name.
- Two quota reservations competing for the last slot.
- Concurrent update and delete.
- Two workers claiming the same queued operation.
- Worker lease expires while the old worker continues running.
- Concurrent approval and cancellation.
- Two controllers reconciling the same resource.
- Catalog sync and provisioning updating the same entity.
- Secret rotation and workload fetch overlapping.

### 7.2. Concurrency Tests Must Synchronize Timing

Do not just spin up two threads and hope a race happens. Use barriers/latches/test hooks so both requests hit the critical point simultaneously:
1. Both read initial state.
2. Both wait at a barrier.
3. Both execute claim/reservation/update simultaneously.
4. Assert invariants upon completion.

Repeat across multiple seeds to expose interleavings; save seeds and event traces on failures.

### 7.3. Atomic Uniqueness

If a service name must be unique per team/namespace, enforce it via unique constraints or atomic create-if-absent. UI pre-checks improve UX; they do not stop races.

Test two requests with the same name:
- One succeeds.
- The other receives a conflict or returns the same logical operation per contract.
- Only one provider resource exists.
- Zero reservation leaks occur.

### 7.4. Quota Reservation Races

Suppose one database slot remains in quota and two requests arrive together:
- Atomic reservation lets only one request hold the slot.
- The other is queued or rejected per policy.
- Failed provisioning releases the reservation.
- Worker crashes rely on reservation expiry/reconciliation.
- Retries with the same key do not reserve an extra slot.

Verify total resource usage never exceeds quota across any interleaving.

### 7.5. Update/Delete Races

Define state transitions and revisions:
- Delete begins while update is running.
- Update arrives after delete.
- Delete is retried.
- Provider `READY` event arrives after `DELETE`.
- Reconciler observes a stale resource.

New operations must check resource revision/state and never resurrect a terminal resource. When update and delete race, one wins per concurrency contract; the other receives a conflict or serializes cleanly.

## 8. Optimistic Concurrency, Compare-and-Swap, and Versioning

### 8.1. Optimistic Locking

Resource records carry a version/revision. Clients update against the version they read:
- If the version still matches: commit and increment version.
- If the version changed: return conflict/precondition failed.
- Never overwrite newer changes.

HTTP can use `ETag`/`If-Match`. Databases can use conditional `UPDATE ... WHERE version = expected_version`.

### 8.2. Testing Stale Updates

1. Workers A and B both read version 7.
2. A updates to version 8.
3. B submits an update based on version 7.
4. B must receive a conflict.
5. State must not regress to older values.
6. B re-reads and merges/retries per business rules.

### 8.3. Compare-and-Swap

CAS guards state claims:
- Transition `QUEUED` → `RUNNING` only if current state is still `QUEUED` and revision matches.
- Complete an operation only if the worker lease/fencing token remains valid.
- Release a reservation only if reservation owner/version matches.

Test multiple workers racing on CAS; only one claim succeeds. Others must back off or re-read state.

### 8.4. Monotonic Versions

Use monotonically increasing revisions/sequences to discard stale events. If event revision 12 arrives after revision 13, consumers must not overwrite state with revision 12. Test duplicates, out-of-order events, and sequence gaps.

## 9. Distributed Locks, Leases, and Fencing Tokens

### 9.1. When Are Locks Needed?

Locks can protect critical sections or resource identities from concurrent mutations. However, locks alone do not guarantee correctness if leases expire while old workers still run, network partitions hide lease loss from workers, the lock service is unavailable, locks are held too long, workers restart and lose context, or two systems use different lock keys for the same resource.

Prefer database constraints, CAS, and atomic operations whenever sufficient. Use distributed locks when serializing multi-process workflows, paired with fencing.

### 9.2. Leases Instead of Permanent Locks

Leases have an owner, expiry, and renewal. If a worker stops renewing, the lease expires and another worker can take over. Because the old worker may still be running, fencing tokens are required.

### 9.3. Fencing Tokens

Every lease grant issues a monotonically increasing token. Downstream resources/stores accept operations only with tokens newer than the highest seen so far.

Example:
- Worker A receives token 41.
- A pauses too long; its lease expires.
- Worker B receives token 42 and updates state.
- A wakes up and sends an update with token 41.
- Storage rejects the stale update.

Test a stale worker continuing past lease expiration; lock TTLs without fencing still allow split-brain corruption.

### 9.4. Lease Renewal and Clocks

Do not rely solely on worker wall clocks. The lease service is the source of truth; enforce server-side expiry and safety margins. Test clock skew, renewal timeouts, network partitions, and process pauses.

## 10. Queue Redelivery, Message Deduplication, and Ordering

### 10.1. Acknowledge at the Right Time

ACKing before durable side effects risks losing messages on worker crashes. ACKing after side effects risks redeliveries if the worker crashes between the side effect and the ACK. Therefore handlers must be idempotent and record completion durably.

### 10.2. Inbox/Deduplication Pattern

Consumers maintain an inbox table:
- Consumer name.
- Message/event ID.
- Aggregate/resource ID.
- Received timestamp.
- Processing state.
- Result/reference.

A unique constraint on consumer and message ID detects duplicates. Writing the inbox record and mutating local database state should share the same transaction whenever possible.

### 10.3. Event Ordering

Use aggregate sequences/versions:
- Event 10: `PROVISIONING`.
- Event 11: `READY`.
- Event 12: `DELETING`.

If event 11 arrives after event 12, the consumer ignores or reconciles it because the revision is stale. Never rely on client timestamps for ordering when clocks are unsynchronized.

### 10.4. Poison Messages and DLQs

Messages failing permanently or exhausting retry budgets move to a dead-letter queue:
- Store message ID, error category, attempts, first/last seen timestamps.
- Store no secrets.
- Assign alerts and owners.
- Replays require authorization and idempotency.
- Never infinitely replay messages that cause hazardous side effects.

Test DLQ thresholds, manual replays, schema compatibility, and duplicate replays.

## 11. Transactional Outbox and Inbox

### 11.1. The Dual-Write Problem

A service might:
1. Commit operation state to a database.
2. Publish an event to a queue.

If the database commit succeeds but publishing fails, other workers never learn the operation exists. If publishing succeeds yet the DB transaction rolls back, consumers receive events for a non-existent operation.

### 11.2. Outbox Pattern

Write business state and the outbox event inside the same database transaction. A publisher reads the outbox, publishes, and marks sent. The publisher might publish twice if it crashes after publishing before marking sent; consumer inbox/deduplication handles duplicates.

~~~mermaid
flowchart TD
    Request["Handle request"] --> Tx["Database transaction"]
    Tx --> State["Write operation/resource state"]
    Tx --> Outbox["Write outbox event"]
    State --> Commit["Commit atomically"]
    Outbox --> Commit
    Commit --> Publisher["Outbox publisher"]
    Publisher --> Broker["Message broker"]
    Broker --> Consumer["Consumer handler"]
    Consumer --> Inbox["Deduplicate with inbox"]
    Inbox --> Apply["Apply idempotent state transition"]
~~~

### 11.3. Outbox Tests

- Crash before DB commit: neither state nor event exists.
- Crash after commit before publish: publisher emits event after restart.
- Crash after publish before mark-sent: duplicate event, applied once by consumer.
- Broker unavailable: outbox persists and retries boundedly.
- Event schema version mismatch: records are not dropped.
- Growing outbox backlog: alerts and backpressure.

### 11.4. Inbox Tests

- Duplicate message ID: no repeated side effects.
- Same event ID with different payload: reject/quarantine.
- Consumer crash before transaction commit: message redelivered and reprocessed.
- Consumer crash after commit before ACK: redelivery causes no duplicate effects.
- Stale event revision: does not overwrite newer state.

Outbox/inbox does not yield exactly-once across external providers. External side effects still require idempotency or reconciliation.

## 12. Durable Workflows and Checkpoints

### 12.1. Durable State

Long-running workflows must not live solely in process memory. Persist:
- Operation ID.
- Workflow definition/version.
- Input fingerprint.
- Current state/revision.
- Completed steps.
- Pending steps.
- Retry/attempt metadata.
- Provider operation/resource IDs.
- Compensation state.
- Deadline/lease.
- Initiating principal/authorization reference.
- Correlation IDs.

### 12.2. Checkpoints

After every side-effecting step:
1. Persist step intent.
2. Execute idempotent action.
3. Persist output/reference.
4. Commit state transition.
5. Emit event via outbox.

On restart, workflows read checkpoints and resume from incomplete steps. When uncertain whether a side effect occurred, reconcile before re-executing.

### 12.3. Workflow Versioning

Workflow definitions can change while older operations are still running. Record the workflow version at operation creation:
- In-flight operations finish under their pinned version.
- Explicit migration paths exist if upgrades are needed.
- Step state remains compatible.
- Never silently reinterpret old payloads under new semantics.

Test deploying a new workflow version while older operations are mid-provisioning.

### 12.4. Worker Restart Tests

Kill workers at every point:
- Before claim.
- After claim, before provider call.
- After provider call, before saving response.
- After saving response, before event publish.
- After event publish, before ACK.
- During compensation.
- During cleanup.

After restart, assert operations neither duplicate resources nor lose state, and either continue or enter an operator-actionable state.

## 13. Compensation and Sagas on Partial Failure

### 13.1. Compensation Is Not an Atomic Rollback

Multi-provider provisioning lacks a shared transaction. If a database and compute exist yet secret binding fails, the orchestrator must decide whether to:
- Retry binding.
- Hold resources in `DEGRADED` with owner/TTL.
- Clean up compute/database.
- Escalate to manual remediation if data retention demands it.

### 13.2. Idempotent Compensation

Each compensation has its own step ID and state:
- `NOT_STARTED`
- `RUNNING`
- `COMPLETED`
- `FAILED_RETRYABLE`
- `FAILED_FINAL`

Running compensation repeatedly must produce the same result. Deleting an already-deleted resource must be handled per contract; never delete a newer resource merely because names match.

### 13.3. Compensation Order

Cleanup generally follows reverse dependency order:
- Revoke workload bindings.
- Remove secret references/credentials.
- Remove network attachments.
- Delete compute/databases per retention rules.
- Release quota reservations.
- Update catalog/inventory.

Actual ordering depends on dependencies and safety policies. Never delete networking before verifying whether dependent resources or cleanup steps still require connectivity.

### 13.4. Compensation Failure

If cleanup fails:
- Keep the operation in `CLEANUP_REQUIRED`.
- Retain resource IDs and provider operation IDs.
- Preserve owner/run IDs and cost tags.
- Create retry/reconciliation tasks.
- Alert owners past deadlines.
- Never mark the workflow completely clean.

## 14. Reconciliation: Resolving Divergence Between Desired and Actual State

### 14.1. Why Reconciliation?

After a crash or network partition, the platform may not know if a provider executed an operation. Reconciliation compares:
- Desired state in the platform database.
- Operation/step records.
- Provider resource inventory.
- Ownership tags/metadata.
- Queue/outbox/inbox state.
- Catalog state.
- Quota reservations.

### 14.2. Reconciliation Algorithm

1. Select operations/resources in non-terminal states or untouched beyond a threshold.
2. Read exact provider resource/operation references.
3. If references are missing, search by deterministic metadata/idempotency tokens within scope.
4. Compare desired state against actual state.
5. If the provider resource already exists with matching owner, attach the reference and proceed.
6. If the resource does not exist, retry creation if safe per contract.
7. If duplicates exist, pick the canonical resource per policy and clean up duplicates with verified ownership.
8. If indeterminate, route to manual review; never delete on guesses.
9. Update operation/catalog/quota.
10. Record reconciliation outcomes and audits.

### 14.3. Reconciliation Must Be Idempotent

Re-running reconciliation creates zero additional side effects. Test repeated reconciliation, partial inventories, eventual consistency, duplicate resources, and stale catalogs. A reconcile pass must never overwrite newer state with an older snapshot.

### 14.4. Drift Should Not Always Auto-Heal

Operators may modify provider resources outside the platform. Reconcilers need policies to:
- Safely auto-correct benign drift.
- Report drift and require approval.
- Preserve user-owned fields.
- Escalate destructive changes.
- Never overwrite state outside ownership boundaries.

## 15. Cancellations, Deadlines, and Inter-Operation Races

### 15.1. Cancellation Is a State Transition

Cancel requests must write durable state and stop workers from launching new side effects past the cancellation boundary. However, in-flight provider operations may not be cancellable.

### 15.2. Race Scenarios

- Cancel arrives right before provider create.
- Cancel arrives after create accepted.
- `READY` event arrives after `CANCELLED`.
- Delete and retry create execute concurrently.
- Timeout coincides with provider success.
- User submits cancel twice.
- Worker loses its lease as cancellation begins.

### 15.3. Assertions

- Cancels are idempotent.
- No new side effects are initiated after cancellation is confirmed.
- In-flight steps are queried/reconciled.
- Compensation deletes only operation-owned resources.
- Late events never resurrect cancelled operations.
- Reservations and leases are released.
- Cleanup obligations persist until verified complete.
- The portal accurately displays `CANCELLED` or `CLEANUP_REQUIRED`.

### 15.4. Deadline Propagation

Propagate deadlines/cancellation contexts across the API, orchestrator, adapters, and provider SDKs. Prevent child steps from running indefinitely after a parent operation's deadline expires. Cleanup carries its own deadline so reclamation still has time after business timeouts.

## 16. Testing Concurrency for Resource Inventory and Catalog

### 16.1. Unique Resource Ownership

Resource records should enforce unique identities across provider/account/region/resource ID and logical owner. Test:
- Two operations claiming the same provider resource ID.
- Modified resource tags.
- Catalog sync and orchestrator updating owners simultaneously.
- Resource ownership transfers between teams.
- Cleanup executing during an active ownership transfer.

### 16.2. Optimistic Catalog Updates

Catalog entities carry revisions. Workers update state to `READY` only if the revision/operation reference still matches. Stale events must never overwrite newer owners or lifecycles.

### 16.3. Quota Ledger

Quota reservations need unique operation references and transactional semantics:
- Reserve once.
- Commit once.
- Release once.
- Reconcile after crashes.
- Duplicate events never double-increment or double-decrement usage.

Verify the reservation ledger stays non-negative, never exceeds limits, and never leaks past terminal operations.

## 17. Deterministic Testing and Fault Injection

### 17.1. Avoid Flaky Timing-Based Race Tests

Use:
- Barriers/latches to synchronize workers.
- Fake clocks for leases/TTLs/backoffs.
- Controllable queues to pause/re-deliver messages.
- Provider stubs capable of committing side effects then dropping responses.
- Test hooks to kill workers at checkpoints.
- Deterministic random seeds for jitter.
- Database transaction observers.
- Event trace recorders.

Never rely on fixed sleeps hoping a race happens. Tests must deterministically control interleavings.

### 17.2. Fault Scenarios

| Interruption Point | Simulation | Required Outcome |
|---|---|---|
| Client → API | Drop response after commit | Retry with same key returns existing operation |
| API → DB | Transaction rollback | No half-written operation/outbox |
| DB → broker | Broker down | Outbox publishes after recovery |
| Broker → worker | Duplicate delivery | Inbox/dedup prevents duplicate side effects |
| Worker → provider | Timeout after provider commit | Reconcile without duplicate creates |
| Worker process | Kill after provider response | Restart resumes from durable state |
| Lease service | Pause worker past expiry | Fencing blocks stale worker |
| Provider → adapter | `429`/`503`/slow responses | Bounded retries and jitter |
| Catalog | Update conflict | CAS/re-read without losing owner/state |
| Cleanup | Delete timeout | Cleanup task persists and reconciles |

### 17.3. Bounded Chaos Tests

You can kill workers, delay queues, inject network resets, or restart orchestrators in a sandbox. Enforce bounds:
- Explicit environment and tenant.
- `TestRunId` and owner tags.
- Quota/budget/concurrency caps.
- TTLs and janitors.
- Stop conditions.
- No production credentials.
- Cleanup runbooks ready.

Chaos testing is not random fault generation; every experiment defines a hypothesis and invariants to verify.

## 18. Invariants to Check Continuously

A strong reliability test suite does more than assert responses; it checks invariants at every point and post-recovery.

| Invariant | Description |
|---|---|
| One logical operation | Same key/scope/fingerprint yields at most one operation |
| No duplicate resources | One logical resource never spawns extra provider resources outside contract |
| No quota oversubscription | Usage + reservations never exceed limits |
| Single valid owner | Resources carry explicit owner/operation references |
| Monotonic state | Revisions/states never regress on stale events |
| No stale worker writes | Workers without valid leases cannot commit |
| Idempotent compensation | Repeated cleanup never deletes wrong resources |
| Durable progress | Committed steps survive restarts |
| No lost outbox events | Committed state guarantees eventual event publication |
| No repeated consumer effects | Duplicate messages never duplicate local side effects |
| Bounded retries | Attempts and elapsed time stay within budgets |
| Recoverable ambiguity | Unknown provider outcomes get reconciled |
| Cleanup obligations retained | Undeleted resources always retain owners/tracking tasks |

### 18.1. Time-Based Invariants

Some invariants must hold continuously, not merely at test end:
- Quota is never oversubscribed at any instant.
- Two workers never hold valid fencing tokens simultaneously.
- No unauthorized side effects occur prior to policy decisions.
- State revisions strictly increase.
- Cleanup obligations never vanish during retries.
- Secrets are never issued before valid identity bindings exist.

Property-based/stateful testing can generate command sequences and check invariants after every transition.

## 19. CI/CD Test Strategy

### 19.1. Retry/Concurrency/Recovery Test Pyramid

| Suite | Frequency | Scope |
|---|---|---|
| Pure unit | Every commit | Retry classification, key generation, state transitions |
| DB concurrency | Every PR | Unique constraints, CAS, reservation atomicity |
| Queue/inbox/outbox | Every PR | Duplicates, ACK/crash, event replays |
| Provider stub | Every PR | Timeout-after-commit, `429`, lost responses |
| Worker restart | Critical PRs/nightly | Checkpoints and recovery |
| Sandbox integration | Nightly/release | Provider idempotency and reconciliation |
| Chaos/resilience | Controlled schedule | Worker kills, lease expiry, network faults |
| Long-running soak | Release candidate/periodic | Backlogs, memory, retry storms, leaks |

### 19.2. Reference CI Pipeline

~~~mermaid
flowchart TD
    PR["Reliability code change"] --> Unit["Unit and state-machine tests"]
    Unit --> DB["Database atomicity/concurrency tests"]
    DB --> MQ["Outbox/inbox and redelivery tests"]
    MQ --> Fault["Fault injection at checkpoints"]
    Fault --> Recovery["Restart and reconciliation tests"]
    Recovery --> Sandbox["Bounded provider sandbox suite"]
    Sandbox --> Invariants["Verify global invariants"]
    Invariants --> Evidence["Publish traces, attempts, resource inventory"]
    Evidence --> Gate["Reliability release gates"]
~~~

### 19.3. PR Gates

Required:
- Same idempotency key never creates a second operation.
- Same key/different payload returns conflict.
- Duplicate messages never duplicate side effects.
- Quota reservations are atomic.
- Stale workers are fenced.
- Crash after provider commit creates zero duplicates.
- Outbox events are never lost.
- Compensation/reconciliation are idempotent.
- Retries are bounded.
- Cleanup obligations survive restarts.

### 19.4. Test Environment Isolation

Use dedicated database/queue namespaces or test containers; bounded provider sandbox quotas; deterministic clocks; unique run IDs; resource tags; leases; and cleanup. Never run destructive concurrency tests against shared staging without an isolation contract.

## 20. Observability and Evidence

### 20.1. Correlation Chain

Every logical operation must link client request ID, idempotency key hash/reference, operation ID, workflow step ID, attempt ID, message/event ID, worker ID and fencing token, provider request/operation/resource IDs, reservation/lease IDs, and reconciliation/compensation IDs. Never log raw idempotency secrets; log hashes/short fingerprints and scope references.

### 20.2. Structured Events

Illustrative log example:

~~~json
{
  "timestamp": "2026-12-01T10:15:00Z",
  "operationId": "op-123",
  "stepId": "step-db",
  "attempt": 2,
  "workerId": "worker-7",
  "fencingToken": 42,
  "messageId": "evt-987",
  "idempotencyKeyHash": "sha256:example",
  "providerOperationId": "provider-op-456",
  "result": "RECONCILED",
  "duplicateDetected": true
}
~~~

Illustrative record, not a mandatory format. Never put tokens, secret values, or raw credentials in logs.

### 20.3. Metrics

Track duplicate request rate, idempotency replay rate, same-key/different-payload conflicts, provider duplicate resource counts, retry attempts per logical operation, retry amplification, queue redelivery rate, inbox duplicate suppression, outbox backlog/oldest event age, concurrent claim conflicts, lease expirations/stale worker rejections, reservation leaks/oversubscription, recovery success rate, reconciliation backlog, compensation failures, and orphaned resource counts/ages.

### 20.4. Evidence Packages

Every failure test saves scenario/fixture versions, request/key fingerprints, operation/step IDs, event sequences, state revision timelines, worker/lease/fencing details, provider resource inventories, retry delays/attempts, crash injection points, final invariants, and cleanup results. Evidence must suffice for reproduction without containing secrets.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Retrying `POST` with a new key | Creates duplicate resources | Keep stable idempotency keys |
| `SELECT` then `INSERT` without constraints | Race creates two operations | Atomic unique constraints |
| Testing only sequential requests | Misses concurrency races | Barrier/latch tests |
| ACKing before durable commit | Loses messages on crashes | ACK after commit or inbox/outbox |
| Retrying every error | Retry storms and quota exhaustion | Error taxonomy/retry budgets |
| Using lock TTLs without fencing | Stale workers still mutate state | Monotonic fencing tokens |
| Storing state only in memory | Restarts lose progress | Durable workflows/checkpoints |
| Not reconciling after timeouts | Duplicates or orphaned resources | Provider lookups/reconciliation |
| Non-idempotent compensation | Repeated cleanup deletes wrong items | Stable compensation step IDs |
| Ordering events by timestamp | Clock skew/reordering regresses state | Aggregate revisions/sequences |
| Too-short key retention | Late retries create new resources | Retention aligned to retry/replay windows |
| Assuming exactly-once | Misses boundary duplicates | At-least-once + idempotent effects |

## 22. KPIs for Workflow Reliability

| KPI | Suggested Definition | Meaning |
|---|---|---|
| **Duplicate side-effect rate** | Logical operations creating duplicate side effects / logical operations | Idempotency quality |
| **Idempotency replay rate** | Retries returning prior operations/results / repeated requests | Retry behavior |
| **Same-key conflict rate** | Same-key/different-payload conflicts / idempotent requests | Client/key misuse |
| **Retry amplification** | Provider calls / logical provider operations | Traffic added by retries/polls |
| **Redelivery suppression rate** | Deduplicated deliveries / duplicate deliveries | Consumer correctness |
| **Concurrent claim conflict rate** | Claim attempts losing CAS/leases / total claim attempts | Contention |
| **Stale worker rejection count** | Writes blocked due to stale fencing tokens | Lease safety |
| **Recovery success rate** | Resumed/reconciled interrupted operations / eligible interrupted operations | Durability |
| **Mean time to recovery (MTTR)** | From interruption to stable state | Recovery speed |
| **Outbox oldest age** | Age of oldest unpublished event | Delivery health |
| **Reconciliation backlog age** | Age of items awaiting reconciliation | State convergence |
| **Compensation success rate** | Completed compensations / compensation attempts | Failure handling |
| **Reservation leak rate** | Expired unreleased reservations / reservations | Quota correctness |
| **Orphaned resource age** | Duration resources survive without valid owner/operation | Cost/risk |
| **Poison message rate** | Messages sent to DLQ / consumed messages | Contract/handler bugs |

### 22.1. Example Duplicate Side-Effect Rate

In one week with 1,000 logical provisioning operations, 7 operations create duplicate provider resources due to retries; 3 duplicates are detected and cleaned up before developer use.

~~~text
Duplicate side-effect rate = 7 / 1000 × 100% = 0.7%
Unresolved duplicate rate = 4 / 1000 × 100% = 0.4%
~~~

These are hypothetical figures. Report both auto-corrected and unresolved duplicates; measuring only unresolved duplicates hides underlying idempotency bugs.

### 22.2. MTTR and Recovery Success

An operation surviving a worker crash and auto-resuming in 20 seconds differs from one requiring operator intervention after 2 hours. Break down by crash point, provider, workflow version, resource type, and failure category. Exclude policy-denied requests from interrupted operations.

## 23. Runbook for Duplicates, Stuck Operations, and Recovery

### 23.1. Developer Resubmits and Multiple Resources Exist

1. Collect principal, idempotency key hash, operation IDs, and request fingerprints.
2. Identify the canonical operation via scope/creation records.
3. Inspect provider inventory by exact tags/operation references.
4. Verify resource owners and active consumers.
5. Select which resource to retain per policy, never by name alone.
6. Route duplicates to the cleanup workflow with ownership proof.
7. Update catalog/quota and audits.
8. Fix client/API idempotency behavior and add regression tests.

Never delete duplicate resources immediately before verifying whether workloads are already using them.

### 23.2. Operation Stuck in `RUNNING` After Worker Crash

1. Retrieve operation ID, step ID, worker lease, and last heartbeat.
2. Confirm the old worker lost its lease.
3. Inspect fencing token and operation revision.
4. Query the provider operation/resource to determine side effects.
5. If side effects finished, attach provider reference and advance checkpoint.
6. If not yet executed, retry using the same step key.
7. If outcome is indeterminate, enqueue reconciliation.
8. Persist state and release stale leases per policy.

### 23.3. Continuous Queue Redeliveries

1. Identify message ID, consumer, attempt count, and DLQ status.
2. Compare ACK/visibility timeouts against processing durations.
3. Inspect inbox/deduplication records.
4. Check handler idempotency.
5. Check for poison payloads/schema mismatches.
6. Tune visibility timeouts/concurrency if needed.
7. Replay controllably after fixing bugs.
8. Monitor duplicate suppression and DLQ backlogs.

### 23.4. Leaked Quota Reservations

1. Look up reservation ID and operation ID.
2. Determine whether the operation is terminal or active.
3. Reconcile against provider resource usage.
4. Inspect commit/release events and transaction state.
5. If resources exist, reconcile reservations to actual usage.
6. If absent, release the reservation with matching owner/version.
7. Never edit the ledger directly outside audited remediation.
8. Add crash tests at reserve/commit/release boundaries.

### 23.5. Stale Worker Overwrites Newer State

1. Identify worker ID, lease owner, fencing token, and resource revision.
2. Verify whether downstream stores enforce tokens/versions.
3. Block the stale worker and revoke its lease.
4. Reconcile state against canonical provider/resource records.
5. Restore the latest revision.
6. Ensure stale events are not replayed to roll back state.
7. Add regression tests for worker pauses past lease expiration.

## 24. Implementation Roadmap for IDP Reliability Testing

1. **Inventory logical operations:** identify APIs/workflows with side effects subject to retries.
2. **Idempotency contracts:** key scopes, request fingerprints, response replay, retention, and conflict semantics.
3. **Durable operation model:** operation/step IDs, revisions, checkpoints, provider references, and cleanup obligations.
4. **Atomicity:** unique constraints, CAS, quota reservations, and transaction boundaries.
5. **Queue correctness:** outbox/inbox, ACKs, deduplication, ordering, and DLQs.
6. **Retry policies:** error taxonomy, backoff/jitter, deadlines, budgets, and SDK retry coordination.
7. **Concurrency control:** barriers, leases, fencing tokens, and ownership rules.
8. **Recovery:** worker crashes, provider timeout-after-commit, restarts, and reconciliation.
9. **Compensation:** idempotent cleanup, partial failures, and manual handoffs.
10. **Deterministic harnesses:** fake clocks, fault hooks, controllable queues, seeds, and event traces.
11. **CI gates:** fast PR suites, concurrency/queue tests, sandbox lifecycles, and scheduled chaos.
12. **Observability:** duplicate/retry/recovery/cleanup metrics and evidence packages.

### 24.1. A Useful MVP

An MVP can start with one workspace-creation workflow:
- API requires `Idempotency-Key`.
- Same key/same payload returns the same operation ID.
- Same key/different payload returns conflict.
- Unique database constraint on key scope.
- Workers claim operations via CAS/leases.
- Provider creates use stable keys or deterministic metadata.
- Crash injection after provider commit but before saving response.
- Reconciliation discovers resources via operation references.
- Queue duplicates deduplicated via inbox.
- Quota reservations commit/release only once.
- Cleanup uses stable step IDs and TTLs.
- CI reports prove zero duplicate resources and operation recovery.

Once the MVP stabilizes, add multi-resource sagas, stale-worker fencing, outbox relays, event ordering, DLQ replays, concurrent updates/deletes, and long-running soak tests.

## 25. Case Study: Retrying Workspace and Duplicate Database Creation

**Context:** An IDP exposes a self-service API to create workspaces for service `checkout-api`. The orchestrator creates a network binding, PostgreSQL database, and compute workspace. The API returns an operation ID, and workers process via a queue. The database provider API supports idempotency tokens, whereas the compute provider does not. Sandbox quota allows at most two databases and three workspaces. CI runs multiple tests concurrently.

Current state:
- Clients retry `POST` after timeouts using a new key each time.
- The API saves operation records after publishing queue events.
- Two workers occasionally claim the same operation.
- Worker leases last 30 seconds while provisioning can take 2 minutes.
- The database provider creates resources, yet responses get dropped.
- The compute adapter retries creates without checking inventory.
- Quota reservations increment on every attempt.
- Worker restarts wipe in-memory step state.
- Delete compensation can run twice.
- The catalog consumes stale events and flips resources from `DELETING` back to `READY`.

### Practical Requirements

1. **Idempotency:** design key scope and request fingerprints for workspace requests.
2. **API behavior:** define responses when the same key is `IN_PROGRESS`, `COMPLETED`, or has a different payload.
3. **Atomic claims:** prevent two workers from running the same step simultaneously.
4. **Leases/fencing:** handle old workers continuing after lease expiration.
5. **Provider creates:** maintain stable database idempotency tokens; design reconciliation for the tokenless compute provider.
6. **Quota:** ensure reservations do not grow across retries and stay within sandbox limits.
7. **Outbox/inbox:** fix dual-writes between operation records and queue events; deduplicate redeliveries.
8. **Checkpoints:** persist state after each side effect and resume after restarts.
9. **Compensation:** ensure delete steps run safely multiple times and delete only operation-owned resources.
10. **Event ordering:** catalog ignores stale event revisions.
11. **Fault injection:** drop provider responses after commit and kill workers at multiple checkpoints.
12. **CI:** build a deterministic concurrency suite and bounded provider sandbox smoke suite.
13. **Evidence:** capture operation/step/event/provider IDs, fencing tokens, and resource inventories.
14. **KPIs:** measure duplicate side-effect rate, retry amplification, recovery success, and reservation leaks.

### Solution Guidance

The API should insert the idempotency record and operation within the same transaction, writing the outbox event in that same transaction. Clients preserve identical keys across timeouts/retries. Same key/different payload returns conflict. Workers claim steps via atomic CAS; leases carry monotonically increasing fencing tokens so stale workers cannot commit past lease loss.

Database creates pass stable provider idempotency tokens derived from operation/step. Since the compute provider lacks token support, the adapter persists intent before side effects, attaches operation metadata/tags where supported, and reconciles inventory before retrying. Quota reservations tie to unique operation IDs; commits and releases are idempotent.

Workers persist checkpoints and provider references. On restart, read durable state; when provider outcomes are uncertain, reconcile. Compensation uses stable step IDs, exact resource IDs, and ownership checks. Catalog events carry aggregate revisions; stale events cannot regress state. CI uses barriers/latches, fake clocks, controllable queues, and provider stubs capable of committing then dropping responses.

### Evaluation Criteria

| Criterion | Passing Standard |
|---|---|
| **Idempotency** | Retries of the same intent create no new operations/resources |
| **Conflicts** | Same key/different payload is rejected |
| **Concurrency** | Only one valid worker claims; stale workers are fenced |
| **Quota** | Reservations neither leak nor oversubscribe |
| **Queues** | Outbox/inbox handle crashes and redeliveries |
| **Providers** | Timeout-after-commit is reconciled |
| **Recovery** | Worker restarts resume from checkpoints |
| **Compensation** | Repeated cleanup is safe and honors ownership |
| **Ordering** | Stale events never regress catalog/resource state |
| **Evidence** | Traces, IDs, inventories, and invariant results are captured |

## 26. Self-Check Questions

1. Why does a timeout not prove the server failed to execute side effects?
2. How do retries, redeliveries, replays, and concurrent executions differ?
3. What requirements does at-least-once delivery impose on consumers?
4. Across which attributes should an idempotency key be scoped?
5. How should same key/different payload requests be handled?
6. Why must idempotency records be claimed atomically?
7. Does API idempotency automatically protect downstream provider side effects?
8. When a provider lacks idempotency token support, what must the adapter do?
9. Why is end-to-end exactly-once hard to guarantee?
10. Which error categories should a retry taxonomy distinguish?
11. How do exponential backoff and jitter help?
12. What risks arise from nested retries across SDKs, adapters, and orchestrators?
13. How do you build reproducible concurrency tests?
14. How do unique constraints differ from UI pre-checks?
15. How should quota reservations commit and release idempotently?
16. Which races do optimistic locking and compare-and-swap solve?
17. Why do leases need fencing tokens?
18. How do inbox/outbox patterns address dual-writes and duplicates?
19. What risks come from ACKing before durable commits?
20. Which data must workflow checkpoints persist?
21. What must happen when a worker restarts after provider commit but before saving the response?
22. How does compensation differ from atomic rollbacks?
23. How does reconciliation resolve uncertain provider outcomes?
24. How do event revisions prevent state regressions?
25. Which invariants should be checked after retries, concurrency, and recovery?

## Reference Glossary

| Term | Meaning |
|---|---|
| **Idempotency** | Repeating the same logical intent without creating duplicate side effects |
| **Idempotency key** | Key identifying a single logical request across retries |
| **Request fingerprint** | Hash/representation of a normalized payload |
| **At-least-once delivery** | Messages may be delivered multiple times to avoid loss |
| **Redelivery** | Broker resending an unacknowledged message |
| **Replay** | Re-emitting previously recorded requests/events |
| **Duplicate submission** | Client resending the same logical request |
| **Race condition** | Outcome depending on concurrent execution interleaving |
| **Optimistic locking** | Updating with revision/version checks |
| **Compare-and-swap (CAS)** | Update succeeding only if current state matches expected value |
| **Distributed lease** | Time-bounded temporary ownership |
| **Fencing token** | Monotonically increasing token blocking stale workers after newer ones take over |
| **Inbox pattern** | Recording processed messages for deduplication |
| **Outbox pattern** | Persisting business state and events in the same transaction |
| **Dead-letter queue (DLQ)** | Quarantine for messages failing past retry policies |
| **Checkpoint** | Durable state allowing workflows to resume after restarts |
| **Saga** | Multi-step workflow using compensating actions |
| **Compensation** | Offsetting action for prior side effects |
| **Reconciliation** | Comparing desired state against actual provider state |
| **Retry amplification** | Extra requests generated by retries |
| **Poison message** | Message consistently failing due to payload/contract/handler defects |
| **Orphaned resource** | Resource lingering without a valid owner/operation |

## Conclusion

**Testing retries, concurrency, and recovery of interrupted work** verifies that the IDP preserves correctness when networks, queues, workers, and providers depart from an ideal single-call world. Retries and redeliveries are normal; systems must rely on logical operations, idempotency keys, atomic claims, durable checkpoints, concurrency controls, and reconciliation to prevent duplicate side effects.

Test suites must simulate timeouts after provider commits, duplicate messages, competing workers, stale workers past lease expiration, crashes at every checkpoint, and repeated compensation. Outbox/inbox patterns, fencing tokens, bounded retries, quota reservations, and event revisions help workflows converge to valid states after interruptions. In an **Internal Developer Platform**, tracking **duplicate side-effect rates, retry amplification, recovery success, reconciliation backlogs, reservation leaks, and orphaned resource ages** keeps self-service provisioning safe, recoverable, and predictable even when requests or workers execute multiple times.
