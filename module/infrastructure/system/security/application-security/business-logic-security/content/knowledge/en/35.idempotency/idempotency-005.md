# Idempotency Expiration

## 1. How Can Key Expiration Cause Business Logic to Re-Execute?

Idempotency allows clients to resend the same operation without creating unintended additional business effects. However, systems typically cannot retain deduplication keys and full responses forever. **Idempotency expiration** is the policy defining how long a deduplication record is retained and how the system handles requests arriving after that window.

This is both a correctness and a business logic security decision. If a record is deleted while the original operation's effects still hold, the system can mistake a retry for a new request. An attacker does not even need to alter the payload: they only need to hold onto an old request and resend it after the deduplication mechanism expires.

Running example: a user redeems 1,000 loyalty points for a voucher. The server deducts the points and issues the voucher, but the response is lost. The app saves the request to retry later. If the idempotency record has already been purged and the API lacks a durable redemption identifier, the old request could deduct points and issue another voucher again.

The goal of this lesson is to design retention windows that conserve resources while upholding key invariants: never execute the same business intent twice, never bypass authorization when replaying results, and never treat expiration as proof an operation never happened.

## 2. Distinguishing Different Types of Timeouts and Expirations

Multiple clocks can coexist in one system. They serve distinct purposes and should not share a single ambiguous `expires_at` field.

| Duration / Expiration | Question Answered | What Must Not Be Assumed Upon Expiration? |
|---|---|---|
| Operation acceptance deadline | Until when may an unexecuted intent still be started? | Does not mean a completed operation is canceled |
| Deduplication record retention | Until when does the system recognize and handle retries using this record? | Does not prove the original business operation never happened |
| Full response retention | Until when can the full stored response be replayed verbatim? | Does not require deleting evidence of the operation |
| Worker lease | Which worker currently owns processing rights? | Does not prove the old worker stopped or produced no effect |
| Business validity period | Until when is an offer, quote, or approval valid? | Does not permit deleting committed business outcomes |
| Business audit trail retention | Until when can intent, outcome, and execution proof be queried? | Not necessarily the same TTL as the response cache |
| Receiver deduplication window | Until when does an external service protect the submitted identifier? | Does not extend just because the local system still holds its record |

A response body may be purged early due to personal data sensitivity or storage size, while minimal evidence of the operation identifier must be kept longer. Conversely, caching a response longer does not protect external effects if the receiving service has already forgotten its deduplication identifier.

Never use cache TTL or lease duration as a business completion policy. Early cache eviction under memory pressure must also be accounted for: if a cache is the sole store of deduplication evidence, the actual guarantee window may be shorter than the configured TTL.

## 3. Invariants, Key Scope, and Business Identifiers

### 3.1. Rules That Must Exist Independently of Cache

For the redemption feature, we can establish the following invariants:

1. One redemption intent has at most one valid execution outcome under the business model.
2. Total points deducted must match valid redemption ledger entries; retries must not create extra entries.
3. A key bound to payload A must not be used to stealthily execute payload B within the key's guarantee window.
4. Callers may only read outcomes or continue operations within their authorized scope.
5. Indeterminate states must be reconciled, never assumed unexecuted.
6. Purging temporary data must never remove the final guardrail protecting an operation that could still be replayed.

### 3.2. HTTP Keys Do Not Replace Business Intent Identifiers

We can distinguish:

- `idempotency_key`: identifies an operation submission that may be retried over the API.
- `redemption_intent_id`: identifies a redemption intent issued by the server or established through a trusted flow.
- `operation_id`: identifies the internal processing operation bound to that intent.
- `effect_id`: identifies an effect such as a points-deduction ledger entry or voucher issuance.

Idempotency keys detect repeated requests. Intent identifiers and business constraints protect the system even when a request uses a new key or the key record has expired.

For example, a logical constraint might allow one completed operation per `(tenant_id, redemption_intent_id, operation_type)`. Each ledger entry also carries a unique identifier corresponding to its role in the operation. Concrete implementations must allow reconciliation or resuming unfinished operations rather than permanently blocking all attempts by inserting a record and abandoning it.

Do not enforce uniqueness on `(user_id, reward_id)` if business rules allow one user to redeem the same reward multiple times. The uniqueness boundary must represent **one intent**, not accidentally block valid new intents. At the same time, if clients can freely create new intents, enforce separate rules on remaining points, quotas, and redemption eligibility; idempotency does not prevent intentionally submitting multiple new requests.

### 3.3. Key Scope and Fingerprint

A key scope typically includes tenant, operation type, and client-supplied key. If a key is only meaningful within a single user or object scope, the design must express that scope explicitly and apply it consistently.

The fingerprint captures content meaningful to the operation: intent ID, reward, quantity, and parameters affecting the outcome. Normalize data so formatting differences do not skew matching. Exclude retry timestamps or per-transmission metadata from the fingerprint if they do not alter request semantics.

A content hash is neither proof of access authorization nor an authentication signature. Anyone holding a key or knowing a hash must still undergo authorization checks. Do not place raw tokens, secrets, or full sensitive data inside keys; cap key length and format to prevent storage abuse.

## 4. Analyzing a Retry Arriving After Expiration

Suppose an illustrative system retains responses and key records for 24 hours. This is an analytical assumption, not a universal recommendation for every API.

```text
Day 1, 09:00  Receive key K for redemption intent R.
Day 1, 09:01  Commit points deduction, voucher issuance, record outcome.
Day 1, 09:01  Response to client is lost.
Day 2, 09:00  Record for key K becomes eligible for TTL cleanup.
Day 2, 10:30  Client or attacker resends K with the same content.
```

If the server merely checks "if K is not found, execute", the final request may execute the business logic again. Having deduplicated for 24 hours does not preserve the invariant of intent R past that deadline.

A safer flow consults business evidence or checks a trusted acceptance boundary:

| Remaining Evidence | Applicable Handling |
|---|---|
| Key record and response still valid | Verify authorization, compare fingerprint, replay result |
| Response purged, but operation ledger confirms R completed | Return status or reconstruct authorized parts of outcome from stored evidence |
| Minimal record confirms K was already used | Do not treat K as a new key; return lookup result or report detailed response unavailable |
| Operation R in progress or outcome unknown | Return operation ID, direct to lookup, or trigger reconciliation per contract |
| No evidence left, but R's trusted acceptance deadline passed | Reject starting anew; guide to lookup or creating a new intent per workflow |
| No evidence left and no trusted acceptance boundary | Impossible from the key string alone to distinguish a new key from a forgotten old key |

The last row highlights an information-theoretic limit of the design. If you delete all evidence and accept any arbitrary string as a new key, the system cannot simultaneously guarantee that the string was never used before.

## 5. Sizing Retention from Retry Paths

Do not pick retention merely by asking "how long is the cache big enough to hold". Enumerate every path capable of bringing an old request back:

- Synchronous SDK retries after timeouts and backoff.
- Mobile apps or devices with offline queues.
- Proxies, integration gateways, or partners with their own retry policies.
- Message brokers, retry topics, and replayed dead-letter queues.
- Operators rerunning a batch or recovering from an incident.
- Delayed external callbacks and automated reconciliation jobs.

A qualitative model can be used:

```text
Required retry recognition window
    >= latest time an old request may be accepted
       measured from a clearly defined start point
       + margin for clock skew and operations
```

For independent paths, take the latest arrival bound. For sequential stages, sum the chain of delays; taking only the maximum of individual TTLs can fall short.

Hypothetical example: an app retries for 18 hours from initial receipt. Another branch enqueues work at hour 6 and allows redelivery for another 30 hours from there. The latter branch can arrive at hour 36 from initial receipt, so keeping records for 24 hours misses that path. Even when picking a longer retention for operational margin, check all replay paths and practical limits; this calculation does not yield one universal default.

If operators can replay a dead-letter queue at any time or clients can retry indefinitely, no finite TTL alone covers all retries. Acceptance deadlines, durable business identifiers, or replay procedures must look up the original operation before executing.

Every policy must state its baseline timestamp: initial receipt, operation completion, or last client access. Guaranteeing "retain at least a window after completion" may be necessary for long-running jobs; never drop guardrails merely because a creation-time TTL elapsed while work is still running.

## 6. Fixed TTL, Sliding TTL, and Resource Limits

### 6.1. Fixed TTL

With a fixed TTL, expiration is calculated from a chosen anchor timestamp and does not change on reads. The advantage is a predictable upper bound on storage retention. The drawback is that a request arriving right before expiration does not automatically get another deduplication window.

The API contract must state clearly until when the system protects the key. If a request arrives before the deadline and continues running past expiration, cleanup must not strip execution ownership or let another worker execute concurrently.

### 6.2. Sliding TTL on Access

A sliding TTL can keep outcomes around longer while clients keep retrying, yet it opens an abuse vector: periodic pinging to keep millions of records from ever expiring. If every read updates the expiration timestamp, a heavily polled key also creates write contention.

If using sliding TTLs, consider requiring:

- An absolute retention cap that cannot be extended indefinitely by reads.
- Separate extension policies for in-progress versus terminal states.
- Rate limits, quotas on new operations, and per-tenant storage budgets.
- Business evidence retention independent of whether the cache is extended or evicted.

Client-supplied TTLs must never dictate protection duration. In particular, never let a client set TTL to 0 to strip guardrails from an active operation, or set infinite TTL to exhaust storage. Configuration values belong to server-side policy.

### 6.3. Logical Expiration Differs from Physical Deletion

A background cleanup job may lag. Rows with a past `expires_at` may still exist. Conversely, caches may drop rows early due to eviction or failure.

Therefore, explicitly define:

- How the server treats an expired row that is still physically present.
- Whether cleanup deletes only the response or also deduplication markers.
- Which business constraints remain active once the key row disappears.
- Whether behavior differs across server nodes or deployment regions.

Do not let post-expiration behavior depend randomly on whether a cleanup job has run yet. If the API permits key reuse after a defined period, enforce that policy consistently while still protecting the corresponding business intent.

## 7. Multi-Layer Storage Model

One design approach separates data by role rather than bundling everything into a single cache entry.

| Data Layer | Typical Contents | Purpose |
|---|---|---|
| Response cache | Status code, replayable body, operation ID | Speed up retries and honor response contract for a defined window |
| Minimal key marker | Key scope, fingerprint, `operation_id`, state or used timestamp | Recognize used keys after detailed responses are purged |
| Business operation ledger | Intent, state, effect identifiers, reconciliation outcome | Uphold invariants and support post-incident recovery |
| Audit trail | Actor, tenant, timestamps, state transitions | Investigate and prove operation history |

The minimal key marker is commonly called a **tombstone**: the large response has been removed, while a trace remains showing the key or operation existed. A tombstone does not require a separate table; it is a data role, not a mandatory database schema layout.

Illustrative fields:

```text
request_dedup
    tenant_id
    operation_type
    key_digest
    request_fingerprint
    operation_id
    accepted_at
    response_expires_at
    dedup_retain_until

business_operation
    tenant_id
    operation_id
    business_intent_id
    state
    revision
    owner_epoch
    lease_until
    result_reference
```

`response_expires_at` governs replaying the stored response. `dedup_retain_until` reflects the contracted key-marker retention. `lease_until` governs temporary processing ownership. Never overload one column for all three.

Storing a key digest instead of the raw key can reduce exposure during lookups or logging. However, a digest does not anonymize data if still linked to a user, and collision risk must still be addressed per design.

Before deleting a tombstone, verify another mechanism suffices to protect late requests: an operation ledger with trusted identifiers, a tamper-proof acceptance deadline, or an explicit contract boundary for repeatable operations. Once all evidence is gone, old-key recognition also ends.

Not every detail needs to be kept forever. Data can be tiered down—retaining references and minimal proof over longer windows—while safely rejecting overly stale operations lacking enough data to verify.

## 8. State Machine: Never Turn Expiration into Execution Permission

Execution lifecycle and stored-data lifecycle can be modeled separately.

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> PROCESSING: Claim ownership
    PROCESSING --> SUCCEEDED: Confirm effect succeeded
    PROCESSING --> FAILED_NO_EFFECT: Confirm no effect
    PROCESSING --> UNKNOWN: Outcome indeterminate
    UNKNOWN --> SUCCEEDED: Reconciliation confirms success
    UNKNOWN --> FAILED_NO_EFFECT: Reconciliation confirms no effect
```

This diagram illustrates execution states only. Response retention expiring is not a transition from `SUCCEEDED` back to `ACCEPTED`. Lease expiration is not a transition from `UNKNOWN` to `FAILED_NO_EFFECT`.

Within each state:

- `ACCEPTED`: operation established, effect not yet started; cancellation must coordinate with worker ownership claiming.
- `PROCESSING`: never purge guardrails merely because the operation ran longer than expected TTL.
- `SUCCEEDED`: the response may be purged, yet the business effect remains in force.
- `FAILED_NO_EFFECT`: use only with proof that no effect remains within the operation scope. Retry policy may preserve the outcome or permit a controlled new attempt; define this explicitly.
- `UNKNOWN`: requires reconciliation or conditional recovery; never rerun blindly.

If data is archived or moved to cold storage, retry lookups must know how to query it or reject per policy. "Not found in the hot table" is insufficient to conclude never executed.

### 8.1. Expired Lease with Live Old Worker

Suppose worker A calls the voucher-issuance service and loses network connectivity. The lease expires, and worker B takes over. Worker A may still be running or the receiving service may have already issued the voucher.

A monotonically increasing ownership sequence, such as `owner_epoch`, can prevent worker A from committing local state after losing ownership, provided every required write checks that sequence. It does not recall an outbound call already sent. Protecting external effects requires durable operation IDs, receiver-side deduplication, and proper reconciliation.

### 8.2. Retrying Indeterminate Failures

Timeouts, connection drops, or post-commit errors can leave clients unsure whether an operation completed. Never classify all server errors as "no effect". Unless an effect is enclosed in a local transaction confirmed rolled back, the system must account for indeterminate outcomes and effects occurring elsewhere.

## 9. Acceptance and Expiration Handling Flow

The following is decision pseudocode, not a complete implementation for every database engine:

```text
handle(request, authenticatedContext):
    verify authentication and current authorization
    resolve tenant, operation type, business intent
    canonicalize payload and compute fingerprint

    transaction:
        read or create record in key scope via safe concurrency protocol

        if key exists:
            verify permission on referenced operation
            if fingerprint mismatch:
                return conflict; do not execute new content
            if response is still eligible for replay:
                return response from old operation
            if operation evidence or ID exists:
                return lookup status/result of old operation
                or require reconciliation; do not re-execute

        if key record is absent:
            check acceptance deadline from trusted source
            look up or create operation by business intent ID
            if intent already has an operation:
                link request to that operation if policy allows
                return result or progress; do not create second effect
            if acceptance deadline passed or required evidence missing:
                reject starting anew
            check current invariants and establish new operation

        persist key, fingerprint, and operation linkage per policy
    commit

    worker continues operation per system execution protocol
```

"Read or create" in the pseudocode must be implemented via unique constraints, transactions, and proper synchronization. Two concurrent requests can both observe an absent record; an existence check in Java code alone cannot arbitrate.

An example unique constraint for intent:

```sql
UNIQUE (tenant_id, operation_type, business_intent_id)
```

This constraint prevents two operation records for the same intent, yet does not by itself prevent one operation record from producing duplicate effects. Processing ownership, effect IDs, corresponding unique constraints, and transactions for local mutations are still required. External effects need dedicated safeguards at that boundary.

In Java, a controlled `Clock` can be injected to compute expirations in application logic and tests. However, that does not synchronize clocks across cluster nodes. Choose an authoritative time source for expiration decisions and conditional writes, avoiding one node treating a record as valid while another reuses it.

## 10. Cleaning Up Data Without Reopening Old Requests

### 10.1. Purge Responses First, Retain Evidence Longer

A staged cleanup pipeline might look like:

1. Select responses due for deletion per policy and terminal state.
2. Delete or redact response bodies while preserving linkage to the operation and needed fingerprint.
3. After key-marker retention expires, evaluate tombstone cleanup conditions.
4. Purge deeper evidence only when an acceptance boundary or another store satisfies the guarantee.

Never delete `PROCESSING` or `UNKNOWN` operations merely because they have existed for a long time. High age is a signal for reconciliation, not permission to start over.

### 10.2. Races Between Cleanup and Retry Requests

Dangerous schedule:

```text
Cleanup reads that K is eligible for deletion.
Retry request reads K and begins extending or transitioning state.
Cleanup deletes K based on stale read.
Another request misses K and creates a new operation.
```

Cleanup must use conditional updates/deletes that re-verify revision, expiration, and state under the same concurrency protocol as requests. Reading a candidate list beforehand does not authorize unconditional deletion afterward. Across multiple tables, preserve consistency of links and deduplication evidence.

Conditional deletes based on revision or row locking can match the database model. Yet even when deleting a row is cleanly synchronized, a new request arriving after deletion still requires protection from business identifiers or acceptance policies. Row locking does not replace post-expiration behavior design.

### 10.3. Backups, Restores, and Multi-Region Deployments

Restoring an older backup can wipe idempotency records while effects in external systems remain. Data migrations or region failovers can create the same gap if business data is copied without the operation ledger.

Recovery plans must preserve or reconcile operation identifiers, effects, and related queues. After a restore, never blindly replay requests merely because the deduplication table is empty. In multi-region active-write setups, if two regions can accept the same intent before seeing each other's writes, TTLs cannot resolve that conflict; appropriate arbitration matching system guarantees is required.

## 11. Expiration in External Systems and Queues

Suppose the redemption service retains operations for several days, while the voucher service keeps deduplication keys for a shorter window. A late retry crossing that boundary could issue an extra voucher even though the internal key still exists.

Every boundary must answer:

- Which identifier is passed to the receiver, and is it stable across all attempts?
- Until when does the receiver protect that identifier, and from what baseline?
- If the outcome is unknown and the receiver's window has passed, is there a lookup API by business reference?
- Can we reconcile before resending, or must it route to manual handling?
- Which effects are irreversible or require a separate compensating business operation?

When reliable evidence of the external outcome is missing, never generate a new key to bypass an expired key. A new key may cause the receiver to execute a fresh effect. If the receiver lacks necessary lookup or durable identity support, acknowledge that limitation in reconciliation workflows rather than promising an unachievable guarantee.

A transactional outbox persists the intent to publish within the local data transaction. It does not extend the consumer's deduplication window and does not turn delivery into exactly-once. Consumers still need duplicate detection aligned with the real redelivery window.

Moving messages from retry topics to dead-letter queues and replaying them can stretch arrival windows beyond expectations. If a replay tool assigns a new `message_id`, retain the original `operation_id` or business identifier. Transport delivery IDs and effect IDs serve different purposes.

Compensating operations also need their own identifiers and deduplication policies. Never use key expiration as a reason to automatically refund points or void vouchers; those actions must pass through the corresponding state machine and business permissions.

## 12. Trusted Acceptance Deadlines and Object-Level Authorization

### 12.1. Never Trust Client-Supplied Timestamps

If a client can send `created_at` to prove a key is fresh, an attacker can overwrite that field with the current time and replay an old request. This does not establish a trusted acceptance boundary.

One option is for the server to create an intent prior to redemption confirmation. The intent binds tenant, subject, operation type, required payload, and `accept_until`. At confirmation, the server validates that intent via a protected record or cryptographically authenticated data per system design.

When using signed tokens, verify signature, scope, bound content, and expiration against an authoritative clock. Clients must not modify intent IDs or deadlines and remain accepted. Signatures protect integrity, yet they do not remember whether an intent was already used; within the acceptance window, deduplication guardrails are still needed.

An identifier returned only after an effect occurs can be lost alongside the response. Therefore, if recovery depends on a server-issued intent, the client must receive that ID before the effect-producing step or have another reliable lookup path. Never hinge recovery solely on data the client may never have received.

When `now >= accept_until`, the system can reject starting a new operation per the chosen contract. If the intent already executed, result lookup may still be allowed according to permissions and retention policies. Acceptance deadlines are not result-existence deadlines.

Also clarify whether the acceptance deadline applies only at request ingestion or also when a worker starts executing. If offer eligibility can expire while sitting in a queue, re-check at the business boundary or define an explicit reservation mechanism; idempotency does not lock prices or extend approvals on its own.

### 12.2. Replaying Results Still Requires Authorization

An unpredictable key is not read permission. If a user loses access to a tenant or target object, the server must not replay a sensitive response merely because of a cache hit.

Authorization checks must occur before returning details of an old operation. An identical key in another tenant must never lead to the original tenant's outcome. After permissions are revoked, error or existence-hiding behavior must follow the application's access policy.

Replaying a completed outcome differs from executing a new business operation. For a succeeded redemption, an expired promotion does not mean redeeming again to "build a fresh response". Conversely, if creating a new intent is permitted post-expiration, that request must pass full current checks on balance, limits, permissions, offer eligibility, and approvals.

## 13. Post-Expiration API Contract

Contracts should explicitly specify the following cases instead of merely stating "keys have a TTL":

| Case | Behavior to Specify |
|---|---|
| Retry within guarantee window | Replay outcome, return progress, or reflect operation status per design |
| Same key, different content | Reject while the key remains bound to old content |
| Response purged, operation still retained | Return reference, state, or semantically faithful reconstructed data |
| Key expired, intent already completed | Never cause a second effect; look up or reject per contract |
| Intent unexecuted, acceptance deadline passed | Reject starting; creating a new intent must follow normal workflow |
| Original operation outcome indeterminate | Return reconciliation-pending status; never instruct clients to swap keys and blindly retry |
| No longer verifiable | Report recovery limitations and support channels; never claim the operation definitely did not run |

HTTP codes such as `202` for in-progress operations, `409` for conflicts, or `410` for expired resources/references may be used if they fit the API contract. These are design choices per case, not a mandatory status code set for all idempotency APIs. More importantly, provide structured error codes, operation identifiers, and retry guidance that avoids duplicate effects.

If verbatim response replay was promised earlier, rebuilding from current state can break the promise: reward names, voucher status, or visibility permissions may have changed. Distinguish stored original responses from current resource state and document the support window for each.

Reusing the same key after expiration is only suitable when the public contract permits it and business invariants remain protected. For high-impact operations, it is usually clearer for new intents to use new intent IDs and keys while old intents are queried separately. Never treat "TTL elapsed" as user consent for a second redemption.

## 14. Abuse Patterns to Prevent

| Flawed Practice or Assumption | Abuse Scenario | Protection |
|---|---|---|
| Cache miss means never executed | Wait for TTL expiration, then replay redemption request | Use operation ledger, intent IDs, or trusted acceptance deadlines |
| Lease expired means old worker stopped | Two workers resume after a stall | Arbitrate write ownership and guard effects at every boundary |
| Every retry extends TTL infinitely | Send periodic pings to pin massive volumes of records | Absolute retention caps, quotas, and controlled extension policies |
| Client chooses TTL or creation timestamp | Set tiny TTL to re-run, forge timestamps to refresh stale requests | Server-determined policies and authoritative timestamps |
| Key suffices to read outcomes | Use leaked key after losing access rights | Verify tenant and object authorization before replay |
| Generate new key when outcome unknown | One intent produces multiple effects under different keys | Durable business identifiers and reconciliation before retry |
| Cleanup deletes from stale read list | Rows recently extended or claimed get deleted | Conditional delete checking revision, state, and expiration |
| All errors treated as no effect | Retry a committed request whose response was lost | Retain indeterminate state and check evidence |
| Clear local traces while external service retains effects | Restore backup and replay requests in bulk | Reconcile operation ledger and external references before execution |
| Reuse approvals after TTL expires | Turn retry into a new operation with stale rights or offers | Verify current conditions if genuinely creating a new operation |

Idempotency also does not replace rate limiting. Attackers can send vast numbers of syntactically valid new keys to fill storage tables. Enforce quotas and authorization checks before allocating costly records while preserving fair lookup paths for legitimate retries.

## 15. Testing Expiration and Competing Schedules

Test using a controllable time source instead of waiting real hours. In Java code using `Clock`, time can be shifted in logic tests. Time-dependent behavior in databases or caches must be tested against their own mechanisms rather than assuming they follow the application's `Clock`.

Boundary conventions must be explicit: for example, a new intent is accepted only when `now < accept_until`; at exact equality it is expired. Result lookup for existing intents may follow a separate retention policy.

| Scenario | Setup | Invariant to Assert |
|---|---|---|
| Retry just before expiration | Advance time right up to expiration boundary | No new effect; behavior obeys time contract |
| Request exactly at boundary | Set `now` equal to acceptance or retention deadline | Boundary rule applied consistently regardless of handling node |
| Retry after response purged | Delete body, retain operation and key marker | No second redemption; returns appropriate status or reference |
| Retry after key record purged | Keep intent and operation ledger, delete key row | Business constraints still block duplicate effects |
| Same key, different content | Change reward or quantity | Neither uses old result for new content nor executes stealthily |
| Different keys, same intent | Submit two keys concurrently for one intent | At most one valid operation/effect set per model |
| Operation outlives TTL | Pause worker during processing and advance clock | Cleanup does not open path for a second effect |
| Lease expires while old worker still runs | Let new worker claim before old worker writes | Old worker cannot write unlawfully; external effects follow protocol |
| Lost response after commit | Commit, drop connection, retry past expiration | Retrieves evidence or triggers reconciliation; never reruns blindly |
| Cleanup races with retry | Pause between candidate scan and deletion | Never deletes based on stale revision after state changed |
| Sliding TTL abuse | Continuously retry a large set of keys | Storage caps and quotas hold without breaking valid retries |
| Clock skew across nodes | Give two nodes differing clock views | Authoritative decision source maintains consistent behavior |
| Very late queue redelivery | Replay dead-letter message past cache expiration | Preserves business identifier and avoids duplicate effects |
| Receiver forgot key | Let external service's window expire before retry | Looks up/reconciles or halts; never resends with a new key |
| Permission revoked | Complete operation, revoke access, then retry | Does not leak old response to unauthorized caller |
| Client-supplied timestamp tampered | Alter `created_at` or deadline in request | Does not extend trusted acceptance window |
| Restore from old backup | Restore key store prior to effect timestamp | Detects need for reconciliation; does not treat missing data as unexecuted |
| Valid new intent after prior redemption | Create new intent properly while eligible | Not wrongly blocked solely for same user and reward |

Check points-deduction ledger counts, issued voucher counts, intent links, operation states, and reconciliation evidence. Checking only that two requests return the same HTTP status code cannot prove deduplication.

## 16. Design Questions to Answer Explicitly

- Does TTL apply to the response, the key marker, or business evidence as well?
- From which baseline is retention measured, and do retries extend it?
- Through which paths can an old request arrive at the latest?
- Once all evidence of a key is purged, what still blocks replaying old intents?
- How are in-progress or indeterminate operations retained and reconciled?
- What stops a worker that lost its lease from still producing effects?
- How long do external services and consumers retain deduplication identifiers?
- Can a user who lost permissions still read a cached response?
- Does cleanup coordinate properly with retries, extensions, and state transitions?
- When verification data is gone, does the API safely reject and accurately state recovery limits?

Expiration design must specify when the system still recognizes retries, when old intents are no longer accepted, and what evidence protects effects that already occurred. Expiring temporary data may only change how lookups or storage work; permission to execute a new business operation must come from the corresponding business workflow and invariants.
