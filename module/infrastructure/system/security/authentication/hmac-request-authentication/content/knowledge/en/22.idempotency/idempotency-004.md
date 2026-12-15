# Safe Retries in HTTP HMAC and Idempotency Systems

> **Chapter:** Idempotency  
> **Lesson:** Safe retries — resending an HTTP operation when the outcome of an earlier attempt is unknown, without breaking anti-replay or causing duplicate side effects.  
> **Module context:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` designs request authentication using HMAC with a shared secret and a canonical request containing HTTP method, URI, headers, or body per the signing contract. This lesson connects per-attempt re-signing, timestamp/nonce, key rotation, proxies/gateways, and distinguishing authentication from authorization.

## 1. The Problem: A Timeout Does Not Mean the Operation Failed

A client calls a money transfer API:

```http
POST /v1/transfers?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: XmHBya_-SlqK4GWXmr09MQ
X-Idempotency-Key: transfer-101
X-Signature: <base64url-hmac-sha256>

{"transferId":"transfer-101","amountMinorUnits":100000}
```

The server may have verified the HMAC, claimed the nonce, committed the transaction, and sent the response. Yet the response was lost when the gateway closed the connection. The client only sees a timeout and **does not know** whether the server committed or not.

If it resends the exact signed request, the old nonce is blocked by replay protection. If it signs a new request with a different nonce without idempotency, the backend can **transfer funds twice**.

Two opposite outcomes are both dangerous if misunderstood:

- **Request never reached the server:** retrying is necessary to finish the work.
- **Request committed but response was lost:** an uncontrolled retry can duplicate the side effect.

Safe retrying requires **two independent decisions**:

1. Every network attempt is re-authenticated under HMAC: fresh valid timestamp, fresh nonce, fresh signature; the request still carries the complete signed method, target, headers, and body.
2. All attempts belonging to the **same business operation** share an idempotency key and a stable request fingerprint contract; the backend returns the stored result or reports in-progress, **without repeating the effect**.

**Core statement:** *A nonce identifies one signed attempt; an idempotency key identifies one business operation.* Neither replaces the other.

## 2. Three Protection Layers Must Not Be Merged into One

| Layer | Primary data | What it protects | What it does not protect by itself |
| --- | --- | --- | --- |
| **HMAC authentication** | Shared secret, canonical request, tag | Integrity and authenticity of bytes/identity within signed scope | Whether the request was sent before |
| **Replay protection** | Signed timestamp, signed nonce, atomic replay store | Blocks reusing the same nonce within the validity window | Two new attempts with different nonces for the same transaction |
| **Business idempotency** | Signed idempotency key, authenticated scope, stable operation fingerprint, result | Prevents repeating side effects of the same operation | Authenticating who is authorized or blocking exact request replay |

Example:

```text
Attempt A:
  timestamp = T1
  nonce = N1
  signature = HMAC(secret, canonical(...T1, N1, key=transfer-101...))
  idempotencyKey = transfer-101

Attempt B (retry of same operation):
  timestamp = T2
  nonce = N2        // MUST BE FRESH
  signature = HMAC(secret, canonical(...T2, N2, key=transfer-101...))
  idempotencyKey = transfer-101  // KEPT UNCHANGED
```

The server verifies A and B as two separate attempts; the business store verifies them as one operation.

### 2.1 HTTP Idempotent Methods Do Not Replace Idempotency Keys

Under HTTP semantics, GET, HEAD, PUT, and DELETE are typically defined as *idempotent* at the level of **intended resource effect** when the same request is sent multiple times; POST generally lacks that guarantee. Even so:

- A repeated `PUT` may still write logs/audits or trigger poorly designed external systems; inspect the real implementation.
- A repeated `DELETE` may return different HTTP statuses even when final resource state is identical.
- `POST /transfers` easily creates a new transaction on each run.
- A POST API can be **designed** to be idempotent using an operation ID / idempotency key.

**Never conclude "PUT is always safe to retry" or "POST cannot be retried."** Evaluate actual semantics, side effects, the idempotency contract, and authentication steps.

### 2.2 Idempotency Differs from Exactly-Once Delivery

Never promise "HTTP delivers exactly once" over an unreliable network: clients may resend, proxies may retry, and responses can drop. The achievable goal is **processing an operation's side effect at most once within the defined scope and retention**, paired with the ability to query/return the outcome.

For external payment processors, emails, or third-party queues, achieving an equivalent effect also requires a **transactional outbox**, provider-side idempotency keys, or consumer deduplication. Merely inserting an idempotency row in a local database does not guarantee an external side effect cannot occur twice during a crash.

## 3. Distinguishing a Signed Attempt from a Business Operation

### 3.1 Values That Change vs. Stay Fixed on Retry

| Component | Initial attempt | Retry attempt for same operation | Why? |
| --- | --- | --- | --- |
| Client identity | `partner-01` | Kept unchanged | Scope of permissions and idempotency |
| Audience | `payments-api-prod` | Kept unchanged | Never arbitrarily switch environment/destination |
| Method and target | `POST /v1/transfers?mode=commit` | Kept unchanged | Same operation |
| Raw JSON body | Bytes B | Keep **exact bytes B** if profile requires | Stable business fingerprint |
| `X-Idempotency-Key` | `transfer-101` | **Kept unchanged** | Business operation identity |
| `X-Timestamp` | `T1` | Fresh from clock (may fall in same second) | Ensures request stays within window |
| `X-Nonce` | `N1` | **Generate N2 != N1** | Never reuse a signed nonce |
| `X-Signature` | `M1` | **Recompute M2** | Must sign fresh timestamp/nonce |
| `X-Key-Id` | `key-old` | May switch to `key-new` per rotation policy | Selects active secret; still same business operation |
| Correlation/attempt ID | `attempt-1` | `attempt-2` | Traces individual transmissions |

Two attempts' timestamps can share the **same integer second** if signed within the same second. The essential requirements are a distinct nonce, re-signed request, and still-valid timestamp.

Key ID should not be part of the business idempotency scope if the goal is continuing the same operation across key rotation. The server-authenticated identity must still belong to the same client/tenant and policy.

### 3.2 Values That Must Never Silently Change

A retry with the same idempotency key changing `amountMinorUnits` from `100000` to `900000` is an **operation conflict**, not a revised version of the old transaction.

Similarly, changing target from `mode=commit` to `mode=preview`, or altering tenant, currency, or beneficiary under the same idempotency key violates the contract. The server must persist a **stable request fingerprint** and reject key reuse for a different payload/operation.

If the user genuinely wants a new transaction, issue a new operation ID / idempotency key and run the corresponding business authorization checks.

### 3.3 Retries May See a Different Response Representing the Same Outcome

Suppose attempt A would have returned `201 Created` had the response arrived. Attempt B might receive:

- The stored response, including original HTTP status/body or a receipt reference per contract.
- `200 OK` with a receipt for the committed operation.
- `202 Accepted`/`409 Conflict` while attempt A is still running, with status/`Retry-After` per API.
- A status lookup endpoint if the API does not replay the verbatim response.

There is no universal rule forcing every API to return the exact same status code on retry; **the contract must specify it**, especially for errors, version changes, and responses containing sensitive data.

## 4. Typical Timeline: Server Committed, Response Lost

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Gateway
    participant V as HMAC verifier
    participant R as Replay store
    participant I as Idempotency / DB
    participant P as Business processor
    C->>C: Freeze body B, key=K
    C->>C: Generate T1, N1, HMAC M1
    C->>G: Attempt A: K, T1, N1, M1, B
    G->>V: Forward signed request A
    V->>V: HMAC valid + timestamp valid
    V->>R: Claim nonce N1
    R-->>V: NEW
    V->>I: Atomic claim business key K + fingerprint F
    I-->>V: OWNER
    V->>P: Process operation K
    P-->>I: Commit receipt / durable result
    Note over G,C: Response lost on return path
    C->>C: Unsure whether server processed
    C->>C: Generate T2, N2, HMAC M2; keep K, B
    C->>G: Attempt B: K, T2, N2, M2, B
    G->>V: Forward signed request B
    V->>V: HMAC valid + timestamp valid
    V->>R: Claim nonce N2
    R-->>V: NEW
    V->>I: Lookup/claim K + fingerprint F
    I-->>V: Result already exists for K
    V-->>C: Return stored receipt/result
```

The difficulty is that the client **does not know attempt A's outcome**. Rather than guessing from a timeout, the client sends a new compliant attempt and lets the business idempotency store decide.

### 4.1 What If Attempt A Is Resent Verbatim?

```text
First attempt A:
  signed nonce N1 -> replay claim NEW -> can proceed

Repeated attempt A:
  signed nonce N1 -> replay claim ALREADY_USED -> REJECT
```

This is proper anti-replay behavior. Do not skip nonce checks just because the idempotency key already exists. To learn the operation's outcome, the client uses a **re-signed attempt** with a fresh nonce or an authenticated, authorized GET/status endpoint.

### 4.2 What If Attempt A Never Reached the Server?

Attempt B with a fresh nonce and the same idempotency key arrives first at the idempotency store. The server processes the operation normally. Both "A never arrived" and "A already committed" are handled by the exact same retry protocol without client guesswork.

### 4.3 What If Attempt A Is Still Processing?

The store may return `IN_PROGRESS`, `PENDING`, `202`, `409`, or a polling receipt depending on design. Crucially, **attempt B must never run the same side effect in parallel**.

If multiple HTTP attempts with the same key arrive simultaneously, each carrying its own fresh nonce passes anti-replay. The business store must ensure only **one attempt wins ownership of the operation**.

## 5. Idempotency Key: Generation, Scope, and Retention

### 5.1 Who Generates the Key and in What Format?

The client generates or obtains from the business system a durable idempotency key for **one operation** before issuing the first attempt. A random UUID, stable transaction ID, or server-accepted identifier can be used.

Example:

```http
X-Idempotency-Key: transfer-101
```

Do not use a static value across **all** transactions; do not use bare epoch seconds as an operation ID when multiple transactions can run within the same second. If keys are user-controlled, restrict length, charset, and abnormal cardinality.

Example profile using ASCII:

```text
[A-Za-z0-9._-]{1,80}
```

This is an **illustrative** grammar, not a universal specification for every Idempotency-Key API. Other APIs may define a standard field or their own rules.

### 5.2 Business Key Scope Must Bind to Verified Identity

An appropriate namespace:

```text
(audience, authenticatedTenant, authenticatedClientId,
 operationType, idempotencyKey)
```

Where:

- `authenticatedClientId` comes from the HMAC-verified key, never merely from an unverified header.
- `authenticatedTenant`/account scope comes from trusted authorization.
- `operationType` can be an API route template, method, or operation code.
- `idempotencyKey` identifies the specific operation.
- `keyId` and `nonce` should **not** automatically appear in the business key, because changing them does not create a new operation.

Client A must never read Client B's idempotency response simply by matching the key string. Only after MAC and permissions are verified does the server query/return results within the proper scope.

### 5.3 Idempotency TTL Differs from Replay Store TTL

| Policy | Replay nonce | Business idempotency |
| --- | --- | --- |
| Goal | Never accept the same signed nonce twice | Never repeat an operation on retry |
| Lifetime | Follows signed timestamp validity window | Follows business retry/reconciliation horizon |
| Illustrative example | `PAST=300`, `FUTURE=60` → ≥360s + margin, e.g. 420s | 24 hours, 48 hours, or longer **per contract** |
| Key | Client/audience/nonce | Tenant/client/operation/idempotency key |
| Durability | Sufficient to prevent replay across failovers | Usually requires durable storage alongside business result |
| Expiration | After request timestamp is definitely no longer valid | Expires only per published retention policy |

**Do not copy a 420-second nonce TTL as the idempotency TTL.** A client may retry 30 minutes or a day later per contract, and if the business outcome committed while the idempotency record vanished, double-charge risk reappears.

Retention must balance safety, storage cost, PII handling, and business lifecycle. After expiration, a key may be treated as new **if the contract permits**; financial transactions should still have independent transaction IDs / business uniqueness to prevent late duplicates outside retention.

## 6. Stable Operation Fingerprint: Protecting Against Key Reuse with Different Payloads

An idempotency key works only if the server knows **which operation the request belongs to**. If the server merely checks "key exists" without comparing a fingerprint, a client can reuse the key with a different payload and receive the wrong result.

### 6.1 What Components Belong in the Fingerprint?

Construct the fingerprint from components **stable across attempts of the same business operation**:

```text
businessFingerprint = SHA256(
    "idempotency-payload-v1" + LF
    + audience + LF
    + authenticatedClientId + LF
    + operationType + LF
    + HTTP method + LF
    + canonical business target + LF
    + Content-Type + LF
    + SHA256(rawBodyBytes) as lowercase hex
)
```

Actual fields depend on the API. If the backend acts on tenant ID, destination account, currency, content encoding, or signed business headers, those must be reflected in scope/fingerprint unambiguously.

**Exclude** these attempt-specific values from the stable fingerprint:

- Timestamp;
- Nonce;
- Signature;
- Key ID when rotating within the same client;
- Connection ID, proxy IP, trace attempt ID.

Including the nonce in the fingerprint causes every valid retry to have a different fingerprint and fail with a conflict despite having the same intent.

### 6.2 Signing Raw JSON Bytes and Whitespace Conflicts

With raw-body signing, these two JSON documents express the same business object yet have different bytes:

```json
{"amountMinorUnits":100000,"currency":"VND"}
```

```json
{ "currency": "VND", "amountMinorUnits": 100000 }
```

If the fingerprint uses SHA-256 over **raw body bytes**, the server treats them as **different fingerprints** under the same idempotency key and returns a conflict. This is a valid and easily auditable policy.

If an application wants to treat two JSON representations as equivalent, it needs a specified and tested **schema-aware canonical JSON protocol** that rejects duplicate keys and handles numbers/Unicode properly. Do not parse and re-serialize arbitrarily per library or pick whichever makes the fingerprint match.

### 6.3 Bind Fingerprint Checks After HMAC and Authorization

A raw body hash is a **keyless** digest. It represents bytes, not sender permission. Look up the idempotency record under the **authenticated identity and tenant**, check authorization, and only then return the receipt/response for that operation.

Never return another client's cached response merely because both sent the same idempotency key or the same body hash.

## 7. State Machine of the Idempotency Store

A production implementation is not just a `key → response` map. It needs a state model for concurrent attempts, crashes, external side effects, and undetermined outcomes.

```mermaid
flowchart TD
    A["Authenticated, authorized request + fresh nonce"] --> B["Stable scope + idempotency key + fingerprint"]
    B --> C{"Atomic insert-if-absent / lookup"}
    C -->|Absent| D["Create PENDING/IN_PROGRESS owner"]
    C -->|Exists| E{"Fingerprint matches?"}
    E -->|No| X["CONFLICT, do not run business"]
    E -->|Yes| F{"Current state?"}
    F -->|SUCCEEDED| G["Return stored result/receipt"]
    F -->|FAILED_TERMINAL| H["Return terminal result per policy"]
    F -->|IN_PROGRESS| I["PENDING/409/202, do not duplicate"]
    D --> J["Business transaction / outbox / provider key"]
    J --> K{"Commit outcome"}
    K -->|Success| L["Persist result + SUCCEEDED"]
    K -->|Terminal failure| M["Persist terminal failure per policy"]
    K -->|Unknown/crash| N["Recover/reconcile; do not blindly rerun"]
```

### 7.1 States to Understand

| State | Meaning | Retry behavior with same key/fingerprint |
| --- | --- | --- |
| `NEW` | No operation record yet | One attempt wins record creation |
| `IN_PROGRESS` | Owner is processing, result not yet committed | Return pending or let client poll; **do not run a new side effect** |
| `SUCCEEDED` | Side effect and receipt durably committed | Return stored result per policy |
| `FAILED_TERMINAL` | Final business failure persisted | Return stored failure; do not re-execute if policy treats as final |
| `FAILED_RETRYABLE` | Failure before side effect / proven safe to retry | May allow retry per explicit state transition |
| `UNKNOWN` | Unclear whether side effect committed | Reconcile; **never assume unexecuted** |
| `CONFLICT` | Same key, different fingerprint | Reject; require new operation ID for new business intent |

These states are a suggested model. What matters are **atomic state transitions** and sufficient recovery data to handle crashes. Never recreate an operation just because `IN_PROGRESS` has been sitting for a while without checking transaction or external provider state.

### 7.2 Atomic Ownership Mechanism

SQL pattern:

```sql
CREATE TABLE idempotency_operations (
    tenant_id           VARCHAR(80) NOT NULL,
    client_id           VARCHAR(80) NOT NULL,
    operation_type      VARCHAR(80) NOT NULL,
    idempotency_key     VARCHAR(120) NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    state               VARCHAR(32) NOT NULL,
    result_reference    VARCHAR(200),
    expires_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (
        tenant_id, client_id, operation_type, idempotency_key
    )
);
```

Use a unique constraint or atomic insert-if-absent so one request becomes the **owner**. Concurrent callers hit the conflict/existing row and inspect the fingerprint and state.

**Do not** write:

```text
if idempotencyKey not found:
    executeTransfer()
    insertIdempotencyRecord()
```

Two concurrent requests can both see the key absent, both transfer funds, and then collide at insert — **too late**.

### 7.3 DB Transactions and Side Effects Must Be Coupled

If the side effect writes to an internal table, ideally perform it inside **a single transaction** alongside updating the idempotency state/result (with proper locking and isolation). When calling an external payment provider, a local database transaction cannot roll back an already-succeeded remote call. In that case you need:

- A provider-side idempotency key tied to the operation;
- A transactional outbox to emit events at least once with deduplicating consumers;
- A correlation ID and status lookup/reconciliation mechanism;
- A lease/owner token with fencing so stale and new workers cannot both commit;
- An `UNKNOWN` state after timeouts, rather than arbitrarily marking `FAILED`;
- A policy against deleting idempotency records when side effects may have happened.

An exception between "side effect succeeded" and "save result" is a classic bug. **Writing the key before the side effect alone is insufficient**; crash and recovery handling are essential.

### 7.4 Should Error Responses Be Cached?

Depends on the contract:

- Terminal business errors (e.g., transfer rejected because account is frozen) can be saved and returned consistently.
- Validation/authentication errors before the operation is accepted generally should not consume the business idempotency key, though HMAC nonces still follow replay policy.
- Infrastructure `503` errors occurring before any side effect may be retried if proven safe.
- Timeouts after calling a provider with unknown results must record `UNKNOWN` and reconcile, **never blindly re-run**.

Do not claim all `5xx` errors are retryable or all `4xx` errors are non-retryable. Base it on business state and explicit policy.

## 8. Server Processing Order for a Signed Retry

A secure HTTP HMAC verifier should cross these boundaries in order:

```mermaid
flowchart TD
    A["Actual HTTP request at trust boundary"] --> B{"Framing/headers/size/format valid?"}
    B -->|No| X["Reject"]
    B -->|Yes| C["Resolve key by client, key ID, audience, profile"]
    C --> D{"Key active and right scope?"}
    D -->|No| X
    D -->|Yes| E["Hash raw body; build canonical bytes with nonce and idem key"]
    E --> F["HMAC-SHA256; constant-time compare decoded tag"]
    F --> G{"MAC matches?"}
    G -->|No| X
    G -->|Yes| H{"Signed timestamp within window?"}
    H -->|No| X
    H -->|Yes| I["Atomic claim signed nonce"]
    I --> J{"Replay claim succeeded?"}
    J -->|"Duplicate / unknown / store error"| X
    J -->|Yes| K["Strict JSON parse, schema, and authorization"]
    K --> L{"Identity permitted for action on resource?"}
    L -->|No| X
    L -->|Yes| M["Stable idempotency scope/fingerprint"]
    M --> N["Atomic operation claim/state lookup"]
    N --> O["Return cached result / pending / conflict / execute once"]
```

Some systems reorder parsing/schema/authorization checks to save resources or mitigate DoS; whatever order is chosen, never execute side effects before mandatory security checks, never authorize via unverified headers, and never skip the nonce gate because an idempotency key exists.

**A valid HMAC does not grant authorization:** a client authenticated via a shared secret must still be authorized to transfer funds from the target account/tenant.

### 8.1 Replay Store and Idempotency Store Must Not Share the Same Key

```text
Replay namespace:
  (audience, authenticatedClientId, nonce)

Idempotency namespace:
  (audience, authenticatedTenant, authenticatedClientId,
   operationType, idempotencyKey)
```

Putting `nonce` into the business key turns every retry into a new operation and breaks idempotency. Putting `idempotencyKey` into the replay key makes fresh attempts for the same operation look like replays despite having new nonces.

### 8.2 Nonce TTL Derived from the Timestamp Window

Given a signed timestamp `t` accepted when:

\[
now - PAST \le t \le now + FUTURE,
\]

the duration a request remains valid from earliest possible claim until expiration is `PAST + FUTURE`.

For example, `PAST=300` seconds, `FUTURE=60` seconds → at most **360 seconds**, so an illustrative TTL of `420 seconds` provides 60 seconds of margin if evaluated as appropriate. This is the **anti-replay** TTL, not the idempotency TTL.

One option for an atomic claim on a Redis primary:

```redis
SET hmac-replay:v1:payments-api-prod:partner-01:<nonce> 1 NX EX 420
```

`SET NX EX` is atomic on that primary, yet does not inherently guarantee durability across failover with async replication or uniqueness across multi-primary regions. When the store is unavailable or the outcome uncertain, **fail closed**.

## 9. Java 17: Re-Signing HTTP Attempts and Handling Idempotency

The example below uses **only JDK 17** with no networking. It simulates both the client signer, HMAC verifier, and business idempotency gate. Directly verifiable behaviors:

1. Client freezes raw JSON body bytes and idempotency key.
2. Each signing generates a 16-byte nonce via `SecureRandom`, timestamp from `Clock`, and fresh HMAC tag.
3. Server builds canonical bytes from simulated fields and compares MAC with `MessageDigest.isEqual`.
4. Server checks timestamp window and claims the signed nonce.
5. Business store then uses `ConcurrentHashMap.putIfAbsent` so two threads cannot both create the operation.
6. Requests with the same key and fingerprint receive the cached result; reusing the key with a different body gets conflict.
7. Tests exact replay, tampered idempotency key, signed expired request, replay-store outage, and concurrency.

**Limitations:** This is a single-JVM model; no HTTP parser, TLS, JSON parser, database transactions, crash recovery, or replay-store TTL. This code **must not be used as-is for production payments**. Its purpose is to illustrate the relationship between retries, nonces, and idempotency.

Save as `SafeRetryHmacDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SafeRetryHmacDemo {
    private static final String PROFILE = "hmac-safe-retry-v1";
    private static final String AUDIENCE = "payments-api-prod";
    private static final String METHOD = "POST";
    private static final String TARGET =
            "/v1/transfers?mode=commit";
    private static final String CONTENT_TYPE = "application/json";
    private static final String CLIENT_ID = "partner-01";
    private static final String KEY_ID = "key-2026-11";
    private static final long MAX_PAST = 300;
    private static final long MAX_FUTURE = 60;

    private SafeRetryHmacDemo() {}

    enum Outcome {
        CREATED, CACHED, IN_PROGRESS, CONFLICT,
        BAD_FORMAT, BAD_SIGNATURE, EXPIRED,
        FUTURE_TIMESTAMP, REPLAY, REPLAY_STORE_UNAVAILABLE
    }

    record SignedAttempt(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            String idempotencyKey,
            byte[] body,
            String signature) {

        public SignedAttempt {
            body = body == null ? null : body.clone();
        }

        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    interface ReplayStore {
        boolean claimOnce(String key) throws StoreUnavailable;
    }

    static final class StoreUnavailable extends Exception {
        StoreUnavailable(String reason) {
            super(reason);
        }
    }

    // Illustrates atomicity in one JVM only. NO TTL/durability.
    static final class MemoryReplayStore implements ReplayStore {
        private final Set<String> seen = ConcurrentHashMap.newKeySet();

        @Override
        public boolean claimOnce(String key) {
            return seen.add(key);
        }
    }

    static final class Entry {
        final String fingerprint;
        volatile String receipt;

        Entry(String fingerprint) {
            this.fingerprint = fingerprint;
        }
    }

    static final class MemoryIdempotencyStore {
        private final ConcurrentHashMap<String, Entry> operations =
                new ConcurrentHashMap<>();
        private final AtomicInteger sideEffects = new AtomicInteger();

        // Return existing result or simulate a single side effect.
        // Production needs DB transactions + crash recovery.
        Outcome executeOnce(String scopeKey, String fingerprint) {
            Entry proposed = new Entry(fingerprint);
            Entry existing = operations.putIfAbsent(scopeKey, proposed);

            if (existing == null) {
                // Only one thread wins putIfAbsent for scopeKey.
                String receipt = "receipt-"
                        + sideEffects.incrementAndGet();
                proposed.receipt = receipt;
                return Outcome.CREATED;
            }

            if (!existing.fingerprint.equals(fingerprint)) {
                return Outcome.CONFLICT;
            }

            return existing.receipt == null
                    ? Outcome.IN_PROGRESS
                    : Outcome.CACHED;
        }

        int sideEffectCount() {
            return sideEffects.get();
        }
    }

    static String newNonce(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    static boolean validNonce(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] raw = Base64.getUrlDecoder().decode(nonce);
            return raw.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(raw).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static boolean validFields(SignedAttempt a) {
        return a != null
                && METHOD.equals(a.method())
                && TARGET.equals(a.rawTarget())
                && CONTENT_TYPE.equals(a.contentType())
                && CLIENT_ID.equals(a.clientId())
                && KEY_ID.equals(a.keyId())
                && a.timestamp() != null
                && a.timestamp().matches("[1-9][0-9]{9,11}")
                && validNonce(a.nonce())
                && a.idempotencyKey() != null
                && a.idempotencyKey()
                        .matches("[A-Za-z0-9._-]{1,80}")
                && a.body() != null
                && a.body().length > 0
                && a.body().length <= 1_048_576;
    }

    static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    static byte[] canonicalBytes(SignedAttempt a)
            throws GeneralSecurityException {
        if (!validFields(a)) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        String text = String.join("\n",
                PROFILE,
                AUDIENCE,
                a.method(),
                a.rawTarget(),
                a.contentType(),
                a.clientId(),
                a.keyId(),
                a.timestamp(),
                a.nonce(),
                a.idempotencyKey(),
                sha256Hex(a.body()));

        return text.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    static SignedAttempt signNewAttempt(
            byte[] secret,
            byte[] serializedBody,
            String idempotencyKey,
            Clock clock,
            SecureRandom rng) throws GeneralSecurityException {

        if (secret == null || secret.length < 32
                || serializedBody == null || clock == null || rng == null) {
            throw new IllegalArgumentException("Bad signer input");
        }
        byte[] snapshot = serializedBody.clone();
        SignedAttempt draft = new SignedAttempt(
                METHOD, TARGET, CONTENT_TYPE,
                CLIENT_ID, KEY_ID,
                Long.toString(clock.instant().getEpochSecond()),
                newNonce(rng), idempotencyKey, snapshot, "");

        String tag = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(hmac(secret, canonicalBytes(draft)));

        return new SignedAttempt(
                draft.method(), draft.rawTarget(),
                draft.contentType(), draft.clientId(), draft.keyId(),
                draft.timestamp(), draft.nonce(),
                draft.idempotencyKey(), draft.body(), tag);
    }

    // Fingerprint INTENTIONALLY omits nonce, timestamp, key ID, signature.
    static String stableFingerprint(SignedAttempt a)
            throws GeneralSecurityException {
        String stableText = String.join("\n",
                "idempotency-payload-v1",
                AUDIENCE,
                a.clientId(),
                a.method(),
                a.rawTarget(),
                a.contentType(),
                sha256Hex(a.body()));
        return sha256Hex(stableText.getBytes(StandardCharsets.UTF_8));
    }

    static Outcome verifyAndExecute(
            byte[] resolvedSecret,
            SignedAttempt a,
            Clock serverClock,
            ReplayStore replay,
            MemoryIdempotencyStore business)
            throws GeneralSecurityException {

        if (resolvedSecret == null || resolvedSecret.length < 32
                || serverClock == null || replay == null
                || business == null || !validFields(a)
                || a.signature() == null
                || !a.signature().matches("[A-Za-z0-9_-]{43}")) {
            return Outcome.BAD_FORMAT;
        }

        final byte[] provided;
        try {
            provided = Base64.getUrlDecoder().decode(a.signature());
        } catch (IllegalArgumentException invalidBase64) {
            return Outcome.BAD_FORMAT;
        }

        if (provided.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(provided).equals(a.signature())) {
            return Outcome.BAD_FORMAT;
        }

        byte[] expected = hmac(resolvedSecret, canonicalBytes(a));
        if (!MessageDigest.isEqual(expected, provided)) {
            return Outcome.BAD_SIGNATURE;
        }

        // Timestamp is HMAC-protected.
        long signedAt = Long.parseLong(a.timestamp());
        long now = serverClock.instant().getEpochSecond();
        final long oldest;
        final long newest;
        try {
            oldest = Math.subtractExact(now, MAX_PAST);
            newest = Math.addExact(now, MAX_FUTURE);
        } catch (ArithmeticException overflow) {
            return Outcome.BAD_FORMAT;
        }

        if (signedAt < oldest) return Outcome.EXPIRED;
        if (signedAt > newest) return Outcome.FUTURE_TIMESTAMP;

        // Production: shared atomic claim + TTL, fail closed.
        String replayKey = AUDIENCE + ":" + CLIENT_ID + ":" + a.nonce();
        try {
            if (!replay.claimOnce(replayKey)) {
                return Outcome.REPLAY;
            }
        } catch (StoreUnavailable unavailable) {
            return Outcome.REPLAY_STORE_UNAVAILABLE;
        }

        // Demo only. Production must parse JSON strictly and
        // verify authorization before accessing business results.
        String scopeKey = AUDIENCE + ":" + CLIENT_ID
                + ":" + METHOD + ":" + TARGET
                + ":" + a.idempotencyKey();

        return business.executeOnce(scopeKey, stableFingerprint(a));
    }

    static SignedAttempt withIdempotencyKey(
            SignedAttempt a, String changedKey) {
        return new SignedAttempt(
                a.method(), a.rawTarget(), a.contentType(),
                a.clientId(), a.keyId(), a.timestamp(),
                a.nonce(), changedKey, a.body(), a.signature());
    }

    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:00Z"),
                ZoneOffset.UTC);

        byte[] bodyA = (
                "{\"transferId\":\"transfer-101\","
                + "\"amountMinorUnits\":100000}"
        ).getBytes(StandardCharsets.UTF_8);
        byte[] bodyChanged = (
                "{\"transferId\":\"transfer-101\","
                + "\"amountMinorUnits\":900000}"
        ).getBytes(StandardCharsets.UTF_8);

        ReplayStore replay = new MemoryReplayStore();
        MemoryIdempotencyStore business =
                new MemoryIdempotencyStore();

        SignedAttempt first = signNewAttempt(
                secret, bodyA, "transfer-101", clock, rng);
        System.out.println("First: "
                + verifyAndExecute(secret, first, clock, replay, business));
        System.out.println("Exact network replay: "
                + verifyAndExecute(secret, first, clock, replay, business));

        SignedAttempt retry = signNewAttempt(
                secret, bodyA, "transfer-101", clock, rng);
        System.out.println("Nonce changed: "
                + !first.nonce().equals(retry.nonce()));
        System.out.println("Re-signed retry: "
                + verifyAndExecute(secret, retry, clock, replay, business));

        SignedAttempt conflict = signNewAttempt(
                secret, bodyChanged, "transfer-101", clock, rng);
        System.out.println("Same key, changed body: "
                + verifyAndExecute(
                        secret, conflict, clock, replay, business));

        SignedAttempt tampered = withIdempotencyKey(
                first, "transfer-tampered");
        System.out.println("Tampered key, old signature: "
                + verifyAndExecute(
                        secret, tampered, clock, replay, business));

        Clock oldClock = Clock.offset(
                clock, java.time.Duration.ofSeconds(-301));
        SignedAttempt expired = signNewAttempt(
                secret, bodyA, "transfer-101", oldClock, rng);
        System.out.println("Signed expired attempt: "
                + verifyAndExecute(
                        secret, expired, clock, replay, business));

        ReplayStore unavailable = key -> {
            throw new StoreUnavailable("timeout");
        };
        SignedAttempt fresh = signNewAttempt(
                secret, bodyA, "transfer-101", clock, rng);
        System.out.println("Replay store outage: "
                + verifyAndExecute(
                        secret, fresh, clock, unavailable, business));

        byte[] bodyB = (
                "{\"transferId\":\"transfer-102\","
                + "\"amountMinorUnits\":100000}"
        ).getBytes(StandardCharsets.UTF_8);

        SignedAttempt parallelA = signNewAttempt(
                secret, bodyB, "transfer-102", clock, rng);
        SignedAttempt parallelB = signNewAttempt(
                secret, bodyB, "transfer-102", clock, rng);

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        Callable<Outcome> taskA = () -> {
            start.await();
            return verifyAndExecute(
                    secret, parallelA, clock, replay, business);
        };
        Callable<Outcome> taskB = () -> {
            start.await();
            return verifyAndExecute(
                    secret, parallelB, clock, replay, business);
        };

        try {
            Future<Outcome> a = pool.submit(taskA);
            Future<Outcome> b = pool.submit(taskB);
            start.countDown();
            Outcome resultA = a.get();
            Outcome resultB = b.get();
            long createdCount =
                    (resultA == Outcome.CREATED ? 1 : 0)
                    + (resultB == Outcome.CREATED ? 1 : 0);

            System.out.println("Parallel creates once: "
                    + (createdCount == 1
                            && business.sideEffectCount() == 2));
        } finally {
            pool.shutdownNow();
        }

        System.out.println("Total simulated side effects: "
                + business.sideEffectCount());
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 SafeRetryHmacDemo.java
java SafeRetryHmacDemo
```

Expected output in normal execution:

```text
First: CREATED
Exact network replay: REPLAY
Nonce changed: true
Re-signed retry: CACHED
Same key, changed body: CONFLICT
Tampered key, old signature: BAD_SIGNATURE
Signed expired attempt: EXPIRED
Replay store outage: REPLAY_STORE_UNAVAILABLE
Parallel creates once: true
Total simulated side effects: 2
```

In the parallel test, the request losing ownership may see `CACHED` or `IN_PROGRESS` depending on scheduling; neither creates a new side effect. `Parallel creates once: true` reflects exactly one `CREATED` for operation `transfer-102` and a total of two operations created in the demo.

### 9.1 Key Technical Points Explained

- `SignedAttempt` clones byte arrays in its record constructor and accessor to prevent the caller from mutating the body after signing.
- `signNewAttempt` generates a fresh timestamp/nonce, computes the body hash, and signs `X-Idempotency-Key` as well.
- `MessageDigest.isEqual` compares **binary** decoded HMAC-SHA256 tags; never use `String.equals` for security comparisons.
- `verifyAndExecute` checks MAC **before** timestamp, nonce claim, and business execution. Reusing a nonce causes exact replays to be rejected even if the idempotency record already exists.
- `stableFingerprint` deliberately excludes nonce, timestamp, key ID, and signature, preventing retries with the same payload from conflicting.
- `putIfAbsent` prevents two threads in the **same JVM** from claiming the operation key simultaneously. It does not provide persistence or atomic transactions with external systems.
- `IN_PROGRESS` occurs when the second request sees the owner record already inserted before the receipt is populated. Production needs response/poll/recovery policies, never infinite waiting.
- `sideEffects.incrementAndGet()` only simulates a side effect. It is not a real money transfer and checks no bank state.
- Two retries with distinct nonces may share the same timestamp if signed in the same second: **by design**.

### 9.2 What the Demo Intentionally Omits

- Real HTTP server/parser, duplicate signed headers, TLS, request framing, URI percent-encoding, HTTP/2 pseudo-headers.
- Strict JSON parser, duplicate object key rejection, schema validation, and business authorization.
- Production key resolver, key rotation, secret vault, or active/revoked key policies.
- Distributed replay store with TTL/failover; durable idempotency database.
- Transactional commits, provider idempotency, outbox, crash recovery.
- HTTP client auto-send/retry, exponential backoff, circuit breakers, and cancellation.

**Do not treat demo results as a distributed exactly-once guarantee.** It only illustrates the logical structure and the decisions that must be designed.

## 10. HTTP Client Setup: Sign Close to the Network Attempt

A common real-world bug is creating a signed request and letting it sit in a queue too long, or having a library resend the exact same signed request at a lower layer.

### 10.1 Recommended Client Flow

```text
createBusinessOperation():
    operationId = newStableIdempotencyKey()
    bodyBytes = serializeUtf8Once(payload)
    persist/log operation state safely

for each permittedNetworkAttempt:
    key = chooseActiveSecretAndKeyId()
    timestamp = currentEpochSeconds()
    nonce = CSPRNG(16 bytes)
    canonical = buildFromImmutableMethodTargetHeadersAndBody(
        timestamp, nonce, operationId)
    signature = HMAC(secret, canonical)
    sendExactlyThoseBytesAndSignedHeaders()
    handleResponseWithoutAssumingTimeoutMeansFailure()
```

With `java.net.http.HttpClient` or HTTP SDKs, check redirects, internal retries, Content-Type handling, and body publishers. `BodyPublishers.ofByteArray(bodyBytes)` sends the signed byte snapshot, yet connection-layer or gateway retries can still replay stale headers. Policies must account for this.

### 10.2 Do Not Sign at Enqueue Time and Send Hours Later

If a job sits in a queue before connectivity returns, a timestamp signed at enqueue time may be expired, the key may have rotated, and the nonce may already have been consumed by a prior send. The queue should store **operation + body + idempotency key**, while the signer generates timestamp/nonce/tag right before each network attempt.

Never store shared secrets in job payloads, logs, or queue messages; fetch keys from a secure store at signing time.

### 10.3 Do Not Alter the Signed Target on Redirects

If a signed request is redirected:

```text
https://payments.example.test/v1/transfers?mode=commit
    -> https://payments-backup.example.test/v1/transfers?mode=commit
```

evaluate the signed audience/authority and trust boundary. Do not send the old signature to an unauthorized new host. Redirects can alter method or target; if allowed by policy, lock down the new target and **re-sign** with a fresh nonce for the trusted destination.

For side-effecting requests like payments, typically disable **uncontrolled auto-redirects** and handle redirection through application policy.

## 11. Retry Policy: When Should You Retry?

Safe retrying does not mean retrying every error until it succeeds. Combine the **operation's idempotency**, server status, and certainty about side effects.

| Situation | What is known? | Recommended action |
| --- | --- | --- |
| Connection fails before sending bytes | Likely never reached server, though check network/framework layer | May retry with a newly signed attempt |
| Timeout reading response | **Unknown** whether server committed | Retry with fresh nonce/tag and same idempotency key; or query status |
| HTTP `429 Too Many Requests` | Server is rate-limiting; may include `Retry-After` | Honor policy/backoff, cap attempts |
| HTTP `503 Service Unavailable` | Service unavailable, commit outcome may be unclear | Retry only if idempotency contract supports it |
| HTTP `401/403` | Authentication/authorization failure | Do not loop indefinitely; fix key/clock/permissions |
| HTTP `400` validation | Invalid payload | Do not pointlessly retry the same payload |
| HTTP `409` key conflict | Same key, different fingerprint | Do not swap keys to dodge the error; determine intended operation |
| `202` or `409` in-progress | Operation currently processing | Poll status endpoint or retry with backoff per contract |
| Nonce replay | Signed attempt was reused | Do not bypass replay; client needs a fresh attempt per policy |
| `UNKNOWN` outcome at provider | Unknown whether external side effect succeeded | Reconcile with provider; do not blindly call again |

HTTP status codes are helpful signals, not absolute truth about commit outcomes. Specific APIs may assign different semantics; read that API's response/idempotency contract.

### 11.1 Backoff, Jitter, and Retry Budgets

A common strategy is **exponential backoff with jitter**:

```text
delayCap(attempt) = min(maxDelay, baseDelay * 2^(attempt-1))
actualDelay = random(0, delayCap)
```

For example, 200 ms base delay, 5 s maximum, at most 4 retries; tune all numbers to SLA and operation duration. Enforce a **retry budget**, overall deadline, and stop upon terminal errors or user cancellation.

Randomness for jitter does not require cryptographic properties like a nonce; `ThreadLocalRandom` may suit backoff, whereas **nonces must be generated by `SecureRandom`**. Never use the jitter RNG for nonces out of convenience.

### 11.2 Never Blindly Retry an Operation with External Side Effects

If the first call dispatched a command to a provider and timed out, having the backend automatically resend with a **new provider key** can double-charge. Use the **same provider idempotency key** or query transaction status before issuing another command.

Client → API HTTP retries and backend → PSP external provider retries are **two distinct layers**. Each layer needs its own idempotency contract, linked by the same business operation ID.

### 11.3 Cancellation and Retrying After the User Leaves the Page

A user closing the screen or cancelling a request does not roll back a transaction. The client should display a "processing/uncertain" state and allow status lookup, rather than creating a brand-new transaction every time the user taps the button again.

This is why a stable operation ID must outlive a single HTTP connection or UI component.

## 12. Proxies/Gateways, HTTP/2, and Automatic Retries

A request traverses multiple hops:

```text
Client SDK -> CDN -> API Gateway -> HMAC Verifier
          -> Business Service -> Database / External Provider
```

### 12.1 Gateways Can Replay the Exact Same Signed Attempt

A gateway receives attempt A and forwards it to the backend. If the backend connection fails, the gateway automatically resends A with the **same nonce and signature**.

If the first send already hit the replay store, the second must be rejected. This **is not a bug in the replay store**. The gateway must not swap out the nonce to "fix" replay unless it is authorized and capable of re-signing under an explicit protocol.

Any re-signing protocol at a gateway must define principal, key, audience, signed fields, and a new trust boundary; do not reuse the client signature as if no transformation occurred.

### 12.2 Transformations That Break Signatures

| Transformation | Risk | Mitigation |
| --- | --- | --- |
| Gateway rewrites path/query | Client and server canonical targets differ | Specify sign/verify points and rewrite policy |
| HTTP/2 `:method`/`:path` to HTTP/1.1 | Different wire format | Sign agreed canonical semantics |
| URI percent-encoding changes | `%2F` and `/` may be interpreted differently | Do not normalize outside contract |
| Duplicate signed headers | Proxy picks/merges differently from backend | Reject ambiguous input at the appropriate hop |
| Content-Type adds charset | Signed header bytes differ | Lock header before signing and test through gateway |
| JSON re-serialization | Raw body hash changes | Serialize once, send exact bytes |
| Gzip decompression | Compressed vs. decompressed body hash mismatch | Specify Content-Encoding and trust boundary |
| Host/audience changes on redirect | Replaying/forwarding signature across environments | Bind audience/authority |
| Proxy auto-retries | Nonce gets reused | Policy avoiding auto-replay or handling failures properly |
| Load balancer switches instance | Local replay/idempotency store misses record | Shared durable state |
| Multi-region split-brain | Two owners for the same operation key | Strong consistency/routing/fencing |

### 12.3 Relationship to HTTP Message Framing

Do not hash arbitrary HTTP/1.1 chunk delimiters or HTTP/2 DATA frame boundaries. Raw-body signing must define payload bytes at the **trust boundary after HTTP framing**; Content-Encoding is a separate choice requiring explicit binding.

A verifier hashing a different body than the business handler creates authentication failures or parser differential vulnerabilities. Never use a deserialized JSON object to recompute the body digest if the profile specifies raw bytes.

## 13. Key Rotation During Active Retries

A retry can occur right as a shared secret is being rotated:

```text
Attempt A (before rotation):
  keyId = key-2026-11
  nonce = N1
  signature = HMAC(oldKey, ... N1 ... idempotencyKey K ...)

Attempt B (after rotation):
  keyId = key-2026-12
  nonce = N2
  signature = HMAC(newKey, ... N2 ... idempotencyKey K ...)
```

If both attempts belong to the **same authenticated client/tenant and operation K**, the business idempotency store must recognize the same operation even though the key ID changed. Key rotation must never create a new business transaction.

The server must still:

- Select the secret by `clientId + keyId + audience + signingProfile`.
- Reject revoked/expired keys per key policy.
- Never try all keys until a MAC matches.
- Sign the key ID or bind it accurately to prevent confusion.
- Keep replay uniqueness scoped by client/audience if the profile specifies, rather than splitting by key ID inadvertently.
- Enforce TLS, least privilege, and revocation workflows upon secret compromise.

**There is no rule** exempting retries from key policy just because an earlier attempt passed. New attempts must authenticate with a currently permitted key.

## 14. Security Around Cached Responses and Key Misuse

### 14.1 Cached Results Can Contain Sensitive Data

Suppose a response returns tokens, account numbers, addresses, or receipts with PII. If the server uses an overly broad idempotency scope and lets another caller send the same key to fetch the cached result, that is a **critical authorization flaw**.

Before returning a cached response:

1. Authenticate the current request against MAC/key policy.
2. Check replay protection for the current attempt.
3. Verify current authorization for identity/resource/tenant.
4. Look up the idempotency record within the verified principal/tenant/operation scope.
5. Compare the fingerprint; return only the result belonging to that operation and allowed by data-access policy.
6. Check what format the stored response uses and whether it contains sensitive data or changed schema versions.

**Never use an idempotency key as a bearer token**. Knowing the key is insufficient to access someone else's result.

### 14.2 Prevent Attackers from Pre-Claiming Business Keys

If the server records the idempotency key **before HMAC/authorization**, an attacker can plant colliding keys to block legitimate clients or influence results. Verify identity and permissions before creating or using operation records.

Likewise, never claim replay nonces before MAC passes; otherwise an attacker can submit predicted nonces to bloat the store or pre-burn valid nonces.

### 14.3 Swapping Keys to "Dodge Conflicts" Is Wrong

When the backend returns `CONFLICT` due to same idempotency key with a different payload, the client **must not auto-generate a new idempotency key and retry** without confirming it is genuinely a new business operation. Doing so can create a duplicate transaction instead of fixing the payload mismatch.

A stable key is what protects the user from double execution during network uncertainty.

## 15. Observability and Incident Response

When retries spike abnormally, classify signals clearly:

| Metric/event | Meaning | How to use |
| --- | --- | --- |
| `hmac.signature_invalid` | Invalid MAC | Check keys/canonicalization; do not label as idempotency hit |
| `hmac.timestamp_expired` | Signed attempt too old | Look for queue delays, clock skew |
| `hmac.nonce_replay` | Nonce already claimed | Look for client/gateway auto-retrying the same signature |
| `hmac.replay_store_unavailable` | Nonce state unknown | Fail closed, alert on availability |
| `idempotency.created` | New operation owner | Track started operations |
| `idempotency.cached` | Retry read stored result | Measure duplicate-prevention effectiveness |
| `idempotency.in_progress` | Operation lacks final result | Monitor stuck entries / leases / reconciliation |
| `idempotency.conflict` | Same key, different fingerprint | Catch SDK/body bugs or abuse |
| `idempotency.unknown` | External side effect uncertain | Prioritize reconciliation |
| `business.authorization_denied` | Identity lacks permission | Do not confuse with replay |

Metrics should use low-cardinality labels such as result, route template, region, version, and operation type; never use raw nonces, signatures, full idempotency keys, or request bodies as labels.

Structured logs may record correlation IDs, opaque client references, operation types, attempt numbers, key IDs, replay/idempotency statuses, latencies, and error categories per data-protection policy. **Never log shared secrets, expected MACs, full financial bodies, or beneficiary details**.

### 15.1 If a Side Effect Duplicates Despite Idempotency

Investigate in order:

1. Did the two requests use the **same idempotency key** and same authenticated scope?
2. Did the client swap the business key on timeout or redirect?
3. Was the idempotency record written **before or after** the side effect? Was there a race?
4. Were the DB transaction and result update atomic?
5. Does the external provider support idempotency keys, and did the backend pass the **same key** on every retry?
6. Was there a crash between provider success and result persistence, making the next run treat it as "unprocessed"?
7. Did the idempotency TTL expire before the retry horizon?
8. Was there multi-region split-brain, backup restore/eviction, or a cache-only store?
9. Did a gateway auto-retry an old request bypassing a verifier or authorization?
10. Did client/key rotation, route changes, or canonicalization split the scope?

Do not blame an attacker or HMAC by default. Analyze the full pipeline and perform transaction reconciliation.

## 16. Safe Retry Testing Matrix

| Test case | Condition | Expectation |
| --- | --- | --- |
| First transmission | Valid MAC/time, fresh nonce, business key absent | Execute once, persist result |
| Exact network replay | Same timestamp/nonce/tag/body | Replay store rejects, no business execution |
| Re-signed retry | Fresh nonce, fresh tag, same key/fingerprint | Cached result or pending, no new side effect |
| Retry within same second | Equal timestamp, different nonce | Still a valid new attempt |
| Retry with different body | Same business key, different body hash | Conflict, do not execute |
| Retry with different target | Same key, different target/operation | Conflict or clear scope policy; no cross-contamination |
| Retry across tenants | Same idempotency string, different tenant | Scope isolation, no cached result leak |
| Retry across key rotation | New active key ID, same authenticated client/business key | Still the same operation |
| Revoked key | HMAC might match old key | Key policy rejects |
| Tampered idempotency header | Old signature | `BAD_SIGNATURE` |
| Tampered nonce header | Old signature | `BAD_SIGNATURE` |
| Stale timestamp properly signed | Valid HMAC | Time gate rejects |
| Duplicate nonce header | Ambiguous HTTP parsing | Reject |
| Duplicate idempotency header | Two values or differing case | Reject |
| JSON reformatted after signing raw bytes | Body hash changes | MAC mismatch |
| JSON re-serialized before retry | Same semantics, different raw bytes | Conflict under raw fingerprint |
| Replay store timeout | Claim uncertain | Fail closed |
| Idempotency store timeout | Unknown owner/state | Do not execute new side effects |
| Two parallel attempts | Same business key, distinct nonces | Only one owner; other sees pending/cached |
| Two HTTP instances | Shared idempotency database | One side effect |
| Multi-region failover | Two regions receive same operation | Fencing/consistency prevents two owners |
| Crash after inserting PENDING | Before side effect | Clear recovery/lease policy |
| Crash after external success | Before saving result | Reconcile/provider key, do not blindly recall |
| Retry after retention expires | Business key purged | Per contract, guarded by transaction ID if needed |
| HTTP client auto-retry | Sends exact same signed request | Likely blocked by nonce replay; requires proper policy |
| Host redirect | Target/authority changes | Do not blindly forward old tag; only re-sign for permitted audience |
| 429/503 Retry-After | Transient error | Backoff + retry budget + idempotency |
| 401/403 | Wrong key/missing permission | Do not retry indefinitely |
| Sensitive cached response | Another client knows key | Cannot access the other client's result |
| Retry after commit + lost response | Client builds new attempt | Returns stored receipt, side effect still one |
| Intentional repeat business request | New operation ID | Created only per permissions/policy |
| Negative authorization test | Valid MAC and nonce, missing permission | Rejected before business result |

### 16.1 Golden Test Vectors for Canonical/HMAC

For cross-language compatibility across Java/Go/Node, produce fixed vectors:

```text
profile: hmac-safe-retry-v1
algorithm: HmacSHA256
test_secret_hex: <32-byte-test-key>
audience: payments-api-prod
client_id: partner-01
key_id: key-2026-11
method: POST
raw_target: /v1/transfers?mode=commit
content_type: application/json
idempotency_key: transfer-101
timestamp_attempt_1: <fixed-epoch-seconds>
nonce_attempt_1: <base64url-22-chars>
timestamp_attempt_2: <fixed-epoch-seconds>
nonce_attempt_2: <different-base64url-22-chars>
body_utf8_hex: <exact-body-bytes>
body_sha256_hex: <64-lowercase-hex>
canonical_attempt_1_hex: <exact-canonical-bytes>
canonical_attempt_2_hex: <exact-canonical-bytes>
signature_attempt_1_base64url: <43-chars>
signature_attempt_2_base64url: <43-chars>
stable_business_fingerprint_hex: <64-lowercase-hex>
```

This is a **suggested format**; `<...>` entries are placeholders, not precomputed digests/tags. In real tests, use fixed test secrets, fixed nonces in unit tests only, populate all bytes/tags from an independent implementation, and verify negative vectors too.

### 16.2 End-to-End Tests Must Include Failure Injection

A test where "client sends one request and gets 201" does not verify retry handling. Inject failures at:

- Connection drop **before** server receipt.
- Response loss **after** business commit.
- Idempotency store timeout after owner insert.
- DB transaction rollback before side effect.
- External provider success with backend losing the response.
- A worker crash after setting `IN_PROGRESS`.
- Two network attempts with the same key racing across two API instances.
- Failover between primary and replica.
- Client switching active key ID mid-retry.
- Gateway auto-retrying a signed attempt without re-signing.

In each test, count **actual side effects** and check receipts/results, not just HTTP statuses. Uncertain states require clear reconciliation mechanisms.

## 17. Practical Exercises

**Exercise 1 — Build timelines:** Draw three timelines where attempt A (a) never reached the server, (b) is still running, and (c) committed but lost the response. For each case, explain retrying with a fresh nonce, same business key, and store outcome.

**Exercise 2 — Replay vs. idempotency:** Run `SafeRetryHmacDemo`. Explain why exact network replay returns `REPLAY` whereas a re-signed request with a fresh nonce returns `CACHED`.

**Exercise 3 — Stable fingerprint:** Add a signed `X-Tenant-Id` header checked by authorization and update the request fingerprint accordingly. Why exclude nonce, timestamp, and key ID from the business fingerprint?

**Exercise 4 — Conflict:** Sign a new request with the same idempotency key but a different amount. Design the error response and guarantee no duplicate side effect runs. Why should the client not auto-generate a different key to bypass the conflict?

**Exercise 5 — Concurrent calls:** Launch two threads with the same operation key and different nonces, letting the business handler sleep randomly between claim and commit. Prove there is only one owner and the contender sees `IN_PROGRESS`/`CACHED` without executing.

**Exercise 6 — Crash recovery:** Draw the state machine when the service crashes after external provider success but before saving the result. Design provider idempotency, status lookup, outbox, and lease/fencing.

**Exercise 7 — TTL:** Propose a nonce TTL for `PAST=300`, `FUTURE=60` and an idempotency retention for a payment API permitting retries for 24 hours. Explain why the two TTLs must differ.

**Exercise 8 — Java HttpClient:** Build an `HttpRequest` from a pre-serialized raw JSON byte array, signing close to the network attempt; design a retry wrapper controlling redirects and avoiding resending old nonces. Do not send requests to external systems without authorization.

**Exercise 9 — Gateway:** Test HTTP/2 → HTTP/1.1, proxy URI rewrites, Content-Encoding, and gateway retries. Identify which hop is allowed to re-sign and where replay/idempotency state lives.

**Exercise 10 — Rotation:** Have attempt A use the old key ID and attempt B use the new key ID for the same authenticated tenant/client/idempotency key. Prove the business operation is not split into two records due to key ID.

**Exercise 11 — Cached result authorization:** Let clients A and B both use key string `transfer-101`. Design scoping/authorization so B cannot fetch A's sensitive receipt despite knowing the key.

**Exercise 12 — Incident simulation:** Simulate a retry storm triggered by `503` and idempotency store failures. Propose retry budgets, backoff+jitter, circuit breakers, admission control, and telemetry that leaks no secrets.

## 18. Self-Check Questions

1. Why does a response-read timeout not prove no side effect occurred?
2. Which distinct units of work do a nonce and an idempotency key identify?
3. When retrying the same operation, which fields must be fresh and which must stay stable?
4. Why must you not resend the exact signed request whose nonce the server already claimed?
5. Why can a valid HMAC and a fresh nonce still cause a double payment?
6. How must the same idempotency key with a different body hash be handled?
7. Should the business fingerprint include timestamp, nonce, or key ID? Why?
8. Why must the idempotency store establish atomic ownership before any side effect occurs?
9. Why does inserting an idempotency row before an external call fail to guarantee exactly-once on crash?
10. How do `IN_PROGRESS` and `UNKNOWN` differ when retrying?
11. Why is idempotency retention typically longer than the replay nonce TTL?
12. Does changing key ID during rotation automatically create a new business operation?
13. How will the replay store treat a gateway auto-retry reusing the same signature?
14. When should exponential backoff and retry budgets be used?
15. Why is `ThreadLocalRandom` acceptable for jitter but unfit for cryptographic nonces?
16. Why must another client knowing an idempotency key not be allowed to read a cached receipt?
17. Is retrying a POST operation always forbidden by HTTP semantics?
18. Does a `503` response prove the provider did not perform the side effect?
19. Why must you test crashes between provider success and saving the idempotency result?
20. Do valid HMAC, nonce, and idempotency imply the client is authorized to transfer funds from any tenant?

**Key takeaway:** A *safe retry* means **creating a new signed HTTP attempt with a fresh timestamp/nonce/HMAC**, while **keeping the idempotency key and operation content unchanged** for the same business action. The server verifies the canonical request from actual received data, checks active key, timestamp, atomic nonce claim, and permissions, and then enforces **atomic idempotency ownership and durable result storage**. Exact replays must be blocked, whereas valid retries receive the stored outcome or pending status without creating extra side effects. With external providers, add recovery/reconciliation/outbox or provider idempotency; a timeout is never conclusive proof that a transaction did not commit.
