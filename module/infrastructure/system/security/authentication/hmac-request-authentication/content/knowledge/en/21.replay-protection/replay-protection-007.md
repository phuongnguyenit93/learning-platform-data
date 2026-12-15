# Atomic check and insert in replay protection for HMAC HTTP requests

**Atomic check and insert** is the operation of checking that a nonce has not yet been used **and** recording that nonce as a single **atomic** action. When two HTTP requests carrying the same nonce arrive concurrently, the anti-replay system must guarantee **at most one request is claimed successfully**. Both must never pass merely because at the moment each request read the store, the nonce was not yet present.

This lesson belongs to the **Replay protection** chapter of module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. In this module, learners design HTTP request authentication using a **shared secret** and a **canonical request** binding method, URI, signed headers, or body; practice HMAC verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and separating **authentication** from **authorization**. This lesson focuses on the **atomicity of check-and-insert**, not HMAC generation or nonce formatting in isolation.

**Design rule:** Claim only after HMAC and freshness pass; the claim must have an **atomic decision point** at an authoritative store, **nonce retention must be long enough**, and store errors must be handled by **never letting unverified claims bypass authentication**.

## 1. Learning objectives

After this lesson, you can:

1. Describe the **race condition** when implementing `exists/get` followed by `insert/set` as two separate commands.
2. Distinguish **single-process atomicity**, **single-primary atomicity**, and consistency/durability guarantees across replicas, failovers, or multiple regions.
3. Choose an appropriate **storage key**: audience + authenticated client ID + nonce; never split replay state arbitrarily by key ID during rotation.
4. Apply Redis `SET key value NX PX ttl` or SQL `INSERT ... ON CONFLICT DO NOTHING` with unique constraints; understand the atomicity and limits of each.
5. Compute nonce retention TTL from the signed timestamp and freshness window, avoiding replays after premature deletion.
6. Write Java 17 code simulating HMAC/timestamp checks before atomic claims and testing multiple threads racing on the same nonce.
7. Design handling for **ambiguous commits**, fail-closed behavior, idempotency, gateway delegation, and post-claim authorization.

## 2. Why does a valid HMAC still require atomic check and insert?

A legitimate client sends:

~~~http
POST /v1/jobs/42/execute HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: 1795831200
X-Nonce: 00112233445566778899aabbccddeeff
X-Content-SHA256: <hex-sha256-of-body>
X-Signature: <base64-padded-hmac-tag>

{"force":false}
~~~

Strings in `<...>` are placeholders. Suppose the timestamp is inside the window and the signature matches the client's shared secret. An attacker can capture the **exact request** and replay it while still within the validity window: the HMAC **remains valid** because not a single byte changed.

| Mechanism | What it proves | What it does not prove |
| --- | --- | --- |
| HMAC-SHA256 over canonical request | Sender can use the shared secret; signed method, URI, headers/body were not altered. | Does not prove the nonce has never been used before. |
| Signed timestamp + freshness | Request falls within the server's accepted time range. | The exact request can still be replayed multiple times inside that range. |
| **Atomic nonce claim** | No request **has already claimed** the same nonce namespace within the retention window. | Does not prevent the same business intent with a **fresh nonce** from running twice. |
| Idempotency key + business transaction | Limits duplicate side effects for the same intent. | Does not replace HMAC authentication and HTTP ingress replay guards. |
| Authorization | Client is permitted to perform the action on the specific resource. | Does not prove a valid HMAC tag or fresh nonce. |

The admission condition can be envisioned as:

~~~text
ACCEPT =
    HTTP input parsed consistently
    AND key/algorithm/policy valid
    AND HMAC(full canonical request) matches
    AND signed timestamp is fresh
    AND atomicClaim(audience, clientId, nonce) = CREATED
    AND authorization for action/resource permits
    AND idempotency/business conditions satisfied
~~~

These are **sequential conditional steps**, not an independent boolean expression whose operands can be evaluated in any order. **Never create side effects** before passing the required checks.

## 3. Race condition when check and insert are separate

Suppose two verifiers A and B process a replayed request simultaneously. Both execute:

~~~text
if (!nonceStore.exists(key)) {
    nonceStore.insert(key, expiry);
    return ACCEPT;
}
return REPLAY;
~~~

The code looks reasonable, yet the two calls `exists` and `insert` **do not form an atomic operation**.

~~~mermaid
sequenceDiagram
    participant A as Verifier A
    participant B as Verifier B
    participant S as Nonce store
    par Two requests with same nonce
        A->>S: EXISTS(key)
        S-->>A: false
    and
        B->>S: EXISTS(key)
        S-->>B: false
    end
    A->>S: INSERT(key)
    S-->>A: OK
    B->>S: INSERT(key)
    S-->>B: OK or overwrite
    Note over A,B: If app logic relies on EXISTS, both ACCEPT
~~~

This bug occurs even when each individual `EXISTS` or `SET` executes very fast. Speed does not enforce logical ordering. Running multiple threads in a process, multiple JVMs, multiple pods, or multiple regions simply makes the race window easier to hit.

### 3.1. Insufficient pseudo-solutions

| Commonly misused approach | Why is it still broken? |
| --- | --- |
| `Thread.sleep(5)` before insert | Adds latency, **not** atomicity. |
| `synchronized` inside each verifier | Locks only threads in the same JVM; other replicas do not share the lock. |
| Redis `GET` then `SET` | Two clients can both read "missing" and both write. |
| Redis `SETNX` then `EXPIRE` as two commands | Can leave a TTL-less key if the process dies between commands. |
| SQL `SELECT` then `INSERT` without unique constraint | Concurrent transactions race and both insert if the DB lacks enforcement. |
| Wrapping `exists`/`save` in `@Transactional` | An annotation alone does not automatically guarantee uniqueness or isolation across all races. |
| Per-pod LRU cache | Pods have different views; early eviction also reopens replay. |
| Request rate limiting | Reduces volume, yet cannot ensure each nonce is used at most once. |

### 3.2. Invariant to verify

For a nonce namespace `K` still within its retention window:

\[
\operatorname{successfulClaims}(K)\leq 1
\]

When multiple requests contend, **at most one** may pass the replay gate, regardless of scheduler order, pod, or network timing. For a valid initial request and healthy store, **one** claim should succeed; when the store errors, **zero** requests may succeed due to fail-closed handling.

## 4. True atomic check and insert

Replace the two read/write commands with **one conditional operation**:

~~~text
claimIfAbsent(key, expiresAt):
    if key DOES NOT EXIST at the decision point:
        write key + expiration
        return CREATED
    else:
        return ALREADY_EXISTS
~~~

The store must decide "does the key exist?" and "write key/expiration" **as an indivisible unit where two callers cannot both win** within the promised consistency scope.

### 4.1. Linearization point

A **linearization point** is the logical instant at which an atomic operation appears to take effect. Two concurrent operations may overlap in wall time, yet their outcomes must match a sequential order in which **only the first claim** creates the key.

~~~mermaid
sequenceDiagram
    participant A as Verifier A
    participant B as Verifier B
    participant S as Authoritative store
    par
        A->>S: CLAIM_IF_ABSENT(K, expiry)
    and
        B->>S: CLAIM_IF_ABSENT(K, expiry)
    end
    S-->>A: e.g. CREATED
    S-->>B: ALREADY_EXISTS
    Note over S: Atomic decision point imposes a logical order
    Note over A,B: A/B outcome can flip; at most one wins
~~~

Locking the entire store is unnecessary. Databases and key-value stores can process **different keys** concurrently; the requirement is that the same `K` is serialized at **one authoritative source** with concurrency control enforcing uniqueness.

### 4.2. Distinguishing atomicity from durability

**Atomicity:** Two concurrent requests hitting the same consistent store cannot both claim the same unexpired nonce.

**Durability:** After the store returns CREATED, the recorded nonce must **not vanish** due to failures per replay-protection requirements. An operation can be atomic on a Redis primary, yet a failover losing just-acknowledged writes leaves the nonce **absent** on the new primary.

**Global consistency:** If two regions independently claim on unsynchronized stores, both may see the key missing. To protect an endpoint accepting traffic in both regions, coordinate consistently or route/shard so **one nonce namespace is decided by one authority**, backed by partition/failover analysis.

### 4.3. Claim outcomes must have three states

~~~text
CREATED        -> Fresh nonce, proceed to next policy check
ALREADY_EXISTS -> Replay or used nonce, REJECT
ERROR/UNKNOWN  -> Cannot prove nonce is fresh, FAIL CLOSED
~~~

**Timeout is not a MISS.** A request may already have written the nonce to the store before the response was lost. If the verifier treats timeouts as "unused" and allows processing, the replay guard is bypassed; if the client re-sends the same nonce, it may get ALREADY_EXISTS. This is an **ambiguous commit**, requiring proper retry/idempotency handling rather than admitting unclaimed requests.

## 5. Nonce storage namespace: must remain stable across key rotation

Default choice in this lesson:

~~~text
nonceKey = encodeTuple(audience, authenticatedClientId, nonce)
~~~

Example:

~~~text
audience = jobs-api
clientId = partner-42
nonce    = 00112233445566778899aabbccddeeff
~~~

**Audience** is the API's scope/trust domain, **client ID** is the authenticated identity post-HMAC, and **nonce** is the per-request random value. If a client holds multiple active keys during rotation, the replay guard should still apply to the **same identity/audience**, regardless of which key was used.

| Namespace design | Assessment |
| --- | --- |
| `(audience, clientId, nonce)` | Clean choice per client/audience; does not reset when rotating keys. |
| `(audience, clientId, keyId, nonce)` | May allow the same nonce to be claimed again across old/new keys unless blocked separately. |
| System-wide `(nonce)` | Prone to cross-client conflicts; usable if global uniqueness is explicitly required, at higher state-sharing cost. |
| `(clientId, nonce)` | Viable if audiences need not be separated; verify trust domains. |
| `(IP, nonce)` | Untrustworthy as identity: clients share NAT IPs, proxies/IPv6 rotate. |
| `(signature, nonce)` | Altering signature/canonical while reusing nonce creates a different storage key; defeats uniqueness. |

Never trust `clientId` before HMAC: an attacker can supply any identifier. Use it only for **bounded key lookup**, treating it as identity for claiming only after HMAC and key policy pass.

**Tuple encoding must be unambiguous.** If components can contain `:`, concatenating `audience + ":" + client + ":" + nonce` can collide across distinct tuples. Validate component alphabets, use **length-prefixing**, or serialize canonically in binary and hash to a fixed-size storage key.

### 5.1. Choosing sufficient nonce entropy and signing it in canonical form

Client generating a 16-byte nonce:

~~~java
byte[] bytes = new byte[16];
new java.security.SecureRandom().nextBytes(bytes);
String nonce = java.util.HexFormat.of().formatHex(bytes);
// 32 chars [0-9a-f]; entropy comes from 16 random bytes, not hex formatting.
~~~

Timestamps **do not replace nonces**: thousands of requests can share the same one-second timestamp. Likewise, never use `Math.random()` or unsynchronized per-replica local counters. Nonces must be **HMAC-signed**; if a nonce can be altered while keeping the MAC valid, attackers can swap nonces on replayed requests.

## 6. TTL and freshness: claims must outlive replay eligibility

The example contract defines:

~~~text
pastWindowSeconds P = 300
futureToleranceSeconds F = 60
safetyMarginSeconds M = 10

fresh(ts, now) = now - P <= ts <= now + F
~~~

`ts` is **signed epoch seconds**, `now` is server epoch seconds at the trust boundary; both inequalities are **inclusive**. A request can still be accepted:

~~~text
Earliest: now = ts - F
Latest:   now = ts + P

Fresh range: [ts - F, ts + P]
Length: P + F = 360 seconds
~~~

Suppose a client signs a timestamp **60 seconds in the future** relative to the server receiving the first attempt. If the nonce store sets a TTL of only 300 seconds from initial claim, the nonce expires while the request **remains fresh for 60 more seconds**. A replay then can be claimed again.

### 6.1. Two valid expiration strategies

**Option A — absolute expiration from HMAC-verified signed timestamp:**

~~~text
expiresAt >= signedTimestamp + P + M
~~~

For a request with `ts = now + 60`, the nonce is kept until at least `now + 370`; freshness lasts only until `now + 360`. Safety margin covers rounding, assumed clock skew, and verifier/store offsets.

**Option B — conservative fixed TTL computed at claim time:**

~~~text
TTL = P + F + M = 370 seconds
~~~

A fixed TTL of **370 seconds from claim** retains late-arriving requests slightly longer than necessary, yet avoids premature-deletion replay gaps under controlled clocks.

| Instant for `ts = 1795831260` | Fresh per `P=300,F=60`? | Must nonce persist? |
| --- | --- | --- |
| `now = 1795831199` (ts-61) | No | Do not claim. |
| `now = 1795831200` (ts-60) | **Yes**, window start | Initial claim and start retaining. |
| `now = 1795831500` (ts+240) | **Yes** | **Must persist**. |
| `now = 1795831560` (ts+300) | **Yes**, final bound | **Must persist**. |
| `now = 1795831561` (ts+301) | No | Eligible for cleanup after safety margin. |

### 6.2. Do not let TTL break atomicity

A claim may be atomic on `INSERT`, yet if the key is **evicted before `expiresAt`** due to memory exhaustion, the same nonce can be claimed again. Other breakage modes include premature SQL cleanup, Redis failovers losing writes, backward server clock jumps, or confusing milliseconds with seconds in TTLs.

Never run a separate `EXPIRE` after `SETNX`. Expiration must be established **in the same claim operation** or within an explicitly constrained transaction. If storage cannot honor retention, the verifier **must not silently disable nonce protection**.

### 6.3. What if a client reuses a nonce after expiration?

Nonce store policy primarily guarantees **no replays while prior signed requests can remain fresh**. Once retention expires, if a client intentionally signs a **new** request with a new timestamp and **reuses an old nonce**, the store may have deleted the key and accept it under this mechanism; the client still **violates the rule to generate a fresh random nonce per request**. If business rules demand longer uniqueness, use a different retention/sequence policy or durable idempotency; never promise a finite TTL proves a nonce never appeared across all history.

## 7. Redis: `SET NX PX` instead of `GET` then `SET`

When using Redis as the authoritative nonce store within a suitable consistency domain:

~~~redis
SET hmac:nonce:<scope-hash> 1 NX PX 370000
~~~

`<scope-hash>` is a placeholder for an unambiguously encoded, stably hashed/serialized key from `(audience, authenticatedClientId, nonce)`.

| Part | Effect |
| --- | --- |
| `SET ...` | Records "nonce claimed" marker. |
| `NX` | Writes only if key **does not exist yet**. |
| `PX 370000` | Sets **370,000-millisecond** (370s) TTL atomically. |
| Result `OK` | Nonce claimed successfully: CREATED. |
| Result nil/null | Key already exists: ALREADY_EXISTS, reject. |
| Timeout/network error | Unknown status: ERROR/UNKNOWN, **do not pass**. |

This duration illustrates `P=300,F=60,M=10`. For other APIs, recompute from contract; never copy a magic constant blindly.

### 7.1. Where are the limits of atomicity?

`SET NX PX` solves **races across requests on the same Redis primary** while the primary is healthy. It **does not automatically guarantee**:

- Acknowledged writes always survive failover; async replication can lose unreplicated writes.
- Two independent Redis clusters in two regions cannot both accept the same nonce before syncing.
- Nonces will never be evicted early by memory policies.
- Timeouts can be cleanly resolved as "created" vs. "not created."

Features like persistence, AOF, replication, `WAIT`, or `WAITAOF` (where supported) improve operational guarantees, yet **never automatically imply linearizability and durable exactly-once across every failure mode**. Verify the consistency model your store actually delivers against your threat model.

### 7.2. Failure modes worth testing in Redis integration tests

1. 100 concurrent requests with the same nonce hitting the same authoritative primary: **one** CREATED, the rest ALREADY_EXISTS.
2. Primary crashes **right after ACK** before replication/durability completes: check whether the new primary lost the nonce.
3. Redis memory pressure: are unexpired nonces evicted; does the store fail closed when out of capacity?
4. Claim timeout after command may have executed: verifier **does not accept**; clients are instructed to retry with fresh nonces and idempotency as needed.
5. Wrong TTL units `PX 370` instead of `PX 370000`: test replay after a few seconds to catch unit bugs.

## 8. SQL: unique constraint as the atomic decision point

With PostgreSQL or an RDBMS offering reliable uniqueness constraints, a minimal schema:

~~~sql
CREATE TABLE hmac_nonce_claims (
    audience    text NOT NULL,
    client_id   text NOT NULL,
    nonce_hex   char(32) NOT NULL,
    expires_at  timestamptz NOT NULL,
    PRIMARY KEY (audience, client_id, nonce_hex)
);
~~~

After HMAC/freshness pass, execute:

~~~sql
INSERT INTO hmac_nonce_claims (
    audience, client_id, nonce_hex, expires_at
) VALUES ($1, $2, $3, $4)
ON CONFLICT (audience, client_id, nonce_hex) DO NOTHING
RETURNING nonce_hex;
~~~

Returned rows distinguish outcomes:

- **One row:** fresh nonce created in transaction; proceed only once **commit succeeds**.
- **Zero rows:** nonce already exists; reject replay.
- **Transaction/indeterminate commit error:** fail closed or reconcile per defined protection protocol.

**Never `SELECT` before `INSERT`** to make the decision. The unique constraint arbitrates when two transactions race on the same primary key. Transaction states and commit timing must be strictly handled, especially when downstream side effects live outside the same database.

### 8.1. SQL cleanup and expired nonces

If an old row lingers past `expires_at`, a new `INSERT` conflicts and gets rejected. That is **fail-safe for security**, though it can affect availability in the rare event of nonce reuse. Cleanup jobs must delete rows **only after** the safe retention deadline; never delete at `created_at + 300s` if future timestamps allow freshness for 360 seconds total.

If implementing `DELETE expired + INSERT` or an UPSERT to "recycle keys" in one transaction, you must prove zero races with other requests, timeouts, timestamps, rollbacks, and clock authority. For this lesson's goals, **unique `INSERT` plus separate post-expiry cleanup** is easier to reason about.

### 8.2. Atomic claim does not mean exactly-once business transactions

Event sequence:

~~~text
1. Claim nonce COMMIT
2. Backend executes transfer/job
3. Backend fails before returning response
4. Client retries same nonce -> REJECT replay
~~~

Business effects may or may not have run. **The nonce store is not an idempotency result log**. For side effects, you need a **signed idempotency key**, durable result state, and proper transactions/outbox/unique constraints. Conversely, letting retries use fresh nonces without idempotency can duplicate side effects even if every nonce is claimed exactly once.

## 9. Java 17: demonstrating atomic check and insert + HMAC verification

The Java 17 snippet below uses `ConcurrentHashMap.compute` for a **single-JVM simulated nonce store**. It intentionally validates full **HMAC-SHA256**, timestamp, and nonce format before claiming. Tests also cover **multi-thread contention on the same nonce**, replay across key rotation, nonce expiry, and tampering.

**Do not deploy this store to multi-replica production:** `ConcurrentHashMap` synchronizes only threads within **one process** and lacks durability, replication, or periodic cleanup. In real deployments, replace `NonceClaims` with Redis/SQL providing consistent semantics, TTL, and ambiguous-failure handling.

### 9.1. Signing contract used in the code

~~~text
HMAC-ATOMIC-CLAIM-V1
POST
/v1/jobs/42/execute
audience:jobs-api
x-client-id:partner-42
x-key-id:<old-or-new-key-id>
x-timestamp:<unix-epoch-seconds>
x-nonce:<32-lowercase-hex>
content-type:application/json
x-content-sha256:<64-lowercase-hex>
~~~

Lines are joined with **LF (0x0A)**, no trailing LF, UTF-8 encoded. `X-Signature` carries the full **32-byte** HMAC-SHA256 tag in standard Base64 with one trailing `=` (**44 characters**). The server enforces singleton signed headers at ingress; these details are not a universal HMAC RFC, but an **example contract followed by both signer and verifier**.

### 9.2. Complete program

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
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class AtomicCheckInsertExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String METHOD = "POST";
    private static final String TARGET = "/v1/jobs/42/execute";
    private static final String AUDIENCE = "jobs-api";
    private static final String CLIENT = "partner-42";
    private static final String OLD_KEY = "key-2026-11";
    private static final String NEW_KEY = "key-2026-12";
    private static final String CONTENT_TYPE = "application/json";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;
    private static final long MARGIN = 10L;

    record Request(
        String method, String target, String clientId, String keyId,
        String timestamp, String nonce, String contentType,
        String bodyHash, String signature, byte[] body
    ) {}

    record Key(
        String clientId, String keyId, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}

    interface NonceClaims {
        boolean claim(String audience, String clientId, String nonce,
            long nowEpochSeconds, long expiresEpochSeconds);
    }

    // Test-only: single JVM, no durability, no cleanup, no network.
    static final class InMemoryNonceClaims implements NonceClaims {
        private final ConcurrentHashMap<String, Long> expires =
            new ConcurrentHashMap<>();

        @Override
        public boolean claim(String audience, String clientId, String nonce,
                long nowEpochSeconds, long expiresEpochSeconds) {
            if (expiresEpochSeconds <= nowEpochSeconds) {
                return false;
            }
            // Length-prefix avoids tuple ambiguity when IDs contain delimiters.
            String k = audience.length() + ":" + audience
                + clientId.length() + ":" + clientId
                + nonce.length() + ":" + nonce;
            AtomicBoolean created = new AtomicBoolean(false);
            expires.compute(k, (key, previousExpiry) -> {
                if (previousExpiry != null &&
                    previousExpiry > nowEpochSeconds) {
                    return previousExpiry;
                }
                created.set(true);
                return expiresEpochSeconds;
            });
            return created.get();
        }
    }

    static byte[] randomSecret() {
        byte[] key = new byte[32];
        RNG.nextBytes(key);
        return key;
    }

    static String randomNonce() {
        byte[] nonceBytes = new byte[16];
        RNG.nextBytes(nonceBytes);
        return HexFormat.of().formatHex(nonceBytes);
    }

    static String sha256(byte[] bytes) throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    static byte[] hmac(byte[] key, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static String canonical(String method, String target,
            String clientId, String keyId, String timestamp,
            String nonce, String contentType, String bodyHash) {
        if (!METHOD.equals(method) || !TARGET.equals(target) ||
            !CLIENT.equals(clientId) ||
            !(OLD_KEY.equals(keyId) || NEW_KEY.equals(keyId)) ||
            !CONTENT_TYPE.equals(contentType) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null || !nonce.matches("[0-9a-f]{32}") ||
            bodyHash == null || !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        return String.join("\n",
            "HMAC-ATOMIC-CLAIM-V1",
            method, target,
            "audience:" + AUDIENCE,
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + contentType,
            "x-content-sha256:" + bodyHash);
    }

    static byte[] decodeSignature(String text) {
        // Full HMAC-SHA256 32B -> standard padded Base64, 44 ASCII chars.
        if (text == null || !text.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] result = Base64.getDecoder().decode(text);
            if (result.length != 32 ||
                !Base64.getEncoder().encodeToString(result)
                    .equals(text)) {
                return null; // Reject non-canonical Base64.
            }
            return result;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    static Long timestamp(String text) {
        if (text == null || !text.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean fresh(long signed, long serverNow) {
        try {
            long oldest = Math.subtractExact(serverNow, PAST);
            long newest = Math.addExact(serverNow, FUTURE);
            return signed >= oldest && signed <= newest;
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static Request sign(byte[] secret, String keyId,
            String nonce, Clock clock)
            throws GeneralSecurityException {
        byte[] body = "{\"force\":false}"
            .getBytes(StandardCharsets.UTF_8);
        String ts = Long.toString(clock.instant().getEpochSecond());
        String digest = sha256(body);
        String text = canonical(METHOD, TARGET, CLIENT,
            keyId, ts, nonce, CONTENT_TYPE, digest);
        String signature = Base64.getEncoder().encodeToString(
            hmac(secret, text));
        return new Request(METHOD, TARGET, CLIENT, keyId,
            ts, nonce, CONTENT_TYPE, digest, signature, body);
    }

    static boolean verifyAndClaim(Request r, Map<String, Key> keyring,
            Clock serverClock, NonceClaims claims)
            throws GeneralSecurityException {
        if (r == null || r.body() == null || r.body().length > 65536) {
            return false;
        }
        byte[] supplied = decodeSignature(r.signature());
        Long ts = timestamp(r.timestamp());
        if (supplied == null || ts == null) {
            return false;
        }
        Instant serverNow = serverClock.instant();
        long now = serverNow.getEpochSecond();
        if (!fresh(ts, now)) {
            return false;
        }

        final String message;
        try {
            String actualDigest = sha256(r.body());
            if (!actualDigest.equals(r.bodyHash())) {
                return false;
            }
            message = canonical(r.method(), r.target(), r.clientId(),
                r.keyId(), r.timestamp(), r.nonce(),
                r.contentType(), actualDigest);
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        // Client ID/key ID are lookup hints until HMAC succeeds.
        Key key = keyring.get(r.clientId() + ":" + r.keyId());
        if (key == null || key.revoked() ||
            !r.clientId().equals(key.clientId()) ||
            !r.keyId().equals(key.keyId()) ||
            key.secret() == null || key.secret().length < 32 ||
            key.activeFrom() == null || key.expiresAt() == null ||
            serverNow.isBefore(key.activeFrom()) ||
            !serverNow.isBefore(key.expiresAt())) {
            return false;
        }
        byte[] expected = hmac(key.secret(), message);
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, supplied)) {
            return false;
        }

        // Only when HMAC is valid: compute expiration and claim.
        final long expiry;
        try {
            expiry = Math.addExact(ts,
                Math.addExact(PAST, MARGIN));
        } catch (ArithmeticException overflow) {
            return false;
        }
        return claims.claim(AUDIENCE, r.clientId(), r.nonce(), now, expiry);
    }

    static Request alterBody(Request r, byte[] body) {
        return new Request(r.method(), r.target(), r.clientId(),
            r.keyId(), r.timestamp(), r.nonce(), r.contentType(),
            r.bodyHash(), r.signature(), body);
    }

    static void require(boolean result, String label) {
        if (!result) {
            throw new AssertionError(label);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] secret = new byte[20];
        Arrays.fill(secret, (byte) 0x0b);
        String actual = HexFormat.of().formatHex(
            hmac(secret, "Hi There"));
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        require(expected.equals(actual), "RFC 4231 HMAC test");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        byte[] oldSecret = randomSecret();
        byte[] newSecret = randomSecret();
        Instant activeFrom = Instant.parse("2026-01-01T00:00:00Z");
        Instant activeUntil = Instant.parse("2027-01-01T00:00:00Z");
        Map<String, Key> keyring = Map.of(
            CLIENT + ":" + OLD_KEY,
            new Key(CLIENT, OLD_KEY, oldSecret,
                activeFrom, activeUntil, false),
            CLIENT + ":" + NEW_KEY,
            new Key(CLIENT, NEW_KEY, newSecret,
                activeFrom, activeUntil, false)
        );
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC);
        Request r = sign(oldSecret, OLD_KEY, randomNonce(), fixed);

        // Do not send over network: illustrates HTTP client construction only.
        HttpRequest http = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("Content-Type", r.contentType())
            .header("X-Client-Id", r.clientId())
            .header("X-Key-Id", r.keyId())
            .header("X-Timestamp", r.timestamp())
            .header("X-Nonce", r.nonce())
            .header("X-Content-SHA256", r.bodyHash())
            .header("X-Signature", r.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(r.body()))
            .build();
        require(METHOD.equals(http.method()), "Client HTTP method");

        // Single store: first accepted, replay with same nonce rejected.
        InMemoryNonceClaims store = new InMemoryNonceClaims();
        require(verifyAndClaim(r, keyring, fixed, store),
            "First claim must succeed");
        require(!verifyAndClaim(r, keyring, fixed, store),
            "Second claim must reject replay");

        // Fresh timestamp and tag still cannot reuse retained nonce.
        Clock nextSecond = Clock.offset(
            fixed, Duration.ofSeconds(1));
        Request sameNonceNewTime = sign(oldSecret, OLD_KEY,
            r.nonce(), nextSecond);
        require(!verifyAndClaim(
            sameNonceNewTime, keyring, nextSecond, store),
            "Changing timestamp must not reset claimed nonce");

        // Key rotation keeps the same audience/client/nonce namespace.
        Request sameNonceNewKey = sign(newSecret, NEW_KEY,
            r.nonce(), fixed);
        require(!verifyAndClaim(
            sameNonceNewKey, keyring, fixed, store),
            "Changing key ID must not reset nonce history");

        // Do not claim if body was altered (real request may still be tried).
        InMemoryNonceClaims tamperStore = new InMemoryNonceClaims();
        byte[] tamperedBody = r.body().clone();
        tamperedBody[0] ^= 1;
        require(!verifyAndClaim(
            alterBody(r, tamperedBody), keyring, fixed, tamperStore),
            "Tampered HMAC must fail");
        require(verifyAndClaim(r, keyring, fixed, tamperStore),
            "Invalid MAC must not burn nonce");

        // Valid tags/timestamps, 12 concurrent requests with same nonce:
        // ONLY ONE may pass the gate of the same store.
        InMemoryNonceClaims contested = new InMemoryNonceClaims();
        ExecutorService pool = Executors.newFixedThreadPool(12);
        CountDownLatch ready = new CountDownLatch(12);
        CountDownLatch release = new CountDownLatch(1);
        List<Future<Boolean>> answers = new ArrayList<>();
        try {
            for (int i = 0; i < 12; i++) {
                answers.add(pool.submit((Callable<Boolean>) () -> {
                    ready.countDown();
                    release.await();
                    return verifyAndClaim(r, keyring, fixed, contested);
                }));
            }
            ready.await();
            release.countDown();
            int successes = 0;
            for (Future<Boolean> answer : answers) {
                if (answer.get()) {
                    successes++;
                }
            }
            require(successes == 1,
                "Exactly one of 12 concurrent claims must succeed");
        } finally {
            release.countDown();
            pool.shutdownNow();
        }

        // Freshness boundaries: -300/+60 accepted, -301/+61 rejected.
        for (long delta : new long[] {-300L, +60L}) {
            Request boundary = sign(oldSecret, OLD_KEY, randomNonce(),
                Clock.offset(fixed, Duration.ofSeconds(delta)));
            require(verifyAndClaim(boundary, keyring, fixed,
                new InMemoryNonceClaims()), "Fresh boundary " + delta);
        }
        for (long delta : new long[] {-301L, +61L}) {
            Request outside = sign(oldSecret, OLD_KEY, randomNonce(),
                Clock.offset(fixed, Duration.ofSeconds(delta)));
            require(!verifyAndClaim(outside, keyring, fixed,
                new InMemoryNonceClaims()), "Reject offset " + delta);
        }

        // Request ts=now+60 stays fresh at now+360 (P+F).
        Request future = sign(oldSecret, OLD_KEY, randomNonce(),
            Clock.offset(fixed, Duration.ofSeconds(60)));
        Clock atLastFresh = Clock.offset(fixed,
            Duration.ofSeconds(360));
        require(verifyAndClaim(future, keyring, atLastFresh,
            new InMemoryNonceClaims()), "Future+60 at now+360");
        require(!verifyAndClaim(future, keyring,
            Clock.offset(fixed, Duration.ofSeconds(361)),
            new InMemoryNonceClaims()), "Reject after freshness");

        // Store outage: never default to claim success.
        NonceClaims failing = (aud, client, nonce, now, expiry) -> {
            throw new IllegalStateException("Store unavailable");
        };
        boolean failClosed = false;
        try {
            verifyAndClaim(r, keyring, fixed, failing);
        } catch (IllegalStateException outage) {
            failClosed = true; // HTTP boundary should reject/503.
        }
        require(failClosed, "Store errors must not be treated as success");
        System.out.println(
            "PASS: atomic claims, concurrent race, HMAC, freshness");
    }
}
~~~

### 9.3. Where does `ConcurrentHashMap.compute`'s atomicity live?

In the demo:

~~~java
expires.compute(k, (key, previousExpiry) -> {
    if (previousExpiry != null && previousExpiry > nowEpochSeconds) {
        return previousExpiry;  // Replay still within retention.
    }
    created.set(true);
    return expiresEpochSeconds;
});
~~~

A `compute` call executes an **atomic read-and-update for the same key** under `ConcurrentHashMap` semantics. Each invocation uses its own `AtomicBoolean` to return the result out of the callback; **it is not `AtomicBoolean` that creates atomicity across requests**. Never put I/O, HTTP calls, or external side effects inside a `compute` callback.

Yet if the store is replaced by **12 JVMs**, each holding its own `ConcurrentHashMap`, the same nonce can be accepted **12 times**. Production must therefore rely on **shared storage with conditional writes and an appropriate failover model**.

### 9.4. Intentional weaknesses of the illustrative code

- `InMemoryNonceClaims` has no background cleanup and no persistence; the map grows indefinitely and loses everything on JVM restart.
- It treats expired timestamps as claimable again relative to request `nowEpochSeconds`. Real cross-JVM clocks must be monitored; production stores need explicit contracts for time authority and TTL.
- `Request` is just a test record; real servers must parse HTTP, reject duplicate security headers, request smuggling, CRLF injection, oversized bodies, and URI ambiguity **before verification**.
- The sample chooses key IDs from a two-key map; production needs a key manager, audience, route scope, client/tenant status, and algorithm policy.
- The program creates no business side effects, real authorization, or idempotency DB; those steps **must be added** for an actual `execute` endpoint.
- If the store times out after a committed claim, the verifier cannot assume success; production enforces fail-closed + fresh retries/idempotency.

## 10. Failover, multi-region, and request retries

### 10.1. Failure matrix

| Failure | Is atomicity still enough? | Required behavior |
| --- | --- | --- |
| 20 concurrent requests hitting one healthy primary | Yes, if store supports conditional writes | At most one CREATED. |
| Redis `GET` then `SET` | **No** | Switch to `SET NX PX`. |
| Redis primary ACKs then fails over losing the write | Does not guarantee durable replay history | Assess replication/durability config; fail closed when uncertain. |
| Cache evicts nonces early | Nonce reverts to missing | Prohibit pre-TTL eviction, handle out-of-memory safely. |
| SQL INSERT not yet committed when backend runs | Claim result can roll back | Execute only post-commit, or equivalent transaction guarantee. |
| Timeout after store may have written | **Ambiguous commit** | Never convert error into CREATED; retry per policy. |
| Regions A and B use independent stores | Both regions can yield CREATED concurrently | Coordinate namespaces via one authoritative store/shard. |
| Node clock jumps backward | Old timestamps may look fresh again post-cleanup | Clock monitoring, fail closed when assumptions break. |
| Backend and gateway both claim one request | Second claim always sees existing entry | Designate **one authoritative claim point**. |
| Gateway checks MAC yet backend allows direct calls | Bypasses claim/authorization | Block direct access, authenticate internal hops. |

### 10.2. Retry with the same nonce or a fresh nonce?

Once a request has been claimed, **re-sending the same nonce must be rejected**: that is replay protection itself. If a client fails to receive a response and wants to retry the business action, the client must follow the contract:

1. Use a fixed **idempotency key** for the same business intent, **within the signed scope**.
2. Generate a **fresh nonce**, update timestamp and body/signature if needed, and re-sign the request.
3. The backend checks idempotency state **atomically**, returning the prior result or ensuring side effects do not repeat.

**Never** instruct clients to retry the same nonce until the store returns CREATED; doing so undermines the guard. For payments or job execution, provide a status-check mechanism to avoid "claimed yet unknown whether side effect ran."

### 10.3. Does a claim followed by authorization failure consume the nonce?

A common design claims nonces **after HMAC and before authorization**, so a valid-HMAC request **lacking permissions** still consumes the nonce. This blocks replays of cryptographically authenticated requests, though it impacts retries if permissions change. Document this in the contract and avoid asking clients to reuse nonces; clients can sign a new request, while authorization always evaluates at execution time.

If a system checks authorization before claiming, it must prove zero side effects/races occur and that authenticated requests cannot replay past business logic; this choice must be designed intentionally, not created by moving code arbitrarily.

## 11. Authentication, authorization, and canonical requests at the trust boundary

An atomic claim **cannot fix a canonical request missing security-critical data**. For instance, a client signs `POST /v1/jobs/42/execute` yet post-verification the gateway allows `X-HTTP-Method-Override: DELETE`, making the backend change the effective method. Both HMAC and nonce can pass while the **executed action differs from the signed action**.

Verifiers must:

- Construct canonical bytes from the **actual received method, raw URI/query, signed headers, and body bytes**; lock ordering, UTF-8/LF, encoding, and body digest.
- Reject duplicate `X-Nonce`, `X-Timestamp`, `X-Signature`, `X-Key-Id`, and routing/representation headers at trusted ingress.
- Sign timestamp and nonce; check signed timestamp against a **server clock** with **exact format/units**.
- Select the shared secret via declared client ID/key ID, yet recognize identity **only after HMAC tag matches** and key status, audience/route pass.
- Claim the nonce atomically in a consistent namespace with adequate TTL and healthy store.
- Enforce **authorization** on trusted identity, tenant, action, scope, and resource, alongside idempotency for side effects.

Especially when a proxy/gateway verifies HMAC and a backend executes business logic, enforce an **authenticated internal channel**, prevent direct backend calls, strip external `X-Verified` or `X-User` headers, and pass **the exact signed request semantics**.

## 12. Atomic check-and-insert test matrix

For each test, use a valid signer and a fresh nonce store except in replay/race cases; store failover and SQL/Redis tests require **real integration tests**, not solely `ConcurrentHashMap` tests.

| Case | Setup/action | Expectation |
| --- | --- | --- |
| First claim | Valid HMAC, fresh timestamp, unused nonce | **CREATED**, may proceed to authz. |
| Sequential replay | Re-send same request and nonce | **ALREADY_EXISTS**, reject. |
| 12-thread race | Same nonce, single store instance | **Exactly one** CREATED when store is healthy. |
| 12-JVM race | Same nonce across processes | **At most one** CREATED on authoritative shared store. |
| `GET` + `SET` | Let two requests both read MISS | Proves race; do not use this pattern. |
| Redis `SET NX PX` | Concurrent claims on consistent primary | One `OK`, rest nil/null. |
| SQL unique INSERT | Two transactions inserting same primary key | One commit succeeds, other conflicts/0 rows. |
| Duplicate security header | Two `X-Nonce` headers differing in case | Reject at ingress. |
| Low-entropy nonce | Timestamp used as nonce | Client design flaw; require CSPRNG. |
| Malformed nonce | Contains space, colon, or Unicode | Reject before building storage key. |
| Invalid HMAC | Keep valid nonce yet alter signature/body | Reject, **do not claim nonce**. |
| On-wire nonce tampering | Keep old HMAC, swap nonce | HMAC FAILS, no claim. |
| Expired signed timestamp | `ts=now-301` with `P=300` | Reject freshness, no claim. |
| Boundary future signed timestamp | `ts=now+60` | May claim, retention must cover it. |
| 300s nonce TTL from early claim | Replay while request still fresh at 350s | Test exposes premature deletion gap. |
| 370s nonce TTL | `P=300,F=60,M=10` | Does not vanish before freshness deadline. |
| Cache eviction | Nonce evicted prior to expiry | Config fails replay protection. |
| Redis failover write loss | Primary ACKed yet new primary lacks nonce | Exposes durability gap; adjust design. |
| Store timeout | Indeterminate whether claimed | **Fail closed**, never treat timeout as MISS. |
| Multi-region active-active | Two independent stores receive same nonce | Exposes double-claim; needs global consistency/routing. |
| Same nonce across key rotation | Old key claimed, new key re-signs same nonce | **Reject** within same client/audience retention. |
| Different client | Same nonce, two valid identities | Independently claimable if scoped per client. |
| Different audience | Same nonce, two independent services | Independently claimable if contract separates audiences. |
| Gateway + backend double claim | Same request claimed at both tiers | Flawed design; designate one claim owner. |
| Revoked key | Valid HMAC yet key inactive | Reject before claim. |
| Fresh-nonce retry, old business ID | HMAC and nonce may be valid | **Idempotency** prevents duplicate side effects. |
| Valid authn, missing permission | HMAC and nonce PASS | **Authorization DENIES**; no business execution. |

### Self-assessment questions

1. Why can two separate `EXISTS` and `INSERT` commands not prove a nonce is claimed only once?
2. What does the atomic claim's linearization point mean when 12 requests arrive simultaneously?
3. Why is `synchronized` inside each JVM insufficient across different pods?
4. What is the difference between an atomic Redis command on a primary and **durability** of nonces across failover?
5. With `P=300,F=60`, why does a nonce need TTL at least `P+F+margin` if using relative TTL from earliest claim?
6. Why can namespace `(clientId,keyId,nonce)` allow the same nonce to be accepted again when the client rotates keys?
7. If the store times out after receiving a claim, may you treat the timeout as a fresh nonce and accept the request?
8. Does an atomic nonce claim replace idempotency keys and authorization? Why or why not?

## 13. Pre-deployment checklist

- [ ] Nonce is a high-entropy random string (e.g., 128-bit) with strict formatting and is **HMAC-signed**.
- [ ] Timestamp and nonce reside in canonical form alongside method, raw URI/query, signed headers, and body digest; actual inputs are not interpreted differently by proxies/backends.
- [ ] Full HMAC tag is decoded and compared safely; freshness is checked against a trusted server clock **before claiming**.
- [ ] Claim only **after valid HMAC**, preventing forged requests from burning someone else's nonce.
- [ ] Explicit storage namespace **(audience, authenticatedClientId, nonce)** with unambiguous tuple encoding; account for key rotation when choosing scope.
- [ ] Never use read-then-write, local locks, or separate `GET` + `SET` to decide acceptance.
- [ ] Use **atomic conditional writes** at an authoritative store: Redis `SET NX PX`, SQL unique `INSERT`, or an alternative with equivalent semantics.
- [ ] Handle all three outcomes CREATED, ALREADY_EXISTS, ERROR/UNKNOWN; **timeouts and outages fail closed**.
- [ ] TTL guarantees retaining nonces past `signedTs+P` with margin, or relative TTL `P+F+margin` fitting clock assumptions.
- [ ] Never evict/clean up nonces while signed requests remain fresh; monitor clock drift, memory pressure, and TTL units.
- [ ] Evaluate transaction commits, replication durability, failover, sharding, and multi-region consistency; primary atomicity **does not automatically grant durable exactly-once**.
- [ ] Designate **one authoritative trust boundary/claim point** between gateway and backend; block direct bypasses and spoofed identity headers.
- [ ] Separate nonce replay guards from **business idempotency**; use signed idempotency keys for side-effecting actions and persist outcome states.
- [ ] After authentication + replay guard, verify authorization per client, tenant, action, resource, and scope.
- [ ] Maintain real race tests across multiple replicas, Redis/SQL, outages/ambiguous commits, future bounds, key rotation, proxy rewrites, and denied authz.

**Conclusion:** **Atomic check and insert** is the core operation turning a nonce from a random value into real replay protection. Only a single **atomic conditional claim-if-absent** call, sufficient TTL, authoritative storage, and fail-closed error handling prevent two concurrent requests with the same nonce from proceeding. Yet replay protection still depends on accurate HMAC/canonical requests, fresh timestamps, key policy, trustworthy proxies/gateways, and **authorization + idempotency** checks for side effects.
