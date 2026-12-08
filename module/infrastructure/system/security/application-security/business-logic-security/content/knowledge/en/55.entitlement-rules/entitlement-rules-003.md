# Entitlement expiration: safely enforcing usage validity periods

## 1. Expiration is a business condition

In the **Entitlement Rules** chapter, an entitlement is a usage right granted to a subject within a specific scope. For example: a member may export advanced reports until the end of a subscription period, a customer has a seven-day trial right, or a partner may download a dataset within an approved window.

Entitlement expiration is the rule that the right no longer permits an action after a defined point in time. This is a condition that must be checked where actions are executed, not merely a periodic job flipping states in a database.

Running example:

~~~text
Tenant: ACME
Subject: member An
Feature: REPORT_EXPORT
Scope: project P1
Valid from: 2026-11-01T00:00:00Z
Expires at: 2026-12-01T00:00:00Z
Grant source: entitlement of the current subscription period
~~~

At exact `2026-12-01T00:00:00Z`, An may no longer start a new export under this entitlement. A cleanup worker that has not run yet or a cache still holding state `ACTIVE` must not extend the entitlement.

This lesson focuses on:

- Time, scope, and source invariants of entitlements.
- Object-aware authorization checks rather than role-only checks.
- Distinguishing business validity periods from cache, token, or data TTLs.
- Renewals and revocations under concurrent requests or duplicate events.
- Policies for transactions, long-running jobs, and generated content.
- Testing ways of exploiting gaps at expiration boundaries.

## 2. Modeling a time-bounded entitlement

### 2.1. Rights always travel with a subject and scope

A grant—an entitlement issuance record—must describe at least:

| Component | Meaning |
| --- | --- |
| Tenant | Organizational boundary owning the right |
| Subject | User, group, or service granted the right |
| Feature/action | Permitted action or feature |
| Resource scope | A resource, a set of resources, or an explicitly defined entire tenant |
| Source | Authoritative grant source: subscription, contract, approval, or program |
| Validity | Start time, end time, or explicitly allowed indefinite mode |
| State | Active, expired, or revoked state |
| Revision | Version used to detect changes |
| Issuance reference | Business identifier of the issuance |

A `REPORT_EXPORT` right for project P1 does not automatically allow exporting project P2. An unexpired right in tenant A must not be used on tenant B resources.

An administrative role also does not automatically extend entitlement expiration. Authority to manage grants and rights to use a feature may be governed by two distinct policies.

### 2.2. Using half-open time intervals

Reference convention:

~~~text
valid_from <= t < expires_at
~~~

The start point is inclusive; the end point is exclusive.

~~~text
t < valid_from              → not yet effective
valid_from <= t < expires_at → usable if other conditions are met
t >= expires_at             → expired
~~~

This convention prevents two consecutive periods from both granting rights at a single boundary instant. It also enables exact testing at the expiration timestamp.

If the UI says "usable until the end of the 30th", the server must translate that display convention into a concrete instant in the published time zone. Do not store an ambiguous date string and leave each service to interpret it differently.

For instance, a program ending at the start of the next day in a business time zone must be converted to UTC using the appropriate time zone rules. Do not assume every local day is the same 24-hour duration.

### 2.3. Expiration is not the only condition

Given a grant `g` and decision time `t`:

~~~text
grant_valid(g, t) =
    matching tenant, subject, action, and resource scope
    AND state permits usage
    AND valid_from <= t
    AND (grant is permitted to be perpetual OR t < expires_at)
    AND grant source remains eligible
    AND not revoked
~~~

The final decision also requires object permissions, membership status, and usage limits:

~~~text
allow(action, resource, t) =
    actor is authenticated
    AND actor is permitted to operate on resource
    AND no blocking condition applies
    AND there is a valid grant or policy-valid grant combination
    AND quota remains if the action consumes quota
~~~

A suspended tenant may be blocked even if individual grants remain unexpired. Someone removed from a project must not use an old grant to continue accessing that project.

### 2.4. Multiple sources must not be merged arbitrarily

Suppose someone holds two independent grants for the same feature and scope:

~~~text
Grant A: valid until day 10
Grant B: valid until day 20
~~~

If policy permits **any single valid independent grant**, A expiring does not invalidate B. Do not let a worker processing A turn off a shared flag `can_export=false` and mistakenly disable B.

Conversely, if an action requires both a feature entitlement and project membership simultaneously, usable duration is bounded by both. Do not take the maximum expiration to bypass an expired mandatory condition.

Distinguish clearly between:

- Alternative relationship: any one valid source suffices.
- Dependent relationship: every mandatory condition must hold.
- Veto condition: suspension or access bans can block remaining grants.

No single `MAX(expires_at)` fits every entitlement model.

## 3. Business invariants to protect

### 3.1. Do not use entitlements outside their validity interval

Under a policy checking at action start time:

~~~text
A new action is accepted
  ⇒ There is evidence of a valid right at the decision time.
~~~

Specifically, a time-bounded grant must not permit an action when `decision_time >= effective_end`.

`effective_end` is the bound after considering all mandatory time conditions. For conditions that must all hold together, it can be:

~~~text
effective_end = min(
    grant.expires_at,
    source.allowed_until,
    membership.allowed_until,
    approval.allowed_until
)
~~~

Include only bounds that actually apply; a component without an expiration must not be interpreted as day 0 or turn the entire calculation into "perpetual".

Sources with a grace period must supply `allowed_until` per the approved grace policy. Do not arbitrarily add a few minutes inside each service's evaluation result.

### 3.2. Do not turn missing data into perpetual rights

The `expires_at = null` field is only allowed if the record explicitly declares `PERPETUAL` mode and the authoritative source is permitted to grant it.

The following cases must be rejected or routed to error handling:

- A bounded grant missing an expiration date.
- An expiration date not strictly after the start date.
- A mandatory grant source cannot be found.
- Tenant or scope cannot be determined.
- The required policy version cannot be read.

Never use a rule like "if date parsing fails, skip the check". Never treat a failure to read a data source as evidence that the source is still active.

If the product supports offline usage, offline rights must be pre-defined with explicit scope and validity bounds, not produced by arbitrary error-handling branches.

### 3.3. Renewals must not multiply with retries

A renewal event must produce only one effect. For example, re-delivering the same invoice or next-period approval must not extend the validity period again.

Wrong:

~~~text
Each time the event arrives:
  expires_at = current time + 30 days
~~~

Replaying the same event on another day produces a different new expiration. Anyone able to replay the flow can turn a bounded right into a sliding indefinite right.

Instead, use the period or interval defined by the authoritative source along with a unique business identifier for the renewal. If adding duration is necessary, do it once per durable command ID against an explicitly defined anchor timestamp.

### 3.4. Expiration must not erase evidence of benefit consumption

If a trial is granted only once, letting the trial expire must not delete the consumption marker so the user can sign up for the same benefit again.

Data serving validity checks, audit history, and duplicate-grant prevention evidence have different lifecycles. A record that no longer permits usage may still need to be retained to prevent replaying issuance events.

Deleting grants is not a general way to implement expiration.

## 4. Separating business validity periods from TTLs

### 4.1. Four commonly confused kinds of time

| Time type | Question it answers | Does not guarantee on its own |
| --- | --- | --- |
| Entitlement validity | Until when may the subject start or continue actions? | That data will be deleted on time |
| Cache TTL | How long is a copy kept or reused? | That the right stays valid throughout the TTL |
| Token lifetime | During what interval is the token accepted? | That the underlying grant has not been revoked |
| Storage/cleanup TTL | When is data eligible for deletion? | That all subsequent requests are blocked |

A cache still holding a grant record does not mean the grant still confers rights. An unexpired token does not mean the underlying subscription is still active.

Storage-mechanism TTLs generally should not be used as business decision clocks. Handlers need to compare time against persisted validity conditions.

### 4.2. Sliding caches must not extend grants

Suppose a grant expires at 12:00 and cache TTL is 10 minutes:

~~~text
11:58: Cache allow result.
12:03: New request reads cached allow.
~~~

If the cache stores only a boolean and trusts the TTL, the 12:03 request may be wrongly authorized.

A cached positive decision should carry at least:

~~~text
tenant + subject + action + resource scope
grant/source revision
evaluated_at
effective_end
required policy version
~~~

When reusing a cache entry, `now < effective_end` must still be checked. Maximum cache age must not exceed remaining entitlement validity:

~~~text
cache_lifetime <= min(
    cache_policy_limit,
    effective_end - decision_time
)
~~~

If remaining time is non-positive, deny access and do not pass a 0 TTL that a caching library interprets as infinite storage.

A sliding cache, refreshed on each access, changes only the copy's age; it must not alter the entitlement's `effective_end`.

### 4.3. Token lifetime must stay within delegated rights

If a token carries a bounded entitlement:

~~~text
token.expires_at <= effective_end of the delegated right
~~~

The token must also be bounded by subject, tenant, audience, and appropriate resource scope. If the token represents time at coarser granularity, rounding must not push expiration past the business end time.

Short token lifetimes do not solve instant revocation on their own. If early revocation is required, there must be current state or revision checks, an invalidation mechanism, or a delegation model designed for that requirement.

Clock-skew allowances during token verification also should not silently turn into an entitlement grace period. Policy must state what is tolerated at the authentication layer versus the business authorization layer.

## 5. Choosing when to check entitlements

### 5.1. Three distinct policies

| Policy | Rule | Example |
| --- | --- | --- |
| Admission | Right must be valid when the action is accepted | Accepting a committed processing job |
| Execution/delivery | Right must be valid when the task starts or output is delivered | Exporting and downloading sensitive reports |
| Continuous | Right required at checkpoints throughout usage | Content streaming sessions or long-running tasks |

Never merely write "check expiration" without choosing the enforcement points. The same job may be accepted before expiration yet execute after expiration; whether that is valid or wrong depends on the published policy.

In this lesson's example:

- Creating an export command requires a valid right at acceptance decision time.
- The worker must re-check when starting processing.
- Downloading the result is a new action requiring checks on resource read permission and current result-access policy.
- A retry must not spawn a new job after expiration simply because the previous job was validly accepted.

This is the reference policy. If a product allows completing jobs accepted before expiration, persist that commitment explicitly rather than letting workers guess.

### 5.2. Do not promise conditions the transaction cannot guarantee

A transaction may check permissions at 11:59:59.900 and commit at 12:00:00.100. Checking under a lock does not turn that into "committed before expiration".

If the policy is admission, recording the decision time prior to expiration may suffice. If the requirement is completing an action before a deadline, design a protocol and execution bound meeting that requirement; an `if (now < expiresAt)` check before doing work does not prove completion time.

Also define the relationship with revocation: an action accepted before a revocation command wins the lock may be allowed to proceed under an admission policy. To block incomplete actions as well, appropriate cancellation or re-checking mechanisms are needed.

### 5.3. Long tasks must not use worker privileges to bypass the requester

Jobs should store:

- Original tenant, subject, and resource.
- Requested action.
- Associated grant or authorization decision.
- Revision and acceptance timestamp.
- Execution policy and deadline, if any.
- Business deduplication identifier.

A worker holds a service identity to operate the queue, not blanket permission to act on behalf of everyone. It must evaluate the delegated rights or the job's business commitment properly.

If a job waits in the queue past expiration and the execution policy no longer permits it, the worker must reject or terminate it in an appropriate state. Do not auto-extend it to "help the job finish".

### 5.4. Generated outputs and download links are a separate permission layer

A file generated before expiration does not automatically remain public afterward. Define:

- Who may view or download it.
- Whether download rights depend on current entitlements or purchased output retention rights.
- When download links expire.
- Whether links can be revoked early.
- Whether tenant and resource conditions continue to be checked.

If using pre-signed links that do not call back into the authorization system on download, link lifetime must stay within appropriate delegated rights. If instant revocation is required and the link mechanism does not support it, change the delivery design; shortening TTL only shrinks the window rather than creating immediate revocation.

Bytes a user validly received earlier cannot be clawed back by expiring a grant. Expiration governs subsequent actions and accesses per policy.

## 6. States, sources, and renewals

### 6.1. Materialized state does not replace time comparisons

A simple model:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: Granted from valid source
    ACTIVE --> EXPIRED: Reached expiration and recorded
    ACTIVE --> REVOKED: Revoked prior to expiration
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

The `ACTIVE` state indicates only that the grant has not yet been materialized into a terminal state. The time predicate can still evaluate to "not yet started" or "already expired".

If the UI needs to distinguish not-yet-active grants, add a state or derive the label from `valid_from`. Never let a delayed activation worker be the sole gate enabling usage.

In the reference model:

- An active grant can be extended via controlled updates and incrementing the revision.
- Ended grants do not come back to life because of old events.
- Issuing for a new term after a grant expires should create a new grant/term identity.
- A revoked grant must not be restored merely because of a renewal notification; re-granting requires a new authoritative decision.

A product may choose to keep the same ID across terms, but then requires a separate term/generation field to distinguish new rights from evidence and events of old terms.

### 6.2. Renewals come only from authoritative sources

Clients may submit a renewal request, but cannot self-confirm it:

~~~json
{
  "expiresAt": "2099-01-01T00:00:00Z",
  "paid": true,
  "sourceStatus": "ACTIVE",
  "skipApproval": true
}
~~~

The server must verify the corresponding source, term, payment, or approval per the product model. Approved details must match subject, feature, resource scope, and granted interval.

For events from external systems, authenticating the source is necessary but insufficient. You must also reconcile the event against the authoritative object, tenant, term, and state. A genuine event from a prior term does not prove the next term was paid.

### 6.3. Guarding against out-of-order events

Example:

~~~text
Grant revision 4 expires at T1.
Valid renewal creates revision 5, expiring at T2 > T1.
Old worker still holds work item "expire revision 4 at T1".
~~~

The old worker must not mark revision 5 expired based on that work item. Expected revision and expected end time must be checked.

Similarly, an old renewal event must not overwrite a newer end time or restore a revoked grant. If the source provides meaningful revisions/sequences, apply them within the proper scope. Do not use webhook receipt time as business ordering.

If the source provides no reliable ordering, query authoritative state and reconcile instead of guessing by arrival order.

### 6.4. Grace periods must be explicitly modeled rights

If a product offers a grace period, define:

- Which states qualify.
- Which features remain usable.
- Maximum duration and anchor point.
- Who may extend or terminate it.
- Relationship to suspension, fraud, and revocation.
- Whether grace can be re-claimed multiple times via retries or plan switches.

Do not implement "if check fails, grant another 24 hours from now". Every call would create a new deadline and potentially keep rights alive indefinitely.

## 7. Minimal data model

The PostgreSQL schema below illustrates one grant for one subject. It does not yet include membership, grant source, policy, renewal history, or audit tables:

~~~sql
CREATE TABLE entitlement_grant (
    tenant_id UUID NOT NULL,
    grant_id UUID NOT NULL,
    subject_id UUID NOT NULL,
    feature_code TEXT NOT NULL,
    scope_kind TEXT NOT NULL
        CHECK (scope_kind IN ('TENANT', 'RESOURCE')),
    resource_id UUID,
    source_id UUID NOT NULL,
    issuance_ref UUID NOT NULL,
    validity_kind TEXT NOT NULL
        CHECK (validity_kind IN ('BOUNDED', 'PERPETUAL')),
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    state TEXT NOT NULL
        CHECK (state IN ('ACTIVE', 'EXPIRED', 'REVOKED')),
    revision BIGINT NOT NULL CHECK (revision > 0),
    PRIMARY KEY (tenant_id, grant_id),
    UNIQUE (tenant_id, issuance_ref),
    CHECK (
        (scope_kind = 'TENANT' AND resource_id IS NULL)
        OR
        (scope_kind = 'RESOURCE' AND resource_id IS NOT NULL)
    ),
    CHECK (
        (validity_kind = 'BOUNDED'
            AND expires_at IS NOT NULL
            AND expires_at > valid_from)
        OR
        (validity_kind = 'PERPETUAL' AND expires_at IS NULL)
    )
);

CREATE INDEX entitlement_expiry_candidates
ON entitlement_grant (expires_at, tenant_id, grant_id)
WHERE state = 'ACTIVE' AND validity_kind = 'BOUNDED';
~~~

Here `issuance_ref` identifies one issuance for one grant. If one decision issues multiple rows, each row needs its own identity or a corresponding composite key.

Composite foreign keys in a full schema must keep subject, source, and resource within the appropriate tenant boundary. Do not treat rows containing the same client-sent `tenant_id` as proof that the relationship is valid.

Constraints protect row-level domains, but do not prove a source is permitted to grant perpetual access or that an actor may renew. Those conditions belong to business commands and authoritative data.

## 8. Checking rights where effects are produced

### 8.1. Checking in the controller is not enough

Unsafe flow:

~~~text
Controller sees grant is still valid.
Request waits for a lock or waits in a queue.
Grant expires or is revoked.
Service still produces the effect based on the stale check result.
~~~

Check results must bind to the business decision point. For a local action requiring a transaction, permissions and the data the action relies on must be read under appropriate synchronization.

One implementation pattern uses:

1. Check authentication and tenant before the transaction.
2. Lock foundational states such as tenant, membership, and grant source per a shared protocol.
3. Lock or verify revisions of relevant grants.
4. Lock resources or quota counters about to change.
5. Capture the decision timestamp after waiting on necessary locks.
6. Evaluate permissions and apply changes within the same transaction.
7. Record decision evidence alongside the effect and commit.

Lock ordering must be consistent and shared across issuance, renewal, revocation, source changes, and resource execution. Locking only the grant does not stop another transaction from suspending the source in another table if the two flows lack a compatible synchronization point.

For veto conditions like tenant suspension, read and protect the corresponding authoritative record; do not lock only positive grants found.

### 8.2. Capturing time after waiting for locks

In PostgreSQL, `CURRENT_TIMESTAMP` binds to transaction start time. If a transaction waits long for a lock, it may no longer reflect the decision time after acquiring the lock.

Under a policy checking current time after waiting, capture a value from `clock_timestamp()` and use it consistently for that decision:

~~~sql
-- Relevant business locks have already been acquired per the shared protocol.
SELECT clock_timestamp() AS decision_time;
~~~

This timestamp is determined by the server/database, not a self-declared `clientNow` parameter.

Every service needs a consistent clock policy and drift control. Accurate boundaries across multiple machines cannot be guaranteed by letting each machine arbitrarily add a padding buffer.

### 8.3. Time predicates must appear on the execution path

Example querying a properly selected and protected grant:

~~~sql
SELECT grant_id, revision, expires_at
FROM entitlement_grant
WHERE tenant_id = :tenant_id
  AND grant_id = :grant_id
  AND subject_id = :subject_id
  AND feature_code = :feature_code
  AND (
      scope_kind = 'TENANT'
      OR (scope_kind = 'RESOURCE' AND resource_id = :resource_id)
  )
  AND state = 'ACTIVE'
  AND valid_from <= :decision_time
  AND (
      validity_kind = 'PERPETUAL'
      OR (
          validity_kind = 'BOUNDED'
          AND expires_at > :decision_time
      )
  );
~~~

`decision_time` is the trusted value just captured, not request data. This query expresses only the grant's local condition; source conditions, membership, object permissions, and vetoes must still be checked.

If multiple alternative sources exist, evaluate the grant set per defined policy. One failing grant does not veto other independent grants; one succeeding grant also does not erase a tenant-level ban.

### 8.4. Java predicate sketch

~~~java
boolean timeAndStateAllow(EntitlementGrant grant, Instant decisionTime) {
    if (grant.state() != GrantState.ACTIVE) {
        return false;
    }
    if (decisionTime.isBefore(grant.validFrom())) {
        return false;
    }

    return switch (grant.validityKind()) {
        case BOUNDED ->
            grant.expiresAt() != null
                && decisionTime.isBefore(grant.expiresAt());
        case PERPETUAL ->
            grant.expiresAt() == null;
    };
}
~~~

This is a helper checking state and time, not a complete authorization function. Callers must still verify that the source is permitted to grant that mode, plus scope, object, and other conditions.

Do not let utilities call different clocks inside the same decision. Passing a trusted `Instant` enables clean boundary testing; in production, callers must still capture it at the exact decision point.

### 8.5. Storing decision evidence

A receipt or audit record may store:

~~~text
operation_id
tenant, subject, action, resource
authorization_decision_time
grant_id, grant_revision
relevant source/policy revision
effective_end used
operation_policy: ADMISSION / EXECUTION / CONTINUOUS
~~~

This evidence helps explain why an action was allowed. It is not inherently an indefinitely replayable token for new actions.

If the acceptance transaction emits an outbox message for later work, the consumer must obey the chosen job policy. An event committed before expiration is insufficient for an action requiring checks at execution or delivery.

## 9. Renewals, revocations, and concurrent contention

### 9.1. Renewal is a sensitive command

A renewal transaction should:

1. Authenticate and check authority to manage the specific grant.
2. Claim command idempotency ownership.
3. Lock source and grant per the shared protocol.
4. Verify the authoritative renewal period or approval.
5. Check current state, revision, and validity bounds.
6. Record the renewal effect once per business identifier.
7. Update expiration, increment revision, record audit and outbox.
8. Complete the idempotency outcome within the same transaction.

A source confirming "usable until date X" must resolve to a verified instant X. Do not add another interval merely because the handler re-receives the same notification.

### 9.2. Conditional update for pre-expiration renewal

Illustrative SQL for a finitely bounded source:

~~~sql
UPDATE entitlement_grant
SET expires_at = :new_expires_at,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND grant_id = :grant_id
  AND revision = :expected_revision
  AND state = 'ACTIVE'
  AND validity_kind = 'BOUNDED'
  AND :decision_time < expires_at
  AND :new_expires_at > expires_at
  AND :new_expires_at <= :source_allowed_until
RETURNING revision, expires_at;
~~~

The expiration and source-bound parameters are verified by the server; do not take them verbatim from the payload and assume that is check enough.

Exactly one row must be updated. If 0 rows are returned, the grant may have expired, been revoked, changed revision, or the request may no longer fit. Re-read and handle per business logic; do not strip conditions just to "retry until it succeeds".

For an already-expired grant, a new term issuance flow creates a new identity per the reference model. Do not use the pre-expiration renewal SQL to auto-restore old rights.

If validity must be shortened due to a source adjustment, that is a separate command with appropriate permissions and evidence. Applying `GREATEST(old_end, incoming_end)` to every event can hide a valid shortening decision.

### 9.3. Idempotency and renewal identifiers

HTTP idempotency keys protect retries of a single client command. They do not prevent the same renewal period from being processed across two keys or two consumers.

A durable constraint is needed, such as:

~~~text
UNIQUE(tenant, grant_or_term, renewal_business_reference)
~~~

The reference may be an approval decision line, an issued benefit period, or another appropriate source identifier. A technical event ID is not always identical to a business benefit.

The deduplication record, validity change, and audit must commit together. If the deduplication record commits while the grant update fails in another transaction, retries might be skipped even though renewal never occurred.

### 9.4. Revocation does not wait for expiration

Revocation can occur when a member leaves the organization, a source is suspended, or a grant was issued in error.

Revocation requires:

- Proper actor and management scope.
- Conditional state transition.
- Revision increment.
- Recording reason and evidence.
- Executing derived-right invalidation mechanisms required by policy.

A request waiting on a lock must re-evaluate after a revocation command wins the lock. If policy allows continuing an action admitted before revocation, that must be recorded explicitly rather than inferred from a stale allow cache.

### 9.5. Contention between renewal and revocation

Suppose two commands operate on grant revision 8:

~~~text
Command A: renew to new term.
Command B: revoke because member is no longer eligible.
~~~

Locks or revision checks must give them a clear order. Once revocation takes effect, a renewal based on the old revision must not restore the grant. If renewal wins first, the revocation command must still evaluate current state and may revoke the new revision per its authority.

Do not treat a "renewed" event as overriding every state. Rights originate from ongoing eligibility, not merely from having had a renewal transaction.

## 10. Expiration workers and derived events

### 10.1. Workers handle materialization, not all authorization decisions

Expiration workers are useful for:

- Updating status for administrative queries.
- Sending notifications.
- Closing resources or sessions per policy.
- Cleaning copies and supporting reconciliation.
- Recording lifecycle completion history.

If the worker stops for an hour, rights expiring during that hour must still be blocked by the time predicate on the execution path. This is the single most important invariant of expiration.

### 10.2. Work items must carry expected revision

A worker can fetch a candidate list using the index and process each grant in a transaction. After acquiring needed locks, it re-checks:

~~~sql
UPDATE entitlement_grant
SET state = 'EXPIRED',
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND grant_id = :grant_id
  AND revision = :expected_revision
  AND state = 'ACTIVE'
  AND validity_kind = 'BOUNDED'
  AND expires_at = :expected_expires_at
  AND expires_at <= :decision_time
RETURNING revision;
~~~

A candidate may have been renewed since the scan. If 0 rows update, the worker must not emit a "current grant expired" event from stale data. It can discard the stale work item or route the object to re-evaluation.

If the update succeeds, record audit and outbox in the same transaction. An event key based on grant, resulting revision, and transition type prevents emitting duplicate effects.

### 10.3. Consumers must understand event scope

A `GrantExpired` event concerns a specific grant or term. It does not necessarily mean the subject lost the entire feature.

Consumers updating aggregated rights must:

- Check revision or generation.
- Consider alternative still-valid grants.
- Never apply old events to a new grant.
- Handle duplicates safely.
- Re-query the authoritative source when state cannot be determined cleanly.

For instance, a trial grant expires while a paid subscription grant is already active. The consumer must not turn off the feature merely because the trial-expired event arrives after the subscription event.

### 10.4. Data TTL and history retention

Data cleanup jobs must not delete records before required evidence has been retained per retention policy. History may be moved to separate storage, while preserving evidence needed to prevent the same benefit from being re-granted while relevant.

Do not use "record no longer exists" as the sole distinction between never granted, expired, and revoked. Those three cases carry different business consequences.

## 11. APIs, caches, and observability

### 11.1. Displaying expiration without handing decisions to clients

A read API may return:

~~~json
{
  "feature": "REPORT_EXPORT",
  "scope": {
    "kind": "RESOURCE",
    "resourceId": "project-p1"
  },
  "effective": false,
  "reason": "ENTITLEMENT_EXPIRED",
  "validFrom": "2026-11-01T00:00:00Z",
  "effectiveEnd": "2026-12-01T00:00:00Z",
  "evaluatedAt": "2026-12-01T00:00:00Z",
  "revision": 12
}
~~~

`effective` is the evaluation result at the returned time and scope, not an indefinite commitment for future requests.

UI countdown timers serve user experience only. Enforcement endpoints must re-check themselves; users changing their machine clock or keeping an old tab open must not keep rights alive longer.

### 11.2. Distinguishing expiration from out-of-scope and system errors

Illustrative business error codes:

| Code | Meaning |
| --- | --- |
| `ENTITLEMENT_NOT_YET_VALID` | Start time has not been reached |
| `ENTITLEMENT_EXPIRED` | No matching grant remains due to expiration |
| `ENTITLEMENT_REVOKED` | Associated grant has been revoked |
| `ENTITLEMENT_SCOPE_MISMATCH` | Does not apply to the target object |
| `ENTITLEMENT_SOURCE_INACTIVE` | Source is no longer eligible |
| `ENTITLEMENT_REVISION_CHANGED` | State changed, re-read required |
| `AUTHORIZATION_STATE_UNAVAILABLE` | Authoritative state could not be determined |

Exact responses must obey information-disclosure policies. For out-of-tenant objects, do not return another party's expiration dates or grant sources.

Failures reading the authorization system are not necessarily expiration errors. Temporary errors may be returned so clients can retry, while disallowing new effects without authorization grounds.

### 11.3. Retries after expiration must not become new actions

A command that succeeded before expiration can be retried with the same idempotency key to retrieve the result. The server must distinguish:

- Looking up the receipt or result of an already-executed action.
- Creating a new execution.
- Generating a new token or download link.
- Reading sensitive result contents.

Retries create no extra jobs, reset no deadlines, and issue no new capabilities simply because an old receipt exists. Permission to read history or download results must obey current policies for those actions.

If receipts remain readable after losing feature usage entitlements, model historical-read permissions separately. Do not assume returning the full response containing confidential data is always safe.

### 11.4. Monitoring invariant violations

Indicators worth tracking include:

- Allow decisions with `decision_time >= effective_end`.
- Jobs starting after expiration in violation of execution policy.
- Bounded grants missing an end date.
- Duplicate renewal events changing revisions or expiration dates multiple times.
- Old workers overwriting newer revisions.
- Caches returning entitlements past expiration.
- Revoked grants restored by old events.
- Expired grants remaining `ACTIVE` too long in administrative data.
- Trials re-granted after old history was deleted.

Delayed administrative state updates are an operational issue; allowing expired actions is an authorization enforcement flaw. The two indicators must be separated to prioritize properly.

Audits should record tenant, subject, grant/term, revision, resource, action, decision time, source, and reason. Do not put tokens or authentication secrets in logs.

## 12. Testing logic attack scenarios

### 12.1. Exact time boundary testing

Use a controllable clock in tests instead of waiting in real time:

~~~text
valid_from = S
effective_end = E

S - one resolution unit → deny: not yet valid
S                       → may allow
E - one resolution unit → may allow
E                       → deny: expired
E + one resolution unit → deny: expired
~~~

Choose a resolution unit matching actual data, such as microsecond timestamps in the target environment; do not assume all storage and comparison layers retain identical precision.

Repeat when the worker is stopped and the row state is still `ACTIVE`. The result at E must remain unchanged.

### 12.2. Caches, tokens, and client clocks

| Test case | Behavior | Result to prove |
| --- | --- | --- |
| Cache allow before expiration | Populate cache at E−2 min, call again after E | Blocked even though cache TTL has not expired |
| Sliding cache | Access continuously around deadline | Does not push effective end forward |
| Client clock tampering | Client sends past timestamp | Server does not use it as decision time |
| Token outlives grant | Token still valid but grant expired | Does not create out-of-entitlement actions |
| Old token/link after revocation | Replay issued capability | Behavior matches chosen revocation model |
| Missing end date | BOUNDED grant with corrupted data | Not inferred as perpetual |
| Granularity mismatch | Convert between timestamps and second-level tokens | Rounding does not extend entitlement |
| Authorization source outage | Simulate failure reading required source | Does not auto-allow via error branch |

### 12.3. Object permissions and multiple sources

- Subject has a grant in tenant A but calls a tenant B resource: denied.
- Grant for project P1 used on P2: rejected.
- Grant A expired, independent grant B still valid: follows alternative policy, not mistakenly disabled.
- Grant unexpired but member removed from project: fails membership condition.
- Perpetual grant while tenant is suspended: veto condition remains in force.
- Feature entitlement unexpired while resource approval expired: does not take maximum expiration to allow.

### 12.4. Contention between renewal, expiration, and revocation

**Case A — Stale worker after renewal**

~~~text
Initial:
  Grant revision 4, expires_at = E1.
  Worker holds candidate revision 4/E1.

Valid renewal:
  Grant becomes revision 5, expires_at = E2 > E1.

Old worker runs:
  Does not update revision 5 to EXPIRED based on E1.
  Does not emit aggregate disable effects from stale candidate.
~~~

**Case B — Duplicate renewal**

Send the same renewal reference across multiple requests or events, potentially with different HTTP keys. Only one effect occurs per business identity; the deadline does not increase with retries.

**Case C — Revocation racing with renewal**

Steer two transactions to the lock point simultaneously. If revocation wins, renewal using the old revision must not restore the grant. If renewal wins first, the subsequent revocation decision can still block current state per its authority.

**Case D — Request waiting on lock past expiration**

~~~text
Transaction starts before E.
Request blocks on lock.
After E, request acquires all locks.

Expectation:
  Decision time is captured after waiting.
  Transaction start time is not used to approve a new admission.
~~~

**Case E — Decided before expiration, committed after expiration**

Allow an action admitted before E to commit after E. Verify it obeys the chosen policy and audit records the exact decision timestamp. Do not assert "commits always occur before E" if the design does not guarantee it.

Concurrency cases should use barriers/latches and a database with locking semantics matching the deployment environment. Sequential calls or random sleeps do not prove protocol correctness.

### 12.5. Queues and long-running actions

| Scenario | Outcome under reference policy |
| --- | --- |
| Job accepted before expiration, worker starts after expiration | Worker does not start if execution check is no longer valid |
| Worker holds powerful system role | Does not use that role to unconditionally override subject limits |
| Retry job after expiration | Does not spawn a new job or auto-extend deadline |
| File created before expiration, downloaded after expiration | Separately evaluates download and resource permissions |
| Long session reaches checkpoint after expiration | Stops or restricts per defined continuous policy |
| Consumer receives expired event for old term | Does not invalidate new term |
| Revoked between two checkpoints | Behavior stays within designed revocation bounds |

For continuous models, check both maximum intervals between checkpoints and in-flight actions. Periodic checks alone do not guarantee millisecond-exact stops; if tighter boundaries are needed, resource execution mechanisms must support them.

### 12.6. Fault injection and invariant checks

Inject faults after recording renewal evidence but before updating the grant, after updating the grant but before audit/outbox, and after commit but before response.

Expectations:

- Failures before commit leave no partial effects.
- Retries after commit locate the exact existing outcome.
- No extra duration added or benefits re-issued.
- Consumers receiving duplicate outbox messages create no additional effects.

You can generate sequences like:

~~~text
Grant → use → renew → retry → revoke
→ old renewal event → old expiration worker
→ grant valid new term → old term expiration event
~~~

After each step, verify:

- Permissions respect exact tenant, subject, and resource scope.
- No allows outside valid intervals at the chosen checkpoints.
- Revisions are not overwritten by stale decisions.
- No revoked grant resurrects itself.
- Benefits are granted only the exact number of times permitted by the program.
- Aggregated state matches current sources.

For an unchanged set of grants and policies, once time passes the final end point, access cannot spontaneously reappear. This property catches sliding deadlines, faulty null handling, and cache branches that extend entitlements.

## 13. Design flaws to spot during review

| Problematic design | Risk | Remediation |
| --- | --- | --- |
| Checking only `state = ACTIVE` | Slow workers let rights outlive expiration | Compare timestamps directly on the execution path |
| Deleting grants via TTL to revoke rights | Late deletion or replicas retain rights | Authoritative time and state predicates |
| Caching a single allow boolean | Unknown when the entitlement ends | Carry effective end, scope, and revision |
| Renewing from `now + duration` per event | Retries extend rights indefinitely | Authoritative source anchors and unique renewal identity |
| Expiration events containing only subject/feature | Accidentally turns off a new grant or term | Carry grant/term identity and revision |
| Using `MAX(expires_at)` across all sources | Ignores mandatory dependencies | Model alternative, dependent, and veto relationships |
| Representing perpetual rights via missing date | Corrupted data becomes perpetual access | Explicit validity kind and constraints |
| Worker using full service privileges to process jobs | Bypasses requester's expiration | Check delegated rights and execution policy |
| Retries unconditionally issuing new tokens or links | Old receipts turn into fresh permissions | Separate history reads, capability issuance, and execution |
| Relying solely on token expiry for immediate revocation | Old tokens continue to be accepted | Version checks or appropriate revocation mechanisms |
| Deleting trial history upon expiration | Same benefit can be claimed again | Retain anti-replay evidence per business lifecycle |

## 14. Design completion criteria

An entitlement expiration mechanism must answer:

- What convention represents and compares validity intervals?
- Which clock is authoritative, and where is time captured?
- Which sources and object relationships constrain the right?
- How does one grant expiring affect access when alternative grants exist?
- Are checks performed at admission, execution, delivery, or continuously?
- Until when may caches, tokens, and download links remain valid?
- Under what protocol do renewals, revocations, and old workers contend?
- By which identity are renewal events or requests deduplicated?
- If workers stop operating, are post-expiration actions still blocked?
- Which historical evidence must remain to prevent re-granting benefits?

Expiration is safely enforced when **time is part of the authorization decision at the exact effect-producing point**, bound to the current subject, resource, and grant source. Workers assist data lifecycle; transactions guard against contention; revisions and idempotency prevent stale events or duplicate requests from extending rights beyond policy.
