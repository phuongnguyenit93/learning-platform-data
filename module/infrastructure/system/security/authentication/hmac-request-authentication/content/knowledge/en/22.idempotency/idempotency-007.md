# Duplicate Requests in Idempotency for HTTP HMAC Request Authentication

## Learning Objectives

After this lesson, you can:

- Define **duplicate requests** at three levels: an exact HTTP request copy, a retry of the same **business intent**, and two similar-looking yet genuinely independent operations.
- Explain why **HMAC**, **timestamp/nonce anti-replay**, and **idempotency** solve different problems; a fresh nonce does not turn an old business operation into a new one.
- Design an `Idempotency-Key` contract **stable across retries**, included in the HMAC-protected canonical request, alongside a **request fingerprint** binding the key to content, principal, tenant, endpoint, and business conditions.
- Distinguish `IN_PROGRESS`, `COMPLETED`, `FAILED_FINAL`, and `UNKNOWN` states in an idempotency ledger; decide when to return an old result, report in-progress, reject key reuse, or fail safely when commit state is unclear.
- Handle **two concurrent duplicates** via unique constraints / atomic reservations, understanding why local caches, `GET` then `SET`, and inconsistent replication are insufficient.
- Write Java 17 simulating a ledger with atomic claims, fingerprints, result sharing across same-key requests, and asserting the side effect runs only once; understand the limits of an in-memory demo.
- Design combinations of **database transactions**, outboxes or external-system idempotency, result retention, TTLs, and post-timeout retry policies.
- Test end-to-end across HTTP client, proxy/gateway, HMAC verifier, nonce store, idempotency store, and backend, including key rotation and **independent authorization**.

**Module context:** This lesson belongs to the **Idempotency** chapter of `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module designs HTTP request authentication using **shared secrets** and a **canonical request** covering method, URI, headers, or body; then verifies HMAC, prevents replay via timestamp/nonce, manages key rotation, tests proxies/gateways, and distinguishes authentication from authorization. This lesson's direct topic is **Duplicate requests** — when an action is requested multiple times due to retries, network transmission, or races, how does the backend **avoid duplicate side effects** while still protecting every request with HMAC?

> The `orders-idem-v1` protocol, endpoints, header names, and response policies in this lesson are an **illustrative profile defined by us**. The Redis/SQL/Java examples only prove the testable parts and do not automatically provide an exactly-once guarantee for a distributed system.

## 1. What Is a Duplicate Request?

An HTTP request can be resent by a client SDK, reverse proxy, load balancer, job worker, or a user clicking a button repeatedly. The word "duplicate" can refer to **the same bytes**, **the same intent**, or **the same data**; these three concepts are not identical.

### 1.1. Three Kinds of "Duplicate"

| Type | Example | Definitely the same business operation? | How to handle |
|---|---|---|---|
| **Exact replay** | Resending the exact method, URI, headers, timestamp, nonce, signature, and body | Copy of the exact same signed request | **Replay gate** rejects already-used nonces |
| **Retry of the same intent** | Client keeps `Idempotency-Key` and payload, but creates fresh timestamp/nonce/HMAC | Yes, if fingerprint and scope match contract | **Idempotency ledger** returns the same outcome or pending status |
| **Two independent intents with identical payloads** | Same customer intentionally places two identical orders, each with a different idempotency key | Cannot infer duplication from body alone | Never merge solely because JSON looks identical |

For example, a customer clicks "Place Order", the server creates the order, yet the `201 Created` response drops. The SDK does not know whether the server committed and resends. That retry may carry a fresh nonce and fresh HMAC — **not a verbatim replay**, yet still a **duplicate logical operation**.

Conversely, a customer intentionally placing **two identical orders** on two days represents two valid intents. The idempotency mechanism must distinguish them rather than "deduplicating" every request with an identical body forever.

### 1.2. Idempotency and HTTP Method Properties

In HTTP semantics, a method is **idempotent** when the intended effect of multiple identical requests equals that of a single request (e.g., `PUT` replaces state at a specific URI; `DELETE` deletes a resource). `GET` is also **safe** under application semantics. `POST` is **not idempotent** by default because each call can create a new resource.

Be careful:

- Repeating `PUT /v1/settings/theme` to set theme `dark` usually leaves the same final state, yet logs, audits, or secondary side effects might still be recorded multiple times; designs must state which duplicates are prevented.
- `DELETE /v1/orders/O-42` may return `204` the first time and `404` afterward while still having idempotent semantics; **identical responses are not the sole definition**.
- `POST /v1/orders` can be **made idempotent at the API layer** using `Idempotency-Key` paired with a ledger.
- A `5xx` response does not prove an operation did not happen; the failure may have occurred **after commit but before the client received the response**.

**Design goal:** ensure the same **logical operation identity** does not cause duplicate side effects outside policy, while permitting two independent logical operations to carry identical payloads.

## 2. Lost Response Scenario: Why Can Retries Duplicate Outcomes?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client SDK
    participant G as Gateway
    participant V as HMAC + Replay Verifier
    participant D as Idempotency Ledger
    participant B as Orders Service
    C->>C: Create key I for 1 order intent
    C->>C: Generate timestamp T1, nonce N1, and HMAC tag S1
    C->>G: POST /v1/orders; Idempotency-Key I
    G->>V: Forward signed request
    V->>V: HMAC valid; claim nonce N1
    V->>D: Reserve(scope,I,fingerprint)
    D-->>V: First request: reserved
    V->>B: Create order O-42
    B->>D: Commit result for I
    B--xC: Response 201 lost in transit
    C->>C: Retry same key I and same business data
    C->>C: Generate T2, nonce N2, HMAC tag S2
    C->>G: POST /v1/orders; Idempotency-Key I
    G->>V: Forward retry
    V->>V: HMAC valid; claim nonce N2
    V->>D: Lookup(scope,I,fingerprint)
    D-->>V: COMPLETED: return stored result
    V-->>C: Replay order O-42 result, do not create O-43
```

The second request **is permitted past the replay gate** because nonce N2 is fresh and HMAC S2 is properly recomputed. Yet the idempotency ledger returns the existing result because **key I and fingerprint match within the same scope**.

### What Happens Without a Ledger?

1. Server creates order O-42 and commits successfully.
2. Response drops due to a network timeout; the client interprets it as "outcome unknown."
3. Client signs a new request with a fresh nonce.
4. Both HMAC and nonce checks pass.
5. Backend does not know this is the same intent, and creates O-43.

This is not an HMAC bug — HMAC did its job authenticating the request — it is **missing duplicate logical operation detection**.

### An Important Assumption

The client **must not change the idempotency key on each retry of the same intent**. With a new key, the backend rightly treats it as a new operation. "Generating a fresh key just to be safe" on timeout actually **increases** duplicate side-effect risk.

## 3. Distinguishing Replay Protection from Idempotency

| Property | Replay protection (nonce) | Idempotency (logical operation key) |
|---|---|---|
| Protects against | Replaying a previously used **signed request** | Re-executing the **same business operation** |
| Identifier | `(client scope, nonce)` | `(principal/tenant/operation scope, Idempotency-Key)` |
| Client-supplied value | **Fresh nonce on each new signing/send** | **Same key kept when retrying same intent** |
| Needs HMAC coverage? | Yes, nonce and timestamp must be signed | Yes, idempotency key and conditional data must be signed |
| What does server store? | Claimed nonce + TTL | Fingerprint, processing state, outcome or resource link |
| Retention duration | Matches timestamp acceptance window | Matches **retry horizon** and business commitments, usually longer |
| Mismatched request | Duplicate nonce → reject | Same key + different fingerprint → conflict |
| Matching request | Fresh nonce → may proceed | Same key + same fingerprint → do not run business logic again |
| Multiple replicas | Atomic shared nonce claim | Atomic shared business reservation/transaction |
| Absolute "exactly once" guarantee? | No | No, unless state and side effects are safely coordinated |

This yields three rules:

1. **Never use `X-Nonce` as `Idempotency-Key`.** Nonces change per transmission; idempotency keys stay fixed per intent.
2. **Never use `Idempotency-Key` instead of a nonce.** The same key could be replayed with an old signature; without a replay gate, verbatim replays of a signed request are not properly caught.
3. **Never merge the two stores under one single TTL.** Nonces need retention covering the time-validity window; idempotency needs retention covering how long clients can retry and side-effect states may be queried.

### Retries of the Same Intent Must Re-Sign

```text
Logical operation: place-order-123
  Idempotency-Key = I     // KEPT UNCHANGED across attempts
  JSON payload     = P    // KEPT UNCHANGED per contract
  Request 1: (timestamp T1, nonce N1, signature S1)
  Request 2: (timestamp T2, nonce N2, signature S2)
  Request 3: (timestamp T3, nonce N3, signature S3)
```

All three requests can be **validly authenticated new HTTP requests**, yet only one **business operation** commits.

## 4. The `orders-idem-v1` Contract for `POST /v1/orders`

To avoid guessing semantics, assume we define a server-to-server API:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: <stable-key-for-1-order>
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <unix-seconds>
X-Nonce: <22-char-base64url>
X-Signature: <43-char-base64url>

{"orderId":"client-order-123","amountMinor":120000,"currency":"VND"}
```

Strings in `<...>` are placeholders. For example, the body is sent as **raw UTF-8 bytes without a trailing newline**.

### 4.1. Authentication Portion

| Field | Example specification |
|---|---|
| Method | `POST` |
| Raw request-target | Exact `/v1/orders`, no query in this version |
| Public authority | `api.example.test` from trusted ingress |
| `Content-Type` | Exact `application/json` |
| `X-Client-Id` / `X-Key-Id` | ASCII, selects secret by `(environment, clientId, keyId, audience)` |
| `X-Timestamp` | Canonical decimal Unix epoch seconds, signed |
| `X-Nonce` | 16 CSPRNG bytes → 22-char unpadded Base64URL, signed |
| `X-Signature` | 32-byte HMAC-SHA256 → 43-char unpadded Base64URL |
| Body | Exact raw bytes hashed with SHA-256 and placed in canonical request |
| `Idempotency-Key` | **Signed**, appears exactly once; stable for one logical operation |

Signing contract:

```text
orders-idem-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:<stable-key>
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<nonce-22-char-base64url>
body-sha256:<base64url-sha256-of-raw-body>
```

Join lines with **LF** (`0x0A`), no trailing LF, UTF-8 encoded without BOM. Compute:

```text
bodyDigest  = SHA256(exactRawBodyBytes)
message     = UTF8(canonicalRequest)
tagBytes    = HMAC-SHA256(secretKeyBytes, message)
X-Signature = Base64URL_NoPadding(tagBytes)
```

**HMAC does not sign `X-Signature` itself** to avoid self-reference; it signs **`Idempotency-Key`**, timestamp, and nonce. The verifier must take every signed field from the actual received request, never trusting a client-supplied canonical string.

### 4.2. Idempotency Portion

| Policy | Illustrative value |
|---|---|
| Key | Client-supplied, ASCII only per defined grammar; may be 16 CSPRNG bytes → 22-char Base64URL |
| Meaning | **One key per logical order**, not one key per HTTP attempt |
| Header cardinality | Single `Idempotency-Key`; reject duplicates, empty values, comma-joined values |
| Ledger scope | `(environment, audience, authenticated principal, tenant, operation, key)` |
| Fingerprint | Binds method, target/operation, tenant, content type, **raw body bytes**, and all influential business parameters |
| Reuse same key, same fingerprint | Return prior result or in-progress status; **do not run side effect again** |
| Reuse same key, different fingerprint | **`409 Conflict`** in illustrative profile |
| Retention | E.g. **24 hours from record creation**, or longer per retry horizon / business SLA |
| Duplicate arrives while pending | E.g. `202 Accepted` + polling or bounded wait; never spawn a second side effect |
| Commit | Idempotency outcome and side effect must coordinate **atomically**, leaving no double-processing gap |

**24 hours** is only an illustrative choice. Payment or order systems with long retries, delayed queues, or reconciliation may need longer retention; an expired key **no longer protects against duplicates** if the client retries the same intent past that point.

### 4.3. Generating Keys on the Client

```java
import java.security.SecureRandom;
import java.util.Base64;

SecureRandom random = new SecureRandom();
byte[] logicalOperationBytes = new byte[16];
random.nextBytes(logicalOperationBytes);
String idempotencyKey = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(logicalOperationBytes);
// idempotencyKey is 22 chars long; persist stably for this operation.
```

Not every API has to pick a 22-character format; some use UUIDs or client-generated operation IDs. What matters is **uniqueness per logical operation**, clear grammar and scope, and sufficient collision resistance in practice.

**Never regenerate the key when retrying** the same order. If the client might restart, persist the key in the job/order state so another worker continuing the same intent reuses the exact same key.

## 5. Fingerprint: The Same Key Must Bind to the Same Operation

**`Idempotency-Key` alone is insufficient.** If a client accidentally or intentionally reuses a key with a different body, the backend must prevent applying the old operation's result to a new operation.

Suppose:

```text
Attempt A:
  Idempotency-Key: I
  POST /v1/orders
  body: {"orderId":"O-42","amountMinor":120000,"currency":"VND"}

Attempt B:
  Idempotency-Key: I
  POST /v1/orders
  body: {"orderId":"O-42","amountMinor":900000,"currency":"VND"}
```

If the server simply sees key I exists and returns the old result **without checking the payload**, the SDK might assume the new amount took effect. In monetary systems, this bug is particularly hazardous.

### 5.1. What Goes into the Fingerprint?

A safe, testable choice in this profile:

```text
fingerprint = SHA256(
    lengthPrefixed("orders-idem-v1") ||
    lengthPrefixed(method) ||
    lengthPrefixed(effectiveTarget) ||
    lengthPrefixed(contentType) ||
    lengthPrefixed(tenantId) ||
    lengthPrefixed(rawBodyBytes)
)
```

Principal/tenant/operation are already in the **ledger scope**, yet contextual fields can also be included in the fingerprint as an extra binding layer.

**Do not** include fields that vary per send in the business fingerprint:

- Fresh `X-Timestamp`.
- Fresh `X-Nonce`.
- Fresh `X-Signature`.
- `X-Key-Id` changing during rotation for the same owner and operation.
- Hop-by-hop headers or random transport metadata.

If the fingerprint includes nonce or signature, **valid retries always look different** and return conflict despite identical intent.

### 5.2. Raw-Body Fingerprint or Semantic Fingerprint?

Two JSON bodies:

```json
{"orderId":"O-42","amountMinor":120000,"currency":"VND"}
```

```json
{ "currency":"VND", "amountMinor":120000, "orderId":"O-42" }
```

may parse into equivalent business objects in a JSON parser, yet their **raw bytes differ**.

Two valid options when specified properly:

1. **Strict raw-body fingerprint (chosen in this lesson):** same key with byte-different payload → conflict. Clients must reuse the exact serialized payload on retries; simple, with no implicit JSON canonicalization.
2. **Semantic fingerprint:** parse with a controlled parser/schema, apply versioned canonicalization, and fingerprint validated business values. Must specify duplicate JSON keys, charset, Unicode normalization, decimal numbers, nulls/missing fields, array ordering, and ensure the backend **executes the exact semantics fingerprinted**.

Never just hash `Map.toString()` or arbitrarily re-serialize JSON. And never assume requests with identical bodies yet **different `Idempotency-Key`s** share the same intent; the system may genuinely need two identical orders.

### 5.3. Business Fields Outside the Body Must Also Be Bound

If the handler uses `X-Tenant-Id`, `Currency`, `If-Match`, query parameters, destination account, or resource IDs, those fields must be **HMAC-protected** and **bound into the fingerprint/scope**. Never let an attacker alter an unsigned header so the verifier checks HMAC for request A while the backend executes B.

When one protocol shares a key namespace across multiple endpoints, include **operation/endpoint** in the scope so a key for `POST /orders` never collides with `POST /refunds`.

## 6. A State Machine for the Idempotency Ledger

An idempotency record is more than `key exists`. It needs to represent **progress and outcome**, especially under concurrent requests or backend crashes.

```mermaid
stateDiagram-v2
    [*] --> RESERVED: Atomic reserve(scope,key,fingerprint)
    RESERVED --> IN_PROGRESS: Worker owns operation
    IN_PROGRESS --> COMPLETED: Business commit + save result
    IN_PROGRESS --> FAILED_FINAL: Deterministic error, cached per contract
    IN_PROGRESS --> UNKNOWN: Crash / timeout / outcome unclear
    UNKNOWN --> COMPLETED: Reconcile finds committed
    UNKNOWN --> FAILED_FINAL: Reconcile proves not/never committed
    COMPLETED --> [*]: Retention expired per policy
    FAILED_FINAL --> [*]: Retention expired per policy
```

Decision table:

| State of `(scope,key)` | Fingerprint matches | Duplicate reaction |
|---|---|---|
| **No record** | — | Atomic reserve; race winner executes |
| `RESERVED`/`IN_PROGRESS` | Yes | Do not re-execute; `202 Accepted`/polling or bounded wait |
| `COMPLETED` | Yes | Return **stored result** or corresponding resource reference |
| `FAILED_FINAL` | Yes | Return stored error **if contract specifies caching this error** |
| `UNKNOWN` | Yes | Do not blindly rerun; reconcile or return undetermined status |
| Any state | **No** | `409 Conflict`: key reused for different payload |

**Note:** state names and HTTP statuses are design choices. Some APIs return `409` with code `request_in_progress` when pending; others return `202`. What matters is that clients understand **no new side effect** was created and can query status.

### Errors Must Be Classified by When They Occur

- **Validation error definitely prior to reservation/side effect:** may return `400` without storing an idempotency record, if specified.
- **Deterministic business error with committed outcome** (e.g., rejected due to limit exceeded in a finalized transaction): may store `FAILED_FINAL` and return the same result per policy.
- **Infrastructure error after possible commit:** must record/keep `UNKNOWN` and reconcile; **never simply delete the key** so the next request runs again.

A `500` returned to the client can happen **after commit**. A rule saying "delete the idempotency key when HTTP status is 500" can produce duplicate side effects.

## 7. Atomic Reservation: Preventing Two Requests from Both Winning

If two requests with the same key and fingerprint arrive nearly simultaneously:

```text
Replica A: SELECT key I -> not found
Replica B: SELECT key I -> not found
Replica A: execute createOrder() -> O-42
Replica B: execute createOrder() -> O-43
Replica A: INSERT idempotency record I
Replica B: INSERT idempotency record I -> duplicate error (too late)
```

Although the ledger ends up with one record, **two orders were created**. The flaw is executing the business side effect **before winning exclusive processing ownership**.

### 7.1. Reservation with a Unique Constraint

Example PostgreSQL table:

```sql
CREATE TABLE idempotency_records (
    environment    VARCHAR(32) NOT NULL,
    audience       VARCHAR(64) NOT NULL,
    principal_id   VARCHAR(128) NOT NULL,
    tenant_id      VARCHAR(128) NOT NULL,
    operation      VARCHAR(64) NOT NULL,
    idem_key       VARCHAR(128) NOT NULL,
    request_hash   BYTEA NOT NULL,
    state          VARCHAR(20) NOT NULL,
    response_code  INTEGER,
    response_body  BYTEA,
    resource_id    VARCHAR(128),
    created_at     TIMESTAMPTZ NOT NULL,
    expires_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        environment, audience, principal_id,
        tenant_id, operation, idem_key
    ),
    CHECK (state IN (
        'RESERVED', 'IN_PROGRESS', 'COMPLETED',
        'FAILED_FINAL', 'UNKNOWN'
    ))
);
```

Illustrative reservation:

```sql
INSERT INTO idempotency_records (
    environment, audience, principal_id, tenant_id,
    operation, idem_key, request_hash, state,
    created_at, expires_at
)
VALUES (
    :env, :audience, :principal, :tenant,
    :operation, :key, :fingerprint, 'RESERVED',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP + INTERVAL '24 hours'
)
ON CONFLICT DO NOTHING
RETURNING state;
```

- Row returned by `RETURNING` → this caller won the reservation.
- No row returned → another request already holds the key; **read the committed record and compare fingerprint**, do not proceed to create an order.
- If racing with an uncommitted transaction, the read query may need to wait and/or **retry the query** per PostgreSQL isolation semantics; never infer from an empty `SELECT` after conflict that the key does not exist.
- When `request_hash` differs, **reject conflict** rather than returning the old result as if payloads matched.
- Never read from an eventually consistent replica and run side effects because "record wasn't visible yet."

A unique constraint ensures **one key gets at most one committed reservation in that database domain**, though it **does not automatically couple** the reservation to the order-creation transaction or protect against data loss across failovers.

### 7.2. Reservation and Business Commit Must Coordinate

Suppose:

```text
TX1: INSERT idempotency RESERVED; COMMIT
TX2: INSERT orders O-42; COMMIT
CRASH before UPDATE idempotency COMPLETED
```

A retry sees `RESERVED` without knowing whether O-42 was created. If the system auto-deletes expired records and re-creates the order, duplicates occur.

When **one database holds both the idempotency record and business state**, the strong approach is designing **a single transaction** guaranteeing:

- One single decision point for `(scope,key)`.
- Executing the business state change and recording the outcome/idempotency result in the same transaction.
- On rollback, both the business change and idempotency outcome roll back as designed.
- On commit, both become visible consistently.

Depending on latency and throughput requirements, the transaction may lock/reserve the record or combine unique business constraints with a state machine. Never hold transactions open indefinitely while calling external services or waiting for client HTTP responses.

## 8. External Side Effects: Outbox and Provider Idempotency

For money transfers, sending emails, or calling a payment provider, a local database transaction **cannot be atomic** with the external service.

The hard case:

1. Server sends a payment request to the provider.
2. Provider records the funds transfer, yet the connection between server and provider times out.
3. Server does not know whether the provider committed.
4. Server retries the call → risk of paying twice.

When handling external side effects:

- Use the **outbox pattern**: in the same transaction as business intent and idempotency state, write an outbox command carrying a **stable operation ID**.
- Outbox workers can retry; send to the provider with a **stable provider-side idempotency key** if supported, tied to the same logical operation.
- Persist the provider transaction ID and reconciliation state; when the outcome is unknown, **query the status** rather than blindly sending a new side effect.
- Enforce unique constraints/business invariants wherever possible.
- Verify that the provider idempotency key's retention aligns with your system's retry horizon.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API + HMAC Verifier
    participant D as Transactional DB
    participant W as Outbox Worker
    participant P as External Provider
    C->>A: POST same Idempotency-Key I; fresh nonce
    A->>A: HMAC verify + nonce claim + authz
    A->>D: TX: reserve I + persist intent + outbox(I)
    D-->>A: COMMIT
    A-->>C: 202 processing + operation ID
    W->>D: Claim outbox job I
    W->>P: Process with provider idempotency key I
    alt Provider success
        P-->>W: provider transaction ID
        W->>D: Mark operation/result COMPLETED
    else Provider timeout/unknown
        P--xW: Outcome unclear
        W->>D: Mark/retain UNKNOWN, schedule reconciliation
    end
    C->>A: Retry same I; fresh nonce + tag
    A->>D: Read idem record
    D-->>A: Pending/completed/unknown outcome; no new intent
    A-->>C: Existing status/result
```

**At-least-once outbox delivery** is normal; duplicate prevention relies on stable command identity, provider idempotency (when available), and reconciliation. Never promise "cross-system exactly once" without coordination and proof from both systems.

## 9. Java 17: Ledger Simulating Duplicate Requests and Races

This example focuses on **idempotency after HMAC authentication/replay verification has passed**. `VerifiedOrder` is merely a DTO for **trusted internal context**; in a real product it must be constructed by the security pipeline rather than accepting principal/tenant from client-supplied headers.

The code simulates a ledger within **one JVM**, using `ConcurrentHashMap.putIfAbsent` so **only one request owns** invoking `createOrder` per key. Concurrent requests sharing the same fingerprint wait on the same `CompletableFuture` and receive the identical result.

### 9.1. Complete Code

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import java.util.regex.Pattern;

public final class DuplicateOrdersDemo {
    private static final Pattern KEY =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,79}");
    private static final String VERSION = "orders-idem-v1";
    private static final String CONTENT_TYPE = "application/json";
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/orders";

    private DuplicateOrdersDemo() {}

    public record VerifiedOrder(
            String environment, String audience,
            String principal, String tenant,
            String idempotencyKey, byte[] rawBody) {

        public VerifiedOrder {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record HttpResult(
            int status, String resourceId, String responseJson) {}

    public record Outcome(HttpResult result, boolean fromCache) {}

    public static final class Conflict extends RuntimeException {
        public Conflict(String message) {
            super(message); // HTTP adapter can map to 409.
        }
    }

    private static final class Slot {
        final byte[] fingerprint;
        final CompletableFuture<HttpResult> completed =
                new CompletableFuture<>();

        Slot(byte[] fingerprint) {
            this.fingerprint = fingerprint.clone();
        }
    }

    private final ConcurrentHashMap<String, Slot> slots =
            new ConcurrentHashMap<>();

    private static void checkRequest(VerifiedOrder r) {
        if (r == null ||
                r.environment() == null || r.environment().isEmpty() ||
                r.audience() == null || r.audience().isEmpty() ||
                r.principal() == null || r.principal().isEmpty() ||
                r.tenant() == null || r.tenant().isEmpty() ||
                r.idempotencyKey() == null ||
                !KEY.matcher(r.idempotencyKey()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > 16 * 1024) {
            throw new IllegalArgumentException("Invalid verified order");
        }
    }

    // Length-prefix: inputs a|bc and a + bc do not collide on scope.
    private static String field(String s) {
        return s.length() + ":" + s;
    }

    private static String scopeKey(VerifiedOrder r) {
        return field(r.environment()) +
                field(r.audience()) +
                field(r.principal()) +
                field(r.tenant()) +
                field(METHOD + " " + TARGET) +
                field(r.idempotencyKey());
    }

    private static void addField(MessageDigest digest, String text) {
        addBytes(digest, text.getBytes(StandardCharsets.UTF_8));
    }

    private static void addBytes(MessageDigest digest, byte[] bytes) {
        byte[] size = ByteBuffer.allocate(4)
                .putInt(bytes.length)
                .array();
        digest.update(size);
        digest.update(bytes);
    }

    // HMAC already protected raw body/Idempotency-Key in earlier layer.
    // Fingerprint INTENTIONALLY excludes nonce, timestamp, signature.
    private static byte[] fingerprint(VerifiedOrder r) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            addField(digest, VERSION);
            addField(digest, METHOD);
            addField(digest, TARGET);
            addField(digest, CONTENT_TYPE);
            addField(digest, r.tenant());
            addBytes(digest, r.rawBody());
            return digest.digest();
        } catch (NoSuchAlgorithmException impossibleInNormalJdk) {
            throw new IllegalStateException(impossibleInNormalJdk);
        }
    }

    // Single JVM: demos atomic claim and shared future, NOT durable/multi-node.
    public Outcome handle(
            VerifiedOrder verified, Supplier<HttpResult> createOrder) {
        checkRequest(verified);
        byte[] requestHash = fingerprint(verified);
        String key = scopeKey(verified);

        Slot mine = new Slot(requestHash);
        Slot existing = slots.putIfAbsent(key, mine);

        if (existing == null) {
            // Only this owner invokes the business side effect.
            try {
                HttpResult result = createOrder.get();
                if (result == null) {
                    throw new IllegalStateException("Missing operation result");
                }
                mine.completed.complete(result);
                return new Outcome(result, false);
            } catch (RuntimeException failure) {
                // Outcome may be UNKNOWN if side effect committed.
                // DO NOT delete slot and auto-retry.
                mine.completed.completeExceptionally(failure);
                throw failure;
            }
        }

        // Same key with different request must conflict, never reuse old result.
        if (!MessageDigest.isEqual(
                existing.fingerprint, requestHash)) {
            throw new Conflict(
                    "Idempotency-Key reused with different request");
        }

        // Demo simply waits on Future; production needs timeout/polling/PENDING state.
        // Do not call createOrder on the duplicate branch.
        try {
            HttpResult oldResult = existing.completed.get();
            return new Outcome(oldResult, true);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting");
        } catch (ExecutionException unknownOutcome) {
            throw new IllegalStateException(
                    "Operation outcome uncertain; reconcile first",
                    unknownOutcome.getCause());
        }
    }

    public static void main(String[] args) throws Exception {
        DuplicateOrdersDemo ledger = new DuplicateOrdersDemo();
        AtomicInteger businessWrites = new AtomicInteger();

        VerifiedOrder operation = new VerifiedOrder(
                "production", "orders-api", "partner-17", "tenant-17",
                "order-2026-001",
                "{\"orderId\":\"O-42\",\"amountMinor\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        // Eight signed HTTP attempts assumed to have passed HMAC,
        // timestamp, nonce gate, and independent authorization.
        int attempts = 8;
        ExecutorService pool = Executors.newFixedThreadPool(attempts);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Outcome>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < attempts; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    return ledger.handle(operation, () -> {
                        int id = businessWrites.incrementAndGet();
                        return new HttpResult(
                                201, "O-42",
                                "{\"id\":\"O-42\",\"attempt\":" + id + "}");
                    });
                }));
            }

            start.countDown();
            for (Future<Outcome> future : futures) {
                Outcome outcome = future.get();
                if (outcome.result().status() != 201 ||
                        !"O-42".equals(outcome.result().resourceId())) {
                    throw new AssertionError("Unexpected result");
                }
            }
        } finally {
            pool.shutdown();
        }

        if (businessWrites.get() != 1) {
            throw new AssertionError("Duplicate business side effect");
        }

        // Same key + different payload: conflict, do not create new order.
        VerifiedOrder changed = new VerifiedOrder(
                operation.environment(), operation.audience(),
                operation.principal(), operation.tenant(),
                operation.idempotencyKey(),
                "{\"orderId\":\"O-42\",\"amountMinor\":900000}"
                        .getBytes(StandardCharsets.UTF_8));
        try {
            ledger.handle(changed, () -> {
                businessWrites.incrementAndGet();
                return new HttpResult(201, "O-43", "{}");
            });
            throw new AssertionError("Key reuse should be conflict");
        } catch (Conflict expected) {
            // PASS.
        }
        if (businessWrites.get() != 1) {
            throw new AssertionError("Conflict executed side effect");
        }

        // Repeated same key + payload returns stored result.
        Outcome replay = ledger.handle(operation, () -> {
            throw new AssertionError("Should not execute duplicate");
        });
        if (!replay.fromCache() ||
                !"O-42".equals(replay.result().resourceId())) {
            throw new AssertionError("Failed to reuse prior result");
        }

        System.out.println("Duplicate request idempotency demo: PASS");
    }
}
```

### 9.2. What Did the Demo Prove?

- `putIfAbsent` performs **atomic owner election within one JVM** for the same ledger scope; same-key requests do not create orders simultaneously.
- A second request with the **same fingerprint** simply waits for the existing outcome and does not re-invoke `createOrder`.
- A second request with a **different fingerprint** is rejected (`Conflict`), never reusing an inapplicable result.
- The fingerprint **excludes nonce/timestamp/HMAC tag**, so re-signing each HTTP attempt does not turn one logical operation into another.
- `MessageDigest.isEqual` compares digest bytes; this is an appropriate comparison method, even though fingerprints are not secrets like expected HMAC tags.
- The contention test confirms **eight calls in one JVM produce only one business callback**.

### 9.3. Limits That Must Be Stated Accurately

This is **not a production idempotency service**. It lacks:

- A persistent ledger; restarting the JVM wipes all slots.
- TTL/expiration, record deletion policies, and recovery when an owner dies.
- Atomicity between the ledger and the business database.
- Synchronization across verifier replicas, deployment regions, or shards.
- Leases/fencing tokens, timeouts, or reconciliation for `IN_PROGRESS`/`UNKNOWN`.
- Response-cache PII protections, authorization, provider idempotency, or a transactional outbox.
- A real HTTP parser, HMAC verifier, and shared nonce store. `VerifiedOrder` is only a demo DTO; it is no security guarantee if internet callers could construct principal/tenant directly.

In particular, **after the business callback throws an exception**, the demo leaves the slot failed and later duplicates do not auto-rerun. That is safer than deleting the slot when **it is unknown** whether the callback committed, yet production needs an explicit `UNKNOWN` state, reconciliation, and clear client response rules.

**Do not turn this example into production merely by swapping `ConcurrentHashMap` for a Redis cache**. You need atomically consistent business-state transitions, retention, multi-region coordination, and real failure-mode handling.

## 10. Integrating HMAC, Nonce, and Idempotency-Key in the Right Order

The module's HMAC protocol protects request integrity, yet idempotency outcomes **must rely on the authenticated principal**, not an unverified client-declared ID.

```mermaid
flowchart TD
    A["HTTP request: POST /v1/orders + Idempotency-Key"] --> B["Ingress: limits, duplicate headers, trusted authority/URI/body"]
    B --> C["Parse signature, timestamp, nonce; scoped key lookup"]
    C --> D["Server canonical request + HMAC-SHA256 compare"]
    D --> E{"HMAC valid?"}
    E -- No --> F["Reject authentication"]
    E -- Yes --> G["Timestamp policy + atomic nonce claim"]
    G --> H{"Nonce fresh?"}
    H -- No --> I["Reject replay"]
    H -- Yes --> J["Authenticated principal + resource authorization"]
    J --> K{"Authorized for tenant/operation?"}
    K -- No --> L["Reject authorization"]
    K -- Yes --> M["Fingerprint + atomic idempotency reservation"]
    M --> N{"Same key exists?"}
    N -- Different fingerprint --> O["409 Conflict"]
    N -- Processing --> P["202/Pending or bounded wait"]
    N -- Completed --> Q["Return stored result, do not re-execute"]
    N -- Absent --> R["One owner runs transaction/operation"]
    R --> S["Commit outcome + cached result"]
```

Some systems prefilter the time window **before HMAC** to shed load. The invariants that must never be broken are:

- Never trust client/key ID as principal before verification.
- Never claim a nonce before HMAC succeeds.
- Never return another principal/tenant's cached idempotency result.
- Never execute business side effects before atomic reservation and authorization.
- Never return cached responses containing sensitive data to a caller whose permissions were revoked.

### When Retrying the Same Idempotency Key: Fresh Nonce or Old Nonce?

For a **new HTTP attempt** in this profile, the client generates a **fresh nonce**, current timestamp, and new HMAC signature. `Idempotency-Key` **stays unchanged** and body/signed business fields **stay unchanged**. Replaying the verbatim old nonce/tag will be blocked by the replay gate before the idempotency ledger returns a result.

Therefore an SDK should provide two separate layers:

```text
Logical operation context:
  idempotencyKey, immutable business payload, tenant/resource

Per-attempt signing context:
  fresh timestamp, fresh nonce, key version, HMAC tag
```

If the client changes the payload after a timeout, never silently reuse the old key. Determine whether it is a **new logical operation** or handle the conflict deliberately.

## 11. HTTP Responses for Duplicate Requests

An API must publish clearly how it responds when duplicates appear. Illustrative `orders-idem-v1` profile:

| Condition | Example response | What to explain to the client |
|---|---|---|
| First order creation succeeds | `201 Created`, body with order ID, `Location` | Committed |
| Retry same key/payload after success | **Same stored result**, e.g. `201` and same resource ID | No new order created |
| Duplicate while operation pending | `202 Accepted` + operation/status URL; optionally `Retry-After` | No additional side effect run |
| Same key, different fingerprint | `409 Conflict` + code `idempotency_key_reused` | Cannot alter payload while keeping same key |
| Outcome undetermined | Error/pending status for client lookup or reconciliation | Never unconditionally retry with a new key |
| Invalid authentication | `401 Unauthorized` per scheme | Never read cache by unauthenticated key |
| Authenticated, outside permissions | `403 Forbidden` (per policy) | Never leak another tenant's outcome |

**Returning the exact original response** (including status `201` and body) is valid. Some APIs return `200` on successful replay instead; either works if **specified and tested**. What is mandatory is **never creating an extra side effect for the same logical operation**.

### Never Cache Responses Carelessly

Responses can hold customer details, amounts, tokens, or sensitive headers. The idempotency ledger must:

- Scope authorization before returning cached results.
- Encrypt / restrict access to stored data, keeping retention minimally sufficient.
- Never blindly cache `Set-Cookie`, `Authorization`, hop-by-hop headers, or expiring credentials without policy.
- Optionally store only `resourceId` and status, reconstructing a safe response under current access rights.
- Specify which error responses are cached and which count as **`UNKNOWN`** needing reconciliation.

Never place raw idempotency keys into an unscoped public cache key; even though keys are not secrets, letting another principal read a record is a data leak.

## 12. TTL and Lifecycle of an Idempotency Record

The nonce store and idempotency ledger have **different retention windows**.

Suppose the timestamp window is `±300s`; fixed nonce TTL needs at least `2W + margin`, e.g., `605s` in the lab. Yet an order's idempotency key may need recognition for **24 hours** or according to partner retry horizons.

```text
Nonce protection:
    interval during which a signed request stays valid, on the scale of minutes

Idempotency:
    interval during which clients can retry a logical operation, on the scale of hours/days
    or longer per business and reconciliation rules
```

### What Does Expiration of an Idempotency Record Mean?

Once the server **deletes key I**, a new request reusing I after retention may be seen as a new operation and produce a new side effect. That is why the API must publish:

- Maximum retry horizon covered by the key.
- How clients query outcomes after retention expires.
- Whether stable operation IDs or unique business constraints protect longer.
- Cleanup policy for `IN_PROGRESS`/`UNKNOWN` records, **never purging early** before reconciliation finishes.

For payments or order creation, a **business unique ID** (such as a tenant-scoped unique client order ID) can add long-term protection beyond response-cache retention.

### TTL and High Throughput

An idempotency record is usually **larger** than a nonce record because it holds fingerprint, state, result, and metadata. Rough estimate:

```text
active_records ≈ new_logical_operations_per_second * retention_seconds
```

At 100 new logical operations per second and 24-hour retention:

```text
100 * (24 * 60 * 60) = 8,640,000 records
```

This is a **capacity estimate**, not a protocol limit. Plan indexes, storage, partitioning, cleanup, response sizes, encryption, and recovery rather than throwing unbounded keys into Redis.

## 13. Multi-Replica, Multi-Region, and Failover Failures

### The Problem with In-Memory Caches

A client sends two requests with key I to replicas A and B. If each replica keeps its own `ConcurrentHashMap`:

```text
Replica A: I not found -> create O-42
Replica B: I not found -> create O-43
```

Even though each local cache is thread-safe, **global idempotency is broken**.

### The Problem with Eventual Consistency

Two regions can both receive I, each writing to a local database and replicating **later**. Before synchronization catches up, both regions think they own it. If the system requires at most one global business side effect, you need:

1. A **claim domain** with sufficiently strong consistency for `(scope,key)`.
2. Or routing all operations of a scope to a **stable writer owner**, with proper failover/fencing.
3. Or enforcement via unique business constraints/transactions where the side effect actually commits.

**Never** cite eventual replication as proof of "at-most-one global operation." When the store cannot confirm a claim (network partition, timeout, or failover), sensitive endpoints should **fail closed** or return `UNKNOWN/pending` to reconcile rather than running new business logic.

### Failover Can Lose Acknowledged Records

If the ledger claimed I and the business commit succeeded, yet the idempotency record was lost during primary failover, a retry sees the key absent. Therefore evaluate:

- Durability of both reservations and outcomes.
- Transaction atomicity with business state.
- Replica acknowledgments / consensus or suitable durability guarantees.
- Backup restoration, snapshot rollbacks, and post-failover reconciliation.
- Permitted client retry duration and per-region TTLs.

Saying "using Redis `SET NX`/SQL unique gives exactly-once" is overclaiming. **Atomicity inside one datastore does not automatically mean end-to-end distributed correctness.**

## 14. Proxies/Gateways and Request Canonicalization Can Break Idempotency

HMAC request authentication depends on **signed bytes = verifier-checked data = handler-executed semantics**. Idempotency further depends on the fingerprint truly representing **the same logical operation**.

| Scenario | Risk | Mitigation |
|---|---|---|
| Gateway strips `Idempotency-Key` | Retries go unrecognized | Require and sign header; reject if missing |
| Duplicate or merged headers | Verifier/backend pick different first/last values | Reject duplicates at ingress |
| Proxy alters raw path/query | Request routes/scopes differently from what client signed | Lock target per contract; trusted original target |
| Public `Host` rewritten to internal | HMAC signs wrong authority | Trusted public Host context or verify at edge |
| Tenant header unsigned | Key can be used across tenants | Bind tenant via signed fields and authz context |
| Gateway alters JSON whitespace/field order | Raw HMAC body digest/fingerprint changes | Serialize payload once, preserve exact body |
| Retry middleware keeps same nonce/tag | Replay gate rejects before idempotency | SDK re-signs every HTTP attempt |
| Retry middleware generates a **new `Idempotency-Key`** | New operation, risks duplicates | Keep stable key in logical operation context |
| Proxy auto-retries POSTs | Can hit backend multiple times on timeout | Retry only when policy and backend idempotency support it |
| Gateway caches responses unscoped | Leaks outcomes to other callers | Principal/tenant/operation in cache scope and authz |
| Inconsistent HTTP framing/parsing | Hops see different bodies/headers | Reject ambiguous `Content-Length`/`Transfer-Encoding`, header conflicts |
| HTTP/2 `:authority` differs from Host | Routing/audience mismatch | Explicit authority-matching policy |

**Crucial test:** retries must traverse the **real HTTP path**, not just call a handler method in a unit test. Client libraries, reverse proxies, and backend serializers can inject headers, normalize URIs, or re-read/re-encode body streams and mutate data.

### Does Key Rotation Break Idempotency?

It should not. If a client rotates from `keyId=k1` to `keyId=k2` while keeping the same **authenticated principal** and same logical operation, the idempotency scope **must not change with the key version**. HMAC tag and nonce change per signing, while key I and the business fingerprint still refer to the same intent.

Of course, revoked keys must be rejected at the **authentication layer**; a request signed with a revoked key must never take a shortcut into the idempotency cache to retrieve private results.

## 15. Authorization, Idempotency, and Data Safety

**Nothing in idempotency permits skipping authorization.**

Suppose `partner-17` has a valid HMAC, fresh nonce, and an already-used idempotency key I whose outcome was stored for `tenant-17`. Another caller learning I sends a request as principal `partner-42`:

- Must never receive `tenant-17`'s cached result merely because the key string matches.
- Ledger scope must include **authenticated principal/tenant/audience/operation**, or an equivalent binding.
- Backend must verify current permissions before reading/returning results containing sensitive data.
- A principal whose permissions were revoked between the first send and retry **must not keep viewing data** just because it was previously authorized.

### HMAC Does Not Alter Business Duplicate Rules

A request with a valid HMAC, fresh nonce, and fresh idempotency key can still collide on a unique business ID like `client-order-123`. Thus you may need all of:

- HMAC authentication.
- Replay protection.
- Idempotency ledger by key I.
- Business unique constraints on order/client reference.
- Authorization by principal/tenant/resource.
- Transactions and reconciliation.

**Never trust a `principal` or `tenant` string from a client-supplied header**. The authenticated identity must come from the verified key record; the tenant must come from a controlled context and pass permission checks.

## 16. Duplicate Request Testing Matrix

| Case | Behavior | Expectation |
|---|---|---|
| First request | Valid HMAC, fresh nonce, absent key I | Reserve and execute once |
| Verbatim HTTP request replay | Keeps timestamp/nonce/tag | Replay gate rejects |
| Retry same intent | Keeps I/body, fresh timestamp/nonce/tag | HMAC passes; returns old result, no new order |
| Concurrent duplicates | 20 requests same I/fingerprint, each validly signed | **At most one** business commit |
| Same key, different body | Same I with altered `amountMinor` | `409 Conflict`; does not run new request |
| Same key, different Content-Type | Parsing semantics changed | Reject/`409` per contract; never blindly reuse cached result |
| Same key, different tenant | Different authenticated tenant | Distinct scope; no cross-tenant leak |
| Same key, different principal | New caller knows old key | Cannot access prior principal's cached result |
| Same key, different endpoint | `/orders` vs `/refunds` | Separate namespaces/operations |
| Same body, different key | Two independent intents | Permitted if business policy allows |
| Same body, different key, same client order ID | Business unique constraint | Blocked per business invariant |
| Missing header | No `Idempotency-Key` on key-requiring POST | Rejected before side effects |
| Duplicate header | Two `Idempotency-Key` headers differing in case | Rejected at HTTP parser |
| Signing without idempotency key | Attacker alters I keeping HMAC | Test catches bypass; fix canonical request |
| Bad signature | HMAC mismatch | Never reads/returns cached results for unauthenticated callers |
| Duplicate nonce | Retry keeps old nonce | Replay rejected before touching ledger |
| Key rotation | `k1 → k2`, same key I and principal | Replay gate sees fresh nonce; ledger still matches I |
| Revoked HMAC key | Tag computed with revoked secret | Authentication rejected, cache not returned |
| Pending | First request unfinished, retry same I | Pending/wait, **never re-run** |
| Crash after business commit | Ledger state not updated yet | Reconcile, no duplicate created |
| Database timeout during reserve | Owner unknown | Fail closed, never auto-create order |
| Redis/SQL failover loses state | Acknowledged record I vanishes | Chaos test catches it; improve durability/transactions |
| Two-region race | Same I across unsynced regions | Only one global claim or fail closed |
| Retention expired | Client retries I after TTL | Contract documents duplicate risk; status/business IDs assist |
| External provider timeout | Side effect may have occurred | Query/reconcile/provider idem; never blindly resend |
| Old response contains sensitive data | Caller lost permissions | Current authz governs returning response |
| Gateway re-serializes body | Raw fingerprint/HMAC mismatch | Reject or client re-signs per contract |
| Auto-retry across redirect | Host/authority changes | Never forward old credentials to another origin |
| Idempotency cache returns result for wrong payload | Broken fingerprint check | Must be `409`, never silently return old result |

### Testing Races with an Explicit Invariant

```text
Given 20 attempts with the same logical key I,
each having valid timestamp/nonce/HMAC,
and the same authenticated principal and fingerprint:

assert reservationOwners == 1
assert businessCommits <= 1
assert allCompletedResponsesReferenceSameResource
assert noConflictingFingerprintWasExecuted
```

`businessCommits <= 1` holds end-to-end only if the side-effect callback is **genuinely tied to the ledger / unique business constraint**. Counting `putIfAbsent` successes in a unit test **is not enough** if the backend has a bypass path.

### Required Testing Tiers

1. **Unit:** fingerprint stability across fresh nonces, conflict on altered body, state transitions, response replay.
2. **Integration:** unique reservations, transactions, pending leases/recovery, SQL/Redis persistence, and TTLs.
3. **E2E:** HTTP client through proxy/gateway, HMAC, nonce store, authz, idempotency ledger, backend, and simulated external provider.
4. **Chaos:** kill process after reserve, after business commit, before response; network partitions, failovers, store outages, lost provider responses.

## 17. Practical Exercise: Preventing Duplicate Orders on Retry

The `orders-api` system uses HMAC-SHA256 with per-client/key-ID shared secrets, two replicas, and an API gateway. Clients call `POST /v1/orders` to create orders. After the server commits, responses occasionally drop, triggering retries. Key rotation `k1 → k2` is underway. Timestamp window is `±300s`, and the shared nonce store uses a properly designed TTL.

**Implementation requirements:**

1. **Classify duplicates:** describe exact replay, retry of the same order, and two independent orders with identical bodies. Draw two timelines: retry before commit and retry after commit with a lost response.
2. **HMAC contract:** define a canonical string covering method, raw URI, trusted Host, Content-Type, `Idempotency-Key`, client/key IDs, timestamp, nonce, and SHA-256 of raw body. Standardize LF, UTF-8, Base64URL.
3. **Client SDK:** generate one `Idempotency-Key` when the user starts a logical order, persisting it across queues/restarts. Each HTTP attempt generates a **fresh timestamp/nonce**, re-signs, and keeps the key and business payload fixed.
4. **Fingerprint:** compute SHA-256 over length-prefixed method/target/Content-Type/tenant/raw body, excluding nonce/timestamp/tag/key version. Verify same key + changed amount returns `409`.
5. **Ledger:** design a table with unique key `(env,audience,principal,tenant,operation,idemKey)`, fingerprint, state, outcome, and expiry. Use atomic reservation before side effects.
6. **Transaction:** prove that if the process crashes between creating the order and saving the result, the system **does not create another order**. Propose atomic commits or reconciliation by business unique ID.
7. **Concurrency:** send at least 20 same-key requests across two replicas, verifying one owner/commit and that all other valid contenders receive pending or the same resource.
8. **External provider:** integrate an outbox with stable command IDs, provider idempotency keys, and reconciliation on unclear responses.
9. **Retention:** pick a retry horizon, TTL, and post-expiry policy; never substitute a multi-minute nonce TTL for multi-hour idempotency retention.
10. **Authorization:** callers A and B with the same key string in different tenants must never see each other's outcomes; if caller A loses permissions, cached results must not bypass authz.
11. **Key rotation:** retry the same logical operation signed with `k2` after an initial attempt with `k1`; while principal stays unchanged and keys are valid, the ledger still matches the same key I.
12. **End-to-end:** test proxy rewrites of Host/URI/body, duplicate `Idempotency-Key` headers, nonce replays, store unavailability, multi-region split-brain, and retries after response loss.

**Completion criteria:** Learners have evidence for the chain **HMAC verification → anti-replay nonce → authenticated principal/authorization → atomic idempotency reservation → single business operation outcome**, where retries carry **new HMACs** yet **unchanged idempotency keys**. They can explain why **a validly signed request does not imply once-only processing** without proper ledgers and transactions/reconciliation.

---

## Key Takeaways

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **duplicate requests** typically arise when a client or proxy **retries a business intent** after a timeout or response loss. HMAC protects request integrity, **nonces** block replay of **the exact signed request**, and **`Idempotency-Key`** stays stable across retries to recognize the **same logical operation** even as timestamp/nonce/HMAC change. Sign `Idempotency-Key`, scope the ledger by **authenticated principal/tenant/operation**, bind the key to a fingerprint, reserve atomically before side effects, persist outcomes, and coordinate transactions/outboxes where needed. Idempotency does not replace replay protection, key rotation, proxy/gateway consistency, or **resource-level authorization**.
