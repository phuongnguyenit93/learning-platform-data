# Idempotency Key Scope

## 1. Lesson Objectives

In the **Idempotency** chapter of the business logic security module, an idempotency key helps the server recognize resubmissions of the **same operation intent**. However, a random key string alone is not enough to determine whether two requests truly belong to the same operation. The server must also know the scope within which that key is used.

**Idempotency key scope** is the namespace within which a key is considered unique. Scope design answers the question:

> When receiving key `K` again, under what conditions is the server permitted to treat this request as a retry of the previous request?

An incorrect scope can cause one user's request to receive another user's result, mistakenly block valid operations, or allow the same business effect to happen multiple times by switching endpoints or caller identities.

After this lesson, you will be able to:

- Identify the components needed to identify an idempotency record.
- Distinguish between scope, request fingerprint, and business-level deduplication constraints.
- Choose tenant, subject, operation, and resource boundaries according to business semantics.
- Design authorization checks, concurrency handling, and result storage without leaking data.
- Build test cases targeting scope boundaries.

## 2. A Key Only Has Meaning Together with Its Scope

Suppose a client calls:

```http
POST /orders/ord-27/payments
Authorization: Bearer <access-token>
Idempotency-Key: 8fd7f4c2-5dc2-44dc-a142-5794e3544077
Content-Type: application/json

{
  "amountMinor": 125000,
  "currency": "VND",
  "paymentMethodId": "pm-8"
}
```

If the connection drops after the server captures payment, the client does not know whether the operation succeeded. The client resends the same key and the same request. The server needs to return the recorded result instead of charging again.

But what happens if the same key string appears in a different tenant, on a refund operation, or for a different order? There is no universal answer across all APIs. That is the scope contract the system must explicitly define.

A conceptual model:

```text
record identity = (scope, idempotency_key)

scope = identity dimensions chosen according to the API contract

request fingerprint = digest of the semantically meaningful content
```

For example, when scoped by tenant, business subject, and operation:

```text
scope = (tenant_id, subject_id, operation_code)

record identity =
    (tenant_id, subject_id, operation_code, idempotency_key)
```

Two requests are only candidates for the same execution when their `record identity` matches. Afterward, the server must still compare fingerprints and check the processing state.

**Scope determines which record to look up. Fingerprint determines whether the current request is compatible with that record.**

## 3. Three Protection Layers to Distinguish

| Layer | Question Answered | Example |
| --- | --- | --- |
| Scope | Who and which operation share a key namespace? | A customer within a tenant, on operation `payment.capture:v1` |
| Request fingerprint | Is the same key being retried with the same business payload? | Same order, amount, currency, payment method |
| Business invariant | Even if the key changes, what must never happen? | A payment attempt can only be captured once |

Example:

```text
K1 + capture(payment_attempt_17) -> succeeds
K1 + capture(payment_attempt_17) -> returns stored result
K1 + capture(payment_attempt_99) -> conflicts if within the same scope
K2 + capture(payment_attempt_17) -> must still obey the invariant of attempt_17
```

The last case is critical: an abuser can generate new keys. An idempotency key cannot prevent that. Rules such as "do not spend beyond balance", "do not refund more than paid", and "do not re-approve a finalized decision" must live in business logic, state machines, and proper data constraints.

For an order allowing multiple partial payments, the invariant is not "one transaction per order". The system may need to ensure total captured amount does not exceed the authorized amount and each payment attempt is processed only once. Key scope must be designed around that actual business model.

## 4. Choosing Scope Dimensions

### 4.1. Tenant or Organization

In multi-tenant systems, `tenant_id` is usually a mandatory namespace boundary. Two tenants may independently use the same key string without any relation to each other.

```text
(tenant_A, subject_7, payment.capture:v1, K)
(tenant_B, subject_7, payment.capture:v1, K)
```

These are two distinct identities. The server must derive the tenant from the authenticated and authorized context, not directly trust a tenant value supplied by the client in the body or headers.

If the API allows users to select a tenant via a header, the header is only a context-selection request. The server must still verify the user is authorized to act within that tenant before using it to look up an idempotency record.

Isolating idempotency records by tenant also does not replace object-level checks. A user belonging to tenant A can still submit the ID of an order belonging to tenant B; the operation must be rejected when checking permissions on the order.

### 4.2. Subject: User, Account, or Calling Application?

Do not assume `subject_id` is always the logged-in user. It should reflect the subject that owns the business intent.

| Option | Useful When | Watch Out For |
| --- | --- | --- |
| Stable user | Intent belongs to a single user | Another staff member retrying will not share the record |
| Customer or merchant account | Multiple staff, jobs, or services execute the same account intent | Every caller must still have permission on the account and resource |
| Integration application | Each partner has a dedicated namespace per contract | Do not use individual API key IDs if retries must work after credential rotation |
| Server-issued workflow or payment attempt | Intent is coordinated across multiple actors | Must verify workflow access permissions and workflow invariants |

For example, two staff members acting on behalf of merchant M send a refund request for the same `refund_request_id`. If scoped per staff member, the system sees two separate namespaces. When the request represents a single merchant intent, scoping by merchant or by refund request may be more appropriate.

Conversely, collapsing all users of a tenant into a single namespace without a clear contract increases collision risk and cross-user interference. When a shared scope is genuinely needed, adequate fingerprinting, authorization checks, and key-issuance practices must control that risk.

Do not include access tokens, session IDs, or secret credentials in the scope identity. They can change upon re-login or key rotation, turning a retry into a new request. Use the stable ID of the authenticated subject.

### 4.3. Business Operation

Using the same key on a payment operation and a refund operation should not accidentally point to the same record if the two operations have separate namespaces.

Use stable, server-assigned operation codes:

```text
order.submit:v1
approval.decide:v1
payment.capture:v1
payment.refund:v1
```

Do not accept an arbitrary `operation_code` from the request body. The router or application service must determine the operation code being executed.

Using only the raw HTTP method and path as the operation easily creates incorrect boundaries:

- `/orders/27/pay` and `/payments/capture` might perform the same business operation.
- An endpoint handling multiple command types should not group all commands into one operation if the contract distinguishes them.
- Changing aliases, trailing slashes, or routing structure should not unintentionally create a new namespace.

If two endpoints are equivalent ways to invoke the same business operation and must support cross-endpoint retries, map them to the same operation code and canonical command model.

### 4.4. Resource: Put in Scope or Fingerprint?

This decision directly affects behavior when a client reuses a key for a different resource.

**Option A — Key unique per subject and operation**:

```text
scope = (tenant, subject, operation)
fingerprint = H(resource_id, other business fields)
```

When the same key is used to pay two different orders, the server finds the same record and detects a fingerprint mismatch. The second request is rejected as key reuse with mismatched content. This helps catch client bugs that reuse keys across resources.

**Option B — Key unique per resource and operation**:

```text
scope = (tenant, subject, operation, resource_id)
fingerprint = H(request business fields)
```

The same key can be used independently for two resources. Suitable when the API contract specifies a per-resource namespace, though it will not detect a client mistakenly reusing one key across multiple resources.

| Scenario | Option A | Option B |
| --- | --- | --- |
| Same key, same resource, same content | Can replay | Can replay |
| Same key, same resource, different amount | Fingerprint conflict | Fingerprint conflict |
| Same key, different resource | Fingerprint conflict | Treated as independent operation |
| Client reuses key due to a loop bug across orders | Easily detected | May go undetected |

Neither option is universally right. Document the choice clearly in the contract and test the exact chosen behavior. Subsequent implementation sections use **Option A**.

### 4.5. Environment, Deployment Region, and Version

| Dimension | Handling |
| --- | --- |
| Sandbox and production | Separate namespaces or storage infrastructure so test data cannot collide with live data |
| Multiple instances of the same service | Use a shared data store and unique constraint for the same namespace |
| Multiple regions | Route the same scope to a single write authority, or use coordination satisfying required uniqueness |
| API version | Keep the namespace while intent and retry commitments remain the same; change when semantics intentionally change |

If each region maintains a separate table synced asynchronously, two concurrent requests can both be accepted before data converges. Adding `region_id` to the scope usually just turns two requests into two valid operations under the new design; it does not enforce a global "execute only once" invariant.

Similarly, do not use release numbers, pod names, or server hostnames in the scope for a shared business effect. Deploying a new version or switching instances must not cause a retried request to execute again.

## 5. Choosing Scope by Identifying Business Intent

Before designing the schema, walk through these questions:

1. **What effect must be protected against duplicate execution?** For example: capturing a payment attempt, creating a refund request, or recording an approval decision.
2. **Who owns that intent?** A single user, merchant, account, or shared workflow?
3. **Which callers are allowed to retry the same intent?** Only the current session, or also background jobs, other staff, and integration apps?
4. **Which endpoints can lead to the same effect?** Should they share a scope or what common invariant protects them?
5. **Should using the same key across two resources be rejected or treated as independent?** Place the resource ID based on this answer.
6. **How long must retries be recognized, including after failover?** Choose storage, retention, and routing accordingly.

Example for a capture API:

```text
Effect: capture a merchant's payment attempt.
Subject: stable merchant, not individual API keys.
Callers: integration credentials authorized for the merchant.
Scope: tenant + merchant + payment.capture:v1.
Resource: payment_attempt_id included in the fingerprint.
Invariant: a captured payment attempt cannot be captured again.
```

This design allows retries after rotating credentials while still requiring verification that the new credential is authorized to capture that payment attempt. A matching key is not proof of authorization.

## 6. Fingerprint Binds the Key to Content

Within the same scope, if a client reuses a key with different content, the server must not silently return the old result as if the new content had been executed.

Example:

```text
Attempt 1: K + order=27 + amount=125000 + currency=VND -> succeeds
Attempt 2: K + order=27 + amount=225000 + currency=VND -> conflict
```

If the server only looks up the key and returns the old result, the client may mistakenly believe the 225,000 payment succeeded. If it processes the new payload under the same key, the idempotency guarantee is broken.

The fingerprint should cover every caller-supplied input that could change the committed business effect or outcome, such as:

- Order ID or payment attempt ID if the resource ID is not in scope.
- Amount in minor units, currency, and payment method.
- Recipient, destination account, or delivery options affecting the effect.
- Expected resource version if the command uses versioned concurrency control.
- Options affecting the returned result that must be distinguished per the API contract.

Do not include trace IDs, per-call request IDs, access tokens, or transport-only timestamps in the fingerprint. Those values can change during a valid retry.

### 6.1. Canonicalize Before Hashing

Two JSON payloads with different property orders can have the same meaning. Hashing raw request body strings directly easily triggers false conflicts.

A clear approach is to parse and validate the command, then serialize selected fields deterministically:

```text
fingerprint_schema = capture-command-v1

canonical command:
    orderId = ord-27
    amountMinor = 125000
    currency = VND
    paymentMethodId = pm-8
```

Define explicitly:

- Whether missing fields equal default values.
- Whether `null` and an empty string differ.
- Whether lists are ordered or treated as sets.
- Amounts represented as minor-unit integers or exact decimals with clear rules.
- Which fields may be case-normalized per contract.

Do not arbitrarily trim, lowercase, or drop fields unless business rules permit it. For example, normalizing currency codes may make sense; arbitrarily normalizing a case-sensitive identifier could merge two distinct resources.

A hash such as SHA-256 is a compact way to store a fingerprint, not a caller authentication or encryption mechanism. For sensitive inputs or predictable value domains, consider data minimization, record store protection, and additional safeguards. Do not log full payment bodies merely to support idempotency.

### 6.2. Server-Determined Prices and Preconditions

For orders, the client should not gain authority over a valid price merely by sending that price with an idempotency key. The initial execution must fetch prices and validate rules from an authoritative source or a still-valid quote.

If the API accepts `quoteId` or `expectedOrderVersion`, include them in the fingerprint. The price accepted by the server is stored in the execution's business result. When replaying a completed result, do not recalculate the current price and execute a new effect.

If the same body encounters external values changing over time, the system must still clearly distinguish: replaying an existing result, checking status of an indeterminate execution, or starting a new intent. The idempotency record helps differentiate these cases; it does not replace pricing or data-versioning contracts.

## 7. Authorization Checks Must Wrap Replay

A dangerous mistake is treating an idempotency key like an access ticket for results:

```text
Receive key -> look up record globally -> return stored response
```

An attacker who guesses or obtains someone else's key could read the response even without permission to perform the original operation. High-entropy keys only make guessing harder; they do not grant access rights.

A secure flow must ensure:

1. Authenticate the caller and resolve the tenant and stable subject the caller is authorized to represent.
2. Determine the operation server-side and verify authorization on the target object or workflow.
3. Look up the idempotency record within the exact scope.
4. Compare the fingerprint and handle according to record state.
5. Before returning a stored result, verify the current caller still has permission to view that result.

When permissions change after the first call, a retry is not automatically exempt from authorization checks. Depending on the contract, permission to execute an operation and permission to read results may be separate; replay must satisfy current access policies for the returned data.

For completed records, do not re-apply preconditions meant only for a new execution. For example, a `CAPTURED` state invalidates a new capture attempt, not an authorized replay—nor is it a reason to re-execute. Separate current authorization checks from new-effect state machine preconditions.

If the resource has been deleted, the subject's access was revoked, or the result contains data no longer authorized for viewing, the system needs a clear policy to deny, return minimal status, or require lookup via an appropriate channel. Avoid returning stale responses solely because the record still exists.

## 8. Enforcing Scope with a Unique Constraint

The PostgreSQL schema example below scopes by tenant, subject, and operation. `subject_id` is a stable ID provided by the system's authentication model; if multiple subject types could share colliding IDs, add `subject_type` or use a unified ID namespace.

```sql
CREATE TABLE idempotency_record (
    tenant_id             uuid        NOT NULL,
    subject_id            uuid        NOT NULL,
    operation_code        varchar(100) NOT NULL,
    idempotency_key        varchar(200) COLLATE "C" NOT NULL,
    request_fingerprint   char(64)    NOT NULL,
    fingerprint_version   smallint    NOT NULL,
    state                 varchar(20) NOT NULL,
    result_resource_id    uuid,
    response_status       integer,
    response_body         jsonb,
    created_at            timestamptz NOT NULL DEFAULT now(),
    expires_at            timestamptz NOT NULL,
    PRIMARY KEY (
        tenant_id,
        subject_id,
        operation_code,
        idempotency_key
    ),
    CHECK (state IN ('PROCESSING', 'COMPLETED', 'REJECTED', 'UNKNOWN')),
    CHECK (expires_at > created_at)
);
```

This is an illustrative schema, not a full payment orchestration system. Fields required for leases, fencing, provider references, or encryption management must be added if the actual workflow needs them.

Key takeaways:

- The unique constraint must match the published scope.
- Scope dimensions must not be arbitrarily nullable; `NULL` uniqueness semantics can let duplicate records slip through depending on the database and configuration.
- Key comparison rules must be explicit. This example uses PostgreSQL's `C` collation for the key; the system must still validate character sets and input length.
- Never use a "SELECT not found then INSERT" flow as the sole proof that only one caller is processing. Two requests can concurrently miss the record.
- An in-memory hash map in a single instance does not enforce uniqueness across multiple instances.

Client-supplied keys should be validated for length, supported format, and character set. Recommend random UUIDs or sufficiently high-entropy strings. Do not embed emails, phone numbers, or secrets in keys since keys routinely traverse logs and observability infrastructure.

## 9. Concurrency and Transactions Within the Right Scope

### 9.1. Same Key, Two Nearly Simultaneous Requests

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Application
    participant D as Database
    A->>S: Scope S, key K, fingerprint F
    S->>D: INSERT record inside transaction
    B->>S: Scope S, key K, fingerprint F
    S->>D: INSERT same unique key
    Note over S,D: Database arbitrates via unique constraint
    S->>D: Write A's business effect and result
    S->>D: COMMIT
    D-->>S: B's insert hits conflict
    S->>D: Read committed record, compare fingerprint
    S-->>A: Execution result
    S-->>B: Replay same result if still authorized
```

The diagram illustrates short-transaction handling where effects reside in the same database. If A rolls back, B may win execution ownership instead of hitting a final conflict. Timeouts and isolation levels must also be handled according to the actual database.

Example of claiming ownership in PostgreSQL:

```sql
INSERT INTO idempotency_record (
    tenant_id, subject_id, operation_code, idempotency_key,
    request_fingerprint, fingerprint_version,
    state, expires_at
) VALUES (
    :tenantId, :subjectId, :operationCode, :key,
    :fingerprint, :fingerprintVersion,
    'PROCESSING', :expiresAt
)
ON CONFLICT (
    tenant_id, subject_id, operation_code, idempotency_key
) DO NOTHING
RETURNING tenant_id;
```

A returned row means the current transaction inserted the record. No returned row means an existing record in this scope must be handled; do not proceed immediately to business execution.

### 9.2. Pseudocode for a Database-Only Effect

```text
handleCapture(request, authenticatedContext):
    command = parseAndValidateStructure(request)
    scope = scopeFromAuthorizedContext(
        authenticatedContext,
        serverOperation = "payment.capture:v1"
    )
    key = validateIdempotencyKey(request.header)
    authorizeAccessToCommandTarget(authenticatedContext, command)

    begin transaction
        fingerprint = fingerprintUsingSupportedVersion(command)
        inserted = insertRecordIfAbsent(scope, key, fingerprint)

        if not inserted:
            existing = loadExistingRecord(scope, key)
            compareUsingStoredFingerprintVersion(existing, command)
            if fingerprintDoesNotMatch:
                return conflictWithoutBusinessMutation

            if existing.state is COMPLETED or REJECTED:
                authorizeResultRead(authenticatedContext, existing)
                return storedResult

            return inProgressOrReconciliationRequired

        lockTargetForBusinessTransition(command)
        recheckAuthorizationWhereConcurrentChangesMatter()
        checkBusinessInvariantsAndExpectedVersion(command)
        applyBusinessTransition(command)
        saveDurableBusinessResult()
        markRecordCompletedWithReplayableResult()
    commit transaction

    return committedResult
```

This is pseudocode illustrating responsibility ordering. In real implementations, result-returning branches must close transactions properly; database errors or conflicts must map to consistent API behavior.

Writing the business effect and the result within the same transaction avoids states where business data changed without saving the replayable result. If the transaction rolls back, both must roll back. If the connection drops after commit, retries use the committed record.

For authorization checks that depend on concurrently mutable data, checking before the transaction may not suffice. The system needs to re-read, lock, or apply conditional updates at the business state transition boundary.

Do not use idempotency records as a substitute for locks or conditional updates on business resources. Two requests using **two different keys** can still contend over the same balance or payment attempt.

### 9.3. When Involving an External Payment Service

An internal database transaction cannot roll back an effect that already occurred at an external provider. If the provider captured payment but the response was lost, the server has an indeterminate outcome, not proof that the capture failed.

In this flow:

- Durably persist the intent or command identifier before orchestrating the effect.
- Use an outbox or durable orchestration mechanism so work is not lost after the internal commit.
- If the provider supports idempotency, use a stable key mapped from the internal intent while respecting their scope and retention window.
- Isolate indeterminate states and reconcile using provider references or supported lookup APIs.
- Do not generate a new key merely because of a timeout or worker wait expiration.

Do not forward the client's raw key directly to all downstream systems if their namespaces differ from your internal namespace. Two tenants using the same `K` may be valid in your system yet collide when routed through a single provider account. Downstream keys must distinguish distinct internal intents while remaining stable across retries of the same intent.

An outbox may deliver a message multiple times. Therefore, consumers and final effect executors still need deduplication keyed by intent identity. Proper HTTP-layer scoping does not automatically create "exactly once" guarantees across the entire processing chain.

## 10. API Behavior When Encountering an Existing Record

An illustrative contract:

| Condition | Behavior |
| --- | --- |
| No record in scope | Claim execution atomically, then check invariants and execute |
| Same scope, same key, different fingerprint | Return conflict error; do not alter old body and do not re-execute |
| Record `COMPLETED`, same fingerprint | Check current read permission, return stored result per contract |
| Record `REJECTED`, same fingerprint | Return stored business rejection if that is the API policy |
| Record in progress | Return in-progress status or polling mechanism per contract; do not start parallel execution |
| Record `UNKNOWN` | Reconcile outcome; do not assume unexecuted |
| Insufficient permission in scope or on result | Deny per access policy; do not disclose another record's response |

For example, the API can use `409 Conflict` for same key with different payload and an explicit error code like `IDEMPOTENCY_PAYLOAD_MISMATCH`. For asynchronous processing, `202 Accepted` with a status tracking URL can be used. These are example contract choices, not mandatory status codes for every system.

Not every error needs to be stored in the same record type:

- Syntax errors, unauthorized requests, or missing keys are usually handled before claiming execution.
- A finalized business decision, such as rejection due to unmet conditions, can be saved so retries receive the same decision.
- Infrastructure failures occurring strictly before any commit or effect may allow retrying via the designed flow.
- Failures after an external effect may have occurred must be treated as indeterminate until evidence is obtained.

If a rejection decision was saved and the user wants to attempt a **new intent** after changing conditions, the client must generate a new key. Even then, the server enforces invariants as usual.

Replayable results must also be selective. Store or reconstruct only appropriate headers; never replay `Set-Cookie`, access tokens, session details, or expired temporary URLs as part of a generic response. If storing only `result_resource_id`, explicitly define whether the reconstructed response represents a snapshot of the original result or the resource's current state.

## 11. Retention: Time Bounds of the Guarantee

Scope is commonly discussed in terms of identity dimensions, yet record retention determines whether the system still recognizes an old key.

```text
t0: K executes capture successfully
t1: Client loses connection before receiving result
t2: K's record is purged per retention
t3: Client resends K
```

At `t3`, the idempotency store may no longer distinguish this request from a new one. If relying solely on record existence, the effect could execute again.

Therefore, publish explicitly:

- Minimum retention duration, and from which event it is measured.
- The window within which clients may retry and which lookup mechanism to use afterward.
- Behavior for expired keys whose records have not yet been purged.
- Policy for operations still in progress or with indeterminate outcomes.

Do not delete `PROCESSING` or `UNKNOWN` records merely because `expires_at` has passed. Check job status, recovery mechanisms, and external outcomes before allowing another caller to take over.

If using leases to detect dead workers, lease expiration does not prove no effect occurred. Protect takeovers appropriately, such as fencing for internal updates and idempotency or reconciliation for external effects.

For effects that must not repeat long-term, retain durable business identifiers and corresponding constraints even after the response cache is purged. For example, a captured payment attempt must remain marked in the transaction ledger even after the idempotency response passes retention.

Do not assume a fixed retention figure like 24 hours fits every business flow. The window depends on retry durations, queues, integrations, reconciliation, and the risk level of the effect.

## 12. Common Scope Abuse Patterns and Mitigations

### 12.1. Global Key Lookup Leaking Results

```text
Tenant A executes a transaction with K.
Tenant B sends K to the same endpoint.
Server looks up the record solely by K and returns A's response.
```

The flaw lies in omitting tenant from record identity and omitting result authorization checks. Query using the full scope from the authorized context while verifying resource read permissions.

### 12.2. Switching Identity or Endpoint to Bypass Deduplication

```text
Staff U1 captures attempt P using K1.
Staff U2 captures the same attempt P using K2.
```

Even when per-user scoping is intentional, attempt P still must not be captured twice. Enforce invariants and atomic state transitions on the attempt rather than expecting all callers to share one key.

Similarly, if `/pay` and `/capture` produce the same effect, map them to the right operation or enforce a shared business guard. Deduplicating only per controller leaves gaps to abuse alternate flows.

### 12.3. Using the Same Key with a Different Destination Account

```text
K + transfer(to=A, amount=100000)
K + transfer(to=B, amount=100000)
```

Within the same scope, the two commands must produce different fingerprints. Do not compare only the amount while ignoring the destination account. Every field altering the effect must be included in the fingerprint.

### 12.4. Pre-Occupying Predictable Keys in a Shared Namespace

If all staff in a merchant share a namespace and clients use predictable sequential keys, a caller with access could intentionally use that key first to cause conflicts for another caller.

Sufficiently random keys, server-managed intent IDs, clear permissions, and anomaly monitoring mitigate this risk. Do not "solve" it by skipping mismatch checks and executing the second payload under the same key.

### 12.5. Generating Many New Keys to Repeat Effects or Exhaust Storage

An attacker sending each request with a fresh UUID bypasses any mechanism that only detects duplicate keys. Combine invariants, per-subject and per-resource limits, quotas, state controls, and policy-driven cleanup.

Rate limits also do not replace invariants: an invalid transaction remains invalid even if executed only once per minute. Each layer solves a different problem.

## 13. Scope Boundary Test Matrix

The matrix below assumes the contract:

```text
scope = (tenant_id, merchant_id, operation_code)
resource_id included in fingerprint
keys compared strictly, case-sensitively
```

| Test Case | Expected Observation |
| --- | --- |
| Same scope, key, and command; retried after completion | Same committed result, only one effect |
| Same scope and key; JSON property order changed | Replay if command semantics unchanged |
| Same scope and key; amount or recipient changed | Fingerprint conflict, no new effect created |
| Same scope and key; resource ID changed | Conflict per chosen scope option |
| Same key and operation; different tenant | Independent record, no disclosure of prior tenant's data |
| Same tenant and key; different authorized merchant | Independent namespaces per contract |
| Same merchant and key; different authorized credential | Shares same record; still verifies current caller permission |
| Same tenant and key; capture then refund | Independent operation namespaces; refund still passes its own invariants |
| Same intent via alias endpoint | Same scope and command if contract treats endpoints as equivalent |
| Access token rotated after first call | Retry still recognized if subject is stable and still authorized |
| Caller loses permission before retry | Must not receive unauthorized data from stored response |
| Multiple concurrent requests with same key and command across instances | Only one effect; remaining callers replay or receive in-progress status |
| Two concurrent requests with same key but different commands | Only winning command executes; other request conflicts |
| Same business effect with two different keys | Invariant blocks invalid duplicate execution |
| Process crashes before internal transaction commits | No committed effect; retry can claim ownership per recovery flow |
| Database commits but HTTP response is lost | Retry reads durable result without re-executing |
| Provider succeeds but internal client times out | Enters reconciliation; does not create new effect with another key |
| Retry after retention expires | Behavior matches contract; durable invariants remain intact |
| Same key sent concurrently across two regions | No duplicate effects if system guarantees global uniqueness |
| Keys `ABC` and `abc` | Treated as two distinct keys per example contract |
| Overly long key or unsupported characters | Rejected before causing unnecessary storage load |

Do not check only the HTTP response. Observe business record counts, debit or reservation counts, dispatched commands, and final resource state.

For concurrency tests, use synchronization barriers so requests truly contend at the claim step. Sequential requests only verify basic replay and miss "check-then-insert" races or cross-instance uniqueness bugs.

## 14. Operational Observability Without Data Leakage

Useful signals:

- Counts of record creation, replay, mismatch, and in-progress hits by operation.
- Age of `PROCESSING` or `UNKNOWN` records and count awaiting reconciliation.
- Unusual conflict spikes by tenant or subject, respecting metric cardinality limits.
- Count of invariant rejections blocking duplicate effects across distinct keys.
- Discrepancies between internal outcomes and provider references.

Logs should correlate requests with business intent without containing tokens, sensitive payment data, or full responses. Internal record IDs or protected key digests can be used for lookup.

Never use raw idempotency keys as metric labels: cardinality can grow unboundedly. Scope is also no reason to dump full user identities into every log; store only necessary fields per system access and retention policies.

## 15. Sample Contract Template

For a concrete capture API, the contract can be written as follows:

```text
Operation: payment.capture:v1

Namespace:
  authenticated tenant + authorized merchant + operation

Key:
  client-generated per new intent
  reused verbatim for retries of that intent
  independent of access token, instance, or region

Fingerprint:
  payment_attempt_id
  amount_minor
  currency
  payment_method_id
  expected_version, if used by command

Replay:
  same namespace + key + fingerprint
  current caller authorized to read result
  return committed result without creating new effect

Mismatch:
  same namespace + key but different fingerprint
  reject with published error code

Concurrency:
  shared unique constraint for namespace
  transaction or durable coordination depending on effect type

Retention:
  publish retry recognition window
  handle indeterminate records separately
  retain payment attempt invariant after response purge

Business invariant:
  each payment attempt succeeds capture at most once
  amount and operation permissions verified from authoritative sources
```

The key takeaway is that an idempotency key represents intent only when the server binds it to the **right namespace, the right content, and the right authorization**. Atomicity prevents same-scope requests from concurrently claiming execution; invariants protect the business even when a caller switches keys, switches identities, or tries another path.
