# Emergency action expiry — Expiration of emergency actions and grants

## 1. Objectives and scope

In the **Emergency Actions** chapter, an emergency action is a special operation permitted during an incident: temporarily opening operational permissions, allowing an approval step to be bypassed, raising processing limits, or enabling a scoped remediation mechanism. This mechanism is often called **break-glass** — using exception permissions to resolve an emergency situation.

**Emergency action expiry** is the design that ensures an exception remains effective only during the authorized time window. Once the window ends, new operations must return to normal business rules. Revocation must not depend entirely on someone remembering to close permissions or a background job running on time.

This lesson falls within the business logic protection scope of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is preserving business invariants when exceptions apply: valid states, object-level authorization, transactions, idempotency, and resilience against workflow abuse.

After this lesson, you can:

- Distinguish exception grant usage lifetime, processing start deadline, and task completion deadline.
- Represent time limits as data verifiable at the point where business effects arise.
- Handle contention among usage, revocation, extension, and expiration.
- Prevent caches, queues, retries, or idempotency keys from resurrecting expired grants.
- Build tests and operational procedures for when cleanup mechanisms or time sources fail.

## 2. Scenario: emergency permission lasts longer than intended

An e-commerce system has refund rules:

- Staff may operate only on orders within their assigned tenant and scope.
- Large refunds require two independent approvers.
- Total refunded amount plus reserved refund amount must not exceed total paid amount.

During an incident, the operations team opens an exception grant for employee A to temporarily bypass the second approval step. This grant applies only to tenant T, the affected order set, and the time window from `10:00` to before `10:15` UTC.

The initial design stores a flag:

```text
emergency_refund_enabled = true
```

A scheduler is expected to flip the flag to `false` at `10:15`. However, the scheduler stops, a cache holds the stale value, or a worker already picked up a message before the grant closed. By `11:00`, the employee is still issuing refunds via the exception flow.

This is a business logic flaw even though every request uses HTTPS and input data has been validated. The condition allowing approval bypass is no longer true, yet the system still applies the exception grant.

The proper requirement must be:

> Every use of an exception must prove the grant is still valid at the specified checkpoint, for the right subject, right object, right action, and right exception scope.

An exception to skip one approval step does not implicitly allow altering payment amounts, acting on another tenant, or bypassing total refund caps.

## 3. Distinguishing types of expiration

The word “expiration” easily hides several distinct meanings. Before implementing, name each milestone explicitly.

| Milestone or time window | Meaning | After expiration |
| --- | --- | --- |
| `request_expires_at` | Deadline to process an unapproved grant request | To proceed, a new request must be submitted or reviewed per policy |
| `not_before` | Earliest time a granted permission may be used | Before this point, the grant is not yet effective |
| `expires_at` | End time for using the exception grant | No further operations relying on this grant may be accepted |
| `start_deadline` | Cutoff to begin an already-created task | Workers must not start the task after this milestone |
| `completion_deadline` | Cutoff to complete a specific workflow | Execute the defined stop, cancel, or reconciliation policy |
| Audit retention period | How long evidence is kept | Does not govern exception usage authority |

A non-expired proposal does not mean a grant has been issued. Nor is a task accepted before grant expiration automatically allowed to run indefinitely.

### 3.1. Half-open validity interval

Use the convention:

```text
not_before <= authority_now < expires_at
```

`authority_now` is time obtained from the authoritative source specified by the system. At exact `expires_at`, the grant has already expired. This convention avoids ambiguity over `<=` at the boundary and prevents two adjacent intervals from both accepting the same boundary timestamp due to differing interpretations.

Example:

```text
not_before = 2026-11-22T10:00:00Z
expires_at = 2026-11-22T10:15:00Z

10:14:59.999Z -> may still be valid if other conditions hold
10:15:00.000Z -> expired
10:15:00.001Z -> expired
```

Compare only on absolute instants. The UI may render local time, but must never send a timezone-less time string to decide authority.

### 3.2. Choosing the validity decision point

“Must refund before `10:15`” can have at least three interpretations:

1. The request reaches the API before `10:15`.
2. The exception grant is checked at the operation acceptance step inside the transaction before `10:15`.
3. The payment provider actually executes the refund before `10:15`.

These three conditions are not equivalent. Network latency, lock waits, and queues can widen the gap between them.

The running example uses the second policy: **the authorization point is the final permission check at the operation acceptance step, after acquiring required locks**. A decision becomes an accepted record only if the transaction commits successfully. Accepted operations may proceed under the task's own policy; reusing the grant for new operations is forbidden after the cutoff.

This policy does not guarantee transaction commit or external effects occur before `expires_at`. If the business requires a strict completion cutoff, add a deadline and enforcement mechanism on the effect-execution side. A database transaction cannot form an atomic commitment with an independent payment service.

## 4. Business invariants to preserve

Do not start from the scheduler. Start from conditions that must always hold.

### 4.1. Conditions for using an exception grant

For grant `g`, actor `a`, resource `r`, action `x`, and decision instant `t`:

```text
canUseEmergency(g, a, r, x, t) =
    g.lifecycle_state == ACTIVE
    AND g.not_before <= t
    AND t < g.expires_at
    AND g.revoked_at IS NULL
    AND a.id == g.subject_id
    AND a.tenant_id == g.tenant_id == r.tenant_id
    AND x in g.allowed_actions
    AND r in g.resource_scope
    AND current mandatory conditions for actor remain satisfied
    AND usage limit of g has not been exceeded
```

`subject_id` is the subject receiving the grant, not the approver. `resource_scope` may be a fixed set of IDs or a versioned scope policy. If using dynamic filters, specify clearly whether newly created objects automatically fall into scope.

### 4.2. Invariants not masked by exceptions

For the refund example:

```text
refunded_amount + reserved_refund_amount <= captured_amount
refund_amount > 0
refund_currency == payment_currency
order.tenant_id == grant.tenant_id
order.state permits refund
```

The permission to “skip the second approver” replaces only that exact condition. Every remaining condition must still be checked server-side within the same concurrency-protected write flow.

### 4.3. Expiration and granting invariants

- Every grant must have a finite `expires_at`; never accept `null` to mean indefinite.
- `expires_at > not_before` and validity duration must not exceed the limit defined by server policy.
- Duration is enforced by the server; the client cannot pick a TTL exceeding policy.
- Grant proposals must bind to specific scope, recipient, and duration. Changing these details after approval must follow the corresponding approval process.
- Revoked or expired states must never transition back to `ACTIVE` merely because an old request is replayed.
- When quotas apply, checking and recording usage must be atomic with accepting the operation.

In a hypothetical design, policy might allow each grant to last at most 15 minutes and an entire incident window at most 60 minutes from first activation. This is a configuration example, not a universal limit. The goal of cumulative caps is to prevent chains of short extensions from turning an exception into permanent privilege.

## 5. Data model and state machine

A grant should be a dedicated record with its own identity and approval evidence. Avoid attaching an unexpiring flag directly to user accounts.

```text
EmergencyGrant
  id
  incident_id
  tenant_id
  subject_id
  allowed_actions
  resource_scope
  reason
  approval_id
  policy_version
  lifecycle_state
  not_before
  expires_at
  revoked_at
  revoked_by
  version
  created_at
```

`version` supports detecting concurrent updates and identifying which version a decision used. For usage count, monetary amount, or resource-type caps, add limit data and counters protected inside the transaction; a `version` column alone does not protect quotas.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> ACTIVE: Approval and activation
    REQUESTED --> REJECTED: Rejected
    REQUESTED --> CANCELLED: Proposal cancelled
    REQUESTED --> REQUEST_EXPIRED: Approval deadline elapsed
    ACTIVE --> REVOKED: Revoked prior to expiration
    ACTIVE --> EXPIRED: authority_now >= expires_at
    REJECTED --> [*]
    CANCELLED --> [*]
    REQUEST_EXPIRED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

`ACTIVE` here indicates the grant has been activated in its lifecycle, not a conclusion that the grant is usable at every moment. If `not_before` lies in the future, the time predicate must still reject usage.

### 5.1. Stored state vs. effective validity

A record may still store `lifecycle_state = ACTIVE` before a background job transitions it to `EXPIRED`. The backend must still reject if `authority_now >= expires_at`.

```text
Effective validity = lifecycle state + time + scope + current permissions
```

Workers transitioning expired state only make data and UI easier to monitor. They are not the sole security boundary.

### 5.2. Revocation and expiration are two distinct events

- **Expiration:** the approved time window ends.
- **Revocation:** an authorized person or system actively cuts off the permission early.

Store `revoked_at` and reason separately for investigation. Do not rewrite `expires_at` into the past and erase evidence of the original deadline and revocation action.

### 5.3. Extension is a new authority decision

An extension API must check that the actor has permission to extend, the grant matches the tenant, the reason remains valid, approval requirements are satisfied, and total cumulative duration limits are met. Do not let the subject self-extend merely because they currently hold usage permission.

Two common approaches exist:

| Approach | Management style | Points to control |
| --- | --- | --- |
| Successive new grant | Issue a new record referencing the prior grant | Prevent overlapping grants from doubling quotas; enforce whole-incident cap |
| Extend active grant | Update deadline and increment `version` in transaction | Check current validity under lock; retain full old deadline, new deadline, and approval |

In both approaches, expired or revoked grants must not be revived via the extension endpoint. Re-granting must go through a new granting workflow.

## 6. Checkpoints and transaction design

### 6.1. Place checks where effects are accepted

A UI countdown only assists users. Nor does an API gateway have enough information to replace business checks on orders, quotas, and grant versions.

```mermaid
sequenceDiagram
    actor Operator as Employee
    participant API as Business API
    participant DB as Database
    participant Worker as External-Effect Worker

    Operator->>API: Refund request + grantId + idempotencyKey
    API->>DB: Begin transaction, lock grant and order
    API->>DB: Sample time after acquiring locks
    API->>DB: Check validity, scope, and invariants
    alt Grant still valid and request valid
        API->>DB: Reserve amount + record operation + audit + outbox
        API->>DB: Commit
        API-->>Operator: Operation accepted
        Worker->>DB: Read task and separate deadline
        Worker->>Worker: Execute with operation's idempotency key
    else Expired or conditions violated
        API->>DB: Roll back business changes
        API-->>Operator: Reject and record appropriate reason
    end
```

The default path uses the normal approval workflow when no grant is present. If the client explicitly sends an expired grant, return a clear error; do not silently downgrade to another flow and report success, misleading operators about which authority was used.

### 6.2. Java example with clear transaction boundaries

The snippet below illustrates a Java service using transactions and repositories with explicit locking contracts. Domain classes, repositories, and validators are components of a hypothetical application, not a copy-pasteable library API.

```java
@Transactional
public AcceptedRefund acceptEmergencyRefund(
        Actor actor, EmergencyRefundCommand command) {

    // Only return an operation the current actor is permitted to view.
    // Same key with different content must return conflict.
    var previous = operations.findAuthorizedReplay(
            actor, command.idempotencyKey(), command.fingerprint());
    if (previous.isPresent()) {
        return previous.get();
    }

    // Usage, revocation, and extension flows must coordinate
    // using the same locking mechanism or equivalent concurrency control.
    EmergencyGrant grant = grants.lockByIdAndTenant(
            command.grantId(), actor.tenantId());
    Order order = orders.lockByIdAndTenant(
            command.orderId(), actor.tenantId());

    // May have waited on locks while a duplicate request committed.
    previous = operations.findAuthorizedReplay(
            actor, command.idempotencyKey(), command.fingerprint());
    if (previous.isPresent()) {
        return previous.get();
    }

    // Perform checks that may take time before the decision point.
    authorization.requireCurrentActorEligibility(actor);
    authorization.requireGrantScope(grant, actor, order, "REFUND");
    refundRules.requireEmergencyRefundAllowed(order, command.amount());

    // Sample clock after waiting on locks, right before accepting the operation.
    // Do not take time from the request or from transaction start.
    Instant decisionAt = databaseTime.wallClockNow();

    if (grant.state() != GrantState.ACTIVE
            || grant.revokedAt() != null
            || decisionAt.isBefore(grant.notBefore())
            || !decisionAt.isBefore(grant.expiresAt())) {
        throw new EmergencyGrantNotEffectiveException();
    }

    // Operations from here write only internally; do not call payment provider.
    // Quota or unique constraint violations must roll back everything.
    grants.consumeQuota(grant, command.amount());
    orders.reserveRefund(order, command.amount());

    AcceptedRefund accepted = operations.insertAccepted(
            actor,
            command,
            grant.id(),
            grant.version(),
            decisionAt);

    audit.appendEmergencyRefundAccepted(accepted, grant, actor);
    outbox.appendRefundRequested(accepted);
    return accepted;
}
```

Conditions accompanying the example:

- `lockByIdAndTenant` acquires a write lock on the appropriate record; scope checks do not rely solely on a client-supplied `grantId`.
- Concurrent requests using the same grant are serialized via the grant lock. Multi-lock flows must enforce a consistent lock ordering to reduce deadlock risk.
- Re-reading idempotency after acquiring locks requires an isolation level and read mode that sees newly committed transactions; for example, `READ COMMITTED` behavior in PostgreSQL. Do not assume every isolation level behaves this way.
- A unique constraint is required for the idempotency key scope, such as `(tenant_id, actor_id, operation_type, idempotency_key)`. Requests racing via a different grant can still hit a unique conflict; the losing transaction must roll back and be handled as replay or conflict afterward.
- `reserveRefund` includes reserved amounts in the invariant check, so two workers cannot consume the same refundable balance.
- Scope and domain checks waive only the specific approval step granted an exception. Order state, currency, and amount checks remain mandatory.
- Success decision audit and outbox are written in the same transaction. Denial logs require an appropriate separate write path because data inside a rolled-back transaction is not persisted.
- The source determining the actor's current permissions requires its own consistency rules. Locking a grant does not automatically synchronize with role changes in an external identity system.

### 6.3. Choosing an authoritative time source

If the database serializes grant usage and revocation, database time can be used for the decision point. In PostgreSQL, distinguish transaction start time, statement start time, and actual wall-clock time at sampling. In a design requiring a check after lock wait, an adapter can sample via:

```sql
-- Run after acquiring required locks.
SELECT clock_timestamp() AS decision_at;
```

Do not substitute a value captured at request start or transaction start and then wait minutes for a lock. When using a different DBMS, choose a mechanism with matching time semantics.

Absolute time across machines still depends on clock synchronization. Monitor drift, backward clock jumps, and time source errors. If reliability falls outside policy thresholds, temporarily reject new exception operations and require operator intervention. A record already marked `EXPIRED` must never revert to `ACTIVE` if the clock steps backward.

Monotonic clocks suit measuring local durations, timeouts, or wait intervals; they do not directly replace UTC timestamps stored and compared across multiple processes. Choosing the database as the time source also does not by itself resolve all scenarios where the clock jumps backward before expiration state is saved; that risk must be controlled via time infrastructure and operational policy.

### 6.4. Contention with revocation

If a grant-usage request holds the lock first, a revocation request may wait. If the operation is accepted and commits before revocation acquires the lock, it precedes revocation in the system's decision order.

Conversely, if revocation writes state and commits first, the subsequent usage request must read the new state and be rejected. Never promise “revocation immediately stops all in-flight external effects” if the architecture only blocks subsequent usage decisions.

Keep transactions short, set lock timeouts, and never call external services while holding locks. These practices prevent revocation from being delayed by a slow request.

## 7. In-flight requests and queues

### 7.1. Intake at the API is not necessarily business acceptance

An API might merely enqueue a message. In that case, returning `202 Accepted` does not prove the exception was checked at the point of effect.

Choose explicitly between two contracts:

| Contract | Point where authority is consumed | What must the worker do? |
| --- | --- | --- |
| Business acceptance at API | API checks grant, reserves quota, and creates durable operation in transaction | Process the exact accepted operation under separate deadlines and cancellation policy |
| Business acceptance at worker | API only accepts a pending command | Worker re-checks current grant, permissions, scope, quota, and time before accepting |

Never treat the API as having accepted—skipping worker checks—while failing to reserve quota or persist a durable decision at the API.

### 7.2. A concrete timeline

```text
10:14:50  API enqueues request
10:15:00  Grant expires
10:15:20  Worker receives message
```

- Under worker-side acceptance: reject using the expired grant.
- Under API-side acceptance: proceed only if a committed operation exists, quota was reserved, and policy allows completing work after grant expiration.

Messages should reference `operation_id`; never let workers trust a client- or producer-populated field like `emergencyAuthorized: true`.

### 7.3. Long-running work and multi-step operations

For multi-step jobs, permission to start does not implicitly permit every subsequent action. Determine:

1. Which step is a new business effect requiring the grant again.
2. Which step merely finishes an already-accepted operation.
3. When stopping mid-way, what state data and external systems are left in.
4. Whether separate deadlines, checkpoints, safe cancellation, or compensation exist.

For instance, finishing sending one already-accepted refund differs from spawning 1,000 new refund commands from the same job. If each row in a batch is a new decision, each row must be checked against defined policy; do not let one pre-cutoff click “freeze” authority for an entire multi-hour batch.

If the system requires blocking external effects after a hard cutoff, the receiving side must support deadline checks or an equivalent mechanism. A single check at the producer is insufficient to guarantee that.

## 8. Caches, tokens, and multiple instances

### 8.1. Cache TTL is not grant expiration

A cache with a 5-minute TTL must not turn a grant expiring in 30 seconds into authority usable for 5 more minutes.

If a cache stores only grant data, checkpoints must still compare `expires_at` against an appropriate time source. Cache TTL can be bounded by the grant's remaining lifetime to reduce stale data, though that does not fully solve early revocation.

Caching an `allow = true` decision is especially dangerous because that result typically strips out time conditions and policy versions. For high-impact emergency operations, prefer reading authoritative state at the acceptance step. If a bounded revocation delay is accepted, specify that bound explicitly and monitor it.

Never use a potentially lagging read replica to offer immediate revocation guarantees when the design requires reading latest state from the writer.

### 8.2. Signed tokens still require business authorization checks

A valid signature only proves data was not tampered with under that signing scheme. It does not prove the grant has not been revoked, the actor remains eligible, or the order still falls within allowed scope.

If issuing exception tokens:

- Token expiration must not exceed the grant's `expires_at`.
- Bind exact subject, tenant, audience, action, and grant identifier.
- Apply the grant's expiration rules at the decision point; never silently add token validation clock skew leeway onto business authority limits.
- Use online checks or revocation mechanisms meeting business requirements when early cutoff is needed.
- Keep the operation's idempotency key separate from the token identifier.

Never allow the browser to generate or extend deadlines, even if the UI can submit `expires_at` as a proposal.

### 8.3. Distributed locks and fencing

If implementing via leases or distributed locks, lease expiration does not guarantee the old process stopped running. A paused process can wake up and continue using stale data.

Fencing tokens work only when the effect-applying side stores and compares the token, rejecting older tokens. Incrementing a `version` number in a message that downstream ignores provides no protection. If downstream lacks support, an authoritative write point or alternative effect design is needed to achieve the desired guarantee.

## 9. Idempotency when the grant has expired

Expiration and retries commonly intersect when responses are lost:

```text
10:14:58  Operation R is accepted and committed
10:14:59  Response to client is lost
10:15:00  Grant expires
10:15:05  Client resends same idempotency key
```

If the retry truly matches operation R, the system may return R's status after verifying the current actor is permitted to read it. This is returning the outcome of an existing decision, not using the grant to create a new effect.

| Case | Expected behavior |
| --- | --- |
| Same key, same content, operation committed | Return old operation; do not reserve quota or refund again |
| Same key but changed amount, order, or grant | Return conflict; do not treat as valid retry |
| Same key but no accepted operation yet | Evaluate as new request; reject if grant expired |
| Operation in progress | Return in-progress status or polling endpoint; do not create a second record |
| Actor no longer permitted to view operation | Do not disclose outcome merely because client knows the key |
| Provider returns error unclear whether refund ran | Reconcile by operation and provider idempotency key before resending |

Fingerprints must be computed server-side from canonicalized business content, covering fields capable of changing request meaning. Never trust a client-supplied fingerprint as proof of a duplicate request.

Idempotency record retention may need to exceed grant lifetime because retries, reconciliation, and late responses still happen afterward. Grant expiration is not a reason to immediately delete deduplication evidence.

A denial error prior to creating an operation must also never turn into a successful effect simply by retrying. If policy permits caching denial outcomes by key, specify clearly that clients must use a new key when modifying the request or receiving a new grant.

## 10. Configuration expiration and restoring normal policy

Not every emergency action is an account grant. Some are temporary configuration changes, such as raising limits or enabling an incident handling route.

A sound design typically models exceptions as a time-bounded overlay:

```text
effective_policy(resource, now) =
    active_emergency_overlay(resource, now), if present and valid
    current_baseline_policy(resource), in all remaining cases
```

Upon expiration, the system reads the current baseline policy. It does not need to rely solely on a job “writing back” an old value.

Example:

```text
10:00  Baseline limit: 20 million
10:05  Emergency overlay: 50 million, expires 10:20
10:10  Baseline policy validly updated: 30 million
10:20  Overlay expires -> 30 million applies
```

If a recovery job hardcodes “20 million” captured from a `10:05` snapshot, it can overwrite the valid `10:10` update.

When forced to mutate an external system that lacks overlay support:

1. Store the change ID, before version, and after version.
2. During recovery, verify the target is still at the version produced by the emergency action.
3. Use conditional updates, such as compare-and-set or ETag, if the target supports them.
4. If newer changes occurred, flag a conflict and route to a documented resolution workflow.
5. Continue blocking exception usage past the deadline at points you control, even if external cleanup is unfinished.

Grant expiration also does not undo completed effects. An executed refund, deleted record, or sent notification needs its own remediation workflow if business rules require it; never assume transitioning a grant to `EXPIRED` reverses them.

If the emergency action freezes or isolates a resource, define the target state upon expiration. Transitioning to a “pending review” state rather than auto-reopening may be needed. Command-issuance authority lifetime and protection-measure duration are two separate properties.

## 11. Expiration jobs, audit, and observability

### 11.1. Background jobs must be safely repeatable

A background job can transition overdue grants via a conditional statement:

```sql
UPDATE emergency_grant
SET lifecycle_state = 'EXPIRED',
    version = version + 1
WHERE lifecycle_state = 'ACTIVE'
  AND expires_at <= clock_timestamp()
RETURNING id, expires_at, version;
```

This is a PostgreSQL example illustrating state transition. For large tables, process in bounded batches matching the system's locking strategy. If emitting audit or notifications from returned rows, write to an outbox in the same transaction and use stable event identifiers so consumers deduplicate safely.

Re-running the job must not replay business effects or turn a revoked grant into expired. A delayed “expired” notification must never cause the backend to keep allowing grant usage.

### 11.2. Audit must suffice to reconstruct decisions

For an accepted operation, store at minimum:

- `grant_id`, `grant_version`, `incident_id`, and approval reference.
- Executing actor, tenant, action, target object, and applied scope.
- `decision_at`, `not_before`, and `expires_at` used in the decision.
- `operation_id`, correlation ID, and accept or deny outcome.
- Policy version, quota changes, and evidence of bypassing only the granted exception step.

Separate when an event occurred from when the system observed it or a background job recorded it. An event processed at `10:15:30` may describe a grant that expired at `10:15:00`.

Never log raw tokens, secrets, or full sensitive payloads. Audit also needs access control, retention, and tamper detection appropriate to system requirements.

### 11.3. Metrics to monitor

| Metric | Operational question |
| --- | --- |
| Active grants by duration and state | Are any exceptions living longer than expected? |
| Requests rejected due to expiration | Are there stale clients, delayed queues, or permission probing? |
| Expiration state write latency | Is the cleanup job operating? |
| Decisions accepted with `decision_at >= stored expires_at` | Are there invariant violations or time data bugs? |
| Age of pending operations and jobs past deadline | Did exceptions end while tasks remain stuck? |
| Extension count and cumulative exception duration | Is an extension chain turning into permanent privilege? |
| Clock skew and lock wait times | Are time sources or contention weakening guarantees? |

Metrics of effects occurring after `expires_at` must be read against the chosen contract. Under accept-before-cutoff and complete-after, that can be valid behavior. The metric **new decisions accepted after expiration** directly tests this lesson's invariant.

## 12. Logic attack test matrix

Testing must not only call endpoints at ordinary times. Control time and concurrency ordering to hit exact boundaries.

| Scenario | How to set up | Result to prove |
| --- | --- | --- |
| Before start time | Set `now < not_before` | Rejected, no quota reserved, no effect outbox emitted |
| Immediately before expiration | Set `now = expires_at - 1 ms` per system precision | Accepted if all other conditions hold |
| Exact expiration timestamp | Set `now = expires_at` | Exception usage rejected |
| Scheduler stopped | Leave stored state `ACTIVE`, advance clock past deadline | API and worker still reject new operations |
| Lock wait exceeds deadline | Hold lock, send request before deadline, release lock after deadline | Decision time sampled after lock wait; request rejected |
| Concurrent revocation and usage | Control which transaction acquires lock first | Result matches published decision order |
| Concurrent extension and expiration | Attempt extending expired grant under lock | Grant not revived; approval evidence preserved |
| Self-modify expiration | Send far-future `expires_at` or backdated client clock | Server does not extend authority from client data |
| Use grant across tenants | Keep valid grant, swap target to another tenant | Rejected by object-level authorization |
| Exceed action scope | Keep refund grant, invoke price-edit action | Unapproved action rejected |
| Exceed total refund cap | Two concurrent requests compete for final balance | Total refunded and reserved never exceeds paid amount |
| Stale permission cache | Delay invalidation when grant expires or is revoked | Never exceeds published bound; online check model rejects |
| Late queue processing | Deliver message after expiration | Matches API- or worker-acceptance contract; never infers permission from message |
| Post-expiration retry | Resend key and fingerprint of committed operation | Returns old operation, creates no new effect |
| Duplicate key with altered payload | Change amount, order, or grant | Conflict, never returns result of another request |
| Crash after commit, before response | Commit operation then drop connection | Retry finds prior operation and does not consume quota twice |
| Provider timeout | Simulate lost response after provider may have processed | Reconcile via operation; never arbitrarily send a new refund |
| Backward clock jump | Simulate unreliable time source | Does not revive finished grants; applies faulty-clock policy |
| Recovery overwrites newer change | Update baseline or target system while exception is active | Expired overlay uses new baseline; conditional update detects conflict |

For time boundary tests, inject a fake clock into domain checks. For lock and transaction tests, run integration tests against real database behavior. Unit tests that only mock repositories do not prove lock wait ordering, isolation, or unique constraint atomicity.

Do not use long `sleep` calls hoping a race occurs. Use barriers, latches, or transaction coordination mechanisms to establish repeatable ordering. Database timestamp precision must also be reflected in boundary tests.

## 13. Operational handling when expiration fails

If the UI still displays a grant as active past its deadline, first determine whether display data is merely lagging or the backend is actually still permitting usage.

1. **Verify enforcement points.** Check whether a post-expiration request is rejected at the backend; inspect `decision_at`, `expires_at`, and the time source.
2. **Isolate misbehaving paths.** Inspect direct APIs, workers, batch jobs, caches, tokens, and internal admin paths. Do not check just one endpoint.
3. **Stop new exception decisions if violated.** Use revocation or a prepared emergency kill switch for the exception path, preserving investigation trails.
4. **Classify in-flight operations.** Distinguish those accepted before expiration, not yet accepted, and unknown external outcomes.
5. **Restore data sync and scheduler.** Run conditional expiration jobs; never delete grants, audit logs, or idempotency records.
6. **Reconcile impact.** For operations potentially accepted erroneously after expiration, identify targets, amounts, actors, and remediation steps per procedure.
7. **Fix root cause and add regression test.** Reopen the exception path only with proof that validity boundaries enforce correctly.

If only the status-updating job lagged while all checkpoints rejected past the deadline, the system preserved its authority time boundary. Display and observability issues still require resolution so operators do not misread status.

## 14. Common design mistakes

| Design | Why it is flawed | Fix |
| --- | --- | --- |
| Browser timer only | Client can be modified, closed, or bypassed | Check at backend at business acceptance point |
| Cron flag flip only | Delayed or broken cron prolongs privilege | Check deadline on every use; cron syncs status |
| Check before lock wait | By write time, clock may have passed cutoff | Sample time after lock wait, at exact decision point |
| Read `ACTIVE` and assume allowed | Stored state may not reflect expiration yet | Combine state, time, permissions, and scope |
| Let recipient self-extend | Turns temporary grant into long-lived access | Separate usage permission from grant/extension authority |
| Skip all validation in emergency | Exception breaks unwaived invariants | Substitute only the approved condition |
| Worker trusts `authorized` flag in message | Old message can outlive grant validity | Use durable operation or re-check at worker |
| Delete all data on expiry | Loses evidence and duplicate protection | Retain audit, operations, and idempotency per separate retention policy |
| Restore by writing snapshot value | Can overwrite newer valid updates | Time-bounded overlay or versioned updates |
| Extend by retrying activation endpoint | Old request can resurrect grant | Activation and extension have distinct state transitions, versions, and idempotency |

## 15. Self-practice exercise

Design the `POST /orders/{id}/emergency-refunds` endpoint for the refund scenario in this lesson. No real payment provider integration is required; use a simulated adapter capable of returning success, failure, and unknown-outcome timeouts.

Requirements:

1. Every grant specifies clear actor, tenant, target set, action, `not_before`, `expires_at`, and usage limits.
2. The grant waives only the second approval step; invariants on object-level authorization, state, and total amount remain intact.
3. Choose and describe the business acceptance point; specify what is allowed to continue after the grant expires.
4. Use transactions for decision, fund reservation, operation, success audit, and outbox.
5. Concurrent revocation and usage have a deterministic decision order.
6. Post-expiration retry does not create a second refund; same key with different content is rejected.
7. Stopping the scheduler still prevents creating new exception operations after expiration.

Self-evaluate with three questions:

- If a worker stops for 20 minutes and restarts, which record does it rely on to decide what it may do?
- If a grant is revoked while a request waits on locks, which state will the request observe and why?
- If a refund was accepted before expiration but the provider replies after expiration, what evidence shows this completes an old operation rather than an unauthorized new decision?

A sound design answers these questions with concrete data, checkpoints, and transaction boundaries. Saying “the scheduler will close permissions” is insufficient to protect business rules.
