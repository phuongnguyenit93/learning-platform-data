# Session or Temporary State Lost Mid-Flight

A service may store user or job information in a session, cache, or temporary state store. For example, a shopping session holds a cart and checkout steps; a wizard saves the active step; a worker stores a checkpoint for a long-running job; a service keeps state while waiting for callbacks or dependency confirmations. This data is often placed in process memory or a fast storage tier to reduce latency.

When a process restarts, a node is lost, cache eviction occurs, TTL expires, or replication falls behind, temporary state can vanish mid-flight. Users may be logged out, carts may reset to empty, workflows may fail to resume, or workers may have to re-run tasks. A more severe risk arises when temporary state holds information needed to complete a transaction that already produced side effects in another system. In that case, losing the session can leave the application unaware of whether the operation committed.

Reliability testing must identify which state can be lost, which state must survive, how the application detects state loss, and how it recovers safely. This lesson belongs to the **Cache and Temporary State** chapter of the **Reliability Testing** module, focusing on the scenario **Session or temporary state lost mid-flight**. The objective is to design fault-injection scenarios, measure impact on business journeys, test consistency, and verify recovery evidence against SLIs/SLOs and RTO/RPO.

## 1. What Are Session and Temporary State?

**Session** is a collection of data tied to a user, client, or interaction window over a period of time. Sessions typically use a session ID or token to correlate multiple requests with the same context.

**Temporary state** is intermediate data kept to continue an operation or job, though not necessarily a long-term business record. Examples:
- A shopping cart not yet placed as an order.
- The current step in a multi-step registration flow.
- Intermediate results of a calculation.
- A checkpoint of a worker processing a batch.
- State awaiting a callback or confirmation from a dependency.
- Cached data that can be reconstructed.
- Temporary locks, leases, or markers for coordinating work.

Not all sessions are unimportant. Some temporary states can be reconstructed; others must be preserved to prevent losing progress or creating duplicate side effects. Therefore, classify them by business role and recoverability, not simply by labels like "cache" or "session."

### 1.1. Distinguishing Temporary State from Durable Data

| Data Type | Examples | Reconstructible? | Expectation When Lost |
|---|---|---|---|
| Cache with authoritative source | Product details, published configuration | Usually yes | Cache miss and reload, no data corruption |
| Interactive session | Login session, wizard state | Depends on design | Controlled recovery or prompt to re-authenticate/resume |
| Workflow state | Order processing step, awaiting confirmation | Not always | No loss of committed business state |
| Job checkpoint | Offset, batch cursor, progress marker | Recomputable if designed | Safe resume or re-run |
| Idempotency record | Processed key and result | Must not be lost prematurely | No duplicate side effects |
| Lease/lock state | Owner, token, expiry | Can be re-issued per protocol | Do not allow old owner to keep operating |
| Temporary buffer | Uncommitted intermediate data | Possibly | Discard or rebuild per explicit rules |

Key principle: data may be lost only when the system has an appropriate recovery mechanism and losing it does not violate business invariants. If state is needed to know whether a transaction committed, it must be stored with matching durability and lifecycle guarantees.

## 2. Lifecycle of Session and Temporary State

A session typically goes through these stages:

1. **Create:** server creates a session or issues a token.
2. **Read:** subsequent requests read the current state.
3. **Update:** state changes as the user or workflow advances.
4. **Persist/replicate:** data is written to storage or replicated to other nodes if architecture requires.
5. **Expire:** TTL or business policy expires the state.
6. **Invalidate:** logout, workflow completion, or admin action removes the state.
7. **Recover/recreate:** the application restores, rebuilds, or prompts the user to repeat a step.
8. **Cleanup:** expired data is purged according to policy.

Any step can be interrupted. For instance, a session update request may partially write and time out; a process may crash after committing business logic but before updating the session; the cache may evict a key right after a read; a new replica may lack the latest updates.

### 2.1. State Transitions and Invariants

Model workflows using explicit states, such as:

- CREATED
- IN_PROGRESS
- WAITING_FOR_DEPENDENCY
- COMMITTED
- COMPLETED
- FAILED
- EXPIRED

Each transition needs well-defined conditions and side effects. Sample invariants:
- One logical order has only one commit outcome.
- A workflow in COMMITTED never reverts to CREATED.
- Session expiration does not make an already committed transaction vanish.
- An old worker does not write checkpoints after losing its lease.
- An already completed step is not re-executed to create duplicate side effects.
- Status shown to the client does not claim success before the outcome is confirmed.

State-loss testing must verify invariants before and after the fault, not merely check whether the session key exists.

## 3. Where Sessions Are Stored and State-Loss Risks

### 3.1. In-Memory Within a Process

Sessions are kept in the memory of a single instance. This is fast, yet state is lost when the process restarts, crashes, redeploys, or an instance is replaced. If a load balancer routes the next request to another instance, the request may fail to find the session.

Common risks:
- Sticky sessions hide the fact that sessions exist only on one node.
- Restarting a replica wipes all sessions on that node.
- Scale-out/scale-in alters routing.
- Autoscaling or rescheduling shifts requests to new instances.
- Crashing before state is written to durable storage.

Using sticky sessions can keep requests on the same node normally, but does not guarantee recovery when a node is lost. Never treat session affinity as a durability mechanism.

### 3.2. Shared Cache or Session Store

Sessions can be stored in Redis, Memcached, or another shared store. This allows multiple instances to read the same state, yet still requires checking:
- How replication and persistence are configured.
- Whether eviction policies can remove still-needed keys.
- Whether TTLs are extended properly.
- Whether failover can lose recent writes.
- Whether reading from replicas yields stale state.
- Whether a network partition cuts a group of instances off from the store.
- Whether serialization/schema changes render old sessions unreadable.

A shared cache is not automatically a durable database. Know the exact persistence, replication acknowledgement, eviction, and recovery semantics of the technology used.

### 3.3. Client-Side Tokens or Stateless Sessions

Some systems encrypt or sign session data inside a token sent to the client. This reduces server-side session storage needs, yet state can still be lost if the client omits the token, the token expires, key rotation breaks compatibility, or the token is rejected.

If tokens carry full state, consider payload size, revocation capability, sensitive data exposure, and version handling. Stateless does not mean state cannot be lost or needs no recovery.

### 3.4. Durable Workflow Store

For critical workflows, progress state can be stored in a durable database or workflow engine. Caching can accelerate reads, while the authoritative source remains durable storage.

This architecture requires testing:
- Commit boundaries between business state and checkpoints.
- Transactional outbox/inbox if events are involved.
- Versioning or optimistic concurrency when multiple workers update state.
- Recovery when processes crash between steps.
- Idempotency when workflows resume or replay.

## 4. Causes of Session or Temporary State Loss Mid-Flight

| Cause | State-Loss Mechanism | Observable Symptoms |
|---|---|---|
| Process crash/restart | In-memory state wiped | Session misses after restart, restart events |
| Node/zone failover | Requests routed to a node lacking local state | Session not found, redirect/re-login |
| Cache eviction | Keys removed under memory policy | Rising cache misses, rising eviction counters |
| TTL expiration | Key expires before workflow finishes | Expired session, missing workflow context |
| Cache failover | New replica lacks recent writes | State rolls back to older version |
| Network partition | App cannot reach session store | Read/write timeouts, fallback path |
| Partial write | Some fields or update steps incomplete | Version mismatch, invalid state |
| Serialization/schema change | Old sessions fail decoding | Deserialization errors, incompatible version |
| Key rotation | Token can no longer be verified | Signature/key lookup failures |
| Concurrent update | Request overwrites newer state | Lost updates, version conflicts |
| Cleanup race | Cleanup job deletes keys still in use | Sessions vanish earlier than expected TTL |
| Clock/TTL issue | Clock skew or wrong TTL calculation | Premature or abnormally late expiry |

Distinguish **state loss** from **state unavailable**. During a network partition, keys may still exist even though the application cannot reach them. Safe behavior may be temporary rejection or degraded mode rather than assuming an empty session and creating fresh state.

## 5. Loss Mid-Request vs. Mid-Workflow

### 5.1. Loss Mid-Request

A request may read a session, execute part of its logic, and lose the ability to persist state. Example:
1. Read shopping cart.
2. Check inventory.
3. Call payment authorization.
4. Process crashes before writing authorization results to the workflow store.

After restart, the session may not show whether payment was authorized. If the client resends the request and the service creates a new authorization, duplicate side effects can occur.

### 5.2. Loss Across Multiple Requests

A multi-step workflow keeps state across requests:
1. User enters details.
2. System saves step 1.
3. User confirms step 2.
4. Session store fails over and loses the latest update.
5. Next request reads old state or finds no session.

The application needs deterministic behavior: restore from durable workflow state, prompt the user to continue from a valid checkpoint, or notify that the session expired. Never silently start a new workflow if doing so can create duplicate records.

### 5.3. Loss Between Workers and Background Tasks

Workers may save checkpoints after each batch. If a process crashes after side effects occurred but before the checkpoint was saved, the work may re-execute. If the checkpoint is saved before side effects, a crash can skip the work.

Commit ordering must align with semantics:
- Side effect and checkpoint inside the same transaction if on the same database.
- Outbox/inbox or idempotency when side effects happen in another system.
- Durable cursors/offsets with explicit ack rules.
- Fencing tokens so old workers cannot write after lease expiry.

## 6. Cache Miss, Eviction, and State Loss Differ

A cache miss can be normal if the cache holds only reconstructible data. Session loss can degrade UX or user progress. Workflow state loss can cause severe business errors.

Classify:
- **Expected cache miss:** read from authoritative source and repopulate.
- **Unexpected eviction:** key removed while still within its required lifetime.
- **Expired state:** TTL elapsed per policy.
- **Unavailable store:** state store unreachable.
- **Stale state:** older version read.
- **Lost committed state:** acknowledged update missing after failover.
- **Partial state:** only some fields or transitions saved.
- **Corrupt/incompatible state:** data exists but cannot be decoded or used safely.

Cache hit ratio alone does not separate these cases. Track reason codes, key classes, remaining TTL, versions, and business outcomes.

## 7. TTL and Session Renewal

TTL defines how long a key or session is retained before expiring. TTL can be fixed from creation or extended upon activity.

Clarify:
- Is TTL an idle timeout or an absolute lifetime?
- Which actions are allowed to extend TTL?
- Can an in-flight request renew a session?
- Is the session TTL longer than the workflow needs to run?
- Can cleanup jobs delete keys early due to clock skew?
- Are token expiry and session-store TTL synchronized?
- Is there a grace period or recovery path for workflows awaiting dependencies?

Idle timeout and absolute lifetime differ. Idle timeout expires after a period of inactivity; absolute lifetime expires at a hard cap from creation, even if the user remains active.

Do not extend every session indefinitely just because heartbeats arrive. That can retain unnecessary data and raise costs. Distinguish interactive sessions, running workflows, and committed business states.

## 8. Partial Updates and Concurrent Session Mutations

A session may be updated by multiple nearly concurrent requests. If both read the same version and write the entire object, the later write can overwrite the earlier request's changes.

Example:
- Request A reads cart version 10.
- Request B reads cart version 10.
- A adds an item and writes version 11.
- B updates a quantity from its version 10 copy and overwrites version 11.
- The item added by A is lost.

Safeguards:
- Version fields and optimistic concurrency control.
- Compare-and-set or atomic updates.
- Fenced locks/leases when exclusive access is required.
- Field-level merges or event logs where semantics allow.
- Transactions ensuring consistent updates.
- Idempotency keys to handle repeated requests.

Tests must dispatch concurrent requests, inject controlled delays between reads and writes, and confirm no lost updates or invalid state transitions occur.

## 9. Recovery Strategies When Sessions Are Lost

Recovery depends on state type and criticality.

### 9.1. Recreate from Authoritative Source

If state is merely a cache of durable data, the application can re-read from the database or origin service. Test for cache stampedes when many requests miss and load data simultaneously.

### 9.2. Restore from Checkpoint

If a workflow maintains durable checkpoints, the worker or service can restore the last committed step and resume. Checkpoints must be written after or atomically with side effects under a consistent protocol.

### 9.3. Re-Authenticate or Restart Session

For unrecoverable login sessions, the application may prompt users to re-authenticate. Behavior must be clear, leak no data from old sessions, and lose no already completed business transactions.

### 9.4. Reconcile Ambiguous State

If a process loses its session after calling a dependency, query the side-effect status using an idempotency key or transaction ID. Never issue a new operation before knowing whether the old one committed.

### 9.5. Fail Closed When Verification Is Impossible

If state governs access rights, ownership, or critical transactions and validity cannot be verified, reject sensitive operations or require re-verification. Creating a blank default state can lead to unauthorized access or duplicate transactions.

## 10. Designing State-Loss Test Experiments

An experiment must specify state type, storage location, fault point, and expected behavior.

Before running:
- Identify session/state key classes and authoritative data sources.
- Document TTL, version, owner, replication, and persistence policies.
- Create isolated test user/workflow/test IDs.
- Record baseline session reads/writes, cache hits/misses, and business SLIs.
- Map side-effect points and checkpoints.
- Prepare fault removal, stop conditions, and reconciliation procedures.

During execution:
- Establish a session or workflow in a known state.
- Start a request or task at an interruptible point.
- Inject the fault: process restart, key eviction, store partition, or cache failover per scenario.
- Continue the request from another instance or replacement worker.
- Observe state reads, versions, recovery paths, and side effects.
- Record timelines and correlation IDs.

After execution:
- Verify state recovered or expired according to policy.
- Reconcile transactions, events, messages, and related data.
- Check for duplicate, missing, stale, or partial states.
- Confirm users can resume or receive an appropriate message.
- Measure SLIs, RTO/RPO, and time to stable recovery.

## 11. Fault-Injection Scenario Matrix

| Scenario | How to Induce Fault in Test Environment | Expectation to Verify |
|---|---|---|
| Process restart | Restart instance holding local session | Next request recovers or reports lost session cleanly |
| Node failover | Shift routing to another replica | Sessions do not implicitly depend on local memory |
| Cache eviction | Evict test keys per policy | Cacheable state rebuilds; critical state has recovery |
| Mid-workflow TTL expiry | Control test clock/TTL | Workflow does not continue with invalid expired state |
| Cache primary failover | Switch primary or simulate node loss | Write acknowledgement and replication semantics verified |
| Network partition | Block app access to state store | Distinguish unavailable from missing; do not auto-create corrupt state |
| Partial write | Stop process mid-update | State versions and transitions are never half-applied |
| Concurrent update | Two requests update the same session | No lost updates or overwriting newer state |
| Serialization change | Read session created under old schema | Versioning or migration handles safely |
| Worker crash | Stop worker before/after side effects and checkpoints | Resume/replay neither drops nor duplicates work |
| Cleanup race | Run cleanup alongside active workflows | Do not delete state with valid leases/owners |
| Store restore | Restore snapshot or replica in test environment | RPO and consistency measured with real data |

Never inject faults against real sessions or real user data. Use dedicated test namespaces, tenants, and keys; set scope bounds, durations, and kill switches prior to injection.

## 12. Example: Checkout Session Lost After Cache Failover

Suppose a user holds a checkout session with:
- Cart ID.
- Item list.
- Shipping address.
- Idempotency key for order placement.
- State `PAYMENT_PENDING`.

The service requests payment authorization and receives a success response. Immediately afterward, the cache primary fails over before the session updates to `PAYMENT_AUTHORIZED`.

When the next request hits the new replica:
- The replica reads the old session or finds no key.
- If the application assumes payment hasn't run and re-authorizes, duplicate side effects occur.
- If the application returns success trusting client-resent data without verification, state can become corrupted.
- If the application queries the payment provider using the idempotency key, it detects the existing authorization and updates the workflow.

Safe design:
1. Store the idempotency key durably alongside the logical order ID.
2. Write transaction state to the authoritative data source.
3. On session loss, reconstruct context from the order/workflow store.
4. Query payment status via the idempotency key.
5. Transition to `PAYMENT_AUTHORIZED` only with proof.
6. Proceed to the next step idempotently.
7. Reconcile the session cache with business state.

Session caches can be reconstructed; committed authorization state must never rely solely on cache.

## 13. Metrics and Evidence to Collect

| Group | Metrics or Evidence | Question to Answer |
|---|---|---|
| Session lifecycle | create/read/update/expire/invalidate counts | At which stage was the session lost? |
| Store health | availability, latency, timeout, failover events | Was the state store unavailable or did it lose data? |
| Cache | hit/miss, eviction, memory pressure, key age | Was the key evicted or did TTL expire? |
| Replication | lag, acknowledged writes, failover position | Was the latest update replicated? |
| State version | version, update conflicts, schema version | Was there stale or partial state? |
| Workflow | state transitions, checkpoints, resume counts | From which valid step did the workflow resume? |
| Business | order/payment/job status, duplicates/missing | Were side effects lost or duplicated? |
| User journey | success rate, session resets, re-auth rate | How were users affected? |
| Queue/worker | redelivery, offset, checkpoint age | Was background work safely reprocessed? |
| Recovery | detection, restore, first success, stable window | What were actual RTO and recovery duration? |
| Data integrity | reconciliation mismatches, invariant violations | Is post-recovery state accurate? |

Every event should carry UTC timestamps, Run ID, anonymized session/workflow IDs, instance ID, state version, and correlation ID. Never log session secrets, access tokens, or sensitive payloads. When tracing keys, use test identifiers or hashes compliant with data policies.

## 14. Pass Criteria and Stop Conditions

Define pass criteria by state category:

**For reconstructible cache**
- Cache misses do not corrupt data.
- Authoritative source returns accurate results.
- Cache stampede is controlled.
- Latency and error rates return to targets after warm-up.

**For interactive sessions**
- Sessions recover or expire per explicit policy.
- Users are never attached to someone else's session or data.
- Re-authentication does not duplicate side effects.
- Notifications and workflow continuation paths remain consistent.

**For workflow/business state**
- No committed transactions lost.
- No duplicate side effects created.
- Resumes from a valid checkpoint.
- State transitions obey invariants.
- RPO/RTO meet approved targets.

Stop conditions may include:
- Cross-session access or data leakage detected.
- Duplicate or missing business side effects.
- Invalid state transitions.
- State store breaches safety thresholds.
- Fault escapes test namespace or tenant.
- Unable to remove fault or safely reconcile data.
- Critical SLIs breach configured stop thresholds.

Do not treat the mere reappearance of a session key as sufficient to pass. Verify accurate state, correct ownership, valid version, and safe workflow continuation.

## 15. Experiment Specification Template

The YAML template below tests checkout session loss after cache failover. Values are examples; replace them with your test environment's configuration and thresholds.

~~~yaml
experiment_id: REL-TEMP-STATE-006
scenario: checkout-session-loss-during-payment
objective: Verify workflow recovery when temporary session state disappears

test_scope:
  tenant: reliability-test-tenant
  workflow: checkout
  session_namespace: test-session-namespace
  state_store: shared-session-cache

preconditions:
  - Durable order state is available
  - Payment provider supports idempotency lookup
  - Test session and logical order IDs are unique
  - Baseline session and business SLI are recorded
  - Fault removal and reconciliation steps are prepared

initial_state:
  session_state: PAYMENT_PENDING
  order_state: PAYMENT_PENDING
  idempotency_key: test-order-key-006

injection:
  type: cache-primary-failover
  timing: after-payment-authorization-before-session-update
  target: test-session-namespace
  duration_seconds: 60

hypothesis:
  - Session may be missing or stale after failover
  - Durable order state remains authoritative
  - Payment authorization is not duplicated
  - Workflow reconstructs state using the logical order ID
  - User journey resumes or returns a clear recoverable response

observations:
  - session_read_miss
  - session_eviction_count
  - state_store_failover_event
  - replication_lag
  - session_state_version
  - workflow_resume_count
  - payment_authorization_count
  - duplicate_side_effect_count
  - reconciliation_mismatch_count
  - checkout_success_rate
  - recovery_duration

acceptance:
  - No cross-session data exposure
  - No duplicate payment authorization
  - No committed order state is lost
  - Workflow resumes from a valid state
  - Session recovery behavior follows the documented policy
  - Critical journey returns to the approved SLO

stop_conditions:
  - Cross-tenant or cross-user state is observed
  - Duplicate or missing business side effect is detected
  - State invariant is violated
  - Fault escapes the isolated namespace

recovery:
  - Remove injected cache fault
  - Reconcile session with durable workflow state
  - Verify payment status using the idempotency key
  - Confirm stable session and business SLI window

evidence:
  - Cache and replication events
  - Session lifecycle logs with test identifiers
  - Workflow transition audit
  - Payment provider test audit
  - Transaction reconciliation report
  - UTC timeline and run manifest
~~~

Manifests must specify the state store, durability semantics, TTL, replication policy, schema version, and fault mechanism. Do not assume all cache failovers lose the same amount of data; measure actual replication positions.

## 16. Interpreting Results and Classifying Failures

Outcomes fall into categories such as:

- **Expected expiration:** session expired per policy; app prompts for a new session or controlled re-authentication.
- **Recoverable cache miss:** cache key lost, but authoritative source rebuilds state accurately.
- **State store unavailable:** data may still exist but is unreachable; app switches to appropriate degraded behavior.
- **Stale state:** replica returns an older version; inspect read consistency and replication lag.
- **Lost acknowledged write:** app acknowledged a write, yet after failover data is missing; evaluate durability contracts and RPO.
- **Partial update:** part of state changed while transition remained incomplete; requires rollback or reconciliation.
- **Duplicate side effect:** workflow replay recreates transactions or jobs.
- **Unrecoverable workflow:** neither checkpoint nor authoritative source exists to determine the next step.
- **Schema incompatibility:** old state cannot be read after deployment.
- **Cleanup race:** purge job deleted an active session.

Reports must separate root cause, user impact, data impact, and recoverability. A cache miss can be expected; losing an acknowledged write is typically a far more serious durability issue.

## 17. Common Mistakes

- **Treating every session as disposable cache:** workflow or idempotency state may require durability.
- **Relying on sticky sessions:** requests shift across nodes during failovers.
- **Using cache as authoritative source for critical transactions:** evictions or failovers can lose state.
- **Unbounded TTL extensions:** retains state too long or keeps sessions alive beyond policy.
- **Failing to separate missing from unavailable:** creates fresh state when the store is simply disconnected.
- **Updating session after side effects without recovery:** crashes leave business outcomes ambiguous.
- **Checkpointing before side effects:** work can be skipped if the process crashes.
- **Checkpointing after side effects without idempotency:** replays can create duplicates.
- **Ignoring concurrent updates:** old requests overwrite newer state.
- **Not versioning session schemas:** deployments break compatibility with existing sessions.
- **Checking key existence only:** fails to verify contents, versions, ownership, and business invariants.
- **Skipping replication lag and acknowledged-write checks:** misses data loss during failover.
- **Not testing cache stampedes:** concurrent misses surge load to the authoritative source.
- **Skipping post-recovery reconciliation:** workflows appear normal while underlying data remains wrong.

## 18. Session and Temporary State Loss Testing Checklist

- [ ] Classified caches, sessions, workflow states, checkpoints, and idempotency records.
- [ ] Defined authoritative data sources and durability contracts for each type.
- [ ] Documented TTL, idle timeout, absolute lifetime, and renewal policies.
- [ ] Identified local memory, shared stores, tokens, or durable workflow stores.
- [ ] Tested process restarts, node failovers, evictions, TTLs, and store partitions.
- [ ] Tested stale reads, partial writes, and concurrent updates.
- [ ] State transitions have explicit versions and invariants.
- [ ] Side effects and checkpoints have matching transactions/idempotency/reconciliation.
- [ ] Do not create fresh sessions when the state store is merely unavailable without verification.
- [ ] Cache misses and recovery do not trigger cache stampedes.
- [ ] Session isolation prevents cross-user/cross-tenant access.
- [ ] Session schemas and key rotation maintain required compatibility.
- [ ] Reconciled transactions, messages, workflows, and duplicate/missing side effects.
- [ ] Measured SLIs/SLOs, RTO/RPO, and recovery stability windows.
- [ ] Evidence includes Run ID, timestamps, state versions, and safe correlation IDs.
- [ ] Stop conditions and fault removal procedures are prepared.

## 19. Key Takeaways

Sessions and temporary state can be lost during process restarts, node failovers, cache evictions, TTL expirations, network partitions, or interrupted updates. Impact depends on the state's role: caches can be reconstructed, interactive sessions may require re-authentication, and critical workflow or idempotency state must have reliable recovery sources.

Define the state lifecycle, authoritative source, commit boundaries, TTLs, and replication semantics. Inject faults mid-request or mid-workflow, then verify state versions, transactions, side effects, ownership, and user experience. Declare recovery successful only when data is accurate, no operations are duplicated or lost, and SLIs/SLOs plus RTO/RPO meet defined targets.
