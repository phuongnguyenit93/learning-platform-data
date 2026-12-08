# Action frequency policy

## 1. Objectives and Scope

In the **Rate Policies** chapter of the business logic security module, an **action frequency policy** is a rule that limits how many times a business action is permitted to occur, at what rate, on which subject, and within what time period.

An action such as sending an invitation, sending a verification code, claiming a promotion, or creating a refund request may be valid in each individual occurrence yet cause harm when repeated too often. An authenticated request, a well-formed payload, and an authorized actor are still not enough to allow unlimited automation of that action.

This lesson uses the **resend workspace invitation** flow as an example. The backend accepts a send request, records an action with a stable identifier, and then a worker dispatches the notification asynchronously. The numbers are illustrative policy assumptions to demonstrate design, not recommended thresholds for all systems.

After this lesson, you will be able to:

- Distinguish between an HTTP request, a business action, and a provider call.
- Determine rate-limiting keys by actor, recipient, and organizational scope.
- Choose an algorithm suited for cooldowns, sliding windows, and allowed bursts.
- Enforce frequency decisions atomically before the business effect occurs.
- Combine idempotency, state machines, outbox, and concurrency testing.

## 2. Action Limiting Differs from API Traffic Limiting

### 2.1. One Request Is Not Necessarily One Action

| Scenario | HTTP Request | New Business Action |
| --- | --- | --- |
| Sending an invitation for the first time | Yes | Yes, if accepted by the backend |
| Retrying the same command after a lost response | Additional request | No, if it is the same already-accepted action |
| Batch sending to 100 people | One request | May be 100 actions per policy |
| Worker retrying a send task | No request from the user | Not a new action, but may be an additional provider call |
| Calling GraphQL, mobile, or an internal job | May use a different HTTP path | Still the same action type if it creates the same effect |

If you only limit 10 requests per minute on a single endpoint, a user can switch to a batch endpoint, GraphQL, or an internal call flow that does not enforce the same rule. The policy must name a **business action family**, such as `INVITATION_SEND_ADMISSION`, and enforce it at a common point before creating the effect.

OWASP API6 describes the risk of excessive automation of sensitive business flows even when there is not necessarily a traditional technical flaw in each request. Identifying the flows to protect and their business impact is the first step of a frequency policy. [Source: OWASP API6 — Unrestricted Access to Sensitive Business Flows](https://api-security.owasp.org/editions/2023/en/0xa6-unrestricted-access-to-sensitive-business-flows/).

### 2.2. Complementary Mechanisms

| Mechanism | Condition It Protects | Example |
| --- | --- | --- |
| Authorization | Who can do what on which object? | Actor is allowed to resend invitations for workspace A |
| State machine | Is the action valid in the current state? | Invitation has not been accepted, revoked, or expired |
| Action frequency | How fast and how often can the action be repeated? | Minimum interval between accepted sends |
| Quota | How much total entitlement or resource budget remains? | Number of notifications allocated in the contract period |
| Concurrency limit | How many jobs can run simultaneously? | Number of workers processing for a workspace |
| Ingress rate limit | How many inbound attempt requests can the infrastructure handle? | Blocking floods before expensive queries |

Having remaining quota does not mean the entire allocation can be sent in one second. Having administrative privileges does not mean bypassing anti-spam policies. A blocked action can still generate a request flood, so an ingress limiter remains necessary.

## 3. Writing the Policy as a Verifiable Contract

### 3.1. Invitation Resend Policy Example

Suppose we choose the following rules for actions **accepted by the backend for sending**:

| Scope | Illustrative Rule |
| --- | --- |
| One recipient in one workspace | Two acceptances at least 60 seconds apart |
| One recipient in one workspace | Maximum 5 acceptances in a sliding 24-hour window |
| One actor in a tenant | Maximum 20 acceptances in a sliding 10-minute window |
| One workspace | Maximum 100 acceptances in a sliding 1-hour window |

All conditions have an **AND** relationship. Changing the actor does not remove the per-recipient limit; changing the recipient does not remove the actor or workspace limit.

Each acceptance creates an action with weight 1. Unauthorized requests or requests for an invalid invitation do not consume the recipient's business allowance in this example. They may still be counted by a separate request abuse protection mechanism.

The recipient scope here is **within a workspace**, so it does not yet protect the same recipient from being sent invitations across multiple different workspaces. If the product requires a broader limit, a destination-based layer must be added at the system or delivery service level, with appropriate read permissions and data protection.

### 3.2. Fields a Policy Needs to Define

```text
policy_family       = stable action family
policy_revision     = currently active condition version
subject_dimensions  = actor, workspace, recipient, or other object
counted_event       = which event counts as one unit
window_semantics    = fixed window, sliding window, or token budget
limit / cooldown    = threshold and minimum interval
cost_rule           = how weight is calculated, especially for batches
failure_behavior    = on rejection, store error, or provider error
retry_behavior      = replaying the same action and retrying after throttling
exception_policy    = exceptions with scope, expiration, and authority
```

Do not simply write "5 times/day". That phrasing does not specify a calendar day versus a sliding 24 hours, counting by sender versus recipient, counting attempts versus successful deliveries, or whether timezone changes affect it.

### 3.3. Counting the Right Event, Not Waiting Too Late for Results

If you only count after the provider reports a successful send, many concurrent requests can be accepted before any result returns. The system will have created effects exceeding the limit before the counter increases.

In this example, the count is recorded **in the same transaction that admits the action and writes the outbox**. An action whose delivery fails or is later canceled retains its history of having been admitted. Do not automatically refund the count so callers cannot repeat indefinitely by triggering errors or canceling jobs.

If the product requires counting only successful deliveries, pending attempts must be reserved and governed by clear settlement rules. You cannot simply ignore pending actions and still guarantee a hard limit under concurrency.

## 4. Choosing Rate-Limiting Keys That Cannot Be Arbitrarily Changed

### 4.1. Identity and Scope Come from the Backend

A key set might look like:

```text
recipient_guard = (
    trusted_tenant, INVITATION_SEND_ADMISSION,
    RECIPIENT_WORKSPACE, workspace_id + canonical_recipient_key
)

actor_guard = (
    trusted_tenant, INVITATION_SEND_ADMISSION,
    ACTOR_TENANT, authenticated_actor_id
)

workspace_guard = (
    trusted_tenant, INVITATION_SEND_ADMISSION,
    WORKSPACE, authorized_workspace_id
)
```

Components are encoded in a deterministic structure; do not use ambiguous string concatenation that can collide due to delimiters. The client must never decide `policyName`, `rateKey`, `actorId`, or `cost=0`.

If you only use `invitation_id`, a user can create multiple invitation records for the same destination to obtain multiple counters. If the policy truly limits the recipient, the key must represent the recipient within the policy scope, derived from server-verified data.

Rotating an API key does not necessarily change the business actor. If the policy is per account or organization, credentials of the same subject must share the corresponding limit. Internal service accounts also need scope and budgets; "internal" does not mean exempt from all policies.

### 4.2. Recipient Canonicalization and Data Protection

Recipient identifiers require canonicalization rules appropriate for the data type. For email, do not automatically strip dots or plus-address suffixes for every provider; those transformations do not hold across all mail systems. Merging two values into the same subject must rely on product rules and authoritative data sources.

If keys are stored as HMACs to avoid exposing raw addresses directly in the store, secret key management, versioning, and key rotation must be handled. HMAC hides the original value better than a public hash when the guessing space is small, but the data still requires protection and must not become proof of authorization to send.

Rotating an HMAC key or changing canonicalization rules can create a new counter namespace. History migration or an appropriate overlap period is needed; do not accidentally reset limits simply by changing an encoding technique.

### 4.3. IP Is a Signal, Not the Entire Identity

Using IP alone can cause users behind the same NAT to affect one another and fails to block an actor who changes networks. Forwarded headers are only trustworthy when passing through properly configured and authenticated proxies; do not trust an arbitrary `X-Forwarded-For` from the Internet as a limiter identity.

IP, device, and risk score can supplement abuse prevention layers. They do not replace the tenant, actor, or destination chosen by the business policy.

## 5. Invariants and Time Boundaries

### 5.1. Sliding Window Formula

Let `A_k` be the set of admitted actions for guard `k`. With window `W`, threshold `L`, and decision time `t`:

```text
count_k(t) = number of events with timestamp a satisfying t - W < a <= t

only admit a new weight-1 action if count_k(t) < L

after recording the new action: count_k(t) <= L
```

The convention `(t-W, t]` means an event at exactly `t-W` has already left the window. Cooldown `C` uses the condition:

```text
t >= last_admitted_at + C
```

An attempt touching exactly the 60-second mark is permitted under the illustrative rule, provided other windows still have capacity. Test immediately before, right at, and immediately after these boundaries.

### 5.2. Decisions Must Be Consistent Across the Entire Guard Set

```text
admitted(action) => all mandatory guards pass at the decision point

one admitted action -> at most one event for each corresponding guard

retry of the same action -> does not create a new business event or notification

changing transport or endpoint -> does not change the policy family for the same action
```

If actor, workspace, and recipient must all be checked, an action must not be admitted simply because separate stores each returned ALLOW at different times without an appropriate aggregation protocol.

### 5.3. Clocks Are Part of the Guarantee

Time comes from the backend or an authoritative coordination store, not from client timestamps. Multiple instances with skewed clocks can release windows or refill tokens differently.

UTC standardizes representation but does not guarantee a monotonic clock. Clock rollbacks must be handled so they do not reopen allowances; abnormal forward jumps also require detection and appropriate operational policies. For sensitive actions, new admissions may be paused when decision time can no longer be trusted.

In the PostgreSQL example, capture the decision time after acquiring all required locks. Do not default to the transaction start timestamp for a transaction that waited a long time on a lock and treat it as the current time.

## 6. Algorithms Must Match Policy Wording

| Algorithm | Characteristics | What to Understand Before Using |
| --- | --- | --- |
| Fixed window counter | Counts per fixed time bucket | Can burst across both sides of a bucket boundary |
| Sliding log | Stores timestamp of each event in the window | Enforces exact sliding limits; requires storage and concurrency management |
| Sliding window counter | Estimates from adjacent buckets | Has approximation error; does not strictly guarantee an exact sliding threshold |
| Token bucket | Refills at rate `r`, capacity `B` | Allows bursts up to `B`; does not imply a minimum interval between individual actions |
| Throttling queue | Defers execution time on a schedule | Requires queue bounds, expiration, and fairness policies |
| Per-subject cooldown | Guarantees spacing between admissions | Does not limit total actions across different subjects |

For example, a fixed window of "10 times/minute" can allow 10 times right before the minute boundary and 10 times right after. It does not satisfy "at most 10 times in any 60-second period" if the product requires that strict meaning.

With a token bucket:

```text
tokens_new = min(B, tokens_old + r * elapsed_time)

if tokens_new >= cost:
    tokens := tokens_new - cost
    admit action
else:
    reject or schedule wait per policy
```

A full bucket can immediately admit multiple actions up to the allowed burst. An average rate of one token per minute with capacity 5 does not mean every pair of actions is one minute apart. Do not use it alone to promise a 60-second per-recipient cooldown.

The implementation example below uses a **sliding log combined with cooldown** for the stated thresholds. It prioritizes semantic clarity; it is not the only choice for every traffic scale.

## 7. API and Common Enforcement Point

### 7.1. Avoid Letting the Client Choose the Policy

An easily abused endpoint:

```http
POST /api/invitations/resend
Content-Type: application/json

{
  "invitationId": "INV-A",
  "actorId": "ACTOR-NEW",
  "rateKey": "unused-key",
  "lastSentAt": "2000-01-01T00:00:00Z",
  "skipRateLimit": true
}
```

These fields do not prove identity or send history. Moving them to hidden inputs or signing client-chosen data still does not establish the real relationship with the actor and invitation.

A narrower contract:

```http
POST /api/workspaces/WORKSPACE-A/invitations/INV-A/deliveries
Idempotency-Key: resend-inv-a-attempt-1
Content-Type: application/json

{
  "expectedInvitationVersion": 7
}
```

The backend obtains the actor from authentication, the tenant from verified scope, the workspace/recipient from the invitation, and the policy from server configuration. It checks resend permissions and invitation state before admitting a new action.

### 7.2. Do Not Create a Tool to Lock Recipients via Unauthorized Requests

If any request claiming a victim's address updates `last_admitted_at`, an unauthorized party can continuously keep the recipient in cooldown. In this model, only a new action that has passed authorization and business conditions creates a recipient frequency event.

Rejected requests do not extend cooldowns based on the most recent attempt. Flood protection layers may count all attempts per actor or traffic source, but must remain separate from the destination's business delivery count.

This does not prevent all abuse by legitimately authorized users. Therefore, the policy also includes actor limits, workspace limits, and if needed, a broader recipient protection layer.

OWASP emphasizes server-side workflow enforcement and treats read–decide–write sequences as prime targets for race conditions. A mathematically sound frequency condition can still be bypassed if not all action-creation paths go through the same enforcement point. [Source: OWASP Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

## 8. Storage Model for Atomic Decisions

### 8.1. Guards Are Coordination Rows, Events Are Counting History

The condensed DDL below uses PostgreSQL. Invitation, workspace, identity, command, audit, and outbox tables are assumed to exist; during implementation, tenant-scoped foreign keys and related business constraints must be added.

```sql
CREATE TABLE frequency_guard (
    tenant_id        UUID NOT NULL,
    id               UUID NOT NULL,
    policy_family    TEXT NOT NULL,
    dimension_key    TEXT NOT NULL,
    subject_key      TEXT NOT NULL,
    last_admitted_at TIMESTAMPTZ,
    version          BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, policy_family, dimension_key, subject_key)
);

CREATE TABLE action_admission (
    tenant_id       UUID NOT NULL,
    id              UUID NOT NULL,
    actor_id        UUID NOT NULL,
    workspace_id    UUID NOT NULL,
    invitation_id   UUID NOT NULL,
    recipient_key   TEXT NOT NULL,
    action_family   TEXT NOT NULL,
    policy_revision TEXT NOT NULL,
    admitted_at     TIMESTAMPTZ NOT NULL,
    state           TEXT NOT NULL CHECK (state IN (
                        'ACCEPTED', 'DISPATCHING', 'PROVIDER_ACCEPTED',
                        'FAILED', 'CANCELED', 'UNKNOWN')),
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE frequency_event (
    tenant_id       UUID NOT NULL,
    guard_id        UUID NOT NULL,
    action_id       UUID NOT NULL,
    occurred_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, guard_id, action_id),
    FOREIGN KEY (tenant_id, guard_id)
        REFERENCES frequency_guard (tenant_id, id),
    FOREIGN KEY (tenant_id, action_id)
        REFERENCES action_admission (tenant_id, id)
);

CREATE INDEX ix_frequency_event_window
ON frequency_event (tenant_id, guard_id, occurred_at);
```

Each admitted action has one event for each guard it is subject to. The primary key prevents the same action from being counted twice on one guard. Correctness of the guard set remains the responsibility of the admission point; the schema does not inherently know that an action must have actor, workspace, and recipient guards.

`policy_family` is a stable identifier that does not change with each configuration revision. Store the revision on the admission record to explain decisions. Putting the revision into the guard key can cause a policy rollout to create empty counters and allow the entire quota to be reused.

### 8.2. Row Locking to Protect the Case With No Events Yet

Two requests may both see no recent events. Therefore, locking existing event rows is insufficient when the event set is empty.

For each mandatory guard, in a stable global lock order:

```sql
INSERT INTO frequency_guard (
    tenant_id, id, policy_family, dimension_key, subject_key
) VALUES (
    :tenant_id, :new_guard_id, :policy_family, :dimension_key, :subject_key
)
ON CONFLICT (tenant_id, policy_family, dimension_key, subject_key)
DO NOTHING;

SELECT id, last_admitted_at, version
FROM frequency_guard
WHERE tenant_id = :tenant_id
  AND policy_family = :policy_family
  AND dimension_key = :dimension_key
  AND subject_key = :subject_key
FOR UPDATE;
```

The ordering must apply to both creating and locking guards, not just a final `SELECT`. For example, sort by the immutable tuple `(tenant, family, dimension, subject)` and create/lock each guard sequentially. Other flows need a compatible protocol to avoid wait cycles.

After acquiring all locks, capture the decision time and read events in a new statement:

```sql
SELECT COUNT(*) AS admitted_count,
       MIN(occurred_at) AS oldest_in_window
FROM frequency_event
WHERE tenant_id = :tenant_id
  AND guard_id = :locked_guard_id
  AND occurred_at > :decision_time - INTERVAL '24 hours'
  AND occurred_at <= :decision_time;
```

The SQL illustrates the recipient window; other guards use their corresponding windows and thresholds from server policy. Do not concatenate client-sent interval strings directly into SQL.

### 8.3. Why Isolation Level and Statement Order Matter

In PostgreSQL `READ COMMITTED`, each statement reads committed data as of that statement's snapshot. Reading history in a statement after acquiring the lock lets a waiting transaction see events just committed by the preceding transaction. [Source: PostgreSQL 18 — Transaction Isolation](https://www.postgresql.org/docs/18/transaction-iso.html).

The `FOR UPDATE` lock is held until the end of the transaction and forces conflicting lock/write operations to wait for each other. When all writers for the same guard follow this protocol, their counting and event-writing operations are serialized on that guard. [Source: PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Do not infer that every `COUNT` query inside a transaction is safe. If you read history before locking, use an older snapshot in a different isolation level without handling conflicts, or have a writer bypass the guard, guarantees can be lost. In a design using `SERIALIZABLE`, serialization failures must still be handled and the entire transaction retried properly.

After checking all policies, the same transaction creates the admission, inserts events, updates `last_admitted_at`, completes the command, and records the audit and outbox entries. Any technical error must roll back the admission; never write half the guards and still send a notification.

## 9. Idempotency and Java Service Sketch

### 9.1. Retrying an Accepted Action vs. Retrying After Throttling

Illustrative command scope:

```text
command_scope = (tenant_id, actor_id, action, idempotency_key)

request_hash = hash(canonical_encode(
    tenant_id, workspace_id, invitation_id,
    expected_invitation_version, action
))
```

- Same key and fingerprint of an already-accepted action: return the old receipt, do not add business events.
- Same key but changed invitation or version: report conflict.
- New key: a new request attempt, still subject to the same actor/recipient/workspace guards.
- Worker re-processing an old action: process by action ID, do not run admission again.

Do not cache a throttled response under the idempotency key forever and force all subsequent retries to receive 429 even after the wait period has passed. The lesson example chooses to **temporarily roll back the command when admission is rate-limited**, so the same key can be re-evaluated later. Only receipts of accepted actions are stably replayed.

Idempotency is not a license to bypass flood protection. Requests re-reading a receipt still require authentication, read authorization, and appropriate request protection layers.

### 9.2. Admission Flow in One Transaction

The snippet below is Java pseudocode, not a standalone runnable class. The helpers represent contracts that must be genuinely implemented:

```java
DeliveryReceipt requestDelivery(TrustedContext ctx, UUID workspaceId,
                                UUID invitationId, String key, ResendRequest req) {
    // The entire method runs in a single local transaction.
    validateRequestAndKey(req, key);
    InvitePermission permission = authorization.lockAllowedInvitationScope(
        ctx, workspaceId, invitationId);

    String hash = canonicalRequestHash(ctx.tenantId(), workspaceId,
        invitationId, req.expectedInvitationVersion(), "SEND_INVITATION");
    CommandClaim command = commands.claimOrLoad(ctx, key, hash);
    if (!command.isNew()) {
        requireSameRequestHash(command, hash);
        requireCanReadReceipt(ctx, permission, command);
        return command.storedReceipt();
    }

    Invitation invitation = invitations.lockScoped(
        ctx.tenantId(), workspaceId, invitationId);
    requireExpectedVersion(invitation, req.expectedInvitationVersion());
    requireInvitationCanBeDelivered(invitation);

    FrequencyPolicy policy = policies.serverSnapshotFor(ctx, invitation);
    List<GuardSpec> specs = policy.deriveGuardSpecs(ctx, invitation);
    List<LockedGuard> guards = frequency.createAndLockInStableOrder(specs);

    Instant decisionTime = clockPolicy.captureTrustedTimeAfterLocks(guards);
    FrequencyDecision decision = frequency.evaluateLocked(
        guards, policy, decisionTime);
    if (!decision.allowed()) {
        // Roll back the temporary command as well. Outer layer maps 429 after rollback.
        throw new FrequencyDenied(decision.retryNotBefore());
    }

    ActionAdmission action = admissions.insertAccepted(
        ctx, invitation, policy.revision(), decisionTime);
    for (LockedGuard guard : guards) {
        frequency.insertEvent(guard, action.id(), decisionTime);
        frequency.updateLastAdmitted(guard, decisionTime);
    }

    outbox.enqueueInvitationDelivery(action, invitation.deliverySnapshot());
    DeliveryReceipt receipt = DeliveryReceipt.accepted(action.id());
    commands.complete(command, receipt);
    audit.recordAdmission(ctx, invitation, policy, guards, action);
    return receipt; // Commit before HTTP returns the success receipt.
}
```

`lockAllowedInvitationScope` verifies permission on the object but must not require the invitation to still be in its pre-send state when reading a receipt. Replays must be handled before conditions that apply only to new actions, such as current expected version or cooldown.

`captureTrustedTimeAfterLocks` requires a trustworthy clock policy; the helper name does not create that guarantee by itself. `evaluateLocked` reads sufficiently fresh data after holding all necessary guards.

`FrequencyDenied` must propagate outside the transaction boundary to roll back the command and all temporary changes. The HTTP layer catches the error after rollback to return the result. If the framework configuration does not roll back that exception type, the implementation does not satisfy the pseudocode's contract.

A limiter store error or untrusted clock is an undecidable state, distinct from having proof that capacity is exhausted. Do not turn all errors into ALLOW or all infrastructure errors into 429; return an appropriate response and retry behavior, such as a temporary 503 error.

## 10. Admission Frequency Differs from Actual Delivery Frequency

### 10.1. Queues Can Bunch Deliveries Close Together

Suppose two actions are admitted at 10:00 and 10:01, satisfying a 60-second cooldown. A worker stops and later processes both at 10:05. The admission spacing was correct, yet the recipient may receive two notifications back-to-back.

If the product requires a minimum interval between **actual deliveries**, dispatch-level controls must be added: per-recipient delivery schedules, action expiration, queue bounds, and conditional dispatch claiming. An admission policy must not be used to promise actual delivery pacing without this layer.

Stale notifications may be coalesced or canceled when only the latest notification remains meaningful, but this must be clearly defined. An invitation that was already accepted or revoked before the worker runs should usually not still be sent merely because the action was once validly admitted.

### 10.2. A State Machine Does Not Alone Guarantee Exactly-Once Provider Delivery

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED: Admission and outbox commit
    ACCEPTED --> DISPATCHING: Worker claims processing rights
    ACCEPTED --> CANCELED: No longer valid to send
    DISPATCHING --> PROVIDER_ACCEPTED: Provider confirms acceptance
    DISPATCHING --> FAILED: Confirmed failure
    DISPATCHING --> UNKNOWN: Outcome unknown
    UNKNOWN --> PROVIDER_ACCEPTED: Reconciliation confirms acceptance
    UNKNOWN --> FAILED: Reconciliation confirms failure
```

`PROVIDER_ACCEPTED` means the provider accepted the message under the integration contract; it does not implicitly prove the recipient read or received the content.

Worker retries must use the same action ID and the provider's idempotency/deduplication key if supported, within their guarantee window. Leases can expire while an old worker is still running; state preconditions, fencing where appropriate, and guarantees at the point of external effect are needed.

Timeouts can occur after the provider has already accepted. If the provider lacks reliable deduplication or status lookup, exactly-once delivery cannot be promised via a local transaction. Reconciliation and an acceptable retry policy are needed instead of infinite automatic retries.

Limiting provider calls is an operational policy separate from business admission. One action has one business event but can cause multiple external calls; retry limits, backoff, queue length, and provider budgets are required.

### 10.3. Do Not Automatically Refund Counts When Notifications Fail

In the example, admission events are not deleted when an action transitions to `FAILED` or `CANCELED`. If all failures are automatically refunded, a user can intentionally trigger errors, swap addresses, or cancel to obtain unlimited costly attempts.

A recovery exception due to a system incident requires justification and limits. Do not backdate `last_admitted_at` into the past or wipe all events just to let a support request through.

## 11. HTTP Responses and Retry Timing

### 11.1. 429 Must Reflect a Real Frequency Decision

Example response for an actor authorized to know the action status:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 42

{
  "code": "ACTION_FREQUENCY_LIMITED",
  "message": "Please wait before requesting a resend."
}
```

RFC 6585 defines 429 for when too many requests occur in a given amount of time; responses may include `Retry-After` and must not be stored by caches. [Source: RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

`Retry-After` may be an HTTP-date or a non-negative integer number of seconds. If computed from a timestamp, round up appropriately so the client does not retry early due to truncation. [Source: RFC 9110, Section 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).

Do not expose addresses, send counts, or object states that the actor is not authorized to know. Public flows like account recovery also need response policies that avoid leaking account existence; do not copy workspace admin payloads verbatim across all flows.

### 11.2. Computing Wait Time Across All Blocking Policies

For cooldown:

```text
cooldown_ready_at = last_admitted_at + cooldown
```

For a sliding window full at the current threshold, enough old events must age out of the window. If exactly `L` events are counted, the earliest time is the oldest event's timestamp plus the window. If a policy recently lowered the threshold so more than `L` events exist, you must wait for **enough events** to expire, not just the single oldest event.

When multiple guards block together, the earliest retry time under the snapshot is usually the latest timestamp among all blocking conditions. This is retry guidance, not a capacity reservation: other actors' actions or policy changes can still cause a subsequent request to be rejected.

Clients should respect wait times and use appropriate backoff/jitter for technical retries. Well-behaved clients do not replace backend enforcement, because an abuser can ignore all guidance.

## 12. Distributed Deployment and Policy Lifecycle

### 12.1. One Counter per Instance Does Not Create a System-Wide Limit

If each instance allows 5 actions and autoscaling spins up 10 instances, total admitted actions can scale accordingly. Sticky sessions do not guarantee fixed actor or recipient routing across failovers and multiple access paths.

A shared coordination store, authoritative partitioning by guard, or a local capacity allocation model with clearly designed guarantees is required. If multiple regions admit actions for the same guard, global guarantees or permitted error bounds must be declared; eventual consistency does not automatically enforce a hard cross-region cooldown.

With Redis, a script can combine read–check–write into an atomic operation on the instance executing the script. That does not automatically create a transaction with the PostgreSQL outbox, guarantee durability after failover, or coordinate keys across different shards. [Source: Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

With multiple stores, specify the behavior when a permit is consumed in one place before the action is recorded in another. Conservatively losing a temporary slot or designing identifiable permits with recovery may be acceptable; do not automatically return permits merely on timeout when the effect may already have occurred.

### 12.2. Limiter Service Failures Need Specific Policies

For notifications capable of causing spam or increasing cost, this lesson's example chooses not to admit new actions when the policy cannot be reliably evaluated. Receipts for already-admitted actions can still be served if permissions and required data remain trustworthy.

If the product needs a degraded fallback mode, it must have conservative thresholds and clear scope, such as a pre-allocated budget. There is no single safe default of "ALLOW on failure" for all actions.

Lock wait limits, key sizes, new subject counts, and log volume also need protection. Abusers can generate vast numbers of distinct destinations to bloat the store even when no individual key hits its threshold.

### 12.3. Rollouts and Data Cleanup Must Not Silently Reset History

Changing policy revision must not automatically create a new guard. When lowering thresholds, use relevant existing history under the new rule. When increasing a window from one hour to one day, if old data has already been pruned, you cannot claim to have checked a full day; a clear transition plan is required.

Event retention must cover the longest supported window, recovery, and chosen audit requirements. Deleting guards too early can erase cooldowns; preserve `last_admitted_at` and appropriate expiration semantics when compacting data.

Exceptions require an authorized actor or service, subject/action scope, expiration, threshold, and justification. A `skipRateLimit=true` flag, a broad admin role, or routing through an internal job are not controlled exceptions.

## 13. Logic Attack Test Cases

Prepare two tenants, multiple workspaces and actors, invitations to the same recipient with different IDs, one actor with multiple API keys, and a mockable provider capable of timeouts or re-delivering results.

| Scenario | Observable Result Required |
| --- | --- |
| Sending before 60 seconds have elapsed | No new admission/outbox created |
| Sending right at the cooldown mark | May be admitted if other windows pass |
| Event at exactly `t-W` | No longer inside the window per this lesson's convention |
| Two concurrent requests for the same recipient with one slot left | At most one new action admitted |
| Changing invitation ID but keeping same recipient/workspace | Still subject to the same recipient guard |
| Changing actor or API key | Does not bypass recipient/workspace limits; keys for the same actor do not create new budgets |
| Continuously changing recipients | Actor and workspace limits are still enforced |
| Calling REST, GraphQL, mobile, or batch | Same action family and action-count calculation per contract |
| Injecting `rateKey`, `cost=0`, old timestamp, or `skipRateLimit` | Cannot alter the server's decision |
| Spoofing forwarded IP headers | Does not change the trusted identity of the ingress limiter |
| Sending unauthorized request to a victim's recipient | Does not update the target's admission count or cooldown in this model |
| Retrying an admitted action with the same key | Same receipt, no additional events or outbox |
| Same key but changing target object or expected version | Conflict; new parameters are not executed |
| New key for the same blocked target action | Still rejected by the frequency policy |
| Retrying same key after throttling and wait time elapsed | Re-evaluated; not permanently stuck on an old 429 receipt |
| Error after inserting partial events, before outbox write | Full admission rollback in the atomic model |
| Two actions pass actor guard but contend on recipient | Does not exceed recipient limit due to disjoint checks |
| Transaction waits long for lock | Uses post-lock decision time and sufficiently fresh history |
| Worker re-processes action or provider times out | No additional admission; external retries follow provider guarantees and reconciliation |
| Queue builds up then drains in a burst | Does not promise actual delivery pacing from admission alone; dispatch policy tested separately |
| Continuous provider errors or canceled actions | Does not auto-refund admission history to enable an infinite loop |
| Restart, failover, or scaling instances | Does not silently reset counters or multiply thresholds per instance |
| Changing policy revision or HMAC key | Does not create empty budgets outside the transition policy |
| Limiter error or anomalous clock | Does not default to ALLOW; infrastructure errors distinguished from quota exhaustion |
| Generating many random subject keys | Cardinality, storage, and processing cost protections hold |

Concurrency tests need two real transactions or clients with a barrier at the read/lock point. Two sequential calls do not prove an admission mechanism is safe against race conditions.

After processing stabilizes, reconcile against a consistent snapshot:

```text
every admitted action has the exact set of mandatory frequency_events

each (guard, action) is recorded at most once

all windows and cooldowns comply with the policy at admission time

no new delivery outbox entries come from a rolled-back or rejected admission

receipt replays do not create additional business actions

dispatch outcomes trace back to the original action without losing frequency history
```

## 14. Audit, Observability, and Design Checklist

Audit logs should record tenant, actor/service, workspace, action family, policy revision, action ID, invitation ID, relevant guards, decision timestamp, rejection reason, and retry-not-before time. For destinations, prefer internal identifiers or appropriately protected representations; avoid logging full addresses or sensitive content when unnecessary.

Separate admission logs, request attempt logs, and provider attempt logs so request counts are not misread as action counts. A rolled-back transaction must not appear as an admitted action in the business ledger. Rejection metrics can be recorded in the outer layer after rollback so abuse remains observable.

Useful signals include frequent key rotations, multiple invitations to the same destination, actor/workspace rotation behavior, surging provider retries, actions sitting long in queues, or unusual spikes in new keys. Also monitor legitimate user block rates to spot overly tight policies or mis-scoped limiting keys.

Do not simply raise limits when complaints arrive. Check sources of contention, bad retries, miscounted events, incorrect scopes, and whether support tools are being used to bypass policies.

- [ ] Policy names the business action and counted event explicitly.
- [ ] Requests, actions, worker retries, and provider attempts are distinguished.
- [ ] Actor, tenant, workspace, and destination come from authoritative server sources.
- [ ] Guards use the right scope; changing credentials or object IDs does not reset limits.
- [ ] Algorithm matches the exact published window, burst, and cooldown semantics.
- [ ] Checking and recording all guards is atomic before creating the admitted effect.
- [ ] Idempotency protects replays without replacing action frequency or flood protection.
- [ ] Throttled attempts have retry rules; rejections are not accidentally cached forever under the same key.
- [ ] Admission, events, command, and outbox commit/roll back consistently.
- [ ] Dispatch has a separate policy if actual delivery pacing must be guaranteed.
- [ ] Provider errors or task cancellations do not auto-refund counts to enable retry loops.
- [ ] Store failures, failovers, multi-region setups, and clock anomalies have defined behavior.
- [ ] Policy rollouts, retention, and identifier key rotations do not silently reset history.
- [ ] Tests cover time boundaries, concurrency, scope changes, replays, and partial failures.

An action frequency policy is protected when the system identifies **the right action, the right subject, the right destination, and the right time**, and enforces the decision before the controlled impact occurs. Limits must remain meaningful when requests are replayed, flows switch to another endpoint, or work is processed asynchronously.
