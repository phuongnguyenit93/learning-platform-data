# Temporary action block

## 1. Objectives and meaning

A **temporary action block** is a measure that denies execution of a business action within a defined scope and time window. For example: temporarily pausing refund request creation on an order showing signs of abuse, while still allowing authorized users to view the order and track already-accepted refunds.

In the **Abuse Controls** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, this mechanism helps limit impact while investigating signs of approval bypass, price tampering, unauthorized actions, or duplicate commands. It must coordinate with business invariants, state machines, object-level authorization, transactions, and idempotency to protect actual outcomes.

After this lesson, you should be able to:

- Choose the right action, subject, or object to block temporarily.
- Represent the scope, duration, reason, and lifecycle of a block.
- Place enforcement checks where the server accepts business impact.
- Handle concurrency between activating a block, submitting commands, expiration, and unblocking.
- Design responses, operational observability, and tests for control bypasses.

A temporary block creates time for investigation or remediation. Once the block expires, authorization, approval, state, quota, and anti-duplication rules must still be enforced in full.

## 2. Distinguishing control mechanisms

| Mechanism | Question it answers | Example |
| --- | --- | --- |
| Temporary action block | Is this action currently paused within the relevant scope? | Temporarily block `REFUND_CREATE` on an order |
| Rate limit | Has the allowed rate or count in a measurement window been exceeded? | Limit request submissions per policy |
| Cooldown | Has the waiting period after an action or event elapsed? | Wait a period before resending a verification code |
| Step-up verification | Is additional proof required before proceeding? | Additional verification before changing payout destination |
| Object-level authorization | Is the subject allowed to act on this exact object? | Staff only process orders within their granted scope |
| Idempotency | Does retrying the same command create additional impact? | Same key and payload do not create two refunds |
| Business invariant | Does the overall state uphold mandatory rules? | Total refunded and held amounts do not exceed the limit |

A system can combine rate limiting and temporary blocking. A sender operating slower than the rate threshold must still be rejected if the action is blocked. Once unblocked, the user must still be authorized and satisfy invariants.

Acceptance of a new command can be expressed as:

```text
Accepted =
    valid subject
    AND authorized on the object
    AND no applicable active block
    AND valid state transition
    AND approvals satisfied
    AND business invariants preserved
    AND idempotency contract satisfied
```

This formula describes the required conditions; it does not prescribe that every system must evaluate them in the exact order shown. Execution ordering must also protect data from disclosure, prevent impact before verification, and handle concurrent requests.

## 3. Choosing the block scope

### 3.1. Use normalized business actions

Define names such as `REFUND_CREATE`, `ORDER_PRICE_OVERRIDE`, or `PAYOUT_DESTINATION_CHANGE`. One action may flow through multiple endpoints, API versions, bulk APIs, or workers. All equivalent execution paths must map to the same controlled action type.

Blocking only the `/refund` URL allows a client to switch to a batch refund endpoint and still cause the same impact. Blocking only a UI button still leaves direct API calls open.

Actions also need clear granularity. `REFUND_VIEW`, `REFUND_CREATE`, and `REFUND_RECONCILE` carry different impacts. Pausing creation of new refunds does not necessarily require stopping result viewing or reconciling refunds already sent to a provider.

### 3.2. Common scope axes

| Scope | When appropriate | Points to control |
| --- | --- | --- |
| Actor + action | Signal tied to an authenticated subject | Subject may use multiple sessions or channels |
| Object + action | Need to protect a specific order, wallet, or case | Multiple actors operating on the same object |
| Actor–object relationship | Need to restrict a specific access relationship | Do not drop authorization checks for other relationships |
| Tenant + action | Bug or risk spans an organization | Wide blast radius, requires commensurate admin authority |
| System-wide + action | Shared incident requires halting impact | Requires clear operational procedures and reopening criteria |

Every block needs an explicit scope type, normalized identifiers, and tenant boundary where applicable. Objects must be loaded from an authoritative source; never trust `tenant_id`, `owner_id`, or price amounts merely because the client sent them.

Example order-level block:

```text
tenant = tenant-demo
scope_type = OBJECT
object_type = ORDER
object_id = order-781
action = REFUND_CREATE
```

When matching, the server uses the tenant and identifier of the actual order being processed. A request must not self-declare a different tenant to evade a block or to create a block on someone else's asset.

### 3.3. Avoid implicit scopes

Do not use `object_id = null` without defining whether it means tenant-wide, missing data, or invalid. Use explicit scope types and validate the corresponding field combinations. An `OBJECT` block missing its object ID must be rejected on creation rather than accidentally becoming a broad block.

IP, device, and user agent can be supplemental signals. They are usually insufficient to replace business identifiers: many users share an IP; one account can rotate IPs and devices. If using them to restrict, clearly define reliability, blast radius, and remediation for affected legitimate users.

### 3.4. Signals can also be weaponized to trigger blocks

Abusers may intentionally send bad requests against someone else's account or order to cause the system to auto-block the victim. Before creating a block, check whether the signal source genuinely proves risk tied to that scope.

For example, repeated unauthorized access attempts on an order from unrelated accounts are insufficient to conclude the order owner should be blocked. It may be necessary to restrict the requesting subjects, increase monitoring, or verify further. The decision must weigh the impact of false blocking.

## 4. Data model and effective duration

### 4.1. Illustrative block record

```json
{
  "block_id": "block-204",
  "tenant_id": "tenant-demo",
  "scope_type": "OBJECT",
  "object_type": "ORDER",
  "object_id": "order-781",
  "action": "REFUND_CREATE",
  "lifecycle_status": "OPEN",
  "effective_from": "2026-10-05T09:00:00Z",
  "expires_at": "2026-10-05T09:15:00Z",
  "reason_code": "REFUND_PATTERN_REVIEW",
  "policy_version": "refund-abuse-policy-4",
  "source_signal_id": "signal-811",
  "created_by": "abuse-control-service",
  "created_at": "2026-10-05T09:00:00Z",
  "revision": 1
}
```

The 15-minute duration here is illustrative only. Real durations must depend on risk level, cost of false blocks, verification capacity, and product operational policy.

Also record extension history, revocations, actors, and investigation case references where present. Internal fields such as risk scores, evidence, or signal sources require authorization; never expose them wholesale in client responses.

### 4.2. Effectiveness is evaluated at decision time

With the record above, a block is effective when:

```text
lifecycle_status == OPEN
AND scope matches authoritative business context
AND effective_from <= authoritative server time
AND authoritative server time < expires_at
```

The interval is understood as `[effective_from, expires_at)`: at exact `expires_at`, that block is no longer effective. Another matching block can still continue blocking the action.

Never use the client's clock to determine expiration. With multiple servers, establish a consistent time policy and monitor clock skew. In steps waiting on a lock, the time used to evaluate effectiveness must be taken at the designed decision point, avoiding stale values captured long before acquiring the lock.

### 4.3. Distinguish stored status from effective status

| Stored status | Time condition | Meaning |
| --- | --- | --- |
| `OPEN` | Before `effective_from` | Scheduled, not yet effective |
| `OPEN` | Within effective window | Actively blocking if scope matches |
| `OPEN` | At or past `expires_at` | Expired even if cleanup job has not run |
| `REVOKED` | Any | Actively revoked |
| `CLOSED_EXPIRED` | Expired | Recorded as ended due to time |

```mermaid
stateDiagram-v2
    [*] --> OPEN: Create valid block
    OPEN --> OPEN: Extend within policy limits
    OPEN --> REVOKED: Authorized revocation
    OPEN --> CLOSED_EXPIRED: Record expiration
    REVOKED --> [*]
    CLOSED_EXPIRED --> [*]
```

Cleanup jobs can transition expired blocks to `CLOSED_EXPIRED`, yet effectiveness checks must never depend on that job having run. Cache or datastore TTLs can also delete records late; a record still existing does not mean the block is still active.

With this design, an expired or revoked block cannot be reactivated by a stale update. If restriction is needed again, create a new decision with its own identifier and evidence per policy.

### 4.4. Extensions must be bounded

Clearly specify maximum duration from which baseline, who may extend, and which new signals qualify. Recalculating "another 15 minutes from now" after every blocked request lets a retrying client keep a block alive forever.

In the illustrative model, extensions apply only to active blocks, use revisions to detect stale updates, and are capped by the maximum duration of the original decision. If a risk needs longer handling, transition to an appropriately approved workflow instead of silently extending a block labeled temporary.

## 5. Invariants of the blocking mechanism itself

Abuse controls also require invariant rules:

1. Only authorized subjects may create, extend, or revoke a block within the right scope.
2. An active block must be checked on all paths accepting the same business action.
3. When multiple matching blocks exist, the action remains blocked if at least one block is active.
4. Expiring or revoking one block does not automatically clear other blocks.
5. Replaying the same signal does not create duplicate blocks or extend duration outside policy.
6. Unblocking never bypasses object authorization, approvals, state machines, or monetary invariants.
7. Block changes and their effects must be traceable via audit logs.

For example, an order is blocked for 10 minutes and the whole tenant is blocked for 30 minutes for the same action. After 10 minutes, the order block expires, yet refund creation requests are still blocked by the tenant block. You cannot pick only "the most specific block" or "the newest record" as the final decision if policy requires enforcing all matching blocks.

An "unblock" action must state clearly which block is being revoked. If the product supports exceptions to a broad block, the exception must be a purpose-built mechanism with permissions, expiration, and audit; never turn an arbitrary `allow` record into permission to override all blocks.

## 6. Place the enforcement point at the command acceptance boundary

### 6.1. Publish the effectiveness contract

Before writing code, answer what "blocked" means at each stage:

- Are new incoming API requests rejected?
- How are commands created but not yet committed handled?
- Do commands already committed and sitting in a queue continue?
- Can requests already sent to a provider be recalled?
- May result queries or reconciliation continue?

The contract used in the illustrations below is:

> A block prevents accepting new commands within its scope when active at the decision point. Enabling a block and accepting a command coordinate through the same transactional guard. Commands already accepted before the block committed proceed according to published processing and reconciliation workflows.

Here, "accepting" means durably committing an operation along with necessary internal state changes. An HTTP request reaching the gateway or receiving a preliminary response is not necessarily an accepted command.

Under this contract, activating a block does not revoke execution intents committed prior to it. If the product requires halting pending commands too, separate policies are required for queues, reserved funds, operation states, and external side effects.

### 6.2. Decoupled check-and-act flaw

The following pattern has a race gap:

```text
Read block from cache: no block found
Perform business checks
Create command and write transaction
```

Between reading the cache and writing the transaction, a block can be activated. Re-reading once more still leaves a gap if deciding and accepting the impact are not coordinated with block activation.

One protection is a shared durable guard for the scope needing serialization. In an example **considering only order-and-action blocks**, the guard key is:

```text
(tenant_id, order_id, REFUND_CREATE)
```

All paths creating, extending, or revoking blocks and accepting new commands in that scope must coordinate through the same guard. The guard must exist independently of whether any block exists yet; reading an empty block list provides no protection against concurrent block insertion.

### 6.3. Illustrative command acceptance flow

```text
BEGIN TRANSACTION
    Load object from authoritative source and resolve real tenant
    Acquire guard lock for order and action in defined order
    Capture authoritative time at decision point after waiting for guard

    Check identity and authorization on the exact object

    Look up operation under published idempotency scope
    If operation already exists:
        Check fingerprint and permission to read outcome
        Return stored outcome or status, creating no new impact

    Query matching active blocks from authoritative source
    If a block exists:
        Record rejection decision via appropriate audit mechanism
        Finish without creating a business-impacting operation

    Check state, approvals, and invariants
    Reserve quota or update data via appropriate atomic mechanism
    Record accepted operation
    Write outbox for external side effects requiring execution
COMMIT
```

This is pseudocode describing responsibilities. Real implementations must specify how the transaction ends on rejection and how audits are preserved. If audits are written only inside a transaction that later rolls back, rejection records can be lost. A separately committed audit transaction or guaranteed event-collection path can be used.

Authorization checks may need to run earlier to restrict queries or prevent data leaks. Holding a guard does not replace object-level authorization. Data underlying invariants and approvals must also be protected from invalid edits until command acceptance.

Idempotency requires uniqueness, fingerprinting, and concurrency coordination. An order-level guard alone does not cover every case if the key scope spans other objects. Design consistent lock ordering and conflict handling to avoid deadlocks or creating two operations.

### 6.4. Block activation must use the same coordination mechanism

```text
BEGIN TRANSACTION
    Verify permission to manage blocks in the requested tenant and scope
    Resolve object, action, and acquire the same guard
    Capture authoritative time

    Verify signal source and deduplicate block creation decision
    Validate duration, scope type, and policy version
    Create block with effective start time per policy
    Write audit and change events to emit
COMMIT

Report block successfully recorded
```

For an immediately effective block in this model, there are two valid orderings:

| Ordering through guard | Result |
| --- | --- |
| Command accepted and committed first; block commits afterward | Command belongs to the pre-block accepted group |
| Block commits first; command acquires guard afterward and sees active block | New command is rejected |

If any write path bypasses the guard, this guarantee breaks. Transactions only coordinate when all parties use the same mechanism and the database provides the required locking semantics.

Evaluation time in this model is the decision point after acquiring the guard. If a product requires "no external side effect executes after an absolute wall-clock timestamp", extra protection at the execution point is mandatory; checks at command acceptance cannot satisfy that stronger contract.

### 6.5. Scaling to multiple scope levels

The order-level guard in the example does not protect against races with activating a tenant-wide block. When supporting multiple scope levels, you need coordination covering tenant, actor, and object blocks applicable to the command.

A simple design for correctness serializes all decisions for the same tenant and action via a shared guard. That can create high contention and requires load assessment. Designs using multiple guards, read/write locks, or versions must prove that creating a broad block cannot slip between command check and commit.

With multiple guards, flows must acquire locks in the same canonical order. Guard initialization under concurrency must also be solved with unique constraints or equivalent mechanisms. Never optimize by locking only existing blocks while ignoring the insertion of new blocks.

## 7. Caching, time, and infrastructure failures

### 7.1. Distinguish helper caches from decision sources

Caching reduces load, yet stale caches fail in two distinct ways:

| Stale cache data | Consequence | Design requirement |
| --- | --- | --- |
| Shows no block while authoritative source has one | May accept extra commands violating contract | Authoritative check or explicitly documented acceptable lag |
| Shows expired or revoked block | Falsely blocks legitimate users | Check expiration, revision, and refresh mechanism |

Asynchronous cache invalidations can be delayed or lost. Short TTLs only bound staleness partially; they do not guarantee immediate block enforcement.

For sensitive monetary actions and the Section 6 contract, final decisions must coordinate with the authoritative block source. Caches can serve UI displays or lookup hints, yet a cache miss is not proof permitting a new command.

If a product intentionally chooses eventual consistency, document the risk tolerance window, measure enforcement lag, and classify which actions may use that model. Never describe an asynchronously synced system as a globally instantaneous block.

### 7.2. TTL is for cleanup; expiration timestamp is for decisions

A key still present in storage past `expires_at` may already be expired. Conversely, a key disappearing due to data loss, eviction, or misconfiguration does not prove a valid block expired.

Designs must define which store is authoritative, durability requirements, and recovery procedures. If a block exists only in one instance's memory, requests hitting another instance pass right through. If using a cache as primary store, accept and handle its data-loss properties instead of assuming durable persistence.

### 7.3. Never use stale timestamps after waiting

For example, a request starts at 09:14:59 but waits on the guard until 09:15:02; the block expired at 09:15:00. Capturing the timestamp at request entry and reusing it causes false rejection even though the block was expired at decision time.

Conversely, a block scheduled to start while the request waited could be missed if using a stale timestamp. Check actual clock behavior: some database time functions remain fixed across a transaction rather than reflecting time after lock acquisition.

For future-scheduled blocks, state clearly what the timestamp means for already-accepted commands and running transactions. If stricter time boundaries than the decision point are needed, add matching coordination.

### 7.4. When block status cannot be read

Distinguish three outcomes: **blocked**, **not blocked**, and **indeterminate**. A timeout is not equivalent to "not blocked".

Policies for infrastructure failures should be defined per action. For refund creation or payout changes, temporarily reject new command acceptance when safety conditions cannot be verified. Lower-risk read actions may continue under separate policy.

Responses when infrastructure is unavailable must accurately reflect that condition; never tell users their account is blocked when the system could not determine block state. Operational recovery and reconciliation paths must still handle existing effects with proper permissions and audits.

## 8. Idempotency and in-flight commands

### 8.1. Retrying an old command differs from creating a new command

In the illustrative contract, a block prevents creating new commands. If an operation was already accepted earlier, retry requests with the same key and fingerprint may return the existing outcome after verifying read authorization. They must not call the provider again or create additional fund holds.

| Scenario | Required handling |
| --- | --- |
| New command, no existing operation, block active | Reject creating impact |
| Accepted command, retry with same key and payload | Return existing status/outcome if authorized to read |
| Same key with different payload | Reject as conflict per idempotency contract |
| New key while block remains active | Still blocked per business scope |
| Block expired | Re-evaluate all command acceptance conditions |

If policy must restrict even viewing an outcome, that is a separate read rule. Never accidentally leak sensitive data just because a key was found in the idempotency store.

### 8.2. Specify clearly how temporary rejections are stored

One system stores rejection responses in the idempotency store; another binds keys to operations only upon acceptance. These two choices yield different retry experiences.

In this lesson's model, block rejections happen before creating an impacting operation. Audits record the rejection, yet do not turn it into a succeeded operation and do not permanently treat a temporary rejection as the command's final outcome.

If a product persists rejection responses by key, document retention duration and how to resubmit after the block expires. Avoid leaving the UI claiming the user is unblocked while every retry receives a stale cached rejection with no valid way to proceed.

Changing keys must never bypass blocks, permissions, or invariants. Blocks must bind to authoritative business context, not solely to idempotency keys.

### 8.3. Queues and external side effects

Suppose an operation committed before block activation and wrote an outbox entry. Under the Section 6 contract, workers continue processing that operation. Track and reconcile it separately from newly rejected commands.

To halt commands not yet sent externally, define states like `HELD_FOR_REVIEW`, who may resume them, and how reserved quotas are managed. Workers must check conditions when transitioning to execution, coordinated with block updates.

Simply reading a block and calling a provider still leaves a gap between read and send. Versions or fencing tokens provide protection only if the executing component validates tokens per protocol. Logging a version number does not by itself stop side effects.

A request already sent to a provider may still succeed even if the application timed out or just activated a block. Never release held funds or create replacement commands solely because no response arrived; reconcile using stable external identifiers. Cancellation and compensation feasibility depend on business rules and provider contracts.

## 9. Block creation and operational workflow

### 9.1. From signal to decision

An operational flow may include:

1. Receive anomaly signal and verify source, timestamp, and scope.
2. Evaluate against policy to determine whether a block is needed, which action, and what duration.
3. Verify authority of the deciding component within that scope.
4. Write the block via authoritative mechanism and confirm commit.
5. Monitor rejections, previously accepted operations, and pending impacts.
6. Investigate, remediate, or escalate as needed.
7. Expire or revoke with audit; verify post-unblock behavior.

Do not display "successfully blocked" merely because a block-creation message was enqueued. Distinguish between block request received, block recorded, and block effective under the system's contract.

### 9.2. Deduplicate signal processing

Consumers may receive the same signal multiple times. Use a decision ID or deduplication key bound to source, scope, and policy. Receiving the same signal again should return the existing decision outcome rather than creating a new block with a fresh expiration timestamp.

If a signal arrives late after a block was revoked or expired, do not reactivate the old decision automatically. Assess evidence freshness and re-blocking policy. Genuinely new signals can create a new decision, while preserving historical links and operational caps.

### 9.3. Choosing durations and escalation conditions

Durations should be long enough to limit impact during verification while bounding damage from false blocks. Factors to use include:

- Action impact severity and confirmed evidence.
- Time needed to reconcile or complete verification.
- Availability of continuing business through another controlled path.
- False-block frequency and customer support capacity.
- Extension limits and owners responsible for re-review.

Never let a failed-request counter decide unlimited extensions. Distinguish client retries while waiting from fresh risk signals. If risk remains unresolved near expiration, the owner must make a reasoned choice: validly extend, switch to another measure, or let the block expire and keep monitoring.

## 10. API responses and user experience

### 10.1. Structured responses

Example when a user is verified as authorized to view operation status:

```json
{
  "code": "ACTION_TEMPORARILY_BLOCKED",
  "action": "REFUND_CREATE",
  "message": "Refund creation is temporarily paused. Please try again later or contact support.",
  "blocked_until": "2026-10-05T09:15:00Z",
  "retry_after_seconds": 900,
  "support_reference": "support-612",
  "request_id": "request-902"
}
```

Assuming the response time is 09:00:00 UTC and no longer-lasting block applies, the two time fields correspond. When multiple blocks exist or no useful timestamp can be given, the response may omit time fields or use values per published contract.

Timefields reflect status at response time and do not guarantee subsequent requests will succeed. Policies or other blocks may change; subsequent submissions still undergo full evaluation.

HTTP status codes must follow the product's API contract. A policy prohibition can be represented by a permission/policy error like 403, while rate limits can use 429 where semantically accurate. Do not pick 429 merely because every block has an expiration. Inability to check the block store needs an appropriate service error status and distinct business code.

### 10.2. Provide only necessary information

Never return risk scores, detection thresholds, internal flags, or other users' data. Support references should let authorized staff look up the case without leaking case contents to the client.

Check read authorization before disclosing whether an object is blocked. If someone lacks access to an order, the response must not become an oracle for probing orders or their investigation status.

### 10.3. UI supports server decisions

The UI can temporarily disable buttons, explain which action is affected, and show times in the user's time zone. Once the countdown finishes, the UI should refresh status or allow resubmission for server evaluation.

Never assume unblocked solely because a client-side timer hit zero. Avoid thundering-herd retries right at expiration; apply appropriate retry policies and preserve idempotency when polling an already-accepted command.

Users still need visibility into old operation statuses if authorized and permitted by policy. This reduces generating new keys just because users do not know whether their prior request succeeded.

## 11. Expiration, revocation, and recovery

### 11.1. Expiration is not a business-data mutation command

When a block expires, the system simply removes one restriction condition. It does not reset order status, clear approval history, release fund holds, or cancel external transactions.

If an operation is held for review, it requires its own resolution workflow. Block expiration does not by itself prove that the operation is valid or eligible to auto-resume.

### 11.2. Authorized revocation and conflict control

Revocation should check:

- Actor holds permission to manage blocks for the exact tenant, scope, and action.
- Block is currently in a revocable state.
- Revision viewed by the operator is still the current revision.
- Whether other blocks remain active.
- Revocation reason and relevant evidence are recorded.

In a guard-based model, revocation and extension must use the same coordination mechanism. Require an expected revision so a stale screen cannot overwrite a newer decision. A late extension message must never flip a `REVOKED` block back to `OPEN`.

Permission to revoke a block does not grant permission to issue refunds, edit prices, or bypass approvals. For broad scope or high impact, policy may require an extra approver for operational decisions. That rule must apply consistently across admin UIs and internal APIs.

### 11.3. Recovery paths must remain controlled

If all actions are blocked, operations staff may lose the ability to reconcile or handle already-sent items. Pre-define actions that must remain available, such as reading status, reconciling, or performing workflow-authorized compensation.

Those actions require separate action codes, appropriate permissions, and audits. Never add a blanket flag like `skip_abuse_check=true` that callers can arbitrarily set. For emergency actions, record who used them, scope, duration, and outcome.

After unblocking, monitor both business errors and user experience. If alert counts drop because logs were lost or the gateway is failing all requests, that is not evidence the mechanism worked well.

## 12. Case study: pausing refund creation on an order

### 12.1. Context

Order `order-781` belongs to `tenant-demo` and has an eligible refund limit of **1,000,000 VND**. Prior to block creation, the system accepted operation A for **100,000 VND** and reserved the corresponding quota. Policy applies an order-level block on `REFUND_CREATE`; already-accepted operations continue processing and reconciliation.

The system receives a signal of multiple independent refund commands on the same order in a short window. The signal warrants investigation; command count alone does not prove total amount exceeded limits or intentional abuse. Policy permits temporarily pausing this action for review.

### 12.2. Timeline

| UTC time | Event | Expected outcome |
| --- | --- | --- |
| 08:59:59 | Operation A for 100,000 accepted | Operation and fund reservation exist pre-block |
| 09:00:00 | Block commits, effective until 09:15:00 | Begins blocking new commands per contract |
| 09:00:01 | Command B with new key requests 700,000 | Blocked; no new refund or fund reservation created |
| 09:00:02 | Client retries A with old key and payload | Returns status of A if authorized; creates no duplicate impact |
| 09:01:00 | Worker executes A | Continues per policy for already-accepted commands |
| 09:05:00 | Same block-creation signal redelivered | Does not extend duration merely from replay |
| 09:15:00 | No other block exists and this one expires | New commands evaluated again in full |

Assuming A succeeded and no other transactions exist, remaining quota is 900,000 VND. After the block expires, two new commands of 700,000 VND each arrive concurrently. Invariants must allow at most one of the two to be accepted in full: after one 700,000 refund, only 200,000 VND remains.

A temporary action block does not resolve this quota race. It only created a pause beforehand. After unblocking, transactions and quota-reservation mechanisms must still enforce:

```text
Successfully refunded amount + currently held amount <= 1,000,000 VND
```

### 12.3. Key takeaways

- New commands while the block was active were rejected without creating impact.
- Retrying operation A was not turned into a new command.
- Continuing A matched the published contract, not a block bypass.
- Duplicate signal delivery did not extend the block.
- After expiration, authorization, approvals, and invariants remain enforced.
- If a tenant block remained active until 09:30:00, new commands would still be blocked after 09:15:00.

## 13. Observability and testing abuse scenarios

### 13.1. Audits and operational metrics

Block-change audits should log block ID, normalized scope, action, decider, signal source, policy version, before/after expiration, revision, and commit outcome. Command-decision audits should link request, operation if any, and the block that caused rejection.

Separate blocked requests from operations and realized impacts. One client retrying 100 times can produce 100 rejections without creating any operation. Read this data accurately when assessing impact and operational load.

Useful metrics include:

- Time from block decision to enforcement per contract.
- Counts of failure to check block status and resulting fallback outcomes.
- Commands erroneously accepted within scope of an active block.
- False-block rate, early-revocation count, and extension count.
- Guard wait time, transaction conflicts, and latency impact.
- Pre-block pending operations or reconciliation discrepancies.

Never use actor ID, order ID, or block ID as labels across all time series if they cause high cardinality. Keep detailed identifiers in access-controlled logs or tracing systems, while aggregate metrics use bounded dimensions like action type and decision type.

### 13.2. Test matrix

| Scenario | Verification requirement |
| --- | --- |
| New command matching active block | Creates no impacting operation, fund hold, execution outbox, or external transaction |
| Command for a non-blocked action | Evaluated under its own policy; not accidentally swept into block |
| Same object ID in another tenant | Only the targeted tenant scope is affected |
| Actor lacks object access permission | Does not leak block status or object details |
| Sent via bulk API, legacy API, or worker | Same action-acceptance rules still apply |
| Activating block concurrently with command creation | Outcome matches guard and commit ordering, not merely timestamp ordering |
| Waiting on guard past expiration boundary | Uses time at decision point per contract |
| Time exactly equals `expires_at` | That block is no longer active; other blocks still evaluated |
| Object block expired while tenant block still active | New command remains blocked |
| Concurrent revocation and extension | Old revision cannot overwrite newer decision; revoked block never revives |
| Replay block-creation signal | Creates no duplicate or out-of-policy extension |
| Rotate idempotency key while blocked | Still blocked by appropriate actor/object/action scope |
| Retry operation accepted prior to block | Returns outcome per authorization; creates no extra impact |
| Stale cache or lost invalidation message | Does not violate authoritative decision point guarantees |
| Block store times out | Executes exact policy for indeterminate state |
| Restart or switch instances | Active block does not vanish due to local in-memory storage |
| Concurrent requests exceeding quota after unblock | Invariants hold; block never replaces transaction protection |
| Call admin path to self-unblock without authorization | Rejected and properly audited |

Concurrency cases should use synchronization points to place two transactions into the exact ordering under test across independent connections or processes. Sending many random requests and seeing them all blocked does not prove there is no race window.

Verify committed data and invocation counts on a provider simulator, not just HTTP statuses. For blocked commands, verify zero new business impact; for retries of old commands, the effect of the earlier acceptance may legitimately remain.

## 14. Self-check questions

**Can you block in the UI and consider the action protected?**

No. The server must check across all equivalent impact-acceptance paths, including direct APIs, bulk APIs, and relevant internal pipelines.

**Is an expired cache key TTL enough to conclude a block has expired?**

Insufficient. Rely on the authoritative data source model and published expiration timestamps. Keys can disappear from eviction or failures; existing keys can already be past their effective window.

**Does revoking an order block guarantee the customer can immediately get a refund?**

No. Tenant or actor blocks may still be active; authorization, state, approvals, and quotas must also be re-checked.

**Is an operation executing after a block was enabled always a bug?**

No. If the operation was accepted before the block and the contract allows continuation, that can be intended behavior. Halting pending commands requires a separate mechanism and policy.

**Why should redelivering the same signal not refresh duration by default?**

Because duplicate delivery is not new risk evidence. Unconditional refreshes can extend blocks indefinitely, especially during consumer retries or delayed messages.

**Does enabling a block fix a bug that allowed over-limit refunds?**

A block can stop accepting new commands in scope while active. Limit bugs must be fixed with proper invariant enforcement in transactions and related execution steps; after unblocking, that mechanism must still uphold the business rule.
