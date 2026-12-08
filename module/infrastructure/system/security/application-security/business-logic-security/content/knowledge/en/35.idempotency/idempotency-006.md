# Idempotency Collision

## 1. What Is an Idempotency Collision?

In the **Idempotency** chapter of the business logic security module, an idempotency key represents a single operation intent. Clients retain the same key when retrying due to timeouts, dropped connections, or missing responses. The server recognizes the retry to avoid executing the effect again.

An **idempotency collision** occurs when two requests with different intents or payloads map onto the same identifier used by the system for deduplication. If the server fails to detect the discrepancy, it may return the wrong result, block a valid operation, leak data, or execute an additional effect violating business rules.

Example:

```text
Request A: key=K, transfer 100000 VND to account X
Request B: key=K, transfer 100000 VND to account Y
```

If both requests share the same key scope, B is not a valid retry of A. Comparing only the key and amount would miss that the destination account changed.

This lesson helps you:

- Distinguish valid retries, key collisions, data-mapping collisions, and hash collisions.
- Detect same-key, different-content submissions without producing a new effect.
- Design data constraints and concurrency handling that never overwrite the original record.
- Analyze buggy-client scenarios and deliberate key-hijacking / payload-swapping attempts.
- Test using intentional collision cases rather than waiting for accidental collisions.

## 2. Minimal Model for Analyzing Collisions

Systems typically rely on three concepts:

```text
scope       = boundary within which a key must be unique
record_id   = (scope, idempotency_key)
fingerprint = digest of the semantically meaningful command content
```

Example used throughout this lesson:

```text
scope = (tenant_id, account_id, operation_code)

operation_code = transfer.create:v1

fingerprint = H(
    from_account_id,
    to_account_id,
    amount_minor,
    currency,
    transfer_intent_id
)
```

Values in `scope` are derived from authenticated and authorized context. The operation code is assigned server-side. Resource IDs and fields affecting the transfer are bound into the fingerprint.

Suppose reusing the same key across two different accounts represents two independent namespaces. The expected behavior is:

| Scope | Key | Content | Meaning |
| --- | --- | --- | --- |
| Same | Same | Same | Valid retry candidate; handle according to record state |
| Same | Same | Different | Content conflict; must not execute the new request |
| Different | Same | Any | Two independent identities per scope contract |
| Same | Different | Same business effect | Two distinct keys; business invariants must still be checked |

Seeing two requests share string `K` is not enough to conclude an error occurred. You must determine whether they share the same scope and the same business semantics.

Conversely, two payloads differing at the raw JSON string level can represent the same command. Property order or whitespace does not necessarily alter meaning.

## 3. Types of Collisions to Distinguish

### 3.1. Key Collision from Client Reuse

Two different intents reuse the same key within the same scope:

```text
K + refund(payment_17, 50000)
K + refund(payment_23, 50000)
```

Common causes:

- Hardcoding a constant such as `payment-request` for all operations.
- Generating a key outside a loop and reusing it across multiple orders.
- Storing a key in a variable shared across concurrent threads.
- Copying a sample request and forgetting to rotate the key.
- Using a low-resolution timestamp across a multi-worker system.
- Replaying a queued job while accidentally attaching another job's key.

This case requires no flaw in the hash algorithm. Reusing the key alone suffices to trigger a conflict.

### 3.2. Namespace Collision from Missing Scope

Tenant A and tenant B happen to use the same key. The contract permits this, yet the server queries solely by key:

```sql
-- Missing scope dimensions; may retrieve the wrong record.
SELECT *
FROM idempotency_record
WHERE idempotency_key = :key;
```

This is an identity flaw: the system collapsed namespaces that were supposed to stay isolated. Longer random keys cannot fix missing authorization or tenant isolation.

### 3.3. Collisions from Concatenation, Truncation, or Normalization

If dimensions are concatenated into one string without unambiguous delimiters:

```text
encode("ab", "c") = "abc"
encode("a", "bc") = "abc"
```

Two distinct tuples collapse into the same input. Hashing `abc` with SHA-256 does not fix this bug: the pre-hash inputs are already identical.

Similar sources of collision:

- Keeping only the first 8 characters of a key as a cache key.
- Lowercasing keys when the contract specifies case sensitivity.
- Trimming whitespace or decoding characters inconsistently across layers.
- Storing in types or collations that treat distinct strings as equal.
- Applying numeric parsing so `00017` and `17` merge despite being distinct IDs.
- Joining `tenant:key` without escaping colons inside components.

Prefer separate columns and composite unique constraints. If building a composite string for a cache or downstream system, use an explicit, versioned, unambiguous encoding.

### 3.4. Fingerprint Collision

Two different commands producing the same fingerprint can stem from two distinct issues:

1. **Flawed input design:** omitted fields, over-normalization, or ambiguous encoding failing to separate commands.
2. **Hash function collision:** two differently encoded inputs yielding the same digest.

In business applications, omitting the destination account or resource ID is far more realistic than finding a collision in a proper cryptographic hash function. Still, never use weak checksums or a language's `hashCode()` as a security fingerprint.

Comparing digests alone cannot distinguish two commands that genuinely share a digest. Reduce risk by using a strong cryptographic hash and, where higher assurance is needed, comparing persisted business fields or a protected canonical command representation.

### 3.5. Concurrent Contention Is Not Automatically a Content Collision

Two identical requests arriving concurrently do not represent two different intents. This is contention over claiming execution ownership for one record.

```text
Request A: (scope=S, key=K, fingerprint=F)
Request B: (scope=S, key=K, fingerprint=F)
```

The server must permit at most one effect execution and route the other request to the outcome or in-progress status. A unique constraint violation here is an arbitration signal, not proof that the client misused a key.

If the fingerprints differ, concurrent contention is simultaneously a content conflict. Inspect the winning record before classifying the losing request as a retry or a collision.

## 4. Key Collision Probability and Limits of Random Keys

For independent, uniformly random keys over a `b`-bit space, the probability of at least one colliding pair among `n` keys is approximately:

```text
p ≈ 1 - exp(-n(n - 1) / (2 × 2^b))

When p is very small:
p ≈ n(n - 1) / 2^(b + 1)
```

`n` is the number of keys that must remain distinct within the same namespace and relevant window—not necessarily total requests across all tenants. Intentional retries reusing a key do not count as new random keys in this calculation.

Example with roughly one billion independently generated keys in one namespace:

| Random Bits | Approximate Collision Probability |
| --- | --- |
| 64 bits | Around 2.7% |
| 122 bits | Around 9.4 × 10^-20 |
| 128 bits | Around 1.5 × 10^-21 |

UUID version 4 allocates 122 random bits; the figures above assume the generator provides genuine cryptographic randomness. Reusing seeds, using weak PRNGs, or truncating keys invalidates these assumptions.

Crucially for business security: low accidental collision probability does not prevent a caller from **deliberately resending a known key with a different payload**. Fingerprint verification, authorization, and unique constraints remain mandatory.

In a Java client, one way to generate a new key for a new intent is:

```java
import java.util.UUID;

String idempotencyKey = UUID.randomUUID().toString();
```

The key must be persisted alongside the durable command or job if the client must retry after process restarts. Generating a fresh UUID on every send attempt only avoids key collisions while destroying the ability to recognize retries of the same intent.

## 5. Fingerprints Must Capture Full Business Semantics

Suppose a transfer command has the structure:

```json
{
  "fromAccountId": "acc-17",
  "toAccountId": "acc-23",
  "amountMinor": 100000,
  "currency": "VND",
  "transferIntentId": "intent-801"
}
```

A fingerprint hashing only `amountMinor` and `currency` treats transfers to `acc-23` and `acc-99` as identical. This is a lossy-input collision regardless of using SHA-256 or another strong hash.

### 5.1. Fields Usually Required

| Field Group | Reason to Bind |
| --- | --- |
| Target resource or intent | Distinguishes two orders, payment attempts, refund requests, or workflows |
| Amount, currency, quantity | Changes magnitude of the effect |
| Source account, destination account, beneficiary | Changes the parties affected or credited |
| Product choice, method, policy | Can alter price, permissions, or outcomes |
| Expected resource version | Can alter state-transition preconditions |
| Parameters affecting the committed outcome | Avoids returning an outcome from an incompatible command |

Exclude access tokens, trace IDs, or transport-only timestamps from the fingerprint. These fields can change across valid retries.

Server-determined data such as approved prices or current permissions do not become valid merely by appearing in the fingerprint. The first execution must still validate them against authoritative sources. Finalized outcomes are stored for replay; retries must never trigger recomputation and a second execution.

### 5.2. Canonicalize Accurately Without Over-Normalizing

These two JSON objects can represent the same command:

```json
{"amountMinor":100000,"currency":"VND"}
```

```json
{"currency":"VND", "amountMinor":100000}
```

Hashing the raw body produces different fingerprints. A better approach is:

1. Parse and validate the request structure against a defined schema.
2. Construct a strongly typed command.
3. Apply default values consistently per the contract.
4. Serialize selected fields using deterministic, unambiguous rules.
5. Hash that representation and store the fingerprint version.

Specify whether `null` differs from an omitted field, whether lists are ordered, currency units, and per-field case sensitivity. For JSON with duplicate property names, reject or ensure the entire pipeline applies one consistent policy so the fingerprinter and executor never interpret different values.

Do not lowercase the entire payload or sort every list just to simplify comparison. If approver order or fund-allocation order is meaningful, such transformations can conflate two distinct commands.

### 5.3. Evolving Fingerprint Versions Across Deployments

Suppose an older record was created with `fingerprint_version=1`, while a newly deployed release uses version 2. Computing a v2 hash and comparing against a v1 hash can raise false collisions on valid retries.

When encountering an older record:

- Read the stored fingerprint version.
- Interpret the command and compute the fingerprint using rules compatible with that version.
- If safe comparison is impossible, return a controlled status or route to lookup/reconciliation; never treat it as permission to execute a new effect.

If v1 omitted a critical field, keeping v1 solely for compatibility does not fix the vulnerability. Cross-check the fields persisted on the command or business record. When insufficient data exists to distinguish them, fail conservatively rather than asserting two requests are identical.

## 6. Collision Handling Contract

Within the same scope and key, the core rule is:

> Once a record binds a key to a command, a request with different content must never alter that record's command, outcome, or ownership.

An illustrative API contract:

| Record State | New Request Fingerprint | Behavior |
| --- | --- | --- |
| Does not exist | N/A | Atomically claim ownership and create record |
| `COMPLETED` | Same | Check current permissions and replay outcome |
| `COMPLETED` | Different | Return conflict error; do not execute |
| `PROCESSING` | Same | Return in-progress status or wait within bounds per contract |
| `PROCESSING` | Different | Return conflict error; do not overwrite active work |
| `REJECTED` | Same | Return stored decision if API contract retains rejections |
| `REJECTED` | Different | Return conflict error; do not turn old record into new command |
| `UNKNOWN` | Same | Look up, reconcile outcome; do not blindly execute |
| `UNKNOWN` | Different | Reject mismatched content and continue reconciliation |

Example error for a caller authorized to access the scope:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "IDEMPOTENCY_PAYLOAD_MISMATCH",
  "message": "The key has already been used for a different request.",
  "requestId": "req-802"
}
```

`409 Conflict` is the contract choice in this example. Publish explicit error codes so clients distinguish mismatches from timeouts or in-progress states.

Never disclose the original payload, original hash, original destination account, or other tenants' data in error responses. Unauthorized callers must receive responses matching the API's authorization policy, preventing collisions from acting as an oracle to probe transaction existence.

Clients may generate a new key for a new user-confirmed intent. The server must not swap keys automatically and execute upon detecting a mismatch: doing so turns a blocked error into a fresh effect.

## 7. Storage Constraints to Prevent Overwriting the Original Record

Illustrative PostgreSQL schema:

```sql
CREATE TABLE idempotency_record (
    tenant_id             uuid        NOT NULL,
    account_id            uuid        NOT NULL,
    operation_code        varchar(100) NOT NULL,
    idempotency_key        varchar(200) COLLATE "C" NOT NULL,
    fingerprint_version   smallint    NOT NULL,
    request_fingerprint   bytea       NOT NULL,
    state                 varchar(20) NOT NULL,
    result_id             uuid,
    created_at            timestamptz NOT NULL DEFAULT now(),
    expires_at            timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,
        account_id,
        operation_code,
        idempotency_key
    ),
    CHECK (octet_length(request_fingerprint) = 32),
    CHECK (state IN ('PROCESSING', 'COMPLETED', 'REJECTED', 'UNKNOWN')),
    CHECK (expires_at > created_at)
);
```

This example assumes a 32-byte SHA-256 fingerprint and API-enforced character set and length rules for keys. Scope columns must not be arbitrarily nullable. String comparison rules must remain consistent with the contract across databases, caches, and applications.

`result_id` points to the durable outcome; systems may additionally store a response snapshot or minimal replay data. This schema does not depict full authorization, encryption, lease handling, or external orchestration mechanisms.

### 7.1. Never Include the Fingerprint in the Unique Key

The following design allows the same key to serve multiple commands:

```text
UNIQUE(scope, idempotency_key, request_fingerprint)
```

When the payload changes, the fingerprint changes and the database inserts a second row. The system loses the ability to detect "same key, different content".

The unique constraint belongs on `(scope, key)`. The fingerprint is a comparison attribute checked after locating the record, not a dimension for avoiding conflicts.

### 7.2. Never Update the Command on Conflict

Dangerous pattern:

```sql
-- Wrong for a contract binding a key to an immutable command.
INSERT INTO idempotency_record (...)
VALUES (...)
ON CONFLICT (...)
DO UPDATE SET request_fingerprint = EXCLUDED.request_fingerprint;
```

A new request could overwrite the fingerprint of an in-flight or completed request, relabeling outcome A as belonging to command B.

On conflict, read the existing record and classify by fingerprint, state, and permissions. Only valid state transitions of the same job may update the record.

## 8. Arbitrating Competing Requests

### 8.1. Claiming Ownership Atomically

```sql
INSERT INTO idempotency_record (
    tenant_id, account_id, operation_code, idempotency_key,
    fingerprint_version, request_fingerprint,
    state, expires_at
) VALUES (
    :tenantId, :accountId, :operationCode, :key,
    :fingerprintVersion, :fingerprint,
    'PROCESSING', :expiresAt
)
ON CONFLICT (
    tenant_id, account_id, operation_code, idempotency_key
) DO NOTHING
RETURNING tenant_id;
```

If a row is inserted, the current transaction may proceed to check invariants and execute the command. If no row is inserted, do not execute; read the record by full scope and classify.

Never rely on "SELECT not found then INSERT" as the sole deduplication mechanism. Two requests can both observe no existing record.

In PostgreSQL under `READ COMMITTED`, once the conflicting insert finishes, a subsequent `SELECT` reads the committed record. Handle timeouts, serialization errors under stricter isolation levels, and missing rows caused by concurrent cleanup. Do not assume a single complex CTE always observes a competing transaction's row in the same snapshot.

### 8.2. Sequence Diagram: Two Different Commands Sharing One Key

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Application
    participant D as Database
    A->>S: Scope S, key K, command A
    B->>S: Scope S, key K, command B
    S->>D: INSERT record with fingerprint A
    S->>D: INSERT same identity with fingerprint B
    Note over S,D: Unique constraint arbitrates record ownership
    S->>D: Write effect A and result in transaction
    S->>D: COMMIT
    D-->>S: Other insert creates no record
    S->>D: Read record by scope and key
    Note over S: Fingerprint B differs from fingerprint A
    S-->>B: Reject mismatch, do not execute B
    S-->>A: Return committed result
```

The diagram assumes A wins the record and effects stay in the same database. Network arrival order does not guarantee who wins. If transaction A rolls back completely before durable effects occur, another request may claim ownership per system workflow.

### 8.3. Safe Classification Pseudocode

```text
handle(request, authenticatedContext):
    command = parseAndValidateCommand(request)
    scope = deriveScopeFromAuthorizedContext(authenticatedContext)
    key = validateKey(request)
    authorizeCommandTarget(authenticatedContext, command)

    begin transaction
        inserted = insertIfAbsent(
            scope,
            key,
            currentFingerprintVersion,
            fingerprint(command, currentFingerprintVersion)
        )

        if not inserted:
            record = loadByFullScopeAndKey(scope, key)
            candidate = fingerprint(command, record.fingerprintVersion)

            if candidate != record.requestFingerprint:
                return mismatchWithoutChangingRecord

            if additionalExactComparisonRequired:
                comparePersistedBusinessFieldsOrCanonicalCommand()

            authorizeResultAccess(authenticatedContext, record)
            return responseForExistingState(record)

        lockOrConditionallyUpdateBusinessResource()
        recheckMutableAuthorizationAndBusinessInvariants()
        executeLocalBusinessChange()
        persistBusinessResultAndMarkCompleted()
    commit transaction

    return committedResult
```

This is pseudocode, not production-ready code. Implementations must close transactions cleanly across all branches and handle deleted records, unsupported fingerprint versions, and database errors.

For purely database-backed effects, keeping business mutations and idempotency results inside one transaction closes the "debited but result unsaved" gap. Unique constraints resolve same-key contention; row locks or conditional updates on business resources resolve contention across **different keys**.

If separating record creation and execution into two transactions for long-running jobs, `PROCESSING` needs job-ownership recovery. A collision is never justification to overwrite an in-flight command.

## 9. Authorization and Invariants During Collisions

### 9.1. A Key Is Not Access Permission

A caller knowing another transaction's key is not entitled to read its response. Prior to querying and returning records, require an authenticated context, an authorized scope, and permission on the target object or outcome.

If a caller swaps tenant or account in the request body, the server must never use that value as scope without verifying representation rights. If a caller loses permissions after the first call, retries must not automatically leak sensitive data solely because the fingerprint matches.

Current read authorization differs from new-execution preconditions. A completed transaction can be replayed to an authorized reader even when resource state no longer permits creating new transactions.

### 9.2. Rotating Keys Still Must Not Violate Business Rules

```text
K1 + refund_request R -> succeeds
K2 + refund_request R -> must not refund again
```

An attacker needs no collision if they can swap keys freely. Enforce invariants such as:

- One refund request produces at most one successful refund effect.
- Total refunded and reserved-for-refund amounts do not exceed the permitted cap.
- A finalized approval decision cannot be re-applied through an alternate path.
- A payment attempt cannot be captured twice.
- Balances and limits are verified using appropriate atomic updates.

An illustrative model for single-success operations:

```text
Business identity: refund_request_id
Constraint: one successful refund transaction per refund_request_id
State machine: REQUESTED -> PROCESSING -> COMPLETED
```

Exact constraints depend on the domain model: unique constraints, conditional state transitions, row locks, or ledger checks. Never overgeneralize to "one refund per payment" if partial refunds are allowed multiple times.

## 10. Collisions Across Caches, Downstream Services, and Multi-Region Setups

### 10.1. Caches Must Preserve Exact Namespace Semantics

Suppose the database scopes by `(tenant, account, operation, key)` while Redis uses only `idem:key`. Two valid requests from two tenants can collide on the same cache entry before reaching the database.

Cache keys must represent the exact full identity used by the database. Never truncate or arbitrarily normalize them. If hashing the identity for a cache key, retain sufficient digest length and verify original identity before returning sensitive outcomes.

A cache miss never proves an operation never happened. After cache expiration or restart, query the authoritative data source. An expired temporary lock in Redis also never proves a prior worker produced no effect.

### 10.2. Provider Namespaces May Differ from Internal Namespaces

Two tenants both use key `K`, yet all outbound calls route through a single external payment account. Forwarding raw `K` to the provider causes two internal intents to collide in a shared downstream namespace.

Derive a stable downstream key from the internal intent identity:

```text
downstream key = stableMapping(
    provider_account_id,
    operation,
    internal_intent_id
)
```

The mapping must be unambiguous, satisfy length and character limits, and remain stable across retries. If using hashing or HMAC, manage versions and secret keys properly and never alter outputs for in-flight intents. Another option is generating a random downstream key once and persisting it alongside the intent.

If the provider returns a mismatch error for a downstream key, never generate a new key and resend blindly. Verify the mapping, submitted payload, and transaction status first. Rotating keys can cause an indeterminate operation to execute a second time.

### 10.3. Multiple Regions and Replication Lag

If regions independently accept the same `(scope, key)` and replicate asynchronously, both regions can execute before detecting duplicates.

Conflict resolution like "last write wins" only picks which record survives synchronization; it cannot undo a debit or shipment that already occurred in the other region.

Require a single write authority per scope, cross-region uniqueness coordination, or a business guardrail at the final effect store. Adding `region_id` to the scope merely splits requests into separate namespaces and can defeat system-wide deduplication.

## 11. Common Attack Scenarios and Mishandling

### 11.1. Swapping Payload Under a Succeeded Key

```text
1. Create a 100000 order using K.
2. Resend K with a modified quantity or recipient.
3. Observe whether the server returns success as if the new payload applied.
```

If the server replays solely by key, the client receives a result unrelated to the new intent. If it overwrites the payload and executes, an extra effect occurs. Proper handling detects the mismatch and leaves the original record intact.

### 11.2. Pre-Claiming Predictable Keys

In a shared merchant namespace, a limited-privilege caller could guess the sequential key another job is about to use and send a command first.

A unique constraint only guarantees one record wins, not that the winning record represents the intended user's valid intent. Enforce resource-level permissions, use unpredictable keys where appropriate, and bind effects to server-managed intents.

Do not mechanically split scope per caller if the same intent may travel through multiple callers. That reduces collisions at the cost of enabling duplicate execution across namespaces. Scope choices must align with invariants.

### 11.3. Mutating Payload to Bypass In-Progress States

A client receiving `PROCESSING` tries bumping an unrelated field or changing the amount to force execution. With the same key, the server must classify it as a mismatch rather than treating the new payload as replacement work.

Never include the fingerprint in the unique key and never delete an active record upon receiving mismatched content.

### 11.4. Collisions in Pre-Processing Layers

Suppose the gateway lowercases keys, the application preserves case, and the database uses a different collation. One layer might falsely replay while another creates a separate record.

Enforce one consistent key-representation contract from gateway to storage. Accept only specified formats instead of silently mutating keys to "fix" malformed input.

### 11.5. Deleting Records on Mismatch

A dangerous bug fix deletes the old record so the new request can run:

```text
If hash differs -> delete K's record -> retry insert and execute
```

If the old effect finished or is running, deleting simply destroys deduplication evidence. Collisions must be treated as conflicts requiring resolution, never as signals to reset a namespace.

## 12. Retention Expiration and Ambiguity of Old Keys

```text
t0: key K is used for command A and completes
t1: K's record is purged per retention
t2: K reappears with command B or a late retry of A
```

At `t2`, without records or markers, the system may not know K was used. This is a time bound on collision and retry detection, not grounds to claim the operation never occurred.

Contracts must specify:

- Retention window for `(scope, key) -> command/result` mappings.
- How clients handle expired retries and query past results.
- Behavior for expired records not yet purged.
- How invariants stay protected after response caches or idempotency records are purged.

Never release locks on `PROCESSING` or `UNKNOWN` merely due to expiration. Lease expiration does not prove no effect happened. For external services, reconcile using durable intent IDs or provider references.

If retaining minimal tombstones to recognize used keys after purging responses, define what data stays, its scope, and its lifetime. Tombstones lacking full replay data can still block ambiguous requests even if they cannot reconstruct deleted responses.

## 13. Investigating Collisions in Production

When a mismatch alert fires, never run extra effects just to "retry safely". An investigation workflow can follow:

1. **Locate the record in the right scope.** Use internal record IDs and proper authorization, avoiding global key lookups that could expose other tenants' data.
2. **Inspect durable state.** Distinguish unexecuted, completed, in-progress, and indeterminate outcomes.
3. **Compare inputs under access control.** Identify differing fields, fingerprint version, and canonicalization steps; access only necessary data.
4. **Trace key generation history.** Look for loop bugs, shared variables, queue replays, or shared PRNG seeds.
5. **Audit mappings across layers.** Verify gateway, cache, database, and downstream keys if applicable.
6. **Reconcile business effects.** Inspect the ledger, state machine, or provider rather than trusting HTTP responses alone.
7. **Select recovery action.** Replay, continue reconciliation, reject, or authorize a new intent; record an audit trail for the decision.

If it is unknown whether A took effect, sending B under another key does not resolve that uncertainty. Execute a new intent only with sound business justification and required constraints.

## 14. Collision Test Matrix

Assuming scope `(tenant, account, operation)` with resource ID in the fingerprint:

| Test Case | Expected Result |
| --- | --- |
| Same scope, key, and command after completion | Replay, only one effect |
| Same key; JSON property order changed | No mismatch if command semantics unchanged |
| Same key; amount changed | Mismatch; original record untouched |
| Same key; recipient changed while amount kept same | Mismatch; no transfer to new recipient |
| Same key; resource or intent ID changed | Mismatch per example contract |
| Same key; trace ID or access token changed, same subject and command | Retry still recognized if caller remains authorized |
| Same key string across two valid tenants | Two independent records; no data leakage |
| Same key string across two valid accounts | Two independent namespaces per contract |
| Same key; caller supplies unauthorized tenant | Rejected before unauthorized record access or creation |
| Two concurrent requests with same key and command | One effect; other request replays or gets in-progress status |
| Two concurrent requests with same key, different commands | Only one command wins ownership; other never overwrites |
| `PROCESSING` or `UNKNOWN` followed by different payload | Mismatch; original work not deleted or replaced |
| Database collation and cache handling `ABC`/`abc` | Behavior consistent with chosen case-sensitive contract |
| Two tuples potentially ambiguous when concatenated | Distinct cache or downstream keys after proper encoding |
| Intentionally truncated fingerprint in test environment | Demonstrates risk; production never uses arbitrarily truncated digests |
| Two commands mocked to yield identical digests | Caught if exact comparison is enabled; otherwise document design bound |
| v1 record retried through v2 deployment | Compatible comparison; no re-execution due to version upgrade |
| v1 omitted a critical field | Cross-checks persisted data or fails conservatively; no blind replay |
| Two distinct keys for a single-execution effect | Invariant blocks second effect |
| Commit succeeded, HTTP response lost | Retry finds stored result; no new transaction |
| Downstream returns mismatch or timeout | Reconciles; never invents a new key to re-execute |
| Same record hits two regions concurrently | No duplicate effects if global uniqueness is promised |
| Retry or key reuse after retention | Matches time contract; durable invariants remain intact |

In concurrency tests, synchronize requests so they genuinely contend at record creation. Assert durable effect counts, provider call counts, and immutability of the original command—not just HTTP status codes.

You do not need an actual SHA-256 collision to test hash-collision edge paths. Swap the fingerprinter with a test double returning identical digests for two commands to verify whether exact comparison (if designed) catches it. Keep test doubles strictly in test environments.

## 15. Collision Observability and Design Criteria

Signals to monitor:

- Valid replay count versus payload mismatch count by operation.
- Mismatch spikes following a new client release or backend deployment.
- Multiple mismatched payloads targeting a single active record.
- Prolonged `UNKNOWN` records or downstream key-mapping failures.
- Invariant rejections blocking duplicate effects across distinct keys.
- Record creation rates and per-subject quotas to spot key flooding.

Never use raw idempotency keys as metric labels due to unbounded cardinality. Correlate logs via record IDs or protected references; avoid logging tokens, full transfer payloads, or sensitive response contents. Fingerprints are also not inherently harmless: hashes over predictable input domains can be brute-forced offline.

A robust collision-handling design satisfies these criteria:

1. Record identity uses the exact right scope and consistent comparison rules at every layer.
2. Each key binds immutably to its command; differing content is rejected.
3. Fingerprints cover all meaningful business fields with explicit representation and versioning rules.
4. Unique constraints or equivalent atomic primitives arbitrate contention at the authoritative store.
5. Replay always respects current authorization, never turning keys into access tickets.
6. Indeterminate states are reconciled; mismatches never auto-rotate keys or delete records.
7. Business invariants still block invalid effects when callers swap keys or use alternate flows.

Final principle: **same key does not prove same intent; same fingerprint does not replace authorization and invariants**. Collision detection means preserving the binding among key, command, and outcome while refusing to turn an ambiguous request into a new business effect.
