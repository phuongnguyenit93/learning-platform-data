# Consent dependent feature: controlling features dependent on consent

## 1. What is a consent dependent feature?

In the **Consent Rules** chapter, a *consent dependent feature* is a feature permitted to execute a specific activity only when appropriate consent from the data subject exists. This condition must be enforced wherever the business activity runs, including APIs, background jobs, scheduled runs, and data export paths.

For example, a shopping platform offers product recommendations based on purchase history. Users can use their accounts, place orders, and view their history without enabling personalized recommendations. To build recommendation profiles from purchase history, the system requires consent for the `purchase-personalization` purpose.

Two actions must be distinguished:

- **Enabling a UI preference** expresses a desire to use the feature.
- **Granting consent** creates a scoped, recorded, and revocable decision.

A UI toggle does not by itself prove the system is allowed to read data, build profiles, or send data to partners. Conversely, active consent does not automatically grant permission to access someone else's account or objects.

The business logic security goal is to uphold the rule: every execution path for the same activity must obey the same consent conditions, even when callers bypass the UI, alter parameters, resend requests, or trigger a previously queued job.

## 2. Define invariants before designing endpoints

### 2.1. Execution permission rules

Suppose the personalization feature uses an account's purchase history. At the decision point for executing one unit of processing, the permission condition can be expressed as:

```text
canExecute = authenticatedActor
          AND actorMayPerformActionOnObject
          AND objectBelongsToExpectedTenantAndSubject
          AND featureIsAvailable
          AND consentIsGranted
          AND consentScopeMatchesOperation
          AND consentPolicyVersionIsAccepted
          AND consentIsNotExpiredAtDecisionTime
```

Conditions combine with **AND**. An enabled feature flag, valid subscription tier, or admin role does not replace the consent requirement of an activity designed to depend on consent.

`consentScopeMatchesOperation` must match the dimensions that actually affect the decision: subject, tenant, purpose, data categories, and recipients if applicable. You do not need to expose every dimension as client-declared strings; the server can map an activity to a defined scope.

Example:

| State | Generate recommendations from purchase history | Business outcome |
|---|---|---|
| Authorized on account, valid personalization consent | Allowed | Uses exact data within scope |
| Authorized on account, not yet consented | Disallowed | Displays popular recommendations without using personal history |
| Valid notification consent, missing personalization consent | Disallowed | Two purposes do not substitute for each other |
| Has consent, calls API for someone else's account | Disallowed | Object-level authorization check fails |
| Feature flag off, consent still valid | Does not run feature | Consent does not force the system to provide the feature |
| Consent store error or indeterminate state | Does not run consent-dependent branch | Can use an already-permitted basic branch |

Do not use fallbacks as a way to continue the same activity under a different name. If something labeled "popular recommendations" still reads purchase history to rank results, that branch still depends on personalization consent.

### 2.2. One feature can have multiple activities

Feature names are often broader than consent scopes. Split features into activities with explicit conditions:

```text
Recommendations page
├── Read public product catalog: does not require personalization consent
├── Rank using purchase history: requires purchase-personalization
└── Send profile to partner: requires scope for corresponding recipient and purpose
```

If an activity requires two independent consents, both must be valid. If two implementation paths are alternatives, pick the branch whose conditions are satisfied and use only that branch's data. Do not use an "any consent is enough" rule.

Specifications must also state which steps consent governs: collecting new data, reading stored data, creating derived data, returning results, or sending externally. Checking at collection time does not automatically permit all subsequent uses.

## 3. Abuse vectors to prevent

A normal flow might be opening settings, reading the description, consenting, and enabling recommendations. Abusers are not bound by that UI ordering.

| Abuse method | Flawed system assumption | Condition to uphold |
|---|---|---|
| Call profile-building API directly, skipping consent screen | Only someone going through the screen knows the API | API verifies consent itself |
| Send `consentGranted: true` in request | Boolean from client is proof of consent | Use only authoritative server records |
| Change `subjectId` or `tenantId` | Logged-in user can act on any object | Bind actor, object, and consent to exact subject |
| Pick an easier-to-satisfy `purpose` | Client gets to decide processing purpose | Purpose comes from server-defined activity |
| Resend old request after revocation | Idempotency guarantees old requests remain permitted | Check current conditions before serving activity |
| Requeue or resend queue message | Already queued means always runnable | Worker re-checks consent and decision version |
| Revoke then re-grant to wake up old jobs | Current state being `GRANTED` is enough | Jobs must belong to exact active consent instance |
| Use batch paths or internal tools | Only public endpoints need checks | All entry points preserve business invariants |

Use this table to define trust boundaries. Data from forms, URLs, cookies, old tokens, and queue messages does not prove current consent on its own.

## 4. A consent model sufficient for decisions

### 4.1. Current-state record

For the personalization example, a consent key might be:

```text
ConsentKey = tenantId + subjectId + purpose + scopeId
```

`scopeId` references a server-managed scope, such as the purchase history data group for the internal recommendation service. If recipients or data categories change, redefine the scope rather than silently expanding old consent.

A minimal relational schema:

```sql
CREATE TABLE consent_current (
    tenant_id       UUID         NOT NULL,
    subject_id      UUID         NOT NULL,
    purpose         VARCHAR(100) NOT NULL,
    scope_id        VARCHAR(100) NOT NULL,
    state           VARCHAR(20)  NOT NULL,
    policy_version  VARCHAR(100),
    revision        BIGINT       NOT NULL,
    granted_at      TIMESTAMP WITH TIME ZONE,
    revoked_at      TIMESTAMP WITH TIME ZONE,
    expires_at      TIMESTAMP WITH TIME ZONE,
    PRIMARY KEY (tenant_id, subject_id, purpose, scope_id),
    CHECK (state IN ('NOT_GRANTED', 'GRANTED', 'REVOKED')),
    CHECK (revision >= 0),
    CHECK (
        state <> 'GRANTED'
        OR (policy_version IS NOT NULL AND granted_at IS NOT NULL)
    ),
    CHECK (
        expires_at IS NULL
        OR (granted_at IS NOT NULL AND expires_at > granted_at)
    )
);
```

This is an illustrative schema for decision rules; real implementations also need foreign constraints linking subjects, tenants, and event history. The primary key prevents creating two different current states for the same consent scope.

Two version types serve two purposes:

- `policy_version` indicates the content and scope the user agreed to. The server decides which versions still satisfy current activities.
- `revision` increases monotonically whenever decisions change, including revocation and re-granting. It helps identify jobs or results belonging to an old consent instance.

Do not reuse revisions when deleting and recreating records. If records must be recreated, preserve a decision generation distinguishable from all old jobs, such as via a server-issued generation ID.

`expires_at` can be null if the product specifies no time-based expiration. When an expiration exists, use the trusted server clock at the checkpoint; do not use client-provided time. Pending jobs must check expiration themselves rather than waiting for a sweep task to flip state.

If no record is found, the decision outcome is not permitted. Do not auto-create a `GRANTED` state to fulfill a feature request.

### 4.2. Decision evidence and history

Alongside current state, record grant/revoke events in the same transaction so decisions remain explainable:

```text
consent_event:
  eventId, tenantId, subjectId, purpose, scopeId,
  previousState, nextState, revision,
  policyVersion, actorId, recordedAt, interactionId
```

`interactionId` can link to the confirmation session that displayed the corresponding consent text. The server verifies the confirmation flow, actor permissions, and content version; do not accept an arbitrary version string as proof.

If delegation is accepted, model delegation authority and its scope. Do not assume administrators can click agree on everyone's behalf.

Store only necessary evidence data. Avoid logging full purchase histories, login tokens, or sensitive payloads in consent decision logs.

## 5. Consent state machine vs. feature state machine

### 5.1. Consent state transitions

Core decisions can be modeled as:

```mermaid
stateDiagram-v2
    [*] --> NOT_GRANTED
    NOT_GRANTED --> GRANTED: Valid confirmation, grant recorded
    GRANTED --> REVOKED: Revoked, revision incremented
    REVOKED --> GRANTED: New confirmation, revision incremented
    GRANTED --> GRANTED: Confirmed renewal or modification
```

The `GRANTED → GRANTED` branch is only for a meaningful new confirmed decision. Retries of the same grant operation must return the old result rather than continuously incrementing revision and invalidating pending jobs.

Expiration or policy versions no longer being accepted make consent **ineligible for use**, even if the `state` column remains `GRANTED`. You can materialize this state to assist UIs, but execution points must still check current time and current policy.

Not every wording edit forces re-prompting consent. Determine which changes alter purposes, data, recipients, or usage conditions; from there, the server decides whether new confirmation is needed. Do not let clients skip this decision.

### 5.2. Feature state is a separate state

A user may have valid consent yet actively turn off personalization. Feature state and consent are therefore not the same column:

```text
featurePreference = ON or OFF
consentDecision   = allowed or disallowed

featureEffective = featurePreference == ON
                AND consentDecision == allowed
                AND other access conditions valid
```

When consent is revoked, the feature's effective state must turn off within the published execution boundary. The product may retain `featurePreference = ON` to explain settings history, but must not use it to continue running or auto-regrant consent.

When the user re-grants consent, define clearly whether the feature auto-resumes or must be re-enabled. In all cases, doing so must not resurrect old jobs from an earlier revision.

## 6. Place checks at the right execution points

### 6.1. Responsibilities per layer

| Layer | Responsibility |
|---|---|
| UI | Display conditions, state, and clear confirm/revoke actions |
| Feature API | Authenticate actor, check object authorization, map scope, and check consent |
| Business service | Enforce invariants across all call paths, including batches and internal tools |
| Worker | Re-check current state, revision, permissions, and expiration before processing |
| Result read path | Check if delivering results is still a consent-dependent activity |
| External dispatcher | Check at dispatch boundary and obey defined revocation mechanisms |

Middleware can handle generic conditions, but often lacks full knowledge of the subject, object, or purpose of a business operation. Therefore, an `@RequireConsent` annotation is only useful when it accurately maps those details and is invoked on all relevant execution paths.

A feature API endpoint might receive:

```http
POST /profiles/{profileId}/recommendations/refresh
Idempotency-Key: <request-key>
```

The server obtains the tenant from verified authentication context, looks up the profile in that tenant, checks permission to perform the action, and derives the subject from the verified object. Purpose and scope originate from the `refresh recommendations` business definition.

Feature API endpoints do not need authoritative client-supplied fields like:

```json
{
  "consentGranted": true,
  "subjectId": "some-other-user",
  "purpose": "an-easier-purpose",
  "policyVersion": "any-version-the-client-wants"
}
```

A consent-granting API may need user choice input, but must verify it within a dedicated confirmation flow. Do not treat calling a recommendation-generation API as implicit consent.

### 6.2. Separate grant, revoke, and use operations

Three operations carry distinct business meanings:

1. **Grant:** verify actor, subject, scope, and confirmation attempt; write decision and evidence.
2. **Revoke:** verify revocation authority; write new decision, increment revision, and signal related activities to stop.
3. **Use:** read authoritative decision and execute only the permitted activity.

If using cookies for login sessions, consent-modifying endpoints also need appropriate protections against forged requests. If confirmation spans multiple steps, confirmation requests must bind to the exact user, scope, and content version; do not accept a confirmation code from another session or scope.

## 7. Transactions and races with consent revocation

### 7.1. Time-of-check to time-of-use vulnerability

This logic has a gap:

```text
T1: API reads consent = GRANTED
T2: User revokes; system commits REVOKED
T1: API reads purchase history and writes personalization profile
```

The check at T1 was right at read time, but insufficient to uphold the rule between check and effect. Putting both queries in one transaction does not resolve all races by itself; synchronization between the usage path and revocation path is required.

For short processing units within the same database, lock the consent row via `SELECT ... FOR UPDATE` and hold the lock throughout the transaction performing internal effects. Revoke and grant paths must use the same locking mechanism.

```text
Case where worker acquires lock first:
  Worker: lock consent → check → short processing → commit
  Revoke: waits for lock → write REVOKED, increment revision → commit

Case where revoke acquires lock first:
  Revoke: lock consent → write REVOKED, increment revision → commit
  Worker: acquires lock → sees invalid → cancel job, do not process
```

This way, internal effects are serialized either before or after the revocation decision. Once the revocation transaction commits, a new transaction cannot use the old consent if all paths obey that locking protocol.

When a consent row does not yet exist, locking a query returning zero rows does not always create the desired synchronization point. You can initialize a default `NOT_GRANTED` row under a unique key when creating the subject, or safely insert-if-absent before locking. Usage paths seeing a missing row simply deny; never auto-create a grant.

### 7.2. Define the boundaries of the revocation promise

Clearly define what constitutes a unit of processing. For example, each job processes one small profile in one transaction. Expiration is evaluated before starting that unit; when consent expires, the next unit must stop. If product requirements forbid continuing past an absolute expiration timestamp, enforce appropriate time limits and interruption mechanisms rather than a single check at job start.

For long-running algorithms or external service calls, do not hold database locks for minutes to create an illusion of atomicity. Split work into checkpointed units, design cancellation mechanisms, and define what is considered already accepted for processing prior to revocation.

Re-checking right before saving results does not make earlier reading or analysis of data valid. If the consent-requiring activity is the analysis step itself, check before that step.

## 8. Background job flow with revisions and idempotency

### 8.1. On request ingestion

Within the request ingestion transaction:

1. Verify the actor is permitted to refresh recommendations for the profile in the right tenant and subject.
2. Lock the corresponding consent and verify state, scope, policy, and expiration.
3. Process the idempotency key scoped by actor, tenant, action, and object.
4. Create a job containing authoritative identifiers along with checked `consentRevision` and `policyVersion`.
5. Write to the outbox in the same transaction; publish messages only after commit.

A server-generated business payload might be:

```json
{
  "jobId": "job-701",
  "tenantId": "tenant-01",
  "subjectId": "user-42",
  "profileId": "profile-42",
  "purpose": "purchase-personalization",
  "scopeId": "purchase-history-internal",
  "consentRevision": 12,
  "policyVersion": "purchase-personalization-v3"
}
```

Identifiers here are illustrative values. The job is stored by the server after authorization checks; workers do not treat arbitrary queue payloads as consent records. If the message carries only `jobId`, the worker looks up job data from the authoritative store.

The outbox prevents losing events if a process crashes after transaction commit before publishing. It does not guarantee consent remains valid when the message is consumed, nor does it guarantee an external service receives it only once.

### 8.2. When the worker executes

The Java-style pseudocode below illustrates a **short processing unit entirely within the same database**. Repositories and transactions are design contracts, not code to copy and run directly:

```java
@Transactional
public void processRecommendationJob(UUID jobId) {
    // Header is stored by the server and immutable after job creation.
    JobHeader header = jobs.readImmutableHeader(jobId);

    // All grant/revoke/use paths lock on the same ConsentKey.
    Consent consent = consents.lockExisting(header.consentKey());
    RecommendationJob job = jobs.lock(jobId);

    if (job.isTerminal()) {
        return; // Duplicate messages create no extra effects.
    }

    Instant decisionTime = databaseClock.currentTime();
    RequiredPolicy required = policies.forPurchasePersonalization();

    boolean allowed = consent != null
        && consent.isGranted()
        && consent.matches(job.consentKey())
        && consent.revision() == job.consentRevision()
        && required.accepts(consent.policyVersion())
        && consent.policyVersion().equals(job.policyVersion())
        && !consent.isExpiredAt(decisionTime);

    if (!allowed) {
        job.cancel("CONSENT_NOT_CURRENT");
        return;
    }

    Profile profile = profiles.lockOwnedBy(
        job.tenantId(), job.subjectId(), job.profileId());

    // Check current execution permission; do not rely solely on enqueue-time result.
    if (!jobAuthority.mayRefreshNow(job, profile)) {
        job.cancel("AUTHORITY_CHANGED");
        return;
    }

    if (!featurePolicy.isAvailableFor(profile)) {
        job.cancel("FEATURE_UNAVAILABLE");
        return;
    }

    // Read personal data only after passing all conditions.
    var purchases = purchasesRepository.readForSubject(
        job.tenantId(), job.subjectId());
    var recommendations = localRanker.rankSmallProfile(purchases);

    recommendationResults.insertOnce(
        job.id(), profile.id(), recommendations,
        consent.revision(), consent.policyVersion());
    job.markCompleted();
}
```

For this pseudocode to uphold invariants:

- Lock consent, job, and target object in a consistent order across related paths to reduce deadlock risk.
- `lockOwnedBy` must not return profiles belonging to another tenant or subject; missing or mismatched links must stop safely.
- `insertOnce` relies on a database unique constraint, such as a unique key on `job_id`; in-memory checks do not stop two consumers.
- Writing results and `markCompleted` sit in the same transaction. On rollback, neither takes effect.
- Consumers acknowledge messages only after transaction commit. On redelivery, terminal state or unique constraints prevent duplicate effects.
- Policy configuration and feature flags need defined change semantics. If instant invalidation like revocation is required, reading a stale cache does not meet that requirement.

This code does not call external APIs inside the transaction. Nor does it apply verbatim to models pulling data from multiple independent stores; those cases need dedicated coordination protocols.

### 8.3. Revoking then re-granting does not revive old jobs

Suppose:

```text
10:00  Grant succeeds, revision = 12
10:01  Create job A, consentRevision = 12
10:02  Revoke succeeds, revision = 13
10:03  New grant succeeds, revision = 14
10:04  Job A redelivered to worker
```

At 10:04, current state is `GRANTED`, yet job A must still be canceled because `12 != 14`. To process under the new decision, create a new job after full re-verification.

Comparing revisions does not replace checking state, scope, and expiration. It adds the ability to detect a superseded decision.

### 8.4. Idempotency is not a license to continue

Idempotency keys prevent one request from creating multiple effects. They do not extend consent duration or scope.

| Scenario | Required behavior |
|---|---|
| Same key, same payload, consent still valid | Return same receipt or job status; create no duplicate job |
| Same key, different payload | Report conflict; do not reinterpret old operation |
| Same key after revoke | Create no new effect and do not serve gated data from stale cache |
| Re-grant consent then resend key of canceled job | May return canceled job's receipt; new request needs new key |
| Two concurrent requests with same key | Unique constraint and transaction decide one single operation |

Fingerprints must cover meaningful business content, not just the URL. Idempotency records must also be protected by tenant, actor, and object; knowing a key must not grant access to read someone else's results.

A receipt containing only job ID and status may have a different read policy than personalized results. Do not bundle all sensitive data into an idempotency response and return it unconditionally after revocation.

## 9. Caches, generated results, and stale tokens

### 9.1. Consent decision caches

Caching a `GRANTED` decision for too long creates a window of continued processing after revocation. Invalidation events can be delayed, duplicated, or arrive out of order.

For strict blocking at transaction boundaries, allow decisions must come from the authoritative source and corresponding synchronization mechanisms. Reading lagged replicas or relying solely on cache TTLs does not guarantee immediate blocking after revoke commits.

If the product accepts a defined lag, document that bound and design the entire flow around it. Do not label a cache that permits stale positive decisions for several minutes as "instant revocation".

If using events to update caches:

```text
Apply event only when event.revision > cached.revision.
If allow decision cannot be verified, do not run the gated activity.
```

Revisions prevent old grant events from overwriting newer revocations, but do not fix a revocation event that has not arrived yet. Stale deny caches mainly affect availability; stale allow caches can violate security invariants.

### 9.2. Personalization result caches

A cache key can include tenant, subject, feature, and revision. Thus, a new decision will not accidentally serve results from an old generation. However, knowing a key or finding a cache entry is insufficient to allow returning data.

Read paths still need authorization and consent checks if serving results is a gated activity. Invalidation cleans up; read-time gates protect cases where cache eviction has not finished yet.

Do not place personalized results into public caches or long-lived static URLs if revocation requirements demand blocking access sooner. An issued URL bypassing checkpoints cannot be protected merely by updating consent state in the database.

### 9.3. Tokens containing consent

A signed token can prove the server issued the token, but a `consent=true` claim does not prove the decision remains valid. Long-lived tokens can carry pre-revocation state.

Revision claims can serve as supporting data to verify against current decisions. If the system chooses offline validation, token lifetime and revocation mechanisms become the actual limits of the blocking promise. Do not treat a valid signature as reason to ignore consent changes.

## 10. Cross-service operations and external data dispatch

Suppose the recommendation service sends profiles to a recipient. Before sending, verify consent for the exact purpose, data, and recipient. Internal personalization consent does not implicitly permit this sending step.

One design records a send task with an outbox, then re-checks at the dispatcher. However, a boundary remains between the dispatcher check and the external service accepting the request:

```text
Dispatcher verifies validity
→ request begins outbound transmission
→ user revokes
→ recipient processes previously accepted request
```

Local database transactions cannot recall an already-sent packet. Agree on a business contract: at what point an operation counts as accepted, how pending requests are canceled, how revocations are communicated, and how partners stop further processing.

If strict arbitration is needed, design a single-use authorization service or a reserve-then-confirm protocol with revocation checks at the recipient. A pre-issued token always accepted offline still carries its own validity window; calling it a "one-time token" does not solve revocation by itself.

For deduplication, send stable operation IDs and use the recipient's idempotency capabilities if available. After a timeout, outcomes can be indeterminate: the recipient may have processed it while the response dropped. Retrying with a new ID can create a duplicate effect. Outboxes and retries therefore must accompany reconciliation mechanisms and must not be interpreted as guaranteeing exactly-once across all services.

## 11. User experience and behavior when denied

The UI must reflect authoritative decisions:

- State which activity requires consent and which data is involved before confirmation.
- Distinguish "not yet consented", "revoked", "needs re-confirmation", and "unable to verify status".
- Display basic features when that branch does not use gated data.
- After revoke, stop updating personalized results and clear displayed data from UI memory per feature policy.
- Re-sync state when an old tab resumes activity; do not trust toggles left on from a prior session.

The server can return business error codes such as:

```json
{
  "code": "CONSENT_REQUIRED",
  "feature": "purchase-recommendations",
  "requiredPurpose": "purchase-personalization",
  "nextAction": "REVIEW_CONSENT"
}
```

Choose HTTP statuses per API contract, while clients rely on stable business codes rather than parsing message prose. For lack of object authorization, avoid leaking another subject's consent state. Details like revisions or confirmation evidence need not appear in public messages.

Do not use inability to reach the consent store as a reason to auto-enable the feature. Where possible, provide the basic experience and let the user retry verification later.

## 12. Testing logic attack scenarios

Tests should observe actual effects: was gated data read, was a profile written, was a new job created, or was data sent externally. Checking only status codes is insufficient if effects occurred before returning the error.

| Scenario | Outcome to observe |
|---|---|
| Valid subject, matching scope, unexpired | Effect occurs once under permitted conditions |
| Missing consent row | Denied; does not auto-create grant or read purchase history |
| Request sends `consentGranted=true` | Does not alter server decision |
| Consent for another purpose | Cannot substitute for requested purpose |
| Change profile or tenant in request | Cannot access another person's objects or consent |
| Consent still `GRANTED` but expired | Denied based on authoritative clock |
| Policy version no longer satisfies activity | Prompts appropriate confirmation before executing |
| Feature flag off while consent valid | Feature does not run |
| Revoke after enqueue, before worker acquires lock | Job canceled; gated data not read |
| Revoke then new grant before old job runs | Old job canceled due to revision mismatch |
| Two consumers receive same job | Only one internal result or effect |
| Resend idempotency key after revoke | Creates no new effect; does not return gated data from stale cache |
| Old grant event arrives after new revoke event | Cache retains decision with higher revision |
| Replica or cache still holds old grant | Cannot bypass authoritative checkpoint |
| Consent store errors | Gated branch halts; basic branch can still serve |
| Object permission or owner changes while job pending | Worker re-checks and stops when no longer permitted |

For revoke/use races, use latches or barriers to coordinate two transactions instead of relying on `sleep` hoping to reproduce bugs:

```text
Case A:
  1. Let revoke hold consent lock.
  2. Start worker; worker must wait.
  3. Commit revoke then let worker proceed.
  4. Verify job is canceled and no protected effect occurs.

Case B:
  1. Let worker hold lock and pass gate validly.
  2. Start revoke; revoke must wait.
  3. Let worker commit internal effect.
  4. Revoke then commits; all subsequent processing units must be blocked.
```

Both cases test committed execution order without assuming revocation can undo an already completed activity. Batch paths, scheduled jobs, retries, and internal APIs must have corresponding tests because they often bypass standard flow controllers.

For data generated prior to revoke, test according to product-specific policies: stop using, stop displaying, delete, or handle retention per defined rules. Revoke does not mean all data must be deleted immediately, nor does it permit continuing to use it for the revoked purpose.

## 13. Operational observability and decision explanation

An internal decision log should help answer: who requested which activity, on which object, under which scope, and why it was allowed or denied.

```text
correlationId: req-801
operation: refresh-purchase-recommendations
tenantId: tenant-01
subjectId: user-42
jobId: job-701
purpose: purchase-personalization
scopeId: purchase-history-internal
requiredRevision: 12
observedRevision: 13
decision: DENY
reason: CONSENT_NOT_CURRENT
```

Restrict log-reading access and set appropriate retention periods because these identifiers themselves can be sensitive. Use consistent reason codes to distinguish denials due to missing consent, permission changes, expiration, state-store errors, and duplicate jobs.

Useful signals include jobs canceled due to stale revision, revocation-event processing lag, denials from inability to verify state, and detected cross-subject access attempts. Spikes can stem from product flow bugs, slow caches, or abuse; correlate via correlation ID rather than looking only at total error counts.

## 14. Design self-review

Before considering a feature protected by consent, ensure you can answer:

1. Which specific activities depend on consent, and is there a fallback not using that data?
2. Who is the actor, who is the subject, which tenant owns the object, and where is object-level authorization checked?
3. How are purpose, data scope, and recipients determined by the server?
4. How do grants, revokes, expirations, and policy changes affect effective state?
5. Where is the race between usage and revocation arbitrated?
6. Do jobs, tokens, caches, and idempotency distinguish old consent instances from new ones?
7. When a dependency cannot verify a decision, do gated activities truly halt?
8. Which data proves, verifies, and explains the effects that were executed?

A sound design must uphold these conditions even when callers do not go through the intended UI. Consent becomes an invariant enforced across the entire feature lifecycle, from initial request through background processing to result delivery.
