# Ensuring Automated Operations Are Idempotent and Prevent Duplication

> **Chapter:** Tools and Automation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** A payment automation times out. A job sends a charge request to the provider; the provider records the transaction, but the response is lost in transit. The worker times out and re-runs the job. The second run creates another charge. In another scenario, two workers pick up the same message nearly simultaneously; both check and see no existing operation, then both create the resource. A queue-replay runbook is also clicked twice by an operator after the UI stops responding.

These scenarios share a single root problem: the system fails to distinguish **one logical operation retried multiple times** from **multiple distinct logical operations**. In distributed environments, timeouts, retries, redeliveries, worker crashes, and lost responses are normal events. Automated operations must be designed so they can be re-run without causing unintended side effects.

**Idempotency (safe repeatability)** means that when the same logical operation is requested multiple times, the final system state or business effect is equivalent to executing it once, according to a defined contract. Duplication prevention requires preserving the operation's identity, persisting state durably, handling concurrent requests, and reconciling outcomes when responses are ambiguous.

In DEVOPS_INCIDENT_MANAGEMENT, automation commonly appears in retries, queue consumers, failovers, replays, reconciliations, restarts, scaling, credential rotations, and recovery workflows. If these operations are not safe when repeated, automation can amplify an incident instead of shortening recovery time.

**Learning outcomes:** After this lesson, learners can:

1. Explain idempotency and distinguish it from deduplication, at-most-once, and at-least-once semantics.
2. Separate a logical operation from individual execution attempts.
3. Design operation IDs and idempotency keys that remain stable across retries.
4. Define key scoping, payload fingerprints, conflict handling, and retention.
5. Persist operation states durably and handle concurrent duplicate requests.
6. Analyze crash windows and ambiguous outcomes.
7. Design safe retries, timeouts, status lookups, and reconciliations.
8. Handle side effects across external providers, databases, queues, and workflows.
9. Apply transactional outbox/inbox patterns where appropriate.
10. Implement idempotency at both workflow and individual step levels.
11. Use locks, leases, and fencing tokens appropriately.
12. Distinguish imperative commands from declarative convergence.
13. Design replay/runbook automation with dry-runs, approvals, auditing, and stop conditions.
14. Test duplicates, concurrency, crashes, and retries to prove idempotency.
15. Monitor effectiveness, ownership, and risks of duplication-prevention mechanisms.

## 1. Logical Operations and Execution Attempts

Before discussing retries, distinguish two concepts:

- **Logical operation:** the business task the system intends to complete—for example, charging an order, creating an incident record, provisioning a database, or rotating a credential.
- **Execution attempt:** a single try at executing that logical operation. One operation may undergo multiple attempts due to timeouts, worker crashes, redeliveries, or retry policies.

### 1.1. Example

A customer clicks "Pay" once. The client sends a request; the gateway times out; the client retries; the queue consumer redelivers the message; the worker re-runs. This may still represent a single logical payment operation across multiple attempts.

If each attempt generates a fresh operation ID, the system can trigger multiple business effects for a single customer request.

### 1.2. Identity Must Exist Before the First Attempt

Generate the operation ID/idempotency key when the logical operation is formed and persist it with the business intent. Every retry, redelivery, and recovery attempt for that operation must reuse the exact same identity.

### 1.3. New Operations Require New Identities

Two deliberate customer purchases of separate items are two distinct logical operations, even with identical payloads. Never deduplicate simply because two requests share identical content or arrive close together in time.

## 2. What Is Idempotency?

In mathematics, an idempotent transformation satisfies:

\[
f(f(x)) = f(x)
\]

In operational systems, the practical meaning is that repeating the same operation produces no extra business effects beyond the contract.

### 2.1. Idempotent Examples

- Setting a service's desired replicas to 5;
- Marking an incident as acknowledged;
- Recording an event as processed under a unique event ID;
- Setting a feature flag to a specific value;
- Ensuring a resource with a given name and configuration exists.

### 2.2. Non-Naturally-Idempotent Examples

- Creating a charge;
- Sending an email;
- Incrementing a counter by one;
- Creating a new resource with a random name;
- Adding 30 minutes to an expiry;
- Running an unchecked migration;
- Replaying an entire queue without deduplication.

Non-idempotent operations can be wrapped with identities, unique constraints, state machines, or reconciliation to deliver an idempotent contract.

### 2.3. Idempotent Does Not Mean Harmless

"Set replica count to 5" may change the system on the first run; subsequent runs make no further change once the count is already 5. Idempotency describes the outcome of repeating the same operation—not that the operation itself is free of impact.

## 3. Idempotency, Deduplication, and Delivery Semantics

These concepts are related, yet do not replace one another.

| Concept | Meaning | Limitations |
| --- | --- | --- |
| Idempotency | Repeating the same logical operation creates no extra effects | Requires clear identity and contract |
| Deduplication | Recognizes and skips previously seen events/requests | Tracking window may expire; does not resolve ambiguous side effects |
| At-most-once delivery | Message is delivered at most one time | Messages can be lost |
| At-least-once delivery | Message may be delivered multiple times until acknowledged | Consumers must tolerate duplicates |
| Exactly-once claim | Every business effect happens once | Cannot be inferred from delivery guarantees or a single key alone |
| Effectively-once outcome | System achieves one-time equivalent results via dedup, atomicity, and reconciliation | Must define boundaries and failure assumptions |

### 3.1. Why Is At-Least-Once Common?

If a consumer crashes before acknowledging, the broker can redeliver the message. This prevents lost work, yet creates duplicate deliveries. Consumers must safely handle receiving the same event ID multiple times.

### 3.2. Exactly-Once Is Not Message-Broker Magic

A broker may offer exactly-once semantics within a narrow transactional boundary, yet that does not automatically guarantee external side effects across other APIs or databases happen once. Explicitly state the boundary any guarantee covers.

### 3.3. Aim for Effectively-Once at Business Boundaries

For charges, orders, incident actions, or provisioning, protect business effects using operation identities, durable state, atomic writes/unique constraints, and status reconciliation.

## 4. Identifying Side Effects and Business Boundaries

Before designing keys, list every side effect of the operation:

- Database writes;
- External API calls;
- Emitted messages/events;
- Emails/SMS messages;
- Cloud resource creation;
- Traffic/routing changes;
- Credential rotations/revocations;
- Quota increments/decrements;
- Ledger entries or business state updates.

### 4.1. One Operation Can Have Multiple Side Effects

Creating an order may reserve inventory, authorize payment, write an order, emit an event, and send confirmation. If a worker crashes mid-flow, retrying the entire workflow could repeat completed side effects.

### 4.2. Identify the Business Effect to Protect

Do not only ask "Was the API called twice?" Ask "Could the customer be charged twice?", "Could two copies of the resource be created?", or "Could an event regress state?"

### 4.3. Split Operations into Steps with Distinct Identities

A large workflow needs a workflow ID and stable step IDs. Each step records state, output, and side effects so execution can resume from checkpoints rather than restarting blindly.

## 5. Designing Operation IDs and Idempotency Keys

A key must represent a logical operation—not a single HTTP request or execution attempt.

### 5.1. Key Generation Sources

Options include:

- Client-generated UUID saved before the first send;
- Server-generated operation ID returned and durably persisted;
- Stable domain-generated business command ID;
- Stable event ID from the producer.

Designate one clear owner responsible for generating and propagating the identity.

### 5.2. Keys Must Remain Stable Across Retries

Retries after timeouts must reuse the original key. Never generate a fresh key solely because of:

- HTTP client timeout;
- Worker restart;
- Queue redelivery;
- Operator clicking retry;
- Job scheduler re-execution;
- Response failing to reach the caller.

### 5.3. Never Use a Bare Timestamp as a Key

Two operations can occur within the same millisecond; clocks can skew; timestamps do not guarantee uniqueness or distinguish retries from new operations. Timestamps can be metadata, yet a stable unique identity is required.

### 5.4. Keys Are Not Credentials

Never treat a key as authorization proof. Callers must still be authenticated and authorized for the respective tenant/resource.

## 6. Key Scope: Preventing Collisions and Cross-Tenant Reuse

Keys must be namespaced by business boundary.

### 6.1. Scope Typically Includes

- Tenant/account;
- Operation type or API endpoint;
- Resource/business object;
- Environment;
- Producer/client identity if required by contract.

Logical namespace example:

~~~text
tenant_id + operation_type + idempotency_key
~~~

### 6.2. Do Not Share Keys Across Different Operations

The same key string may be valid in two different tenants or two different operation types when namespaces are isolated. Conversely, the same key within the same scope must be interpreted consistently.

### 6.3. Separate Environments

Ensure test keys cannot collide with production operations. Isolate storage, namespaces, and credentials across sandbox/staging/production.

## 7. Payload Fingerprints and Key Reuse Conflicts

Same key with a different payload must be handled explicitly.

### 7.1. Storing Fingerprints

Build a canonical representation of business-significant fields and compute a hash/fingerprint. Exclude per-attempt fields like trace IDs or request timestamps from the fingerprint if they do not alter business intent.

### 7.2. Same Key, Same Payload

Return the stored result, in-progress status, or operation reference per contract. Never re-run side effects.

### 7.3. Same Key, Different Payload

Return an explicit conflict or contract error. Never silently treat a new payload as a retry, and never return the old result without flagging the mismatch.

### 7.4. Canonicalization Must Be Deterministic

Specify normalization rules for field order, number formats, currency, timezones, default values, and Unicode wherever they affect fingerprints. Two business-equivalent payloads must yield identical fingerprints.

### 7.5. Do Not Hash Arbitrary Data and Assume Safety

Fingerprints must cover the exact fields forming business intent. Hashing does not replace authorization, validation, or uniqueness constraints.

## 8. Persisting Idempotency State Durably

An in-memory cache is insufficient if workers restart or requests land on different nodes.

### 8.1. Records Typically Need

- Scoped idempotency key;
- Operation ID;
- Payload fingerprint;
- Status;
- Created/updated timestamps;
- Owner/lease while in progress;
- Result reference or response summary;
- Attempt count;
- Last error/classification;
- Expiry/retention time;
- Correlation/trace reference.

### 8.2. Suggested State Machine

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: atomic claim
    IN_PROGRESS --> SUCCEEDED: effect confirmed
    IN_PROGRESS --> FAILED_RETRYABLE: safe retry known
    IN_PROGRESS --> UNKNOWN: outcome ambiguous
    FAILED_RETRYABLE --> IN_PROGRESS: retry same operation
    UNKNOWN --> IN_PROGRESS: reconcile then safe retry
    UNKNOWN --> SUCCEEDED: effect confirmed
    UNKNOWN --> FAILED_FINAL: final failure confirmed
    IN_PROGRESS --> FAILED_FINAL: non-retryable failure
    SUCCEEDED --> SUCCEEDED: duplicate returns stored result
~~~

### 8.3. UNKNOWN Is a Real State

If a request may have produced a side effect yet the caller missed the response, never mark `FAILED` solely because of a timeout. Keep `UNKNOWN`/`PENDING`, inspect status via operation reference, and reconcile before deciding to retry.

### 8.4. Do Not Delete State Immediately Upon Success

Deleting the idempotency record right after success allows a late retry to re-execute the side effect. Retention must cover retry, redelivery, callback delay, and manual replay horizons.

## 9. Handling Concurrent Duplicate Requests

The "read to check if key exists; if not, create effect then save key" pattern suffers from race conditions.

### 9.1. Race Condition

1. Worker A checks key: absent.
2. Worker B checks key: absent.
3. A creates side effect.
4. B also creates side effect.
5. Both write outcomes.

### 9.2. Use Atomic Reservation

Insert the record with a unique constraint on the scoped key, or use atomic insert/compare-and-set. Only one worker wins the initial claim on the operation.

### 9.3. What Must the Losing Worker Do?

- Re-read the operation record;
- If `SUCCEEDED`, return the stored result;
- If `IN_PROGRESS`, wait within bounds or return an in-progress status;
- If `UNKNOWN`, enter status lookup/reconciliation;
- If the payload fingerprint differs, return a conflict;
- Never re-execute the side effect itself.

### 9.4. Do Not Hold Database Transactions Open Across Long Network Calls

Use short transactions to claim the operation and persist checkpoints. Invoke external dependencies within a durable stateful workflow, then update the result. Account for crash windows between external side effects and local commits.

## 10. Atomicity and Crash Windows

Idempotency records and business effects should commit atomically whenever they share a database boundary.

### 10.1. Within the Same Database

Inside one transaction:

1. Insert/claim idempotency record via unique key;
2. Check business invariants;
3. Write business effect;
4. Save result/status;
5. Commit.

If the transaction rolls back, both the effect and the record roll back together.

### 10.2. External Side Effects Outside the Transaction

Local database commits and external provider APIs cannot commit atomically via a local transaction alone. Account for crash windows:

- Crash before sending request;
- Provider receives and processes, caller misses response;
- Provider returns response, worker crashes before persisting result;
- Local record saves success, yet emitted event fails;
- Callback arrives before local workflow updates;
- Retry arrives while the earlier attempt is still `IN_PROGRESS`.

### 10.3. Ways to Reduce Risk

- Provider supports stable idempotency keys;
- Status queries exist by merchant reference/operation ID;
- Persist intent before calling external APIs;
- Use outbox/inbox for events;
- Maintain a durable state machine;
- Reconcile `UNKNOWN` states;
- Retry only when the operation is known safe to retry.

## 11. Safe Retries

Retries recover from transport/temporary failures—they are not proof that the operation has not occurred.

### 11.1. Outcome Classification

| Outcome | Typical appropriate action |
| --- | --- |
| Clear validation/auth failure | Do not retry; fix request/permissions |
| Permanent business rejection | Record final failure per contract |
| Transient failure before side effect could occur | Retry same operation/key per policy |
| Timeout after request may have reached provider | `UNKNOWN`; status lookup/reconcile |
| 429 with Retry-After | Respect wait duration and retry budget |
| 5xx from provider | Do not assume no side effect; follow contract and status |
| Worker crash after commit | Read operation state and return stored result |

### 11.2. Preserve the Same Key Across All Attempts

Retries must continue the same logical operation. Attempt IDs may change for tracing, yet operation ID/idempotency key must stay constant.

### 11.3. Enforce Bounds

Apply overall deadlines, max attempts, exponential backoff, jitter, retry budgets, and circuit breakers. Unbounded retries can trigger a secondary incident.

### 11.4. Do Not Blindly Retry Non-Idempotent Side Effects

If a dependency lacks both idempotency and status lookups, establish a dedicated policy: manual reconciliation, compensating actions, or escalation. Never create a new request with a different key.

## 12. External Providers and Ambiguous Outcomes

When calling PSPs, cloud APIs, email gateways, or vendors, callers may not know whether the provider committed the side effect.

### 12.1. Contract Questions to Confirm

- Does the provider accept idempotency keys?
- What is key scope and retention duration?
- What does same key/payload mismatch return?
- What does a duplicate in-progress request return?
- Is there a status lookup endpoint?
- What is lookup eventual consistency delay?
- Which reference is used for reconciliation?
- Does the provider send callbacks?
- Can callbacks duplicate or arrive out of order?

### 12.2. When the Provider Supports Idempotency

Pass the same key for the same logical operation, store the provider reference, and handle responses per contract. Never assume infinite retention; document how long provider keys stay valid.

### 12.3. When the Provider Lacks Idempotency

Generate a stable merchant-side reference, use status lookup/reconciliation, store redacted request/response evidence, and maintain a manual review path for `UNKNOWN`. If you cannot prove the side effect never happened, do not spawn a new operation merely to "try again."

### 12.4. Status Lookups Can Also Be Stale

A single query returning `NOT_FOUND` right after a timeout does not prove the request was unprocessed if the provider is eventually consistent. Honor documented consistency windows and escalation policies.

## 13. Transactional Outbox

Outboxes solve dual-write problems between updating business state and publishing events across separate systems.

### 13.1. The Dual-Write Problem

An application commits an order in the database and crashes before publishing the event. Or it publishes the event, and the database transaction rolls back. Both leave systems out of sync.

### 13.2. How Outbox Works

Inside the same database transaction:

- Write business state;
- Write outbox event with a stable event ID;
- Commit.

A publisher reads the outbox and dispatches events. If publishing succeeds yet the publisher crashes before marking it sent, the event may be resent. Consumers still need idempotency/deduplication.

### 13.3. Outbox Does Not Guarantee Consumer Exactly-Once

Outbox guarantees the publishing intent commits atomically with business state. Delivery can still be at-least-once. Consumers require an inbox/unique event ID or business idempotency.

## 14. Inbox and Idempotent Consumers

An inbox tracks events seen/processed by the consumer inside a durable boundary.

### 14.1. Processing Pattern

1. Receive event with a stable event ID;
2. Insert inbox record with a unique constraint;
3. If the event already exists, return acknowledgement per contract without repeating effects;
4. If new, apply business transition and persist outcome inside the transaction;
5. Commit;
6. Acknowledge broker.

### 14.2. Crash After Commit Before Ack

The broker may redeliver the event. The inbox unique key identifies the redelivery as a duplicate; the consumer acknowledges without repeating business effects.

### 14.3. Do Not Deduplicate by Payload Hash Alone

Two events with identical payloads can be two legitimate business occurrences. Use producer-generated event/operation IDs per contract; payload hashes serve only as secondary checks.

## 15. Multi-Step Workflows and Sagas

Long-running workflows cannot always fit inside a single transaction. Use durable workflow state and step identities.

### 15.1. Every Step Has a State

- `NOT_STARTED`;
- `IN_PROGRESS`;
- `SUCCEEDED`;
- `FAILED_RETRYABLE`;
- `UNKNOWN`;
- `COMPENSATING`;
- `COMPENSATED`;
- `FAILED_FINAL`.

### 15.2. Stable Step Identities

`Workflow ID + step name/version` identifies a step. Step retries must reuse the same operation identity and save results so workflows resume from checkpoints.

### 15.3. Saga Compensation Is Not an Atomic Rollback

If inventory reservation succeeds yet payment fails, the workflow can release inventory via a compensating action. Compensation is itself a new business action that can fail or repeat; it also needs its own idempotency key and state.

### 15.4. Do Not Re-Run an Entire Workflow When One Step Fails

Read durable state to identify completed steps, `UNKNOWN` steps, and steps safe to resume. Reconcile `UNKNOWN` steps before retrying side effects.

## 16. Step-Level Idempotency in Automation

Runbook automation often chains checks, scaling, draining, restarts, and verifications. Each step needs its own contract.

### 16.1. Operation Classification

| Operation | Risk on repeat | Safe design |
| --- | --- | --- |
| Read-only query | Typically low | Record timestamp/source; cap load |
| Set desired replicas = N | Repeating usually converges | Validate target and limits |
| Increment replicas by 1 | Unintended repeated scaling | Replace with set-to-target or operation ID |
| Restart instance | Repeated disruption | Track restart generation/operation and verify state |
| Drain queue | Skips or duplicates | Checkpoints, bounded batches, ack/dedup |
| Replay messages | Duplicate side effects | Replay ID, event ID, consumer idempotency |
| Rotate credential | Multiple keys/versions created | Rotation workflow ID, overlap, state reconciliation |
| Failover | Split brain risk | Fencing, leader state, explicit approval |
| Create resource | Duplicate resources created | Stable resource key/name + unique ownership |

### 16.2. Convert Imperative Commands to Desired State Where Possible

"Add one replica" depends on current state and is unsafe to repeat. "Ensure 5 replicas exist" states the target and converges to the same state.

### 16.3. Steps with Side Effects Need Checkpoints

Before and after each step, record operation ID, target, preconditions, status, result, timestamp, and next action. When restarting a workflow, read checkpoints instead of starting over.

## 17. Declarative Convergence

Declarative controllers continuously compare desired state against observed state and apply adjustments so the two converge.

### 17.1. Why Is This Helpful?

If a controller restarts, it does not need to recall every individual command issued; it reads current state and continues driving the system toward desired state.

### 17.2. Conditions for Safe Convergence

- Desired state has identity/version;
- Reconciliation loops are rate-limited;
- Operations have preconditions;
- Side effects are deduplicated;
- Controllers handle stale observations;
- Ownership and conflict resolution exist;
- Stale state never reverts newer changes.

### 17.3. Declarative Does Not Mean Harmless

A controller can continuously delete resources unintentionally if desired state is wrong. Validate, diff/plan, require approvals for high-risk changes, and cap blast radius.

## 18. Locks, Leases, and Fencing Tokens

Locks help avoid concurrent execution, yet locks alone do not solve every crash window.

### 18.1. Locks

Use locks to limit one worker coordinating a resource or workflow at a time. Locks require scope, owner, timeouts, and stale-lock handling.

### 18.2. Leases

Leases carry expiries so the system can reclaim ownership if a worker dies. However, an old worker can keep running after lease expiry due to pauses or network partitions.

### 18.3. Fencing Tokens

Each lease grant issues a monotonically increasing token. Storage/target resources accept writes only with a token newer than the highest seen so far. Thus, an old worker cannot overwrite after a lease passes to a new worker.

### 18.4. Locks Do Not Replace Idempotency

A request can arrive again after a lock is released; an earlier side effect may already be committed. Operation IDs, durable state, and reconciliation remain mandatory.

## 19. Retention, TTL, and Key Expiration

Idempotency records must live long enough to span every legitimate retry/replay path.

### 19.1. Calculating the Retention Horizon

Consider:

- Client retry window;
- Queue retention/redelivery;
- Maximum workflow duration;
- Callback delays;
- Provider key retention;
- Manual replay/backfill windows;
- Disaster recovery/restore windows;
- Business dispute/reconciliation windows.

### 19.2. TTL Too Short

A key expiring before a retry or callback arrives turns an old request into a brand-new operation, causing duplicate effects.

### 19.3. TTL Too Long

Records can grow storage and complicate key reuse. Use policy-driven archival/compaction while keeping tombstones or business uniqueness where required.

### 19.4. Key Reuse After Expiry

Specify explicitly whether keys may be reused. For business operations with major side effects, prefer operation IDs that are never reused within the business retention horizon.

## 20. Security and Privacy of Idempotency Data

- Keys must not contain PII or payment data;
- Never log raw secrets or full sensitive payloads;
- Scope keys by tenant/account to prevent cross-tenant collisions;
- Callers must be authorized for the operation/result;
- Fingerprints must not retain unnecessary sensitive data;
- Records require access controls and retention;
- Audit who reads/replays/overrides operations;
- Never let users guess keys to inspect another user's operation status.

## 21. Replays, Backfills, and Manual Operations

Replays are a frequent source of duplicates because operators may not know whether prior attempts already committed side effects.

### 21.1. Before Replaying

1. Identify logical operation/event IDs;
2. Inspect current state and idempotency records;
3. Check whether side effects already occurred;
4. Verify keys remain within retention windows;
5. Confirm replays reuse the same identity;
6. Assess blast radius and approvals;
7. Run dry-run/preview if available;
8. Record decision and audit.

### 21.2. Bounded Batch Replays

Enforce batch sizes, rate limits, checkpoints, pause/resume, and stop conditions. Never replay an entire queue without identifying message types and downstream capacity.

### 21.3. Manual Retries Must Preserve Operation Identity

UI/tools should show operation ID, status, last attempt, and safe next actions. A "retry" button must never spawn a fresh logical operation when the prior state is `UNKNOWN`.

### 21.4. Do Not Use Delete-and-Retry to Fix Errors

Deleting idempotency records or inbox rows erases duplication-prevention evidence. Perform cleanups only via reviewed, audited retention/repair procedures.

## 22. Dry-Run, Approvals, and Safety Controls

Idempotency does not replace permission and blast-radius controls.

### 22.1. Dry-Run

Preview target, current state, planned changes, affected resources, and expected side effects. Dry-runs must clarify what is simulated vs. what cannot be verified.

### 22.2. Approvals

Operations such as charges/refunds, replays, failovers, deletions, credential rotations/revocations, or traffic changes may require approvers per policy. Approvals bind to operation ID, scope, payload fingerprint, and expiry.

### 22.3. Guardrails

- Least privilege;
- Scope allowlists;
- Rate/batch limits;
- Concurrency limits;
- Deadlines;
- Kill switch;
- Stop conditions;
- Rollback/compensation plans;
- Audit trails;
- Human confirmation for high-risk side effects.

### 22.4. Approval Does Not Make an Operation Idempotent

If a user clicks approve twice, the system must still block duplicate side effects. Approval records and execution records are two distinct linked states.

## 23. Designing API and Automation Contracts

An API supporting idempotency must define duplicate behavior unambiguously.

### 23.1. Request Contract

- Header/field carrying the idempotency key;
- Key scope;
- Operation ID;
- Payload fingerprint rules;
- Key retention;
- Duplicate response semantics;
- In-progress response semantics;
- Conflict semantics;
- Status lookup endpoint;
- Authorization requirements.

### 23.2. Suggested Response Contract

| Scenario | Response behavior |
| --- | --- |
| New key | Claim operation and begin processing |
| Key `SUCCEEDED`, same payload | Return stored result or operation reference |
| Key `IN_PROGRESS` | Return status/in-progress reference or bounded wait |
| Key with different payload | Conflict; do not execute side effect |
| Key `UNKNOWN` | Return `UNKNOWN` and point to status lookup/reconciliation |
| Key past retention | Per policy; never assume safe to recreate |

### 23.3. Status Lookup

Allow callers to query by operation ID/reference. Status endpoints require authorization, freshness indicators, and clear semantics around eventual consistency.

## 24. Pseudocode for Atomic Claim and Duplicate Handling

~~~text
function execute(command):
    scope = derive_scope(command.tenant, command.type)
    key = command.idempotency_key
    fingerprint = canonical_fingerprint(command.business_fields)

    record = atomic_insert_if_absent(
        scope,
        key,
        fingerprint,
        status = IN_PROGRESS
    )

    if record.inserted:
        return run_and_persist_effect(record, command)

    existing = load_record(scope, key)

    if existing.fingerprint != fingerprint:
        return CONFLICT

    if existing.status == SUCCEEDED:
        return existing.stored_result

    if existing.status == IN_PROGRESS:
        return IN_PROGRESS_WITH_OPERATION_ID

    if existing.status == UNKNOWN:
        return reconcile_before_retry(existing)

    if existing.status == FAILED_RETRYABLE:
        return retry_same_logical_operation(existing, command)

    return existing.final_result
~~~

This is conceptual pseudocode. `atomic_insert_if_absent` must be backed by a unique constraint/transaction or equivalent atomic primitive; never implement it as an unsynchronized check-then-insert.

## 25. Sample Metadata for Idempotent Automation

~~~yaml
automation_operation:
  operation_id: "<stable-logical-operation-id>"
  idempotency:
    key: "<opaque-stable-key>"
    scope:
      tenant: "<tenant-id>"
      action: "<operation-type>"
      environment: "<environment>"
    payload_fingerprint: "<canonical-hash>"
    retention_until: "<timestamp>"
  state:
    status: IN_PROGRESS
    attempt_count: 1
    created_at: "<timestamp>"
    updated_at: "<timestamp>"
    owner: "<worker-or-controller>"
    lease_until: "<timestamp>"
  effect:
    target: "<resource-or-business-object>"
    provider_reference: null
    result_reference: null
  safety:
    dry_run: true
    approval_reference: "<approval-id-if-required>"
    max_attempts: 4
    deadline: "<timestamp>"
    stop_conditions:
      - operation-outcome-unknown
      - payload-fingerprint-conflict
      - target-outside-allowlist
  audit:
    incident_reference: "<incident-id-if-applicable>"
    actor: "<service-or-user>"
~~~

This is a design template, not a mandatory schema. Never write secrets or sensitive payloads directly into the record.

## 26. Case Study A — Payment Timeout After Provider Commit

### 26.1. Failure Condition

Provider charged successfully, yet the response was lost. Worker timed out and generated a new key on retry.

### 26.2. Fix

- Generate operation ID prior to first attempt;
- Preserve the same idempotency key across retries;
- Pass key to provider if supported by contract;
- Store provider reference;
- Timeouts after request could have reached provider transition operation to `UNKNOWN`;
- Status lookup/reconciliation prior to retrying side effects.

### 26.3. Invariants

- One logical purchase produces one charge;
- `UNKNOWN` is never treated as a final failure;
- Retries never generate new keys;
- Ledger and provider states are reconciled.

## 27. Case Study B — Queue Redelivery and Consumer Crash

### 27.1. Failure Condition

Consumer wrote business state, then crashed before ack. Broker redelivered the event.

### 27.2. Fix

- Producer emits stable event IDs;
- Consumer inserts inbox record with unique constraint;
- Business update and inbox state commit in the same transaction;
- Ack after commit;
- Redelivery detects duplicate and skips repeating effects.

### 27.3. Invariants

- One event ID creates one business effect;
- Events are not lost by early acking;
- DLQs/redrives have owners and replay policies.

## 28. Case Study C — Automation Scales Replicas Repeatedly

### 28.1. Failure Condition

Job retries after timeout and runs "add 2 replicas" each time. Service scales from 4 to 6, then 8, then 10.

### 28.2. Fix

Change the operation to "ensure desired replicas = 6", read observed state, enforce min/max limits, store operation ID, and verify outcome before completing.

### 28.3. Invariants

- Desired state is 6;
- Repeated reconciliations do not add extra replicas;
- Capacity/tenant limits are never exceeded;
- Controller can resume cleanly after restart.

## 29. Case Study D — Credential Rotation Runs Twice

### 29.1. Failure Condition

Worker crashed after generating a new credential but before updating the secret reference. Retry created another credential; workloads received inconsistent versions.

### 29.2. Fix

- Stable rotation workflow ID;
- Persist credential version/reference immediately after provider creation;
- State machine: `CREATED`, `DISTRIBUTING`, `VERIFIED`, `OLD_REVOKED`;
- Retries resume incomplete steps;
- Reconcile provider and secret store prior to creating a new version;
- Revoke old credential only after rollout gates pass.

### 29.3. Invariants

- One rotation workflow does not spawn unbounded credentials;
- Every workload can resolve the active version;
- Old credentials are revoked only after transition criteria pass;
- Retries never skip verification.

## 30. Case Study E — Failover Invoked Twice

### 30.1. Failure Condition

Two automations received the alert and simultaneously promoted two different replicas.

### 30.2. Fix

- Single failover operation ID;
- Atomic claim scoped to the database cluster;
- Monotonically increasing leader epoch/fencing token;
- Verify current leader and replication lag;
- Policy-required approval;
- Status reconciliation prior to retrying promotion;
- Stop if topology or epoch is unclear.

### 30.3. Invariants

- Only one leader can commit;
- Stale fencing tokens are rejected;
- Failover retries never promote extra nodes;
- Client endpoints update in a controlled manner.

## 31. Case Study F — Replaying Incident Queue Sends Duplicate Notifications

### 31.1. Failure Condition

Operator replayed all messages after a dashboard updated slowly. Part of the batch had already succeeded and was sent again.

### 31.2. Fix

- Identify event IDs and operation statuses;
- Preview batch and expected side-effect counts;
- Replay only incomplete events or ones with safe retry semantics;
- Consumer inbox/dedup;
- Batch size/rate limits;
- Checkpoints, pause controls, and auditing.

### 31.3. Invariants

- One notification business intent does not resend outside policy;
- Replaying the same event ID causes no second side effect;
- Operators see `UNKNOWN` and cannot trigger blind replays.

## 32. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Generating new key per retry | Duplicate side effects | Keep identity tied to logical operation |
| Storing keys only in memory | State lost on restart | Durable records |
| Non-atomic check-then-act | Race between workers | Unique constraints/atomic claims |
| Treating timeouts as final failure | Duplicate charges/resources | `UNKNOWN` + reconciliation |
| Deduping by payload hash alone | Merges two valid distinct business events | Stable event/operation IDs |
| TTL shorter than retry horizon | Late duplicates execute again | Retention covering delivery/replay windows |
| Relying solely on locks | Old worker writes after lease expiry | Fencing + idempotency |
| Infinite retries | Retry storms | Budgets, deadlines, backoff, jitter |
| Retrying whole workflow | Repeats completed side effects | Durable step states |
| Deleting records then replaying | Destroys dedup evidence | Audited repair/reconciliation |
| Claiming "exactly once" without boundaries | False confidence | Define exact guarantees |
| Unbound approvals | Approving twice triggers two runs | Bind approval/operation identities |
| Omitting payload fingerprints | Key reuse with altered requests | Canonical fingerprints and conflicts |
| No status lookup | Blindly retrying `UNKNOWN` | Reconciliation path |

## 33. Observability for Idempotency

Monitor operations, not just request attempts.

### 33.1. Useful Metrics

- New logical operations;
- Attempts per operation;
- Duplicate request counts;
- Idempotency conflict counts;
- `IN_PROGRESS` age;
- `UNKNOWN` count/age;
- Reconciliation successes/failures;
- Duplicate business effects detected;
- Retry budget exhaustion;
- Expired key/replay attempts;
- Outbox lag/inbox duplicate rates;
- Workflow step retry counts.

### 33.2. Logs and Traces

Attach operation ID, attempt ID, event ID, workflow ID, and step ID. Avoid logging raw keys or sensitive payloads unnecessarily. Trace individual attempts while linking them to the same logical operation.

### 33.3. Invariant-Based Alerts

Alert when `UNKNOWN` age exceeds thresholds, `IN_PROGRESS` hangs, idempotency conflicts spike unexpectedly, duplicate business effects are detected, or outbox/inbox lag exceeds policy.

## 34. Testing Idempotency

Test suites must simulate duplicates and crash windows, not simply call a function twice sequentially.

### 34.1. Mandatory Tests by Operation Type

- Same key, same payload sent sequentially;
- Same key, same payload sent concurrently;
- Same key, different payload sent;
- Crash before side effect;
- Crash after side effect before persisting result;
- Timeout after provider commit;
- Redelivery after commit before ack;
- Lease expiration while old worker keeps running;
- Retry near record TTL expiry;
- Manual replay while operation is `IN_PROGRESS`/`UNKNOWN`.

### 34.2. Expected Assertions

- Exactly one business effect;
- Duplicates return stored result or status;
- Payload conflicts do not execute;
- `UNKNOWN` is never blindly retried;
- Stale workers cannot write with old fencing tokens;
- State recovers cleanly after restarts;
- Audit records are complete;
- Key retention spans the retry horizon.

### 34.3. Verify Tests Fail Before Fix and Pass After Fix

Prove tests fail against broken implementations or fault setups, then pass against fixed implementations. A test that always passes has not proven regression detection.

## 35. Tabletop: Automation Executes Repeatedly During an Incident

### 35.1. 40-Minute Scenario

| Time | Inject | Expected response |
| --- | --- | --- |
| 00:00 | Provider times out after committing charge | Mark `UNKNOWN` |
| 00:05 | Retry worker generates a new key | Flag identity violation |
| 00:10 | Two workers claim same operation | Atomic reservation/unique key |
| 00:15 | Worker crashes after side effect | Reconcile before retry |
| 00:20 | Queue redelivery after commit before ack | Inbox dedup |
| 00:25 | Operator proposes deleting record and replaying | Stop and require repair procedure |
| 00:30 | Idempotency TTL nearing expiry while callback delayed | Preserve appropriate retention/tombstones |
| 00:35 | Old worker lease expired yet worker keeps running | Fencing token |

### 35.2. Passing Criteria

- Learners distinguish operations from attempts;
- Preserve keys across retries;
- Block side effects on payload conflicts;
- Apply `UNKNOWN` and reconciliation;
- Prevent concurrent duplicates;
- Use workflow checkpoints;
- Enforce replay guardrails/approvals;
- Identify owners, audits, and next actions.

## 36. Idempotent Automation Acceptance Checklist

- [ ] Logical operations and execution attempts are distinguished.
- [ ] Operation ID is created before the first attempt and remains stable.
- [ ] Keys have explicit tenant/action/environment scopes.
- [ ] Same key/same payload returns stored result or status.
- [ ] Same key/different payload returns conflict without executing side effects.
- [ ] Fingerprints are canonicalized over business fields.
- [ ] Idempotency records are durably persisted.
- [ ] Atomic claims/unique constraints prevent concurrent duplicates.
- [ ] `IN_PROGRESS`, `SUCCEEDED`, `FAILED_RETRYABLE`, `UNKNOWN`, and final failures have clear semantics.
- [ ] Timeouts with potential side effects are treated as `UNKNOWN`.
- [ ] Retries preserve operation identity with budgets/deadlines/jitter.
- [ ] External provider contracts, key retention, and status lookups are verified.
- [ ] Outbox/inbox patterns synchronize database state with message delivery where needed.
- [ ] Workflows have IDs, step IDs, checkpoints, and compensation states.
- [ ] Locks/leases include fencing if stale workers could write.
- [ ] Declarative automation has desired state, diffs, and guardrails.
- [ ] Replays/manual retries enforce previews, approvals, rate limits, checkpoints, and auditing.
- [ ] TTL spans retry, callback, redelivery, and manual replay horizons.
- [ ] Secrets/PII/sensitive payloads never leak into keys/logs/artifacts.
- [ ] Metrics monitor duplicates, `UNKNOWN`, conflicts, stuck operations, and reconciliation.
- [ ] Tests cover sequential/concurrent duplicates, crash windows, and ambiguous outcomes.
- [ ] Owners, runbooks, recovery paths, and review triggers exist.

**Remember:** For automation to repeat safely, preserve one identity per logical operation, persist durable state, claim atomically, and verify business effects. Retries, redeliveries, and worker restarts must never spawn fresh operations. Timeouts where side effects may have occurred must enter `UNKNOWN` and reconciliation. For multi-step workflows, store checkpoints and per-step idempotency; for external providers, respect actual contracts and retention. "Exactly once" holds meaning only within proven boundaries; the operational goal is an effectively one-time business outcome backed by evidence and crash recovery.
