# Nonce Store: Atomically Storing and Claiming Nonces Against Replay for HMAC HTTP Requests

A **nonce store** is the component that records nonces used in HTTP requests that **successfully authenticated via HMAC**. When a client resends a recorded nonce while the original request remains valid, the system must reject the subsequent attempt—even when the **HMAC signature is completely valid**, the timestamp is still fresh, and not a single byte of the request changed. This provides the **replay attack** defense that HMAC or timestamps alone do not deliver.

The **Nonce store** lesson belongs to the **Nonce** chapter, module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. The module teaches HTTP request authentication using a **shared secret** and a **canonical request** binding method, URI, and headers/body; verifying HMAC, preventing replay with timestamps/nonces, key rotation, proxy/gateway testing, and separating **authentication** from **authorization**. This lesson focuses on **nonce storage models, atomic claiming, TTL/expiration, multi-replica distribution, and store failure handling**.

**First principle:** a nonce store is not a place to "read then write" with two separate commands. The anti-replay operation must be an **atomic claim-if-absent**, and the claimed entry must carry a **sufficiently long retention duration**. If two concurrent requests with the same nonce are both accepted as fresh, anti-replay protection has failed.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between **valid HMAC**, **fresh timestamp**, **unused nonce**, and **business idempotency**.
2. Design nonce storage keys scoped by **audience + authenticated client ID + nonce**, avoiding bugs across key rotation or tenant isolation.
3. Implement **atomic claims** via Redis `SET ... NX PX ...`, SQL unique constraints, or equivalent store primitives; recognize the bug in `GET` then `SET`.
4. Derive nonce expiration from `signedTimestamp` and `pastWindow`/`futureTolerance` windows, handling boundary timestamps accurately.
5. Understand why multi-replica setups, geographic regions, cache eviction, failover, clock skew, and outages directly affect replay protection.
6. Write Java 17 simulating a nonce store with atomic compare-and-claim, an HMAC verifier, concurrency tests, replay across key rotation, and freshness checks.
7. Integrate nonces with idempotency, key managers, gateways, and authorization in production designs.

## 2. Why Is a Nonce Store Necessary?

A valid client-signed request:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: 1795831200
X-Nonce: 00112233445566778899aabbccddeeff
X-Content-SHA256: <64-hex-lowercase>
X-Signature: <base64-full-hmac-sha256>

{"transferId":"t-123","amount":50000}
~~~

The two `<...>` values are placeholders. The request's HMAC is computed from a canonical request containing **method, raw URI/query, client ID, key ID, timestamp, nonce, Content-Type, and body digest**. Suppose the server receives this request at `2026-11-28T02:00:00Z` with a matching signature.

An untrusted proxy could **copy the exact request** and replay it immediately afterward:

~~~text
Attempt 1: HMAC = PASS; timestamp = FRESH; nonce unseen -> ACCEPT
Attempt 2: HMAC = PASS; timestamp = FRESH; nonce claimed -> REJECT
Attempt 3: HMAC = PASS; timestamp = FRESH; nonce claimed -> REJECT
~~~

Crucial point: the request in attempt 2 is **unaltered**, so it **will still pass HMAC verification**. The store exists to record **nonce usage history** within the authenticated time bounds and scope.

| Mechanism | What It Proves / Limits | What It Cannot Solve Alone |
| --- | --- | --- |
| HMAC over canonical request | Client holds the shared secret; **signed** fields were not tampered with. | Exact verbatim replay of the same request. |
| Signed timestamp + freshness | Request falls inside the valid time window. | Multiple replays inside the window. |
| **Atomic nonce store** | A nonce within a namespace succeeds claim at most once while valid. | Client intentionally issuing a **new request** with a fresh nonce for the same business action. |
| Business idempotency | A business intent produces side effects only once per idempotency key and state. | Secret authentication and HTTP request integrity without HMAC. |
| Authorization | Client has permission on the action/resource/tenant. | Request integrity or replay without other mechanisms. |

**You cannot rely solely on timestamps:** a 5-minute timestamp window still lets an attacker replay a request repeatedly within those 5 minutes. **You cannot rely solely on nonces:** if the store drops old nonces prematurely without a timestamp bound, an old request can be accepted again later.

## 3. Nonce: How to Generate and Which Request Fields to Bind?

### 3.1. Generating nonces from a CSPRNG

Suppose the contract requires a **16-byte** (128-bit) nonce represented as **32 lowercase hex characters**:

~~~java
import java.security.SecureRandom;
import java.util.HexFormat;

byte[] nonceBytes = new byte[16];
new SecureRandom().nextBytes(nonceBytes);
String nonce = HexFormat.of().formatHex(nonceBytes);
// Example: "00112233445566778899aabbccddeeff"
~~~

Hex here is merely a **format**; it adds no entropy. A random non-repeating 128-bit nonce has negligible collision risk at reasonable traffic; collision probability still follows the **birthday bound**, approximately \(n(n-1)/2^{129}\) after \(n\) independent nonces. Clients must generate a fresh nonce for **each new request**, including re-signed retries.

Never use `System.currentTimeMillis()` as a unique nonce, never use local uncoordinated per-replica counters, `Math.random()`, or constants like `"123"` where anti-replay is required. Timestamp and nonce serve **two distinct roles**: time and attempt identity.

### 3.2. Nonces must be HMAC-signed

The sample canonical request includes:

~~~text
x-timestamp:1795831200
x-nonce:00112233445566778899aabbccddeeff
~~~

If `X-Nonce` **were omitted from the HMAC**, an attacker could swap the nonce on an old request for a new one to pass the store check while the signature on the rest of the request still matched. Thus the server must ensure the **exact nonce string used when building the canonical input** matches the nonce passed to the store.

Nonces also need **format validation** before serving as storage keys: accept only `[0-9a-f]{32}` under this contract; never silently trim or lowercase client input, and reject slashes, colons, Unicode, or control characters.

### 3.3. Nonce storage key: avoiding bad namespaces

An illustrative namespace:

~~~text
nonceKey = (audience, authenticatedClientId, nonce)
~~~

Example:

~~~text
audience = transfers-api
client   = partner-42
nonce    = 00112233445566778899aabbccddeeff
~~~

**Audience** isolates services/trust domains; **authenticated client ID** isolates clients; **nonce** distinguishes requests. Client ID is an unverified assertion **before HMAC** and becomes a trusted identity **only after the HMAC tag matches the policy-approved secret/key**.

**Do not habitually include `keyId` in the nonce namespace.** During rotation, the same client may have two active keys. If the nonce store keys by `(clientId,keyId,nonce)`, a client can reuse the **same nonce** under the other key ID and bypass the previous key's guard. A clean, consistent policy is **unique nonce per client + audience regardless of key ID**.

If your system requires a different scope (such as global nonces across audiences sharing permissions, or mandatory tenant IDs inside the identity), state it explicitly in the contract and evaluate **replay risks across trust boundaries**. Avoid joining arbitrary values with delimiters before validating them; use **length-prefixing** or structured hash encoding to construct safe storage keys.

**Nonces are not secrets**, yet avoid dumping full raw nonces, canonical strings, or sensitive headers into logs. For storage, you can use a key like `SHA256(encode(audience,clientId,nonce))` if you need fixed-length keys without delimiter characters; ensure the tuple encoding is unambiguous and preserves namespace separation.

## 4. Atomic Claim: Only One Competing Request Is Accepted

This is the single most critical nonce store operation:

~~~text
claim(namespaceKey, expiresAt):
    if key does not exist -> create key + set retention ATOMICALLY -> ACCEPT
    if key already exists -> do not overwrite, return ALREADY_USED -> REJECT
    if store errors       -> ERROR / fail closed per policy
~~~

### 4.1. Why are `GET` then `SET` unsafe?

A classic race condition:

~~~mermaid
sequenceDiagram
    participant A as Verifier A
    participant B as Verifier B
    participant S as Shared store
    A->>S: GET nonce
    S-->>A: MISS
    B->>S: GET nonce
    S-->>B: MISS
    A->>S: SET nonce
    S-->>A: OK
    B->>S: SET nonce
    S-->>B: OK
    Note over A,B: Both allow the replayed request to execute
~~~

**Never** pair `GET` + `SET` as two separate commands and call it anti-replay. In multi-replica deployments, two concurrent requests can both observe `MISS` before either replica finishes writing. Likewise, a `synchronized` block protects only **one process** while other nodes execute independently.

### 4.2. Proper atomic claim

~~~mermaid
sequenceDiagram
    participant A as Verifier A
    participant B as Verifier B
    participant S as Atomic nonce store
    par Two requests with same nonce
        A->>S: CLAIM NX + TTL
    and
        B->>S: CLAIM NX + TTL
    end
    S-->>A: Example: CREATED
    S-->>B: Example: ALREADY_EXISTS
    Note over A,B: Only one request proceeds
~~~

Which verifier wins (A or B) can flip depending on scheduling; the invariant is **at most one claim succeeds** for the same nonce namespace while the token must still be retained.

### 4.3. State and verification order

~~~mermaid
flowchart TD
    A["HTTP request at trusted ingress"] --> B["Strict parse, body/header limits, reject duplicates"]
    B --> C["Valid timestamp and nonce format; freshness vs server clock"]
    C --> D["Select key by client ID + key ID and policy"]
    D --> E["Build canonical; recompute HMAC over body/method/URI/headers"]
    E --> F{"Full HMAC tag matches?"}
    F -->|No| X["Reject authentication"]
    F -->|Yes| G{"Atomic claim(audience, client ID, nonce, TTL)?"}
    G -->|Already used| R["Reject replay"]
    G -->|Store error| Q["Fail closed or approved consistent mechanism"]
    G -->|Created| H["Authorization + idempotency + business action"]
~~~

**Claim nonces only after a valid HMAC.** Claiming beforehand lets an attacker copy a nonce from a legitimate request and send a forged signature to **pre-claim the nonce**, causing the real request to be rejected (nonce burning / DoS). Checking timestamp format and freshness prior to HMAC can serve as a cheap early optimization, yet it **must never mutate identity or permissions** before signature verification.

Claiming may occur **before authorization** because it marks a **cryptographically authenticated request**. When authorization denies, the nonce may already be consumed—document this clearly for clients and handle via retry/idempotency. Crucially, never execute business logic before authentication, replay checks, and authorization all pass.

## 5. Nonce TTL: Must Not Expire While Timestamp Remains Fresh

A nonce store cannot retain every nonce forever without exhausting memory/storage. Yet **deleting too early breaks replay protection**.

Suppose the contract requires:

~~~text
pastWindowSeconds      P = 300
futureToleranceSeconds F = 60
safetyMarginSeconds    M = 10  // example; configure per operations

fresh(ts, now) = (now - P <= ts) AND (ts <= now + F)
~~~

For signed timestamp `ts`:

~~~text
Earliest fresh arrival: now = ts - F
Latest fresh arrival:   now = ts + P

Fresh span: [ts-F, ts+P]   (inclusive bounds)
Maximum length:            P+F = 360 seconds
~~~

Suppose a client signs a request with `ts=1795831260`, **60 seconds in the future** relative to server `now=1795831200`. The server can accept it early at `now=1795831200` and **still** accept it until `now=1795831560` (**360 seconds** after first receipt).

| Server Time | Relative to Signed Timestamp | Fresh? | Nonce Retention Need |
| --- | --- | --- | --- |
| `1795831199` | ts-61s | No | Request not yet accepted. |
| `1795831200` | ts-60s | **Yes**, earliest | Claim nonce and begin retention. |
| `1795831500` | ts+240s | **Yes** | Nonce must still exist. |
| `1795831560` | ts+300s | **Yes**, final edge | Nonce must still exist. |
| `1795831561` | ts+301s | No | Safe to delete nonce once safety margin is accounted for. |

If the store uses a **300-second TTL from first claim**, the nonce disappears at `now=1795831500` while the request **stays fresh for 60 more seconds**. An attacker replaying the valid-HMAC request at `1795831530` will get a successful `SET NX` once the key expires. That is a **replay bypass due to an overly short TTL**.

### 5.1. Expiration formula from signed timestamp

A policy with a safety margin:

~~~text
expiresAt > ts + P
expiresAt = ts + P + M
~~~

In the `P=300,F=60,M=10` example, the nonce is kept until `ts+310` or later (roughly 370 seconds from earliest claim). Use overflow-checked integer arithmetic, and never set expiration from a timestamp **prior to HMAC verification**.

If using a relative TTL measured from claim time, choose a conservative duration:

~~~text
TTL_SECONDS = P + F + M = 370 seconds
TTL_MS      = 370000 milliseconds
~~~

This TTL may retain a nonce **longer than minimally necessary** if the request arrives near the end of its freshness window, in exchange for simplicity without needing tight clock sync between the cache and verifier to calculate absolute expiry. You still must bound clock skew, store latency, and clock rollbacks per your threat model.

**Inclusive bounds:** if a request is still fresh at `now=ts+P`, never delete the nonce **right before or exactly at that instant** and let a replay sneak through. Safety margin `M` must cover second-level granularity, TTL rounding, replica/store clock drift, and reasonable network latency.

### 5.2. TTL is not merely a cost trade-off

| TTL / Eviction Bug | Consequence |
| --- | --- |
| TTL equals only `F` | Nonce vanishes quickly even though the request remains acceptable for minutes. |
| TTL equals `P` from early claim | Omits `F`, opening a replay window at the tail. |
| Cache self-evicts via LRU `maxmemory-policy` | Nonces disappear **before** permitted expiry. |
| Replica with abnormally slow server clock | Old requests re-enter freshness after nonces were purged. |
| Failover drops recent writes | Claimed nonces vanish; replays accepted again. |
| SQL cleanup deletes rows earlier than `ts+P+M` | Nonces can be re-inserted past the unique constraint. |
| Transient store error treated as `MISS` | Anti-replay fails right when the store degrades. |

Nonce expiration and freshness **must form a unified contract**. Proper TTL retention under controlled clocks **cannot** keep you safe if a verifier's clock jumps backward by minutes and keeps accepting old requests. You need **NTP/clock drift monitoring** and a fail-closed policy when timing assumptions break.

## 6. Redis: Atomic Claim in a Single Command

In systems running Redis configured and operated securely, one command executes **create-if-absent + set TTL** atomically:

~~~redis
SET hmac:nonce:<sha256-of-encoded-scope> 1 NX PX 370000
~~~

Breakdown:

| Component | Meaning |
| --- | --- |
| `hmac:nonce:<sha256-of-encoded-scope>` | Storage key from audience, authenticated client ID, and nonce; placeholder is an actual hash over an unambiguously encoded tuple. |
| `1` | Claim marker; no need to store body or secret. |
| `NX` | Set only if key does not exist. |
| `PX 370000` | 370,000 ms TTL = 370 seconds, e.g., `P+F+M`. |
| Redis returns `OK` | Claim succeeded; request may proceed to authorization. |
| Redis returns nil/null | Key exists; reject replay. |
| Timeout/error | **Never** treat as unused. Reject or follow approved security incident policy. |

**Never** split into `SETNX key 1` followed by `EXPIRE key ...`: the process can crash after `SETNX` and before `EXPIRE`, leaving a permanent key, or partial error handling can corrupt state. `SET key value NX PX ttl` sets both uniqueness and TTL in a **single operation**.

### 6.1. Relative TTL or absolute expiration?

Both can be designed cleanly:

- **Sufficiently large fixed TTL:** `PX (P+F+M)*1000` at claim time; simple to implement, retains slightly longer.
- **Expiration from signed timestamp:** `expiresAt = ts + P + M`, using an atomic creation command with absolute expiry (if supported, e.g., Redis `PXAT`); requires strict handling of verifier/store clocks and rounding.

In either approach, **the signed timestamp is trusted only after HMAC matches**. If choosing absolute time, the store must not drop the nonce before any verifier can still accept that timestamp. Specifically, never add `futureTolerance` instead of `pastWindow` when computing expiration: the final moment of freshness is **`ts+P`**.

### 6.2. Redis failover and eviction: atomic does not guarantee durable

A `SET NX PX` command is atomic **on the primary serving that operation**, yet distributed design must account for **durability/replication/failover**:

- If the primary acknowledges a claim before replicating durably, failover can cause the nonce record to **disappear**. A replay arriving at the new primary could then be accepted.
- Replication, Redis `WAIT`, or AOF can shrink some loss windows depending on configuration, yet **they do not automatically yield linearizable/durable exactly-once guarantees across all failovers**.
- `maxmemory-policy` must prevent **premature eviction** of security nonces. If Redis runs out of memory and cannot write claims, the verifier **fails closed**, never "letting requests slide temporarily".
- If multiple regions maintain independent Redis clusters, the same nonce can be claimed successfully in two places. Global replay prevention requires a coordinated boundary/strong consistency or an ownership/sharding protocol with matching guarantees.

For financial flows or sensitive side effects, consider a **durable nonce store or combining unique constraints/idempotency transactions** rather than assuming any cache is sufficient.

## 7. SQL: Unique Constraints as Arbiters Across Replicas

A more durable option for moderate volumes is a nonce table with a **primary key** over the namespace. PostgreSQL example:

~~~sql
CREATE TABLE hmac_nonce_claims (
    audience     text NOT NULL,
    client_id    text NOT NULL,
    nonce_hash   bytea NOT NULL,
    expires_at   timestamptz NOT NULL,
    PRIMARY KEY (audience, client_id, nonce_hash)
);
~~~

Here `nonce_hash` can be `SHA256(nonceBytes)` or a hash of the encoded nonce; keep encoding consistent and validate the nonce beforehand. The primary key omits `key_id` so anti-replay state stays consistent across key rotation.

Claim via a **single INSERT with a unique constraint**, without a preceding SELECT:

~~~sql
INSERT INTO hmac_nonce_claims
    (audience, client_id, nonce_hash, expires_at)
VALUES
    ($1, $2, $3, $4)
ON CONFLICT (audience, client_id, nonce_hash)
DO NOTHING
RETURNING nonce_hash;
~~~

- Returns **one row**: claim succeeded.
- Returns no rows: nonce already claimed; reject replay.
- Transaction error, connection drop, or uncertain commit: **never guess whether the claim succeeded or was absent**; fail closed or reconcile idempotently per policy.

**Commit the claim before allowing side effects**, or design an appropriately consistent transaction. If the backend is a separate system (message queue/payment processor), never assume committing the nonce and calling an external API form an **automatic distributed transaction**. Side-effecting operations require idempotency/outbox or proper transactional protocols.

### 7.1. Database cleanup

Expired nonce rows can be purged periodically to bound storage, **only after their expiration timestamp has passed** and clock assumptions hold. An index on `expires_at` supports batch cleanup. Never delete based on "row created > 300 seconds ago" when future timestamps may still be fresh; TTL/cleanup must share the `ts+P+margin` logic or conservative retention.

### 7.2. Capacity and storage trade-offs

If clients send \(R\) requests/second and nonces are retained at least \(T\) seconds, estimated active records:

\[
N \approx R \times T
\]

For \(R=1000\) requests/second and \(T=370\) seconds, roughly **370,000 live nonce records** exist at steady state, before key/index/replication/persistence overhead and traffic bursts. Plan capacity, enforce per-client/audience rate limits, and track metrics for nonce count, occupancy, conflict rate, write latency, outages/retries, and evictions.

**Never shrink TTL below safe bounds to save RAM.** If the store saturates, prioritize traffic throttling, valid sharding, compact representation, or scaling capacity while preserving anti-replay guarantees.

## 8. Java 17: Simulating an Atomic Nonce Store and HMAC Verification

This self-contained program demonstrates a **client signing requests**, a **verifier checking HMAC/timestamps**, and claiming nonces in an in-JVM store. It uses `ConcurrentHashMap.compute` for a **single-key atomic read-check-write** and tests multiple threads racing to claim the same nonce.

**Explicit limitations:** `DemoNonceStore` has **no background eviction, no durability, and is not shared across JVMs or regions**. It is suited for unit tests and illustrating atomicity, **not** as a cluster replacement for Redis/SQL. This exercise performs no network I/O.

### 8.1. Complete program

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

public final class NonceStoreExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String METHOD = "POST";
    private static final String RAW_TARGET =
        "/v1/transfers?currency=VND";
    private static final String AUDIENCE = "transfers-api";
    private static final String CLIENT_ID = "partner-42";
    private static final String CONTENT_TYPE = "application/json";
    private static final String OLD_KEY_ID = "key-2026-11";
    private static final String NEW_KEY_ID = "key-2026-12";
    private static final long PAST = 300;
    private static final long FUTURE = 60;
    private static final long MARGIN = 10;

    record SignedRequest(
        String method, String rawTarget,
        String clientId, String keyId, String timestamp,
        String nonce, String contentType, String bodyHash,
        String signature, byte[] body
    ) {}

    record KeyRecord(
        String clientId, String keyId, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}

    // Simulates claim with expiry; atomic within ONE JVM only.
    static final class DemoNonceStore {
        private final ConcurrentHashMap<String, Long> expires =
            new ConcurrentHashMap<>();

        boolean claim(String audience, String clientId, String nonce,
                long nowEpochSeconds, long expiresAtEpochSeconds) {
            if (expiresAtEpochSeconds <= nowEpochSeconds) {
                return false;
            }
            // Inputs were validated and HMAC-authenticated before claiming.
            // Length-prefix prevents ambiguity across tuple elements.
            String storageKey =
                audience.length() + ":" + audience +
                clientId.length() + ":" + clientId +
                nonce.length() + ":" + nonce;
            AtomicBoolean claimed = new AtomicBoolean(false);
            expires.compute(storageKey, (key, previousExpiry) -> {
                if (previousExpiry != null &&
                    previousExpiry > nowEpochSeconds) {
                    return previousExpiry; // Still valid: replay.
                }
                claimed.set(true);
                return expiresAtEpochSeconds;
            });
            return claimed.get();
        }

        // No cleanup so map grows forever. Never use as a real store.
        int storedEntries() {
            return expires.size();
        }
    }

    static String newNonce() {
        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        return HexFormat.of().formatHex(bytes);
    }

    static byte[] randomSecret() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return bytes;
    }

    static String sha256Hex(byte[] content)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(content)
        );
    }

    static byte[] mac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        // Mac is stateful: create per computation/thread.
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );
    }

    static String canonical(String method, String rawTarget,
            String clientId, String keyId, String timestamp,
            String nonce, String contentType, String bodyHash) {
        if (!METHOD.equals(method) ||
            !RAW_TARGET.equals(rawTarget) ||
            !CLIENT_ID.equals(clientId) ||
            !(OLD_KEY_ID.equals(keyId) || NEW_KEY_ID.equals(keyId)) ||
            !CONTENT_TYPE.equals(contentType) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null || !nonce.matches("[0-9a-f]{32}") ||
            bodyHash == null ||
            !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                "Canonical request violates contract"
            );
        }
        return String.join("\n",
            "HMAC-NONCE-STORE-V1",
            method,
            rawTarget,
            "audience:" + AUDIENCE,
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + contentType,
            "x-content-sha256:" + bodyHash
        ); // LF, UTF-8, no trailing LF.
    }

    static byte[] decodeSignature(String value) {
        if (value == null ||
            !value.matches("[A-Za-z0-9+/]{43}=")) {
            return null; // Full 32-byte HMAC-SHA256.
        }
        try {
            byte[] tag = Base64.getDecoder().decode(value);
            if (tag.length != 32 ||
                !Base64.getEncoder().encodeToString(tag)
                    .equals(value)) {
                return null;
            }
            return tag;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    static Long parseTimestamp(String text) {
        if (text == null || !text.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean fresh(long ts, long now) {
        try {
            return ts >= Math.subtractExact(now, PAST) &&
                   ts <= Math.addExact(now, FUTURE);
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static SignedRequest sign(byte[] secret, String keyId,
            String nonce, Clock clientClock)
            throws GeneralSecurityException {
        byte[] body =
            "{\"transferId\":\"t-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = Long.toString(
            clientClock.instant().getEpochSecond()
        );
        String hash = sha256Hex(body);
        String signedText = canonical(
            METHOD, RAW_TARGET, CLIENT_ID, keyId,
            timestamp, nonce, CONTENT_TYPE, hash
        );
        String signature = Base64.getEncoder().encodeToString(
            mac(secret, signedText)
        );
        return new SignedRequest(
            METHOD, RAW_TARGET, CLIENT_ID, keyId,
            timestamp, nonce, CONTENT_TYPE, hash,
            signature, body
        );
    }

    static boolean verifyAndClaim(SignedRequest req,
            Map<String, KeyRecord> keyring,
            Clock serverClock, DemoNonceStore store)
            throws GeneralSecurityException {
        if (req == null || req.body() == null ||
            req.body().length > 65536) {
            return false;
        }
        byte[] receivedTag = decodeSignature(req.signature());
        Long ts = parseTimestamp(req.timestamp());
        if (receivedTag == null || ts == null) {
            return false;
        }

        Instant verifiedAt = serverClock.instant();
        long now = verifiedAt.getEpochSecond();
        if (!fresh(ts, now)) {
            return false;
        }

        final String text;
        try {
            String actualHash = sha256Hex(req.body());
            if (!actualHash.equals(req.bodyHash())) {
                return false;
            }
            text = canonical(
                req.method(), req.rawTarget(), req.clientId(),
                req.keyId(), req.timestamp(), req.nonce(),
                req.contentType(), actualHash
            );
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        // Client ID/key ID are untrusted before HMAC comparison.
        KeyRecord key = keyring.get(
            req.clientId() + ":" + req.keyId()
        );
        if (key == null || key.revoked() ||
            !req.clientId().equals(key.clientId()) ||
            !req.keyId().equals(key.keyId()) ||
            key.secret() == null || key.secret().length < 32 ||
            key.activeFrom() == null || key.expiresAt() == null ||
            verifiedAt.isBefore(key.activeFrom()) ||
            !verifiedAt.isBefore(key.expiresAt())) {
            return false;
        }

        byte[] expectedTag = mac(key.secret(), text);
        if (expectedTag.length != 32 ||
            !MessageDigest.isEqual(expectedTag, receivedTag)) {
            return false;
        }

        // HMAC and freshness verified: now claim the nonce.
        final long expiresAt;
        try {
            expiresAt = Math.addExact(
                ts, Math.addExact(PAST, MARGIN)
            );
        } catch (ArithmeticException overflow) {
            return false;
        }
        return store.claim(
            AUDIENCE, req.clientId(), req.nonce(), now, expiresAt
        );
    }

    static SignedRequest replaceBody(
            SignedRequest src, byte[] changed) {
        return new SignedRequest(
            src.method(), src.rawTarget(), src.clientId(),
            src.keyId(), src.timestamp(), src.nonce(),
            src.contentType(), src.bodyHash(), src.signature(), changed
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] vectorKey = new byte[20];
        Arrays.fill(vectorKey, (byte) 0x0b);
        String tag = HexFormat.of().formatHex(
            mac(vectorKey, "Hi There")
        );
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        check(expected.equals(tag), "RFC 4231 vector mismatch");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        byte[] oldSecret = randomSecret();
        byte[] newSecret = randomSecret();
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        Instant start = Instant.parse("2026-01-01T00:00:00Z");
        Instant end = Instant.parse("2027-01-01T00:00:00Z");
        KeyRecord oldKey = new KeyRecord(
            CLIENT_ID, OLD_KEY_ID, oldSecret, start, end, false
        );
        KeyRecord newKey = new KeyRecord(
            CLIENT_ID, NEW_KEY_ID, newSecret, start, end, false
        );
        Map<String, KeyRecord> keys = Map.of(
            CLIENT_ID + ":" + OLD_KEY_ID, oldKey,
            CLIENT_ID + ":" + NEW_KEY_ID, newKey
        );
        SignedRequest request = sign(
            oldSecret, OLD_KEY_ID, newNonce(), fixed
        );

        // Java HttpRequest builds HTTP object only; example makes no network calls.
        HttpRequest http = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + RAW_TARGET))
            .header("Content-Type", request.contentType())
            .header("X-Client-Id", request.clientId())
            .header("X-Key-Id", request.keyId())
            .header("X-Timestamp", request.timestamp())
            .header("X-Nonce", request.nonce())
            .header("X-Content-SHA256", request.bodyHash())
            .header("X-Signature", request.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(request.body()))
            .build();
        check(METHOD.equals(http.method()), "Wrong HTTP method");

        // Happy path: first attempt succeeds, replaying exact request rejects.
        DemoNonceStore shared = new DemoNonceStore();
        check(verifyAndClaim(request, keys, fixed, shared),
            "First claim must succeed");
        check(!verifyAndClaim(request, keys, fixed, shared),
            "Replay with same nonce must be rejected");

        // New timestamp yet STILL same nonce and re-signed HMAC:
        // nonce is rejected per client + audience, not per timestamp.
        Clock oneSecondLater = Clock.offset(
            fixed, Duration.ofSeconds(1)
        );
        SignedRequest sameNonceNewTimestamp = sign(
            oldSecret, OLD_KEY_ID, request.nonce(), oneSecondLater
        );
        check(!verifyAndClaim(
                sameNonceNewTimestamp, keys, oneSecondLater, shared),
            "New timestamp must not make old nonce valid");

        // Rotation: same client/audience/nonce under new key ID is still rejected.
        SignedRequest sameNonceNewKey = sign(
            newSecret, NEW_KEY_ID, request.nonce(), fixed
        );
        check(!verifyAndClaim(
                sameNonceNewKey, keys, fixed, shared),
            "Key rotation must not reset nonce namespace");
        check(verifyAndClaim(
                sameNonceNewKey, keys, fixed, new DemoNonceStore()),
            "New key is valid if nonce unclaimed in a fresh store");

        // NEW nonce for same client is a fresh request under replay protection.
        SignedRequest independent = sign(
            oldSecret, OLD_KEY_ID, newNonce(), fixed
        );
        check(verifyAndClaim(independent, keys, fixed, shared),
            "New nonce must be claimable");

        // Concurrent requests with same nonce: ONLY ONE thread wins.
        DemoNonceStore contested = new DemoNonceStore();
        ExecutorService executor = Executors.newFixedThreadPool(8);
        CountDownLatch ready = new CountDownLatch(8);
        CountDownLatch startRace = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();
        try {
            for (int i = 0; i < 8; i++) {
                results.add(executor.submit((Callable<Boolean>) () -> {
                    ready.countDown();
                    startRace.await();
                    return verifyAndClaim(
                        request, keys, fixed, contested
                    );
                }));
            }
            ready.await();
            startRace.countDown();
            int accepted = 0;
            for (Future<Boolean> result : results) {
                if (result.get()) {
                    accepted++;
                }
            }
            check(accepted == 1,
                "Atomic claim must allow exactly 1 of 8 threads to succeed");
        } finally {
            startRace.countDown();
            executor.shutdownNow();
        }

        // Tampered body: MAC/body digest fails; MUST NOT claim fresh nonce.
        DemoNonceStore bodyStore = new DemoNonceStore();
        byte[] tampered = request.body().clone();
        tampered[0] ^= 1;
        check(!verifyAndClaim(
                replaceBody(request, tampered), keys, fixed, bodyStore),
            "Tampered body must reject");
        check(verifyAndClaim(request, keys, fixed, bodyStore),
            "Forged body must not pre-claim the real request's nonce");

        // Freshness: -300 and +60 inclusive ACCEPT, -301 and +61 REJECT.
        for (long offset : new long[] {-300L, +60L}) {
            SignedRequest boundary = sign(
                oldSecret, OLD_KEY_ID, newNonce(),
                Clock.offset(fixed, Duration.ofSeconds(offset))
            );
            check(verifyAndClaim(
                    boundary, keys, fixed, new DemoNonceStore()),
                "Boundary timestamp must be accepted: " + offset);
        }
        for (long offset : new long[] {-301L, +61L}) {
            SignedRequest stale = sign(
                oldSecret, OLD_KEY_ID, newNonce(),
                Clock.offset(fixed, Duration.ofSeconds(offset))
            );
            check(!verifyAndClaim(
                    stale, keys, fixed, new DemoNonceStore()),
                "Out-of-window timestamp must reject: " + offset);
        }

        // Request at future+60 is still fresh at now+360.
        SignedRequest future = sign(
            oldSecret, OLD_KEY_ID, newNonce(),
            Clock.offset(fixed, Duration.ofSeconds(60))
        );
        Clock latestFresh = Clock.offset(
            fixed, Duration.ofSeconds(360)
        );
        check(verifyAndClaim(
                future, keys, latestFresh, new DemoNonceStore()),
            "Future+60 must still be fresh after 360 seconds");
        check(!verifyAndClaim(
                future, keys,
                Clock.offset(fixed, Duration.ofSeconds(361)),
                new DemoNonceStore()),
            "After 361 seconds must reject as expired");

        // Revoked key even if HMAC computes cleanly.
        KeyRecord revoked = new KeyRecord(
            CLIENT_ID, OLD_KEY_ID, oldSecret, start, end, true
        );
        check(!verifyAndClaim(
                request, Map.of(
                    CLIENT_ID + ":" + OLD_KEY_ID, revoked),
                fixed, new DemoNonceStore()),
            "Revoked key must be rejected");
        System.out.println(
            "PASS: HMAC, atomic nonce claim, race, replay, TTL policy"
        );
    }
}
~~~

### 8.2. Analyzing atomicity of `ConcurrentHashMap.compute`

In `DemoNonceStore.claim`, a single call to `compute(storageKey, ...)` decides whether to **preserve the existing expiry or write a new expiry** atomically per key inside one map. With 8 concurrent requests in the same namespace, only one observes the key unclaimed and sets its expiration.

~~~java
expires.compute(storageKey, (key, previousExpiry) -> {
    if (previousExpiry != null && previousExpiry > nowEpochSeconds) {
        return previousExpiry; // Nonce already claimed, reject.
    }
    claimed.set(true);
    return expiresAtEpochSeconds;
});
~~~

`AtomicBoolean` merely carries the outcome out of the callback for **that single invocation**; atomicity itself comes from `ConcurrentHashMap.compute`. Keep the callback short, perform no HTTP requests, and trigger no external side effects. Across 10 JVMs, each JVM owns a separate map, so **all 10 JVMs could accept the same nonce**. Production must move atomicity to a **shared/consistent store** with durability and failover policies.

**Deliberately unresolved in demo:** The map never evicts expired nonces automatically, so memory grows indefinitely until the same nonce reappears. Never deploy this pattern to production; pick a store supporting safe TTL cleanup and bounded resources.

### 8.3. HMAC length and claim timing

Example requirements:

~~~text
X-Signature: 44 ASCII characters, standard padded Base64
decoded tag: 32 bytes full HMAC-SHA256
expected tag: 32 bytes from server-side HMAC
comparison: MessageDigest.isEqual(expectedTag, receivedTag)
~~~

Before claiming, the verifier checks method, raw URI/query, body digest, client/key ID, timestamp, and nonce inside **canonical**. If an attacker modifies body or nonce without re-signing, HMAC fails and **does not consume the nonce**. Even if the legitimate signer re-signs with a **different timestamp yet the old nonce**, the store still rejects within the same namespace.

### 8.4. Testing claims across different keys

During key rotation, a request signed with the new key and a fresh nonce is accepted per policy. Yet if it **reuses a nonce** already claimed under the old key, the store rejects because the namespace omits key ID. That choice ensures consistency for the same authenticated client/audience—not because the two requests' HMAC tags look alike (tags usually **differ** when key ID and secret change).

## 9. Designing a Distributed Production Nonce Store

### 9.1. Division of responsibilities across ingress, verifier, and store

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as External Proxy
    participant G as Trusted Gateway
    participant V as HMAC Verifier
    participant S as Consistent Nonce Store
    participant B as Backend
    C->>P: HTTP + signed timestamp/nonce + HMAC
    P->>G: Forward/possible rewrite
    G->>V: Strict parsed request + actual body bytes
    V->>V: Recompute canonical, HMAC, timestamp fresh
    alt Invalid HMAC or stale
        V-->>C: Reject authentication
    else Valid HMAC and fresh
        V->>S: Atomic claim(namespace, expiry)
        alt Nonce already used
            S-->>V: ALREADY_USED
            V-->>C: Reject replay
        else Store unavailable
            S-->>V: ERROR
            V-->>C: Fail closed
        else New nonce
            S-->>V: CREATED
            V->>B: Verified identity/request
            B->>B: Authorize + idempotency + side effect
        end
    end
~~~

**Trusted data source:** the server must read method, raw URI/query, signed headers, and actual received body bytes at the right trust boundary. If a proxy alters the URI, auto-decompresses the body, or injects business-control headers after HMAC verification, the nonce store cannot fix canonicalization/authorization flaws.

### 9.2. Storage options

| Option | Strengths | Limits and Conditions |
| --- | --- | --- |
| Redis `SET NX PX` | Claim + TTL in one command, low latency | Evaluate replication durability, eviction, failover, multi-region. |
| SQL unique index + INSERT | Transactionality and durability per DB config | DB writes/cleanup carry cost; design for throughput/partitioning. |
| Transactional key-value store with conditional writes | Can deliver uniqueness/durability within clear bounds | Verify consistency, TTL, ambiguous commits, cross-region semantics. |
| Local `ConcurrentHashMap` | Suitable for unit tests / single JVM | Not shared across replicas, no durability/TTL, insufficient for clusters. |
| LRU cache without pinned retention | Quick to deploy | **Unsuitable** if nonces can be evicted before expiration. |

**Never rely on a plain "Bloom filter" as the final decision source** for at-most-once semantics: false positives reject legitimate requests, and sloppy resets/rotations open time gaps. A Bloom filter can serve as a pre-filter/telemetry aid only alongside an authoritative store and accepted trade-offs.

### 9.3. Unavailable store: what should happen?

If HMAC passed at the verifier yet **the nonce claim times out or loses connection**, you cannot conclude the nonce is absent. For endpoints requiring anti-replay, **fail closed** or use a fallback with **equivalent, pre-engineered guarantees**. Never flip an `allowWhenRedisDown=true` flag just to preserve availability without evaluating the vulnerability.

A **timeout after sending a claim** can be an **ambiguous commit**: the nonce was created in the store while the response vanished. Retrying with the same nonce yields duplicate; that can feel like a **false reject** operationally, yet is no reason to open a bypass. APIs should instruct clients to sign a new request with a fresh nonce and use an **idempotency key** to check whether side effects occurred.

### 9.4. Metrics and capacity

Track **claim success/conflicts, invalid HMACs, timestamp rejects, p95/p99 store latency, error rates, TTL/evictions, replication lag, key counts, clock drift, namespace throughput, and concurrency races**. Never log secrets, full signatures, or sensitive bodies; nonces may be hashed/truncated in telemetry depending on the threat model.

Enforce rate limits and quotas per **authenticated identity** so a legitimate client with a compromised secret cannot generate infinite new nonces to fill the store. Pre-HMAC IP/user rate limits reduce load, yet never replace the nonce store with rate limiting.

## 10. Key Rotation, Gateways, and Authorization

### 10.1. Key rotation is not "resetting replay history"

During rotation, a client can use both `key-2026-11` and `key-2026-12` during the overlap window. The verifier picks the secret from `client ID + key ID` and verifies HMAC over signed fields. The nonce store then checks `(audience, clientId, nonce)` **independently of key ID**.

If the old key is revoked, requests using it must be rejected **before claiming**, even while timestamps remain fresh. Never try multiple secrets/algorithms instead of the signed key ID just to "find a signature that matches".

### 10.2. Gateways need an explicit boundary

A gateway can handle HMAC verification and single nonce claiming, then forward the verified identity to the backend over a trusted channel. However, you must **block direct backend bypass**, enforce internal mTLS/identity, strip spoofed client headers like `X-Verified`, and preserve the **same method, resource, tenant, and body** that were verified. If both gateway and backend claim the same nonce against one store, the backend will reject every request the gateway just accepted—define a **single claim point or internal authentication delegation protocol**.

### 10.3. Authentication differs from authorization

The nonce store only knows whether a nonce was used; it **does not know** whether a client may delete orders, transfer funds, or act on a tenant. After HMAC, freshness, and claim succeed, the backend still needs **authorization** by identity, scopes, action, resource, and policy, plus idempotency for side-effecting operations. A client holding a valid shared secret who exceeds permissions must be denied even with a brand-new nonce.

## 11. Nonce Store Test Matrix

Build tests with a signer and verifier sharing a secret and a fixed assumed timestamp; isolate independent cases using clean namespaces/stores unless testing replay. Cases involving Redis/SQL/failover require real **integration tests**; `DemoNonceStore` demonstrates logic only inside one JVM.

| Test Case | Input / Action | Expected Result |
| --- | --- | --- |
| First request | Valid HMAC, fresh ts, unclaimed nonce | Atomic claim **ACCEPT**. |
| Second replay | Same HMAC, timestamp, nonce, body | HMAC still PASSES; nonce **REJECT**. |
| 100 replays | Same nonce across many requests | Only the first claim succeeds. |
| Two concurrent requests | Same namespace on two threads/JVMs | **At most one** claim succeeds in authoritative store. |
| `GET` then `SET` | Two verifiers both see key missing | Test exposes race; implementation disallowed. |
| Redis `SET NX PX` | Two requests same key to consistent primary | One `OK`, one nil/null; TTL set atomically. |
| SQL unique constraint | Two concurrent INSERTs same namespace | One insert succeeds, one conflicts/returns no row. |
| Different nonces same client | Two requests, distinct nonces, valid HMAC | Both can claim. |
| Same nonce different clients | Two authenticated clients, per-client namespace | Independent claims per contract. |
| Same nonce different audiences | Two services isolating trust domains | Independent if contract separates audiences. |
| Same nonce, new key | Same client/audience across key rotation | **REJECT** if nonce was claimed under old key. |
| Same nonce, new timestamp | Client re-signs HMAC and new timestamp, same nonce | **REJECT** throughout nonce retention. |
| Malformed nonce | Short string/Unicode/colon/leading or trailing SP | Reject before storage key construction. |
| Low-entropy nonce | Timestamp as nonce or `Math.random()` | Tests/reviews catch bad design; require CSPRNG. |
| Tampered body, fresh nonce | HMAC/body hash fails | **Do not claim** nonce; valid request later with that nonce can still succeed. |
| Bad HMAC, nonce from valid request | Attacker tries to burn nonce | Never record nonce before MAC matches. |
| Timestamp too old | `ts=now-301`, valid HMAC | Reject freshness, do not claim. |
| Future +60 timestamp | `ts=now+60`, valid HMAC | Fresh; nonce retained at least until `ts+300+margin`. |
| Bad 300s TTL from early claim | At `now+350`, replay is still fresh | **Test exposes bug**: nonce deleted too early. |
| Proper P+F+M TTL | 370s from claim with `P=300,F=60,M=10` | Nonce persists across assumed freshness window. |
| Cache memory eviction | Nonce evicted prior to expiry | Fails replay/durability test; change policy/store. |
| Redis timeout after claim | Claim might have committed | Fail closed / never assume MISS; retry with idempotency. |
| Redis failover drops write | New primary lacks nonce | Safe only if required durability/consistency is guaranteed. |
| Two independent regions | Same nonce hits each region | Test exposes **double-claim** without coordination. |
| Both gateway and backend claim | Valid request claimed twice | Design must pick single claim point / internal contract. |
| Revoked key | Valid HMAC under revoked old key | Reject per key policy, do not claim. |
| Client retry new nonce | Same business ID, new timestamp/nonce | Nonce may ACCEPT; **idempotency** prevents duplicate side effects. |
| Authorization denied | Valid HMAC, fresh nonce, unauthorized client | No business action; nonce consumption per contract. |

### Self-check questions

1. Why can a request still be a replay even when both HMAC and timestamp are valid?
2. Under what conditions do two verifiers calling `GET` then `SET` on a nonce fail?
3. With `P=300,F=60`, why is a 300-second TTL from claim time unsafe?
4. Why should the nonce namespace include `client ID + audience` without including `key ID` by default?
5. If Redis `SET NX PX` times out after creating the key, should the verifier treat the nonce as "new" or "used"? Why?
6. Why is `ConcurrentHashMap.compute` sufficient for single-JVM atomicity unit tests yet insufficient across 4 replicas?
7. Why doesn't a nonce store replace business idempotency or authorization?
8. What vulnerability can arise when a Redis primary acknowledges a write and fails over before replicating it, even though `SET NX` itself is atomic?

## 12. Production Checklist

- [ ] Nonce is generated with a **CSPRNG**, has sufficient entropy (e.g., 128 bits) and a single canonical format; never use timestamps/local counters as nonces.
- [ ] Nonce, timestamp, client ID, key ID, method, raw URI/query, signed headers, and body digest enter the **canonical HMAC request** per contract.
- [ ] Ingress rejects duplicate `X-Nonce`/`X-Timestamp`/`X-Signature`, parser ambiguity, CR/LF, and invalid framing/smuggling.
- [ ] Recompute full HMAC-SHA256 tag over the actual received request; claim nonces **only after** valid HMAC and freshness.
- [ ] Unambiguous storage key namespace: **(audience, authenticatedClientId, nonce)** with unambiguous encoding; never accidentally reset across key rotation.
- [ ] **Atomic** claim-if-absent against one authoritative store (Redis `SET NX PX`, SQL unique index, or equivalent conditional write).
- [ ] Never use separate `GET`/`SET`, single-node locks, or caches that can evict early.
- [ ] TTL never expires before `signedTimestamp + pastWindow + margin`; for relative TTLs, use full `P+F+margin` and monitor clock skew.
- [ ] Evaluate durability, replication, failover, and multi-region consistency; never assume an atomic cache is durable across all failures.
- [ ] On store errors or ambiguous claims, **fail closed** or use an approved fallback with equivalent guarantees.
- [ ] Design capacity, throughput, rate limits, quotas, eviction monitoring, and safe TTL cleanup without shrinking TTLs to save RAM.
- [ ] Enforce a **single authoritative claim point** between gateway and backend; authenticate internal hops and block bypasses and spoofed identity headers.
- [ ] Key rotation looks up client ID/key ID safely and checks revocations/algorithms/audiences; nonce namespace stays consistent across old/new keys.
- [ ] After claiming the nonce, check authorization by tenant/action/resource; use a **signed idempotency key** to prevent duplicate side effects on fresh-nonce retries.
- [ ] Maintain unit and integration tests for concurrency races, duplicates, future-boundary TTLs, outages/failovers, multi-region, proxy rewrites, and key rotation.

**Conclusion:** A **nonce store** is the mechanism that **records a nonce's usage, in the right namespace and for long enough, using an atomic claim operation**. HMAC proves integrity and secret possession; timestamps bound validity lifetime; the nonce store prevents identical requests from being accepted again. True security arrives only when atomicity, TTLs, multi-replica consistency, store error handling, trust boundaries, and key management are all designed properly. For side-effecting operations, a nonce store must still be paired with **idempotency and authorization**.
