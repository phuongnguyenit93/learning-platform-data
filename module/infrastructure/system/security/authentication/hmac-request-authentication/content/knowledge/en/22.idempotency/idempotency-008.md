# Idempotency Store: Persisting Outcomes So HMAC POST Retries Do Not Duplicate Business Logic

> **Chapter:** Idempotency  
> **Lesson:** Idempotency store  
> **Scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — designing HTTP request authentication using HMAC with a shared secret and a canonical request containing signed method, URI, headers, or body. This lesson focuses on the **idempotency store** that lets clients retry a write operation when a response is lost, coordinating with HMAC, signed timestamp/nonce, the replay database, key rotation, proxies/gateways, and authorization.

## 1. Why Does an HMAC-Protected HTTP API Still Need an Idempotency Store?

Suppose a client sends a payment creation request:

```http
POST /v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<HMAC_SHA256_TAG_BASE64URL>

{"amount":100000,"currency":"VND"}
```

The server verifies the HMAC, checks the timestamp, claims the nonce, and **successfully creates the payment**. Then the connection drops **after the transaction committed, before the client received the response**.

The client does not know whether the command executed. If the client sends another POST with a **fresh timestamp/nonce and fresh HMAC**, that second request is a **validly authenticated request and not a replay of the same nonce**. If the backend blindly treats every valid POST as a new record, it can create **two payments for the same order**.

An **idempotency store** is a repository storing decisions and outcomes keyed by an **idempotency key bound to a business intent**, ensuring retries of the same intent **do not trigger additional side effects**. It returns the already-created status or outcome per the API contract.

### Two Kinds of Repetition to Distinguish

```text
Attempt A (initial):
  Idempotency-Key = pay-order-42
  nonce = N1; timestamp = T1; signature = HMAC(K, request N1)
  → authenticated → fresh nonce → creates payment P1
  → response lost in transit

Attempt B (verbatim replay of request A):
  Idempotency-Key = pay-order-42
  nonce = N1; timestamp = T1; signature = same tag
  → replay database rejects N1

Attempt C (valid retry of the same intent):
  Idempotency-Key = pay-order-42
  nonce = N2; timestamp = T2; signature = HMAC(K, request N2)
  → authenticated → fresh nonce
  → idempotency store detects intent already processed
  → returns P1 result, DOES NOT create P2
```

**Core insight:** The replay database blocks **the same signing attempt**, whereas the idempotency store blocks **the same business intent resent in a new attempt**. Both are necessary whenever an API risks creating duplicate side effects.

## 2. What Is Idempotency and What Does the Store Guarantee?

An operation is **idempotent** if executing it multiple times has the same intended effect on system state as executing it once, within the scope of the contract.

Examples:

- `GET` has safe and idempotent semantics in HTTP, though it still needs authorization and canonicalization if signed.
- `PUT` has idempotent semantics as an HTTP method when implemented properly; this does not mean secondary side effects like sending emails are automatically idempotent.
- `POST /payments` is normally **not inherently idempotent**. To support safe retries, an API can require `Idempotency-Key` and persist corresponding state and outcomes.

An idempotency store can guarantee **one logical operation is initiated/committed once** when key, fingerprint, reservation, and side effects are properly coordinated. However, **a standalone idempotency table does not automatically guarantee exactly-once execution** across network calls, external PSPs, message brokers, and crashes.

| Property | Guaranteed by | Not provided automatically |
| --- | --- | --- |
| Request signed with right credential | HMAC + canonical request + credential registry | HMAC does not guarantee a fresh nonce or non-duplicate business work. |
| Request not replayed verbatim | Timestamp + signed nonce + atomic replay store | Does not block a retry re-signed with a fresh nonce. |
| Retrying same operation creates no extra payment | Idempotency key + fingerprint + atomic state/result + business transaction policy | Not achieved by HMAC or nonces alone. |
| Request targets permitted tenant/action | Authorization based on authenticated principal | Not granted by idempotency keys or caller-supplied text credentials. |
| Business commit data remains consistent | DB transactions / outbox / provider idempotency / reconciliation | Not achieved by response caching alone. |

## 3. Fields in the Protocol: Which Are Signed, Which Are Stored?

A custom HMAC API typically involves the following data:

| Field | Meaning | Included in HMAC? | Included in idempotency key? |
| --- | --- | --- | --- |
| HTTP method and operation | E.g. `POST /payments` | Yes, if it affects the action. | Included in **operation scope**. |
| Tenant/resource/URI/query | Actual target resource affected. | Yes, or equivalently protected. | Bound to scope/fingerprint. |
| Raw body or body digest | Amount, currency, recipient. | Included in signing input. | Included in intent fingerprint. |
| `Idempotency-Key` | Identifies business intent / retry series. | **Yes** in this example. | **Yes**, a primary component. |
| `X-Key-Id` | Selects credential/secret. | **Yes** in this example. | Not by default: use **stable principal identity**. |
| `X-Timestamp` | Freshness of each signing attempt. | **Yes**. | **No**: valid retries usually have different timestamps. |
| `X-Nonce` | Single-use anti-replay token. | **Yes**. | **No**: valid retries must use fresh nonces. |
| `X-Signature` | Encoded HMAC tag. | It is the **output**, not signed itself. | No; tag changes on every retry. |
| HMAC secret | Secret key provisioned to credential. | Used to compute MAC, never transmitted. | Never stored in idempotency store. |

**Common mistake:** `idempotencyKey = signature` or `idempotencyKey = nonce`. Both values **change every time you re-sign**; the store will never recognize the same business intent.

### The Idempotency Header Must Be Bound by the Signature

If `Idempotency-Key` is excluded from signing input, an attacker or untrusted proxy can change the idempotency key without invalidating the HMAC, causing the system to process one intent under a different key.

Therefore, in this lesson's illustrative contract:

```text
signedHeaders = content-type;
                idempotency-key;
                x-key-id;
                x-nonce;
                x-timestamp
```

Header names are canonicalized to lowercase per contract; **idempotency key values are case-sensitive** if the grammar specifies so.

## 4. Choosing the Scope of the Idempotency Key

A standalone header:

```http
Idempotency-Key: pay-order-42
```

**is insufficient** as a system-wide unique key. Two clients or two tenants could use the same string `pay-order-42` for completely unrelated operations.

One choice for a payment API:

```text
storeKey = (
    authenticatedPrincipalId,
    tenantId,
    logicalOperation,
    idempotencyKey
)

logicalOperation = "POST:/v1/tenants/{tenant}/payments"
```

**Trusted sources:**

- `authenticatedPrincipalId` comes from the HMAC-verified credential/registry, **never** from a caller-asserted header.
- `tenantId` comes from the target resource after authorization checks or a trusted mapping binding the request.
- `logicalOperation` is fixed by routing/endpoint semantics, not an arbitrary raw path string.
- `idempotencyKey` is client-generated input adhering to fixed grammar/size limits and **HMAC-signed**.

| Store key design | Issue |
| --- | --- |
| `Idempotency-Key` alone | Two independent customers collide on keys. |
| `(tenant, idempotencyKey)` | Can work if tenant is the security boundary and keys span all operations; requires clear policy. |
| `(principal, tenant, operation, idempotencyKey)` | Isolates customers and actions; fits many multi-tenant APIs. |
| `(keyId, idempotencyKey)` | **Risk during key rotation**: same client rotating k1→k2 gets a new namespace, risking duplicate payments. |
| `(nonce, idempotencyKey)` | Broken retry semantics: fresh nonces create fresh store keys. |
| `(timestamp, idempotencyKey)` | Similarly broken retry semantics. |

**Recommendation:** use the customer/principal's stable identity and explicit operation/tenant. During credential rotation, the **same logical identity** still finds the old idempotency record. If resource ownership changes, clearly define which stored data may be accessed after authorization.

### When to Query the Idempotency Store

Never query and return cached results **before authenticating and authorizing the new request**. Otherwise, an attacker only needs to know or guess `Idempotency-Key` to read someone else's response without holding a secret or permissions.

A safe pipeline for sensitive APIs:

```text
Validate request grammar/limits
→ Verify HMAC and active credential
→ Check signed timestamp freshness
→ Atomic claim signed nonce in replay store
→ Authorization(principal, tenant, operation, resource)
→ Lookup/reserve idempotency record in scoped store
→ Execute business at most once according to transaction policy
→ Persist terminal outcome
→ Return stored response or in-progress/conflict decision
```

Here the **replay store** and **idempotency store** are two separate stores/logics; they may share a backing database without conflating their semantics.

## 5. Business Intent Fingerprint: What If the Same Key Has a Different Body?

If a caller reuses the same `Idempotency-Key` for **two different payloads**, the server must not silently ignore the difference and return the old response:

```http
# First time
Idempotency-Key: pay-order-42

{"amount":100000,"currency":"VND"}
```

```http
# Later
Idempotency-Key: pay-order-42

{"amount":900000,"currency":"VND"}
```

Same idempotency key with a different amount is a **conflict**, not a valid retry.

Store a **request fingerprint** to bind the record to the exact business intent, e.g.:

```text
fingerprint = SHA256(
    UTF8("PAYMENT-INTENT-V1\n") ||
    canonicalMethod ||
    canonicalLogicalOperation ||
    canonicalTenantAndResource ||
    canonicalBusinessQuery ||
    canonicalContentType ||
    SHA256(rawBodyBytes)
)
```

In this example, `SHA-256(rawBodyBytes)` is used because the contract signs raw bodies. Another system might choose canonical semantic JSON, provided it strictly specifies and checks field ordering, numbers, nulls, Unicode, duplicate keys, and schema defaults. Never assume "JSON parses similarly" implies equal fingerprints.

### What Must Be Included in the Fingerprint

- Method and **logical operation**.
- Tenant and target resource (under defined policy).
- Query parameters affecting business logic (e.g., `orderId`, `recipient`, query amount).
- Body or business fields canonicalized under a consistent contract.
- Headers affecting parsing/interpretation (e.g., `Content-Type`, business currency header).

### What Should Be Excluded from Retry Fingerprints

- Per-signing-attempt timestamp/nonce/signature.
- Key ID when rotation preserves business identity.
- Correlation/request IDs used solely for tracing without affecting business logic.
- Transport headers such as `traceparent` or `User-Agent`, if they do not alter business logic.

**Never drop fields that affect authorization or the target object.** A fingerprint that is too "loose" can merge two distinct intents. A fingerprint that is too "tight" by including timestamp/nonce turns every retry into a conflict. **Version the fingerprint contract** and test with independent fixtures.

## 6. Idempotency Record State Machine

A proper idempotency store must track **state**, not merely store `key → response` pairs after completion.

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> PROCESSING: Atomic reserve + fingerprint
    PROCESSING --> COMPLETED: Business committed + terminal outcome persisted
    PROCESSING --> NEEDS_RECONCILIATION: Timeout/crash with unknown effect
    PROCESSING --> FAILED_FINAL: Terminal failure cached per contract
    PROCESSING --> PROCESSING: Duplicate same fingerprint -> wait/in-progress
    PROCESSING --> CONFLICT: Duplicate different fingerprint -> reject
    COMPLETED --> COMPLETED: Same fingerprint -> return cached outcome
    COMPLETED --> CONFLICT: Different fingerprint -> reject
    NEEDS_RECONCILIATION --> COMPLETED: Confirmed external effect
    NEEDS_RECONCILIATION --> FAILED_FINAL: Confirmed no effect/final error
    COMPLETED --> [*]: Retention expiry under documented policy
    FAILED_FINAL --> [*]: Retention expiry under documented policy
```

This is a **conceptual state machine**. `CONFLICT` need not be a stored state: it is usually just the outcome when a request tries to reuse a key with the wrong fingerprint. A system may also add `FAILED_RETRYABLE`, `PENDING_PROVIDER`, or `CANCELLED` depending on business needs.

| Record state | Meaning | When request arrives with same key and fingerprint |
| --- | --- | --- |
| Absent | No owner yet for this business intent. | One request **atomically reserves** as `PROCESSING`. |
| `PROCESSING` | An owner is processing or awaiting outcome resolution. | **Do not execute business twice**; return in-progress or wait per policy. |
| `COMPLETED` | Business outcome committed and replayable outcome persisted. | Return saved response/result; do not create a new transaction. |
| `FAILED_FINAL` | Terminal failure cached per contract. | Return stored outcome; do not repeat side effects. |
| `NEEDS_RECONCILIATION` | Unclear whether external effect executed. | Do not assume "didn't happen"; verify status/reconcile before takeover. |
| Different fingerprint | Caller reused key for a different intent. | **Conflict**, regardless of current record state. |

**Do not cache all errors identically.** For instance, malformed requests or failed HMACs occur before reservation and **create no idempotency record**. Infrastructure 5xx errors before business logic begins may allow retries per policy. Conversely, an error response produced **after** an external payment was created may be unsafe to rerun. Contracts must distinguish **terminal outcomes**, **retryable failures**, and **unknown commits**.

## 7. Atomic Reservation: Why `SELECT` Then `INSERT` Is Insufficient

Two valid requests sharing an idempotency key arrive concurrently:

```text
Instance A: SELECT idem key -> absent
Instance B: SELECT idem key -> absent
Instance A: create payment P1
Instance B: create payment P2
Instance A: INSERT idem response
Instance B: INSERT idem response (duplicate or error too late)
```

By the time the unique constraint signals a duplicate, **two payments may already exist**. You must **win exclusive processing rights first** before creating side effects, using **an atomic reservation**.

### Correct Model

```mermaid
sequenceDiagram
    participant A as Verifier/Worker A
    participant B as Verifier/Worker B
    participant S as Idempotency Store
    participant D as Payment DB
    A->>S: Reserve(scope,key,fingerprint), atomic
    B->>S: Reserve(same scope,key,fingerprint), atomic
    S-->>A: OWNER / PROCESSING
    S-->>B: IN_PROGRESS (not owner)
    A->>D: Commit payment P1 with durable business key
    D-->>A: Transaction committed
    A->>S: Mark COMPLETED + store response
    B->>S: Read completed outcome later
    S-->>B: Same response P1
```

In real implementations, ensure **the business commit path and marking `COMPLETED` do not leave a duplicate window**; if they occur in separate transactions, provide recovery handling if the process crashes between them. Subsequent sections explore this in depth.

**Reservation has three basic outcomes:**

1. **OWNER:** new record created; current request is the sole party permitted to run business logic.
2. **EXISTS_SAME:** record with matching fingerprint already exists; if `COMPLETED` return old result, if `PROCESSING` handle as in-progress.
3. **EXISTS_DIFFERENT:** same scope/key with different fingerprint; return conflict and skip business execution.

Storage errors, ambiguous commits, or timeouts **must never turn into OWNER**.

## 8. Designing a PostgreSQL Table for the Idempotency Store

Purpose-built example schema for payment POSTs:

```sql
CREATE TABLE payment_idempotency (
    principal_id       VARCHAR(128) NOT NULL,
    tenant_id          VARCHAR(128) NOT NULL,
    operation_id       VARCHAR(128) NOT NULL,
    idempotency_key    VARCHAR(128) NOT NULL,
    fingerprint_sha256 CHAR(64) NOT NULL,
    state              VARCHAR(32) NOT NULL,
    owner_token        UUID NOT NULL,
    response_status    INTEGER,
    response_body      BYTEA,
    business_ref       VARCHAR(128),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    expires_at         TIMESTAMPTZ NOT NULL,

    CONSTRAINT pk_payment_idempotency PRIMARY KEY (
        principal_id, tenant_id, operation_id, idempotency_key
    ),
    CONSTRAINT ck_payment_idempotency_state
        CHECK (state IN (
            'PROCESSING', 'COMPLETED',
            'FAILED_FINAL', 'NEEDS_RECONCILIATION'
        )),
    CONSTRAINT ck_payment_idempotency_fingerprint
        CHECK (fingerprint_sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_payment_idempotency_response
        CHECK (state <> 'COMPLETED' OR response_status IS NOT NULL)
);

CREATE INDEX idx_payment_idempotency_expiry
    ON payment_idempotency (expires_at);
```

This is **illustrative PostgreSQL DDL**. Production systems must evaluate partitioning, index/storage overhead, response privacy, migrations, and business-aligned status vocabularies.

### 8.1. Choosing Keys and Constraints

- `PRIMARY KEY` enforces uniqueness across multiple app instances sharing **the same authoritative database**.
- `fingerprint_sha256` binds the key to one intent; it is **not** an HMAC tag and must not authenticate clients.
- `owner_token` is a **server-generated** ID for the processing attempt. It prevents stale workers from mistakenly completing the record after ownership changed.
- `state` tracks progress, **not** authentication rights.
- `response_status`/`response_body` need appropriate retention, encryption/masking, and access controls; you may store only `business_ref` and regenerate stable responses if allowed by the API.
- `expires_at` belongs to the **idempotency contract**, never to be confused with nonce expiry or timestamp freshness.

**Record lifetime:** For payments, records usually outlive the multi-minute nonce replay window significantly, since clients may retry after timeouts or degraded networks per SLA. Choose retention from business/API terms rather than defaulting to `T+300`.

### 8.2. Atomic Owner Insert

```sql
INSERT INTO payment_idempotency (
    principal_id, tenant_id, operation_id,
    idempotency_key, fingerprint_sha256,
    state, owner_token, expires_at
) VALUES (
    ?, ?, ?, ?, ?, 'PROCESSING', ?, ?
)
ON CONFLICT (
    principal_id, tenant_id, operation_id, idempotency_key
) DO NOTHING
RETURNING owner_token;
```

`?` markers are JDBC bind placeholders. Results:

- One row returned → **reserved** the new key (awaiting transaction commit).
- No row returned → **record already exists**; query the current record on the primary / suitable transaction to compare fingerprint and state.
- Error/timeout → **unknown**, fail closed; do not run business logic because ownership is unproven.

If using a database transaction, **wait for the reservation commit to succeed** before launching irreversible side effects. Never let an HTTP request run business logic merely because `executeUpdate()` returned 1 before the reserving transaction committed.

### 8.3. Reading an Existing Record

```sql
SELECT fingerprint_sha256, state, response_status,
       response_body, business_ref, expires_at
FROM payment_idempotency
WHERE principal_id = ?
  AND tenant_id = ?
  AND operation_id = ?
  AND idempotency_key = ?;
```

Interpretation:

- **Different fingerprint:** return conflict (e.g., HTTP 409), do not return old response.
- **`PROCESSING`/`NEEDS_RECONCILIATION`:** return pending/in-progress or wait boundedly, **never** start a new payment.
- **`COMPLETED`:** return stored response per policy.
- **Record not immediately visible after conflict** due to an in-flight commit/rollback or read-replica lag: re-read from the authority; **never assume ownership**.

With PostgreSQL `INSERT ... ON CONFLICT`, concurrency also depends on isolation level, row locks, and transaction visibility. Never treat a `SELECT` against a lagging read replica as authority to run business logic.

### 8.4. Atomic Outcome Update with Owner Verification

```sql
UPDATE payment_idempotency
SET state = 'COMPLETED',
    response_status = ?,
    response_body = ?,
    business_ref = ?,
    updated_at = clock_timestamp()
WHERE principal_id = ?
  AND tenant_id = ?
  AND operation_id = ?
  AND idempotency_key = ?
  AND owner_token = ?
  AND fingerprint_sha256 = ?
  AND state = 'PROCESSING';
```

Verify `rowsUpdated == 1`. If 0, ownership may have changed, state may have changed, or fingerprint mismatched; **do not return "succeeded."**

Checking the owner token provides basic **fencing** during takeover: an old worker cannot overwrite the outcome once ownership transferred. For external side effects, store-level fencing **is insufficient** if the provider lacks idempotency/fencing; reconciliation remains required.

## 9. Business Outcome and Idempotency Record Must Stay Consistent

**The most dangerous moment** is not two concurrent requests arriving together, but the server crashing **between business commit and writing the result into the idempotency store**.

```text
Reserve key → PROCESSING
Create payment P1 → COMMITTED
Process crashes
Mark COMPLETED → never ran

New retry, fresh nonce:
  idempotency record still PROCESSING
  business payment P1 already exists
```

If a worker "steals" ownership of an expired record and reruns the payment without checking for P1, it can create P2. That is why you cannot claim **exactly-once** solely from an idempotency record.

### 9.1. When Business and Idempotency Share One DB Transaction

If the payment row and idempotency completion can be written **in the same transaction**, you can design an atomic commit path:

```text
BEGIN TRANSACTION
  Lock/claim idempotency record with matching owner
  Validate fingerprint and operation
  INSERT payment (business uniqueness key, ...)
  UPDATE idempotency row to COMPLETED + business_ref + response snapshot
  INSERT outbox event if needed
COMMIT
```

Advantage: if the transaction commits, both payment and idempotency completion exist; if it rolls back, no partial payment row appears committed. Keep **reserve** and **finalize** transactions cleanly separated per policy so locks are not held across external calls.

**Never call an external payment gateway** assuming a PostgreSQL rollback will undo the transaction at the provider; database transactions are atomic only over data inside the same transaction boundary.

### 9.2. When Calling an External Payment Provider

An API moving money via a PSP, calling another REST service, or publishing events is a **distributed workflow**:

1. Reserve the idempotency key before business execution.
2. Persist intent / durable operation ID in the DB.
3. Call the provider with a **stable provider idempotency key / business reference**.
4. Upon receiving a definite result, update the business record and idempotency outcome.
5. On timeout/connection drop after the external call, mark `NEEDS_RECONCILIATION` and inspect provider state before retrying any side effect.
6. Use outbox/inbox/deduplication when message brokers are involved.

**Never mark `FAILED` and rerun the payment** just because the PSP returned HTTP 504; the provider may have succeeded while its response dropped.

### 9.3. When a Worker Hangs in `PROCESSING`

An owner TTL/lease only indicates the worker **may have died**, not that the business effect **did not happen**.

Safe recovery approach:

- Check `business_ref` or durable operation ID.
- Check related transaction state and outbox records.
- For external providers, query by provider idempotency/business key.
- Only once state is proven safe to proceed, execute takeover with **compare-and-swap / fencing token** and retry policy.
- If state cannot be verified, retain reconciliation-needed state and return pending/unavailable rather than re-executing.

**Lease expiry ≠ permission to re-execute.** This is a core invariant of an idempotency store.

## 10. Rules for Storing and Returning Completed Request Responses

An idempotency store typically retains the **committed outcome**, not merely a "key seen" boolean.

Two common policies:

1. **Store response snapshot:** save status, body, and a safe set of headers; retries return a consistent response.
2. **Store business reference:** save payment ID/status and rebuild the response from trusted source-of-truth state per contract.

Decide explicitly:

| Decision | Questions to answer |
| --- | --- |
| Which HTTP statuses are cached? | Only 2xx? 201? Terminal business 4xx? 5xx where effect occurred? |
| Which headers are replayed? | `Content-Type`, business resource location, ETag... never blindly copy `Date` or sensitive auth headers if inappropriate. |
| Request currently `PROCESSING` | Return 409/202/425 per contract, or wait with an explicit timeout. |
| Different fingerprint | Return conflict; never return an old intent's response as if payloads matched. |
| Caller lost permission since first call | Current authorization must check; never return sensitive data to an unauthorized principal. |
| Outcome too large/sensitive | Store reference instead of body; encrypt at rest, enforce retention and access controls. |
| Response carries per-attempt headers | Never unconsciously cache session tokens or stale correlation IDs. |
| Expired record | API must define whether late retries become new requests, are rejected, or look up business state. |

**Example:** once a payment is created, retries may return the same `paymentId` and current status, or the exact initial 201 response depending on the API. Most importantly: **never create a second payment** and never reveal outcomes to callers failing current authentication/authorization.

### A Safe Response Example

```json
{
  "paymentId": "pay_42",
  "orderId": "42",
  "status": "CREATED",
  "idempotencyKey": "pay-order-42"
}
```

This is a **response fixture**. The idempotency store does not need to store raw shared secrets, HMAC tags, signed nonces, or full request bodies when a fingerprint and business reference suffice.

## 11. How Long Should the Idempotency Store Retain Records?

The replay nonce store typically retains records only until **timestamps are no longer valid**, e.g., `T+P+margin`. By contrast, idempotency records live for the **business retry window** and reconciliation needs.

| Store | Key | Retention / expiry |
| --- | --- | --- |
| Replay store | `(credentialIdentity, nonce)` | At least until signed timestamp freshness expires. |
| Idempotency store | `(principal,tenant,operation,Idempotency-Key)` | Per **retry SLA**, duplicate business window, and external effect state. |
| Business payment DB | Payment/business reference | Per lifecycle, compliance, and data governance policies. |

Lesson example:

```text
Replay window:
  past=300 seconds, future=300 seconds
  nonce retention may need ~600 seconds + margin

Business retry policy:
  same Idempotency-Key can be retried for 24 hours

Idempotency record:
  must not be purged before retry policy ends
  must not be purged while operation stays PROCESSING/UNKNOWN
  retention may exceed 24 hours per policy
```

**24 hours here is only an example**, not a universal bound across all APIs/PSPs.

### Risk of Purging Records Too Early

Client retries at hour 23 after the record was cleaned up at hour 1:

```text
fresh retry nonce → passes HMAC/replay/authorization
idempotency record absent → server creates a new payment
```

That is a duplicate effect caused by bad retention. Verify deadlines against policy, monitor cleanup jobs, backups/restores, partitioning, and clock skew. Once a record expires, never **silently** treat the same key as brand new if contract or business impact forbids it; reject late retries or consult unique business keys.

### Retaining `PROCESSING` Indefinitely Is Also Unsafe

`PROCESSING` must not be cleaned up like `COMPLETED`, yet holding it forever without reconciliation stalls all retries. Emit metrics for pending age, run safe investigation/takeover services, and enforce resource limits; never bypass the lock just to "unblock" a request.

## 12. Illustrative HMAC Contract `IDEMPOTENCY-STORE-V1`

For consistent practice, this lesson uses a fixed custom contract:

```http
POST /v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-order-42
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"amount":100000,"currency":"VND"}
```

This is **not RFC 9421**; it is simply an example clarifying which inputs are signed.

### Canonical Signing Input

```text
POST
api.example.test
/v1/tenants/merchant-a/payments
orderId=42
content-type:application/json
idempotency-key:pay-order-42
x-key-id:merchant-a-k2
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_RAW_BODY_AS_64_LOWERCASE_HEX>
```

Lines are joined with LF `\n`, with no trailing LF on the overall string; the digest placeholder must be replaced with SHA-256 of the **exact raw body bytes**, not the hash of a differently serialized Java object.

```text
bytesToSign =
    UTF8("HMAC-SHA256/IDEMPOTENCY-STORE-V1\n" + canonicalRequest)

rawTag = HMAC-SHA256(secretForKeyId, bytesToSign)

X-Signature =
    "v1=" + Base64URLNoPadding(rawTag)  // 43 chars for 32 bytes
```

**Mandatory rules:**

- Idempotency key is in signed headers so attackers cannot swap keys while keeping the old tag.
- Key ID, timestamp, and nonce are also signed.
- Server computes signing input from the **actual request received at the trust boundary**, never trusting a client-sent canonical string.
- Any effect of URI/query/Content-Type/body on the business fingerprint must match how the business handler interprets them.
- Never let clients select weak algorithms/`none` via disallowed headers.
- Single-valued authentication headers must be rejected if duplicated, even with different case, before a map drops occurrences.

### Recommended Processing Order

```mermaid
flowchart TD
    A["HTTP ingress: validate method/path/headers/body limits"] --> B{"Auth headers/canonical grammar valid?"}
    B -->|No| Z1["Reject malformed"]
    B -->|Yes| C["Credential registry + HMAC verification"]
    C --> D{"Signature + credential valid?"}
    D -->|No| Z2["Reject authentication"]
    D -->|Yes| E{"Fresh timestamp?"}
    E -->|No| Z3["Reject stale"]
    E -->|Yes| F{"Atomic nonce claim?"}
    F -->|Duplicate| Z4["Reject replay"]
    F -->|Store error| Z5["Fail closed"]
    F -->|Fresh| G{"Authorization permitted?"}
    G -->|No| Z6["403 Forbidden"]
    G -->|Yes| H["Calculate stable business fingerprint"]
    H --> I{"Atomic idempotency reservation"}
    I -->|Different fingerprint| Z7["409 conflict"]
    I -->|PROCESSING| Z8["In-progress response; no new effect"]
    I -->|COMPLETED| Z9["Return stored result; no new effect"]
    I -->|OWNER| J["Business effect with durable transaction/provider key"]
    J --> K["Commit outcome/complete record safely"]
    K --> L["Return result"]
```

**Two distinct claim points:** Claiming the nonce marks the **authentication attempt**, while reserving the idempotency key marks the **business intent**. A successful nonce claim **does not** permit skipping authorization.

## 13. Java 17+: Simulated Idempotency Store, HMAC, and Logically Realistic Retries

The code below **runs offline on JDK 17+**, needing no PostgreSQL/Redis. It separates the **replay store** and **idempotency store**:

1. `LocalReplayStore` atomically claims `(keyId, nonce)` with timestamp expiry, **within one JVM only**.
2. `LocalIdempotencyStore` atomically reserves `(principal,tenant,operation,idempotencyKey)` and compares fingerprints.
3. Idempotency records have `PROCESSING` and `COMPLETED`; a fresh server-generated owner token is minted upon attempt creation.
4. Fingerprint binds method, target, query, Content-Type, and raw-body SHA-256, **excluding timestamp/nonce/key ID**.
5. Server computes HMAC over input containing key ID, idempotency key, timestamp, nonce, and body.
6. Retrying with a fresh nonce: returns `IN_PROGRESS` while `PROCESSING`; returns `REPLAYED` + old response when `COMPLETED`.
7. Same key with altered amount → `CONFLICT`, no new side effect.
8. Distinguishes verbatim attempt replay, invalid HMAC, stale timestamp, revoked key, authorization denial, and store unavailability.
9. Concurrent attempts with two fresh nonces: **one owner, one in-progress**, never creating two owners.

**Important limits:** This code only demonstrates store and verifier **semantics** and **does not execute real payments**. `complete(...)` in the demo is invoked manually to simulate business commit; production must tie completion to safe transactions and PSP reconciliation as covered in earlier sections.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class IdempotencyStoreDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST = 300L;
    private static final long FUTURE = 300L;
    private static final long NONCE_MARGIN = 60L;
    private static final String PREFIX =
            "HMAC-SHA256/IDEMPOTENCY-STORE-V1\n";
    private static final String SIGNED_HEADERS =
            "content-type;idempotency-key;"
            + "x-key-id;x-nonce;x-timestamp";
    private static final String OPERATION =
            "POST:/v1/tenants/{tenant}/payments";

    private IdempotencyStoreDemo() {}

    record Request(
            String method, String authority, String path, String query,
            String contentType, String idempotencyKey, String keyId,
            String timestamp, String nonce, byte[] rawBody,
            String signature) {
        Request {
            Objects.requireNonNull(method);
            Objects.requireNonNull(authority);
            Objects.requireNonNull(path);
            Objects.requireNonNull(query);
            Objects.requireNonNull(contentType);
            Objects.requireNonNull(idempotencyKey);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(rawBody);
            Objects.requireNonNull(signature);
            rawBody = rawBody.clone();
        }
        @Override public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    record Credential(
            String principal, String tenant,
            byte[] secret, boolean active) {
        Credential {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(tenant);
            Objects.requireNonNull(secret);
            secret = secret.clone();
        }
        @Override public byte[] secret() {
            return secret.clone();
        }
    }

    record Scope(
            String principal, String tenant, String operation,
            String idempotencyKey) {}

    enum Phase { PROCESSING, COMPLETED }

    record Stored(
            String fingerprint, Phase phase,
            String ownerToken, String response) {}

    enum ReservationKind { OWNER, IN_PROGRESS, REPLAYED, CONFLICT }

    record Reservation(ReservationKind kind, String response) {}

    interface IdempotencyStore {
        Reservation reserve(
                Scope scope, String fingerprint, String ownerToken);
        void complete(
                Scope scope, String fingerprint,
                String ownerToken, String response);
    }

    // Atomic within 1 JVM; no durability, TTL, or recovery.
    static final class LocalIdempotencyStore
            implements IdempotencyStore {
        private final ConcurrentHashMap<Scope, Stored> rows =
                new ConcurrentHashMap<>();

        @Override
        public Reservation reserve(
                Scope scope, String fingerprint, String ownerToken) {
            AtomicReference<Reservation> answer =
                    new AtomicReference<>();
            rows.compute(scope, (ignored, old) -> {
                if (old == null) {
                    answer.set(new Reservation(
                            ReservationKind.OWNER, null));
                    return new Stored(fingerprint,
                            Phase.PROCESSING, ownerToken, null);
                }
                if (!old.fingerprint().equals(fingerprint)) {
                    answer.set(new Reservation(
                            ReservationKind.CONFLICT, null));
                } else if (old.phase() == Phase.PROCESSING) {
                    answer.set(new Reservation(
                            ReservationKind.IN_PROGRESS, null));
                } else {
                    answer.set(new Reservation(
                            ReservationKind.REPLAYED, old.response()));
                }
                return old;
            });
            return answer.get();
        }

        @Override
        public void complete(
                Scope scope, String fingerprint,
                String ownerToken, String response) {
            Objects.requireNonNull(response);
            rows.compute(scope, (ignored, old) -> {
                if (old == null || old.phase() != Phase.PROCESSING
                        || !old.ownerToken().equals(ownerToken)
                        || !old.fingerprint().equals(fingerprint)) {
                    throw new IllegalStateException(
                            "Caller is not the current owner");
                }
                return new Stored(fingerprint, Phase.COMPLETED,
                        ownerToken, response);
            });
        }
    }

    interface ReplayStore {
        boolean claim(String key, long expiresAt, long now);
    }

    static final class LocalReplayStore implements ReplayStore {
        private final ConcurrentHashMap<String, Long> used =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(String key, long expiresAt, long now) {
            if (expiresAt <= now) {
                throw new IllegalStateException("Bad replay expiry");
            }
            AtomicBoolean acquired = new AtomicBoolean(false);
            used.compute(key, (ignored, previous) -> {
                if (previous == null || previous <= now) {
                    acquired.set(true);
                    return expiresAt;
                }
                return previous;
            });
            return acquired.get();
        }
    }

    enum Decision {
        NEW_OWNER, IN_PROGRESS, REPLAYED, CONFLICT,
        MALFORMED, UNAUTHENTICATED, STALE,
        REPLAY, FORBIDDEN, UNAVAILABLE
    }

    record Attempt(
            Decision decision, Scope scope, String fingerprint,
            String ownerToken, String response) {}

    private static Attempt failure(Decision decision) {
        return new Attempt(decision, null, null, null, null);
    }

    private static long parseTimestamp(String text) {
        if (!text.matches("[1-9][0-9]{9,10}")) {
            throw new IllegalArgumentException("Invalid epoch seconds");
        }
        return Long.parseLong(text);
    }

    // Contract fixed to illustrate a single endpoint.
    private static void validate(Request r) {
        if (!"POST".equals(r.method())
                || !"api.example.test".equals(r.authority())
                || !r.path().matches(
                        "/v1/tenants/[a-z0-9-]{1,32}/payments")
                || !"orderId=42".equals(r.query())
                || !"application/json".equals(r.contentType())
                || !r.idempotencyKey().matches(
                        "[A-Za-z0-9._-]{1,128}")
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !r.nonce().matches("[0-9a-f]{32}")
                || r.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid request contract");
        }
        parseTimestamp(r.timestamp());
    }

    private static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        return HEX.formatHex(MessageDigest
                .getInstance("SHA-256").digest(bytes));
    }

    private static String canonical(Request r)
            throws GeneralSecurityException {
        validate(r);
        return String.join("\n",
                r.method(),
                r.authority(),
                r.path(),
                r.query(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "x-key-id:" + r.keyId(),
                "x-nonce:" + r.nonce(),
                "x-timestamp:" + r.timestamp(),
                SIGNED_HEADERS,
                sha256Hex(r.rawBody()));
    }

    private static byte[] computeTag(byte[] secret, Request r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String signingText = PREFIX + canonical(r);
        return mac.doFinal(
                signingText.getBytes(StandardCharsets.UTF_8));
    }

    private static String encodeTag(byte[] tag) {
        if (tag.length != 32) {
            throw new IllegalArgumentException("Wrong HMAC length");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);
    }

    private static byte[] decodeTag(String text) {
        if (!text.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Signature grammar");
        }
        String encoded = text.substring(3);
        byte[] tag = Base64.getUrlDecoder().decode(encoded);
        if (tag.length != 32
                || !encoded.equals(Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(tag))) {
            throw new IllegalArgumentException(
                    "Noncanonical signature encoding");
        }
        return tag;
    }

    // Fingerprint reflects business intent only; excludes
    // keyId, nonce, timestamp, and HMAC tag of the signing attempt.
    private static String fingerprint(Request r)
            throws GeneralSecurityException {
        String canonicalBusiness = String.join("\n",
                "PAYMENT-INTENT-V1",
                r.method(),
                r.authority(),
                r.path(),
                r.query(),
                r.contentType(),
                sha256Hex(r.rawBody()));
        return sha256Hex(
                canonicalBusiness.getBytes(StandardCharsets.UTF_8));
    }

    static Request unsigned(
            String keyId, String tenant, String idKey,
            String nonce, String timestamp, String json) {
        return new Request(
                "POST", "api.example.test",
                "/v1/tenants/" + tenant + "/payments",
                "orderId=42", "application/json",
                idKey, keyId, timestamp, nonce,
                json.getBytes(StandardCharsets.UTF_8), "");
    }

    static Request sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return new Request(
                r.method(), r.authority(), r.path(), r.query(),
                r.contentType(), r.idempotencyKey(), r.keyId(),
                r.timestamp(), r.nonce(), r.rawBody(),
                encodeTag(computeTag(secret, r)));
    }

    static Request tamperBody(Request r, String json) {
        return new Request(
                r.method(), r.authority(), r.path(), r.query(),
                r.contentType(), r.idempotencyKey(), r.keyId(),
                r.timestamp(), r.nonce(),
                json.getBytes(StandardCharsets.UTF_8), r.signature());
    }

    static Attempt verifyAndReserve(
            Request r, Map<String, Credential> registry,
            ReplayStore replayDb, IdempotencyStore idemDb,
            Clock clock) {
        try {
            validate(r);
            byte[] provided = decodeTag(r.signature());
            Credential credential = registry.get(r.keyId());
            if (credential == null || !credential.active()) {
                return failure(Decision.UNAUTHENTICATED);
            }

            byte[] expected = computeTag(credential.secret(), r);
            if (!MessageDigest.isEqual(expected, provided)) {
                return failure(Decision.UNAUTHENTICATED);
            }

            long signedAt = parseTimestamp(r.timestamp());
            long now = clock.instant().getEpochSecond();
            if (signedAt < now - PAST
                    || signedAt > now + FUTURE) {
                return failure(Decision.STALE);
            }
            if (!replayDb.claim(
                    r.keyId() + ":" + r.nonce(),
                    signedAt + PAST + NONCE_MARGIN, now)) {
                return failure(Decision.REPLAY);
            }

            // Tenant resource must correspond to the authenticated principal.
            if (!r.path().equals("/v1/tenants/"
                    + credential.tenant() + "/payments")) {
                return failure(Decision.FORBIDDEN);
            }

            Scope scope = new Scope(
                    credential.principal(), credential.tenant(),
                    OPERATION, r.idempotencyKey());
            String fp = fingerprint(r);
            String owner = UUID.randomUUID().toString();
            Reservation reservation =
                    idemDb.reserve(scope, fp, owner);

            return switch (reservation.kind()) {
                case OWNER -> new Attempt(
                        Decision.NEW_OWNER, scope, fp, owner, null);
                case IN_PROGRESS -> failure(Decision.IN_PROGRESS);
                case CONFLICT -> failure(Decision.CONFLICT);
                case REPLAYED -> new Attempt(
                        Decision.REPLAYED, scope, fp, null,
                        reservation.response());
            };
        } catch (IllegalArgumentException malformed) {
            return failure(Decision.MALFORMED);
        } catch (GeneralSecurityException cryptoFailure) {
            return failure(Decision.UNAVAILABLE);
        } catch (RuntimeException storeFailure) {
            return failure(Decision.UNAVAILABLE); // Fail closed.
        }
    }

    private static void expect(
            Decision actual, Decision expected) {
        if (actual != expected) {
            throw new AssertionError(
                    "Expected " + expected + " but got " + actual);
        }
    }

    public static void main(String[] args) throws Exception {
        // Public fixture keys. Never use in production.
        byte[] key1 = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] key2 = HEX.parseHex(
                "f0e0d0c0b0a090807060504030201000"
              + "ffeeddccbbaa99887766554433221100");

        // Two credentials during key rotation sharing the same
        // principal and tenant -> same idempotency scope.
        Map<String, Credential> registry = Map.of(
                "merchant-a-k1",
                new Credential("principal-A", "merchant-a",
                        key1, true),
                "merchant-a-k2",
                new Credential("principal-A", "merchant-a",
                        key2, true));
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC);

        LocalIdempotencyStore idem = new LocalIdempotencyStore();
        LocalReplayStore nonceDb = new LocalReplayStore();
        String json = "{\"amount\":100000,\"currency\":\"VND\"}";

        Request first = sign(unsigned(
                "merchant-a-k1", "merchant-a",
                "pay-order-42",
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "1767225600", json), key1);
        Attempt a = verifyAndReserve(
                first, registry, nonceDb, idem, fixed);
        expect(a.decision(), Decision.NEW_OWNER);

        // Same business intent with a NEW nonce and NEW HMAC tag.
        Request retryDuringProcessing = sign(unsigned(
                "merchant-a-k1", "merchant-a",
                "pay-order-42",
                "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                "1767225601", json), key1);
        expect(verifyAndReserve(retryDuringProcessing,
                registry, nonceDb, idem, fixed).decision(),
                Decision.IN_PROGRESS);

        // Business effect/commit simulated via complete() with owner.
        idem.complete(a.scope(), a.fingerprint(),
                a.ownerToken(), "201 CREATED payment=pay_42");

        Request retryAfterCompletion = sign(unsigned(
                "merchant-a-k1", "merchant-a",
                "pay-order-42",
                "cccccccccccccccccccccccccccccccc",
                "1767225602", json), key1);
        Attempt replayed = verifyAndReserve(
                retryAfterCompletion, registry, nonceDb, idem, fixed);
        expect(replayed.decision(), Decision.REPLAYED);
        if (!"201 CREATED payment=pay_42".equals(
                replayed.response())) {
            throw new AssertionError("Cached outcome changed");
        }

        // Same Idempotency-Key but different amount -> CONFLICT.
        Request changedIntent = sign(unsigned(
                "merchant-a-k1", "merchant-a",
                "pay-order-42",
                "dddddddddddddddddddddddddddddddd",
                "1767225603",
                "{\"amount\":900000,\"currency\":\"VND\"}"), key1);
        expect(verifyAndReserve(changedIntent,
                registry, nonceDb, idem, fixed).decision(),
                Decision.CONFLICT);

        // Replay of the same signing attempt is rejected
        // BEFORE consulting idempotency result.
        expect(verifyAndReserve(first, registry,
                nonceDb, idem, fixed).decision(), Decision.REPLAY);

        // Body changed but old tag: authentication fails; no new owner.
        expect(verifyAndReserve(tamperBody(first,
                "{\"amount\":900000}"), registry,
                new LocalReplayStore(), idem, fixed).decision(),
                Decision.UNAUTHENTICATED);

        // Key rotation: k2 signs a fresh request, but same principal/
        // tenant/operation/idempotency key -> same completed outcome.
        Request afterRotation = sign(unsigned(
                "merchant-a-k2", "merchant-a",
                "pay-order-42",
                "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
                "1767225604", json), key2);
        expect(verifyAndReserve(afterRotation,
                registry, nonceDb, idem, fixed).decision(),
                Decision.REPLAYED);

        // Credential A signed request targeting another tenant.
        Request unauthorized = sign(unsigned(
                "merchant-a-k1", "merchant-b",
                "pay-other-tenant",
                "ffffffffffffffffffffffffffffffff",
                "1767225600", json), key1);
        expect(verifyAndReserve(unauthorized, registry,
                nonceDb, idem, fixed).decision(), Decision.FORBIDDEN);

        // Correctly signed but old timestamp.
        Request stale = sign(unsigned(
                "merchant-a-k1", "merchant-a", "pay-stale",
                "11111111111111111111111111111111",
                "1767225299", json), key1);
        expect(verifyAndReserve(stale, registry,
                nonceDb, idem, fixed).decision(), Decision.STALE);

        // Revoked key must not retrieve cached result.
        Map<String, Credential> revoked = Map.of(
                "merchant-a-k1",
                new Credential("principal-A", "merchant-a",
                        key1, false));
        expect(verifyAndReserve(first, revoked,
                new LocalReplayStore(), idem, fixed).decision(),
                Decision.UNAUTHENTICATED);

        // Idempotency store outage must fail closed.
        IdempotencyStore broken = new IdempotencyStore() {
            @Override
            public Reservation reserve(
                    Scope scope, String fp, String owner) {
                throw new IllegalStateException("Store unavailable");
            }
            @Override
            public void complete(
                    Scope scope, String fp,
                    String owner, String response) {
                throw new IllegalStateException("Store unavailable");
            }
        };
        Request outage = sign(unsigned(
                "merchant-a-k1", "merchant-a", "pay-outage",
                "22222222222222222222222222222222",
                "1767225600", json), key1);
        expect(verifyAndReserve(outage, registry,
                new LocalReplayStore(), broken, fixed).decision(),
                Decision.UNAVAILABLE);

        // Two distinct signed attempts race for ONE idempotency owner.
        LocalIdempotencyStore racingIdem =
                new LocalIdempotencyStore();
        LocalReplayStore racingReplay =
                new LocalReplayStore();
        Request r1 = sign(unsigned(
                "merchant-a-k1", "merchant-a", "pay-race",
                "33333333333333333333333333333333",
                "1767225600", json), key1);
        Request r2 = sign(unsigned(
                "merchant-a-k1", "merchant-a", "pay-race",
                "44444444444444444444444444444444",
                "1767225600", json), key1);

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch go = new CountDownLatch(1);
        Callable<Decision> t1 = () -> {
            ready.countDown();
            go.await();
            return verifyAndReserve(r1, registry, racingReplay,
                    racingIdem, fixed).decision();
        };
        Callable<Decision> t2 = () -> {
            ready.countDown();
            go.await();
            return verifyAndReserve(r2, registry, racingReplay,
                    racingIdem, fixed).decision();
        };
        try {
            Future<Decision> f1 = pool.submit(t1);
            Future<Decision> f2 = pool.submit(t2);
            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Tasks not ready");
            }
            go.countDown();
            Decision d1 = f1.get(5, TimeUnit.SECONDS);
            Decision d2 = f2.get(5, TimeUnit.SECONDS);
            if (!((d1 == Decision.NEW_OWNER
                    && d2 == Decision.IN_PROGRESS)
                    || (d2 == Decision.NEW_OWNER
                    && d1 == Decision.IN_PROGRESS))) {
                throw new AssertionError("Atomic reservation race failed");
            }
        } finally {
            go.countDown();
            pool.shutdownNow();
        }

        System.out.println(
                "PASS: HMAC + nonce + idempotency store semantics");
    }
}
```

Save the file as `IdempotencyStoreDemo.java` and run with JDK 17+:

```bash
javac IdempotencyStoreDemo.java
java IdempotencyStoreDemo
```

If all assertions pass when you run it, the program prints:

```text
PASS: HMAC + nonce + idempotency store semantics
```

### 13.1. Why Does the Demo Not Create a Real Payment?

`idem.complete(...)` in the demo **only transitions state in memory**, without tying to a DB transaction or external PSP. Hence:

- It tests the **API contract and local atomicity** of reservations.
- It **does not prove exactly-once business effects** or crash durability.
- `ConcurrentHashMap` is shared only within one JVM; it must **never** be used as an idempotency DB across multiple pods.
- There is no TTL, record cleanup, background reconciliation, HTTP server, persistent payment, distributed lock, or rollback semantics.
- `UUID.randomUUID()` creates an illustrative server-side owner token; production requires ownership/fencing compatible with transactions and the threat model.

**Never deploy this local class directly for real payments.** Replace it with DB transactions/unique constraints and test failover, recovery, and provider idempotency.

### 13.2. Why Does the Verifier Resolve the Principal Before Looking Up the Response?

Because cached responses may hold sensitive data. `Idempotency-Key` is not an access token. In the demo, revoked credentials are rejected before querying the store; identical keys across different principals/tenants have separate scopes.

### 13.3. Why Does a Retry with a Fresh Nonce Still Match the Fingerprint?

`fingerprint` intentionally excludes `X-Timestamp`, `X-Nonce`, `X-Key-Id`, and `X-Signature`. Those belong to the **signing attempt**, which may change on retry. Meanwhile, body, query, operation, tenant, and Content-Type stay the same.

Adding the nonce to the fingerprint would cause valid retries to conflict. Omitting amount from the fingerprint would wrongly merge two different-value operations.

## 14. Java Client: Retrying Properly When HMAC, Nonce, and Idempotency Coexist

A payment-sending SDK must separate two concepts:

- **Operation identity:** the idempotency key generated **once per business intent**, retained across retries of the same operation.
- **Signing attempt identity:** timestamp, nonce, and signature generated **fresh for every attempt that may be sent to the server**.

Pseudocode:

```java
String idempotencyKey = createOperationId(); // Once per intent.
byte[] body = serializePaymentToStableBytes(payment);

for (int attempt = 0; attempt < maxAttempts; attempt++) {
    String timestamp = Long.toString(
            Instant.now(clock).getEpochSecond());
    String nonce = nonceFactory.newHex128(); // Fresh per attempt.

    // Freeze method, URI, headers, raw body before HMAC.
    SignedRequest request = signHttpRequest(
            "POST",
            paymentUri,
            idempotencyKey,
            timestamp,
            nonce,
            body,
            currentCredential
    );

    Response response = send(request);
    if (response.isTerminal()) {
        return response;
    }

    // Retry only on policy-permitted errors.
    // Do not change idempotencyKey or business fingerprint.
    backoffWithJitter();
}
```

This is **illustrative pseudocode**, not a standalone-compilable Java program; the application functions are left undefined. Real code needs bounded retry counts, timeouts, circuit breakers, server backpressure, `Retry-After` handling, and `PROCESSING`/`UNKNOWN` state handling.

### Common Retry Mistakes

| Mistake | Consequence | Right way |
| --- | --- | --- |
| Generating a **new idempotency key** on every retry. | Each attempt is a distinct business intent in the store; can create multiple payments. | Keep one key for the same operation. |
| Retrying the exact signed request with the same nonce. | Replay store rejects; never reaches idempotency lookup. | Create fresh nonce/timestamp/signature if the request may have been received. |
| Retrying with a different body and the same key. | Fingerprint conflict. | Keep the same business intent or create a new operation after resolving the conflict. |
| Retrying blindly on status 500 without checking unknown outcomes. | May already have committed payment before timeout. | Rely on idempotency/reconciliation and error policy. |
| Switching key ID to a new credential and changing idempotency scope. | Rotation can cause duplicates. | Scope by stable principal/tenant/operation. |
| Signing before the HTTP client serializes the body. | HMAC mismatch. | Serialize/freeze body first, then sign. |
| Changing path/query via auto-redirect. | Signature for old target is no longer valid. | Never auto-forward credentials/signatures to another target; re-sign under controls. |

## 15. Key Rotation: Idempotency Must Survive Secret Changes

Scenario:

```text
Attempt 1:
  keyId = merchant-a-k1
  principal = merchant-A
  idemKey = pay-order-42
  nonce = N1
  payment P1 was created

After rotation:
  keyId = merchant-a-k2
  principal = merchant-A
  idemKey = pay-order-42
  nonce = N2
  client signs with new secret
```

If the idempotency key in the database were `(keyId, idemKey)`, the next send would miss the old record and create P2. Instead choose:

```text
(principal=merchant-A,
 tenant=merchant-a,
 operation=POST:/payments,
 idemKey=pay-order-42)
```

When HMAC with k2 passes and the authenticated principal matches the same business identity, the retry retrieves P1. **Key rotation must never reset idempotency history**.

However, distinguish carefully:

- If credential k1 was revoked, a **new request using k1** is still rejected; never access cached responses with a revoked key.
- If the user/tenant genuinely changed ownership or scope, never reuse an old record merely because the key string matches.
- If two key IDs are credential aliases, design the replay nonce namespace without opening bypasses, while keeping the idempotency scope tied to **logical principal/operation**.
- Secret manager and credential registry must select the right key and check HMAC before looking up results.

Java's `Mac.reset()` **does not change the secret**; key rotation requires calling `Mac.init(newKey)` or creating a new `Mac` instance.

## 16. Proxies/Gateways and Idempotency Store Boundaries

An API might deploy as:

```mermaid
flowchart LR
    C["Client creates Idempotency-Key + HMAC"] --> G["API Gateway"]
    G --> V["HMAC verifier + replay protection"]
    V --> A["Authorization"]
    A --> I["Idempotency reservation DB"]
    I --> B["Payment transaction / outbox"]
    B --> P["Provider / downstream"]
```

**Store placement:** Place the idempotency decision close to the business transaction or inside a workflow with authority to verify business outcomes. A gateway can verify HMAC and nonces, yet a simple gateway response cache **is insufficient** to prevent duplicate payments if a downstream effect commits before the gateway writes its cache.

| Scenario | Risk | Control |
| --- | --- | --- |
| Gateway strips `Idempotency-Key`. | Backend treats request as new/unkeyed operation. | Fail closed per endpoint contract; preserve signed headers. |
| Gateway changes key after client signed. | HMAC mismatch. | Do not alter covered headers after signing. |
| Duplicate `Idempotency-Key`, headers differing in case. | Verifier/backend pick different first/last values. | Reject at ingress before framework merges headers. |
| Proxy rewrites URI/query. | Client signed different target; business fingerprint differs. | Lock logical operation/target at trust boundary. |
| Gateway re-serializes body. | Raw body fingerprint changes or handler parses differently. | Sign/fingerprint the exact representation business uses. |
| Gateway verifies HMAC then backend accepts caller-spoofed principal. | Can read another customer's store response. | Strip/overwrite trusted identity headers; protect internal channel. |
| Two API pods use local idempotency caches. | Both pods see key absent and create two effects. | Shared authoritative atomic DB/store. |
| Multi-region eventual replication. | Both regions reserve key before syncing. | Consistent owner / strongly consistent claim or fenced routing. |
| HTTP/1.1 → HTTP/2. | Header framing/case changes. | Canonical signing over semantic components, not raw framing. |
| Direct call to business service bypassing gateway. | Bypasses HMAC, replay, and permissions. | Secure internal paths; enforce authn/authz at trust boundary. |

**A request must be processed using the exact data protected by the verifier.** If the gateway signs/verifies amount A while the business handler parses amount B due to a parser differential, the idempotency fingerprint also risks recording the wrong intent.

## 17. Error Handling: A Valid Duplicate Is Not an Authentication Error

Different errors require different decisions.

| Situation | Meaning | Applicable response |
| --- | --- | --- |
| Invalid HMAC, revoked credential | Caller not validly authenticated. | Appropriate auth error, usually 401 per contract. |
| Replayed nonce | Exact same signed attempt reused. | Replay/auth error per policy; never bypass into cached response. |
| Principal lacks permission | Authenticated but unauthorized. | 403 or corresponding access policy. |
| Missing/malformed idempotency key | Violates endpoint contract. | 400/4xx per API. |
| Same key, different fingerprint | Conflicting business intent. | **`409 Conflict`** is a common choice. |
| Same key/fingerprint currently `PROCESSING` | Another owner is processing. | `202`, `409`, or in-progress response with `Retry-After` per policy. |
| Same key/fingerprint `COMPLETED` | Valid retry. | Return stored outcome/reference; do not run a new payment. |
| Idempotency store/DB unavailable | Cannot guarantee no duplicate effect. | `503`/appropriate service error, **fail closed**. |
| External provider timeout, unknown effect | Unclear whether payment occurred. | Pending/reconciliation; do not initiate a new effect. |
| Rate limit exceeded | Resource/abuse throttling. | `429` and suitable retry policy. |

**Note:** HTTP `401` is tied to HTTP authentication challenges (`WWW-Authenticate`) under HTTP semantics. Custom `X-Signature` headers need clear response/challenge contracts; this table is a suggestion, not an absolute rule for all APIs.

### Never Leak Cached Outcomes Before Authorization

Even when `Idempotency-Key` is hard to guess, it **is not an access token**. An attacker lacking a valid HMAC or a principal whose permissions were revoked must never use the key to retrieve:

```json
{"paymentId":"pay_42","recipient":"sensitive-account"}
```

Returning responses should check **principal, tenant, resource, and current permissions** per policy. Public error messages must not reveal key existence for other tenants.

## 18. When the Store Fails: Fail Closed and Inspect Ambiguous States

### 18.1. Database Timeout Before Reservation

Unknown whether a record exists → **do not execute business logic**. Never fall back to a per-pod in-memory map, and never treat a timeout as "record absent."

### 18.2. Timeout After Reservation

The database may have recorded `PROCESSING` even though the caller missed the response. The current request must not declare itself owner when reservation outcome is unclear. Retries with fresh nonces can check status; recovery must identify the legitimate owner.

### 18.3. Timeout After External Effect

The provider may have created the payment while the response dropped. The idempotency record may still say `PROCESSING`. Retain a reliable `businessRef`/`providerKey` to reconcile; never blindly re-issue the effect.

### 18.4. Failover or Lost Acknowledged Write

If the database acknowledged reservation/`COMPLETED` yet the new primary after failover lacks the record, a duplicate can appear as a new request. **Durability and consistency across failover are part of the idempotency guarantee**. Test real topologies and fail closed whenever store state is untrustworthy.

### 18.5. Data Expiry and Backup Restores

Restoring an old backup can wipe recent completed records within the retry window. Systems need recovery/reconciliation from business truth, policies to pause processing if needed, and safeguards against blindly treating lost keys as new operations.

## 19. Complete Idempotency Store Testing Matrix

The test suite must span **signer/store unit tests**, database integration, multi-instance concurrency, end-to-end gateway tests, and recovery/failover in permitted environments. Use fixtures free of production secrets.

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | Valid HMAC POST, fresh nonce, new idempotency key. | Atomically reserve `OWNER` before business effect. |
| 2 | Same idempotency key/fingerprint after `COMPLETED`, fresh nonce. | `REPLAYED`/stored outcome; no new effect. |
| 3 | Same key/fingerprint while `PROCESSING`, fresh nonce. | `IN_PROGRESS`, no second owner. |
| 4 | Same key, different body amount, valid new HMAC. | `CONFLICT`, no payment created. |
| 5 | Same key, different recipient/currency. | `CONFLICT` when fields belong to fingerprint. |
| 6 | Same key, different tenant. | Separate scope; distinct authz/tenant policy, no data leak. |
| 7 | Two principals use the same key string. | No record collision if scoped by principal. |
| 8 | Same key, different operation. | Intents not merged; operation is part of scope. |
| 9 | Missing idempotency key. | Rejected per endpoint contract. |
| 10 | Oversized key, Unicode/control chars outside grammar. | Rejected early; store untouched. |
| 11 | Two `Idempotency-Key` headers, even differing in case. | Reject duplicates at ingress. |
| 12 | Idempotency key altered while keeping HMAC tag. | Reject authentication; key is signed. |
| 13 | Body altered while keeping HMAC tag. | Reject authentication; no reservation. |
| 14 | Method/path/query altered keeping tag. | Reject HMAC/contract. |
| 15 | Signature invalid Base64URL or non-contract padding. | Reject malformed/authentication. |
| 16 | Credential revoked, caller knows old idempotency key. | Reject authentication; no cached response returned. |
| 17 | Authenticated principal lacks tenant permission. | Reject authorization before idempotency lookup/response. |
| 18 | Exact request replay with same nonce. | Replay store rejects before touching idempotency operation. |
| 19 | Retry same business intent with fresh nonce, timestamp/HMAC. | Reaches idempotency store and gets old outcome. |
| 20 | Stale timestamp despite `COMPLETED` idem record. | Reject freshness; never use store to bypass. |
| 21 | Timestamp/nonce altered keeping old tag. | HMAC mismatch. |
| 22 | Two concurrent requests on one JVM, same idem scope/key. | Exactly one `OWNER`. |
| 23 | Two API pods sharing DB unique primary key. | Only one reservation commits successfully. |
| 24 | Non-atomic `SELECT` then `INSERT` without unique constraint. | Concurrency test catches double-owner bug. |
| 25 | PostgreSQL `ON CONFLICT DO NOTHING RETURNING`. | 1 owner; loser reads state/fingerprint from authority. |
| 26 | Read-replica lag after conflict. | Never infer key absent to execute business logic. |
| 27 | Different fingerprint while record is `PROCESSING`. | `CONFLICT`, does not take ownership. |
| 28 | Different fingerprint while record is `COMPLETED`. | `CONFLICT`, does not return old response as same intent. |
| 29 | Same fingerprint despite differing timestamp/nonce/keyID. | Same business intent recognized properly. |
| 30 | JSON with different whitespace/field order under raw-body fingerprint. | `CONFLICT` per raw-byte contract on same key. |
| 31 | Custom-designed semantic JSON fingerprint. | Cross-language canonical fixtures match; ambiguous duplicate fields rejected. |
| 32 | `Content-Type` header changed with same body. | Signature/fingerprint/policy catches interpretation change. |
| 33 | Payment commit and idempotency `COMPLETED` in one transaction. | Atomic outcome under DB semantics. |
| 34 | Payment commits, app crashes before marking `COMPLETED`. | Recover/reconcile, do not create P2. |
| 35 | App crashes after reserve, before business execution. | `PROCESSING` recovers safely without blind re-execution. |
| 36 | Lease expires while external call outcome unclear. | No takeover without fencing/reconciliation. |
| 37 | Stale worker calls `complete` after owner changed. | Rejected by owner token/fencing. |
| 38 | Provider times out after executing transaction. | Never auto-retry side effect with a different key. |
| 39 | Provider supports stable idempotency key. | Same provider key across retries; business reconciles. |
| 40 | Duplicate event from message broker. | Inbox/outbox/consumer idempotency blocks duplicate effects. |
| 41 | Idempotency record still within retention when cleanup runs. | Not deleted; late retries still recognized. |
| 42 | Completed record expires per documented policy. | System enforces clear late-retry policy. |
| 43 | `PROCESSING` unfinished past TTL threshold. | Neither purged nor blindly rerun; alert and reconcile. |
| 44 | Key rotation k1→k2, same principal/tenant/operation/key. | Finds stored outcome, does not create P2. |
| 45 | k1 revoked, request uses k1 to fetch response. | Reject authentication. |
| 46 | Key aliases for same principal, different key IDs. | Scope ignores alias text, does not duplicate. |
| 47 | Gateway drops/alters signed `Idempotency-Key`. | Reject or fail contract, no bypass. |
| 48 | Gateway rewrites path/query causing fingerprint mismatch. | Test catches mismatch and protects business target. |
| 49 | HTTP/1.1↔HTTP/2, header name casing changes. | Canonical HMAC/idempotency input stays consistent. |
| 50 | Store unavailable/timeout during reserve. | Fail closed, do not create payment. |
| 51 | Store times out after insert committed yet unacked. | Never assume requester became owner. |
| 52 | Failover loses acknowledged idempotency write. | Chaos test detects risk; fix durability/consistency policy. |
| 53 | Old backup restore loses completed record. | Reconcile from business truth, do not blindly rerun. |
| 54 | Two-region eventual replication both reserve key. | Test catches double-owner; require single authority/consistency. |
| 55 | Cached duplicate result holds sensitive info. | Re-check current authorization; never leak response. |
| 56 | Response contains per-attempt headers. | Never replay stale tokens/correlation IDs. |
| 57 | Retry POST with same idem key and increasing backoff. | Business intent unchanged; `Retry-After` and retry budget honored. |
| 58 | Different idempotency key for same business order. | Contract needs business uniqueness if required; store cannot auto-merge. |
| 59 | Replay store error while idem record is `COMPLETED`. | Never use idem cache to bypass replay/authentication. |
| 60 | Business 403 despite valid signature/nonce. | Never create idempotency record or side effect before authz. |

### Mandatory Assertions in Concurrency Tests

Do not assert HTTP status alone:

- **One** owner record reserved and committed per scoped idempotency key.
- Remaining concurrent requests do not initiate a second payment.
- Replayed responses match `businessRef` or snapshot per contract.
- Different fingerprints must conflict **whether the record is `PROCESSING` or `COMPLETED`**.
- Invalid HMAC / replayed nonce / stale / forbidden requests create no reservations.
- DB timeouts / unknown commits never fall back to creating a payment.
- Across crashes and takeovers, **zero** duplicate external effects occur.
- Key rotation preserves the idempotency scope, while revoked credentials cannot access results.
- Expiry/cleanup never deletes records before the retry window or recovery finishes.

## 20. Observability and Capacity Planning for the Idempotency Store

Do not track record counts alone. Useful metrics:

| Metric | What it detects |
| --- | --- |
| `idempotency_reserve_owner_total` | Rate of new business intents. |
| `idempotency_replayed_total` | Rate of retries receiving stored results. |
| `idempotency_in_progress_total` | Duplicate requests arriving while owner still runs. |
| `idempotency_conflict_total` | Clients reusing keys for different payloads or fingerprint bugs. |
| `idempotency_store_unavailable_total` | DB errors, timeouts, partitions, fail-closed events. |
| `idempotency_processing_age_seconds` | Stuck `PROCESSING` records needing reconciliation. |
| `idempotency_reconciliation_pending` | Unknown external effects awaiting resolution. |
| `idempotency_retention_expired_total` | Cleanup volume and out-of-SLA late retries. |
| `idempotency_owner_takeover_total` | Recoveries/takeovers needing audit and fencing checks. |
| `idempotency_response_bytes` | Storage pressure and response retention cost. |

Estimating live records:

\[
\text{activeRecords} \approx \text{newBusinessIntentsPerSecond} \times \text{retentionSeconds}
\]

Example: 50 new intents/second retained for 24 hours (86,400 seconds) → roughly **4.32 million records** before metadata, indexes, and replication. Retry rates generally do not add new records; **each new business intent** occupies one additional scope/key.

If records store full responses, capacity also scales with bytes per outcome. Plan partitioning/cleanup, indexing, access controls, encryption, and backups. **Never use random eviction to drop records still inside the retry window.**

### Logging and Data Safety

- Never log shared secrets or full HMAC tags.
- Avoid logging raw bodies/payment details or full idempotency keys if key exposure raises customer-correlation risk.
- You may log salted/partitioned hashes of scoped keys, correlation IDs, phase, decision, and latency.
- Internally distinguish `auth_failure`, `nonce_replay`, `idempotency_conflict`, `in_progress`, `store_unavailable`, and `forbidden`.
- Block unauthorized callers/tenants from querying another party's records.

## 21. Dangerous Anti-Patterns

| Anti-pattern | Why wrong | Replacement |
| --- | --- | --- |
| Treating valid HMAC as guaranteeing POST won't repeat. | Two attempts with distinct nonces both authenticate. | Separate idempotency store. |
| Using nonce as idempotency key. | Nonce must change on retry. | Stable operation idempotency key. |
| Including timestamp/nonce in business fingerprint. | Every valid retry yields a different fingerprint. | Fingerprint only data affecting business intent. |
| Using `Idempotency-Key` alone as global DB key. | Collisions/response leaks across customers. | Scope by trusted principal/tenant/operation. |
| Using raw key ID as sole scope. | Key rotation creates a new record for the same operation. | Stable authenticated business identity. |
| Looking up cached response before HMAC/authorization. | Data leaks by guessing keys. | Authn + replay + authz before querying. |
| Two threads `SELECT` absent then both execute business logic. | Double payment before DB reports conflict. | Atomic reserve before side effects. |
| Caching response only after payment completes, no reserve. | Two requests both run before cache fills. | `PROCESSING` state + ownership. |
| Seeing `PROCESSING` timeout and running payment again. | External effect may have committed. | Reconcile/fencing/provider idempotency. |
| Auto-deleting `PROCESSING` on a short TTL. | Loses ownership, causes duplicate effects. | State-machine recovery based on business truth. |
| Treating DB insert success pre-commit as certain ownership. | Transaction can roll back. | Wait for commit / atomic transaction semantics. |
| Running payment anyway when DB is unavailable "for speed." | Loses duplicate protection. | Fail closed. |
| Using local map across multiple pods. | Two pods both elect themselves owners. | Shared authoritative DB/consistency. |
| Two active-active regions with eventual sync reserving keys. | Both regions accept the same key. | Single authority or proven consistency. |
| Caching all 500 errors identically. | Can mask unknown commits or block recovery. | Error taxonomy, terminal/unknown outcome policies. |
| Caching full sensitive responses indefinitely. | Data leakage and storage bloat. | Response refs, encryption, retention/access controls. |
| Equating idempotency with exactly-once external calls. | Network/PSP side effects sit outside the DB transaction. | Provider keys, outbox/reconciliation, business uniqueness. |

## 22. Practical Exercises

### Exercise A — Designing Scope and Fingerprint

For `POST /v1/tenants/A/payments?orderId=42` with body:

```json
{"amount":100000,"currency":"VND","recipient":"acct-1"}
```

Define the store key and fingerprint so that:

- Retries with fresh nonces/timestamps produce the same fingerprint.
- Key rotation k1→k2 for the same principal still finds the old record.
- Changing amount, recipient, currency, tenant, `orderId`, or operation is never treated as the same intent.
- Client B cannot fetch A's response merely by sending the same `Idempotency-Key`.

**Pass criteria:** Scope includes principal/tenant/operation, fingerprint binds business fields, HMAC signs both key and request, authorization is never skipped.

### Exercise B — Atomic Reservation with PostgreSQL

Use the schema and `INSERT ... ON CONFLICT DO NOTHING RETURNING` so two JDBC clients race to reserve one scoped key.

**Pass criteria:** only one transaction reserves successfully; the loser reads fingerprint/state and does not call the payment service. Timeout/`SQLException` outcomes are never treated as an absent record.

### Exercise C — Crash Recovery

Simulate:

```text
1. Idempotency state = PROCESSING
2. Payment provider recorded the external transaction
3. Server crashes before updating COMPLETED
4. Client retries with fresh nonce, same idempotency key
```

Design a recovery job querying business reference / provider key, verifying owner fencing, updating the outcome, and returning the same payment ID.

**Pass criteria:** no second payment regardless of where the server crashes; if the effect cannot be verified, never blindly re-execute.

### Exercise D — Retry Through Gateway and Key Rotation

Given a client using k1, a gateway verifying HMAC and nonce before forwarding to the backend. Between attempts, the client rotates to k2.

Verify:

- Gateway does not alter signed `Idempotency-Key`, or must re-sign under an explicit contract.
- Retry with k2 carries a fresh nonce/tag while principal stays the same merchant.
- Backend idempotency store returns the completed k1 attempt's result.
- Revoked k1 can no longer access responses; unauthorized client B cannot fetch A's record.

**Pass criteria:** authentication, replay, authorization, and idempotency have independent assertions, with no gateway bypasses.

### Exercise E — Concurrency and Multi-Region Testing

Generate 100 requests with the same idempotency key/fingerprint, each properly signed with a **distinct nonce**. Dispatch concurrently across multiple pods/regions.

**Pass criteria:** one new owner, remaining requests in-progress/replayed; business side effect created exactly once. Simulated network partitions/failovers must never create two owners; if unguaranteeable, fail closed.

## 23. Self-Check Questions

**Question 1.** Why cannot the replay database replace the idempotency store?

*Answer:* The replay database blocks the same nonce of a single attempt; valid retries have a fresh nonce and fresh tag, yet represent the same business operation. The idempotency store recognizes intent via a stable key and fingerprint.

**Question 2.** May `Idempotency-Key` change when a client retries a timed-out POST?

*Answer:* No for the same business intent. Keep the same key and fingerprint, while generating a fresh timestamp, nonce, and signature for the signing attempt.

**Question 3.** Why must `Idempotency-Key` be HMAC-signed?

*Answer:* So attackers or untrusted proxies cannot alter the business identifier while reusing the old HMAC tag.

**Question 4.** Why not scope the idempotency store solely by `X-Key-Id`?

*Answer:* Key IDs change on rotation; the same principal/tenant/operation could accidentally create two namespaces and two payments. Scope by the stable identity resolved after authentication.

**Question 5.** What must happen for two requests with the same key yet different amounts?

*Answer:* Fingerprints differ → conflict; never run a new payment and never return the old response as if it were the same business intent.

**Question 6.** Why is the `PROCESSING` state needed before a response exists?

*Answer:* If you write responses only after business execution finishes, two concurrent requests can both create payments before the store contains any record.

**Question 7.** Is `SELECT` absent then `INSERT` enough to guarantee a single owner?

*Answer:* Not without atomic reservation / unique constraints / transactions. Two concurrent requests can both see absent and both run business logic.

**Question 8.** When the same key/fingerprint is `PROCESSING`, may the second request call the PSP?

*Answer:* No. It must wait, receive an in-progress response, or participate in fenced/reconciled recovery per policy—never run the side effect a second time.

**Question 9.** If the payment committed yet the server crashed before marking `COMPLETED`, may you delete the idempotency row and retry?

*Answer:* No. You must reconcile the already-occurred business effect, update the outcome, and rely on provider idempotency/transaction state to avoid creating a second payment.

**Question 10.** Why should an idempotency record not share the nonce freshness window's TTL?

*Answer:* Clients can retry hours later, whereas nonces need retention for only a few minutes. Idempotency retention depends on retry SLAs and business-effect lifecycles.

**Question 11.** Can a cached response be returned to an unauthenticated client simply because it knows the key?

*Answer:* No. HMAC, replay/freshness, and current authorization must be verified before querying/returning sensitive outcomes.

**Question 12.** Does `Mac.reset()` automatically switch to secret k2 after key rotation?

*Answer:* No. You must initialize with the new secret or create a new `Mac` instance. Meanwhile, the idempotency scope can preserve the same principal as keys rotate.

**Question 13.** Does an idempotency store guarantee every external PSP call executes exactly once across a distributed network?

*Answer:* Not by itself. It requires provider idempotency keys, durable state, reconciliation/fencing, and/or outboxes depending on architecture.

**Question 14.** When the idempotency DB loses connectivity, should you still create a payment if HMAC and nonce passed?

*Answer:* Not on an endpoint requiring idempotency. You cannot prove it is not a duplicate retry, so fail closed / return 503 per policy.

**Question 15.** Should the fingerprint include the nonce?

*Answer:* No. Nonces change on every signing attempt; putting them in the fingerprint makes every valid retry mismatch. However, nonces **must** be HMAC-signed and checked separately by the replay store.

**Question 16.** Does HTTP 409 always mean "same key, different fingerprint"?

*Answer:* Not necessarily. An API may use 409 for in-progress operations or resource conflicts. Provide clear error codes/contracts so clients know whether to retry with the same key.

---

## References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): meaning of safe/idempotent HTTP methods, status codes, and authentication.
- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC with secret keys; does not by itself provide idempotency.
- [RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests for HMAC-SHA256.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): path/query and percent-encoding affecting business fingerprints.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): HTTP signing standard distinct from custom `IDEMPOTENCY-STORE-V1`.
- [RFC 4648 — Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): hex and Base64URL when transmitting HMAC tags.
- [IETF HTTPAPI — Idempotency-Key header field (Internet-Draft)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/): reference for idempotency key design, fingerprints, expiry, and duplicate handling; check latest version/status when implementing standards.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic reservation via unique constraints.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary/unique keys and storage invariants.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HMAC-SHA256 tags for requests.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 business fingerprints/body digests and tag comparison.
- [Oracle Java SE 17 — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic compute within one JVM only.
- [Oracle Java SE 17 — `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): testing freshness windows with fixed time.

**Key takeaway:** **An idempotency store is the memory of a business intent, not a nonce memory**. Scope `Idempotency-Key` by trusted principal/tenant/operation, pair it with a fingerprint covering the inputs that truly drive business effects, **reserve atomically before side effects**, persist outcomes durably, and implement recovery/reconciliation when states are unclear. In HMAC HTTP, every retry uses a **fresh nonce/timestamp/signature while keeping the idempotency key**, and must still pass **authentication, replay protection, and authorization**. Idempotency does not by itself solve distributed exactly-once; transactions, outboxes/provider keys, and failing closed on store errors are indispensable.
