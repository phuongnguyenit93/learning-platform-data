# Delegation revocation — Revoking delegated authority

## 1. Revocation must block use of stale authority

In the **Delegation** chapter, a grant represents a relationship allowing a grantee to perform certain actions on behalf of a grantor, within defined object, time, and limit scopes. **Delegation revocation** is the termination of the ability to use that relationship under a policy with clear effective semantics.

Revocation is not merely flipping a label from `ACTIVE` to `REVOKED`. The system must ensure decision points do not continue treating the old grant as a basis for new effects. Those points may be APIs, internal services, caches, workers, or external resource-executing components.

### Running example

Lan grants Minh authority to approve expense requests for the Operations department in tenant A, up to 5 million VND per request. One day later, Lan revokes grant `grant-042` because Minh transfers to another role.

At that moment, the following may simultaneously exist:

- An approval request waiting on a lock in the database.
- A non-expired token held by Minh.
- A service still holding a cached copy showing the grant active.
- A command already enqueued that a worker has not yet processed.
- A request validly approved earlier that is awaiting payout.

If only a single database row is updated without defining behavior for these cases, the UI may report the grant as revoked while the authority continues to be exercised.

The goal of this lesson is to design the effective point, object-level authorization checks, state machine, transactions, idempotency, and stale-authority controls so that revocation is verifiable.

## 2. Choose the effective contract before writing the endpoint

Three things must be distinguished:

1. **Receiving the revocation request:** the system has accepted the request, which may not have finished processing yet.
2. **Revocation at the authoritative source:** the decision source has terminated usage rights for the grant under the chosen rule.
3. **Enforcement at relevant executing parties:** components capable of applying effects have blocked using old authority contexts per the system's commitment.

These three can occur at different times. If revocation is processed asynchronously, a response meaning "request received" must not be interpreted as "stale authority is blocked everywhere".

### Common contracts

| Contract | What the system guarantees | What must not be inferred |
|---|---|---|
| Block new business decisions at the authoritative source | After the revocation point, no new usages based on that grant commit through this control path | External effects of an already-committed decision may still proceed per policy |
| Block within a bounded lag window | Replicas are allowed to use stale data up to the proven bound | Not immediate revocation |
| Block at the effect-execution point | Executing party rejects old authority contexts past the confirmed boundary | Does not automatically reverse effects already executed or data already read |
| Cancel pending jobs under the grant too | Beyond blocking new uses, the system halts or cancels jobs in defined scope | Does not mean an external task can be cancelled at every instant |

This lesson uses the first contract as the baseline for transactions in the same database, then extends to caches, grant chains, and workers. Stronger commitments require corresponding enforcement mechanisms.

### Authoritative revocation point

Let `R` be the transaction that transitions grant state and commits the revocation. For every grant-usage operation participating in the same synchronization mechanism:

```text
R commits before the usage operation at the synchronization point
    -> operation must not produce new business effects using the old grant.

Usage operation validly committed before R
    -> that result belongs to already-occurred history; follow-up handling follows separate policy.
```

The moment the user clicks a button or the moment a log line is printed is not the serialization point. Timestamps for auditing must be stored, yet race correctness must rely on a consistency mechanism rather than merely comparing timestamps from multiple machines.

### Revoking authority is not undoing business operations

A request approved before the revocation point does not automatically become unapproved. Already-transferred money does not automatically return. If an approval must be cancelled, payout stopped, or reversed, that is an action with its own state machine, permissions, and audit trail.

Conversely, not every request sent before the button click counts as having a valid commitment. There must be durable intake or decision evidence matching the system's contract.

## 3. State machine and state to retain

Abbreviated lifecycle example:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Awaiting activation conditions
    PENDING --> ACTIVE: Issued and activated
    PENDING --> CANCELLED: Cancelled before taking effect
    ACTIVE --> SUSPENDED: Suspended
    SUSPENDED --> ACTIVE: Re-evaluated and resumed
    ACTIVE --> REVOKED: Revoked
    SUSPENDED --> REVOKED: Revoked
    ACTIVE --> EXPIRED: Expired
    SUSPENDED --> EXPIRED: Expired
    REVOKED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

This is an illustrative model. A system may include additional states, yet must clearly distinguish reversible suspension from revocation that terminates the relationship.

In this model:

- `REVOKED` never transitions back to `ACTIVE`. Re-granting requires a new grant with a new identifier.
- `PENDING` is cancelled by an action terminating the proposal, never treated as if it ever held usable authority.
- An `EXPIRED` grant already permits no new effects. A subsequent revocation request may return an already-ended outcome without rewriting history into a different termination type.
- Expiration time must be checked at use time, even if the status-updating job has not run yet.

Useful fields:

```text
delegation_grant(
    id, tenant_id, grantor_id, grantee_id,
    status, version, authorization_epoch,
    valid_from, valid_until,
    revoked_at, revoked_by, revocation_reason,
    parent_grant_id, policy_version
)
```

`version` can support conditional updates and event ordering. `authorization_epoch` represents the generation of the authority context. A single shared counter can be used if its semantics and increments are clearly defined; two separate counters are not mandatory merely because the example shows both.

### Revocation invariants

| Invariant | Required mechanism |
|---|---|
| Only an authorized principal can revoke a specific grant | Check identity, tenant, object, and revoke action |
| Revocation and usage must not decide from two independent stale copies | Shared synchronization point or corresponding consistency protocol |
| After the revocation point, the old grant creates no new uses within the committed scope | Every execution path enforces the condition, including workers |
| Retries do not produce another revocation with different effects | Idempotent terminal state transition and stable event identifier |
| A terminated grant never revives due to late-arriving events | Version, epoch, and terminal-state handling rules |
| Dependent chains can no longer use a revoked parent authority | Ancestor check or equivalent invalidation mechanism |
| Usage and revocation history remain traceable | Never delete grants as the way to perform revocation |

Do not physically delete a grant immediately just to make lookups "no longer see it". The system can lose data needed to reconcile retries, authority chains, old events, and already-created approvals. Data cleanup is a separate archival process with clear retention periods and referential rules.

## 4. Revocation permission is also object-level authorization

A revocation endpoint can be abused for disruption if users are permitted to revoke someone else's grant merely by knowing its ID.

Example permitted policies:

- Lan revokes grants she issued within policy scope.
- Tenant A security personnel revoke grants in tenant A under separate authority and conditions.
- Minh voluntarily gives up his delegated authority via a relinquish action, if the application supports it; this does not allow Minh to revoke others' grants.

An admin role in tenant A does not automatically allow modifying tenant B grants. Having permission to issue a grant type also does not automatically grant permission to revoke every grant issued by the organization if separation policy differs.

The request may contain only a normalized reason:

```http
POST /delegations/grant-042/revoke
Authorization: Bearer <authenticated-actor-credential>
Idempotency-Key: <opaque-key>
Content-Type: application/json

{
  "reason": "RESPONSIBILITY_CHANGED"
}
```

The grant ID in the URL selects the target object. The actor comes from authentication context; the selected tenant must pass access verification; grantor, grantee, and state are read from the authoritative record.

Do not treat client-sent `grantorId`, `tenantId`, `revokedBy`, or `authorizationEpoch` as authoritative facts. Do not allow clients to set `status=REVOKED` via a generic entity-update endpoint that bypasses policy.

### Do not make revocation permission depend on the authority being terminated

An administrator authorized to revoke must be able to perform that action with appropriate authority, even if the target grant is currently suspended. Do not require the target grant to be active merely to verify the administrator is allowed to revoke it.

If a grant has already ended, repeated requests must still pass authorization checks before returning detailed data. Idempotency must not let an outsider read history merely by supplying a key or grant ID.

For browser cookie-based features, apply anti-CSRF protections appropriate to the authentication model. For all clients, enforce rate limits and detect anomalous bulk revocations per policy; an authority-modification API can still be a disruption tool if an account is compromised.

## 5. Serializing revocation with grant usage in a single database

A straightforward pattern is having both the usage flow and revocation flow lock the same grant row, inspect state after acquiring the lock, and hold the lock until the transaction finishes.

### Usage flow

```text
BEGIN
  Lock the grant and dependent authority gates in the defined order.
  Lock the business object and required budget.
  Read fresh decision time after significant wait steps.
  Verify actor, ACTIVE, window, source authority, scope, and business guards.
  Update object, limits, idempotency result, audit, and outbox.
COMMIT
```

### Direct revocation flow for a grant

The SQL sketch below uses PostgreSQL syntax and assumes all facts needing synchronization reside in the same database:

```sql
BEGIN;

SELECT id, tenant_id, grantor_id, grantee_id,
       status, version, authorization_epoch
FROM delegation_grant
WHERE tenant_id = :verified_tenant_id
  AND id = :grant_id
FOR UPDATE;

-- Application verifies revocation permission on the locked row.
-- If already REVOKED: return existing result, run no new UPDATE/outbox.
-- If EXPIRED/CANCELLED: handle per terminal-state policy.
-- Only ACTIVE or SUSPENDED enters the next branch in this model.

UPDATE delegation_grant
SET status = 'REVOKED',
    version = version + 1,
    authorization_epoch = authorization_epoch + 1,
    revoked_at = :trusted_revocation_time,
    revoked_by = :verified_actor_id,
    revocation_reason = :validated_reason
WHERE tenant_id = :verified_tenant_id
  AND id = :grant_id
  AND version = :locked_version
  AND status IN ('ACTIVE', 'SUSPENDED');

-- Must verify affected_rows = 1.
-- Write audit and outbox for the same revocation inside this transaction.
COMMIT;
```

The branches described in comments must be implemented by the application; never continue as succeeded if zero rows or other than one row is updated. Timestamp, actor, and version are bound from verified server data, never taken directly from the client.

### Two competing orderings

```text
Case A:
  Use locks grant -> checks ACTIVE -> commits effects -> releases lock.
  Revoke acquires lock -> writes REVOKED -> commits.
  Result: effects already occurred before the revocation point.

Case B:
  Revoke locks grant -> writes REVOKED -> commits -> releases lock.
  Use acquires lock -> observes REVOKED -> rejects.
  Result: no new effects under the old grant.
```

A request that started early but has not yet acquired grant processing rights can fall into Case B. Never allow it to proceed using a snapshot pre-read in the controller.

Merely annotating two service methods as transactional is insufficient. If the usage flow reads the grant without protection and then updates another table, it can still commit after revocation. Optimistic locking or conditional updates can replace pessimistic locks, provided they create genuine contention on the same authority gate and check results.

Every flow must follow a consistent lock order. If source authority, parent grants, child grants, budget, and object must all be locked, define the order upfront; avoid one flow locking object before grant while another does the opposite.

A simple exclusive lock pattern can cause operations sharing the same grant to wait on one another. Alternative concurrency optimizations can be introduced after proving invariants; never drop the shared authority gate merely to reduce latency.

## 6. Tokens, caches, and authorization epoch

### Revoking a business grant differs from revoking credentials

Minh can remain logged in and perform tasks under direct permissions after losing Lan's grant. Revoking a grant does not automatically require locking the whole account or logging out every session.

Conversely, an invalidated access token does not prove a business grant has been revoked everywhere. A worker with its own credential may still hold a command based on that grant.

RFC 7009 describes OAuth token revocation and notes propagation delays that may occur between parties. That is a credential-level mechanism; the application must still define the relationship between tokens, business grants, and authority enforcement points. [RFC 7009, Section 2.1](https://www.rfc-editor.org/rfc/rfc7009#section-2.1).

### A validly signed token does not prove current authority

If a token contains `grant_id=grant-042` and is unexpired, signature verification proves only that the content is protected by the token's mechanism. The server still needs a policy checking whether the grant has been revoked.

Self-contained tokens checked only locally without current revocation data can continue being accepted until expiration or longer per configured clock leeway. Short-lived tokens shrink a window of exposure but do not by themselves satisfy an immediate revocation contract.

RFC 7662 allows querying token state via introspection and notes that caching results can create a window of stale usage after revocation. Choosing cache lifetime is a trade-off based on resource sensitivity. [RFC 7662, Section 4](https://www.rfc-editor.org/rfc/rfc7662#section-4).

Token state introspection does not automatically verify every limit, object, and guard of a business grant. You must know which authoritative service decides each condition.

### Epochs only work when compared against the current value

Suppose a token or message carries epoch `10`, while the authoritative source incremented the epoch to `11` on revocation:

```text
request_epoch = 10
current_authorization_epoch = 11
-> do not use the old authority context for new effects.
```

Full validity conditions must still examine state, identity, and relevant guards. A message self-claiming epoch `11` must not pass merely because the numbers match; the context issuer must also be verified.

If a service reads the epoch in a token and compares it against a stale epoch also sitting in cache, it can still accept revoked authority. Comparing epochs while leaving an unprotected gap before applying effects does not eliminate the race either.

Specify where the live epoch is stored, how synchronization occurs at the decision or execution boundary, and behavior when that source is unreachable. Incrementing a number in a table is one piece of a design, not a complete revocation mechanism.

### Limits of TTL and cache-invalidation events

If revocation with lag is accepted, control cache age, read-source lag, check-to-effect gaps, and already-accepted jobs. Merely setting `cache TTL = 30 seconds` does not prove the entire system stops old authority within thirty seconds.

For example, a cache entry expires and reloads `ACTIVE` from a lagging replica, or stale-while-error fallback keeps serving old authority when the source fails. Bounds must account for these paths and be verified through measurement.

Revocation events need a stable event ID along with version/epoch. Consumers must not let a late-arriving old `ACTIVE` event overwrite a newer `REVOKED` state. If the same version appears with differing content, detect it as a conflict rather than treating it as a valid duplicate.

Retain version watermarks or terminal tombstones per policy to prevent data resurrection. Never reuse a grant ID and reset its epoch to an older value, as historical credentials or messages could match a different relationship.

## 7. Revocation in delegation chains

If policy permits Lan to delegate to Minh and Minh to redelegate to Hoa, determine whether Hoa's grant depends on Minh's grant or became an organization-issued independent authority.

In this lesson's dependent model, child authority is valid only while all required parent relationships remain usable. Revoking a parent must block new effects on children, even if child grant rows have not yet had their status updated.

### Do not rely solely on asynchronous child updates

An error-prone design:

```text
1. Flip parent grant to REVOKED.
2. Return success response.
3. Enqueue a job to find and update child grants.
4. During the lag, API checks only that child grant is still ACTIVE and allows usage.
```

To fulfill a contract blocking from the parent revocation point, the child usage path must check a dependent authority gate already invalidated at that point. You can walk/verify the parent chain or use a root authority gate with corresponding epoch and enforcement.

For instance, within the same database, the usage flow locks dependent grants in root-to-leaf order and re-checks relationships and states. Parent revocation locks that shared gate. Blocking effects does not have to wait for every child's display status to update, provided usage paths consistently enforce the dependent guard.

### Child grant creation also races with revocation

Creating or activating a child grant must participate in the same parent protection mechanism. Otherwise, a request could read parent `ACTIVE`, wait while the parent is revoked, and then create a new child missed by the earlier child-scanning sweep.

Parent-child links and relevant versions must be verified at decision time. If changing parents is permitted, treat it as a controlled privilege change; never allow reparenting to become a way to escape revocation.

A background job marking children `REVOKED_BY_ANCESTOR` or similar aids display, search, and auditing. It never replaces the enforcement gate if the job has lag.

If an organization truly permits an authority type to persist independently after the source grant ends, issue that authority type via a separate policy. Never let an omitted parent check accidentally manufacture independent authority.

## 8. Workers, in-flight tasks, and external effect boundaries

A queued command typically carries `grant_id`, actor, target object, and operation ID. Those facts aid traceability; they do not by themselves prove the command is still permitted at processing time.

### Classifying pending work

| Task category | Handling on revocation |
|---|---|
| Mere proposal not yet business-accepted | Check current authority before executing; reject if grant revoked |
| Already has durable decision treated by policy as a commitment | Continue or cancel per rules for that commitment type, never infer solely from message send time |
| Each step requires live delegated authority | Check at every boundary creating new effects |
| Long-running task actively accessing resources | Requires termination or access-bounding mechanism at executor per contract |

A `submitted_at` timestamp or "already enqueued" status cannot distinguish the first two categories. Store the intake decision identifier, content version, policy, and commitment scope if the system supports post-revocation processing.

### Do not hold database transactions across long network calls

Holding a grant lock while calling an external API can stall revocations and does not provide automatic distributed transactions. If the process crashes after the provider executes, the database may still not know the outcome.

A typical workflow requires:

1. Persisting an authorized intent or commitment inside a transaction, together with audit and outbox.
2. Worker determining whether the command is still executable under current contract.
3. Calling the executor with a stable operation ID and appropriate privilege scope.
4. On timeout, querying or reconciling outcome rather than assuming no effect occurred.
5. Recording outcome per state and version, safely handling duplicate notifications.

If the contract requires blocking execution itself after revocation, step 2 alone is insufficient: revocation can occur after the check and before step 3. Coordination with the execution point or a clear commitment acceptance point is needed.

### Fencing and enforcement confirmation

The executing party can maintain an authoritative grant/epoch state used to reject old contexts. Once the revocation fence is installed, stale requests cannot produce additional effects through that gate.

However, if the fence is updated only via asynchronous messages, a gap exists before the executor learns of the revocation. Never report full enforcement immediately upon merely publishing the message.

If confirmation from a set of executors is required, define membership of that set, conditions for new members joining, and handling for offline members. A restarted stale instance must synchronize current authority watermarks before accepting work; otherwise it may reopen blocked authority.

Issuing a stop command does not prove a task has stopped either. A data-transfer session may already have sent portions of data before closing; revocation cannot claw back already-exposed data. For long-running tasks, define realistic checkpoints or cancellation capabilities rather than promising instant termination at any instant.

### Do not refund entitlements merely because of revocation

Revoking a grant does not automatically decrement `used_budget`, erase usage counts, or refund spent money. If a grant has an unused reserved quota slice, returning that portion requires a release operation with its own identifier and conditions.

When revoking while simultaneously draining pending tasks, distinguish committed portions, in-flight portions, and unused portions to prevent both letting an old task finish and returning that budget to a new task.

## 9. Designing an idempotent revocation service

Revocation should be idempotent per grant: even if the client intentionally sends multiple idempotency keys, the grant transitions to the terminal state only once. Request idempotency storage adds retry recognition and result replay, rather than replacing state machine guards.

The Java sketch below uses the synchronous single-database model:

```java
@Transactional
public RevocationResult revoke(
        Actor actor, UUID grantId, RevocationReason reason) {

    // Lock dependent authority gates in a consistent order if needed.
    RevocationContext ctx = grants.lockRevocationContext(
        actor.tenantId(), grantId
    ).orElseThrow(NotFoundException::new);

    DelegationGrant grant = ctx.grant();
    policy.requireCanRevoke(actor, ctx);

    if (grant.status() == REVOKED) {
        return RevocationResult.alreadyRevoked(grant);
    }
    if (grant.status() == EXPIRED || grant.status() == CANCELLED) {
        return RevocationResult.alreadyEnded(grant);
    }
    if (grant.status() != ACTIVE && grant.status() != SUSPENDED) {
        throw new InvalidTransitionException();
    }

    Instant revokedAt = trustedClock.instant();
    RevocationChange change = grants.revokeOrThrow(
        grant, actor.id(), reason, revokedAt
    );

    audit.recordRevocation(actor, ctx, change);
    outbox.recordDelegationRevoked(change);
    return RevocationResult.revoked(change);
}
```

Classes and repositories are illustrative interfaces. `revokeOrThrow` must perform a conditional update on state/version, increment the epoch per model, and detect conflicts. Exceptions failing the operation must trigger framework rollback appropriately. Audit and outbox in the example must participate in the same transaction.

`requireCanRevoke` is checked before the already-revoked return branch. That prevents an unauthorized caller from using repeated requests to view grant details.

Retries do not overwrite `revoked_at`, reassign `revoked_by` to the retrying caller, or increment epoch again merely because the grant was already revoked. Multiple attempts may be recorded, yet only one transition event exists for that termination.

### Request idempotency store

If the API uses `Idempotency-Key`, the scope can be:

```text
(tenant_id, actor_id, operation, idempotency_key)
```

Store a fingerprint covering the target grant and meaningful operation content. Reusing the same key for a different grant must be rejected as an intent conflict. Operation results should commit alongside the change if they share the same database.

If the key retention window expires, repeated requests still cannot produce a second revocation transition thanks to the terminal state. If the caller loses permissions after the first attempt, permission to read results or invoke again still follows current policy.

### Responses must accurately state completion level

A response can state that the grant is `REVOKED` at the authoritative source, along with the new version/epoch and propagation status if tracked. Do not use a single success flag to imply every service, worker, and provider has confirmed enforcement if only the local change committed.

If merely accepting a background processing request, provide a job status to track completion. On errors or timeouts before the client knows the outcome, the client must retry or re-read state via an authorized path; never assume revocation succeeded.

## 10. Failure recovery and preventing authority resurrection

### Boundaries to handle

| Failure | Outcome to guarantee |
|---|---|
| Error before revocation transaction commits | Do not report revoked; state and success audit must not commit asymmetrically |
| Committed then response lost | Retry reads terminal outcome, creates no new revocation |
| Committed but event not yet dispatched | Durable outbox enables re-forwarding |
| Event dispatched then worker crashes before marking sent | Consumer handles duplicate deliveries safely |
| Consumer receives stale activation event after newer revocation event | Never downgrade version or restore `ACTIVE` |
| Consumer misses a gap of events | Detect gap per model and resynchronize from authoritative source |
| Offline instance comes back online | Must not serve decisions from stale snapshots before meeting sync conditions |
| Authority check source unreachable | Apply defined failure policy; never use stale authority indefinitely |

### Backups and stale data restoration

A backup taken prior to revocation can contain an `ACTIVE` grant and an old epoch. Restoring it as the new source without accounting for external credentials, messages, and checkpoints can resurrect revoked authority.

Recovery procedures must account for revocation watermarks and authority identifiers: replay relevant logs completely, resynchronize security state, or invalidate stale contexts via a mechanism designed for that scenario. Never claim "restore finished so we are safe" merely because tables have no structural errors.

### Do not use stale data without bounds when the check source fails

For operations like expense approvals or permission edits, the contract may require failing closed if current grant state cannot be determined. If any operation type is allowed to proceed with bounded stale data, specify maximum age, scope, and how that risk is recorded.

Failures in the revocation-notification pipeline must not force reopening the grant. Keep the revoked state at the source, retry propagation, and apply protective fallbacks where state is unknown. Never logically roll back to `ACTIVE` merely to clear queue errors.

### Reconciling against the contract

Reconcile revoked grants against replicas, pending jobs, and recent effects. An external effect after `revoked_at` does not by itself prove a violation if it belonged to a valid commitment before the revocation point; correlate the operation and authoritative decision point.

Conversely, a request with `received_at` before revocation that was not yet authorized under the contract must not be used to legitimize subsequent effects. Data to reconcile includes the decision, authority version, and commitment scope—not just input timestamps.

## 11. Auditing and observing revocation effectiveness

A revocation record must be able to answer:

- Which actor requested it, and which actor/service executed it?
- Which grant, tenant, grantor, and grantee were affected?
- What were the before/after state, version, and epoch?
- What were the reason, revocation authority source, and policy version?
- Which transaction or operation committed the outcome?
- What is the new-blocking commitment scope; were job cancellations or dependent-chain revocations requested?
- Which executors required confirmation and what status did they reach, if tracked?

Distinguish `requested_at`, source revocation recording time, and executor enforcement confirmation timestamp. Do not populate one shared timestamp into every field to make them appear simultaneous.

Audit logs can link events such as `DELEGATION_REVOCATION_REQUESTED`, `DELEGATION_REVOKED`, `DELEGATION_ENFORCEMENT_CONFIRMED`, and `DELEGATED_USE_DENIED`. Event names depend on the model; log only outcomes matching what durably occurred.

Useful metrics include age of unforwarded revocation events, count of unsynchronized consumers, rejections due to stale epochs, detected post-revocation grant uses, and time from intake to enforcement by scope.

Never log bearer tokens. Minimize personal data in revocation reasons and scope audit read access by tenant, object, and role. Lists of revoked individuals or HR reasons can be sensitive information.

### Contextualized alerting

A retry request carrying an old epoch may be a client that has not received notification yet, not necessarily an attack. Repeated deliberate probing across different grants, switching tenants, or sending stale context to a weaker endpoint are signals warranting investigation.

New revocation events must not erase traces of prior usages. When fixing erroneous data, record an adjustment or correction with its own reference, authority, and reason rather than rewriting history.

## 12. Testing attack scenarios and race conditions

Tests must observe grant state, business effects, limits, and audit logs. Checking only that an endpoint returns `200` or that a cache deleted one key does not prove all paths using stale authority are blocked.

| Scenario | Result to prove |
|---|---|
| Outsider guesses or knows a grant ID | Cannot revoke or read details outside authority |
| Tenant A admin submits tenant B grant | Cannot cross tenant boundaries |
| Client edits `revoked_by`, epoch, or state in body | Authoritative data remains server-determined |
| Target grant is suspended | Authorized principal can still revoke per state machine |
| Retrying same request, including with multiple distinct keys | Single terminal transition, preserving original revocation facts |
| Caller loses permission before retry | Current permission enforced before returning detailed data |
| Usage request reads ACTIVE then waits on lock past revocation | Re-checks and rejects, never uses stale result |
| Usage and revocation transactions run concurrently | Outcome follows exact ordering at shared authority gate |
| Access token still unexpired after grant revocation | Creates no new effects merely because token is valid |
| Cache holds ACTIVE or old epoch | Behavior meets published consistency/lag contract |
| Cache expires while replica source lags | Does not extend stale authority beyond allowed bounds |
| Receives old ACTIVE event after newer REVOKED | Does not resurrect grant |
| Same event ID/version with different payload | Detects conflict, never silently overwrites |
| Revoking parent while child grant still stored ACTIVE | Dependent child authority unusable after parent revocation point |
| Creating child grant concurrently with parent revocation | No new child escapes the revocation gate |
| Worker received command before revocation without valid commitment | Not exempt from checking current authority |
| Worker reprocesses commitment accepted before revocation | No duplicate effect; follows defined continue/cancel policy |
| Process crashes after commit before publishing event | History and outbox enable recovery without losing propagation |
| Executor goes offline then restarts | Must synchronize before accepting old authority as execution basis |
| Running task ignores stop command | Do not report stopped merely because command was sent |
| Revoking grant with used budget or pending commitments | Does not wrongly refund budget and does not delete usage history |
| Restoring an old snapshot | Recovery process does not reactivate old credentials/authority outside policy |

### Concurrency scenario with explicit synchronization points

In tests against a real database:

1. Pause the usage request right before it acquires the shared authority gate.
2. Run the revocation transaction and wait for it to commit.
3. Resume the usage request.
4. Confirm no new approval, no budget debit, and no outbox entry for a permitted effect.

Test the reverse order by having the usage request hold the authority gate and commit first. Revocation must then wait per the chosen mechanism; once revocation commits, the next usage request must be rejected.

Never use the launch order of two threads as proof of commit order. Use barriers or test control points, separate transactions, and inspect durable outcomes.

### Lost and out-of-order propagation scenario

Emit a revocation event at the source, yet delay delivery to one consumer. Test old authority during that gap and compare against what the system's contract actually promises.

Then deliver the revocation event, replay it, and then deliver an old activation event. The final projection must keep the newer authority watermark, not increment revocation count, and never revert to `ACTIVE`. If a consumer cannot fully determine state from received data, it must resynchronize or apply its untrusted-state policy, never choose to allow by default.

### External boundary scenario

Pause the worker after checking authority but before the external call, then revoke the grant. Expected behavior depends on the contract: either a durable commitment already exists permitting continuation, or the executor must block the old authority.

If testing shows the call still executes while the product promises execution-time blocking, a single pre-call check is insufficient. Fix the mechanism or align the contract with actual capability—never rename test expectations to ignore the gap.

## 13. Design self-check questions

Before implementing delegation revocation, the development team must be able to answer:

1. Who may revoke a specific grant, in which tenant, and under which source authority?
2. Does success mean accepted, revoked at source, or confirmed enforced by executors?
3. Which synchronization point orders revocation against an in-flight usage?
4. Do all effect-creating paths participate in that authority gate, or are any endpoints, batch jobs, or workers left out?
5. By what mechanism are stale tokens and caches invalidated; what assumptions underlie maximum lag?
6. Where are versions/epochs checked against current source, and are they protected up to the decision or execution point?
7. Do child grants and child grant creation properly depend on parent state?
8. Under what rules are received, approved, and executed tasks continued, cancelled, or compensated?
9. Can retries, duplicate events, or out-of-order delivery alter revocation history or resurrect authority?
10. When the authority source fails, consumers go offline, or data is restored, what prevents accepting old authority indefinitely?
11. Which audit records and metrics prove effective scope, rather than proving only that a row changed status?
12. Which tests reproduce pre/post-revocation races and the gap between checks and external effects?

Delegation revocation succeeds when the system terminates usage of old authority at the exact committed boundary, preserves valid history, and handles pending tasks explicitly. State, transactions, epochs, caches, workers, and audit logs must all serve that contract together.
