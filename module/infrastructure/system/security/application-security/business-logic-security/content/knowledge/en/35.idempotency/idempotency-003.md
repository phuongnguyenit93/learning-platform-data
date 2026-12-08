# Idempotency Record Storage

## 1. Objectives and Scope

In an API for creating orders, issuing refunds, or approving transactions, a client may resend the same request due to timeouts, dropped connections, or duplicate clicks. An attacker may also intentionally send multiple concurrent requests to exploit a processing window. If the server only remembers results in the memory of a single process, restarting or routing a retry to another instance can cause the business effect to happen again.

An **idempotency record** is a durable record linking a request identifier to its scope, request content, and processing outcome. How this storage is designed determines whether the system truly prevents duplicate execution or merely lowers its probability.

Within business logic security, the goal does not stop at returning the same HTTP response. Invariants to protect also include:

- A valid refund intent does not produce two refunds.
- The same key with different content is not executed as a new request.
- Records belonging to other users or tenants do not become a source of data leakage.
- Any reported success result corresponds to committed business data.
- Post-incident retries do not bypass approvals, object-level authorization, or business limits.

This lesson focuses on storage structure, data constraints, transactions, record lifecycle, and failure points affecting these invariants.

## 2. Which Questions Must the Record Answer?

A record storing only `key → response` is usually insufficient. Upon receiving a request, the server must answer:

1. Which tenant, subject, and operation does this key belong to?
2. Does the new request have the same meaning as the previously received request?
3. Has an execution already been granted ownership?
4. Is the business effect committed, in progress, or indeterminate?
5. What result may be returned to the current caller?
6. How long must the record be retained and under what conditions may it be purged?

For example, a refund request may use the lookup identity:

```text
tenant_id       = tenant-A
subject_id      = user-17
operation       = refund.create.v1
idempotency_key = 79e1f884-3b39-4cb1-b07f-3c09b872bc4a
```

This is the key identifying a command submission within the chosen scope. It does not by itself prove the caller owns the order, is authorized to issue a refund, or that the refund amount is valid.

## 3. Essential Data Fields

| Category | Typical Fields | Role |
|---|---|---|
| Identity | `record_id` | Internal identifier for a record generation; useful for reconciliation and preventing accidental updates to a replaced record |
| Scope | `tenant_id`, `subject_id`, `operation` | Prevents collisions or cross-access across tenants, subjects, and operation types |
| Key | `idempotency_key` | Client-supplied request identifier, validated for format and length |
| Matching | `request_fingerprint`, `fingerprint_version` | Detects key reuse for different content |
| Progress | `status` | Reflects processing state per the chosen storage model |
| Outcome | `response_status`, `response_headers`, `response_body` | Stores a snapshot of the replayable response |
| Business linkage | `business_resource_id` | Points to the transaction, order, or outcome for reconciliation |
| Timestamps | `created_at`, `completed_at`, `expires_at` | Manages lifecycle, latency tracking, and purge eligibility |
| Execution ownership, if needed | `owner_token`, `generation`, `lease_until` | Coordinates workers when an in-progress state is committed separately |

Not every design requires all of these fields. Specifically, a model that completes entirely within a single database transaction typically does not need leases on the idempotency record. Adding leases to a design that already uses a single transaction can create two conflicting sources of execution ownership.

### 3.1. Choosing Key Scope Based on Business Semantics

A common constraint is:

```text
UNIQUE(tenant_id, subject_id, operation, idempotency_key)
```

`tenant_id` and `subject_id` must be derived from trusted authentication context. Do not accept these values directly from the request body to look up records.

`operation` should be a stable server-defined command name, such as `refund.create.v1`. If the path contains an order ID, that ID must appear in the fingerprint or an equivalent identity component; do not rely solely on a generic route name while ignoring the target object.

Some systems scope at the tenant level rather than per user, for example when multiple staff members retry a command with a shared identifier. That design must explicitly define result-read permissions and key-reuse permissions. A broader lookup scope must never imply broader response-read permissions.

If `subject_id` is included in the scope, two users sending the same key will create two distinct records. Therefore, a rule like "each refund intent may execute only once regardless of who submits it" requires an additional constraint on business data, for example:

```text
UNIQUE(tenant_id, refund_intent_id)
```

`refund_intent_id` must represent a server-validated and authorized business intent. Do not blindly enforce uniqueness on `order_id` if an order allows multiple partial refunds.

### 3.2. Changing Versions Changes the Identity Namespace

If a new deployment changes `refund.create.v1` to `refund.create.v2`, the same key may no longer match the old record. Compatibility policies and cross-version business constraints must be actively maintained. Never use namespace changes to bypass records still within their protection window.

## 4. Fingerprint: Capturing Request Semantics

The key identifies which record to look up; the fingerprint determines whether the incoming request matches the original request.

Suppose a client sends:

```json
{
  "order_id": "order-125",
  "refund_intent_id": "refund-intent-42",
  "amount_minor": 150000,
  "currency": "VND"
}
```

The server can build a canonical representation containing the operation name, target object, and fields affecting command semantics, then hash it with SHA-256. If a subsequent request reuses the key while changing `amount_minor` to `900000`, the server must reject it due to fingerprint mismatch; neither issue a new refund nor return the old result as if the two requests were equivalent.

Canonicalization requires an explicit contract:

- JSON property order does not alter meaning.
- Distinguish omitted fields from `null` values if business logic distinguishes them.
- Normalize money in currency minor units, or use an exact decimal representation with explicit rules.
- Preserve array ordering when order is significant; sort only when the contract defines a set.
- Exclude trace IDs, authentication tokens, or transport timestamps from the fingerprint.
- Include caller-requested preconditions, such as expected resource version, if they alter command semantics.
- Version the algorithm so retries across deployments still match older records accurately.

Do not include current prices, current time, or freshly queried dynamic server data in the fingerprint of the client's intent. If those values change between retries, an old request could be misinterpreted as a different request. Applied business values, such as the price locked at order creation, should be stored with transaction data for reconciliation.

Fingerprints must be computed server-side. Client-supplied hashes are not trustworthy for matching. Hashing is also not encryption: do not treat a fingerprint as strong confidentiality protection for low-entropy input domains; consider HMAC with proper key versioning if needed.

**A matching fingerprint does not make a request valid.** Amounts, order status, refund permissions, and approval requirements must still be checked in the business flow.

## 5. Choosing Storage by Guarantee Boundaries

| Storage Option | Strengths | Risks to Address | Appropriate Use |
|---|---|---|---|
| Process memory | Fast access, simple setup | Lost on restart; not shared across instances | Local optimization; never the sole source of truth for critical transactions |
| Distributed cache | Atomic primitives and TTL support | Eviction, failover, durability config, hard to transact with business DB | Acceleration layer or coordination with clearly bounded guarantees |
| Relational database | Unique constraints, transactions, linkage with business data | Lock waits, storage growth, cleanup and ops policies | Storing records in the same transaction as business mutations in that DB |
| Store with conditional writes | Ownership via put-if-absent or compare-and-set | Must understand consistency, TTL semantics, and transaction boundaries | Systems designed around these atomic primitives |

The decisive criterion is where execution ownership is determined and how tightly it can bind to the business effect.

For example, succeeding with `SET NX` in a cache and then updating a balance in a database involves two operations across two systems. If the process crashes between steps, a recovery procedure is required. Adding a TTL to the cache key does not close that gap.

## 6. Two State-Storage Models to Distinguish

### 6.1. Model A: Record and Business Logic in One Transaction

This model fits when the protected effect resides in the same database and execution is sufficiently brief:

```text
BEGIN
  Claim ownership via INSERT with unique constraint
  Validate and update business data
  Save final result in the idempotency record
COMMIT
Return response
```

If the transaction rolls back, both the claim record and business changes disappear together. If commit succeeds but the response is lost in transit, retries find the result record and replay it.

The `PROCESSING` state may exist inside the uncommitted transaction. Another request does not necessarily read this state; its insert may block waiting for the unique constraint to resolve. Thus, this model should not be described as exposing a durably committed "in-progress" record to every client.

### 6.2. Model B: Commit Acceptance, Then Process Outside That Transaction

This model commonly appears in long-running or multi-step jobs:

```text
Transaction 1: write PROCESSING and commit
Worker:        execute job
Transaction 2: write COMPLETED and result
```

If the worker crashes, the `PROCESSING` record remains. The system needs ownership tracking, leases, recovery, reconciliation, and mechanisms to prevent stale workers from writing after losing ownership.

Both models share state names yet differ fundamentally in visibility, recovery, and execution ownership. Do not mechanically apply Model B's timeout rules to Model A.

## 7. PostgreSQL Schema Example for Single-Transaction Model

The following example illustrates Model A. `record_id` is generated by the application using a suitable UUID generator; this table omits lease fields because it does not commit a separate acceptance state.

```sql
CREATE TABLE idempotency_records (
    record_id             UUID        NOT NULL UNIQUE,
    tenant_id             UUID        NOT NULL,
    subject_id            UUID        NOT NULL,
    operation             VARCHAR(100) NOT NULL,
    idempotency_key       VARCHAR(200) NOT NULL,
    fingerprint_version   SMALLINT    NOT NULL,
    request_fingerprint   BYTEA       NOT NULL,
    status                VARCHAR(20) NOT NULL,
    business_resource_id  UUID,
    response_status       SMALLINT,
    response_headers      JSONB,
    response_body         BYTEA,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at          TIMESTAMPTZ,
    expires_at            TIMESTAMPTZ,

    PRIMARY KEY (
        tenant_id, subject_id, operation, idempotency_key
    ),

    CHECK (fingerprint_version > 0),
    CHECK (octet_length(request_fingerprint) = 32),
    CHECK (status IN ('PROCESSING', 'COMPLETED')),
    CHECK (
        (status = 'PROCESSING'
            AND response_status IS NULL
            AND response_headers IS NULL
            AND response_body IS NULL
            AND completed_at IS NULL
            AND expires_at IS NULL)
        OR
        (status = 'COMPLETED'
            AND response_status IS NOT NULL
            AND response_status BETWEEN 200 AND 599
            AND response_headers IS NOT NULL
            AND response_body IS NOT NULL
            AND completed_at IS NOT NULL
            AND expires_at IS NOT NULL
            AND expires_at >= completed_at)
    )
);

CREATE INDEX idempotency_records_cleanup_idx
    ON idempotency_records (expires_at)
    WHERE status = 'COMPLETED';
```

`response_body` stores bytes so serialized payloads can be replayed; empty bodies are still represented as an empty byte array. `response_headers` holds only allowlisted replayable headers, such as `Content-Type` and `Location`.

The HTTP status range in the schema is a structural check, not a policy requiring every 200-to-599 error to be stored. The application must still decide which outcomes are persisted and which trigger rollback.

These check constraints do not force every transaction to end in `COMPLETED`. Application flow must ensure a `PROCESSING` record is never committed in Model A. If such a path exists, it is an implementation bug requiring alerting and reconciliation—never automatically "retry business logic" merely because a record is stuck.

## 8. Claiming Ownership via Unique Constraint

The dangerous pattern is check-then-write:

```text
If key does not exist:
    Execute refund
    Write key and result
```

Two requests can concurrently observe "key does not exist" and both issue refunds. Even if only one succeeds in writing the key afterward, the prior effect may have already occurred twice.

In Model A, the claim operation must occur before business mutations and within the same transaction:

```sql
INSERT INTO idempotency_records (
    record_id,
    tenant_id,
    subject_id,
    operation,
    idempotency_key,
    fingerprint_version,
    request_fingerprint,
    status
)
VALUES (
    :record_id,
    :tenant_id,
    :subject_id,
    :operation,
    :idempotency_key,
    :fingerprint_version,
    :request_fingerprint,
    'PROCESSING'
)
ON CONFLICT (
    tenant_id, subject_id, operation, idempotency_key
)
DO NOTHING
RETURNING record_id;
```

- A row returned: this transaction claimed ownership and may proceed to business checks.
- No row returned: a conflicting record already exists; read that record, compare fingerprints, and handle by state.
- Lock wait timed out: return a retryable error per contract; never skip waiting to execute the business logic.

In PostgreSQL under `READ COMMITTED`, the insert may wait for another transaction to finish. If that transaction commits, `DO NOTHING` returns no rows. Use a separate `SELECT` to read the committed record:

```sql
SELECT record_id,
       fingerprint_version,
       request_fingerprint,
       status,
       business_resource_id,
       response_status,
       response_headers,
       response_body
FROM idempotency_records
WHERE tenant_id = :tenant_id
  AND subject_id = :subject_id
  AND operation = :operation
  AND idempotency_key = :idempotency_key;
```

Do not assume a CTE combining `INSERT ... DO NOTHING` and `SELECT` in a single statement will always see the conflicting row: statement snapshots and unique-checking mechanics can invalidate that expectation. Under other isolation levels, transaction errors and snapshot rules must likewise be handled properly.

If the separate `SELECT` finds no row—for instance, due to concurrent cleanup—retry the claim flow a bounded number of times or return a retryable error. Execute only after successfully claiming ownership; "row not found" never grants execution permission on its own.

## 9. Complete Flow and Authorization Ordering

The following pseudocode illustrates transaction boundaries; it does not rely on annotations or proxy mechanics of any specific Java framework:

```java
Response handleRefund(Request request, AuthContext auth) {
    Scope scope = trustedScope(auth, "refund.create.v1");
    validateKeyAndRequestShape(request);

    // Check current permissions before revealing any stored result.
    authorizeTargetAccess(auth, request.orderId());

    return transactionRunner.runAndCommit(() -> {
        Claim claim = records.tryInsert(scope, request);

        if (!claim.acquired()) {
            StoredRecord record = records.find(scope, request.key());
            if (record == null) {
                throw new RetryableClaimFailure();
            }

            Fingerprint actual = fingerprints.compute(
                request, record.fingerprintVersion()
            );
            requireSameFingerprint(record, actual);
            authorizeReplay(auth, record);
            requireCompleted(record);
            return record.toReplayResponse();
        }

        // Inside: check approvals, refund limits, execution
        // permissions, and update data with appropriate locks/constraints.
        RefundResult refund = refunds.executeChecked(request, auth);
        Response response = serializeRefundResult(refund);
        records.markCompleted(claim.recordId(), refund.id(), response);
        return response;
    });
}
```

`runAndCommit`'s contract is to return the result to the HTTP layer only after the commit succeeds. If the commit fails or its outcome is uncertain, never emit a success response just because the callback finished building the body.

The new-claim branch must compute and save the fingerprint using the active canonicalization version. The replay branch computes the fingerprint using the stored record's version; if that version is no longer supported, handle compatibility or reject explicitly rather than assuming the requests match.

Two groups of authorization checks must be distinguished:

- **Current read authorization:** whether the caller is still permitted to view the target object and outcome. Must be checked before returning stored record data, even when key and fingerprint match.
- **New-command execution preconditions:** order not yet fully refunded, valid approval, sufficient balance, or transition-eligible state. Must be checked on the new-execution branch within proper synchronization boundaries.

Do not mechanically re-check "not yet refunded" to block replaying a successful refund: the prior success itself changed that state. At the same time, do not let idempotency bypass checking whether a caller's read permissions were revoked.

Authorization checks and data updates may require locks, version checks, or atomic conditional updates to prevent races against concurrent changes. If permission records reside in the same database and directly affect execution decisions, transaction design must account for permission-revocation races.

## 10. Result Replay and Error Policies

### 10.1. Choosing What to Store

A stored response typically includes:

- Semantically meaningful HTTP status code.
- Serialized body or a reference to an immutable result snapshot.
- An allowlisted set of replayable headers.
- Business resource identifier and timestamps needed for reconciliation.

If storing only `resource_id` and reading current state to construct the response, retries may receive different content than the initial call. That can suit a "return current resource" contract, provided it is explicitly documented. If the contract requires replaying the original outcome, store a snapshot or corresponding data version.

Never store all headers or the entire raw request verbatim. Authentication tokens, `Set-Cookie`, passwords, and payment secrets should not become replayable data. A retry's trace ID should serve observability for the current retry; linkage to the original processing attempt can be kept in dedicated tracing systems.

### 10.2. Which Errors to Persist vs. Allow Retry

| Scenario | Applicable Storage Policy |
|---|---|
| Malformed or unauthenticated request | Reject before creating a record; avoid filling storage with invalid input |
| Same key, different fingerprint | Reject as conflict; preserve original record untouched |
| Final deterministic business outcome | Store and replay per contract; can be success or a business rejection |
| Infrastructure error before Model A commit | Roll back both record and business data; retries can claim anew |
| Client disconnects after commit | Keep result; retries with same key replay |
| Uncertain whether transaction committed | Look up and reconcile; never conclude no effect occurred |
| Uncertain whether external provider executed | Keep reconciliation-pending state per design; do not issue a new command just because of a timeout |

If a business rejection is saved—such as lacking refund eligibility at processing time—the same key continues returning that outcome within the contract window. To express a new intent after conditions change, the client must use a new identifier per API rules.

Do not mechanically cache every HTTP 500 as a final outcome. Conversely, do not delete records on every error and re-run if an external effect may have occurred. Decisions must be grounded in commit state and actual effects, not HTTP status codes alone.

## 11. When Payment Services, Queues, or Long-Running Workers Are Involved

A database transaction does not span an HTTP request to a payment provider. Holding a transaction open during an external call both prolongs lock contention and fails to create an atomic commit across two systems.

A common design is:

1. In the same transaction, write the business intent, the appropriate idempotency record, and an outbox event.
2. Commit the acceptance result, e.g., a `202` response containing `operation_id`.
3. A worker sends the outbound command using a stable business identifier as the receiver's deduplication key, if supported.
4. Persist outcomes and reconcile when responses are lost or states are indeterminate.

The outbox closes the gap between internal data commits and message publishing. It does not automatically prevent duplicate external effects; the consumer or provider still needs corresponding deduplication. Where that support is missing, the system requires reconciliation workflows and strict limits on automatic retries.

In an asynchronous model, the ingress request's idempotency record may always replay the initial `202` response. Actual processing progress lives on the separate `operation_id` resource. If the API chooses to return the latest status on retry, that is a different contract and must be documented consistently.

### 11.1. Leases Do Not Prove an Old Task Has Stopped

In Model B, worker A may pause longer than its lease. Worker B claims the job, and then A resumes. Both may attempt to produce the effect.

When updating outcomes, include ownership conditions such as:

```sql
UPDATE idempotency_records
SET status = 'COMPLETED',
    response_status = :response_status,
    response_headers = :response_headers,
    response_body = :response_body,
    completed_at = :completed_at,
    expires_at = :expires_at
WHERE record_id = :record_id
  AND status = 'PROCESSING'
  AND owner_token = :owner_token
  AND generation = :generation;
```

This SQL belongs to Model B, requiring a separate schema with `owner_token` and `generation`; do not run it directly against the Model A schema above. Always check the affected row count rather than assuming an error-free `UPDATE` succeeded.

The condition above only stops a stale worker from writing the result into the idempotency record. To prevent the stale worker from creating business effects, the effect target must also enforce execution generation checks, business locks/constraints, or deduplication identifiers. Fencing only works if the component receiving the mutation actually checks the token; a `generation` number in the idempotency store alone does not protect an external API that does not understand it.

`record_id` also prevents deleting an old record, creating a new record with the same key, and having a stale worker mistakenly update the new generation. Never update solely by key when ownership can change across recreations.

## 12. Record Retention and Cleanup

TTL is a business and operational decision. It defines how long the system recognizes an old request, not merely how long a response is cached.

Retention should account for:

- Maximum retry window published to clients.
- How long queues may retain or redeliver messages.
- Incident recovery time and reconciliation delays.
- Downstream service deduplication windows.
- Audit requirements and sensitive data minimization.

If a client retries after a record is deleted, the same key may be processed as a new request. Increasing TTL only extends the protection window; long-lived rules such as "an intent can only be refunded once" must still be enforced in business data.

A policy may purge sensitive response bodies earlier while keeping minimal markers—scope, key or appropriate digest, fingerprint, and business identifier—for longer. When the body is no longer available to replay, the API must define clear behavior, such as returning a link to an authorized resource or rejecting key reuse. Never automatically re-run the command just because the body was purged.

### 12.1. Safe Cleanup Conditions

- Delete only terminal records that have reached expiration and are no longer needed for reconciliation or mandatory retention.
- Never treat an expired `PROCESSING` record as proof of no business effect.
- Clean up in bounded batches using appropriate indexes and monitor latency.
- Coordinate with claim/read flows to handle records deleted between statements.
- Never extend expiration indefinitely solely because someone keeps retrying, unless intentionally designed with strict bounds.

Stores with automatic TTLs may purge lazily. Conversely, caches may evict entries early under memory pressure. Understand the guarantees of the chosen store; do not treat an `expires_at` column as a guarantee of exact retention or timely deletion.

When partitioning data, verify that unique constraints still span the entire protected key scope. Partitioning a table by day with per-partition uniqueness can allow the same key to appear on two different days if global uniqueness is not preserved.

## 13. Protecting the Record Store from Abuse

### 13.1. Data Isolation and Replay Authorization

Every read, write, and cleanup path tied to a request must enforce the designed scope. A query with only `WHERE idempotency_key = ?` can mistakenly return another tenant's response even when keys look random.

A key is client-controlled input, not a password or capability granting data access. There is no "whoever knows the key may view the response" rule. Even when using row-level security, ensure the tenant context is properly set and background jobs operate with appropriate privileges.

### 13.2. Preventing Resource Exhaustion

An attacker can send numerous new keys or flood a single key concurrently to exhaust storage and lock-wait connections. Controls belong directly in the request path:

- Cap key length, stored request size, and stored response size.
- Authenticate and validate input before allocating durable records.
- Enforce rate limits and quotas per tenant, subject, and operation type.
- Bound lock-wait timeouts and concurrent request counts.
- Return backoff-guided retry responses while in progress instead of holding connections indefinitely.
- Never let clients control TTL, status, owner tokens, or the tenant ID used in the store.

For large responses, use a reference to an access-controlled immutable storage object. Ensure durability, write ordering, retention, and read authorization across both stores; never store a public URL and assume the data is protected.

### 13.3. Observability Without Leaking Secrets

Do not log full request bodies, tokens, or raw keys by default. To correlate retries, log internal record IDs or keyed digests depending on sensitivity. Never use keys or user IDs as unbounded metric labels.

Encryption, service access controls, and backups for the idempotency store must match the sensitivity of the transaction data it mirrors. A refund response can contain sensitive details even if the record is referred to as a "cache".

## 14. Failover, Multi-Region, and Data Recovery

Do not read from a lagging replica to decide "key does not exist, proceed to execute". Claim decisions must go through atomic writes with sufficiently strong consistency for the key scope. A cache miss or replica miss only indicates that layer lacks the record.

In active-active multi-region systems, locally scoped unique constraints may not prevent two regions from concurrently executing. Require a single write authority per scope, cross-region uniqueness primitives, or safe routing of the same identity to one decision domain with safe failover.

Backups and restores can also lose records newer than the recovery point. If idempotency data and business data are restored to different timestamps, one side may show completion while the other lacks the corresponding transaction. Even with consistent database recovery, effects at external providers may still exist past the restore point.

Recovery workflows must reconcile using stable business identifiers before permitting retries of indeterminate operations. When the claim store is unavailable and no designed fallback exists, critical operations should return a retryable error; never bypass idempotency and continue mutating state.

## 15. Failure Scenarios and Required Outcomes

| Scenario | Risk | Required Storage Behavior |
|---|---|---|
| Two requests with same scope, key, and content arrive concurrently | Double execution | Only one transaction claims ownership; the other replays or receives a retry notice |
| Same scope and key, changed amount | Using key to mask a new command | Fingerprint mismatch rejected; original record untouched |
| Two tenants use the same key | Collision or data leak | Records isolated by scope; permissions checked independently |
| Commit succeeds but response is lost | Client re-runs transaction | Retry receives the stored result |
| Process crashes before commit in Model A | Record and business state diverge | Transaction rolls back both; next attempt runs only after claiming anew |
| Stale worker resumes after lease expiration | Two workers produce effects | Ownership check combined with deduplication at the effect boundary |
| Idempotency store temporarily unreachable | Executing without ownership certainty | Return retryable error; do not skip the claim step |
| Key deleted, then client resends | Duplicate effect after TTL | Explicit expiration contract and long-lived business constraints still hold |
| Caller loses permissions after first call | Replaying data no longer authorized | Verify current permissions before replay |
| Deployment changes fingerprint algorithm | Valid retry treated as different request | Version fingerprints and match using the stored record's version |

These scenarios must be tested across truly independent connections or workers, not merely by invoking a method sequentially twice.

## 16. Testing and Operations

### 16.1. Testing Atomicity and Recovery

Create a valid refund intent, then send multiple requests with the same scope, key, and fingerprint over separate connections. Assert that the committed business transaction count is one—do not check only that the idempotency record count is one.

Inject faults or breakpoints at critical points:

1. After claiming insert, before business update.
2. After business update, before saving response.
3. After saving response, before commit.
4. After commit, before client receives response.

In Model A, the first three cases must roll back if aborted before commit; the last case must replay the result. For Model B and external effects, write dedicated scenarios for lost leases, stale worker resumption, and indeterminate provider states.

### 16.2. Testing Security Boundaries

Vary tenant, subject, target object, amount, and currency while keeping the key constant. Outcomes must match the published scope and fingerprint rules without leaking other requests' responses.

Revoke permissions and retry; submit a new key for the same business intent; retry after TTL. These cases verify that object-level authorization and business invariants continue holding when request-layer deduplication alone cannot block them.

### 16.3. Useful Metrics

Track counts of new claims, replays, fingerprint conflicts, lock-wait timeouts, commit errors, and overly long-running records. Combine with store size, cleanup latency, and counts awaiting reconciliation.

High replay rates may indicate flaky networks or overly aggressive client retries. Spikes in fingerprint conflicts may reflect client key-reuse bugs or abuse. Metrics should aid root-cause analysis; do not automatically label every retry an attack.

## 17. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing keys only in RAM | Retries hitting another instance or after restart may re-execute | Use a shared claim store with appropriate durability |
| Checking existence before inserting | Race condition permits double execution | Use unique constraints or conditional writes to claim |
| Writing record in a separate transaction then updating business data without recovery | Records can get stuck or fail to reflect effects | Use a unified transaction or design full worker and reconciliation flows |
| `UPSERT` overwriting fingerprint on key conflict | New request alters the old request's identity | Keep initial identity immutable; reject mismatches |
| Saving success response before business commit | Replays a non-existent success | Commit record and business data within the same guarantee boundary |
| Deleting records on every error to enable retry | Out-of-database effects may repeat | Distinguish confirmed rollbacks from indeterminate states |
| Using keys instead of authorization checks | Anyone knowing a key reads unauthorized results | Verify current permissions and trusted scope |
| Treating TTL or lease expiration as unexecuted | Old effects get repeated | Reconcile and protect via durable business identifiers |
| Testing only two sequential calls | Misses races and commit-boundary bugs | Test concurrency and faults at transaction boundaries |

## 18. Self-Check Questions

1. If a process crashes after modifying business data but before saving the response, do both changes roll back together?
2. Does the unique constraint cover the exact tenant, subject, and operation requiring protection?
3. If another user submits the same business intent with a new key, does a business constraint block it when required?
4. Do retries across a deployment match using the right fingerprint version?
5. Does the stored response contain data the current caller is no longer authorized to view?
6. When the store is unavailable, cleanup runs concurrently, or commit status is unknown, can the flow accidentally grant execution ownership?
7. When effects occur outside the database, which component actually blocks duplicate effects and which component handles reconciliation?
8. After records expire or data is restored from backups, which business invariants continue protecting the system?

Designing idempotency record storage must start from the business effect requiring protection, then choose the corresponding key scope, claim mechanism, and commit boundary. A record only delivers security value when its creation, mutation, and expiration are bound to concrete guarantees over authorization, state, and business data.
