# Duplicate Nonces in HMAC HTTP Request Authentication

## 1. Why Is a Repeated Nonce a Signal Worth Checking?

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, HTTP clients and servers use a **shared secret** to sign and verify a **canonical request**: HTTP method, raw URI/query, signed headers, and/or SHA-256 of the raw body per contract. Fields `X-HMAC-Timestamp` and `X-HMAC-Nonce` sit inside the HMAC input to prevent tampering in transit. The server verifies the signature, checks freshness, prevents replay, and only then resolves the principal and enforces **authorization** against the actual action, tenant, and resource.

A **nonce** (commonly *number used once*) is a fresh value for **each signing attempt**. Within a defined scope, if a nonce that has already been **accepted for use** appears again, the server must treat it as a **duplicate nonce / potential replay** and never re-execute the request. This is the **"Duplicate Nonces"** topic in the **"Nonce"** chapter.

Consider a hypothetical request:

```http
POST /v1/tenants/t-42/transfers HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: partner-17:v6
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <base64-of-full-mac>

{"amountMinor":125000,"beneficiaryId":"b-7"}
```

If an eavesdropper or intermediary captures the **exact signed request** and resends it, HMAC still matches because method, URI, headers, and body did not change. Timestamps bound how long replays can happen, yet **cannot distinguish the first send from a second send inside that window**. The server must mark "this nonce has been used" with an **atomic** operation retained until the timestamp can no longer be valid.

```text
1st time: valid MAC, fresh timestamp, nonce absent -> reserve nonce -> may proceed
2nd time: valid MAC, fresh timestamp, nonce present -> reject replay
3rd time: valid MAC, nonce TTL just expired yet timestamp still valid -> VULNERABILITY if TTL too short
```

> **Key message:** HMAC proves the request is tied to a valid secret; timestamp bounds the acceptance span; **nonces stored in a shared store and checked atomically** stop a single signed attempt from being accepted repeatedly. A nonce is not an access permission, not an HMAC secret, not proof a business action completed, and **does not replace idempotency**.

This lesson distinguishes three scenarios frequently conflated:

- **True replay:** resending a signed request **with the exact same nonce**, potentially aiming to duplicate side effects.
- **Nonce collision:** two independent attempts generating the **same nonce** due to tiny random probability or RNG/SDK bugs; the server must still reject the second attempt in the same replay domain.
- **Business duplicate:** two requests with **different nonces** and valid signatures sharing the same intent to create a payment/order; nonce anti-replay **does not** automatically stop duplicate business actions.

### Learning outcomes

After this lesson, you will be able to:

1. Define a **replay domain** to evaluate duplicate nonces by principal/audience across key versions.
2. Generate fresh nonces with `SecureRandom`, specify format/length/entropy cleanly, and never confuse nonces with timestamps.
3. Explain why separate `GET` then `SET`, per-replica memory, and unsynchronized caches cause races.
4. Use **atomic reservation** (e.g., Redis `SET ... NX EX`) and TTLs covering the entire span during which a timestamp can be accepted.
5. Order **HMAC verification → freshness → nonce reservation → authorization → business**, failing closed when the nonce store is unavailable.
6. Understand relationships among **duplicate nonces, retries, idempotency, key rotation, gateways/proxies, and multi-region setups**.
7. Write Java 17+ for nonce generators and replay guards, simulating concurrent request tests.
8. Test duplicate nonces immediately, at TTL boundaries, across replicas, and under clock/infrastructure faults.

## 2. What Role Does a Nonce Play in a Signed Request?

A signing attempt uses:

```text
key ID        = partner-17:v6
timestamp     = 1767268800                 (Unix epoch seconds)
nonce         = 7d46b2dd65d618a32ba74de99da88d80
canonical     = version || method || URI || headers || SHA256(body)
HMAC tag      = HMAC_SHA256(sharedSecret, canonical)
```

Here **the nonce must be placed in canonical** before computing HMAC. Leaving the nonce outside the signature lets anyone holding a valid request **swap in another nonce and resend** without altering the MAC; the replay store would view it as a fresh attempt.

### 2.1 Nonces need not be secret, yet must resist collisions

In this lesson's illustrative protocol, each nonce consists of **16 cryptographic random bytes (128 bits)** formatted as **32 lowercase hex characters**. Because nonces travel in HTTP headers, do not treat them as secrets or credentials. Strength mainly serves to:

- Minimize **collision** probability between two independent attempts.
- Prevent clients from repeating nonces via reset counters or coarse-grained clocks.
- Make guessing nonces harder in other protocols with reservation/challenge steps; **predicting a nonce does not by itself enable HMAC forgery** if an attacker lacks the shared secret.

Examples:

| Generation Method | Assessment |
| --- | --- |
| `SecureRandom.nextBytes(new byte[16])` | Fits a 128-bit random contract; requires a sound RNG. |
| `UUID.randomUUID()` | Usable when the **contract explicitly defines UUID version/format** and accepts its entropy/encoding; never mix UUID format with 32 hex. |
| `System.currentTimeMillis()` | **Insufficient** uniqueness/entropy under high load or across instances. |
| `new Random().nextLong()` | Not a cryptographic RNG; easy to repeat/predict and only 64 bits. |
| Per-process counter | Can collide across restarts or instances without durable state/partitioning. |
| Hashing the body as nonce | Sending the same body twice produces the same nonce; breaks **per-signing-attempt** semantics. |
| Concatenating timestamp and key ID | Two requests in the same second collide; timestamps do not replace nonces. |

**Acceptable** does not mean "mathematically guaranteed never to collide". The server must treat **every duplicate nonce** as a replay/uniqueness violation, regardless of whether the cause was replay or accidental collision. Distinguishing root causes requires controlled logs/tracing and SDK analysis—never grant a bypass because a client claims "I hit a collision".

### 2.2 Collision probability with 128 bits

Under independent uniform generation over `2^128`, birthday-bound approximation for moderate `n`:

```text
P(at least one collision) ≈ n * (n - 1) / (2 * 2^128)
```

For **one billion (10^9) nonces** in one replay domain, roughly:

```text
P ≈ 1.47 × 10^-21
```

That probability assumes an **independent, uniform 128-bit RNG**, not real-world implementation failure rates. Far more common bugs include cloned VM/snapshot RNG states, SDK caching and reusing nonces, retries resending identical requests, concurrency races, or multiple instances sharing counters.

If devices lack reliable entropy after boot/clone, fix RNG/identity provisioning and test thoroughly; never widen `maxFutureSkew` or disable replay checks to mask the bug.

## 3. Within What Scope Are Duplicate Nonces Evaluated?

Saying "the nonce was already used" leaves out something crucial: **used by whom, and for which API?**

### 3.1 Replay domain

A common design keys the replay store by:

```text
audience + authenticatedPrincipalId + nonce
```

Example:

```text
audience            = transfers-api/prod
principalId         = partner-17
nonce               = 7d46b2dd65d618a32ba74de99da88d80

logical replay key  = (transfers-api/prod, partner-17,
                       7d46b2dd65d618a32ba74de99da88d80)
```

This scope ensures:

1. Duplicate nonces between **two distinct principals** do not block each other.
2. Reusing a nonce across two signing keys of the **same principal** during key rotation is still flagged as duplicate within the **same audience**.
3. Different target environments/APIs hold distinct audiences, avoiding meaningless cross-collisions and enforcing domain separation.
4. Principal/audience values come from **server metadata after valid HMAC**, never from client-asserted `X-Tenant-Id` or `X-Principal` headers.

**This is a design choice for NONCE-V1**, not a mandatory rule for all HMAC protocols. Other protocols define uniqueness per **key ID**, per client account, or per session. Pick a scope fitting your threat model, rotation, and routing, then keep it **invariant per version/policy**.

### 3.2 Why shouldn't you key by full body hash?

Broken idea:

```text
nonce-key = (principal, nonce, SHA256(body))
```

If a client or attacker holding a valid secret crafts a new request with the **same nonce and a different body**, the two replay keys differ; the system accidentally accepts a "used once" nonce multiple times in the same domain. A nonce uniqueness policy should typically block **every request sharing the nonce in scope**, not only identical bodies.

Also avoid keying replay on the **full signature text**: signatures can differ due to canonical fields/versions, whereas policy should track the **signed nonce alongside the principal**. Deduplicating exact message digests is a separate mechanism requiring its own specification.

### 3.3 Nonce namespace and key rotation

| Scope Design | Behavior During Key Rotation | Trade-Off |
| --- | --- | --- |
| `(keyId, nonce)` | Old and new keys have separate nonce stores | Simple, yet a nonce can be accepted twice if a client uses two keys for one principal; acceptable only if explicitly intended. |
| `(principalId, audience, nonce)` | Same nonce blocked across key versions of one principal/audience | Prevents cross-version replay; requires accurate server-side principal mapping and scope definition. |
| `(query tenantId, nonce)` | Client can choose tenants to fragment the replay store | **Dangerous** if query tenant is unauthenticated or differs from actual resource; never use raw claims as identity. |
| `(IP, nonce)` | Proxies/NAT/multi-homed clients change IPs | Unreliable; IP is not an HMAC identity. |
| `(processId, nonce)` | Each replica keeps a separate store | Fails to block replays routed to another replica. |

This lesson picks **`(principalId, audience, nonce)`**; even when a new key ID is issued during rotation, the principal is resolved from trusted metadata post-MAC verification. If multiple identities share one secret, that is a provisioning flaw to fix; nonce scope does not substitute for binding principals to keys.

## 4. Nonces Must Be Inside the HMAC Message, Not Merely a Header

Sample request with nonce:

```http
POST /v1/tenants/t-42/transfers HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: partner-17:v6
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <base64-full-hmac-sha256>

{"amountMinor":125000,"beneficiaryId":"b-7"}
```

This document uses the **pedagogical contract** `HMAC-REQUEST/NONCE-V1`; it is not an implicit standard across other HMAC platforms. Decisions:

| Field | NONCE-V1 Rule |
| --- | --- |
| Method | `POST`; actual HTTP method signed. |
| Raw target | `/v1/tenants/t-42/transfers` in HTTP origin-form; any query string preserved per raw-target contract. |
| Audience | `transfers-api/prod` taken from server key metadata. |
| Signed headers | `Content-Type`, `X-HMAC-Key-Id`, `X-HMAC-Timestamp`, `X-HMAC-Nonce` are all singletons; reject duplicates. |
| Timestamp | Canonical ASCII Unix epoch seconds, signed. |
| Nonce | 16 random bytes, 32 lowercase hex chars, signed. |
| Body | Raw application body bytes after HTTP framing and before content transforms; demo forbids `Content-Encoding`. |
| Digest | Lowercase hex SHA-256(raw body bytes), no JSON re-serialization. |
| HMAC | HmacSHA256 with shared secret looked up by key ID, full 32-byte MAC tag. |
| Transport | `X-HMAC-Signature` in standard padded Base64, 44 characters. |
| Canonical format | 10 UTF-8 lines, LF-separated, no trailing LF; explicit domain/version. |
| Freshness | Accepts timestamps within `[-300s, +30s]` relative to server clock at verification. |
| Nonce uniqueness | Each nonce may be reserved at most once in `(principalId, audience)` while the timestamp can remain valid. |

Illustrative canonical request:

```text
HMAC-REQUEST/NONCE-V1
HMAC-SHA256
POST
/v1/tenants/t-42/transfers
audience:transfers-api/prod
content-type:application/json
x-hmac-key-id:partner-17:v6
x-hmac-timestamp:1767268800
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
body-sha256:<64-lowercase-hex-sha256-of-exact-raw-body>
```

The `body-sha256` line is a descriptive placeholder that must be replaced by the **full 64-character** SHA-256 hex of the actual sent body before computing HMAC. Timestamp `1767268800` corresponds to fixture `2026-01-01T12:00:00Z`, not current production time.

If an attacker alters the nonce header from `7d...d80` to a new string while keeping the signature, the server's rebuilt canonical bytes change and **HMAC mismatches**. If a client **holding the secret** deliberately reuses a nonce while **re-signing a different request**, HMAC may pass, yet replay policy **rejects the duplicate nonce** in the same domain. Note that this still does not prevent a principal holding the secret from signing a **fresh nonce** for an unauthorized action: that is authorization's job.

### 4.1 Nonce headers do not choose algorithms or scopes

A server must never accept headers such as:

```http
X-HMAC-Nonce-Scope: only-this-request
X-HMAC-Disable-Replay-Check: true
X-HMAC-Nonce-TTL: 1
X-HMAC-Algorithm: HmacSHA1
```

NONCE-V1 **forbids** clients from overriding policy. Server-side key metadata pins secret, algorithm, canonical version, audience, principal, key status, and replay scope. Adding any field affecting authentication requires a versioned contract change that signs/binds it, never trusting caller input to reconfigure the server.

## 5. Why Cannot Check-Then-Set Stop Concurrent Duplicate Nonces?

A classic bug:

```text
if (!store.contains(nonceKey)) {
    store.put(nonceKey, "used", ttl);
    processRequest();
}
```

Between checking and writing lies a **race condition**. Two replicas can both observe the nonce absent:

```text
                Replica A                Replica B
             ----------------        ----------------
t1            GET nonce -> nil
t2                                     GET nonce -> nil
t3            SET nonce = used
t4                                     SET nonce = used
t5            ACCEPT                  ACCEPT  (REPLAY slips through)
```

Even when `GET` and `SET` are individually atomic, the **sequence of two commands is not atomic**. A `synchronized` lock inside one JVM also fails to protect requests running on replica B / another JVM.

### 5.1 "Reserve if absent" must be a single operation

Redis example:

```redis
SET hmac:nonce:v1:<hashed-replay-domain-key> 1 NX EX 360
```

- `NX`: writes only if the key **does not exist**.
- `EX 360`: sets a 360-second TTL in the **same operation**, leaving no gap between `SET` and `EXPIRE`.
- **Success reply** (e.g., `OK`) → nonce was just reserved.
- **Reply indicating key exists** (e.g., nil/null per Redis client) → duplicate nonce; reject replay.
- **Timeout, disconnect, Redis error, indeterminate reply** → **fail-closed**; never treat as "nonce absent".

The key name above is a placeholder: the application must build the real namespace/key preserving uniqueness of `(audience, principalId, nonce)`. Never send literal `<hashed-replay-domain-key>` to Redis.

### 5.2 Why is a shared store required?

| Setup | Outcome for Two Duplicate-Nonce Requests |
| --- | --- |
| Single Redis primary with atomic `SET NX EX`, all replicas sharing namespace | When healthy with required consistency, only one request reserves successfully. |
| Separate `ConcurrentHashMap` in each JVM | A and B cannot see each other's nonces and both can accept. |
| Two independent Redis instances in two regions without routing/consistency constraints | Both regions can reserve the same nonce and process twice. |
| Asynchronous replication with failover losing recent writes | Reserved nonce can "vanish" after failover, allowing replays inside the window. |
| Redis cache evicting before TTL under memory pressure | Used nonces get purged early, breaking anti-replay guarantees. |
| DB with unique constraint + tightly designed TTL/expiration | Can satisfy requirements if insert/transaction, isolation, cleanup, and failover preserve uniqueness through window end. |

**Atomicity on one Redis server does not equal system-wide exactly-once.** Across multi-region active-active, asynchronous replication, or data-loss failovers, determine the guarantees you actually need. Use a backend supporting linearizable per-key uniqueness, a single authoritative primary region with controlled failover, or **consistent routing by replay domain** with safe failover. Never accept two "tentative" writes intending to reconcile after both caused side effects.

### 5.3 Reject replays when write outcome is uncertain

Suppose the server sends `SET NX EX` to Redis and times out right after Redis committed the write. The server **does not know** whether the nonce was reserved. Safe authentication handling:

- Do not proceed as if the reservation succeeded.
- Return a "temporarily unavailable"/retryable error per design; never claim the request **was** processed.
- When the client retries the exact signed attempt, the nonce may already exist and be rejected—an **availability vs. at-most-once admission** trade-off.
- Handling uncertain outcomes more richly requires dedicated state machines/reservation tokens or idempotency protocols, never treating a timeout as success.

Nonces mainly yield **at-most-once admission within a window under stated assumptions**, not guaranteed single business execution.

## 6. Nonce Retention Duration: Must Cover the Full Freshness Window

A common mistake: if timestamps allow 5 minutes in the past, set nonce TTL to **exactly 5 minutes**. That overlooks allowing timestamps **in the future**.

Under the sample policy:

```text
maxPastAge     = 300 seconds
maxFutureSkew  = 30 seconds

Accepted if:
  serverNow - 300 <= signedTimestamp <= serverNow + 30
```

For a fixed timestamp `T`, the inequality becomes:

```text
T - 30 <= serverNow <= T + 300
```

Hence the total span during which a request carrying `T` can be accepted is **330 seconds** with accurate clocks and inclusive bounds.

### 6.1 Why can a 300-second TTL let replays slip through?

```text
Signed timestamp T = 12:00:00

First request:
  serverNow = 11:59:30  (T is +30s in the future, valid)
  Redis stores nonce with 300s TTL -> expires at 12:04:30

Replay:
  serverNow = 12:04:31  (T is 271s old, still valid)
  Nonce was already deleted -> reservation succeeds again -> replay slips through
```

This is a **TTL configuration vulnerability** even when HMAC, timestamp parser, and `SET NX` all work properly. Never pick nonce TTL intuitively from "timestamp ± a few minutes"—derive it from the full **acceptance lifetime**.

### 6.2 TTL formula accounting for server clock error

If replicas can drift up to `±maxClockError` from a trusted reference time, a conservative lower bound:

```text
minimumNonceTtlSeconds
    >= maxPastAge
     + maxFutureSkew
     + 2 * maxServerClockError
     + operationalSafetyMargin
```

Example:

```text
maxPastAge             = 300s
maxFutureSkew          = 30s
maxServerClockError    =   5s
operationalMargin      =  20s

required TTL           = 300 + 30 + 2*5 + 20 = 360s
```

This is a **safety model under stated assumptions**, not a proof covering every distributed system. Account for latency, store clocks, replication/failover, reservation timing, garbage collection/eviction, and request completion policies. If a node's clock exceeds permitted drift, mark it unhealthy/fail-closed; **a 360-second TTL cannot rescue an undetected 15-minute backward clock jump**.

### 6.3 Can you set TTL from remaining timestamp lifetime?

A more complex option computes `expireAt = signedTimestamp + maxPastAge + margin` against a trusted time reference, shrinking retention when requests arrive late in the window. Doing this safely requires:

- Resolving clock skew between the application and Redis/storage;
- Pinning down `EXAT`/epoch semantics and inclusive boundaries;
- Preventing premature deletion from clock corrections/failover;
- Preserving atomic insert-if-absent with expiry;
- Proving the entire acceptance window is covered.

For this lesson's contract, choosing a **conservative fixed TTL** with clear health checks simplifies auditing and rollout. Avoid optimizing TTL right down to the wire without cross-region tests.

## 7. Proper Verification Order: Never Let Secretless Attackers Pre-Claim Nonces

A reliable pipeline:

```mermaid
flowchart TD
    A[Receive HTTP request at trust boundary] --> B[Enforce size/framing limits, duplicate headers, format]
    B --> C[Exact keyId lookup + server key policy]
    C --> D[Hash raw body and construct canonical request]
    D --> E[Verify full HMAC tag with constant-time comparison]
    E --> F{MAC valid, key allowed to verify?}
    F -- No --> X[Reject; do not record nonce]
    F -- Yes --> G[Clock health + timestamp freshness]
    G --> H{Timestamp in window?}
    H -- No --> X
    H -- Yes --> I[Atomically reserve nonce by principal + audience]
    I --> J{Reserve result}
    J -- Already exists --> R[Reject replay]
    J -- Store error / uncertain --> U[Fail-closed / unavailable]
    J -- Freshly reserved --> K[Build principal from verified metadata]
    K --> L[Authorization on actual action + resource]
    L --> M{Authorized?}
    M -- No --> Z[Deny access; nonce already consumed]
    M -- Yes --> N[Idempotency and business side effects]
```

### 7.1 Why never reserve nonces before HMAC?

An attacker without the secret can know or guess a key ID, craft a request with an arbitrary nonce and forged signature. Recording the nonce **before** verifying the MAC allows the attacker to:

- Fill the replay store with millions of junk nonces.
- Pre-submit an observed nonce from a legitimate request to perform **nonce poisoning**, blocking the real request afterward.
- Generate unnecessary store load and authentication error noise.

Therefore NONCE-V1 reserves **only after valid HMAC and accepted timestamp**. Earlier stages may validate nonce and timestamp **format** to reject cheaply, yet **never** write nonces, establish principals, or permit side effects.

Note: If an attacker actually **holds the shared secret**, they can craft valid HMAC requests and consume the principal's nonces. That is a **compromised key / authorized actor** risk requiring key revocation, rate limits, auditing, and authorization; a nonce store cannot stop someone holding the secret from issuing valid requests.

### 7.2 Why can nonces be reserved before authorization?

After HMAC, the principal is established from trusted metadata, though we have not yet checked whether the principal can act on the specific resource. Reserving the nonce **before authorization** ensures an identical signed attempt cannot be retried repeatedly even while authorization denies it.

If authorization denies, the nonce is consumed. That is an **intentional policy**; return errors and clear retry guidance. A system may reorder authorization before reservation for UX optimization, provided it proves **zero side effects and no replay-induced exposure** prior to reservation.

### 7.3 Never confuse nonces with the `Idempotency-Key` header

| Attribute | Nonce | Idempotency Key |
| --- | --- | --- |
| Goal | Stop a **signed attempt** from being accepted repeatedly | Prevent executing the **same business intent** multiple times. |
| Regenerated on retry? | Usually **yes** when creating a new signing attempt | Usually **no** for the same operation/intent. |
| Inside canonical HMAC? | **Yes**, mandatory under NONCE-V1 | If client-supplied and affects behavior, **must be signed or safely bound**. |
| Storage | Replay store with freshness-window TTL | Durable business idempotency record with state/result/access control. |
| Does reservation guarantee business ran? | **No** | Can return the prior result per designed state machine. |
| Example | `7d46...8d80` | `payment-intent-2026-00017` |

A duplicate nonce does not prove malicious replay; it could be a timeout retry or a client resending because it never heard back. Still, **the server must never accept the same nonce again to "help retries"**. Clients/APIs need a separate idempotency protocol, especially for payments/transfers.

## 8. Java 17+: Client Generating a Fresh Nonce per Signing Attempt

Under a 128-bit random contract, Java 17 uses `SecureRandom` and `HexFormat`:

```java
import java.security.SecureRandom;
import java.time.Clock;
import java.util.HexFormat;
import java.util.Objects;

public final class NonceAttemptV1 {
    private static final SecureRandom RNG = new SecureRandom();

    private NonceAttemptV1() {}

    public record FreshFields(String timestampSeconds, String nonceHex) {}

    public static FreshFields create(Clock clientClock) {
        Objects.requireNonNull(clientClock);
        byte[] nonce = new byte[16];
        RNG.nextBytes(nonce);

        return new FreshFields(
                Long.toString(clientClock.instant().getEpochSecond()),
                HexFormat.of().formatHex(nonce)); // 32 lowercase hex
    }
}
```

Each retry builds a fresh signing snapshot:

```java
NonceAttemptV1.FreshFields first =
        NonceAttemptV1.create(Clock.systemUTC());

// bodyBytes and rawTarget must be frozen.
// Client puts first.timestampSeconds() and first.nonceHex()
// into canonicalBytes before computing HmacSHA256.
//
// When signing a new attempt after timeout:
NonceAttemptV1.FreshFields retry =
        NonceAttemptV1.create(Clock.systemUTC());

if (first.nonceHex().equals(retry.nonceHex())) {
    // Virtually impossible with 128-bit random values.
    // Tests can inject a mock RNG to verify collision handling.
    throw new IllegalStateException("Unexpected nonce collision");
}
```

**Note:** Checking two nonces in a sample does not turn uniqueness into an absolute guarantee across many clients/instances. **The server must still reserve atomically** because it cannot prove every client uses a proper RNG, and valid requests can always be replayed verbatim.

### 8.1 When is the nonce generated in the client pipeline?

```text
serialize/freeze raw body bytes
  -> freeze raw method + URI + signed headers
  -> generate current timestamp + fresh nonce
  -> insert timestamp/nonce into canonical
  -> HMAC(secret, canonicalBytes)
  -> send EXACT snapshot
```

Never generate a nonce once and cache it in a singleton SDK reused across requests. Never generate a nonce inside an HTTP client constructor for all method calls. Never derive nonces deterministically from the body (two requests with the same body must carry different nonces).

If a request sits queued too long and its timestamp expires, re-sign a **new attempt**, ensuring body/action remain the same controlled intent and using idempotency when required.

## 9. Java 17+: Replay Guard with Scope, Time, and Atomic Store

This section implements **duplicate-nonce decision logic** independent of any specific Redis SDK. An `AtomicNonceStore` interface specifies **atomic reserve-if-absent with TTL**. Production Redis/DB adapters must genuinely satisfy that contract.

**Critical boundary:** `VerifiedMacContext` below is a **data carrier** constructed by the verifier layer **after HMAC passes**. Type names **do not guarantee** the caller actually verified anything; design APIs/package visibility so business code cannot forge a context and invoke the guard directly.

### 9.1 `NonceReplayGuardV1` replay checker

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Objects;
import java.util.regex.Pattern;

public final class NonceReplayGuardV1 {
    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,100}");
    private static final Pattern AUDIENCE =
            Pattern.compile("[A-Za-z0-9._:/-]{1,100}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("(0|[1-9][0-9]{0,11})");

    public enum ReserveResult {
        INSERTED, ALREADY_PRESENT
    }

    public enum Verdict {
        ACCEPTED, DUPLICATE, BAD_FORMAT,
        TOO_OLD, TOO_FAR_IN_FUTURE
    }

    public interface AtomicNonceStore {
        // MUST be atomic across all verifier replicas for this domain.
        // Timeout/unknown response -> throw, NEVER return INSERTED.
        ReserveResult reserveIfAbsent(
                String storageKey, Duration ttl);
    }

    public interface ClockHealth {
        boolean isHealthy();
    }

    public static class ReplayInfrastructureException
            extends RuntimeException {
        public ReplayInfrastructureException(String message) {
            super(message);
        }
    }

    public record VerifiedMacContext(
            String principalId,
            String audience,
            String signedEpochSeconds,
            String nonceHex) {}

    private final Clock clock;
    private final ClockHealth clockHealth;
    private final AtomicNonceStore store;
    private final long maxPastSeconds;
    private final long maxFutureSeconds;
    private final Duration retention;

    public NonceReplayGuardV1(
            Clock clock,
            ClockHealth clockHealth,
            AtomicNonceStore store,
            long maxPastSeconds,
            long maxFutureSeconds,
            long maxServerClockErrorSeconds,
            long safetyMarginSeconds,
            long nonceTtlSeconds) {

        this.clock = Objects.requireNonNull(clock);
        this.clockHealth = Objects.requireNonNull(clockHealth);
        this.store = Objects.requireNonNull(store);

        if (maxPastSeconds < 0 || maxFutureSeconds < 0
                || maxServerClockErrorSeconds < 0
                || safetyMarginSeconds < 0 || nonceTtlSeconds <= 0) {
            throw new IllegalArgumentException("Invalid replay policy");
        }

        // Overflow-safe TTL bound, per the documented error model.
        long required = Math.addExact(
                Math.addExact(maxPastSeconds, maxFutureSeconds),
                Math.addExact(
                    Math.multiplyExact(2, maxServerClockErrorSeconds),
                    safetyMarginSeconds));

        if (nonceTtlSeconds < required) {
            throw new IllegalArgumentException(
                    "Nonce TTL shorter than replay window");
        }

        this.maxPastSeconds = maxPastSeconds;
        this.maxFutureSeconds = maxFutureSeconds;
        this.retention = Duration.ofSeconds(nonceTtlSeconds);
    }

    /**
     * Call ONLY after full HMAC success and key-status validation.
     * Caller still must authorize actual operation/resource.
     */
    public Verdict checkAndReserve(VerifiedMacContext verified) {
        Objects.requireNonNull(verified);

        if (!clockHealth.isHealthy()) {
            // Fail-closed: caller maps to unavailable/appropriate error.
            throw new ReplayInfrastructureException(
                    "Verifier clock not reliable");
        }
        if (verified.principalId() == null
                || !ID.matcher(verified.principalId()).matches()
                || verified.audience() == null
                || !AUDIENCE.matcher(verified.audience()).matches()
                || verified.nonceHex() == null
                || !NONCE.matcher(verified.nonceHex()).matches()
                || verified.signedEpochSeconds() == null
                || !TIMESTAMP.matcher(
                    verified.signedEpochSeconds()).matches()) {
            return Verdict.BAD_FORMAT;
        }

        final Instant signed;
        try {
            signed = Instant.ofEpochSecond(
                    Long.parseLong(verified.signedEpochSeconds()));
        } catch (RuntimeException malformed) {
            return Verdict.BAD_FORMAT;
        }

        // Protocol measures freshness in whole epoch seconds.
        Instant serverNow = Instant.ofEpochSecond(
                clock.instant().getEpochSecond());

        try {
            if (signed.isBefore(serverNow.minusSeconds(maxPastSeconds))) {
                return Verdict.TOO_OLD;
            }
            if (signed.isAfter(serverNow.plusSeconds(maxFutureSeconds))) {
                return Verdict.TOO_FAR_IN_FUTURE;
            }
        } catch (RuntimeException invalidClockOrPolicy) {
            throw new ReplayInfrastructureException(
                    "Cannot evaluate timestamp window");
        }

        String replayKey = storageKey(
                verified.audience(),
                verified.principalId(),
                verified.nonceHex());

        // Adapter MUST distinguish duplicate from infrastructure failure.
        ReserveResult result = store.reserveIfAbsent(
                replayKey, retention);

        if (result == ReserveResult.INSERTED) {
            return Verdict.ACCEPTED;
        }
        if (result == ReserveResult.ALREADY_PRESENT) {
            return Verdict.DUPLICATE;
        }
        throw new ReplayInfrastructureException(
                "Unexpected nonce store result");
    }

    private static String storageKey(
            String audience, String principalId, String nonceHex) {

        // IDs passed allowlist so cannot contain LF; unambiguous encoding.
        String raw = audience + "\n" + principalId + "\n" + nonceHex;

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(raw.getBytes(StandardCharsets.UTF_8));
            // Hash does not replace HMAC. Gives fixed-size ASCII storage key
            // and avoids exposing plain principal IDs in Redis keys.
            return "hmac:replay:nonce-v1:"
                    + HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new ReplayInfrastructureException(
                    "SHA-256 unavailable");
        }
    }
}
```

**Key points in the example:**

1. `VerifiedMacContext.principalId` and `audience` come from **verified key metadata**, never raw client-supplied `X-Principal` or `X-Tenant-Id`. Before HMAC passes, only an **untrusted key ID** exists.
2. Nonce format is **strictly 32 lowercase hex chars**; calling `nonce.toLowerCase()` on invalid input is not safe remediation when the contract requires one canonical representation.
3. `storageKey` hashes the three LF-delimited fields into a fixed-length Redis key. SHA-256 here is **neither a MAC nor a secret**; it provides namespacing, bounded length, and avoids exposing raw principal IDs in key names. Restricting log/storage access remains necessary to avoid identity leakage in telemetry.
4. The constructor uses `Math.addExact`/`Math.multiplyExact` to prevent integer overflow turning `required TTL` negative. This is a policy check, not a replacement for clock health.
5. `Clock`/`ClockHealth` are injected so skew can be tested with `Clock.fixed`/`Clock.offset` and the guard fails closed if the time source is unreliable.
6. `AtomicNonceStore` **has no built-in Redis implementation** in the JDK; the adapter must faithfully map `INSERTED` / `ALREADY_PRESENT` / exceptions.
7. TTL `Duration` is fixed per policy; if supporting multiple freshness policies, prove every version/key/endpoint combination receives a long-enough TTL or isolate store policies safely.
8. Returning `ACCEPTED` means only **a fresh nonce was reserved**. It does not mean authorization passed or business state committed.

**Necessary caveats:** Production must monitor clock accuracy between time checking and nonce reservation; roll out configuration changes atomically; protect clocks, key state, and the nonce store during long-running requests; and enforce a clean trust boundary around requests verified by HMAC. The code does not prove correctness of Redis replication or failover.

### 9.2 Redis adapter: distinguishing duplicates from outages

Adapter-layer pseudocode, not a JDK API:

```text
function reserveIfAbsent(storageKey, ttl):
    assert ttl > 0
    try:
        reply = redis.SET(
            key=storageKey,
            value="1",
            NX=true,
            EX=ttl.totalSeconds
        )
        if reply == "OK":
            return INSERTED
        if reply == NIL_KEY_ALREADY_EXISTS:
            return ALREADY_PRESENT
        raise StoreProtocolError("unexpected reply")
    catch TimeoutOrConnectionOrRedisError:
        raise ReplayInfrastructureException("nonce store unavailable")
```

Verify behavior against your **actual Redis client**: some SDKs return `null` on NX failure while others return an enum/result type. Never mistake a `null` caused by timeout or swallowed exception for "key absent". Moreover, if the store's **eviction/replication can drop keys early**, a syntactically correct adapter still provides no anti-replay guarantee.

### 9.3 Fake store strictly for unit tests

A fake store to test **atomic races** inside a single JVM:

```java
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

final class InMemoryAtomicNonceStore
        implements NonceReplayGuardV1.AtomicNonceStore {

    private final ConcurrentHashMap<String, Boolean> used =
            new ConcurrentHashMap<>();

    @Override
    public NonceReplayGuardV1.ReserveResult reserveIfAbsent(
            String key, Duration ttl) {

        return used.putIfAbsent(key, Boolean.TRUE) == null
                ? NonceReplayGuardV1.ReserveResult.INSERTED
                : NonceReplayGuardV1.ReserveResult.ALREADY_PRESENT;
    }
}
```

**This is not a production store**: it enforces no TTL, is not durable across restarts, is not shared across replicas, and can grow memory unboundedly. Use it only to test "one key, two concurrent calls, one wins". Integration tests must exercise real storage backends and simulate failover/latency/partition.

## 10. Race Test: Two Requests with the Same Nonce Hitting Two Threads

Suppose two HTTP requests carry valid signatures and the same `(principal, audience, nonce)`. In a JVM unit test, `CountDownLatch` can launch both calls nearly simultaneously. Against `InMemoryAtomicNonceStore` from Section 9.3, **only one call** receives `ACCEPTED`.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

Clock fixed = Clock.fixed(
        Instant.parse("2026-01-01T12:00:00Z"),
        ZoneOffset.UTC);

InMemoryAtomicNonceStore store =
        new InMemoryAtomicNonceStore();

NonceReplayGuardV1 guard = new NonceReplayGuardV1(
        fixed,
        () -> true,  // fake ClockHealth
        store,
        300, 30, 5, 20, 360);

NonceReplayGuardV1.VerifiedMacContext verified =
        new NonceReplayGuardV1.VerifiedMacContext(
                "partner-17",
                "transfers-api/prod",
                "1767268800",
                "7d46b2dd65d618a32ba74de99da88d80");

CountDownLatch start = new CountDownLatch(1);
Callable<NonceReplayGuardV1.Verdict> call = () -> {
    start.await();
    return guard.checkAndReserve(verified);
};

ExecutorService pool = Executors.newFixedThreadPool(2);
try {
    List<Future<NonceReplayGuardV1.Verdict>> futures =
            new ArrayList<>();
    futures.add(pool.submit(call));
    futures.add(pool.submit(call));

    start.countDown();

    int accepted = 0, duplicate = 0;
    for (Future<NonceReplayGuardV1.Verdict> future : futures) {
        var verdict = future.get();
        if (verdict == NonceReplayGuardV1.Verdict.ACCEPTED) {
            accepted++;
        } else if (verdict
                == NonceReplayGuardV1.Verdict.DUPLICATE) {
            duplicate++;
        }
    }
    if (accepted != 1 || duplicate != 1) {
        throw new AssertionError("Atomic reserve contract violated");
    }
} finally {
    pool.shutdownNow();
}
```

HMAC signatures are **not computed** in this race snippet: the test passes `VerifiedMacContext` simulating a context **that already passed MAC**. For complete security verification, run integration tests exercising real HTTP ingress, HMAC verifier, secret store, and nonce store, verifying all keys/tenants/side effects.

### 10.1 Why doesn't a unit concurrency test prove multi-region safety?

`ConcurrentHashMap.putIfAbsent` is atomic **within one process**. Requests hitting another instance hit a different `ConcurrentHashMap`. Across multi-region Redis, asynchronous replication can also allow both regions to write. Thus "two-thread test passed" validates API logic only, not end-to-end cluster atomicity.

To verify production guarantees, test:

- Two replicas issuing `SET NX EX` on the same key against the **same logical store**;
- Failover immediately after a successful reservation;
- Two active regions receiving the same nonce;
- Storage timeouts before/after commit;
- Eviction, TTL, and downtime;
- Only one side effect when identical signed attempts arrive concurrently, if the business layer is designed accordingly.

## 11. Fail-Closed When the Nonce Store Is Untrusted

A nonce store is a **security component**, not merely a performance cache. A system may tolerate brief unavailability when the nonce store is down, yet must never skip anti-replay and still allow requests to mutate state.

### 11.1 Clear outcome classification

| Replay Store Outcome | Meaning | Response |
| --- | --- | --- |
| `INSERTED` | Nonce was absent and is now reserved | Proceed to **authorization**; do not run side effects beforehand. |
| `ALREADY_PRESENT` | Nonce exists inside the replay window | Reject attempt, typically as replay/duplicate. |
| Timeout before response | Unknown whether nonce was written | **Fail-closed**; never assume fresh. |
| Connection error / unavailable | Cannot guarantee uniqueness | **Fail-closed**, e.g., HTTP 503 per policy. |
| Redis failover drops reservation | Can reopen previously blocked replays | Requires durability/consistency policy; monitor and remediate incidents. |
| Premature TTL/eviction | Nonce lost while freshness window still open | Misconfigured anti-replay; fix / reject traffic on affected domain. |
| Key format collision across domains | Principals block each other or replays slip past | Use explicit namespaces; test encoding and scope. |

Never fall back to a local `Map` on Redis errors: if requests can span multiple nodes, that fallback **weakens security**. Also never "ignore nonces because HMAC matched", since HMAC cannot distinguish copies of a signed request.

### 11.2 Reversibility of nonce reservations

After reserving a nonce, downstream authorization might fail, the database might time out, or the process might crash. Should you delete the nonce so the exact signed request can retry?

**Normally, do not auto-delete it.** Deleting a nonce after an ambiguous failure when the request may already have produced side effects lets an attacker/client replay the exact request and cause double effects.

When better retry UX is needed, design an **idempotency/state machine** keyed by intent with explicit `IN_PROGRESS`, `SUCCEEDED`, `FAILED`/returnable states and transactions/outbox. Never use "nonce used" as a proxy for transaction commit state.

### 11.3 Availability and ambiguous reservation results

Some client libraries auto-retry Redis commands on network errors. With `SET NX`, retrying the same key can return "already exists" because the **first call actually succeeded**. Middleware treating that as a "replay attacker" might misclassify an internal error, yet **still must not let the request proceed** merely assuming the first attempt succeeded. Distinguishing those cases cleanly requires verified reservation tokens/states and explicit protocol design.

**Never expose detailed HMAC or nonce status internals to unauthenticated callers.** Internal logs/classifications may record `INVALID_SIGNATURE`, `REPLAY`, `STORE_UNAVAILABLE`, while external responses must prevent enumeration, protect secrets, and adhere to API conventions.

## 12. Duplicate Nonces Under Key Rotation, Proxies/Gateways, and Multiple Services

### 12.1 Key rotation

A partner may have old key `partner-17:v5` in `VERIFY_ONLY` and new key `partner-17:v6` in `ACTIVE` during migration. With NONCE-V1 scope `(principalId, audience, nonce)`:

```text
Request A: keyId=v5, principal=partner-17, audience=transfers-api/prod,
           nonce=N -> INSERTED

Request B: keyId=v6, principal=partner-17, audience=transfers-api/prod,
           nonce=N -> ALREADY_PRESENT
```

Both requests must still be signed with **each key ID's corresponding secret** and pass current key status checks. Sharing the replay namespace **does not** permit trying every secret until an HMAC matches; the verifier selects **one exact key ID/secret/algorithm/version** from server metadata.

Once a key is `REVOKED` or past `verifyUntil`, reject it even if an old secret produces a matching MAC. Never use client-signed timestamps to "roll back" key validity into the past. If two keys belong to **two distinct principals**, the same nonce can be accepted independently because their replay domains differ; authorization still governs permissions.

### 12.2 Proxies and API gateways

Nonces can be mishandled at HTTP ingress when:

- Two `X-HMAC-Nonce` headers appear (even with different casing), and the proxy keeps the first while the backend reads the last.
- The gateway trims or lowercases the nonce **value** differently from the canonical header contract; the sample contract requires canonical lowercase hex from the client without ad-hoc server rewriting.
- HTTP/2 → HTTP/1.1 alters headers, `:path`, raw query, or body; HMAC mismatches, yet errors get misdiagnosed as duplicate nonces.
- The gateway verifies HMAC and passes principal/nonce to the backend in client-spoofable headers.
- The gateway checks nonces only in a local cache while the backend uses a separate replay store or none at all.

**Mitigations:** verify at a single clear trust boundary; reject duplicate security headers before canonicalization; strip/overwrite forwarded identity headers at the gateway; protect the gateway–backend channel; use the same replay domain/atomic store across all ingress paths capable of accepting a request.

### 12.3 Blocking replays of signed requests vs. blocking abuse by legitimate clients

If client `partner-17` holds the secret, it can sign:

```text
A: POST transfer amount=125000, nonce=N1
B: POST transfer amount=125000, nonce=N2
```

Both signatures can be valid and both nonces fresh; **the nonce replay guard must not** call B a replay merely because body/beneficiary match. That belongs to **idempotency or business policy**, such as requiring a stable idempotency key per payment intent, rate limits, and transaction semantics.

Conversely, resending the exact signed request A with nonce N1 must be rejected by replay policy even if the first attempt hit a business error, unless the protocol defines an explicit retry/idempotency scheme.

## 13. Monitoring and Investigating Duplicate Nonce Incidents

Production systems should record safe telemetry instead of dumping raw headers/signatures into logs.

| Metric / Signal | Meaning | Caution |
| --- | --- | --- |
| `hmac_nonce_duplicate_total` | Nonce was already reserved earlier | Slice by low-cardinality endpoint/region/category. |
| `hmac_nonce_reserve_latency` | Atomic store latency | Watch p95/p99 and failover spikes. |
| `hmac_nonce_store_unavailable_total` | Lost ability to prove uniqueness | Fail-closed, alert, and follow runbooks. |
| `hmac_nonce_ttl_policy_violation` | Configured TTL shorter than freshness lifetime | Fail deployment/config check before serving traffic. |
| `hmac_nonce_cross_region_replay` | Same nonce hitting multiple ingresses | Avoid logging full nonces without protective policy. |
| `hmac_client_nonce_reuse_pattern` | SDK/cache/RNG repeating nonces with valid key | Measure only post-MAC pass so attackers cannot inflate metrics. |
| `hmac_clock_health_failure` | Clock cannot guarantee freshness | Never widen windows; route away/fail-closed. |
| `hmac_key_revoked_or_expired` | Key no longer valid | Separate key-status errors from internal duplicate nonces. |
| `hmac_authorization_denied` | HMAC/replay passed yet lacked permission | Signed tenant is not a permission grant. |
| `business_idempotency_conflict` | Two fresh signing attempts colliding on intent | Investigate retry workflows/transactions separately. |

### 13.1 When duplicate nonces spike suddenly

1. Separate **HMAC-passing** requests from bad-MAC requests: never let attackers pollute duplicate metrics with unauthenticated nonces.
2. Check if an SDK reuses nonces across retries, queues, threads, or process snapshot/restore events.
3. Verify TTL/replay domain, key rotation, and namespace changes across recent deployments.
4. Inspect clock skew, time sync, freshness windows, and retries triggered by upload timeouts.
5. Check actual request routing across two ingresses, redacted gateway access logs, and cross-region nonce store sync.
6. Check for Redis outages/failovers, evictions, or data loss prior to TTL; never allow unsafe local fallbacks.
7. Separate **replay attacks** from **business retries** using controlled correlation IDs / idempotency records.
8. Never log secrets, expected HMACs, full signatures, raw bodies, or URLs containing PII/tokens; if nonce fingerprints are needed, use an approved bounded-retention scheme.

### 13.2 When a nonce appears to "vanish"

If request A succeeded reservation yet request B with the same nonce is accepted moments later, investigate:

- Are there **two independent Redis instances** or mismatched namespaces?
- Did `maxmemory-policy` trigger **eviction** prior to TTL?
- Did **asynchronous replication** failover drop a recent write?
- Does one path include `keyId` in the nonce key while another uses `principalId`?
- Did casing/encoding of the nonce or principal change between nodes?
- Is TTL shorter than the window on a clock-skewed replica?
- Does the application delete nonces after business errors?

Never jump to concluding HMAC itself was broken just because a duplicate was accepted. HMAC may be working completely accurately while the **anti-replay state layer** is broken.

## 14. Duplicate Nonce Test Matrix

Test across **three layers**: unit tests for format/uniqueness policy, integration tests for the atomic store, and end-to-end tests covering HTTP/secrets/clocks/authorization. Tests should use `Clock.fixed`, test keys, a controllable/fault-injectable nonce store, and canonical-byte fixtures from independent implementations.

| Case | Scenario | Expected Result |
| --- | --- | --- |
| N01 | Valid MAC, timestamp in window, first-time nonce. | Reserve `INSERTED`, proceed to authorization. |
| N02 | Resend **exact signed request** in window. | `ALREADY_PRESENT` → reject replay. |
| N03 | Same nonce and principal/audience, different body, new valid MAC. | Reject duplicate per uniqueness policy. |
| N04 | Same nonce yet **different principal** in same audience. | Accepted independently due to separate scope. |
| N05 | Same nonce and principal yet **different audience**. | Separate namespace; requires valid key policy/audience per service. |
| N06 | Old and new keys for same principal during rotation, same nonce. | Duplicate blocked across key versions under NONCE-V1. |
| N07 | Old key `REVOKED` with fresh nonce, MAC matches old secret. | Rejected before reserve; never retroactively honor past timestamps. |
| N08 | Malformed 31- or 33-char nonce. | Reject `BAD_FORMAT`. |
| N09 | Uppercase hex or `-`/`+` characters in nonce. | Reject per 32-lowercase-hex format. |
| N10 | All-`0` nonce, format-valid yet predictable. | Parser accepts format; production requires RNG policy/client audit while server still enforces uniqueness. |
| N11 | Client uses timestamp as nonce, two requests in one second. | Collides → second blocked; fix SDK. |
| N12 | Client uses 16-byte `SecureRandom`, one billion attempts. | Evaluate birthday bound; never promise zero collisions. |
| N13 | Timestamp altered after signing, nonce unchanged. | HMAC mismatch; no reservation. |
| N14 | Nonce altered after signing, timestamp unchanged. | HMAC mismatch; no reservation. |
| N15 | Bad MAC carrying a nonce from another valid request. | Nonce not recorded; no nonce poisoning. |
| N16 | HMAC passes, timestamp too old. | No reservation, freshness rejected. |
| N17 | HMAC passes, timestamp too far in future. | No reservation, freshness rejected. |
| N18 | Two threads send same nonce to fake `putIfAbsent`. | Exactly 1 `ACCEPTED`, 1 `DUPLICATE`. |
| N19 | Two replicas send same nonce to one Redis primary with atomic NX. | At most one reservation succeeds when healthy and consistent. |
| N20 | Legacy code using separate `GET` + `SET`, two racing requests. | Test reveals both can accept; reject that design. |
| N21 | Redis returns nil on `SET NX` because key exists. | Mapped to `ALREADY_PRESENT`, not unavailable. |
| N22 | Redis times out **after actually writing** reservation. | Never auto-accept request; fail-closed, outcome may be uncertain. |
| N23 | Redis did not write and connection dropped. | Fail-closed, no local fallback. |
| N24 | Redis error/unknown reply type. | Fail-closed and alert; never treat as fresh nonce. |
| N25 | 300s TTL with `[-300,+30]` freshness. | Test reproduces replay slipping past TTL while timestamp stays valid. |
| N26 | 360s TTL under ±5s clock error / 20s margin model. | Config satisfies computed bound; test boundary hours + failover separately. |
| N27 | Replica clock jumps backward 15 minutes. | Clock health fails closed; normal TTL cannot save it. |
| N28 | Nonce store evicts before TTL. | Test identifies lost replay state; never treat as "best-effort" cache. |
| N29 | Redis failover loses recently un-replicated write. | Can allow replay; requires durability/consistency matching threat model. |
| N30 | Regions A/B have two independent Redis clusters; same nonce sent to both. | Test exposes double accept; unify replay domain/store. |
| N31 | Inconsistent key scope `keyId` vs `principalId`. | Golden namespace test catches mismatch; prevents rotation bypass. |
| N32 | Gateway merges two `X-HMAC-Nonce` headers differing in case. | Ingress rejects duplicate before HMAC. |
| N33 | HTTP/2 gateway rewrites signed path/query/body. | MAC mismatch or canonical rejection; do not mislabel as duplicate nonce. |
| N34 | Gateway trusts client-sent `X-Verified-Principal`. | Strip/overwrite at ingress; derive principal from verified metadata. |
| N35 | HMAC/nonce pass yet principal lacks permission on tenant `t-99`. | Authorization denies, zero side effects. |
| N36 | Request fails authz **after** nonce reservation and is resent verbatim. | Nonce already consumed, replay rejected; client needs attempt/idempotency policy. |
| N37 | Server crashes after reserve before DB commit. | Retrying exact attempt is rejected; never claim commit occurred. |
| N38 | Two attempts with different nonces and same payment intent. | Anti-replay may pass both; business idempotency stops double charge. |
| N39 | Valid HMAC retry with fresh nonce and unsigned `Idempotency-Key`. | Design must never trust unsigned header to return data or skip checks. |
| N40 | Changing freshness window without updating nonce TTL. | Startup/config check blocks TTL shorter than new lifetime. |
| N41 | 500 MiB request body taking 10 minutes to reach EOF. | Verify-time freshness and nonce reserve in right order; no side effects before MAC. |
| N42 | Key revoked mid-body streaming. | Recheck key status before accepting; never reserve/commit on revoked key. |
| N43 | Store holds reservation N, yet app deletes N after 500 error. | Test catches replay flaw; never auto-delete ambiguous reservations. |
| N44 | Same fixture across Java/Go/Node via real gateway and nonce store. | Matching MAC/canonical; consistent replay domain, TTL, verdict, side effects. |

### 14.1 Golden vectors for replay testing

A golden test fixture should include:

- `canonicalVersion`, method/raw origin-form URI, signed header values, and raw body bytes.
- Key ID, principal/audience metadata, and **test-only** secret.
- 32-lowercase-hex ASCII nonce, signed epoch seconds, clock fixture (e.g., `2026-01-01T12:00:00Z`).
- UTF-8/LF canonical bytes, body digest, expected full HMAC-SHA256 bytes, and Base64 signature.
- Server-constructed replay namespace, **never** from unverified headers.
- Past/future freshness windows, inclusive boundaries, and TTL computed with clock-error allowance.
- Initial nonce store state (present/absent, expired/unexpired) and outcomes `INSERTED`/`ALREADY_PRESENT`/outage.
- Authorization verdict and checks verifying **zero side effects** when MAC/freshness/replay/permissions fail.

Never test solely "client signs and the exact same server code re-signs and matches": the same canonicalization bug can hide in both places. Use independent golden vectors and live HTTP tests across proxies/gateways to validate bytes, headers, and routes.

## 15. Practical Scenario: Identical Request Received in Two Regions

A money-transfer system deploys HMAC-SHA256 with 128-bit nonces and a `[-300,+30]` timestamp window. Each region runs its own Redis with asynchronous cross-region replication. Partner `partner-17` signs:

```http
POST /v1/tenants/t-42/transfers HTTP/1.1
Content-Type: application/json
X-HMAC-Key-Id: partner-17:v6
X-HMAC-Timestamp: 1767268800
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signature: <valid-tag>

{"amountMinor":125000,"beneficiaryId":"b-7"}
```

The first request hits region A at 12:00:01 and is accepted. Someone holding a copy replays it to region B at 12:00:02 before region B receives nonce replication from A. `SET NX EX` succeeds in both places. Both regions create transfers. As a "quick fix", the team proposes simply doubling nonce length from 128 to 256 bits and adding an `X-Request-ID` header.

**Analysis:**

1. This is a **replay of the exact signed request**, not an **accidental collision**. Increasing entropy from 128 to 256 bits **does nothing**: the copy deliberately carries the **exact same nonce**.
2. `SET NX EX` is atomic only within the **store/consistency boundary** it controls. Two independent Redis clusters can both reserve successfully; you need a **replay domain with a single consistent uniqueness decision** before side effects.
3. A fresh `X-Request-ID` without signing or durable uniqueness semantics cannot replace a signed nonce and atomic storage. Even if signed, state and anti-replay design are still required.
4. If the client holds the secret and signs two attempts with **fresh nonces**, anti-replay legitimately passes both; the transaction still needs **idempotency** by intent and DB transactions/outbox.
5. Audit TTL: with `maxPastAge=300` and `maxFutureSkew=30`, a 300-second TTL is short even on a single store. Retention must cover **at least 330 seconds**, plus server clock error/margin per policy.
6. If failover can drop committed reservations, assess durability; never skip nonces when the store is unavailable.
7. Key `partner-17:v6` may authenticate cleanly yet still lack permission to transfer from `tenant=t-42` to beneficiary `b-7`. Authorization checks principal, action, tenant/resource, and limit rules.
8. When the gateway verifies HMAC, strip client-supplied identity headers and pass the verified principal over a protected internal channel; the backend must never trust unverified forwarded headers.
9. Regression tests must send the **same request** concurrently to A/B, trigger failover right after reservation, test body/URI rewrites, expired nonces at boundaries, clock skew across nodes, and crashes before DB commit. Business criterion: zero double transfers, zero side effects when MAC/replay/authorization fail.

### Self-check questions

1. How do duplicate nonces differ from accidental collisions and from business duplicates?
2. Why does a valid HMAC tag fail to prevent replays within the time window?
3. Under NONCE-V1, what format and entropy must a nonce have?
4. Why don't random nonces guarantee the server never sees the same nonce twice?
5. How does replay key `(principalId, audience, nonce)` differ from `(keyId, nonce)` during key rotation?
6. Why shouldn't `tenantId` taken directly from a query parameter partition the replay namespace?
7. If a client modifies the nonce after signing, how must the verifier respond?
8. Why must nonces be reserved after HMAC verification rather than right after format checks?
9. Why don't two Redis commands `GET` + `SET` prevent races?
10. What do `NX` and `EX` mean together in one `SET` command?
11. If Redis wrote the nonce yet the connection timed out, should the server let the request proceed?
12. With `[-300,+30]`, why is a 300-second TTL insufficient?
13. If server clocks can skew `±5` seconds and margin is 20 seconds, what is a conservative TTL?
14. Why can unsynchronized per-region nonce stores accept the same request twice?
15. When the nonce store is down, why is a local in-memory fallback unsafe in multi-replica clusters?
16. After a nonce is reserved yet authorization denies, should you delete the nonce immediately so the client can retry the same signature?
17. Why does retrying with a fresh nonce still require idempotency when creating payments?
18. When an old key is REVOKED during rotation, does a valid past timestamp allow verification?
19. Why isn't a nonce proof that the principal is authorized on a tenant/resource?
20. Which integration tests prove the pipeline executes no side effects on duplicate nonces?

**Key takeaway:** **Duplicate nonces** must be blocked using **uniqueness scoped by replay domain**, placing the nonce in the canonical HMAC, **reserving atomically only after valid HMAC and timestamp**, retaining reservations across the full time window, and **failing closed** whenever the nonce store is untrustworthy. High-entropy nonces make collisions rare yet **never block intentional replay if storage is flawed**. Multi-region requires sound consistency, key rotation needs a stable namespace, gateways must protect request/identity context, and **authorization plus business idempotency** remain separate controls.
