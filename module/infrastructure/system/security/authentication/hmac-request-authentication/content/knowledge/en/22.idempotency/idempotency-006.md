# Response Cache in Idempotency for HMAC HTTP Request Authentication

A **response cache** in **idempotency** is a store holding the **determined outcome** of a side-effecting operation and returning that outcome when a client retries the **same business intent** with the same `Idempotency-Key`. This is not simply a performance cache like an HTTP GET cache: a response cache must bind to the **business key, request fingerprint, processing state, and committed outcome**, while preventing the same task from running twice when retries arrive concurrently.

This lesson belongs to the **Idempotency** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module scope covers HTTP request authentication using **HMAC with a shared secret** and a canonical request containing method, URI, signed headers/body; practicing signature verification, timestamp/nonce anti-replay, key rotation, proxy/gateway testing, and distinguishing authentication from authorization. The **Response cache** lesson combines those mechanisms around one goal: **how can retries remain safe when responses are lost, requests time out, or networks drop, without producing duplicate side effects?**

**Principle:** On every retry, the client still generates a **fresh timestamp, fresh nonce, and fresh HMAC signature**, while keeping the **`Idempotency-Key`** and **business intent** unchanged. The server must **verify HMAC, freshness, nonce, and permissions on every request** before accessing the response cache under a properly scoped key. Never bypass HMAC merely because an idempotency key is found in the cache.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how an **idempotency response cache** differs from an HTTP cache, nonce store, and business idempotency record.
2. Design cache keys by **audience + authenticated client + tenant + operation + Idempotency-Key**, never scoping arbitrarily by nonce or key ID.
3. Compute a **stable request fingerprint** from method, raw target, content type, body digest, and meaningful business inputs; **exclude** attempt-varying nonces/timestamps/signatures.
4. Design the `IN_PROGRESS`, `COMPLETED`, and `UNKNOWN/RECONCILIATION` state machine; distinguish a same-fingerprint cache hit from a differing-payload key collision.
5. Guarantee **atomic reservation** and **result persistence** with transactions/unique constraints; understand limitations when calling out-of-DB services.
6. Specify HTTP statuses, which statuses/bodies/headers may be replayed, retention TTLs, and handling of timeouts or 5xx errors.
7. Practice Java 17 with HMAC-SHA256, timestamp/nonce, `ConcurrentHashMap.computeIfAbsent`, concurrency tests, old-key/fresh-nonce retries, key rotation, and authorization checks.
8. Test gateways, sensitive data handling, cache poisoning, double execution, ambiguous commits, and expiry.

## 2. Real-World Problem: Server Created the Transaction, Client Never Got the Response

Suppose a client sends:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Tenant-Id: shop-01
X-Key-Id: key-2026-11
X-Timestamp: <epoch-seconds>
X-Nonce: <32-lowercase-hex-characters>
Idempotency-Key: <32-lowercase-hex-characters>
X-Content-SHA256: <64-lowercase-hex-characters>
X-Signature: <base64-hmac-sha256-full-tag>

{"orderId":"order-123","amount":50000}
~~~

Values inside `<...>` are placeholders; real requests must contain concrete values with HMAC computed properly over the canonical request.

Incident sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant V as HMAC verifier
    participant D as Idempotency + business DB
    C->>V: Request A: idem=K, nonce=N1, ts=T1, HMAC=S1
    V->>V: HMAC/freshness/nonce/authz PASS
    V->>D: Atomic reserve K; create payment P; persist response
    D-->>V: HTTP 201, paymentId=P
    Note over V,C: Response lost on network
    C->>V: Request B: idem=K, nonce=N2, ts=T2, HMAC=S2
    V->>V: Authenticate request B independently
    V->>D: Lookup K + stable fingerprint
    D-->>V: Completed: HTTP 201, paymentId=P
    V-->>C: Return result P, do not create new payment
~~~

**The issue is not "invalid HMAC"**: both A and B can be validly signed. Nonce `N2` differs from `N1`, so the replay detector will accept B. Without idempotency on the backend, A and B can create **two distinct transactions**, even though the client had only one payment intent.

| Mechanism | Key / object | Purpose |
| --- | --- | --- |
| HMAC verification | Shared secret + canonical request bytes | Authenticates the request and covered fields. |
| Nonce replay guard | `(audience, clientId, nonce)` | Prevents **the exact same nonce** from being reused within the freshness window. |
| **Idempotency response cache** | `(audience, clientId, tenant, operation, idemKey)` | Recognizes the **same business intent** despite a new nonce/HMAC and returns the processed outcome. |
| Business uniqueness | Order ID, payment reference, or transaction identifier | Protects long-term business invariants, even after cache TTL expires. |
| Authorization | Identity + tenant + operation + resource | Decides who may view/initiate the operation and **view the stored response**. |

### 2.1. What Happens If Retrying with the Same Nonce?

Retrying the **verbatim request** with `nonce=N1` will be rejected by the nonce store even if both signature and idempotency key are valid. That is the intended anti-replay behavior. To retry a valid intent after a timeout, the client **signs a new request with a fresh nonce/timestamp**, keeping `Idempotency-Key=K` and the same business inputs.

### 2.2. A Cache Hit Never Allows Skipping Authentication

Never write:

~~~text
if (cache.contains(idempotencyKey)) {
    return cache.get(idempotencyKey);  // WRONG: no HMAC/authorization yet.
}
verifyHmac(request);
~~~

An attacker without the shared secret could guess or read a key, replay it, and harvest the response. The right order is **strict parse → verify HMAC → timestamp/nonce → authorization → idempotency lookup**. Depending on architecture, lightweight format/resource-limit checks may run before HMAC, but you must never return a sensitive response before identity and permissions are verified.

## 3. Idempotency-Key and Cache Namespace

### 3.1. Idempotency-Key Must Be in the Canonical Request

The example contract uses a single `Idempotency-Key` of 16 random bytes encoded as **32 lowercase hex characters**.

~~~java
import java.security.SecureRandom;
import java.util.HexFormat;

byte[] random = new byte[16];
new SecureRandom().nextBytes(random);
String idempotencyKey = HexFormat.of().formatHex(random);
~~~

The client creates the key **once per business intent**, persists it long enough to cover retries, and **never** generates a new key simply because the previous send timed out. For a new business intent, create a new key. Using a CSPRNG and matching the contract format reduces accidental collisions and key guessing.

**Idempotency-Key must be HMAC-signed.** If this header sits outside the canonical input, an attacker or proxy can change the key on a valid request without breaking the tag, causing the backend to create a new operation or read the wrong response.

### 3.2. Key Scoping Against Cross-Client and Cross-Tenant Leakage

Illustrative cache key:

~~~text
cacheKey = encodeTuple(
    audience,
    authenticatedClientId,
    authorizedTenantId,
    operationId,
    idempotencyKey
)
~~~

In the example:

~~~text
audience       = payments-api
clientId       = partner-42
tenantId       = shop-01
operationId    = POST:/v1/payments
idempotencyKey = 9af0cb1496474a91b351072e9d7c2eae
~~~

| Component | Why include it? |
| --- | --- |
| Audience | Prevents sharing responses across services in different trust domains. |
| Authenticated client ID | Identical key strings from two clients must not collide or leak outcomes. |
| Authorized tenant ID | A client with multiple tenants must not read another tenant's response via colliding keys. |
| Operation ID | Prevents returning a create-payment response for a refund or different job. |
| Idempotency-Key | Identifies one specific client intent within that namespace. |

**Do not include timestamp, nonce, or HMAC tag in the cache key**: they **must change** on retry, which would cause cache misses and break idempotency. **Do not include key ID in the cache key by default**: when rotating from an old key to a new key, an in-flight retry must still receive **the same result** if client and scope are unchanged.

Client-asserted `clientId`/`tenantId` values are **untrusted** before HMAC and authorization pass. Never use them to disclose responses prior to those checks.

### 3.3. Tuple Encoding and Storage Key Hashing

If a store key is concatenated as `audience + ":" + client + ":" + tenant + ":" + key`, a colon inside any component introduces ambiguity. Validate alphabets or use **length-prefixed serialization**; you may hash the canonical tuple bytes with SHA-256 to keep storage keys fixed-size.

~~~text
scopeBytes = encodeLengthPrefixed(audience, client, tenant, operation, idemKey)
storageKey = "idem:v1:" + lowerHex(SHA256(scopeBytes))
~~~

Hashing the cache key **does not replace** authentication/authorization; it merely gives storage uniform keys free of special characters. Version the encoding so all replicas derive identical keys.

## 4. Request Fingerprint: Same Key with Different Content Must Be Rejected

A reused idempotency key **is not enough** to prove the intent matches. Example:

~~~http
Idempotency-Key: 9af0cb1496474a91b351072e9d7c2eae

{"orderId":"order-123","amount":50000}
~~~

Later the client (or a bug) sends:

~~~http
Idempotency-Key: 9af0cb1496474a91b351072e9d7c2eae

{"orderId":"order-123","amount":90000}
~~~

If the cache inspects only the key and returns the initial 201, the client might **mistakenly believe** the 90000 transaction was processed. If the backend sees the key and runs the new body anyway, idempotency is violated.

**Rule:** same idempotency key + **same fingerprint** → old result or `IN_PROGRESS`; same key + **different fingerprint** → reject as **key reuse conflict** (e.g., HTTP 409). Never overwrite the original fingerprint and never execute the second body.

### 4.1. What Data Belongs in the Fingerprint?

Fingerprint version `IDEMPOTENCY-FINGERPRINT-V1` is computed by the server from the **authenticated request**, e.g.:

~~~text
IDEMPOTENCY-FINGERPRINT-V1
POST
/v1/payments?currency=VND
audience:payments-api
tenant:shop-01
content-type:application/json
body-sha256:<lowerhex-SHA256(bodyBytes)>
~~~

Then:

~~~text
fingerprint = lowerHex(SHA256(UTF8(fingerprintInput)))
~~~

Because `bodyBytes` in the example is the exact serialized JSON **without server-side JSON canonicalization**, two byte-different JSON documents (even differing only in key order or whitespace) yield different fingerprints. This choice is **conservative**: it may reject two semantically identical JSONs, in exchange for preventing accidental merging of byte-different payloads. If semantic comparison is required, define an explicit **schema canonicalization and business identity contract** rather than trimming/normalizing arbitrarily.

| Include in fingerprint/namespace | Exclude from stable fingerprint |
| --- | --- |
| Signed method / effective action | Fresh signed timestamp of retry |
| Raw URI/query or stable canonical operation/route | Fresh nonce of retry |
| Tenant, audience, client scope | Retry HMAC signature value |
| Content-Type / Content-Encoding per contract | Retry Key ID if permissions stay unchanged |
| SHA-256 of exact received body bytes; business params | Tracing/request ID headers unrelated to semantics |
| Schema/representation version | Proxy headers injected by untrusted hops |

The idempotency key itself is already in the **cache namespace**, so it need not be repeated in the fingerprint; if included, always use the **exact HMAC-signed value**. For APIs with other semantic headers like currency, region, or target account, bind them in the canonical request and fingerprint.

### 4.2. The Fingerprint Is a Digest, Not HMAC Authorization

A SHA-256 fingerprint detects input differences; it is **not a secret** and does not replace request HMAC. SHA-256 collision resistance suits fingerprinting, yet real safety also requires covering the **right set of fields**; a hash omitting `amount` or `destinationAccount` leaves those fields unprotected regardless of collision resistance.

## 5. Response Cache State Machine

You cannot simply store an `idempotencyKey -> responseBody` map. In practice, request B can arrive **while A is still processing**.

~~~mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: Atomic reserve(key,fingerprint)
    IN_PROGRESS --> COMPLETED: Business commit + response persisted
    IN_PROGRESS --> UNKNOWN: Crash/timeout after possible side effect
    IN_PROGRESS --> FAILED_RETRYABLE: Proven no side effect yet (per policy)
    FAILED_RETRYABLE --> IN_PROGRESS: Controlled retry
    UNKNOWN --> COMPLETED: Reconcile business outcome
    UNKNOWN --> REQUIRES_REVIEW: Unable to determine outcome
    COMPLETED --> EXPIRED: Published retention elapsed
    EXPIRED --> [*]
~~~

Illustrative states:

| State | Meaning | Retry behavior with same key/fingerprint |
| --- | --- | --- |
| **ABSENT** | No idempotency record within retention | Can atomically reserve and execute anew. |
| **`IN_PROGRESS`** | A worker currently owns processing | Do not spawn a second side effect; may return `202 Processing`/`409 In progress` or wait boundedly. |
| **`COMPLETED`** | Outcome committed and replayable response persisted | Return saved status/body/vetted headers; do not run business logic again. |
| **`UNKNOWN`** | Uncertain whether side effect completed | **Do not auto-rerun**; reconcile via business reference / idempotent downstream. |
| **`FAILED_RETRYABLE`** | Proven no side effect occurred and policy allows retry | Allow controlled retry / atomic takeover. |
| **`EXPIRED`** | Record expired per contract retention | May be treated as a new intent absent long-lived business uniqueness. |

**State must be updated atomically with the invariants being protected.** A `COMPLETED` record must only be published once the business outcome is durably persisted per transaction policy. Updating the response cache **before** committing the payment can cause retries to receive "paid" even when the payment rolls back.

### 5.1. Concurrent First Requests: Only One Owner

~~~mermaid
sequenceDiagram
    participant A as Request A (nonce N1)
    participant B as Request B (nonce N2)
    participant I as Idempotency store
    participant P as Payment processor
    par Same Idempotency-Key=K
        A->>I: Reserve-if-absent K, fingerprint F
    and
        B->>I: Reserve-if-absent K, fingerprint F
    end
    I-->>A: e.g. CREATED / owner
    I-->>B: EXISTING / IN_PROGRESS
    A->>P: Execute payment once
    B-->>B: Do not execute payment
    P-->>A: Payment P committed
    A->>I: Save COMPLETED + status/body
    I-->>A: Persisted
    Note over A,B: Subsequent retries receive saved response
~~~

A and B could swap roles; the invariant is **at most one owner processes a given key/fingerprint** within the same namespace under normal store operation. If a request arrives with a **different fingerprint**, return conflict even while the first record is `IN_PROGRESS`.

### 5.2. How Durable Must the Response Cache Be?

If a payment commits while the response cache lives on non-durable Redis, a failover can **lose the `COMPLETED` record**; a retry of `Idempotency-Key=K` then looks like a brand-new request and can create a duplicate payment. Thus **the cache acts as a business-integrity store**, not merely an optimization.

Stronger options include SQL transactions committing payment and idempotency outcome in the same DB, unique constraints on business IDs, durable downstream idempotency keys, outboxes, or reconciliation processes. No "exactly once" magic emerges from a `ConcurrentHashMap` or cache `SET NX` alone.

## 6. Designing Cached and Replayed Responses

### 6.1. What Outcome Should Be Stored?

For a successful response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/payments/pay-000001

{"paymentId":"pay-000001","status":"CREATED"}
~~~

The record should store the **HTTP status, stabilized response body, and whitelisted response metadata**; alternatively, instead of storing full JSON, store the **business outcome ID** and reconstruct the response from durable source-of-truth state on retry. Either choice must keep all contract-promised information consistent for the caller.

**Do not** blindly copy all HTTP response headers into the cache:

- `Date`, `Server`, `Connection`, `Transfer-Encoding`, `Content-Length`, and hop-specific/transport metadata should be regenerated by the HTTP stack or computed from the actual body sent.
- `Set-Cookie`, bearer tokens, response HMAC nonces, session headers, or credentials can cause **session leakage** if replayed verbatim.
- Representation headers (`Content-Encoding`, `ETag`, `Vary`) need policies consistent with the returned body representation.
- `Location` or resource IDs may be stored if they are immutable committed outcomes and the caller remains authorized to see them.

**Sensitive cached responses must be tenant-scoped and re-authorized on every read**, with encryption at rest, RBAC controls, and policy-compliant logging. Never let one client guess another client's idempotency key and retrieve JSON containing payments or account details.

### 6.2. Responses in the `IN_PROGRESS` State

Two illustrative options:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Retry-After: 2

{"status":"PROCESSING","message":"Retry with same Idempotency-Key"}
~~~

or a dedicated conflict error (`409`) for in-progress state. The contract must distinguish **409 due to key reuse with a different fingerprint** from "prior request still processing"; never let clients mistake `202` for **payment committed**. `Retry-After` is a hint, not a guaranteed deadline.

When retrying, the client needs a **fresh nonce/timestamp/signature**; never resend the exact same signature/nonce expecting the response cache to answer.

### 6.3. Should HTTP 4xx and 5xx Be Cached?

There is no single default policy valid for all APIs:

| Outcome | Policy guidance |
| --- | --- |
| `201`/`200` after commit | Can persist response durably and replay identically to the initial outcome. |
| `202` accepting a long-running job | Persist **durable job ID/status** so retries point to the same job without creating a second one. |
| `400` validation before side effect | May avoid reserving or cache deterministic errors short-term; specify clearly in contract. |
| `401`/`403` on retry | **Never return cached business response** when the current request is unauthenticated/unauthorized. |
| `409` same key, different fingerprint | Conflict; do not overwrite the original record. |
| `429` rate limit | Do not treat as a committed business outcome; keep rate policy separate from outcome cache. |
| `500` definitely before side effect | May permit controlled retry after verifying no side effect occurred. |
| Timeout/`500` after possible side effect | **`UNKNOWN`**, reconcile; never automatically rerun just because status was `500`. |

Some APIs intentionally cache `500` responses as part of their contract. If adopting that approach, assess whether **side effects did or did not occur**, TTL, and how clients discover the real outcome; never assume `5xx` always means uncommitted.

## 7. HMAC-Signed Retries and Response Cache: Security Ordering

~~~mermaid
flowchart TD
    A["New request or retry at trusted ingress"] --> B["Strict HTTP parse: method, URI, headers/body, duplicates"]
    B --> C["Decode HMAC signature; select key by client/key ID"]
    C --> D["Recompute canonical: method/URI/headers/body + idem key"]
    D --> E{"Full HMAC tag valid? Key active?"}
    E -->|No| X["401 / authentication reject"]
    E -->|Yes| F{"Timestamp fresh and nonce atomically claimed?"}
    F -->|No| X
    F -->|Yes| G{"Current authorization for tenant/action/resource?"}
    G -->|No| Y["403 / deny, do not return cached body"]
    G -->|Yes| H["Build stable fingerprint and scoped cache key"]
    H --> I{"Atomic lookup/reserve state?"}
    I -->|Key has different fingerprint| J["409 key reuse conflict"]
    I -->|COMPLETED same fingerprint| K["Replay cached outcome, no side effect"]
    I -->|IN_PROGRESS same fingerprint| L["202 Processing / bounded wait"]
    I -->|NEW reservation| M["Execute once + persist outcome"]
    M --> N["COMPLETED: return original outcome"]
    I -->|UNKNOWN| O["Reconcile, do not auto-execute again"]
~~~

**Note:** A pipeline can reorder side-effect-free checks to save CPU (such as format validation or timestamp checks before HMAC), yet **reading/returning sensitive cached responses must come after authn/authz**, and business logic must never run before nonce and idempotency reservations are secured.

### 7.1. Why Do Nonces and Idempotency Keys Have Different TTLs?

Under an illustrative timestamp policy of `pastWindow = 300 seconds`, `futureTolerance = 60 seconds`, and safety margin `10 seconds`, the nonce store must retain nonces for about **370 seconds** from earliest claim, or until `signedTimestamp + 300 + margin`. That is the **authentication / anti-replay** window.

An idempotency record may need **24 hours** or multiple days depending on retry SLAs and legal/business obligations. That is the **business intent** window, not the HMAC window. If the cache record expires while the business transaction remains, a **business unique ID** can still prevent duplicate creation.

~~~text
nonceRetention ~= 300 + 60 + 10 = 370 seconds (example)
idempotencyRetention = 24 hours (example, must be published)
businessUniqueness   = domain-driven (often much longer)
~~~

Never set idempotency TTL equal to nonce TTL and then allow a retry 10 minutes later to create a second payment when the contract promised multi-hour retry safety.

### 7.2. HMAC Key Rotation Across Retries

Suppose request A is signed with `key-2026-11`, and retry B after rotation is signed with `key-2026-12`. Both must be verified against **each request's exact key record**; if the old key was revoked, requests using it are not "exempted" just because a cache entry exists. When B is valid and shares the same idempotency key/fingerprint, the backend should **return the old outcome**.

Do not put key ID into the response cache namespace without a very specific business reason: switching keys would cause a cache miss and risk double execution.

## 8. SQL Transactions and Unique Constraints for Durable Response Storage

An illustrative PostgreSQL schema:

~~~sql
CREATE TABLE idempotency_responses (
    audience           text NOT NULL,
    client_id          text NOT NULL,
    tenant_id          text NOT NULL,
    operation_id       text NOT NULL,
    idempotency_key    text NOT NULL,
    fingerprint_sha256 char(64) NOT NULL,
    state              text NOT NULL
                       CHECK (state IN ('IN_PROGRESS','COMPLETED','UNKNOWN')),
    response_status    integer,
    response_type      text,
    response_body      bytea,
    resource_id        text,
    created_at         timestamptz NOT NULL DEFAULT now(),
    expires_at         timestamptz NOT NULL,
    PRIMARY KEY (
        audience, client_id, tenant_id, operation_id, idempotency_key
    ),
    CHECK (
        (state <> 'COMPLETED') OR
        (response_status IS NOT NULL AND response_body IS NOT NULL)
    )
);
~~~

The unique primary key ensures concurrent transactions with the same scope/key cannot create **two coexisting reservations**. An example reservation step:

~~~sql
INSERT INTO idempotency_responses (
    audience, client_id, tenant_id, operation_id, idempotency_key,
    fingerprint_sha256, state, expires_at
) VALUES ($1, $2, $3, $4, $5, $6, 'IN_PROGRESS', $7)
ON CONFLICT DO NOTHING
RETURNING idempotency_key;
~~~

**One row returned:** this caller owns the new reservation and may proceed per the state machine. **Zero rows:** record already exists; read it, check whether the fingerprint matches, and decide `COMPLETED`/`IN_PROGRESS`/`UNKNOWN`. **Never** do `SELECT` then `INSERT` without a unique constraint. With uncommitted concurrent transactions, the DB may wait for conflict resolution; design timeouts and rollbacks carefully.

### 8.1. When the Business Effect Lives in the Same Database

The easiest model to reason about keeps the **business write and completed outcome** inside **one DB transaction**, backed by strong uniqueness keys:

~~~text
BEGIN TRANSACTION
  1) INSERT idempotency reservation with unique constraint
  2) If not owner: do not execute business; return existing after transaction
  3) Insert/update payment and ledger with business invariant/unique ID
  4) Update idempotency record:
       state=COMPLETED,
       response_status=201,
       response_body=finalized outcome,
       resource_id=payment ID
COMMIT
Return response ONLY after commit succeeds.
~~~

If the transaction rolls back before commit, both the payment and response record roll back together. If the commit succeeds yet the HTTP response is lost, retries look up the `COMPLETED` record and return the **exact same payment**.

Never hold a DB transaction open across an HTTP call to an out-of-DB payment gateway expecting ACID to cover the gateway. For **external side effects**, use a durable state machine, **outbox**, downstream idempotency keys, and reconciliation.

### 8.2. When an External Payment Provider Times Out

Example:

~~~text
1) Persist IN_PROGRESS reservation for K
2) Call payment API with downstreamIdempotencyKey = K_scoped
3) Provider may have created payment P
4) Network timeout: caller misses provider response
5) Mark UNKNOWN, do not arbitrarily send a second payment command
6) Query provider by stable business reference/K_scoped
7) Reconcile P and persist COMPLETED + response
8) Client retries only inspect state, never re-executing duplicates
~~~

If the provider does not support idempotency or outcome lookup, **you cannot promise exactly-once side effects** from an application-layer response cache alone. Document the limitation and define `UNKNOWN`/manual reconciliation workflows.

## 9. Java 17: Simulating Signed Retries and Response Cache

The Java 17 program below fits in **a single file `IdempotencyResponseCacheExample.java`**. It demonstrates a signer, HMAC verifier, and a **simulated in-memory response cache**:

- Client sends a payment-creation request with `Idempotency-Key=K`, random nonce, and signed timestamp.
- Verifier checks standard padded Base64 signature, full 32-byte HMAC-SHA256, body digest, and key policy; claims the nonce.
- Authorization is evaluated on **every request** before reading the response cache.
- Cache uses `ConcurrentHashMap.computeIfAbsent` to elect **one owner**; other same-fingerprint requests receive `202` while processing or cached `201` once completed; differing payloads on the same key receive `409`.
- Tests fresh-nonce/fresh-timestamp retries, retries across key rotation, tampering, concurrent requests, and blocking responses for unauthorized tenants.

**Note:** this is a **unit-test illustration**, not a production payment implementation. A map inside a JVM lacks durability, TTLs, and distributed transactions; `IN_PROGRESS` could linger indefinitely on JVM crash or worker error; real safety requires a database, durability, reconciliation, and trustworthy HTTP middleware.

### 9.1. Signing Contract for the Example

The canonical request is built by joining with **LF 0x0A**, UTF-8, no trailing LF:

~~~text
HMAC-IDEMPOTENCY-RESPONSE-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-tenant-id:shop-01
x-key-id:<active-key-id>
x-timestamp:<epoch-seconds>
x-nonce:<32-lowercase-hex>
idempotency-key:<32-lowercase-hex>
content-type:application/json
x-content-sha256:<64-lowercase-hex>
~~~

`X-Signature` is excluded from canonical text because it is the HMAC output over that text. Timestamp and nonce **must change on retry**, while `idempotency-key` and business inputs **stay unchanged**. The server looks up the key by client ID + key ID, yet accepts the identity **only after** HMAC passes and key policy is satisfied.

### 9.2. Complete Illustrative Source Code

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class IdempotencyResponseCacheExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/payments?currency=VND";
    private static final String OPERATION = "POST:/v1/payments";
    private static final String AUDIENCE = "payments-api";
    private static final String CLIENT = "partner-42";
    private static final String TENANT = "shop-01";
    private static final String OLD_KEY = "key-2026-11";
    private static final String NEW_KEY = "key-2026-12";
    private static final String CONTENT_TYPE = "application/json";
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 60;

    record Request(
        String method, String target, String clientId, String tenantId,
        String keyId, String timestamp, String nonce, String idemKey,
        String contentType, String bodyHash, String signature, byte[] body
    ) {}

    record KeyRecord(
        String clientId, String keyId, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}

    // Result holds stable business data; do not retain raw auth headers.
    record Result(int status, String contentType, String body,
                  boolean fromCache) {}

    record CacheKey(String audience, String clientId, String tenantId,
                    String operation, String idemKey) {}

    static final class Entry {
        final String fingerprint;
        volatile Result completed;  // Null = processing or unknown outcome.

        Entry(String fingerprint) {
            this.fingerprint = fingerprint;
        }
    }

    // Single-JVM demo: no TTL, not durable, not cluster-safe.
    static final class ResponseCache {
        final ConcurrentHashMap<CacheKey, Entry> entries =
            new ConcurrentHashMap<>();
    }

    // Single-JVM demo: production needs atomic shared nonce store + TTL.
    static final class NonceStore {
        private final Set<String> used =
            ConcurrentHashMap.newKeySet();

        boolean claim(String audience, String client, String nonce) {
            return used.add(audience + ":" + client + ":" + nonce);
        }
    }

    static byte[] random32() {
        byte[] bytes = new byte[32];
        RNG.nextBytes(bytes);
        return bytes;
    }

    static String randomHex16() {
        byte[] bytes = new byte[16];
        RNG.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }

    static String sha256Hex(byte[] data)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(data));
    }

    static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8));
    }

    static String canonical(Request r, String actualBodyHash) {
        if (!METHOD.equals(r.method()) || !TARGET.equals(r.target()) ||
            !CLIENT.equals(r.clientId()) ||
            r.tenantId() == null ||
            !r.tenantId().matches("[a-z0-9-]{1,40}") ||
            !(OLD_KEY.equals(r.keyId()) || NEW_KEY.equals(r.keyId())) ||
            !CONTENT_TYPE.equals(r.contentType()) ||
            r.timestamp() == null ||
            !r.timestamp().matches("[1-9][0-9]{0,18}") ||
            r.nonce() == null ||
            !r.nonce().matches("[0-9a-f]{32}") ||
            r.idemKey() == null ||
            !r.idemKey().matches("[0-9a-f]{32}") ||
            actualBodyHash == null ||
            !actualBodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid signing contract");
        }
        return String.join("\n",
            "HMAC-IDEMPOTENCY-RESPONSE-V1",
            r.method(), r.target(),
            "audience:" + AUDIENCE,
            "x-client-id:" + r.clientId(),
            "x-tenant-id:" + r.tenantId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            "idempotency-key:" + r.idemKey(),
            "content-type:" + r.contentType(),
            "x-content-sha256:" + actualBodyHash);
    }

    static byte[] decodeFullHmacTag(String signature) {
        if (signature == null ||
            !signature.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] result = Base64.getDecoder().decode(signature);
            if (result.length != 32 ||
                !Base64.getEncoder().encodeToString(result)
                    .equals(signature)) {
                return null;
            }
            return result;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    static Long parseTimestamp(String timestamp) {
        if (timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(timestamp);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean fresh(long signed, long now) {
        try {
            return signed >= Math.subtractExact(now, PAST_SECONDS) &&
                   signed <= Math.addExact(now, FUTURE_SECONDS);
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static Request sign(String tenant, String keyId,
            byte[] secret, String idemKey, byte[] body, Clock clock)
            throws GeneralSecurityException {
        String nonce = randomHex16(); // EVERY retry gets a fresh nonce.
        String timestamp =
            Long.toString(clock.instant().getEpochSecond());
        String hash = sha256Hex(body);
        Request unsigned = new Request(
            METHOD, TARGET, CLIENT, tenant, keyId, timestamp,
            nonce, idemKey, CONTENT_TYPE, hash, "", body.clone());
        String text = canonical(unsigned, hash);
        String signature = Base64.getEncoder().encodeToString(
            hmac(secret, text));
        return new Request(
            METHOD, TARGET, CLIENT, tenant, keyId, timestamp,
            nonce, idemKey, CONTENT_TYPE, hash, signature, body.clone());
    }

    static boolean verifyAndClaim(Request r, Map<String, KeyRecord> keys,
            Clock clock, NonceStore nonceStore)
            throws GeneralSecurityException {
        if (r == null || r.body() == null ||
            r.body().length > 65536) {
            return false;
        }
        byte[] supplied = decodeFullHmacTag(r.signature());
        Long ts = parseTimestamp(r.timestamp());
        if (supplied == null || ts == null) {
            return false;
        }
        Instant at = clock.instant();
        if (!fresh(ts, at.getEpochSecond())) {
            return false;
        }

        final String signedText;
        try {
            String actualBodyHash = sha256Hex(r.body());
            if (!actualBodyHash.equals(r.bodyHash())) {
                return false;
            }
            signedText = canonical(r, actualBodyHash);
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        KeyRecord key = keys.get(r.clientId() + ":" + r.keyId());
        if (key == null || key.revoked() ||
            !r.clientId().equals(key.clientId()) ||
            !r.keyId().equals(key.keyId()) ||
            key.secret() == null || key.secret().length < 32 ||
            at.isBefore(key.activeFrom()) ||
            !at.isBefore(key.expiresAt())) {
            return false;
        }
        byte[] expected = hmac(key.secret(), signedText);
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, supplied)) {
            return false;
        }
        // Only claim nonce after HMAC. Idem cache is NEVER before this step.
        return nonceStore.claim(AUDIENCE, r.clientId(), r.nonce());
    }

    // Stable fingerprint: EXCLUDES nonce, timestamp, signature/key ID.
    static String fingerprint(Request r)
            throws GeneralSecurityException {
        String input = String.join("\n",
            "IDEMPOTENCY-FINGERPRINT-V1",
            r.method(), r.target(),
            "audience:" + AUDIENCE,
            "tenant:" + r.tenantId(),
            "content-type:" + r.contentType(),
            "body-sha256:" + sha256Hex(r.body()));
        return sha256Hex(input.getBytes(StandardCharsets.UTF_8));
    }

    static Result handle(Request r, Map<String, KeyRecord> keys,
            Clock clock, NonceStore nonceStore, ResponseCache cache,
            AtomicInteger businessExecutions)
            throws GeneralSecurityException {
        if (!verifyAndClaim(r, keys, clock, nonceStore)) {
            return new Result(401, "application/json",
                "{\"error\":\"UNAUTHENTICATED\"}", false);
        }

        // Simulate current authorization. In practice, query ACL/tenant.
        if (!TENANT.equals(r.tenantId())) {
            return new Result(403, "application/json",
                "{\"error\":\"FORBIDDEN\"}", false);
        }

        CacheKey key = new CacheKey(
            AUDIENCE, r.clientId(), r.tenantId(),
            OPERATION, r.idemKey());
        String currentFingerprint = fingerprint(r);
        AtomicBoolean owner = new AtomicBoolean(false);
        Entry entry = cache.entries.computeIfAbsent(key, k -> {
            owner.set(true);
            return new Entry(currentFingerprint);
        });

        if (!entry.fingerprint.equals(currentFingerprint)) {
            return new Result(409, "application/json",
                "{\"error\":\"IDEMPOTENCY_KEY_REUSED_WITH_NEW_INPUT\"}",
                false);
        }
        if (!owner.get()) {
            Result previous = entry.completed;
            if (previous != null) {
                return new Result(previous.status(),
                    previous.contentType(), previous.body(), true);
            }
            return new Result(202, "application/json",
                "{\"status\":\"PROCESSING\"}", false);
        }

        // Simulate side effect ONLY for the owner of the idempotency key.
        // Production needs DB transactions/outbox/durable outcome.
        int paymentNumber = businessExecutions.incrementAndGet();
        String response = "{\"paymentId\":\"pay-" +
            paymentNumber + "\",\"status\":\"CREATED\"}";
        Result completed =
            new Result(201, "application/json", response, false);
        entry.completed = completed;
        return completed;
    }

    static Request withBody(Request r, byte[] changed) {
        return new Request(
            r.method(), r.target(), r.clientId(), r.tenantId(),
            r.keyId(), r.timestamp(), r.nonce(), r.idemKey(),
            r.contentType(), r.bodyHash(), r.signature(), changed);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void rfc4231KnownAnswer() throws Exception {
        byte[] secret = new byte[20];
        Arrays.fill(secret, (byte) 0x0b);
        String actual = HexFormat.of().formatHex(
            hmac(secret, "Hi There"));
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        require(actual.equals(expected), "RFC 4231 known-answer test");
    }

    public static void main(String[] args) throws Exception {
        rfc4231KnownAnswer();
        byte[] oldSecret = random32();
        byte[] newSecret = random32();
        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2027-01-01T00:00:00Z");
        Map<String, KeyRecord> keyring = Map.of(
            CLIENT + ":" + OLD_KEY,
            new KeyRecord(CLIENT, OLD_KEY, oldSecret,
                from, until, false),
            CLIENT + ":" + NEW_KEY,
            new KeyRecord(CLIENT, NEW_KEY, newSecret,
                from, until, false));
        Clock clock = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC);
        byte[] body = "{\"orderId\":\"order-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        String idemKey = randomHex16();
        NonceStore nonceStore = new NonceStore();
        ResponseCache cache = new ResponseCache();
        AtomicInteger executions = new AtomicInteger();

        Request first = sign(
            TENANT, OLD_KEY, oldSecret, idemKey, body, clock);
        HttpRequest sample = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", first.contentType())
            .header("X-Client-Id", first.clientId())
            .header("X-Tenant-Id", first.tenantId())
            .header("X-Key-Id", first.keyId())
            .header("X-Timestamp", first.timestamp())
            .header("X-Nonce", first.nonce())
            .header("Idempotency-Key", first.idemKey())
            .header("X-Content-SHA256", first.bodyHash())
            .header("X-Signature", first.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(first.body()))
            .build(); // Does not send over the network.
        require(METHOD.equals(sample.method()),
            "HTTP method mismatch");

        Result created = handle(first, keyring, clock,
            nonceStore, cache, executions);
        require(created.status() == 201 && executions.get() == 1,
            "First request must create exactly one payment");

        // Resend verbatim request: old nonce rejected even though cached.
        Result replay = handle(first, keyring, clock,
            nonceStore, cache, executions);
        require(replay.status() == 401 && executions.get() == 1,
            "Exact nonce replay must be rejected before cache lookup");

        // Valid retry: same idem key/body, fresh timestamp/nonce/HMAC.
        Clock later = Clock.offset(clock, Duration.ofSeconds(1));
        Request retry = sign(
            TENANT, OLD_KEY, oldSecret, idemKey, body, later);
        Result cached = handle(retry, keyring, later,
            nonceStore, cache, executions);
        require(cached.status() == 201 && cached.fromCache() &&
                cached.body().equals(created.body()) &&
                executions.get() == 1,
            "Retry must replay original response without side effect");

        // Rotation: new key, fresh nonce, idem key still maps to old result.
        Request rotated = sign(
            TENANT, NEW_KEY, newSecret, idemKey, body, later);
        Result rotatedResult = handle(rotated, keyring, later,
            nonceStore, cache, executions);
        require(rotatedResult.status() == 201 &&
                rotatedResult.fromCache() && executions.get() == 1,
            "Rotation must not produce duplicate business action");

        // Same key with different body, valid new HMAC -> 409.
        byte[] changedBody =
            "{\"orderId\":\"order-123\",\"amount\":90000}"
                .getBytes(StandardCharsets.UTF_8);
        Request changed = sign(
            TENANT, NEW_KEY, newSecret, idemKey, changedBody, later);
        Result conflict = handle(changed, keyring, later,
            nonceStore, cache, executions);
        require(conflict.status() == 409 && executions.get() == 1,
            "Same key with different fingerprint must conflict");

        // Forbid another tenant's request from reading cached response.
        Request otherTenant = sign("shop-02", NEW_KEY, newSecret,
            idemKey, body, later);
        Result forbidden = handle(otherTenant, keyring, later,
            nonceStore, cache, executions);
        require(forbidden.status() == 403 &&
                !forbidden.body().contains("pay-") &&
                executions.get() == 1,
            "Current authorization must precede response lookup");

        // Tampered body with old HMAC: reject before burning nonce.
        Request unclaimed = sign(
            TENANT, OLD_KEY, oldSecret, randomHex16(), body, clock);
        byte[] tampered = unclaimed.body().clone();
        tampered[0] ^= 1;
        Result bad = handle(withBody(unclaimed, tampered),
            keyring, clock, nonceStore, cache, executions);
        require(bad.status() == 401, "Tampered body must fail HMAC");
        Result validAfterBad = handle(unclaimed, keyring,
            clock, nonceStore, cache, executions);
        require(validAfterBad.status() == 201 &&
                executions.get() == 2,
            "Invalid MAC must not burn nonce");

        // Same idem key and body; 12 concurrent requests with distinct HMAC/nonce.
        String contestedKey = randomHex16();
        ResponseCache contestedCache = new ResponseCache();
        NonceStore contestedNonces = new NonceStore();
        AtomicInteger contestedEffects = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(12);
        CountDownLatch ready = new CountDownLatch(12);
        CountDownLatch go = new CountDownLatch(1);
        try {
            java.util.List<Future<Result>> results =
                new java.util.ArrayList<>();
            for (int i = 0; i < 12; i++) {
                Request signed = sign(
                    TENANT, OLD_KEY, oldSecret, contestedKey, body, clock);
                results.add(pool.submit(() -> {
                    ready.countDown();
                    go.await();
                    return handle(signed, keyring, clock,
                        contestedNonces, contestedCache, contestedEffects);
                }));
            }
            ready.await();
            go.countDown();
            for (Future<Result> future : results) {
                int status = future.get().status();
                require(status == 201 || status == 202,
                    "Concurrent requests must be created/cached/in-progress");
            }
            require(contestedEffects.get() == 1,
                "Atomic reservation must execute side effect exactly once");
        } finally {
            go.countDown();
            pool.shutdownNow();
        }

        // After the race, a fresh retry returns the owner's exact result.
        Request afterRace = sign(
            TENANT, NEW_KEY, newSecret, contestedKey, body, later);
        Result stable = handle(afterRace, keyring, later,
            contestedNonces, contestedCache, contestedEffects);
        require(stable.status() == 201 && stable.fromCache() &&
                contestedEffects.get() == 1,
            "Post-concurrency retry must replay completed response");

        System.out.println(
            "PASS: HMAC, new-nonce retry, response cache, 12-way race");
    }
}
~~~

### 9.3. Why Is `computeIfAbsent` Important in the Example?

In `ResponseCache`:

~~~java
Entry entry = cache.entries.computeIfAbsent(key, k -> {
    owner.set(true);
    return new Entry(currentFingerprint);
});
~~~

`computeIfAbsent` guarantees **creating one record for the same `CacheKey` atomically within a `ConcurrentHashMap`**. The winning call gets `owner=true` and executes business logic once; remaining calls must not execute, and only inspect the fingerprint and state. If the record is already `COMPLETED`, return the old response; if not yet, return `202 Processing`. With a different fingerprint, return `409` even if the new request is validly HMAC-signed.

**Do not conclude this example provides production exactly-once**: if the process dies after `businessExecutions.incrementAndGet()` and before `entry.completed=...`, the response cache loses the outcome while the actual side effect is uncertain. Production requires DB transactions/outbox/unique constraints and `UNKNOWN` handling; `ConcurrentHashMap` is only suitable for illustrating atomic reservation **within one JVM**.

### 9.4. Why Not Use the HMAC Signature as the Fingerprint?

On retry, the fresh `nonce` and `timestamp` cause **canonical request bytes and the HMAC tag to change**, even though the business body is identical. If the cache fingerprint were SHA-256 of the entire signed canonical request (including nonce/timestamp), every retry would mismatch. The `fingerprint` function deliberately uses only **method, raw target, audience, tenant, content type, and body SHA-256**; the cache key already holds client/operation/idempotency key. This is a fingerprint **of the business intent**, not of the wire request.

### 9.5. Limitations That Must Be Addressed in Production

- `Request` is a pre-parsed test record; real servers must extract **raw method/path/query, header values, and body bytes** from trusted ingress and reject duplicate/security-header ambiguity, CR/LF injection, and invalid content framing.
- `NonceStore` is a local `Set` **without TTL**, not shared across replicas; production needs a shared atomic nonce store with retention covering the timestamp window and failing closed on store errors.
- `ResponseCache` is a local map **with no TTL and no durability**. Multiple pods would create multiple payments without a shared authoritative reservation. Use a DB/conditional write with uniqueness and transactions.
- `Result` stores only `status`, `contentType`, and `body`; production must store or rebuild whitelisted response headers; never replay `Set-Cookie`, auth tokens, transport metadata, or credentials.
- The hardcoded `TENANT` authorization check is illustrative only, not a replacement for RBAC/ACL, tenant lookups, amount limits, resource permissions, and key/route policies.
- The program does not call a payment provider and does not exercise `UNKNOWN`/reconciliation; that is essential for external side effects.
- For a retry arriving after the idempotency TTL expires, the server may treat the key as new; publish the window and enforce longer-lived business uniqueness if required by the domain.

## 10. Failure Scenarios and Choosing Responses

### 10.1. Client Times Out Before Receiving the Result

**Scenario:** the server finished processing, and the response dropped on the network. The client must not treat a timeout as "unexecuted." It retries with the **same Idempotency-Key**, **fresh nonce/timestamp**, and the **same signed body**. The server re-authenticates/re-authorizes, hits `COMPLETED` in the cache, and returns the original outcome.

### 10.2. Two Requests with the Same Key Arrive Concurrently

**Scenario:** the client resends while the first request is still queued. Atomic reservation elects one owner; the other receives `202` (or whatever in-progress state the contract specifies) instead of running the payment. After the owner commits, subsequent retries receive the original outcome.

### 10.3. Response Cache Written While Business Transaction Rolls Back

**Vulnerability:** a `COMPLETED` response was persisted before the DB committed. Client retries receive `201 Created` even though no real resource exists. **Fix:** persist business state and response inside the same transaction, or publish `COMPLETED` only after downstream outcomes are confirmed and durably stored; handle `UNKNOWN` when unknowable.

### 10.4. Business Committed While Cache Record Was Evicted or Lost

**Vulnerability:** Redis evicts an idempotency record before TTL, a failover loses a write, or cleanup runs prematurely. A retry of `K` looks like a first request, risking a second side effect. **Fix:** proper durability, unique business references, downstream idempotency keys, and reconciliation; never treat an ephemeral LRU cache as the source of truth.

### 10.5. Client Reuses a Key with a New Payload

**Behavior:** validly signs a request with `amount=90000` using a key previously used for `amount=50000`. Server returns **409 key fingerprint mismatch**, neither returning the old cached response as if the new amount succeeded nor creating a new transaction.

### 10.6. Key Rotation or Revoked Permissions

If a retry uses a still-active new key for the same identity/tenant/operation/key/fingerprint, it can receive the cached response after authentication/authorization. If the secret key was revoked, or the client lost permissions on the tenant/resource, **never expose the old response** merely because a cache hit occurred earlier. An existing cache entry **never** grants fresh access rights.

## 11. Proxies/Gateways, HTTP Semantics, and Cache Poisoning

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted proxy
    participant G as Trusted gateway
    participant N as Shared nonce guard
    participant I as Durable idempotency store
    participant B as Business DB
    C->>P: POST + signed Idempotency-Key, nonce, timestamp, body
    P->>G: May retry/forward/rewrite
    G->>G: Strict parse + HMAC + freshness + authz
    G->>N: Atomic nonce claim
    alt Nonce duplicate
        N-->>G: Replay
        G-->>C: Reject
    else Fresh nonce
        G->>I: Scope + fingerprint + atomic reserve/lookup
        alt Completed and same fingerprint
            I-->>G: Stored response
            G-->>C: Original result, no new business write
        else In progress
            I-->>G: Processing
            G-->>C: 202 or contract-defined status
        else New owner
            G->>B: Commit business + durable result
            B-->>I: Persist Completed outcome
            G-->>C: Created response
        else Fingerprint mismatch
            I-->>G: Conflict
            G-->>C: 409
        end
    end
~~~

| Scenario | Risk | Safe design |
| --- | --- | --- |
| CDN caches POST response by URL | Leaks cached responses across clients/tenants | Never use a generic shared CDN cache as idempotency authority; `Cache-Control: no-store` per policy. |
| Gateway skips HMAC because Idempotency-Key exists | Attacker guesses key and reads responses | Re-run HMAC and authz on every retry. |
| Proxy alters Idempotency-Key | Same signed body may be treated as a new intent | Require signing the idempotency key in canonical input. |
| Proxy transforms body/query | Fingerprint/cache mismatch or wrong business execution | Verify raw request at trusted boundary; align canonicalization with router. |
| Gateway and backend both run separate idempotency stores | Two independent owners, duplicate execution | Establish **one authoritative reservation** or clear coordination protocol. |
| HTTP/2 converted to HTTP/1.1 | Header name/order/URI representation changes | Parse signed method, raw target, headers, and body consistently. |
| Duplicate `Idempotency-Key` or `X-Signature` | Different hops choose different values | Reject duplicates before coalescing. |
| Cache stores `Set-Cookie` or session tokens | Retries may receive invalid/wrong-user credentials | Whitelist response metadata; never replay credentials arbitrarily. |
| Response gzipped at gateway | Cached body/headers and Content-Length diverge | Store explicit representation; let HTTP layer generate transport headers. |
| Backend handles different operation than signed method | Response cache bound to wrong action | Resolve effective method/path and validate before routing. |

**This response cache is not a public browser or CDN cache.** It is a **server-side idempotency outcome record**, scoped by identity and protected by authorization just like the underlying business resource.

## 12. TTL, Retention, Data Security, and Operations

### 12.1. TTL and Deletion Conditions

An example policy makes `Idempotency-Key` valid for **24 hours from first reservation**, though this is only an example and must be clearly published to clients. Upon expiration:

- If the business key/resource still carries a unique constraint, new requests with the same intent may still be blocked from duplicating under business logic.
- If relying solely on the response cache, **you cannot promise** that retries after TTL will not duplicate side effects.
- Never delete `IN_PROGRESS` or `UNKNOWN` records merely because a fixed TTL elapsed **without reconciling**, if the prior side effect might still happen or have happened.
- Cleanup must avoid races: deleting an expired entry simultaneously with an incoming retry must not create two owners for an outcome required to stay unique.

### 12.2. Capacity and Secure Storage

Rough estimate if the system sees \(R\) new intents/second and retains them for \(T\) seconds:

\[
N \approx R \times T
\]

At 100 new intents/second and 24 hours (86,400 seconds), steady state averages **8,640,000 idempotency records**, before accounting for response sizes, indexes, replication, encryption, backups, and bursts.

**Do not store full request bodies or credentials when only a fingerprint and outcome ID are needed.** If storing sensitive response JSON, restrict store access, encrypt data at rest, limit retention, enable audit trails, and never log raw HMAC signatures, shared secrets, bearer tokens, or sensitive payment info.

### 12.3. Monitoring and SLOs

Track:

- Cache **`NEW`/`IN_PROGRESS`/`COMPLETED`/`CONFLICT`/`UNKNOWN`** rates by operation and tenant.
- Retry / fresh-nonce ratio, cache hit rate, fingerprint mismatches, retention expirations, and count of stuck `IN_PROGRESS` records.
- DB unique conflicts, lock waits, transaction rollbacks, failovers/replication lag, and failed/ambiguous commits.
- Business duplicate references, downstream idempotency hits, reconciliation backlog, and side-effect discrepancies.
- Nonce claim conflicts/TTLs, HMAC failures, authorization denials, and retry spikes due to clock skew.
- p95/p99 latency, error budgets, response sizes, and access to sensitive data.

Metrics support operations; they **do not replace** unit/integration tests for atomic reservation and durable business outcomes.

## 13. Response Cache Testing Matrix

The cases below target the `HMAC-IDEMPOTENCY-RESPONSE-V1` contract. In cluster testing, use an authoritative store/DB transaction; the Java example checks mechanics within one JVM only.

| Test case | Action | Expected result |
| --- | --- | --- |
| First request | Valid HMAC, fresh nonce, absent idempotency key | Reserves one owner, executes once, persists `COMPLETED`, returns 201. |
| Valid retry | Same key/fingerprint, fresh nonce/timestamp, fresh HMAC | Authn/authz/nonce PASS, returns cached 201 and original body, no second execution. |
| Exact request replay | Keeps old nonce/timestamp/signature | Nonce store rejects; **no** bypass via cache hit. |
| Retry after key rotation | Same idempotency key and body, new active key ID/secret | New HMAC PASS, same cached outcome. |
| Revoked old key | Retry signed with revoked key | `401`/authn deny, cached response not returned. |
| Tenant lost permissions | Retry same key under client lacking permission | `403`, **do not return** cached body. |
| Cross-tenant same key string | Different client/tenant uses identical key string | Separate cache namespaces; authz still mandatory. |
| Cross-operation same key | `POST /payments` vs `POST /refunds` | Cached responses never mixed across operations. |
| Key reuse with altered body | Keep key, change `amount`, re-sign valid HMAC | `409` fingerprint conflict, no new side effect. |
| Key reuse with altered target | Keep key, change signed route/query | Scope/fingerprint differs per contract; never returns wrong-action result. |
| Different body representation, equivalent JSON | Change whitespace/key order, keep key | Under raw body hash fingerprint, **`409`** per example contract. |
| Two concurrent requests, same key | Different nonces, same fingerprint, shared authoritative store | One owner; other gets Processing/cached, **one** side effect. |
| Two concurrent requests, same key, different bodies | Fingerprint A differs from B | One reservation; other gets conflict, second payload unexecuted. |
| Owner unfinished | Retry while record is `IN_PROGRESS` | `202`/`409` processing per contract, no duplicate execution. |
| Owner finished | Retry after `COMPLETED` committed | Returns exact stable response per policy. |
| Owner crashes before side effect | Solid proof no commit occurred | Controlled retry/takeover after verification; not blindly rerun on lock timeout. |
| Owner crashes after side effect | DB/external provider may have committed | `UNKNOWN`, reconcile; never auto-re-execute. |
| Cache completed before business commit | Forced business rollback | Test catches "phantom success"; fix transaction boundary. |
| Business commits, HTTP response lost | Client retries after timeout | Replays result from durable outcome, same payment ID. |
| Response store failover loses record | Durable outcome missing from cache | Test detects duplicate risk; business uniqueness/downstream idempotency protects. |
| Idempotency TTL expires | Retry after published retention | Outcome determined by contract/business uniqueness; never promise eternal cache hits. |
| Nonce TTL expires while idempotency remains | Client retries with fresh HMAC | Cache still holds `COMPLETED` within retention; the two TTLs are independent. |
| Tampered HMAC header | Modify body/signature/key | Reject before cache lookup; never leak outcome. |
| Duplicate `Idempotency-Key` | Two field lines, case-insensitive | Reject at trusted ingress. |
| Cached response holds token/cookie | Retry under another user/session | Never replay credentials; enforce whitelist and authz. |
| Concurrent multi-replica | Two pods receive same key | Unique reservation on shared store, at most one owner. |
| Multi-region active-active | Two regions have independent idempotency stores | Test catches double execution; requires strong coordination/routing. |
| Downstream timeout/unknown | Provider may have created payment | Do not blindly call again; reconcile via stable business reference. |

### Self-Assessment Questions

1. Why does a **nonce store** not by itself prevent two requests with different nonces and the same `Idempotency-Key` from creating two payments?
2. Should a valid retry create a **fresh nonce/HMAC** or resend the exact request? How must the server treat them differently?
3. Which fields should and should not appear in a **stable request fingerprint**?
4. When receiving the same idempotency key with a different body, should you return cached 201, create a second payment, or return 409?
5. How do `IN_PROGRESS` and `UNKNOWN` cache entries differ, and why must you not auto-delete and re-execute after a timeout?
6. Why does a Redis atomic reserve still not guarantee exactly-once if a failover loses records or the payment provider is an external service?
7. Should a cached response ever be returned before verifying the retry's HMAC and tenant permissions? Why?
8. If idempotency TTL is only 370 seconds just like the nonce TTL, what business bug can happen on a retry 15 minutes later?
9. Which response headers are dangerous to copy verbatim into the cache?
10. Why should key rotation not cause a retried intent to produce a new cache key?

## 14. Design and Implementation Checklist

- [ ] Lock down `Idempotency-Key` format, entropy, scope, and **retry window** in the API contract; clients create one key per intent and reuse it on retries.
- [ ] **Sign `Idempotency-Key` in the canonical request**, alongside method, raw URI/query, signed headers/body digest, and timestamp/nonce.
- [ ] Every retry uses a **fresh timestamp, fresh nonce, and fresh HMAC**; nonces are still atomically claimed per replay policy.
- [ ] Strictly parse HTTP and reject duplicate `Idempotency-Key`/`X-Signature`/`X-Nonce`/security headers; protect the gateway/backend trust boundary.
- [ ] Never read/return cached responses before **HMAC verification, timestamp freshness, nonce claim, and current authorization**.
- [ ] Scope cache keys by **audience, authenticated client, authorized tenant, operation, and `Idempotency-Key`**; never scope arbitrarily by nonce/timestamp/key ID.
- [ ] Compute fingerprints from **verified business inputs**; never use raw HMAC signatures or nonces/timestamps as fingerprints.
- [ ] Same key with a different fingerprint → **409 conflict**; never overwrite old outcomes or create a second side effect.
- [ ] Atomic reservation uses a unique constraint / conditional write in an authoritative store; a single owner on concurrent retries.
- [ ] Persist and clearly handle `IN_PROGRESS`, `COMPLETED`, `UNKNOWN`; `IN_PROGRESS` retries do not execute; `UNKNOWN` must reconcile.
- [ ] Business outcome and `COMPLETED` need **durable atomic persistence** when in the same DB; external side effects need outbox, downstream idempotency/reconciliation.
- [ ] Replay only **status/body and whitelisted metadata**; never copy tokens, `Set-Cookie`, hop-by-hop headers, or credentials.
- [ ] Re-check tenant/resource permissions on retries, even when the cache already holds a valid outcome.
- [ ] Compute nonce TTL from freshness window; compute idempotency TTL from **business retry SLA** (e.g. 24 hours); business uniqueness may live longer.
- [ ] Never use generic browser/CDN caches as the authoritative idempotency source; never let proxies rewrite signed keys/payloads after verification.
- [ ] Test multi-replica concurrent retries, altered payloads, key rotation, TTL/eviction, rollbacks, crashes after side effects, ambiguous timeouts, response leakage, and authorization denials.

**Conclusion:** An **idempotency response cache** is a **scoped, fingerprinted, stateful, and durable outcome record** used to return the result of **the same business intent** without executing side effects again. It is safe only when every retry is still HMAC-authenticated, timestamp/nonce are checked independently, current permissions are verified, and reserving/committing outcomes is atomic. **Nonces block replay of the same request; idempotency/response caches block repetition of the same business intent.** These two protection layers complement each other and never replace each other.
