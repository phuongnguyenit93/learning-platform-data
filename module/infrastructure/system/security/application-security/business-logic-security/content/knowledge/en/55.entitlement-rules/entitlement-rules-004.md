# Entitlement revocation — Revoking usage rights according to business rules

## 1. What is entitlement revocation?

An **entitlement** is the right to use a feature, resource, or quota granted on a business basis: a subscription plan, a purchase transaction, a trial program, membership status, or a manual grant decision. **Entitlement revocation** is the invalidation of a previously granted right, according to the scope and effective time permitted by policy.

For example, the Pro plan allows exporting reports. When the plan ends or is validly revoked, the user may no longer generate new reports under that plan's entitlement. However, if they also hold an independent report-export entitlement granted by an enterprise contract, revoking the Pro plan's entitlement might not remove all report-export capability.

In the **Entitlement Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, entitlement revocation is treated as a problem of protecting business invariants. Primary risks include revoking the wrong target, bypassing approvals, continuing to use rights via stale tokens or caches, replaying issuance events, and sending duplicate operations causing repeated side effects.

Revoking an entitlement is also not synonymous with logging out, deleting an account, stopping billing, or issuing a refund. These actions may be orchestrated together, but each requires its own grounds, scope, and rules.

After this lesson, you will be able to:

- Distinguish grant sources from effective usage rights at the time of access.
- Define invariants regarding target objects, time, state, and deduplication.
- Design entitlement revocation with transactions, idempotency, and audit history.
- Understand the limits of tokens, caches, and asynchronous events when fast revocation is required.
- Test logic attack scenarios before, during, and after revocation.

## 2. Distinguishing grants from effective entitlements

### 2.1. One feature may be granted from multiple sources

A **grant** is a single issuance of rights with its own identifier, scope, source, and validity period. A user may hold multiple grants for the same feature:

| Grant | Source | Feature | Scope | Validity |
|---|---|---|---|---|
| G1 | Pro subscription | `REPORT_EXPORT` | Project P in tenant T | Until 2027-01-01 |
| G2 | Support decision | `REPORT_EXPORT` | Project P in tenant T | Until 2027-01-03 |
| G3 | Enterprise contract | `REPORT_EXPORT` | Project Q in tenant T | Per contract |

If G1 is revoked, G2 may still permit exporting reports in P if it is a valid independent source. G3 does not allow exporting reports in P merely because it is in the same tenant and has the same feature name.

In a model where grants combine via an "or" relationship, the effective entitlement can be expressed as:

```text
ALLOW when:
  subject is permitted to access the object
  AND no higher-priority ban applies
  AND there exists a valid grant, with valid source and matching scope
```

Some products require multiple simultaneous conditions, such as both an eligible plan and a seat license. In that case, a simple "or" across all sources must not be used. Combination rules must be part of the policy.

### 2.2. Revoking one source differs from a total ban

The following two decisions carry different meanings:

```text
Revoke G1 because the subscription ended.
Ban REPORT_EXPORT for subject U in tenant T due to a security incident.
```

The first decision only invalidates the grounds of G1. The second decision may require a ban with higher precedence than remaining grants, if policy allows. Do not automatically expand a source revocation request into banning all of a user's features.

Conversely, if the intent is an emergency lock on all data export rights, revoking only one grant while other sources remain may fall short. APIs and admin UIs must express decision scope clearly.

### 2.3. Roles and login sessions are not enough

Someone with an `ADMIN` role can manage a project yet still not be allowed to use features restricted to paid plans. Someone validly logged in can still have an entitlement revoked.

Therefore, role-based checks, object-level checks, and entitlement checks must work together. Successful authentication does not prove product usage rights remain valid.

## 3. Invariants to protect

### 3.1. Correct target, source, and scope

- Only subjects authorized to revoke may affect the corresponding grant or scope.
- The revoked grant must belong to the exact tenant, subject, resource, and business source.
- Revoking one grant must not mistakenly invalidate a new grant or another independent grant.
- Broad bans may only be created via operations with matching authority and policy.
- Requests requiring approval must not be bypassed via client-sent flags.

### 3.2. Correct time and state

- A grant must not confer rights after the revocation effective time.
- A scheduled revocation must not remove rights earlier than policy allows.
- Slow workers must not extend rights past the established cutoff.
- Old granting events must not resurrect a revoked grant.
- Valid re-granting must have a new identifier or generation and new evidence.

### 3.3. One operation produces one business effect

- Retries must not create extra revocations or repeat side effects like refunds or external calls.
- Two concurrent requests must not transition the same grant from a terminal state to conflicting outcomes.
- State changes, revocation history, and event emission data must be recorded consistently.

### 3.4. "Immediate" requires concrete enforcement guarantees

Within a local database transaction, you can dictate that every operation arbitrated after revocation commits must read the new state. In distributed systems, caches, tokens, and open connections may still hold stale decisions.

Therefore, define the **maximum revocation latency** per access path. For example, sensitive operations may require online checks at the execution point, whereas lower-risk capabilities may accept a clearly bounded lag.

Do not promise immediate revocation across all services merely because one database row flipped to `REVOKED`. Verify every place that actually allows the user to perform work.

## 4. Threats and untrusted inputs

A dangerous request if the backend trusts all contents might look like:

```json
{
  "grantId": "grant-of-another-tenant",
  "subjectId": "someone-else",
  "revokeAllFeatures": true,
  "effectiveAt": "2026-01-01T00:00:00Z",
  "approved": true,
  "refundAmount": 999999
}
```

These fields can lead to revoking the wrong person, widening scope, backdating to claim a refund, or bypassing approvals. Calling an admin endpoint is also insufficient: the server must still verify the caller has administrative rights for the exact tenant and permission type.

| Scenario | Potential abuse | Rule to protect |
|---|---|---|
| Tamper with `grantId` | Revoke another party's right | Check object-level and tenant permissions |
| Self-select `effectiveAt` | Backdate or delay revocation outside policy | Server establishes timestamps per authority and policy |
| Flip scope flags | Revoke entire account instead of one source | Permit only the authorized scope |
| Replay granting event | Restore a revoked right | Check state, version, and grant identifier |
| Use stale token | Continue calling APIs after revocation | Mechanisms checking right freshness at point of execution |
| Hold long-lived connection | Use rights through an already-open session | Re-checking or session termination policies |
| Repeatedly revoke then re-grant | Re-claim quotas or promotional benefits | Decouple feature access from benefit issuance rules |

Revoking an entitlement must not automatically reset trial counts or erase accrued obligations. If those behaviors are coupled into the same flow without dedicated invariants, users can exploit grant–revoke cycles to receive benefits repeatedly.

## 5. Data model and state machine

### 5.1. Grant and revocation decision data

A reference model:

```text
entitlement_grant
  tenant_id, grant_id
  subject_id, feature_code, resource_scope
  source_type, source_id, source_generation
  state: ACTIVE | REVOKE_SCHEDULED | REVOKED | EXPIRED
  valid_from, valid_until
  revocation_effective_at
  version

revocation_operation
  tenant_id, operation_id, grant_id
  expected_source_generation
  mode, effective_at, policy_version
  actor_id, executed_by
  authorization_ref, approval_ref, reason_code
  accepted_at, resulting_version

outbox_event
  event_id, aggregate_id, aggregate_version
  event_type, payload
```

`resource_scope` must have explicit structure and semantics, such as a specific project or policy-defined resource set. Never treat a free-form string sent by the client as a verified scope.

For priority bans, use a separate policy structure rather than faking a negative grant. Crucially, define the scope, validity, precedence, and authority to create or lift the ban.

### 5.2. Terminal states must not be resurrected by old events

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Validly granted
    ACTIVE --> REVOKE_SCHEDULED: Scheduled revocation accepted
    ACTIVE --> REVOKED: Immediate revocation
    ACTIVE --> EXPIRED: Validity period ended
    REVOKE_SCHEDULED --> REVOKED: Reached revocation time
    REVOKE_SCHEDULED --> EXPIRED: Expired prior to revocation time
    REVOKED --> [*]
    EXPIRED --> [*]
```

This is a non-cancellable revocation schedule model. If the product allows cancelling a scheduled revocation, add a controlled operation and transition, incrementing the version to invalidate old timers. Do not add a path back to `ACTIVE` merely upon receiving a grant message.

Ended grants are retained for audit. Re-granting creates a new grant or new generation per design, with valid sources and validity periods recomputed per policy.

### 5.3. Effective time is independent of worker speed

If revocation is scheduled for `2027-01-01T00:00:00Z`, authorization decisions must block starting at that timestamp even if the worker updates the status row at 00:05. The `revocation_effective_at` column is an enforcement field, not merely display metadata.

Similarly, once `valid_until` passes, the grant no longer allows access even if state is still `ACTIVE`. Models typically use half-open intervals:

```text
valid_from <= now < valid_until
now < revocation_effective_at, if a revocation timestamp is set
```

Time comes from an authoritative server source. Never use browser time to decide whether a grant remains valid.

## 6. Authorization decisions at the enforcement point

### 6.1. Time checks are only part of authorization

The following Java example illustrates checking only state and time of a single grant:

```java
enum GrantState {
    ACTIVE, REVOKE_SCHEDULED, REVOKED, EXPIRED
}

record Grant(
    GrantState state,
    java.time.Instant validFrom,
    java.time.Instant validUntil,
    java.time.Instant revocationEffectiveAt
) {}

boolean isGrantEffective(Grant grant, java.time.Instant now) {
    if (grant.state() != GrantState.ACTIVE
            && grant.state() != GrantState.REVOKE_SCHEDULED) {
        return false;
    }
    if (now.isBefore(grant.validFrom())) {
        return false;
    }
    if (grant.validUntil() != null
            && !now.isBefore(grant.validUntil())) {
        return false;
    }
    if (grant.revocationEffectiveAt() != null
            && !now.isBefore(grant.revocationEffectiveAt())) {
        return false;
    }
    return true;
}
```

The example assumes valid data, such as non-null `validFrom` and `REVOKE_SCHEDULED` having a revocation timestamp. `validUntil = null` is only valid if policy truly supports non-expiring entitlements.

This function does not check tenant, subject, feature, resource, grant source, or bans. Do not use it alone to decide whether to allow a request.

### 6.2. Checking the full business context

A more complete decision flow:

```text
authenticate caller
resolve tenant and requested resource
verify caller's permission on the resource
check applicable deny/restriction policy
load eligible grants in the correct scope
verify source conditions and time validity
combine grants according to product policy
authorize the specific operation
```

Grant sources may carry conditions, such as the user still being an organization member or still assigned a license. Revoking membership must affect rights derived from that membership, not just grants attached directly to the user.

If services check sources and grants from replicas with differing lag, appropriate freshness rules are needed. A formula that is right on paper can still misauthorize if input data no longer reflects a revocation decision.

### 6.3. Enforce on the backend across all relevant entry points

Hiding a download button or removing a menu item does not stop users from calling the API directly. The same permissions must be enforced at regular endpoints, batch APIs, GraphQL flows if any, workers acting on behalf of users, and other resource access paths.

The final enforcement point needs to know which operation is being authorized. A gateway checking only "is logged in" cannot substitute for the backend deciding which project's data may be exported.

## 7. Transactions and idempotency for revocation operations

### 7.1. APIs must revoke a clear target

Example request:

```http
POST /entitlement-grants/grant-420/revocations
Idempotency-Key: revoke-grant-420-91
Content-Type: application/json

{
  "mode": "IMMEDIATE",
  "expectedVersion": 7,
  "reasonCode": "SOURCE_TERMINATED"
}
```

The server determines tenant, permissions on the grant, source, state, and effective time. If scheduled mode exists, only date/time choices permitted by policy and caller authority are accepted.

Do not turn a request to revoke `grant-420` into revoking all grants on the account. Broader-scope endpoints must have their own contracts and corresponding permissions.

### 7.2. Atomically persisting state and evidence

Pseudocode when data sources reside in the same database:

```text
BEGIN
  lock target grant in authorized tenant
  verify object permission and required approval

  resolve idempotency key in authorized scope
  if key exists with another fingerprint:
      reject conflict
  if key exists with same fingerprint:
      return original operation reference

  validate target grant, source generation and expected version
  determine allowed mode and effective time on server

  if the equivalent revocation already has effect:
      link the request key to the existing result
  else:
      update grant state, effective time and version
      write immutable revocation operation and audit evidence
      advance entitlement epoch if the design uses one
      write outbox event
      store idempotency result
COMMIT
```

A unique constraint at the authoritative store must prevent two concurrent requests from claiming the same key. Version checks or row locks must genuinely guard state transitions rather than appearing as unchecked fields.

If any write step fails, related changes must roll back. Never update the grant first and try writing history in a separate transaction, because a failure in the later step loses necessary evidence or notifications.

### 7.3. Retries must not apply to new grants

The fingerprint must include target, mode, and business-significant options. Same key with a different grant or revocation date is a conflict.

If a retry arrives after a new grant has been issued, the result must still tie to the original operation rather than switching to revoke the new grant. Looking up old results must occur before checks meant for new requests, yet still after checking permission to access the result.

With a different key targeting an already-revoked grant, you can return the current state without repeating side effects. Secondary tasks like refunds or stopping external services still require their own business deduplication locks.

## 8. Tokens, caches, and entitlement freshness

### 8.1. Cryptographically valid tokens can carry stale rights

A token with a valid signature, right user, and unexpired lifetime may contain entitlements revoked after the token was issued. Signature verification does not detect that change.

If the backend trusts a claim like `features: ["REPORT_EXPORT"]` until the token expires, token lifetime becomes part of revocation latency. Invalidating sessions on the server also has no effect on an independent token verifier if it checks no revocation data.

Design approaches may include:

| Mechanism | How it supports revocation | Limits to account for |
|---|---|---|
| Online authorization check | Read authoritative state at point of use | Availability, latency, and read-source consistency |
| Short-lived tokens | Limit duration stale claims can be reused | Does not guarantee revocation before token expiry |
| Entitlement version or epoch | Compare version in token against current version | Current value must be sufficiently fresh and protected |
| Revocation list | Reject flagged tokens or grants | Distribution, retention, and lookup must be reliable |
| Cache invalidation events | Push changes to holders of decisions | May arrive late or be lost; needs catch-up and time bounds |

Naming a mechanism does not create a guarantee. Verify whether the actual access path enforces it.

### 8.2. Epochs do not solve consistency by themselves

For example, a token is issued with `entitlement_epoch = 12`. Upon revocation, the authoritative source increments the epoch to 13. If the backend reads 13, it can reject the stale decision or require re-evaluation.

However, if the backend reads "current epoch" from a cache still holding 12, the comparison still passes. You must define the freshness of the epoch read source, error handling, and update mechanism.

Epoch granularity also matters:

- Account-wide epochs may force all tokens for the account to re-evaluate whenever one grant changes.
- Tenant- or feature-group-scoped epochs shrink blast radius but add complexity.
- Grant-level versions work well when access decisions know the exact grants used.

New tokens also must not be issued from stale entitlement copies without freshness control. If a refresh flow continuously re-issues revoked claims, short-lived tokens can still prolong access unexpectedly.

### 8.3. Caches must have proper keys and lifetimes

Authorization decision cache keys must cover all influencing dimensions, such as tenant, subject, feature, resource scope, and relevant policy version. Caching solely by `user_id` may accidentally apply one tenant's rights to another tenant.

Cache lifetimes should not exceed known effective boundaries like `valid_until` or `revocation_effective_at`. Even before a cache entry's TTL expires, enforcement points may still need to compare current time against stored bounds.

Cache-eviction events are a fast-path update, not the sole protection if the product promises bounded revocation latency. Maximum lifetimes, re-synchronization, or fresh version checks are needed so lost events do not retain rights forever.

Never assume maximum latency equals a single TTL. Inspect every path that can return `ALLOW`: multi-tier caches, replica lag, refresh cycles, tokens, long-lived sessions, and decision-renewal mechanisms. One session that never re-checks can defeat all time bounds on API caches.

### 8.4. When the authorization service is unreachable

For sensitive operations, lacking sufficiently fresh entitlement evidence typically requires denying or deferring rather than auto-allowing. If the product accepts serving stale decisions for a subset of functionality, define explicit scope and maximum duration bounds.

Never silently turn an authorization lookup error into `ALLOW`. Also never serve an overly stale decision and extend its TTL as if the source had just been verified successfully.

## 9. Distributing revocations via events

### 9.1. Outbox and idempotent consumers

A revocation event may carry:

```json
{
  "eventId": "event-812",
  "tenantId": "tenant-T",
  "grantId": "grant-420",
  "sourceGeneration": 3,
  "grantVersion": 8,
  "eventType": "ENTITLEMENT_REVOKED",
  "effectiveAt": "2027-01-01T00:00:00Z"
}
```

Writing grants, history, and outbox in the same transaction prevents situations where revocation commits but the intent to publish an event is lost due to process crash. Delivery can still duplicate, so consumers must deduplicate by event ID or apply equivalent conditional state updates.

If using an inbox to mark processed events, updating the local projection and marking the inbox must be atomic when sharing a database. Do not mark done first and then fail the entitlement update, or retries may be skipped.

### 9.2. Arriving later does not mean newer

Suppose a consumer receives:

```text
version 8: revoke grant G
version 7: grant or update grant G, delivered late
```

The consumer must not apply version 7 to resurrect G. Use object-level versions genuinely guaranteed by the source, rather than ordering solely by message arrival time.

If the source provides no reliable ordering, the consumer must reconcile against authoritative state or use an event contract explicit enough never to reverse terminal states. Unique event IDs aid replay prevention, but do not by themselves establish ordering.

### 9.3. Old revocation events must not wipe out new rights

Suppose G1 from an old purchase is revoked, then the user validly repurchases and receives G2. A consumer receiving G1's event late that merely executes:

```text
DELETE all feature access for user U
```

could accidentally delete rights from G2 or from another support source.

Projections should preserve grant provenance so only the exact contribution is removed or marked. When effective entitlements are stored as an aggregate value, recompute from remaining valid sources per policy rather than assuming every revocation event means total rights equal zero.

Events from external sources must also be authenticated and linked to the exact tenant, subject, source, and generation. A valid signature does not prove an old event is allowed to affect a new grant.

### 9.4. Propagation confirmation is a separate operational state

The authoritative source may have revoked while an external service has not yet acknowledged. Separate the committed business decision from enforcement or acknowledgment states in dependent systems.

Track processed watermarks, consumer lag, and sync errors to know actual latency. Do not flip a grant back to `ACTIVE` simply because sending a revocation notification failed; preserve the right decision and recover propagation.

## 10. Revocation during in-flight operations

### 10.1. Choosing a clear arbitration point

A request may check permissions before revocation and only write data after revocation commits. This is the gap between checking and using the decision.

Products must choose one rule per operation type:

- Operations accepted before the revocation point are allowed to finish.
- Rights must still be valid at the time significant changes commit.
- For long jobs, rights must still hold at checkpoints or before each irreversible step.

No single rule fits every activity. Avoid letting each service invent a different interpretation unintentionally.

### 10.2. Re-checking is insufficient if race windows remain

When data and permissions reside in the same database, coordinate using transactions, row locks, or version checks under a shared synchronization protocol. Revocation and entitlement-using operations must participate in the same arbitration mechanism.

Simply re-reading `grant.state` and running another unprotected statement can still be interleaved by a revocation. You must prove whether the operation commits before or after revocation according to the order guaranteed by the design.

If execution occurs in an external system, local transactions cannot roll back external effects. You may need identified work commands, bounded execution budgets or permits, verification at the recipient, checkpoints, and appropriate stop or compensation mechanisms.

An outbound network call already made cannot be treated as revoked simply because a flag in the primary system just flipped. Manage in-flight states and uncertain outcomes per the job's contract.

### 10.3. Workers, long-lived connections, and data downloads

| Usage path | Post-revocation risk | Organization to consider |
|---|---|---|
| Job still in queue | Runs using stale authorization decision | Check grant, generation, and state upon claiming work |
| Job currently running | Continues processing or publishes result | Checkpoints, cooperative cancellation, and rules for accepted work |
| WebSocket or data stream | Previously opened session continues receiving new data | Re-check, close session, or stop scoped delivery |
| Pre-signed download URL | Already-issued link works until expiry | Short lifetime, online check, or suitable revocation mechanism |
| Batch API | Single head-of-batch decision covers too much work | Pin scope and check at required points per policy |

Download paths going straight to object storage may bypass the entitlement API. If links do not support early revocation, factor the link's remaining lifetime into actual guarantees, or change the delivery architecture for sensitive resources.

Revoking future access cannot delete copies of data the user has already downloaded. Separate system access control from external copy governance obligations and controls.

## 11. Re-issuance, scope adjustments, and associated benefits

### 11.1. Re-issuance requires new or verified grounds

After revocation, never restore a grant simply because a job retries the issuance step. Valid re-issuance requires checking an active source, the operator's authority, and current policy.

A traceable option is creating a new grant referencing the re-issuance decision. If sharing an identifier across generations, all operations and events must carry the exact generation so old revocations do not affect new issuances.

Never delete revocation history to make it look as if the right always existed. History must explain which intervals were revoked, when rights were re-issued, and on what basis.

### 11.2. Narrowing scope differs from deleting all rights

When downgrading a plan or removing a resource, only the relevant features and scopes should change. Implementation can terminate old grants and issue a new set, or update under a model with explicit versions and history.

Never perform a full entity overwrite from stale data that wipes out a new revocation command. Issuance, scope change, and revocation flows must all guard versions or source state under the chosen protocol.

### 11.3. Do not auto-regrant quotas and promotional benefits

An entitlement enabling a feature differs from credit balances, periodic quotas, or promotional eligibility. Revoking then re-granting a feature must not automatically reset all of those benefits.

For example, if a trial is one-time per policy, re-granting report export must not automatically create another trial period. If access ends while a valid unprocessed charge remains, revocation does not erase that obligation.

## 12. Auditing and reconciling revocation outcomes

An operation must be traceable by target, source, scope, reason, initiating subject, executing service, policy, approval if any, effective time, and resulting version.

Important access decisions should have a correlation ID explaining why they were allowed or denied. Recording every piece of sensitive data is unnecessary; record sufficient evidence regarding grants, bans, versions, and data freshness for investigation.

Useful reconciliation checks include:

- Grant source terminated yet linked grants remain usable outside policy.
- Grant revoked yet local projections still allow beyond committed latency.
- Old events lowering versions or resurrecting terminal states.
- New grants losing rights because a consumer applied an overly broad old source revocation.
- Access succeeding after revocation timestamp without another valid independent grant.
- Revocation lacking authority, missing approval, or referencing the wrong tenant.
- Dependent services slow to acknowledge, losing events, or unable to catch up to source state.

A successful access after G1 is revoked does not prove a bug if G2 still authorizes the exact scope. Audits must examine the actual basis of the decision rather than searching only by feature name.

Conversely, the count of emitted revocation events does not prove every enforcement point stopped allowing access. Measure latency from effective time to the last point accepting a stale decision, per relevant access path.

When discrepancies are found, establish source of truth and scope before fixing. Corrupted projections can be rebuilt from valid sources; mistakenly revoked grants need an authorized re-issuance operation. Recovery tools require deduplication and history to avoid turning fixes into uncontrolled granting paths.

## 13. Logic attack test scenarios

The scenarios below are test designs for this lesson, not test results on a specific system. Inspect responses, source state, projections, tokens, caches, jobs, and audit history alike.

| Scenario | Setup | Result to guarantee |
|---|---|---|
| Swap in another tenant's grant | Send target ID outside caller's scope | Rejected; target object unchanged |
| Expand scope via request | Send flags to revoke all features or all users | Does not exceed authorized scope |
| Bypass approval | Send `approved: true` or call exposed internal API | Rejected without valid approval evidence |
| Backdate revocation | Send past timestamp to manipulate benefits | Applies server's exact time policy |
| Retry with same key | Commit succeeded but response lost | Returns original operation; no repeated side effects |
| Same key different target | Change grant or mode | Conflict; no new effect produced |
| Two concurrent revocations | Let two flows read stale state together | One valid state transition and consistent outcome |
| Revoke G1 while G2 remains | Two independent grants for the same resource | Only G1's contribution removed; remaining rights follow policy |
| Priority ban | G2 valid but scoped ban exists | Denies per defined precedence order |
| Late old grant event | Deliver old version after revocation event | Does not resurrect ended grant |
| Old revocation after re-grant | G1 revoked, G2 granted, replay G1 event | Does not delete or wrongly revoke G2 |
| Unexpired token | Use token issued prior to revocation | Blocked within the access path's time guarantee |
| Stale cache and epoch | Delay updates at authorization checker | Does not extend rights beyond committed bound |
| Refresh token from stale data | Repeatedly request new tokens after revocation | Does not prolong old rights indefinitely |
| Scheduled worker stopped | Advance time past `revocation_effective_at` | Decision blocks on time even though state not yet cleaned |
| Long job or open session | Revoke while job runs or connection open | Stops or finishes per policy; spawns no new work |
| Authorization source unreachable | Simulate lookup timeout | Does not auto-allow outside defined stale-use rules |
| Mid-transaction failure | Inject failure after updating grant, before writing outbox | Entire atomic change rolls back |

Time-boundary tests should use controllable clocks and verify right before, exactly at, and right after the effective timestamp. Concurrency tests need synchronization barriers so threads genuinely overlap at the decision step.

For locks, transactions, and constraints, run integration tests against a real DBMS. For distributed systems, simulate dropped events, replays, reordering, stale caches, and consumer restarts; testing state-transition functions in memory alone does not prove revocation guarantees.

## 14. Applied exercise and design criteria

User U in tenant T holds:

```text
G1: REPORT_EXPORT, project P, subscription source S, generation 3
G2: REPORT_EXPORT, project P, support source M, independently unexpired
G3: REPORT_EXPORT, project Q, contract source C

G1 is revoked effective 2027-01-01T00:00:00Z.
```

Assuming grants combine via "or" with no extra conditions, analyze:

1. U triggers report export for P immediately after G1 is revoked.
2. A security ban on `REPORT_EXPORT` for U in P takes effect, taking precedence over grants.
3. Consumer receives an old-version grant event for G1 after the revocation event.
4. User receives G4 from a new purchase, then G1's revocation event is replayed.
5. API clears cache, yet a previously issued download URL remains valid.

In scenario 1, G2 may still permit access to P; G3 pertains only to Q. Audit must record G2 as the basis, rather than concluding G1 revocation failed simply because the API succeeded.

In scenario 2, the properly scoped ban must block P even though G2 remains valid. It does not automatically ban Q if the decision scope is only P.

In scenarios 3 and 4, states, versions, and source identifiers must prevent resurrecting G1 or wrongly invalidating G4. Retries of old operations still tie to the old grant.

In scenario 5, clearing API caches cannot revoke an independent download path that does not re-check entitlements. If links remain usable longer than policy permits, change link lifetimes or delivery architecture rather than just emitting another cache-eviction event.

A revocation design can be evaluated via a chain of questions:

```text
Who is permitted to revoke this object?
    -> Is it revoking a grant, a source, or creating a scoped ban?
    -> Where are effective time and state ordering established?
    -> Which independent grants remain permitted to apply?
    -> How are retries and old events identified?
    -> How do all enforcement points read sufficiently fresh state?
    -> How are in-flight jobs and issued download paths handled?
    -> What evidence proves actual latency and real-world outcomes?
```

Revocation achieves its goal only when right decisions at the source are enforced within the exact scope where resources are used. Data state, grant combination policy, tokens, caches, workers, and audit history must protect those invariants together.
