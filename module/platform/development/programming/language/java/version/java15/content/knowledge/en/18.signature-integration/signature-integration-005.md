# Replay Protection When an Application Requires Freshness (Java 15+)

## 1. Why Can a Valid Signature Still Be Replayed?

When integrating digital signatures into an API or event-processing system, Java can use `java.security.Signature` with **Ed25519** or **Ed448** to verify content and the signing key. Yet a successfully verified signature **does not mean the message is appearing for the first time**.

For example, a client signs a payment command `POST /payments`. An attacker captures the raw request—including body and valid signature—and resends it. Because **the bytes are unchanged**, `Signature.verify` still returns `true`. If the server executes the payment again, the business effect is duplicated even though cryptographic verification worked properly.

This is a **replay attack**. An *anti-replay* mechanism verifies that a message is within its valid time window and has not already been consumed within the defined scope.

An appropriate solution when an application truly needs **freshness** protection typically combines:

1. **A signature or MAC** covering the critical parts of the request.
2. **Timestamp/expiration** limiting how long the signature may be accepted.
3. **Nonce/request ID/sequence** distinguishing individual signings.
4. **An atomic replay store** recording that a request has been consumed; duplicate submissions are rejected.
5. **Side-effect/idempotency controls** to avoid duplicating business actions on client retries, network errors, or server crashes.

These principles remain current in modern Java. The examples use standard APIs available since Java 15, avoiding legacy mechanisms and third-party dependencies.

## 2. Do Not Confuse Authenticity, Freshness, and Idempotency

| Property | Question answered | Mechanism |
| --- | --- | --- |
| **Authenticity** | Was the request signed by a trusted key for this principal? | `Signature.verify` + trusted key registry and authorization. |
| **Integrity** | Have the signed fields been altered? | Verifying the signature over the exact canonical bytes. |
| **Freshness** | Is the request still valid and its nonce unused? | Timestamp/expiry + nonce + replay store. |
| **Idempotency** | Does retrying the same business operation trigger another side effect? | Business idempotency key + persisted state/result. |
| **Exactly-once effect** | Is the side effect committed at most once? | Transactions, unique constraints, outbox/inbox, and system reconciliation. |

`Signature.verify(...) == true` **is only one condition**; it does not replace checking timestamps, nonce state, or transaction authorization.

For example, if a payment committed but the server response was lost, the client may need to retry. Anti-replay may **reject resending the exact old signed request** (old nonce), while the idempotency layer lets a **newly signed request with a fresh nonce** carry the same business idempotency key and return the stored result **without charging again**.

Therefore, do not treat anti-replay and idempotency as synonyms.

## 3. Which Components Should Be Signed in a Request?

A protocol envelope might contain these fields:

~~~text
version         = request-signature:v1
tenant          = tenantA
key_id          = key1
method          = POST
path_and_query  = /payments
created         = epoch_milliseconds
nonce           = random_128_bit_value
body_bytes      = exact_application_payload
signature       = Ed25519.Sign(privateKey, canonical_fields)
~~~

**Every field affecting permissions, semantics, validity window, or operation uniqueness must be signed or properly cryptographically bound.** Specifically:

- `tenant` and `key_id` identify the **signer and key usage scope**.
- `method` and `path/query` identify the authorized **operation**.
- `body` or a verified digest binds the **business content**.
- `created` and `nonce` must be signed so others cannot modify them to extend lifetime or bypass the replay cache.
- `version` / domain separator prevents using a signature from one protocol in another.

**Never** accept an arbitrary client-supplied public key as identity proof. The server must look up the public key by `tenant/key_id` in its trusted registry or certificate trust policy and confirm the key is authorized for that operation.

After verification, the server must compare the signed method/path/body/tenant against the **actual request** and the actual business action. If an unsigned header determines the beneficiary account, an attacker can alter that header while the signature over the remaining fields still passes.

### 3.1. Canonicalization must be consistent

Naive string concatenation risks ambiguity:

~~~text
"A" + "|" + "B|C" -> A|B|C
"A|B" + "|" + "C" -> A|B|C
~~~

Two distinct sets of fields produce the exact same string. The Java example below uses **length-prefixing**: writing the UTF-8 byte length before the value, and writing timestamps with `DataOutputStream.writeLong`. This is a **custom illustrative protocol**, not standard encoding for HTTP Message Signatures.

When implementing signatures for real HTTP traffic, you need normalization rules for URLs, query strings, repeated headers, body bytes, reverse proxies, and HTTP/1.1–HTTP/2. **RFC 9421 (HTTP Message Signatures)** defines covered components, the signature base, and parameters such as `nonce`, `created`, and `expires`. Use a maintained RFC-compliant library for cross-system interoperability instead of stuffing request bytes into an ad-hoc `String` to sign.

## 4. Timestamps: Limiting Freshness by Time

An example policy:

- Past window: **5 minutes**.
- Maximum future clock skew: **30 seconds**.
- Current time supplied by the **server** via `Clock`.

With `age = now - created`:

~~~text
-30_000 milliseconds <= age < 300_000 milliseconds
~~~

That is, requests older than 5 minutes are rejected, and requests with timestamps more than 30 seconds in the future are also rejected. **5 minutes / 30 seconds are merely examples** and must be tuned for network latency, clock synchronization, and the threat model.

**A timestamp alone does not prevent replay within the validity window.** A message signed at 10:00 can be replayed repeatedly until 10:04:59 if the server keeps no replay state. Thus, for side-effecting operations meant to be accepted at most once, add a nonce/counter/challenge and track consumed state.

### 4.1. Time rules should be defined precisely

- Standardize on **UTC/epoch**, avoiding timezone dependencies.
- Never let the server substitute a client-supplied `now` for its own clock.
- Synchronize clocks across nodes and account for queuing delays.
- Bind `created` (and `expires`, if present) inside the signature.
- Choose clear boundary conditions, e.g., `age >= WINDOW_MS` is rejected.
- Retain nonce state **at least until the signed request can no longer be accepted**. TTL must never expire before the signature validity policy ends.

If clients may generate timestamps slightly in the future within a skew allowance, expiry calculations must account for that skew and inter-instance clock differences. Some protocols include a signed `expires` field stating an explicit expiration; the verifier must enforce all related bounds.

## 5. Nonce: A Unique Value per Signed Request

A good nonce must satisfy the threat model. When clients generate nonces, a common approach is **128 random bits from `SecureRandom`**, sent as Base64URL:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

SecureRandom secureRandom = new SecureRandom();
byte[] bytes = new byte[16];
secureRandom.nextBytes(bytes);

String nonce = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);
~~~

This is **illustrative code inside a method**. Never use `java.util.Random` or timestamps alone as cryptographic nonces. Nor should you rely blindly on `UUID`/request IDs without verifying their generator and uniqueness scope.

**The nonce must be signed.** If transmitted in a separate **unprotected** field, a replayer can swap in a different nonce to bypass the replay store.

### 5.1. Replay keys must be clearly scoped

A replay store can key on:

~~~text
tenant + authenticated_key_id + nonce
~~~

using verified and normalized components. Depending on the protocol, you may also include audience, session, endpoint namespace, or signer identity. **Do not make the scope too narrow**, which would let the same nonce be accepted across unintended endpoints, nor **too broad**, which could let unrelated tenants collide and block each other.

In particular, if policy mandates that "a nonce may be used only once", **do not include a body hash in the replay key**: a newly signed request with the same nonce and a different body would bypass uniqueness because the hash differs.

A `requestId` or monotonic sequence can replace a random nonce when the protocol explicitly defines validation, uniqueness, state retention, and out-of-order handling. No single choice fits every system.

### 5.2. Client-generated nonce vs. server-issued challenge

**Client-generated nonce:** the client generates an unpredictable value and the server records it upon use. This blocks replays of already accepted requests, though an attacker holding a signed request could submit a copy **before** the legitimate request arrives. A "first accepted wins" policy can favor the copy that arrives first (*preplay/race*).

**Server-issued challenge:** the server issues a single-use, expiring nonce bound to a principal/session/action. The client signs the request containing the challenge; the server consumes the challenge atomically. This adds a round trip and server state, yet fits scenarios requiring strong binding to a fresh server-issued challenge.

Whichever option you choose, HTTPS/TLS, private key protection, authorization, rate limiting, and transport security remain essential. Signatures **do not provide confidentiality**.

## 6. Replay Store Must Support Atomic Claiming

An appropriate acceptance sequence:

~~~text
A. Parse and enforce input bounds.
B. Look up registered public key; check signer/tenant/audience.
C. Check created/expires against the server clock.
D. Verify Signature over exact canonical request bytes.
E. Compute replay key (signer scope, nonce).
F. Atomic insert-if-absent / consume-once with TTL.
G. If already present: reject as REPLAY.
H. If claim succeeds: proceed with business checks/writes.
~~~

**Never record a nonce in the replay store before verifying the signature**: an attacker could send a forged signature carrying a legitimate request's nonce and intentionally cause the real request to be rejected (cache poisoning/DoS).

### 6.1. The check-then-put bug

~~~java
// BUG: illustrates what NOT to do.
if (!used.containsKey(nonce)) {
    used.put(nonce, expiry);
    processPayment();
}
~~~

Two threads can both observe the nonce as absent, both insert it, and both execute the side effect. In multi-server deployments, per-JVM caches make this problem even worse.

Replace with an **atomic claim operation**:

- `ConcurrentHashMap.compute` or `putIfAbsent` works **only within a single JVM**.
- **Redis**: `SET key value NX EX seconds` or an equivalent atomic TTL operation.
- **Database**: a unique constraint on the replay scope with an `INSERT` handling duplicates, ideally in the same transaction as business state when applicable.
- **Server challenge store**: a consume-once API with appropriate consistency and durability.

Never execute separate `GET` followed by `SET` when concurrent requests can arrive.

### 6.2. Replay stores need TTL and capacity management

- Retain each nonce at least until the signed request expires.
- The store must be **shared across all instances** handling that scope.
- Evaluate replication, failover, cache eviction, data loss, and consistency; if nonce state disappears before expiry, replays can succeed.
- Bound nonce length, request rates, and body size to prevent memory/CPU exhaustion attacks.
- Track metrics for duplicate nonces, invalid signatures, expired/future timestamps, and cache errors.
- For high-risk operations, if the replay store is unavailable, usually **fail closed** (refuse side effects) rather than skipping the check.

### 6.3. Anti-replay does not automatically yield exactly-once side effects

Suppose the server marks the nonce as used and then **crashes before committing the payment**: a retry with the same nonce is rejected, yet the payment never happened. Conversely, if the payment executes **before claiming**, two concurrent requests can execute twice.

For sensitive business operations, place **nonce state and business state in a single transaction** when sharing a database, or use a durable state machine/outbox/idempotency pattern when side effects occur externally.

Conceptual SQL example (not a standalone script):

~~~sql
BEGIN;

INSERT INTO replay_nonce (tenant, key_id, nonce, expires_at)
VALUES (:tenant, :key_id, :nonce, :expires_at)
ON CONFLICT (tenant, key_id, nonce) DO NOTHING;

-- MUST verify that exactly one row was inserted.
-- If the nonce already existed, DO NOT execute the transaction.

INSERT INTO payment_ledger (business_id, amount)
VALUES (:business_id, :amount);
-- business_id needs corresponding uniqueness/idempotency constraints.

COMMIT;
~~~

In a real database, handle rollbacks, isolation levels, unique constraints, and exact insert row counts. When making an **external HTTP call to a payment gateway**, a local transaction cannot guarantee at-most-once execution externally; pass an idempotency key understood by the partner, combined with outbox/reconciliation and state management.

## 7. Complete Java Example: Ed25519 + Clock + Nonce + Concurrency

The standalone example below demonstrates:

- Generating an Ed25519 key pair, signing, and verifying via `Signature`.
- 128-bit nonces from `SecureRandom`.
- Canonical signing bytes with length-prefixing, domain separator, and tenant/key/method/path/timestamp/nonce/body.
- A 5-minute window and 30-second future skew.
- `ConcurrentHashMap.compute` claiming a nonce at most once within one JVM.
- `Clock.fixed` for deterministic, machine-clock-independent tests.
- 8 threads concurrently submitting the same request: exactly one succeeds.

**This is a single-process in-memory demo**; it does not replace a distributed replay store, HTTP canonicalization, or production transactions.

### 7.1. File `ReplayProtectionDemo.java`

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReplayProtectionDemo {
    private static final long WINDOW_MS = 5 * 60_000L;
    private static final long FUTURE_SKEW_MS = 30_000L;
    private static final SecureRandom RANDOM = new SecureRandom();

    static final class Request {
        final String tenant, keyId, method, path, nonce;
        final long createdMillis;
        final byte[] body, signature;

        Request(String tenant, String keyId, String method, String path,
                String nonce, long createdMillis, byte[] body, byte[] signature) {
            this.tenant = tenant;
            this.keyId = keyId;
            this.method = method;
            this.path = path;
            this.nonce = nonce;
            this.createdMillis = createdMillis;
            this.body = body.clone();
            this.signature = signature.clone();
        }

        Request withBody(byte[] newBody) {
            return new Request(tenant, keyId, method, path, nonce,
                    createdMillis, newBody, signature);
        }
    }

    static String randomNonce() {
        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    private static void field(DataOutputStream out, String text)
            throws Exception {
        byte[] value = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(value.length);
        out.write(value);
    }

    static byte[] signingBytes(Request r) throws Exception {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            field(out, "request-signature:v1");
            field(out, r.tenant);
            field(out, r.keyId);
            field(out, r.method);
            field(out, r.path);
            out.writeLong(r.createdMillis);
            field(out, r.nonce);
            out.writeInt(r.body.length);
            out.write(r.body);
        }
        return buffer.toByteArray();
    }

    static Request sign(String tenant, String keyId, String method,
                        String path, String nonce, long createdMillis,
                        byte[] body, PrivateKey privateKey) throws Exception {
        Request unsigned = new Request(tenant, keyId, method, path,
                nonce, createdMillis, body, new byte[0]);
        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(privateKey);
        signer.update(signingBytes(unsigned));
        return new Request(tenant, keyId, method, path, nonce,
                createdMillis, body, signer.sign());
    }

    static final class ReplayGuard {
        private final Clock clock;
        private final ConcurrentHashMap<String, Long> used =
                new ConcurrentHashMap<>();

        ReplayGuard(Clock clock) {
            this.clock = clock;
        }

        boolean accept(Request r, String expectedTenant,
                       String expectedKeyId, PublicKey trustedKey)
                throws Exception {
            if (!r.tenant.equals(expectedTenant)
                    || !r.keyId.equals(expectedKeyId)
                    || !r.tenant.matches("[A-Za-z0-9_-]{1,64}")
                    || !r.keyId.matches("[A-Za-z0-9_-]{1,64}")
                    || !r.nonce.matches("[A-Za-z0-9_-]{16,64}")) {
                return false;
            }

            long now = clock.millis();
            long age;
            try {
                age = Math.subtractExact(now, r.createdMillis);
            } catch (ArithmeticException invalidTime) {
                return false;
            }
            if (age >= WINDOW_MS || age < -FUTURE_SKEW_MS) {
                return false;
            }

            Signature verifier = Signature.getInstance("Ed25519");
            verifier.initVerify(trustedKey);
            verifier.update(signingBytes(r));
            if (!verifier.verify(r.signature)) {
                return false;
            }

            String scopedNonce = r.tenant + ":" + r.keyId + ":" + r.nonce;
            long expiresAt = Math.addExact(r.createdMillis, WINDOW_MS);
            AtomicBoolean firstUse = new AtomicBoolean(false);
            used.compute(scopedNonce, (key, previousExpiry) -> {
                if (previousExpiry == null || previousExpiry <= now) {
                    firstUse.set(true);
                    return expiresAt;
                }
                return previousExpiry;
            });
            return firstUse.get();
        }

        void removeExpired() {
            long now = clock.millis();
            used.entrySet().removeIf(e -> e.getValue() <= now);
        }
    }

    public static void main(String[] args) throws Exception {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-08T09:00:00Z"), ZoneOffset.UTC);
        long now = clock.millis();

        KeyPair pair = KeyPairGenerator.getInstance("Ed25519").generateKeyPair();
        ReplayGuard guard = new ReplayGuard(clock);
        byte[] body = "{\"amount\":42}".getBytes(StandardCharsets.UTF_8);
        String nonce = randomNonce();

        Request req = sign("tenantA", "key1", "POST", "/payments",
                nonce, now, body, pair.getPrivate());
        Request tampered = req.withBody(
                "{\"amount\":43}".getBytes(StandardCharsets.UTF_8));

        System.out.println("tampered=" + guard.accept(
                tampered, "tenantA", "key1", pair.getPublic()));
        System.out.println("first=" + guard.accept(
                req, "tenantA", "key1", pair.getPublic()));
        System.out.println("replay=" + guard.accept(
                req, "tenantA", "key1", pair.getPublic()));

        Request next = sign("tenantA", "key1", "POST", "/payments",
                randomNonce(), now, body, pair.getPrivate());
        System.out.println("freshNonce=" + guard.accept(
                next, "tenantA", "key1", pair.getPublic()));

        Request stale = sign("tenantA", "key1", "POST", "/payments",
                randomNonce(), now - WINDOW_MS - 1, body, pair.getPrivate());
        System.out.println("stale=" + guard.accept(
                stale, "tenantA", "key1", pair.getPublic()));

        Request future = sign("tenantA", "key1", "POST", "/payments",
                randomNonce(), now + FUTURE_SKEW_MS + 1, body, pair.getPrivate());
        System.out.println("future=" + guard.accept(
                future, "tenantA", "key1", pair.getPublic()));

        Request wrongIdentity = sign("tenantA", "key1", "POST", "/payments",
                randomNonce(), now, body, pair.getPrivate());
        System.out.println("wrongTenant=" + guard.accept(
                wrongIdentity, "tenantB", "key1", pair.getPublic()));

        Request race = sign("tenantA", "key1", "POST", "/payments",
                randomNonce(), now, body, pair.getPrivate());
        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        try {
            List<Future<Boolean>> futures = new ArrayList<>();
            for (int i = 0; i < 8; i++) {
                futures.add(pool.submit(() -> {
                    start.await();
                    return guard.accept(
                            race, "tenantA", "key1", pair.getPublic());
                }));
            }
            start.countDown();
            int accepted = 0;
            for (Future<Boolean> f : futures) {
                if (f.get()) accepted++;
            }
            System.out.println("concurrentAccepted=" + accepted);
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

### 7.2. Compile and check output

Run from the directory containing the file using a JDK that supports Ed25519:

~~~bash
javac --release 15 -encoding UTF-8 ReplayProtectionDemo.java
java ReplayProtectionDemo
~~~

**Verified output on JDK 24 with `--release 15`:**

~~~text
tampered=false
first=true
replay=false
freshNonce=true
stale=false
future=false
wrongTenant=false
concurrentAccepted=1
~~~

Explanation of each case:

- **`tampered=false`:** the signed body was changed from `amount=42` to `43`; signature is rejected. Because verification happens **before claiming the nonce**, the forged request does not consume a valid nonce.
- **`first=true`:** request has a valid signature, fresh timestamp, and unused nonce, so it is accepted.
- **`replay=false`:** resubmitting the same request is rejected because the nonce was already claimed.
- **`freshNonce=true`:** a new request with a different nonce and corresponding signature is accepted.
- **`stale=false`:** `created` is older than the 5-minute window.
- **`future=false`:** `created` exceeds the 30-second future skew allowance.
- **`wrongTenant=false`:** a request for `tenantA` cannot be used as a request for `tenantB`.
- **`concurrentAccepted=1`:** 8 threads attempt to claim the same nonce simultaneously; only one succeeds thanks to atomic `compute` on the map.

`Clock.fixed` keeps test timestamps deterministic; nonces and key pairs are randomly generated, yet none of the assertions depend on their specific values.

### 7.3. Sample code limitations — do not overlook in production

`ReplayGuard` is a **single-process simulation**, so:

- The map exists in **a single JVM** and is lost on restart.
- `removeExpired()` must be invoked by a cleanup mechanism to prevent unbounded map growth; the demo omits a scheduler. Production should use a TTL store with capacity management.
- `Clock.fixed` is for tests only; production uses a trusted server clock such as `Clock.systemUTC()`.
- `accept` takes a caller-supplied `trustedKey`; production must retrieve the key from a trusted source and check authorization and key rotation.
- `Request` includes method/path/body; a real HTTP adapter must bind the exact authenticated data—including query parameters and proxy transformations—to the executed operation.
- The code omits request size limits, rate limits, API error responses, complex authorization, distributed consistency, and transactions.
- **`accept=true` does not mean the business operation committed exactly once**. Only combining transactions/idempotency with durable state provides that guarantee.

Calling `used.compute` may free an entry after expiration, but the JVM does not automatically purge all expired entries; TTL cleanup must be designed into real deployments.

## 8. Retries After Errors: Anti-Replay Must Coordinate with Idempotency

Suppose:

~~~text
1. Client sends POST /payments (nonce=N) with a valid signature.
2. Server claims N and commits the payment.
3. Response is lost on the network.
4. Client does not know whether the transaction succeeded and resends the same request N.
5. Server rejects N as a replay.
~~~

This ensures **the signed request is never executed twice**, yet fails to tell the client the business outcome. The proper solution separates:

- **Transport nonce:** unique per signed request attempt.
- **Business idempotency key:** unique per payment operation, kept identical across client retries.
- **Operation record:** stores `PENDING/COMPLETED/FAILED` state and a queryable result.

The client can construct a **new request** with a fresh nonce and timestamp, re-sign it, while preserving the same signed **business idempotency key**. The server checks the operation record / unique constraint and returns the saved result without creating a second payment.

If the business idempotency key is unsigned, an attacker can alter it to defeat deduplication. If an API supports retries, clearly document when it returns `409 Conflict`, `401/403`, the previous result, or another error per endpoint semantics; never pick HTTP status codes arbitrarily and claim the algorithm requires them.

## 9. Comparing Design Options

| Option | Best suited for | Limitations |
| --- | --- | --- |
| **Timestamp only** | Limiting exposure window of a leaked signature. | Still replayable within the active window. |
| **Random nonce + replay store** | Independent commands accepted at most once per window. | Needs atomic/durable state, TTL, failure policy, and race protection. |
| **Server challenge + consume-once** | Freshness tied to a server-issued session/action. | Extra round trip; must consume challenges atomically. |
| **Monotonic counter** | Devices/sessions with strict message ordering. | Complex out-of-order, reset, and synchronization handling. |
| **Idempotency key** | Business retries without duplicate side effects. | Does not verify signatures, key scope, or freshness alone. |
| **RFC 9421 HTTP Message Signatures** | Systems signing standardized HTTP components. | Verifier must still check signature coverage, time, nonce, and replay policy. |

Not every endpoint needs single-use nonces. Read-only **GET** operations with no side effects can rely on appropriate authentication and HTTPS without a dedicated replay store. Conversely, **money transfers, approvals, orders, job executions, or state-changing webhooks** require an explicit threat model and clear replay/idempotency enforcement.

## 10. Common Pitfalls to Avoid

| Pitfall | Consequence | Right practice |
| --- | --- | --- |
| Only calling `Signature.verify` and proceeding. | Old signed requests can still be accepted. | Add freshness and duplicate state checks where needed. |
| Leaving timestamp or nonce outside the signature. | Attackers alter metadata to bypass TTL/cache. | Sign all decision-affecting fields. |
| Omitting method/path/tenant from the signature. | Signatures reused across contexts. | Bind operation, signer, audience, and body. |
| Using timestamps alone. | Replays succeed inside the window. | Nonce/counter/challenge with single-use claim. |
| Generating nonces from timestamps/`Random`. | Predictable or colliding values. | `SecureRandom` with sufficient entropy. |
| Keying store by nonce globally across tenants. | Collisions between principals block each other. | Scope properly by identity/key/namespace. |
| Including body hash in store key when policy requires unique nonce. | Same nonce + different body bypasses cache. | Define uniqueness rules before choosing store key. |
| Claiming nonce before verifying signature. | Forged requests occupy legitimate nonces. | Verify/authorize before atomic claim. |
| `containsKey` followed by `put`. | Two threads both accept. | Atomic claim or database unique insert. |
| Per-pod in-memory replay cache. | Replays succeed via another node. | Shared store across all instances. |
| TTL shorter than signed request validity. | Nonce evicted while signature is still valid. | Retain until the request can no longer be accepted. |
| Ignoring replay store errors. | System may process duplicates. | Fail closed for sensitive operations. |
| Persisting nonce and side effect without a transaction. | Crashes cause false rejections or duplicate side effects. | Coordinate business state/idempotency/transactions. |
| Trusting attacker-supplied public keys. | Self-signed verification proves no principal. | Trusted key registry + authorization. |
| Using non-canonical string concatenation. | Ambiguous signature base or false rejections. | Standardized length-prefixing or RFC 9421. |
| Treating anti-replay as confidentiality protection. | Data still exposed over weak transport. | Continue using HTTPS/TLS and key protection. |

## 11. Production Readiness Checklist

1. **Identify protected data and side effects**: payments, approvals, webhooks, events, sessions, or state-changing requests.
2. **Define principals/tenants/audiences and trusted keys**; never trust arbitrary request-supplied public keys.
3. **Define the exact signature base**: method, path/query, body, nonce, timestamps, key ID, protocol version, and business ID.
4. **Publish encoding/canonicalization rules** for JSON, URLs, UTF-8, proxies, and HTTP headers; both sides must sign/verify the exact same bytes.
5. **Select justified freshness windows and skew** while monitoring real server clock behavior.
6. **Specify nonce source/entropy, scope, and reuse policy**; use server challenges if required by the threat model.
7. **Deploy a shared atomic replay store** with proper TTL, durability, and failover.
8. **Design transactions/idempotency** for crashes, timeouts, concurrent duplicates, and external side effects.
9. **Fail closed on high-risk operations** whenever nonce usage status cannot be determined.
10. **Write negative and concurrency tests**: tampered payload, wrong endpoint/tenant, invalid key, stale/future timestamps, replays, 8+ concurrent duplicates, failover, restarts, and post-commit retries.
11. **Monitor and bound resources**: signature verification cost, replay cache size, abnormal nonce rates, and rejection ratios.
12. **Validate on the target JDK/provider**; Java 15 supports Ed25519, while policy and system state remain the application's responsibility.

## 12. Knowledge Self-Check

**Question 1.** Why does a valid Ed25519 signature not prove a request is fresh?

**Answer:** `Signature` verifies data and key, without tracking history. Resending the exact old request produces the same verification result.

**Question 2.** Is a signed timestamp with a 5-minute window enough to prevent replay?

**Answer:** No. Within those 5 minutes, the request can be replayed. You need a nonce/counter/challenge and consumed-state tracking if it should be accepted only once.

**Question 3.** Why must nonce and method/path be signed?

**Answer:** If the nonce is unsigned, an attacker can swap nonces to evade the replay cache. If method/path are unsigned, the signature can be redirected to the wrong operation.

**Question 4.** Is `ConcurrentHashMap.compute` sufficient for 10 pods?

**Answer:** No. It is atomic **only within a single JVM**. Pods must share a state store with atomic claims and appropriate TTLs.

**Question 5.** What happens if you record the nonce before verifying the signature?

**Answer:** A forged request can claim a legitimate request's nonce, causing denial of service. Verify the signature before marking the nonce.

**Question 6.** How should a client retry a payment after the response is lost?

**Answer:** Create a newly signed request with a fresh nonce while keeping the same business idempotency key; the server uses the business record to avoid charging again and returns the committed result.

**Question 7.** Does a client-generated nonce prevent an attacker from submitting a captured copy before the client's request arrives?

**Answer:** No. "First accepted wins" does not prevent someone holding a signed request from racing ahead. Protect transport/private keys and consider server-issued challenges when strict freshness is required.

## Key Takeaways

- **Digital signatures verify authenticity/integrity, not freshness.**
- **Timestamps bound validity windows; nonces + atomic stores block reuse within the window.**
- **Sign all metadata affecting authorization, operation, body, timestamps, and nonces.**
- **Replay state must be shared across instances, retain TTLs long enough, and perform atomic claims.**
- **Verify before claiming, yet rely on transactions/idempotency for exactly-once side effects.**
- **Idempotency is not a synonym for anti-replay**; design both for real retry scenarios.
- **The single-process Java demo illustrates concepts** and does not replace production infrastructure.
- **RFC 9421 and the Java 15+ APIs used remain current**, requiring no deprecated mechanisms.

### Current Reference Documentation

- [RFC 9421 – HTTP Message Signatures, `7.2.2 Signature Replay`](https://www.rfc-editor.org/rfc/rfc9421.html#section-7.2.2): replay risks and `nonce`, `created`/`expires`.
- [RFC 9421 – Signature Base](https://www.rfc-editor.org/rfc/rfc9421.html#section-2): rules for constructing HTTP signature bases.
- [Oracle Java 15 – Signature](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/security/Signature.html): signing/verification API.
- [Oracle Java 25 – SecureRandom](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/SecureRandom.html): cryptographically strong randomness.
- [Oracle Java 25 – Clock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html): injectable clock for testing.
- [Oracle Java 25 – ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): `compute` and intra-JVM atomicity.
- [JEP 339 – Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339): EdDSA supported since Java 15.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authorization checks and securing REST APIs.
